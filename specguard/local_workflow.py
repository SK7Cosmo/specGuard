"""Opt-in, single-operator Local Engineering audit over a private SQLite file."""

import asyncio
import base64
import binascii
import json
import re
import secrets
import sqlite3
import time
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from hmac import compare_digest, digest
from pathlib import Path

from . import sample_audit
from .ai import Result, SendDenied
from .ai_payload import EXCHANGE_REJECTIONS, Rejected
from .evidence import EvidenceStore, ReportOrigin
from .git_snapshot import GitRejection
from .junit import MAX_REPORT_BYTES, ReportRejected, safe_text
from .local_ai import LocalAI, ai_error
from .local_audit import LocalAuditWorkspace
from .local_workflow_records import AI_GRAPH, LEGACY_GRAPH, load_graph, save_graph
from .native_loan import COMMIT as LOAN_COMMIT
from .native_loan import LOCK, POLICY, SOURCE, TREE, LoanNativeRunner, matches
from .storage import immediate
from .workspace import WorkspaceError, _Revision, _source_allowed

WORKFLOW_PATH = "/api/v1/workflow"
READS = frozenset({"view", "source", "export"})
WRITES = frozenset({"stage", "report", "apply"})
AI_DISPATCH = "ai-dispatch"
NATIVE_START = "native-start"
NATIVE_OPERATIONS = frozenset({NATIVE_START, "native-cancel", "native-junit"})
SPEC_BYTES = 8 * 1024**2
METADATA_BYTES = 32 * 1024
BODY_LIMITS = {
    **dict.fromkeys(READS | NATIVE_OPERATIONS | {"apply", AI_DISPATCH}, METADATA_BYTES),
    "stage": 4 * ((SPEC_BYTES + 2) // 3) + METADATA_BYTES,
    "report": 4 * ((MAX_REPORT_BYTES + 2) // 3) + METADATA_BYTES,
}
MAX_STATE_BYTES = 128 * 1024**2
MAX_ARTIFACT_BYTES = 128 * 1024**2
MAX_OPERATIONS = 4096
MAX_SNAPSHOT_BYTES = 128 * 1024**2
APPLICATION_ID = 0x53474155
MAX_NATIVE_RUNS = 32
NATIVE_LEASE = 60
ACTIVE_NATIVE = ("running", "cancelling")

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
_AI_APPLY = frozenset({"preview_ai", "consent_ai", "review_ai"})
_AUDIT_APPLY = frozenset({"decide_revision", "confirm_rule", "review_scope"})
_APPLY = _REVIEW | _AI_APPLY | _AUDIT_APPLY
_CONFLICT = frozenset(
    {
        "stale-view",
        "stale-parent",
        "stale-preview",
        "consent-required",
        "consent-expired",
        "in-progress",
        "suggestion-reviewed",
    }
)
_SAFE_ERRORS = {
    "altered-artifact": "The stored evidence artifact failed integrity verification.",
    "missing-artifact": "The stored evidence artifact is unavailable.",
    "test-identity-mismatch": "Select the indexed test that matches the reported identity.",
    "report-baseline-mismatch": "Select a report imported against this baseline.",
    "idempotency-conflict": "This operation key is bound to different input.",
}


def _checked_graph(
    state, integrity, version, snapshots, audit_id, *, allow_g5_migration=False
):
    if (
        type(state) is not bytes
        or len(state) > MAX_STATE_BYTES
        or type(integrity) is not str
        or not compare_digest(sha256(state).hexdigest(), integrity)
    ):
        raise ValueError("local-audit-integrity")
    return load_graph(
        state, snapshots, version, audit_id, allow_g5_migration=allow_g5_migration
    )


class WorkflowFailure(Exception):
    def __init__(self, status, code, message):
        self.status = status
        self.details = {"code": code, "message": message}


def _invalid():
    return WorkflowFailure(
        422, "invalid-request", "The request contains invalid or unsupported fields."
    )


def _workspace_failure(error):
    status = 409 if error.details["code"] in _CONFLICT else 422
    problem = WorkflowFailure(status, error.details["code"], error.details["message"])
    problem.details = error.details
    return problem


def _require_authority(authorized):
    if not authorized():
        raise WorkflowFailure(403, "access_denied", "Local session required.")


def _replay(db, operation, operation_key, binding):
    row = db.execute(
        "SELECT binding,selection FROM operations WHERE operation=? AND key=?",
        (operation, operation_key),
    ).fetchone()
    if row and not compare_digest(row[0], binding):
        raise WorkflowFailure(
            409, "idempotency-conflict", _SAFE_ERRORS["idempotency-conflict"]
        )
    return row


def _insert_operation(db, operation, operation_key, binding, selection):
    db.execute(
        "INSERT INTO operations VALUES (?, ?, ?, ?)",
        (operation, operation_key, binding, selection),
    )


def _check_operation_limit(db):
    if db.execute("SELECT count(*) FROM operations").fetchone()[0] >= MAX_OPERATIONS:
        raise WorkflowFailure(
            422, "audit-limit", "The audit operation limit was reached."
        )


def _bytes(value, limit, *, limit_code):
    if type(value) is not str:
        raise _invalid()
    if len(value) <= 4 * ((limit + 2) // 3):
        try:
            result = base64.b64decode(value, validate=True)
        except (ValueError, binascii.Error):
            raise _invalid() from None
        if not result:
            raise _invalid()
        if len(result) <= limit:
            return result
    raise WorkflowFailure(
        422, limit_code, "The upload exceeds the configured byte limit."
    )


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

    def __init__(
        self,
        database,
        repository,
        commits,
        node,
        *,
        report_origins=None,
        ai_preview=False,
        ai_live=False,
        ai_scope=None,
        ai_environment=None,
        groq_test_handler=None,
        native_loan=None,
    ):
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
        self.native = None
        self._native_task = None
        if native_loan is not None:
            if (
                type(native_loan) is not dict
                or native_loan.keys() != {"site_packages"}
                or type(native_loan["site_packages"]) is not str
            ):
                raise ValueError("Invalid native Loan API configuration")
            self.native = LoanNativeRunner(
                native_loan["site_packages"], database.parent
            )
        self.node = Path(node)
        if not self.node.is_absolute() or not self.node.is_file():
            raise ValueError("A trusted local Node path is required")
        self.ai = LocalAI(
            ai_preview,
            ai_environment if ai_environment is not None else {},
            groq_test_handler,
            live=ai_live,
            scope=ai_scope,
        )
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
        if self.native and (
            LOAN_COMMIT not in self.snapshots
            or not matches(self.snapshots[LOAN_COMMIT])
        ):
            raise ValueError(
                "The native Loan API snapshot must be present in the profile"
            )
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
                if app_id == APPLICATION_ID and version in (LEGACY_GRAPH, AI_GRAPH):
                    if {name for (name,) in objects} - {"native_runs"} != {
                        "audit",
                        "artifacts",
                        "operations",
                    }:
                        raise ValueError("Unexpected local audit schema")
                    self._migrate_graph(db, version)
                elif (app_id, version, objects) == (0, 0, []):
                    db.execute(f"PRAGMA application_id={APPLICATION_ID}")
                    db.execute(f"PRAGMA user_version={LEGACY_GRAPH}")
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
                db.execute("""CREATE TABLE IF NOT EXISTS native_runs (
                    id TEXT PRIMARY KEY NOT NULL, request TEXT UNIQUE NOT NULL,
                    binding BLOB NOT NULL, baseline TEXT NOT NULL, lease INTEGER NOT NULL,
                    receipt TEXT NOT NULL, junit BLOB
                ) STRICT""")
            if db.execute("PRAGMA journal_mode=WAL").fetchone() != ("wal",):
                raise ValueError("WAL mode is required")

    def _migrate_graph(self, db, version):
        audit_id, state, integrity = db.execute(
            "SELECT id, state, integrity FROM audit WHERE singleton=1"
        ).fetchone()
        if state is None and version == LEGACY_GRAPH and integrity is None:
            return
        graph, attempts = _checked_graph(
            state, integrity, version, self.snapshots, audit_id, allow_g5_migration=True
        )
        if version == LEGACY_GRAPH and attempts:
            self._write_graph(db, graph, attempts)
            self._before_commit()

    def _restore(self, db):
        audit_id, actor, key, state, integrity = db.execute(
            "SELECT id, actor, binding, state, integrity FROM audit WHERE singleton=1"
        ).fetchone()
        store = _SqliteEvidence(db, key)
        workspace = LocalAuditWorkspace(
            audit_id, self.snapshots, node=self.node, store=store
        )
        graph_version = db.execute("PRAGMA user_version").fetchone()[0]
        if state is not None or graph_version != LEGACY_GRAPH or integrity is not None:
            graph, workspace.ai_attempts = _checked_graph(
                state, integrity, graph_version, self.snapshots, audit_id
            )
            current, version, revisions, vault, proposals, scope_reviews = graph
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
        record = (
            workspace._current,
            workspace._version,
            revisions,
            replace(store._state, artifacts={}),
            workspace.proposals,
            workspace.scope_reviews,
        )
        return self._write_graph(db, record, workspace.ai_attempts)

    def _write_graph(self, db, record, attempts):
        state = save_graph(record, attempts)
        if len(state) > MAX_STATE_BYTES:
            raise WorkflowFailure(
                422,
                "audit-limit",
                "The audit exceeds the Local Engineering storage bound.",
            )
        self.screen_credential(state)
        integrity = sha256(state).hexdigest()
        db.execute(
            "UPDATE audit SET state=?, integrity=? WHERE singleton=1",
            (state, integrity),
        )
        if attempts:
            db.execute(f"PRAGMA user_version={AI_GRAPH}")
        return integrity

    def _before_commit(self):
        """Fault-injection seam after the audit, artifact and retry records are staged."""

    @staticmethod
    def _native_receipt(encoded, lease):
        receipt = json.loads(encoded)
        if receipt["status"] in ACTIVE_NATIVE and lease <= time.time():
            receipt.update(status="interrupted", reason="worker-lease-expired")
        return receipt

    def _native_view(self, workspace, baseline):
        db = workspace._vault.store._db
        runs = [
            self._native_receipt(encoded, lease)
            for encoded, lease in db.execute(
                "SELECT receipt,lease FROM native_runs WHERE baseline=? ORDER BY rowid DESC",
                (baseline["id"],),
            )
        ]
        if not (runs or self.native):
            return None
        if not self.native:
            availability = "profile-disabled"
        elif baseline["id"] != workspace._current:
            availability = "historical-baseline"
        elif baseline["commit"] != LOAN_COMMIT:
            availability = "different-revision"
        else:
            availability = "ready"
        return {"availability": availability, "runs": runs}

    async def native_operation(
        self, operation, raw, operation_key, authorized, principal
    ):
        _require_authority(authorized)
        data = self._request(operation, raw, operation_key)
        required = (
            {"baseline", "version"}
            if operation == NATIVE_START
            else {"baseline", "run"}
        )
        if data.keys() != required or not isinstance(data["baseline"], str):
            raise _invalid()
        try:
            with closing(self._connect()) as db, immediate(db):
                _require_authority(authorized)
                workspace, _, key = self._restore(db)
                row = workspace._select(
                    data["baseline"], mutable=operation == NATIVE_START
                )
                baseline = row.context.baseline
                if operation != NATIVE_START:
                    result = self._native_existing(
                        db, baseline.id, operation, data["run"]
                    )
                    _require_authority(authorized)
                    if operation == "native-junit":
                        return result
                    return self._view(workspace, baseline.id, principal)

                binding = digest(key, raw, "sha256")
                prior = db.execute(
                    "SELECT binding FROM native_runs WHERE request=?", (operation_key,)
                ).fetchone()
                if prior:
                    if not compare_digest(prior[0], binding):
                        raise WorkflowFailure(
                            409,
                            "idempotency-conflict",
                            _SAFE_ERRORS["idempotency-conflict"],
                        )
                    return self._view(workspace, baseline.id, principal)
                workspace._check_version(data["version"])
                if not self.native or not matches(baseline.snapshot):
                    raise WorkflowFailure(
                        422,
                        "native-unavailable",
                        "This baseline is outside the native Loan API profile.",
                    )
                active = db.execute(
                    "SELECT receipt,lease FROM native_runs WHERE lease>?",
                    (time.time(),),
                )
                if self._native_task is not None or any(
                    self._native_receipt(*run)["status"] in ACTIVE_NATIVE
                    for run in active
                ):
                    raise WorkflowFailure(
                        409,
                        "in-progress",
                        "A native run is already active for this audit.",
                    )
                if (
                    db.execute("SELECT count(*) FROM native_runs").fetchone()[0]
                    >= MAX_NATIVE_RUNS
                ):
                    raise WorkflowFailure(
                        422,
                        "native-run-limit",
                        "This audit has reached its native run limit.",
                    )
                run_id = "native-" + secrets.token_hex(16)
                receipt = {
                    "id": run_id,
                    "mode": "native",
                    "status": "running",
                    "audit_id": baseline.audit_id,
                    "baseline": baseline.id,
                    "baseline_version": data["version"],
                    "commit": LOAN_COMMIT,
                    "tree": TREE,
                    "snapshot_digest": SOURCE,
                    "lock_digest": LOCK,
                    "specification_digest": baseline.specification.sha256,
                    "policy": POLICY,
                    "started_at": datetime.now(UTC).isoformat(),
                }
                db.execute(
                    "INSERT INTO native_runs VALUES (?,?,?,?,?,?,NULL)",
                    (
                        run_id,
                        operation_key,
                        binding,
                        baseline.id,
                        int(time.time()) + NATIVE_LEASE,
                        json.dumps(receipt),
                    ),
                )
                result = self._view(workspace, baseline.id, principal)
                self._before_commit()
                _require_authority(authorized)
            self._native_task = asyncio.create_task(
                self._run_native(baseline, receipt, authorized)
            )
            return result
        except WorkspaceError as error:
            raise _workspace_failure(error) from None
        except (sqlite3.Error, OSError, ValueError, TypeError):
            raise WorkflowFailure(
                503, "native-store-unavailable", "The native run store is unavailable."
            ) from None

    def _native_existing(self, db, baseline, operation, run_id):
        if not isinstance(run_id, str) or not re.fullmatch(
            r"native-[a-f0-9]{32}", run_id
        ):
            raise _invalid()
        row = db.execute(
            "SELECT receipt,lease,junit FROM native_runs WHERE id=? AND baseline=?",
            (run_id, baseline),
        ).fetchone()
        if row is None:
            raise WorkflowFailure(
                404, "unknown-native-run", "Select a run belonging to this baseline."
            )
        receipt = self._native_receipt(row[0], row[1])
        if operation == "native-junit":
            junit = row[2]
            if not junit or receipt.get("junit_digest") != sha256(junit).hexdigest():
                raise WorkflowFailure(
                    422,
                    "junit-unavailable",
                    "Intact JUnit evidence is unavailable for this run.",
                )
            return {"junit": junit.decode("utf-8")}
        if receipt["status"] == "running":
            receipt["status"] = "cancelling"
            db.execute(
                "UPDATE native_runs SET receipt=? WHERE id=?",
                (json.dumps(receipt), run_id),
            )

    async def _run_native(self, baseline, receipt, authorized):
        run_id = receipt["id"]

        def stop():
            if not authorized():
                return True
            with closing(self._connect()) as db:
                record = db.execute(
                    "SELECT receipt,lease FROM native_runs WHERE id=?", (run_id,)
                ).fetchone()
            return not record or self._native_receipt(*record)["status"] != "running"

        try:
            result, junit = await asyncio.to_thread(
                self.native.execute, baseline.snapshot, stop
            )
            with closing(self._connect()) as db, immediate(db):
                stored = db.execute(
                    "SELECT receipt,lease FROM native_runs WHERE id=?", (run_id,)
                ).fetchone()
                status = self._native_receipt(*stored)["status"]
                if status == "interrupted":
                    return
                if status == "cancelling" or not authorized():
                    result.update(status="cancelled", reason="cancelled")
                    junit = None
                if junit is not None:
                    workspace, _, _ = self._restore(db)
                    if workspace._current != baseline.id:
                        result.update(
                            status="execution-failed", reason="baseline-changed"
                        )
                        junit = None
                    else:
                        self.screen_credential(junit)
                        report = workspace._vault.import_report(
                            baseline,
                            junit,
                            key=run_id,
                            source=f"Loan API native run {run_id}",
                            acquired_at=datetime.now(UTC),
                            origin_required=True,
                            origin=ReportOrigin(
                                LOAN_COMMIT, baseline.specification.sha256, run_id
                            ),
                        )
                        workspace._version += 1
                        self._save(db, workspace)
                        result["report_id"] = report.id
                if junit is None:
                    result.pop("junit_digest", None)
                self.screen_credential(result.get("log", "").encode())
                receipt.update(result, finished_at=datetime.now(UTC).isoformat())
                db.execute(
                    "UPDATE native_runs SET receipt=?,junit=? WHERE id=?",
                    (json.dumps(receipt), junit, run_id),
                )
                self._before_commit()
        except (sqlite3.Error, OSError, ValueError, WorkflowFailure, WorkspaceError):
            # On an admission or storage failure retain no partly published evidence.
            receipt.update(
                status="execution-failed",
                reason="evidence-publication-failed",
                finished_at=datetime.now(UTC).isoformat(),
            )
            receipt.pop("report_id", None)
            receipt.pop("junit_digest", None)
            receipt.pop("log", None)
            try:
                with closing(self._connect()) as db, immediate(db):
                    db.execute(
                        "UPDATE native_runs SET receipt=? WHERE id=? AND junit IS NULL",
                        (json.dumps(receipt), run_id),
                    )
            except sqlite3.Error:
                # The durable lease surfaces interruption if the store remains unavailable.
                pass
        finally:
            self._native_task = None

    async def finish_native(self):
        if self._native_task is not None:
            await self._native_task

    def screen_credential(self, content):
        try:
            self.ai.wire.screen_source(content)
        except Rejected as error:
            raise _workspace_failure(ai_error(str(error))) from None

    def _view(self, workspace, baseline, principal, result=None):
        view = workspace.view(baseline) if result is None else result
        if "audit" in view:
            view["ai"] = self.ai.project(
                workspace, view["audit"]["baseline"]["id"], principal
            )
            native = self._native_view(workspace, view["audit"]["baseline"])
            if native is not None:
                view["native_execution"] = native
        prepared = sample_audit.COMMIT in self.snapshots and self.report_origins.get(
            sample_audit.REPORT_DIGEST
        ) == sample_audit.report_origin(sample_audit.COMMIT)
        view["workspace_kind"] = "prepared-sample" if prepared else "custom"
        if prepared:
            sample = sample_audit.sample_view(view.get("audit", {}).get("baseline"))
            if sample is not None:
                view["sample_audit"] = sample
        return view

    def _read(self, workspace, operation, data, principal):
        if operation == "view" and data.keys() == {"baseline"}:
            return self._view(workspace, data["baseline"], principal)
        if operation == "export" and data.keys() == {"baseline"}:
            result = workspace.export_snapshot(data["baseline"])
            self._view(workspace, data["baseline"], principal, result["view"])
            if native := result["view"].get("native_execution"):
                payload = json.loads(result["export"])
                payload["native_runs"] = native["runs"]
                result["export"] = json.dumps(
                    payload, ensure_ascii=True, sort_keys=True, separators=(",", ":")
                )
            return result
        if operation == "source" and data.keys() == {"baseline", "object", "offset"}:
            return workspace.source_page(
                data["baseline"], data["object"], data["offset"]
            )
        raise _invalid()

    def _write(
        self, workspace, actor, operation, data, operation_key, principal, expiry
    ):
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
            content = _bytes(data["content"], SPEC_BYTES, limit_code="spec_byte_limit")
            self.screen_credential(content)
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
            content = _bytes(
                data["content"], MAX_REPORT_BYTES, limit_code="report-byte-limit"
            )
            self.screen_credential(content)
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
            if name in _REVIEW:
                workspace.apply(
                    name, baseline, version, {**arguments, "reviewer": actor}
                )
            elif name in _AI_APPLY:
                self.ai.apply(
                    name,
                    workspace,
                    baseline,
                    version,
                    arguments,
                    actor,
                    principal,
                    expiry,
                )
            elif name in _AUDIT_APPLY:
                getattr(workspace, name)(baseline, version, **arguments, reviewer=actor)
            else:
                raise _invalid()
        else:
            raise _invalid()
        return workspace._current

    def _request(self, operation, raw, operation_key):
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
            metadata = {k: v for k, v in data.items() if k != "content"}
            if len(raw) - encoded_length > METADATA_BYTES or not _safe_metadata(
                metadata
            ):
                raise _invalid()
            if self.ai.wire.credential and (
                self.ai.wire.credential in json.dumps(metadata, ensure_ascii=False)
                or self.ai.wire.credential in (operation_key or "")
            ):
                raise _invalid()
        except (ValueError, UnicodeError, RecursionError):
            raise _invalid() from None
        if (operation in WRITES or operation in {AI_DISPATCH, NATIVE_START}) and (
            not operation_key
            or not _KEY.fullmatch(operation_key)
            or safe_text(operation_key) is None
        ):
            raise _invalid()
        if operation == "apply" and (
            data.keys() != {"baseline", "version", "operation_name", "arguments"}
            or type(data["operation_name"]) is not str
            or data["operation_name"] not in _APPLY
            or type(data["arguments"]) is not dict
            or "reviewer" in data["arguments"]
        ):
            raise _invalid()
        return data

    def perform(
        self, operation, raw, operation_key, authorized, *, principal=None, expiry=None
    ):
        _require_authority(authorized)
        data = self._request(operation, raw, operation_key)
        _require_authority(authorized)
        consent_changed = published = False
        try:
            with closing(self._connect()) as db:
                if operation in READS:
                    db.execute("BEGIN")
                    _require_authority(authorized)
                    workspace, _, _ = self._restore(db)
                    result = self._read(workspace, operation, data, principal)
                else:
                    with immediate(db):
                        _require_authority(authorized)
                        workspace, actor, key = self._restore(db)
                        bound = digest(key, raw, "sha256")
                        replay = _replay(db, operation, operation_key, bound)
                        if replay:
                            result = self._view(workspace, replay[1], principal)
                            _require_authority(authorized)
                            return result
                        _check_operation_limit(db)
                        consent_changed = operation == "apply" and data.get(
                            "operation_name"
                        ) in ("preview_ai", "consent_ai")
                        selection = self._write(
                            workspace,
                            actor,
                            operation,
                            data,
                            operation_key,
                            principal,
                            expiry,
                        )
                        self._save(db, workspace)
                        result = self._view(workspace, selection, principal)
                        _insert_operation(
                            db, operation, operation_key, bound, selection
                        )
                        self._before_commit()
                        _require_authority(authorized)
                _require_authority(authorized)
                published = True
                return result
        except WorkspaceError as error:
            raise _workspace_failure(error) from None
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
        finally:
            if consent_changed and not published:
                self.ai.clear()

    async def dispatch_ai(self, raw, operation_key, authorized, principal):
        _require_authority(authorized)
        data = self._request(AI_DISPATCH, raw, operation_key)
        if (
            data.keys() != {"baseline", "version", "preview_id"}
            or type(data["preview_id"]) is not str
        ):
            raise _invalid()
        _require_authority(authorized)
        baseline, preview_id = data["baseline"], data["preview_id"]
        pending = None
        owns_flight = False
        try:
            with closing(self._connect()) as db, immediate(db):
                _require_authority(authorized)
                workspace, operator, key = self._restore(db)
                binding = digest(key, raw, "sha256")
                if replay := _replay(db, AI_DISPATCH, operation_key, binding):
                    result = self._view(workspace, replay[1], principal)
                    _require_authority(authorized)
                    return result
                if not self.ai.enabled:
                    raise ai_error("ai-disabled")
                if self.ai.in_flight is not None:
                    raise ai_error("in-progress")
                _check_operation_limit(db)
                workspace._check_version(data["version"])
                row = workspace._select(baseline, mutable=True)
                pending = self.ai.select(
                    workspace, row.context.baseline.id, principal, preview_id
                )
                self.ai.require_dispatch_scope(
                    workspace, row.context.baseline, pending.preview
                )
                if pending.reserved:
                    raise ai_error(
                        "in-progress"
                        if pending.state == "dispatching"
                        else "consent-required"
                    )
                request = pending.controller.authorized_request(
                    pending.preview, pending.approval
                )
                if isinstance(request, Result):
                    raise ai_error(request.code)
                record = self.ai.record(workspace, preview_id)
                approval, preview = pending.approval, pending.preview
                required = {
                    "status": "consent-approved",
                    "decision": "approve",
                    "audit_id": preview.audit_id,
                    "baseline": baseline,
                    "version": pending.version,
                    "actor": approval.actor,
                    "payload_digest": approval.payload_digest,
                    "endpoint_digest": approval.endpoint_digest,
                    "endpoint": request.endpoint,
                    "model": self.ai.model,
                    "policy": preview.policy_version,
                    "secret_policy": preview.secret_policy_version,
                    "transport": self.ai.transport,
                    "send_outcome": "not-submitted",
                }
                if operator != approval.actor or any(
                    record[field] != value for field, value in required.items()
                ):
                    raise ai_error("consent-required")
                record["status"] = "dispatching"
                record["reserved_at"] = datetime.now(UTC).isoformat()
                record["send_outcome"] = "unknown"
                integrity = self._save(db, workspace)
                _insert_operation(db, AI_DISPATCH, operation_key, binding, baseline)
                self._before_commit()
                _require_authority(authorized)

            pending.state = "dispatching"
            pending.reserved = True
            self.ai.in_flight = pending
            owns_flight = True
            sent = False
            send_outcome = "not-submitted"

            def authorize(accept=None):
                nonlocal sent, send_outcome
                if sent or self.ai.in_flight is not pending:
                    raise SendDenied
                _require_authority(authorized)
                if self.ai.pending is not pending or pending.state != "dispatching":
                    raise SendDenied
                # Hold cross-connection SQLite writer exclusion across the
                # verified state read and synchronous, non-awaiting submission.
                with closing(self._connect()) as db, immediate(db):
                    durable, actor, durable_key = self._restore(db)
                    persisted = db.execute(
                        "SELECT integrity FROM audit WHERE singleton=1"
                    ).fetchone()
                    if (
                        persisted != (integrity,)
                        or durable_key != key
                        or not pending.matches(durable, principal, baseline)
                        or _replay(db, AI_DISPATCH, operation_key, binding)
                        != (binding, baseline)
                    ):
                        raise SendDenied
                    stored = self.ai.record(durable, preview_id)
                    if (
                        stored != record
                        or actor != approval.actor
                        or pending.approval is not approval
                    ):
                        raise SendDenied
                    checked = pending.controller.authorized_request(
                        pending.preview, pending.approval
                    )
                    if isinstance(checked, Result):
                        raise Rejected(checked.code)
                    if checked != request:
                        raise SendDenied
                    _require_authority(authorized)
                    sent = True
                    send_outcome = "unknown"
                    if accept is not None:
                        accept()
                    send_outcome = (
                        "handed-off"
                        if self.ai.qualification is not None
                        else "submitted-or-partial"
                    )

            result = await self._exchange_ai(request, authorize, pending)
            _require_authority(authorized)
            with closing(self._connect()) as db, immediate(db):
                _require_authority(authorized)
                workspace, _, _ = self._restore(db)
                record = self.ai.record(workspace, preview_id)
                record["send_outcome"] = send_outcome
                if record["status"] == "dispatching":
                    if self.ai.pending is not pending or not pending.matches(
                        workspace, principal, baseline
                    ):
                        result = Result("authorization-changed")
                    self.ai.complete(record, result)
                self._save(db, workspace)
                self._before_commit()
                view = self._view(workspace, baseline, principal)
                _require_authority(authorized)
            pending.state = record["status"]
            pending.approval = None
            if view["ai"]["preview"] and view["ai"]["preview"]["id"] == preview_id:
                view["ai"]["state"] = pending.state
            return view
        except WorkspaceError as error:
            raise _workspace_failure(error) from None
        except (sqlite3.Error, OSError):
            raise WorkflowFailure(
                503,
                "audit-store-unavailable",
                "The audit store is unavailable. Retry safely.",
            ) from None
        except (ValueError, KeyError, TypeError, UnicodeError, RecursionError):
            raise _invalid() from None
        finally:
            if owns_flight:
                self.ai.in_flight = None
                if pending.state == "dispatching" and self.ai.pending is pending:
                    self.ai.clear()

    async def _exchange_ai(self, request, authorize, pending):
        if self.ai.exchange is None:
            return Result("transport-gated")

        def check_authority(accept=None):
            try:
                authorize(accept)
            except WorkflowFailure:
                # Keep local session and durable-binding denials distinct from
                # failures originating in the untrusted provider exchange.
                raise SendDenied from None

        try:
            reply = await self.ai.exchange.send(request, check_authority)
            return pending.controller.parse_authorized_reply(
                pending.preview, pending.approval, reply
            )
        except asyncio.CancelledError:
            if self.ai.pending is pending:
                self.ai.clear()
            raise
        except (SendDenied, WorkflowFailure):
            return Result("authorization-changed")
        except Rejected as error:
            code = str(error)
            return Result(code if code in EXCHANGE_REJECTIONS else "transport-failed")
        except TimeoutError:
            return Result("provider-timeout")
        except Exception:  # noqa: BLE001 - Provider and transport failures may contain secrets.
            return Result("transport-failed")
