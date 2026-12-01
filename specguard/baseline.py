"""Deterministic identity for staged, deliberately inactive audit inputs."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from .domain import RevisionRef
from .git_snapshot import Snapshot
from .specification import AcceptedSpec


@dataclass(frozen=True)
class StagedBaseline:
    audit_id: str
    id: str
    specification: AcceptedSpec = field(repr=False)
    snapshot: Snapshot = field(repr=False)
    _requirement_ids: frozenset[str] = field(repr=False)
    _criterion_ids: frozenset[str] = field(repr=False)
    _semantic_revisions: dict[str, int] = field(default_factory=dict, repr=False)

    def requirement_ref(self, requirement_id: str) -> RevisionRef:
        if requirement_id not in self._requirement_ids:
            raise ValueError("Unknown staged requirement")
        return RevisionRef(
            self.audit_id,
            self.id,
            requirement_id,
            self._semantic_revisions.get(requirement_id, 1),
        )

    def criterion_ref(self, criterion_id: str) -> RevisionRef:
        if criterion_id not in self._criterion_ids:
            raise ValueError("Unknown staged criterion")
        return RevisionRef(
            self.audit_id,
            self.id,
            criterion_id,
            self._semantic_revisions.get(criterion_id, 1),
        )


def stage_baseline(
    audit_id: str, specification: AcceptedSpec, snapshot: Snapshot
) -> StagedBaseline:
    if type(audit_id) is not str or not audit_id.strip():
        raise ValueError("Invalid audit identity")
    if not isinstance(specification, AcceptedSpec) or not isinstance(
        snapshot, Snapshot
    ):
        raise TypeError("Both staged inputs must pass their boundary checks")
    identity = json.dumps(
        ["staged-baseline-v1", audit_id, specification.id, snapshot.id],
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode("ascii")
    return StagedBaseline(
        audit_id,
        hashlib.sha256(identity).hexdigest(),
        specification,
        snapshot,
        frozenset(item.id for item in specification.requirements),
        frozenset(
            item.id
            for requirement in specification.requirements
            for item in requirement.criteria
        ),
    )
