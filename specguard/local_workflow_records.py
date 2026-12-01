"""Versioned JSON records for the local audit store. No executable serialization."""

import base64
import json
from dataclasses import dataclass, fields, is_dataclass
from decimal import Decimal
from hashlib import sha256

from . import adversarial_rules as rules
from . import evidence, specification
from . import static_analysis as analysis
from .baseline import StagedBaseline
from .domain import RevisionRef
from .git_snapshot import Snapshot, SnapshotLocation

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
        return {key: decode(item, snapshots) for key, item in items}
    if tag == "record":
        name, *attributes = items
        record = _RECORDS[name](
            **{key: decode(item, snapshots) for key, item in attributes}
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
