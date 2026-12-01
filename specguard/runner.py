"""Disabled local runner controller with an internal port for inert simulations."""

import time
from typing import Protocol

from .baseline import StagedBaseline
from .runner_contract import (
    PREFLIGHT_REASONS,
    STOP_REASONS,
    CleanupProof,
    CleanupRequest,
    Manifest,
    Observation,
    ResourceInventory,
    RunnerDenied,
    is_hex,
)
from .runner_qemu import QemuAdapter
from .runner_store import ApprovalGrant, Attempt, CleanupScope, Recovery, RunnerStore


class RunnerAdapter(Protocol):
    def preflight(self, manifest: Manifest) -> str | None: ...
    def allocation_inventory(
        self, attempt_id: str, manifest: Manifest
    ) -> ResourceInventory: ...
    def start(
        self, attempt_id: str, manifest: Manifest, inventory: ResourceInventory
    ) -> None: ...
    def collect(self, attempt_id: str) -> Observation: ...
    def cleanup(self, request: CleanupRequest) -> CleanupProof | None: ...


def _now_ms():
    return time.time_ns() // 1_000_000


def _require_principal(principal: str):
    if not is_hex(principal, 32):
        raise RunnerDenied("authority-required")


def _require_baseline(baseline: StagedBaseline, manifest: Manifest):
    if (
        type(baseline) is not StagedBaseline
        or type(manifest) is not Manifest
        or (
            baseline.audit_id,
            baseline.id,
            baseline.snapshot.id,
            baseline.snapshot.commit,
        )
        != (
            manifest.audit_id,
            manifest.baseline_id,
            manifest.snapshot_id,
            manifest.commit,
        )
    ):
        raise RunnerDenied("baseline-mismatch")


def _result(observation, limit):
    if (
        type(observation) is not Observation
        or type(observation.reason) is not str
        or type(observation.output) is not bytes
        or (
            observation.reason == "exited"
            and (
                type(observation.exit_status) is not int
                or not 0 <= observation.exit_status <= 255
            )
        )
        or (
            observation.reason != "exited"
            and (
                observation.reason not in STOP_REASONS
                or observation.exit_status is not None
            )
        )
    ):
        return "invalid-result", None, 0, False
    size = len(observation.output)
    if size > limit or observation.reason == "output-limit":
        return "output-limit", None, min(size, limit), True
    return observation.reason, observation.exit_status, size, False


class RunnerController:
    """In-process internal API. Callers supply only an authenticated local principal.

    The application wires no execution routes or adapter. A substitute adapter is used
    in synthetic component tests. It must independently verify cleanup outside the guest.
    """

    def __init__(
        self, store: RunnerStore, adapter: RunnerAdapter | None = None, *, clock=_now_ms
    ):
        self.store = store
        self.adapter = QemuAdapter() if adapter is None else adapter
        self.clock = clock

    def reconcile(self) -> str | None:
        with self.store.lease():
            return self.store.reconcile(self.clock())

    def approve(
        self,
        baseline: StagedBaseline,
        manifest: Manifest,
        principal: str,
        expires_ms: int,
        *,
        decision_id: str,
    ) -> ApprovalGrant:
        _require_principal(principal)
        _require_baseline(baseline, manifest)
        decision = (manifest, principal, self.clock, expires_ms, decision_id)
        prior = self.store.replay_approval(*decision)
        if prior is not None:
            return prior
        try:
            with self.store.lease(wait=True):
                self.store.reconcile(self.clock())
                return self.store.approve(*decision)
        except RunnerDenied as error:
            if error.code == "runner-busy":
                prior = self.store.replay_approval(*decision)
                if prior is not None:
                    return prior
            raise

    def revoke(self, principal: str, approval: str):
        _require_principal(principal)
        if not is_hex(approval, 32):
            raise RunnerDenied("approval-invalid")
        self.store.revoke(approval, principal, self.clock)

    def execute(
        self,
        baseline: StagedBaseline,
        manifest: Manifest,
        principal: str,
        approval: str,
    ) -> Attempt:
        _require_principal(principal)
        _require_baseline(baseline, manifest)
        if not is_hex(approval, 32):
            raise RunnerDenied("approval-invalid")
        with self.store.lease():
            if self.store.reconcile(self.clock()) is not None:
                raise RunnerDenied("cleanup-blocked")
            attempt = self.store.reserve(approval, principal, manifest, self.clock)
            scope = None
            try:
                refusal = self.adapter.preflight(manifest)
                if refusal is not None and (
                    type(refusal) is not str or refusal not in PREFLIGHT_REASONS
                ):
                    refusal = "preflight-failed"
            except Exception:  # noqa: BLE001 - Adapter diagnostics may contain secrets.
                refusal = "preflight-failed"
            if refusal is None:
                try:
                    inventory = self.adapter.allocation_inventory(attempt, manifest)
                    scope = CleanupScope(
                        manifest.digest, inventory, manifest.policy.teardown_seconds
                    )
                except Exception:  # noqa: BLE001 - Reject a missing or failed resource plan.
                    refusal = "allocation-plan-invalid"
            if refusal is not None:
                return self.store.finish(
                    attempt, "approval-consumed", "incomplete", refusal, self.clock()
                )
            if not self.store.progress(
                attempt, "approval-consumed", "launch-intent", self.clock, scope=scope
            ):
                return self.store.finish(
                    attempt,
                    "approval-consumed",
                    "incomplete",
                    "approval-invalid",
                    self.clock(),
                )
            return self._execute_after_intent(attempt, manifest, principal, scope)

    def _execute_after_intent(
        self, attempt: str, manifest: Manifest, principal: str, scope: CleanupScope
    ) -> Attempt:
        before = "launch-intent"
        exit_status, size, truncated = None, 0, False
        try:
            if not self.store.dispatch_fresh(attempt, self.clock):
                reason = "approval-invalid"
            else:
                try:
                    self.adapter.start(attempt, manifest, scope.inventory)
                except Exception:  # noqa: BLE001 - Even a failed start can allocate resources.
                    reason = "startup-failed"
                else:
                    self.store.progress(attempt, before, "running", self.clock)
                    before = "running"
                    try:
                        reason, exit_status, size, truncated = _result(
                            self.adapter.collect(attempt), manifest.policy.output_bytes
                        )
                    except Exception:  # noqa: BLE001 - Adapter diagnostics may contain secrets.
                        reason = "collection-failed"
        finally:
            # Use the committed plan already in memory even if SQLite cannot be read.
            request = self.store.cleanup_request(attempt, principal, scope)
            proof = self._cleanup(request)
        state = "completed" if reason == "exited" else "incomplete"
        return self.store.finish(
            attempt,
            before,
            state,
            reason,
            self.clock(),
            exit_status=exit_status,
            output=size,
            truncated=truncated,
            request=request,
            proof=proof,
        )

    def recover(self, principal: str, attempt: str) -> Recovery:
        _require_principal(principal)
        if not is_hex(attempt, 32):
            raise RunnerDenied("attempt-unknown")
        with self.store.lease():
            if self.store.reconcile(self.clock()) != attempt:
                raise RunnerDenied("attempt-state-invalid")
            scope = self.store.recovery_scope(attempt)
            request = self.store.cleanup_request(
                attempt, principal, scope, recovery=True
            )
            proof = self._cleanup(request)
            return self.store.recover(
                attempt, principal, self.clock(), request=request, proof=proof
            )

    def _cleanup(self, request: CleanupRequest) -> CleanupProof | None:
        try:
            return self.adapter.cleanup(request)
        except Exception:  # noqa: BLE001 - Missing or failed verification has the same effect.
            return None
