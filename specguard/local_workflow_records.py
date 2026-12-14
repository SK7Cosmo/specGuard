"""Versioned JSON records for the local audit store. No executable serialization."""

import base64
import json
import re
from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime
from decimal import Decimal
from hashlib import sha256

from . import adversarial_rules as rules
from . import evidence, specification
from . import static_analysis as analysis
from .baseline import StagedBaseline
from .domain import RevisionRef
from .git_snapshot import Snapshot, SnapshotLocation
from .junit import safe_text

LEGACY_GRAPH = 1
AI_GRAPH = 2
AI_SECTION = 1
MAX_AI_RECORDS = 128
GATED_TRANSPORT = "gated"
FIXTURE_TRANSPORT = "httpx-mock"
PINNED_TRANSPORT = "groq-https"
LIVE_TRANSPORT = "groq-https-standard"

_ATTEMPT_REQUIRED = {
    "id",
    "audit_id",
    "baseline",
    "version",
    "actor",
    "decision",
    "status",
    "decided_at",
    "expiry_policy",
    "approval_deadline",
    "endpoint",
    "endpoint_digest",
    "model",
    "payload_digest",
    "policy",
    "secret_policy",
    "redacted_classes",
    "transport",
    "send_outcome",
    "suggestions",
}
_ATTEMPT_OPTIONAL = {"revoked_at", "reserved_at", "completed_at", "rejections"}
_SUGGESTION_REQUIRED = {
    "id",
    "target",
    "artifact_id",
    "path",
    "start_byte",
    "end_byte",
    "rationale",
    "uncertainty",
    "provenance",
    "state",
}
_HEX_ID = re.compile(r"[a-f0-9]{32}")
_CHECKSUM = re.compile(r"[a-f0-9]{64}")
_CODE = re.compile(r"[a-z][a-z0-9-]{0,63}")


def _shape(record, required, optional=()):
    if type(record) is not dict or not required <= record.keys() <= required.union(
        optional
    ):
        raise ValueError("local-graph-schema")


def _unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("local-graph-schema")
    return result


def _valid_text(value):
    return type(value) is str and bool(value.strip()) and safe_text(value) is not None


def _utc(value):
    return (
        type(value) is str
        and value.endswith("+00:00")
        and datetime.fromisoformat(value).year > 1970
    )


def _validate_suggestion(row, attempt):
    _shape(row, _SUGGESTION_REQUIRED, ("review",))
    target = row["target"]
    _shape(target, {"audit_id", "baseline_id", "object_id", "revision"})
    if (
        not _HEX_ID.fullmatch(row["id"])
        or row["provenance"] != "inferred"
        or row["uncertainty"] not in ("low", "medium", "high")
        or any(
            not _valid_text(row[field])
            for field in ("artifact_id", "path", "rationale")
        )
        or any(type(row[field]) is not int for field in ("start_byte", "end_byte"))
        or not 0 <= row["start_byte"] < row["end_byte"] <= 128 * 1024**2
        or (target["audit_id"], target["baseline_id"])
        != (attempt["audit_id"], attempt["baseline"])
        or not _valid_text(target["object_id"])
        or type(target["revision"]) is not int
        or target["revision"] < 1
    ):
        raise ValueError("local-graph-schema")
    if row["state"] == "awaiting-review" and "review" not in row:
        return
    if row["state"] not in ("confirmed", "rejected"):
        raise ValueError("local-graph-schema")
    review = row["review"]
    _shape(review, {"reviewer", "rationale", "at"})
    if not (
        _valid_text(review["reviewer"])
        and _valid_text(review["rationale"])
        and _utc(review["at"])
    ):
        raise ValueError("local-graph-schema")


def validate_ai_records(attempts, audit_id, revisions):
    if type(attempts) is not list or len(attempts) > MAX_AI_RECORDS:
        raise ValueError("local-graph-schema")
    attempt_ids = set()
    for attempt in attempts:
        _shape(attempt, _ATTEMPT_REQUIRED, _ATTEMPT_OPTIONAL)
        identifier = attempt["id"]
        redactions = attempt["redacted_classes"]
        suggestions = attempt["suggestions"]
        rejections = attempt.get("rejections", [])
        if (
            not _HEX_ID.fullmatch(identifier)
            or identifier in attempt_ids
            or attempt["audit_id"] != audit_id
            or attempt["baseline"] not in revisions
            or type(attempt["version"]) is not int
            or attempt["version"] < 1
            or attempt["decision"] not in ("approve", "decline")
            or attempt["expiry_policy"] != "local-session"
            or attempt["transport"]
            not in (
                GATED_TRANSPORT,
                FIXTURE_TRANSPORT,
                PINNED_TRANSPORT,
                LIVE_TRANSPORT,
            )
            or attempt["send_outcome"]
            not in (
                "not-submitted",
                "unknown",
                "handed-off"
                if attempt["transport"] == LIVE_TRANSPORT
                else "submitted-or-partial",
            )
            or not _CODE.fullmatch(attempt["status"])
            or any(
                not _CHECKSUM.fullmatch(attempt[key])
                for key in ("endpoint_digest", "payload_digest")
            )
            or any(
                not _valid_text(attempt[key])
                for key in ("actor", "model", "endpoint", "policy", "secret_policy")
            )
            or not _utc(attempt["decided_at"])
            or any(
                not _utc(attempt[key])
                for key in ("revoked_at", "reserved_at", "completed_at")
                if key in attempt
            )
            or (
                attempt["approval_deadline"] is not None
                and not _utc(attempt["approval_deadline"])
            )
            or type(redactions) is not tuple
            or any(key not in specification.SECRET_PATTERNS for key in redactions)
            or type(rejections) is not list
            or len(rejections) > 32
            or any(not _CODE.fullmatch(key) for key in rejections)
            or type(suggestions) is not list
            or len(suggestions) > 32
        ):
            raise ValueError("local-graph-schema")
        attempt_ids.add(identifier)
        for suggestion in suggestions:
            _validate_suggestion(suggestion, attempt)
        if len({item["id"] for item in suggestions}) != len(suggestions):
            raise ValueError("local-graph-schema")


_RECORDS = {
    record.__name__: record
    for record in (
        RevisionRef,
        SnapshotLocation,
        StagedBaseline,
        specification.AcceptedSpec,
        specification.Criterion,
        specification.Requirement,
        specification.SourceLocation,
        analysis.StaticAnalysis,
        analysis.Artifact,
        analysis.SourceSpan,
        analysis.TraceLink,
        analysis.GhostFinding,
        analysis.CoverageNotice,
        analysis.UnmatchedReference,
        rules.Bound,
        rules.NumericRule,
        rules.FieldRule,
        rules.CombinedFieldViolation,
        rules.Transition,
        rules.WorkflowRule,
        rules.DocumentedFailure,
        rules.ConfirmedRule,
        rules.DraftCase,
        rules.ApprovedCase,
        rules.CaseTestLink,
        rules.RuleDiagnostic,
        rules.Generation,
        evidence.AuditContext,
        evidence.Clarification,
        evidence._State,
        evidence._Operation,
        evidence._Assessment,
        evidence.AssertionReview,
        evidence.ImportedReport,
        evidence.ImportedResult,
        evidence._BaselineRef,
        evidence.ReportOrigin,
    )
}


@dataclass(frozen=True)
class UnavailablePin:
    commit: str
    tree: str


def encode(value):
    if isinstance(value, (Snapshot, UnavailablePin)):
        # Approved Git data is re-pinned on startup. Its raw objects never enter the audit DB.
        return ["snapshot", value.commit, value.tree]
    if isinstance(value, specification.SpecFormat):
        return ["format", value.value]
    if isinstance(value, bytes):
        return ["bytes", base64.b64encode(value).decode("ascii")]
    if isinstance(value, Decimal):
        return ["decimal", str(value)]
    if isinstance(value, frozenset):
        return ["set", *sorted(value)]
    if isinstance(value, tuple):
        return ["tuple", *map(encode, value)]
    if isinstance(value, list):
        return ["list", *map(encode, value)]
    if isinstance(value, dict):
        return ["map", *([key, encode(item)] for key, item in value.items())]
    if is_dataclass(value) and type(value) in _RECORDS.values():
        return [
            "record",
            type(value).__name__,
            *(
                [field.name, encode(getattr(value, field.name))]
                for field in fields(value)
                if field.init
            ),
        ]
    if value is None or type(value) in (str, bool, int):
        return value
    raise ValueError("unsupported-local-record")


def decode(value, snapshots):
    if not isinstance(value, list):
        return value
    tag, *items = value
    if tag == "snapshot":
        commit, tree = items
        snapshot = snapshots.get(commit)
        if snapshot is not None and snapshot.tree == tree:
            return snapshot
        return UnavailablePin(commit, tree)
    if tag == "format":
        return specification.SpecFormat(*items)
    if tag == "bytes":
        return base64.b64decode(*items, validate=True)
    if tag == "decimal":
        return Decimal(*items)
    if tag == "set":
        return frozenset(items)
    if tag == "tuple":
        return tuple(decode(item, snapshots) for item in items)
    if tag == "list":
        return [decode(item, snapshots) for item in items]
    if tag == "map":
        return _unique_fields([(key, decode(item, snapshots)) for key, item in items])
    if tag == "record":
        name, *attributes = items
        record = _RECORDS[name](
            **_unique_fields(
                [(key, decode(item, snapshots)) for key, item in attributes]
            )
        )
        if isinstance(record, specification.AcceptedSpec) and (
            sha256(record.original).hexdigest() != record.sha256
        ):
            raise ValueError("accepted-source-integrity")
        return record
    raise ValueError("unsupported-local-record")


def serialize(value):
    return json.dumps(encode(value), ensure_ascii=True, separators=(",", ":")).encode(
        "ascii"
    )


def deserialize(payload, snapshots):
    return decode(json.loads(payload), snapshots)


def load_graph(
    payload, snapshots, graph_version, audit_id, *, allow_g5_migration=False
):
    document = json.loads(payload, object_pairs_hook=_unique_fields)
    if graph_version == AI_GRAPH:
        _shape(document, {"graph_schema", "ai_schema", "record", "ai_attempts"})
        if (
            type(document["graph_schema"]) is not int
            or type(document["ai_schema"]) is not int
            or (document["graph_schema"], document["ai_schema"])
            != (AI_GRAPH, AI_SECTION)
        ):
            raise ValueError("local-graph-schema")
        record = decode(document["record"], snapshots)
        attempts = decode(document["ai_attempts"], snapshots)
        if not attempts:
            raise ValueError("local-graph-schema")
    elif graph_version == LEGACY_GRAPH:
        if type(document) is not list or not document or document[0] != "tuple":
            raise ValueError("local-graph-schema")
        record = decode(document, snapshots)
        attempts = []
        if len(record) == 7 and allow_g5_migration:
            record, attempts = record[:6], record[6]
            if type(attempts) is not list or len(attempts) > MAX_AI_RECORDS:
                raise ValueError("local-graph-schema")
            for attempt in attempts:
                _shape(
                    attempt,
                    _ATTEMPT_REQUIRED - {"approval_deadline", "send_outcome"},
                    _ATTEMPT_OPTIONAL,
                )
                attempt["approval_deadline"] = None
                attempt["send_outcome"] = (
                    "unknown" if "reserved_at" in attempt else "not-submitted"
                )
    else:
        raise ValueError("local-graph-schema")
    if (
        type(record) is not tuple
        or len(record) != 6
        or type(record[1]) is not int
        or type(record[2]) is not dict
        or record[0] not in record[2]
    ):
        raise ValueError("local-graph-schema")
    validate_ai_records(attempts, audit_id, record[2])
    return record, attempts


def save_graph(record, attempts):
    if not attempts:
        return serialize(record)
    document = {
        "graph_schema": AI_GRAPH,
        "ai_schema": AI_SECTION,
        "record": encode(record),
        "ai_attempts": encode(attempts),
    }
    return json.dumps(document, ensure_ascii=True, separators=(",", ":")).encode(
        "ascii"
    )
