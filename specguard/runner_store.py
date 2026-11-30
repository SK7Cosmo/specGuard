"""SQLite authority, lifecycle and audit records for the inactive runner."""

import errno
import hashlib
import json
import os
import sqlite3
import stat
import time
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import local
from uuid import uuid4

from .runner_contract import (
    PREFLIGHT_REASONS,
    STOP_REASONS,
    CleanupProof,
    CleanupRequest,
    Manifest,
    ResourceInventory,
    RunnerDenied,
    is_hex,
    metadata_safe,
)
from .storage import immediate, inspect_schema, migrate, require_runner_schema

_ACTIVE = """
    SELECT a.id, a.state, a.approval_id, p.principal, a.manifest, p.manifest_digest
    FROM runner_attempts a LEFT JOIN runner_approvals p ON p.id = a.approval_id
    WHERE a.state IN ('approval-consumed', 'launch-intent', 'running', 'cleanup-blocked')
"""
MAX_APPROVAL_MS = 8 * 60 * 60 * 1000
_PRELAUNCH_FAILURES = PREFLIGHT_REASONS | {
    "preflight-failed",
    "approval-invalid",
    "allocation-plan-invalid",
}
_LAUNCH_FAILURES = STOP_REASONS | {
    "collection-failed",
    "invalid-result",
}


@dataclass(frozen=True, slots=True)
class ApprovalGrant:
    id: str
    state: str


@dataclass(frozen=True, slots=True)
class CleanupScope:
    environment_id: str
    inventory: ResourceInventory
    teardown_seconds: int

    @property
    def payload(self):
        return json.dumps(
            [
                self.environment_id,
                self.inventory.inventory_id,
                self.inventory.resources,
                self.teardown_seconds,
            ],
            separators=(",", ":"),
        ).encode("ascii")

    def __post_init__(self):
        if (
            not is_hex(self.environment_id, 64)
            or type(self.inventory) is not ResourceInventory
            or type(self.teardown_seconds) is not int
            or not 1 <= self.teardown_seconds <= 30
        ):
            raise ValueError("Invalid cleanup scope")


@dataclass(frozen=True, slots=True)
class Attempt:
    id: str
    approval_id: str
    manifest_digest: str
    state: str
    reason: str | None
    started_ms: int | None
    finished_ms: int | None
    exit_status: int | None
    output_bytes: int
    truncated: bool


@dataclass(frozen=True, slots=True)
class Recovery:
    """Acknowledgment of committed cleanup, independent of result admissibility."""

    id: str
    state: str = "recovered"


@dataclass(frozen=True, slots=True)
class AuditEvent:
    approval_id: str
    attempt_id: str | None
    principal: str
    kind: str
    reason: str | None
    at_ms: int
    manifest_digest: str | None


def _event(db, approval, attempt, principal, kind, now, reason=None):
    if type(now) is not int or not metadata_safe(
        *(v for v in (approval, attempt, principal, kind, reason) if v is not None)
    ):
        raise RunnerDenied("metadata-unavailable")
    db.execute(
        """INSERT INTO runner_events
        (approval_id, attempt_id, principal, kind, reason, at_ms) VALUES (?, ?, ?, ?, ?, ?)""",
        (approval, attempt, principal, kind, reason, now),
    )


def _invalidate_pending(db, now):
    for approval, principal in db.execute(
        "SELECT id, principal FROM runner_approvals WHERE state='approved' ORDER BY id"
    ):
        _event(
            db,
            approval,
            None,
            principal,
            "approval-invalidated",
            now,
            "cleanup-unverified",
        )
    db.execute("UPDATE runner_approvals SET state = 'revoked' WHERE state = 'approved'")


def _require_manifest(manifest, digest):
    try:
        return Manifest.verified(manifest, digest)
    except RunnerDenied:
        raise RunnerDenied("storage-unavailable") from None


def _scope_digest(attempt, payload):
    return hashlib.sha256(attempt.encode("ascii") + b"\0" + payload).hexdigest()


def _history_issue(payload, digest, baseline, output):
    try:
        manifest = Manifest.verified(payload, digest)
    except RunnerDenied:
        return "manifest-integrity-failed"
    if (
        manifest.audit_id,
        manifest.baseline_id,
        manifest.snapshot_id,
        manifest.commit,
    ) != (
        baseline.audit_id,
        baseline.id,
        baseline.snapshot.id,
        baseline.snapshot.commit,
    ):
        return "manifest-integrity-failed"
    if type(output) is not int or not 0 <= output <= manifest.policy.output_bytes:
        return "result-policy-invalid"
    return None


def _decision_digest(manifest, principal, expires, decision_id):
    if (
        not is_hex(principal, 32)
        or not is_hex(decision_id, 32)
        or type(expires) is not int
        or type(manifest) is not Manifest
    ):
        raise RunnerDenied("approval-invalid")
    _require_manifest(manifest.canonical_bytes, manifest.digest)
    request = json.dumps(
        [principal, manifest.digest, expires], separators=(",", ":")
    ).encode("ascii")
    return hashlib.sha256(request).hexdigest()


def _prior_approval(db, audit, decision, digest, now):
    prior = db.execute(
        """SELECT d.request_digest, p.id, p.state, p.issued_ms, p.expires_ms
        FROM runner_decisions d JOIN runner_approvals p ON p.id = d.approval_id
        WHERE d.audit_id = ? AND d.decision_id = ?""",
        (audit, decision),
    ).fetchone()
    if prior is None:
        return None
    saved_digest, grant, state, issued, expiry = prior
    if saved_digest != digest:
        raise RunnerDenied("approval-conflict")
    if state == "approved" and not issued <= now < expiry:
        state = "expired"
    return ApprovalGrant(grant, state)


class RunnerStore:
    """One provisioned local WAL database and its process-lock sidecar."""

    def __init__(self, path: Path):
        self.path = Path(path).resolve()
        self.lock_path = self.path.with_name(self.path.name + ".runner-lock")
        self._owner = local()

    @classmethod
    def initialize(cls, path: Path):
        """Explicit controlled provisioning. Normal opens never create a database or lock."""
        store = cls(path)
        try:
            with closing(sqlite3.connect(store.path, timeout=2)) as db:
                if inspect_schema(db) < 2:
                    store.lock_path.touch(exist_ok=True)
                with store.lease():
                    migrate(db, runner=True)
                    require_runner_schema(db)
        except (sqlite3.Error, OSError, ValueError):
            raise RunnerDenied("storage-unavailable") from None
        return store

    @contextmanager
    def lease(self, *, wait=False):
        """Hold process and thread ownership across intent, dispatch and cleanup."""
        try:
            if not stat.S_ISREG(self.lock_path.lstat().st_mode):
                raise OSError("invalid runner lock")
            handle = self.lock_path.open("r+b")
        except OSError:
            raise RunnerDenied("storage-unavailable") from None
        with handle:
            deadline = time.monotonic() + 2
            while True:
                try:
                    if os.name == "nt":
                        import msvcrt

                        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl

                        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError as error:
                    if error.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                        raise RunnerDenied("storage-unavailable") from None
                    if not wait or time.monotonic() >= deadline:
                        raise RunnerDenied("runner-busy") from None
                    time.sleep(0.01)
            self._owner.held = True
            self._owner.cleanup = None
            self._owner.intent = None
            try:
                yield
            finally:
                self._owner.held = False
                self._owner.cleanup = None
                self._owner.intent = None

    def _require_lease(self):
        if not getattr(self._owner, "held", False):
            raise RunnerDenied("runner-lease-required")

    @contextmanager
    def _db(self):
        try:
            with closing(
                sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=2)
            ) as db:
                require_runner_schema(db)
                yield db
        except (sqlite3.Error, OSError, ValueError):
            raise RunnerDenied("storage-unavailable") from None

    def replay_approval(self, manifest, principal, clock, expires, decision_id):
        digest = _decision_digest(manifest, principal, expires, decision_id)
        with self._db() as db:
            return _prior_approval(db, manifest.audit_id, decision_id, digest, clock())

    def approve(
        self, manifest: Manifest, principal: str, clock, expires: int, decision_id: str
    ) -> ApprovalGrant:
        self._require_lease()
        request_digest = _decision_digest(manifest, principal, expires, decision_id)
        with self._db() as db, immediate(db):
            now = clock()
            prior = _prior_approval(
                db, manifest.audit_id, decision_id, request_digest, now
            )
            if prior is not None:
                return prior
            if db.execute(_ACTIVE).fetchone() is not None:
                raise RunnerDenied("cleanup-blocked")
            if not now < expires <= now + MAX_APPROVAL_MS:
                raise RunnerDenied("approval-invalid")
            pending = db.execute(
                "SELECT count(*) FROM runner_approvals WHERE state = 'approved' AND expires_ms > ?",
                (now,),
            ).fetchone()[0]
            if pending >= 128:
                raise RunnerDenied("approval-limit")
            approval = uuid4().hex
            db.execute(
                """INSERT INTO runner_approvals
                (id, principal, audit_id, baseline_id, manifest_digest, issued_ms, expires_ms, state)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'approved')""",
                (
                    approval,
                    principal,
                    manifest.audit_id,
                    manifest.baseline_id,
                    manifest.digest,
                    now,
                    expires,
                ),
            )
            db.execute(
                "INSERT INTO runner_decisions VALUES (?, ?, ?, ?)",
                (manifest.audit_id, decision_id, request_digest, approval),
            )
            _event(db, approval, None, principal, "approved", now)
        return ApprovalGrant(approval, "approved")

    def revoke(self, approval: str, principal: str, clock):
        with self._db() as db, immediate(db):
            pre_intent = db.execute(
                "SELECT id FROM runner_attempts WHERE approval_id = ? AND state = 'approval-consumed'",
                (approval,),
            ).fetchone()
            updated = db.execute(
                """UPDATE runner_approvals SET
                    state = CASE WHEN state = 'approved' THEN 'revoked' ELSE state END,
                    revoked_before_intent = ?
                WHERE id = ? AND principal = ?
                AND (state = 'approved' OR (state = 'consumed' AND revoked_before_intent = 0 AND ?))""",
                (pre_intent is not None, approval, principal, pre_intent is not None),
            )
            if updated.rowcount != 1:
                raise RunnerDenied("approval-invalid")
            _event(
                db,
                approval,
                pre_intent[0] if pre_intent else None,
                principal,
                "revoked",
                clock(),
            )

    def reserve(self, approval: str, principal: str, manifest: Manifest, clock) -> str:
        self._require_lease()
        if type(manifest) is not Manifest or not is_hex(principal, 32):
            raise RunnerDenied("approval-invalid")
        _require_manifest(manifest.canonical_bytes, manifest.digest)
        attempt = uuid4().hex
        with self._db() as db, immediate(db):
            now = clock()
            updated = db.execute(
                """UPDATE runner_approvals SET state = 'consumed'
                WHERE id = ? AND principal = ? AND audit_id = ? AND baseline_id = ?
                AND manifest_digest = ? AND issued_ms <= ? AND expires_ms > ? AND state = 'approved'""",
                (
                    approval,
                    principal,
                    manifest.audit_id,
                    manifest.baseline_id,
                    manifest.digest,
                    now,
                    now,
                ),
            )
            if updated.rowcount != 1:
                raise RunnerDenied("approval-invalid")
            db.execute(
                """INSERT INTO runner_attempts (id, approval_id, manifest, state)
                VALUES (?, ?, ?, 'approval-consumed')""",
                (attempt, approval, manifest.canonical_bytes),
            )
            _event(db, approval, attempt, principal, "approval-consumed", now)
        return attempt

    def progress(
        self, attempt: str, before: str, after: str, clock, *, scope=None
    ) -> bool:
        self._require_lease()
        if (before, after) not in {
            ("approval-consumed", "launch-intent"),
            ("launch-intent", "running"),
        } or (
            type(scope) is not CleanupScope
            if after == "launch-intent"
            else scope is not None
        ):
            raise RunnerDenied("attempt-state-invalid")
        with self._db() as db, immediate(db):
            approval, principal, manifest = self._authority(db, attempt, before)
            now = clock()
            if scope is not None:
                eligible = db.execute(
                    """SELECT 1 FROM runner_approvals WHERE id = ? AND manifest_digest = ?
                    AND revoked_before_intent = 0 AND issued_ms <= ? AND expires_ms > ?""",
                    (approval, scope.environment_id, now, now),
                ).fetchone()
                if eligible is None:
                    return False
                if (
                    scope.teardown_seconds != manifest.policy.teardown_seconds
                    or not metadata_safe(scope.payload)
                ):
                    raise RunnerDenied("allocation-plan-invalid")
                db.execute(
                    "INSERT INTO runner_cleanup_scopes (attempt_id, scope, digest) VALUES (?, ?, ?)",
                    (attempt, scope.payload, _scope_digest(attempt, scope.payload)),
                )
            else:
                self._scope(db, attempt)
            db.execute(
                "UPDATE runner_attempts SET state = ?, started_ms = ? WHERE id = ?",
                (after, now if after == "running" else None, attempt),
            )
            _event(db, approval, attempt, principal, after, now)
        if scope is not None:
            self._owner.intent = (attempt, scope)
        return True

    def dispatch_fresh(self, attempt, clock):
        self._require_lease()
        with self._db() as db, immediate(db):
            approval, _, _ = self._authority(db, attempt, "launch-intent")
            issued, expires, revoked = db.execute(
                "SELECT issued_ms, expires_ms, revoked_before_intent FROM runner_approvals WHERE id = ?",
                (approval,),
            ).fetchone()
            if revoked or not issued <= clock() < expires:
                return False
        return issued <= clock() < expires

    @staticmethod
    def _scope(db, attempt):
        row = db.execute(
            """SELECT s.scope, s.digest, p.manifest_digest, a.manifest FROM runner_cleanup_scopes s
            JOIN runner_attempts a ON a.id = s.attempt_id
            JOIN runner_approvals p ON p.id = a.approval_id WHERE s.attempt_id = ?""",
            (attempt,),
        ).fetchone()
        if row is None:
            raise RunnerDenied("cleanup-unverified")
        payload, digest, manifest_digest, manifest_bytes = row
        manifest = _require_manifest(manifest_bytes, manifest_digest)
        if not metadata_safe(payload) or _scope_digest(attempt, payload) != digest:
            raise RunnerDenied("cleanup-unverified")
        try:
            environment, domain, resources, seconds = json.loads(payload)
            scope = CleanupScope(
                environment, ResourceInventory(domain, tuple(resources)), seconds
            )
        except (TypeError, ValueError):
            raise RunnerDenied("cleanup-unverified") from None
        if (
            scope.payload != payload
            or scope.environment_id != manifest_digest
            or scope.teardown_seconds != manifest.policy.teardown_seconds
        ):
            raise RunnerDenied("cleanup-unverified")
        return scope

    def recovery_scope(self, attempt):
        self._require_lease()
        with self._db() as db:
            self._authority(db, attempt, "cleanup-blocked")
            return self._scope(db, attempt)

    def cleanup_request(self, attempt, principal, scope, *, recovery=False):
        self._require_lease()
        self._owner.cleanup = None
        if not is_hex(principal, 32) or type(scope) is not CleanupScope:
            raise RunnerDenied("cleanup-unverified")
        if recovery:
            with self._db() as db, immediate(db):
                self._authority(db, attempt, "cleanup-blocked")
                committed = self._scope(db, attempt)
                if scope != committed:
                    raise RunnerDenied("cleanup-unverified")
                issued = time.monotonic()
        else:
            if self._owner.intent != (attempt, scope):
                raise RunnerDenied("cleanup-unverified")
            issued = time.monotonic()
        request = CleanupRequest(
            attempt,
            scope.environment_id,
            scope.inventory,
            principal,
            "recovery" if recovery else "initial",
            uuid4().hex,
            issued + scope.teardown_seconds,
        )
        self._owner.cleanup = (request, issued)
        return request

    def _record_cleanup(self, db, attempt, principal, phase, request, proof):
        scope = self._scope(db, attempt)
        pending = self._owner.cleanup
        self._owner.cleanup = None
        if (
            type(request) is not CleanupRequest
            or pending is None
            or pending[0] is not request
            or (request.attempt_id, request.principal, request.phase)
            != (attempt, principal, phase)
            or (request.environment_id, request.inventory)
            != (scope.environment_id, scope.inventory)
            or request.deadline != pending[1] + scope.teardown_seconds
            or not pending[1] <= time.monotonic() < request.deadline
            or type(proof) is not CleanupProof
            or proof.processes_absent is not True
            or proof.allocations_absent is not True
            or type(proof.resources) is not tuple
            or len(proof.resources) != len(scope.inventory.resources)
            or not metadata_safe(
                proof.attempt_id,
                proof.environment_id,
                proof.inventory_id,
                *proof.resources,
                proof.principal,
                proof.phase,
                proof.challenge,
                proof.evidence_id,
            )
            or (
                proof.attempt_id,
                proof.environment_id,
                proof.inventory_id,
                proof.resources,
                proof.principal,
                proof.phase,
                proof.challenge,
            )
            != (
                attempt,
                scope.environment_id,
                scope.inventory.inventory_id,
                scope.inventory.resources,
                principal,
                phase,
                request.challenge,
            )
            or not is_hex(proof.evidence_id, 64)
        ):
            return False
        return (
            db.execute(
                """UPDATE runner_cleanup_scopes SET evidence_id = ? WHERE attempt_id = ? AND evidence_id IS NULL
            AND NOT EXISTS (SELECT 1 FROM runner_cleanup_scopes WHERE evidence_id = ?)""",
                (proof.evidence_id, attempt, proof.evidence_id),
            ).rowcount
            == 1
        )

    def finish(
        self,
        attempt,
        before,
        state,
        reason,
        now,
        *,
        exit_status=None,
        output=0,
        truncated=False,
        request=None,
        proof=None,
    ):
        self._require_lease()
        prelaunch = before == "approval-consumed"
        if (
            before not in {"approval-consumed", "launch-intent", "running"}
            or (
                prelaunch
                and (
                    state != "incomplete"
                    or reason not in _PRELAUNCH_FAILURES
                    or output != 0
                    or truncated
                    or request is not None
                    or proof is not None
                )
            )
            or (not prelaunch and type(request) is not CleanupRequest)
            or (
                before == "running"
                and (state, reason) != ("completed", "exited")
                and (state != "incomplete" or reason not in _LAUNCH_FAILURES)
            )
            or (
                before == "launch-intent"
                and (
                    state == "completed"
                    or state != "incomplete"
                    or reason not in {"startup-failed", "approval-invalid"}
                    or output != 0
                )
            )
            or (
                state == "completed"
                and (type(exit_status) is not int or not 0 <= exit_status <= 255)
            )
            or (state != "completed" and exit_status is not None)
            or type(output) is not int
            or not 0 <= output <= 10485760
            or type(truncated) is not bool
            or truncated != (reason == "output-limit")
        ):
            raise RunnerDenied("attempt-state-invalid")
        with self._db() as db, immediate(db):
            approval, principal, manifest = self._authority(db, attempt, before)
            if output > manifest.policy.output_bytes:
                raise RunnerDenied("attempt-state-invalid")
            if not prelaunch and not self._record_cleanup(
                db, attempt, principal, "initial", request, proof
            ):
                state, reason, exit_status = (
                    "cleanup-blocked",
                    "cleanup-unverified",
                    None,
                )
            db.execute(
                """UPDATE runner_attempts SET state = ?, reason = ?, finished_ms = ?, exit_status = ?,
                output_bytes = ?, truncated = ? WHERE id = ?""",
                (state, reason, now, exit_status, output, truncated, attempt),
            )
            _event(db, approval, attempt, principal, state, now, reason)
            if state == "cleanup-blocked":
                _invalidate_pending(db, now)
        return self.attempt(attempt)

    def reconcile(self, now: int) -> str | None:
        """Reconcile abandoned active attempts while holding the process lease."""
        self._require_lease()
        with self._db() as db, immediate(db):
            active = db.execute(_ACTIVE).fetchone()
            if active is None:
                return None
            attempt, before, approval, principal, manifest, digest = active
            _require_manifest(manifest, digest)
            if before == "cleanup-blocked":
                return attempt
            state, reason = (
                ("incomplete", "interrupted-before-launch")
                if before == "approval-consumed"
                else ("cleanup-blocked", "interrupted-after-intent")
            )
            db.execute(
                "UPDATE runner_attempts SET state = ?, reason = ?, finished_ms = ? WHERE id = ?",
                (state, reason, now, attempt),
            )
            _event(db, approval, attempt, principal, state, now, reason)
            if state == "cleanup-blocked":
                _invalidate_pending(db, now)
                return attempt
            return None

    def recover(
        self, attempt: str, principal: str, now: int, *, request=None, proof=None
    ) -> Recovery:
        self._require_lease()
        with self._db() as db, immediate(db):
            approval, _, _ = self._authority(db, attempt, "cleanup-blocked")
            if not self._record_cleanup(
                db, attempt, principal, "recovery", request, proof
            ):
                raise RunnerDenied("cleanup-unverified")
            _invalidate_pending(db, now)
            db.execute(
                "UPDATE runner_attempts SET state = 'recovered' WHERE id = ?",
                (attempt,),
            )
            _event(
                db, approval, attempt, principal, "recovered", now, "cleanup-verified"
            )
        return Recovery(attempt)

    def attempt(self, attempt: str) -> Attempt:
        with self._db() as db:
            row = db.execute(
                """SELECT a.manifest, a.id, a.approval_id, p.manifest_digest, a.state, a.reason,
                a.started_ms, a.finished_ms, a.exit_status, a.output_bytes, a.truncated
                FROM runner_attempts a JOIN runner_approvals p ON p.id = a.approval_id WHERE a.id = ?""",
                (attempt,),
            ).fetchone()
            if row is None:
                raise RunnerDenied("attempt-unknown")
            manifest, *values = row
            policy = _require_manifest(manifest, values[2]).policy
            if not 0 <= values[-2] <= policy.output_bytes:
                raise RunnerDenied("result-policy-invalid")
            if not metadata_safe(*(v for v in values if type(v) is str)):
                raise RunnerDenied("metadata-unavailable")
            return Attempt(*values[:-1], bool(values[-1]))

    def events(self, baseline) -> tuple[AuditEvent, ...]:
        events = []
        integrity = {}
        reported = set()
        with self._db() as db:
            rows = db.execute(
                """SELECT e.approval_id, e.attempt_id, e.principal, e.kind, e.reason, e.at_ms,
                p.manifest_digest, a.manifest, a.output_bytes
                FROM runner_events e JOIN runner_approvals p ON p.id = e.approval_id
                LEFT JOIN runner_attempts a ON a.id = e.attempt_id AND a.approval_id = e.approval_id
                WHERE p.audit_id = ? AND p.baseline_id = ? ORDER BY e.id""",
                (baseline.audit_id, baseline.id),
            )
            for (
                approval,
                attempt,
                principal,
                kind,
                reason,
                at_ms,
                digest,
                manifest,
                output,
            ) in rows:
                if not metadata_safe(
                    *(
                        v
                        for v in (approval, attempt, principal, kind, reason, digest)
                        if v is not None
                    )
                ):
                    raise RunnerDenied("metadata-unavailable")
                if attempt is not None:
                    key = (approval, attempt)
                    if key not in integrity:
                        integrity[key] = _history_issue(
                            manifest, digest, baseline, output
                        )
                    if integrity[key]:
                        if key not in reported:
                            events.append(
                                AuditEvent(
                                    approval,
                                    attempt,
                                    principal,
                                    "attempt-altered",
                                    integrity[key],
                                    at_ms,
                                    None,
                                )
                            )
                            reported.add(key)
                        continue
                events.append(
                    AuditEvent(
                        approval, attempt, principal, kind, reason, at_ms, digest
                    )
                )
        return tuple(events)

    @staticmethod
    def _authority(db, attempt, state):
        row = db.execute(
            """SELECT a.approval_id, p.principal, a.manifest, p.manifest_digest, p.audit_id, p.baseline_id
            FROM runner_attempts a JOIN runner_approvals p ON p.id = a.approval_id
            WHERE a.id = ? AND a.state = ? AND p.state = 'consumed'""",
            (attempt, state),
        ).fetchone()
        if row is None:
            raise RunnerDenied("attempt-state-invalid")
        approval, principal, payload, digest, audit, baseline = row
        manifest = _require_manifest(payload, digest)
        if (manifest.audit_id, manifest.baseline_id) != (audit, baseline):
            raise RunnerDenied("storage-unavailable")
        return approval, principal, manifest
