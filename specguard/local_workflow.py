"""Opt-in, single-operator Local Engineering audit over a private SQLite file."""

import base64
import binascii
import json
import re
import secrets
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from hmac import compare_digest, digest
from pathlib import Path

from .evidence import EvidenceStore, ReportOrigin
from .git_snapshot import GitRejection
from .junit import MAX_REPORT_BYTES, ReportRejected, safe_text
from .local_audit import LocalAuditWorkspace
from .local_workflow_records import deserialize, serialize
from .storage import immediate
from .workspace import WorkspaceError, _Revision, _source_allowed

WORKFLOW_PATH = "/api/v1/workflow"
READS = frozenset({"view", "source", "export"})
WRITES = frozenset({"stage", "report", "apply"})
SPEC_BYTES = 8 * 1024**2
METADATA_BYTES = 32 * 1024
BODY_LIMITS = {
    **dict.fromkeys(READS | {"apply"}, METADATA_BYTES),
    "stage": 4 * ((SPEC_BYTES + 2) // 3) + METADATA_BYTES,
    "report": 4 * ((MAX_REPORT_BYTES + 2) // 3) + METADATA_BYTES,
}
MAX_STATE_BYTES = 128 * 1024**2
MAX_ARTIFACT_BYTES = 128 * 1024**2
MAX_OPERATIONS = 4096
MAX_SNAPSHOT_BYTES = 128 * 1024**2
APPLICATION_ID = 0x53474155
SCHEMA_VERSION = 1

_KEY = re.compile(r"[A-Za-z0-9_-]{1,120}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_COMMIT = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
_REVIEW = frozenset(
    {
        "review_trace",
        "manual_trace",
        "dismiss_finding",
        "case_decision",
        "case_test",
        "review_assertion",
        "clarify_criterion",
    }
)
_SAFE_ERRORS = {
    "altered-artifact": "The stored evidence artifact failed integrity verification.",
    "missing-artifact": "The stored evidence artifact is unavailable.",
    "test-identity-mismatch": "Select the indexed test that matches the reported identity.",
    "report-baseline-mismatch": "Select a report imported against this baseline.",
    "idempotency-conflict": "This operation key is bound to different input.",
}


class WorkflowFailure(Exception):
    def __init__(self, status, code, message):
        self.status = status
        self.details = {"code": code, "message": message}


def _invalid():
    return WorkflowFailure(
        422, "invalid-request", "The request contains invalid or unsupported fields."
    )


def _bytes(value, limit):
    if type(value) is not str or len(value) > 4 * ((limit + 2) // 3):
        raise _invalid()
    try:
        result = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise _invalid() from None
    if not result or len(result) > limit:
        raise _invalid()
    return result


def _safe_metadata(value, depth=0):
    if depth > 12:
        return False
    if type(value) is str:
        return safe_text(value) is not None
    if type(value) is dict:
        return all(
            _safe_metadata(k, depth + 1) and _safe_metadata(v, depth + 1)
            for k, v in value.items()
        )
    if type(value) is list:
        return all(_safe_metadata(v, depth + 1) for v in value)
    return value is None or type(value) in (int, bool)


def _unique_pairs(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate-json-key")
    return result


class _SqliteEvidence(EvidenceStore):
    """Reads digest-addressed sanitized artifacts independently of the graph record."""

    def __init__(self, db, key):
        super().__init__()
        self._db = db
        self._binding_key = key
        self.recorded_digests = set()

    def read_artifact(self, digest_):
        record = self._db.execute(
            "SELECT body FROM artifacts WHERE digest=?", (digest_,)
        ).fetchone()
        return record[0] if record else None


class LocalWorkflow:
    """Only operator-selected snapshots and trusted tooling can enter this profile."""

    def __init__(self, database, repository, commits, node, *, report_origins=None):
        database = Path(database)
        commits = tuple(commits)
        if (
            not database.is_absolute()
            or database.is_symlink()
            or not database.parent.is_dir()
            or database.parent.resolve() != database.parent
            or not 1 <= len(commits) <= 8
            or len(set(commits)) != len(commits)
            or any(
                not isinstance(pin, str) or not _COMMIT.fullmatch(pin)
                for pin in commits
            )
        ):
            raise ValueError("Invalid local workflow profile")
        self.database = database
        self.node = Path(node)
        if not self.node.is_absolute() or not self.node.is_file():
            raise ValueError("A trusted local Node path is required")
        self.snapshots = {}
        self.rejected_pins = {}
        total = 0
        for commit in commits:
            snapshot = repository.pin(commit)
            if isinstance(snapshot, GitRejection):
                self.rejected_pins[commit] = snapshot
            else:
                total += sum(
                    location.byte_length for location in snapshot.locations.values()
                )
                if total > MAX_SNAPSHOT_BYTES:
                    raise ValueError("Local Git pins exceed the profile bound")
                self.snapshots[commit] = snapshot
        self.report_origins = dict(report_origins or {})
        if len(self.report_origins) > 256:
            raise ValueError("Too many origin records")
        for report_digest, origin in self.report_origins.items():
            if (
                not _SHA256.fullmatch(report_digest)
                or not isinstance(origin, ReportOrigin)
                or origin.commit not in commits
                or not _SHA256.fullmatch(origin.specification_digest)
                or not isinstance(origin.acquisition_reference, str)
                or not _KEY.fullmatch(origin.acquisition_reference)
                or not safe_text(origin.acquisition_reference)
            ):
                raise ValueError("Invalid trusted report origin")
        self._initialize()

    def _connect(self):
        db = sqlite3.connect(self.database, timeout=2)
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        return db

    def _initialize(self):
        with closing(self._connect()) as db:
            with immediate(db):
                app_id = db.execute("PRAGMA application_id").fetchone()[0]
                version = db.execute("PRAGMA user_version").fetchone()[0]
                objects = db.execute(
                    "SELECT name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'"
                ).fetchall()
                if (app_id, version) == (APPLICATION_ID, SCHEMA_VERSION):
                    if {name for (name,) in objects} != {
                        "audit",
                        "artifacts",
                        "operations",
                    }:
                        raise ValueError("Unexpected local audit schema")
                elif (app_id, version, objects) == (0, 0, []):
                    db.execute(f"PRAGMA application_id={APPLICATION_ID}")
                    db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
                    db.execute("""CREATE TABLE audit (
                        singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                        id TEXT NOT NULL, actor TEXT NOT NULL, binding BLOB NOT NULL,
                        state BLOB, integrity TEXT) STRICT""")
                    db.execute(
                        "CREATE TABLE artifacts (digest TEXT PRIMARY KEY, body BLOB NOT NULL) STRICT"
                    )
                    db.execute("""CREATE TABLE operations (
                        operation TEXT NOT NULL, key TEXT NOT NULL, binding BLOB NOT NULL,
                        selection TEXT, PRIMARY KEY(operation,key)) STRICT""")
                    db.execute(
                        "INSERT INTO audit VALUES (1, ?, ?, ?, NULL, NULL)",
                        (
                            "audit-" + secrets.token_hex(16),
                            "operator-" + secrets.token_hex(16),
                            secrets.token_bytes(32),
                        ),
                    )
                else:
                    raise ValueError("Unrecognized local audit database")
            if db.execute("PRAGMA journal_mode=WAL").fetchone() != ("wal",):
                raise ValueError("WAL mode is required")

    def _restore(self, db):
        audit_id, actor, key, state, integrity = db.execute(
            "SELECT id, actor, binding, state, integrity FROM audit WHERE singleton=1"
        ).fetchone()
        store = _SqliteEvidence(db, key)
        workspace = LocalAuditWorkspace(
            audit_id, self.snapshots, node=self.node, store=store
        )
        if state is not None:
            if len(state) > MAX_STATE_BYTES or not compare_digest(
                sha256(state).hexdigest(), integrity
            ):
                raise ValueError("local-audit-integrity")
            current, version, revisions, vault, proposals, scope_reviews = deserialize(
                state, self.snapshots
            )
            workspace._current = current
            workspace._version = version
            workspace._revisions = {
                identifier: _Revision(
                    *record,
                    None,
                    _source_allowed(record[0].baseline.specification.original),
                )
                for identifier, record in revisions.items()
            }
            store._state = vault
            store.recorded_digests = {
                report.artifact_digest for report in vault.reports.values()
            }
            workspace.proposals = proposals
            workspace.scope_reviews = scope_reviews
        # A rendered clarification token is bound to the audit/version and stable
        # across processes. It grants no authority without the current session.
        workspace._clarification_key = digest(key, b"clarification", "sha256")
        return workspace, actor, key

    def _save(self, db, workspace):
        store = workspace._vault.store
        for artifact, body in store._state.artifacts.items():
            if artifact in store.recorded_digests:
                # Reimport is not a recovery operation for missing or altered evidence.
                continue
            if sha256(body).hexdigest() != artifact:
                raise ValueError("artifact-integrity")
            db.execute(
                "INSERT OR IGNORE INTO artifacts VALUES (?, ?)", (artifact, body)
            )
        if (
            db.execute(
                "SELECT COALESCE(sum(length(body)),0) FROM artifacts"
            ).fetchone()[0]
            > MAX_ARTIFACT_BYTES
        ):
            raise WorkflowFailure(
                422,
                "artifact-limit",
                "The audit exceeds the sanitized artifact storage bound.",
            )
        revisions = {
            identifier: (row.context, row.rules, row.generation, row.drafts)
            for identifier, row in workspace._revisions.items()
        }
        state = serialize(
            (
                workspace._current,
                workspace._version,
                revisions,
                replace(store._state, artifacts={}),
                workspace.proposals,
                workspace.scope_reviews,
            )
        )
        if len(state) > MAX_STATE_BYTES:
            raise WorkflowFailure(
                422,
                "audit-limit",
                "The audit exceeds the Local Engineering storage bound.",
            )
        db.execute(
            "UPDATE audit SET state=?, integrity=? WHERE singleton=1",
            (state, sha256(state).hexdigest()),
        )

    def _before_commit(self):
        """Fault-injection seam after the audit, artifact and retry records are staged."""

    def _read(self, workspace, operation, data):
        if operation == "view" and data.keys() == {"baseline"}:
            return workspace.view(data["baseline"])
        if operation == "export" and data.keys() == {"baseline"}:
            return workspace.export_snapshot(data["baseline"])
        if operation == "source" and data.keys() == {"baseline", "object", "offset"}:
            return workspace.source_page(
                data["baseline"], data["object"], data["offset"]
            )
        raise _invalid()

    def _write(self, workspace, actor, operation, data, operation_key):
        arguments = data.get("arguments")
        baseline, version = data.get("baseline"), data.get("version")
        if operation == "stage" and data.keys() == {
            "baseline",
            "version",
            "revision",
            "format",
            "content",
        }:
            revision = data["revision"]
            if revision in self.rejected_pins:
                problem = self.rejected_pins[revision]
                identity = problem.object_id or problem.commit
                raise WorkspaceError(
                    problem.code, f"The pinned Git input {identity} could not be read."
                )
            content = _bytes(data["content"], SPEC_BYTES)
            workspace.stage(
                version,
                revision,
                data["format"],
                content,
                parent=baseline,
                reviewer=actor,
            )
        elif operation == "report" and data.keys() == {
            "baseline",
            "version",
            "source",
            "content",
        }:
            workspace._check_version(version)
            row = workspace._select(baseline, mutable=True)
            content = _bytes(data["content"], MAX_REPORT_BYTES)
            workspace._vault.import_report(
                row.context.baseline,
                content,
                key=operation_key,
                source=data["source"],
                acquired_at=datetime.now(UTC),
                origin_required=True,
                origin=self.report_origins.get(sha256(content).hexdigest()),
            )
            workspace._version += 1
        elif operation == "apply" and data.keys() == {
            "baseline",
            "version",
            "operation_name",
            "arguments",
        }:
            name = data["operation_name"]
            if type(arguments) is not dict or "reviewer" in arguments:
                raise _invalid()
            if name in _REVIEW:
                workspace.apply(
                    name, baseline, version, {**arguments, "reviewer": actor}
                )
            elif name == "decide_revision":
                workspace.decide_revision(
                    baseline, version, **arguments, reviewer=actor
                )
            elif name == "confirm_rule":
                workspace.confirm_rule(baseline, version, **arguments, reviewer=actor)
            elif name == "review_scope":
                workspace.review_scope(baseline, version, **arguments, reviewer=actor)
            else:
                raise _invalid()
        else:
            raise _invalid()
        return workspace._current

    def perform(self, operation, raw, operation_key, authorized):
        try:
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
            if type(data) is not dict:
                raise _invalid()
            content = data.get("content")
            encoded_length = (
                len(content)
                if operation in ("stage", "report") and type(content) is str
                else 0
            )
            if len(raw) - encoded_length > METADATA_BYTES or not _safe_metadata(
                {k: v for k, v in data.items() if k != "content"}
            ):
                raise _invalid()
        except (ValueError, UnicodeError, RecursionError):
            raise _invalid() from None
        if operation in WRITES and (
            not operation_key
            or not _KEY.fullmatch(operation_key)
            or safe_text(operation_key) is None
        ):
            raise _invalid()
        try:
            with closing(self._connect()) as db:
                if operation in READS:
                    db.execute("BEGIN")
                    workspace, _, _ = self._restore(db)
                    result = self._read(workspace, operation, data)
                else:
                    with immediate(db):
                        if not authorized():
                            raise WorkflowFailure(
                                403, "access_denied", "Local session required."
                            )
                        workspace, actor, key = self._restore(db)
                        bound = digest(key, raw, "sha256")
                        replay = db.execute(
                            "SELECT binding,selection FROM operations WHERE operation=? AND key=?",
                            (operation, operation_key),
                        ).fetchone()
                        if replay:
                            if not compare_digest(replay[0], bound):
                                raise WorkflowFailure(
                                    409,
                                    "idempotency-conflict",
                                    _SAFE_ERRORS["idempotency-conflict"],
                                )
                            result = workspace.view(replay[1])
                            if not authorized():
                                raise WorkflowFailure(
                                    403, "access_denied", "Local session required."
                                )
                            return result
                        if (
                            db.execute("SELECT count(*) FROM operations").fetchone()[0]
                            >= MAX_OPERATIONS
                        ):
                            raise WorkflowFailure(
                                422,
                                "audit-limit",
                                "The audit operation limit was reached.",
                            )
                        selection = self._write(
                            workspace, actor, operation, data, operation_key
                        )
                        self._save(db, workspace)
                        result = workspace.view(selection)
                        db.execute(
                            "INSERT INTO operations VALUES (?, ?, ?, ?)",
                            (operation, operation_key, bound, selection),
                        )
                        self._before_commit()
                        if not authorized():
                            raise WorkflowFailure(
                                403, "access_denied", "Local session required."
                            )
                if not authorized():
                    raise WorkflowFailure(
                        403, "access_denied", "Local session required."
                    )
                return result
        except WorkspaceError as error:
            status = (
                409 if error.details["code"] in {"stale-view", "stale-parent"} else 422
            )
            problem = WorkflowFailure(
                status, error.details["code"], error.details["message"]
            )
            problem.details = error.details
            raise problem from None
        except ReportRejected as error:
            raise WorkflowFailure(
                422,
                error.code,
                "The report was rejected. Check its XML and configured limits.",
            ) from None
        except (sqlite3.Error, OSError):
            raise WorkflowFailure(
                503,
                "audit-store-unavailable",
                "The audit store is unavailable. Retry safely.",
            ) from None
        except (ValueError, KeyError, TypeError, UnicodeError, RecursionError) as error:
            code = (
                str(error)
                if type(error) is ValueError and str(error) in _SAFE_ERRORS
                else "invalid-operation"
            )
            raise WorkflowFailure(
                422,
                code,
                _SAFE_ERRORS.get(
                    code, "The requested audit operation could not complete."
                ),
            ) from None
