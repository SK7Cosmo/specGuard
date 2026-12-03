"""Independent SG-R033–R036 and SG-R016 component expectations."""

import hashlib
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from specguard.baseline import stage_baseline
from specguard.evidence import AuditContext, ControlledEvidenceVault, EvidenceStore
from specguard.git_snapshot import Snapshot
from specguard.runner import RunnerController
from specguard.runner_contract import (
    CleanupProof,
    Invocation,
    Manifest,
    Observation,
    ResourceInventory,
    RunnerDenied,
)
from specguard.runner_qemu import ApprovedImage, QemuAdapter, QemuInventory
from specguard.runner_store import CleanupScope, RunnerStore
from specguard.session import Session
from specguard.specification import SpecFormat, stage_specification
from specguard.static_analysis import analyze_staged_snapshot
from specguard.storage import (
    _RUNNER_SCHEMA_V2,
    _RUNNER_SCHEMA_V3,
    _RUNNER_SCHEMA_V4,
    APPLICATION_ID,
    migrate,
)

PRINCIPAL = "1" * 32
OTHER = "2" * 32
IMAGE = "3" * 64
INVOCATION = Invocation("/usr/bin/pytest", ("tests/test_smoke.py", "-q"))


def baseline(commit="a", audit="fixture-audit"):
    spec = stage_specification(
        b"## SG-R033\nApprove once.\n### SG-R033-AC01\nDeny replay.\n",
        SpecFormat.MARKDOWN,
    )
    return stage_baseline(
        audit, spec, Snapshot(commit * 40, "b" * 40, {}, {}, frozenset())
    )


class Crash(BaseException):
    pass


class FakeAdapter:
    def __init__(self):
        self.calls = []
        self.cleanup_ok = True
        self.domain = "fixture-host"
        self.reply = Observation("exited", 0, b"fixture output")

    def preflight(self, manifest):
        self.calls.append("preflight")

    def allocation_inventory(self, attempt_id, manifest):
        return ResourceInventory(
            self.domain, (f"{attempt_id}.disk", f"{attempt_id}.process")
        )

    def start(self, attempt_id, manifest, inventory):
        self.calls.append(("start", attempt_id))

    def collect(self, attempt_id):
        self.calls.append("collect")
        return self.reply

    def cleanup(self, request):
        self.calls.append("verify")
        resources = self.allocation_inventory(request.attempt_id, None).resources
        return CleanupProof(
            request.attempt_id,
            self.cleanup_ok,
            self.cleanup_ok,
            request.environment_id,
            self.domain,
            resources,
            request.principal,
            request.phase,
            request.challenge,
            request.challenge * 2,
        )


class RunnerTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / "local.db"
        self.base = baseline()
        self.manifest = Manifest.for_baseline(self.base, INVOCATION, IMAGE)
        self.store = RunnerStore.initialize(self.path)
        self.adapter = FakeAdapter()
        self.now = 1000
        self.controller = self.make_controller()

    def make_controller(self):
        return RunnerController(
            RunnerStore(self.path), self.adapter, clock=lambda: self.now
        )

    def approve(self, manifest=None):
        return self.controller.approve(
            self.base,
            manifest or self.manifest,
            PRINCIPAL,
            2000,
            decision_id=uuid4().hex,
        ).id

    def execute(self, approval, manifest=None, principal=PRINCIPAL, current=None):
        return self.controller.execute(
            current or self.base, manifest or self.manifest, principal, approval
        )

    def denied(self, code, fn, *args, **kwargs):
        with self.assertRaises(RunnerDenied) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def test_manifest_fixes_invocation_baseline_and_resource_policy(self):
        self.assertEqual(self.manifest.commit, "a" * 40)
        self.assertEqual(
            self.manifest.policy.values,
            (600, 1, 2147483648, 128, 2147483648, 10485760, 30, 1),
        )
        with self.assertRaises(FrozenInstanceError):
            self.manifest.image_digest = "4" * 64
        self.assertNotEqual(
            replace(self.manifest, image_digest="4" * 64).digest, self.manifest.digest
        )
        for invocation in (
            ("/bin/sh", ("-c",)),
            ("pytest", ()),
            ("/usr/bin/pytest", (";whoami",)),
            ("/usr/bin/pytest", ("$(whoami)",)),
            ("/usr/bin/pytest", ("../../secrets",)),
            ("/usr/bin/pytest", ("--password", "fixture")),
        ):
            with self.subTest(invocation=invocation), self.assertRaises(ValueError):
                Invocation(*invocation)

    def test_consumes_once_and_history_survives_reopen(self):
        approval = self.approve()
        attempt = self.execute(approval)
        self.assertEqual(
            (attempt.state, attempt.reason, attempt.exit_status),
            ("completed", "exited", 0),
        )
        self.assertEqual(attempt.output_bytes, 14)
        self.assertEqual(attempt.manifest_digest, self.manifest.digest)
        self.assertEqual(self.store.attempt(attempt.id), attempt)
        self.controller = self.make_controller()
        self.denied("approval-invalid", self.execute, approval)
        events = self.store.events(self.base)
        self.assertEqual(
            [event.kind for event in events],
            ["approved", "approval-consumed", "launch-intent", "running", "completed"],
        )
        self.assertTrue(all(event.principal == PRINCIPAL for event in events))
        self.assertEqual(self.store.events(baseline(audit="other")), ())
        self.assertEqual(self.store.events(baseline(commit="c")), ())
        self.assertNotIn("fixture output", repr(events))
        self.assertEqual(
            self.adapter.calls,
            ["preflight", ("start", attempt.id), "collect", "verify"],
        )

    def test_invalid_approvals_and_changed_baseline_never_enter_adapter(self):
        approval = self.approve()
        self.denied("approval-invalid", self.execute, "f" * 32)
        self.denied("approval-invalid", self.execute, approval, principal=OTHER)
        self.denied(
            "approval-invalid",
            self.execute,
            approval,
            manifest=replace(self.manifest, image_digest="4" * 64),
        )
        self.denied(
            "baseline-mismatch", self.execute, approval, current=baseline(commit="c")
        )
        self.controller.revoke(PRINCIPAL, approval)
        self.denied("approval-invalid", self.execute, approval)
        expiring = self.approve()
        self.now = 2000
        self.denied("approval-invalid", self.execute, expiring)
        self.assertEqual(self.adapter.calls, [])

    def test_same_commit_with_different_specification_requires_fresh_approval(self):
        approval = self.approve()
        revised = stage_baseline(
            self.base.audit_id,
            stage_specification(
                self.base.specification.original.replace(
                    b"Approve once.", b"One approval."
                ),
                SpecFormat.MARKDOWN,
            ),
            self.base.snapshot,
        )
        revised_manifest = Manifest.for_baseline(revised, INVOCATION, IMAGE)
        self.assertEqual(revised_manifest.commit, self.manifest.commit)
        self.assertNotEqual(revised_manifest.digest, self.manifest.digest)
        self.denied("baseline-mismatch", self.execute, approval, current=revised)
        self.denied(
            "approval-invalid",
            self.execute,
            approval,
            revised_manifest,
            current=revised,
        )
        self.assertEqual(self.adapter.calls, [])

        fresh = self.controller.approve(
            revised, revised_manifest, PRINCIPAL, 2000, decision_id=uuid4().hex
        )
        attempt = self.execute(fresh.id, revised_manifest, current=revised)
        self.assertEqual(attempt.manifest_digest, revised_manifest.digest)
        self.assertEqual(attempt.state, "completed")
        self.assertEqual(self.adapter.calls.count(("start", attempt.id)), 1)
        self.denied(
            "approval-invalid",
            self.execute,
            fresh.id,
            revised_manifest,
            current=revised,
        )

    def test_approval_is_rechecked_after_preflight(self):
        for revoke in (False, True):
            with self.subTest(revoke=revoke):
                self.now = 1000
                approval = self.approve()

                def slow_preflight(_manifest, revoke=revoke, approval=approval):
                    if revoke:
                        self.make_controller().revoke(PRINCIPAL, approval)
                    else:
                        self.now = 2000

                with patch.object(
                    self.adapter, "preflight", side_effect=slow_preflight
                ):
                    refused = self.execute(approval)
                self.assertEqual(
                    (refused.state, refused.reason), ("incomplete", "approval-invalid")
                )
                self.denied("approval-invalid", self.execute, approval)
        self.assertEqual(self.adapter.calls, [])
        self.assertNotIn(
            "launch-intent", [entry.kind for entry in self.store.events(self.base)]
        )

    def test_authority_clock_is_sampled_after_each_sqlite_writer_wait(self):
        for method in ("approve", "reserve", "progress", "dispatch_fresh"):
            with self.subTest(method=method):
                self.now = 1000
                self.adapter.calls.clear()
                controller = self.make_controller()
                grant = None if method == "approve" else self.approve()
                entered, locked, waiting = Event(), Event(), Event()
                original = getattr(controller.store, method)
                connect = sqlite3.connect

                def enter(
                    *args, original=original, entered=entered, locked=locked, **kwargs
                ):
                    entered.set()
                    if not locked.wait(5):
                        raise AssertionError(
                            "SQLite writer fixture did not acquire lock"
                        )
                    return original(*args, **kwargs)

                def trace(
                    *args, connect=connect, entered=entered, waiting=waiting, **kwargs
                ):
                    db = connect(*args, **kwargs)
                    db.set_trace_callback(
                        lambda sql: (
                            waiting.set()
                            if entered.is_set() and sql == "BEGIN IMMEDIATE"
                            else None
                        )
                    )
                    return db

                def invoke(method=method, controller=controller, grant=grant):
                    if method == "approve":
                        return controller.approve(
                            self.base,
                            self.manifest,
                            PRINCIPAL,
                            2000,
                            decision_id=uuid4().hex,
                        )
                    return controller.execute(
                        self.base, self.manifest, PRINCIPAL, grant
                    )

                with (
                    closing(connect(self.path)) as holder,
                    patch.object(controller.store, method, side_effect=enter),
                    patch("specguard.runner_store.sqlite3.connect", side_effect=trace),
                    ThreadPoolExecutor(1) as pool,
                ):
                    result = pool.submit(invoke)
                    try:
                        self.assertTrue(entered.wait(5))
                        holder.execute("BEGIN IMMEDIATE")
                        locked.set()
                        self.assertTrue(waiting.wait(5))
                        self.now = 2000
                    finally:
                        holder.rollback()
                        locked.set()
                    if method in ("approve", "reserve"):
                        self.denied("approval-invalid", result.result, 6)
                    else:
                        attempt = result.result(6)
                        self.assertEqual(
                            (attempt.state, attempt.reason),
                            ("incomplete", "approval-invalid"),
                        )
                self.assertFalse(
                    any(isinstance(call, tuple) for call in self.adapter.calls)
                )

    def test_same_human_decision_retries_return_one_grant_across_restart(self):
        decision = "c" * 32

        def submit(_caller=0):
            return self.make_controller().approve(
                self.base, self.manifest, PRINCIPAL, 2000, decision_id=decision
            )

        with ThreadPoolExecutor(4) as pool:
            grants = list(pool.map(submit, range(4)))
        self.assertTrue(all(grant == grants[0] for grant in grants))
        self.assertEqual(grants[0].state, "approved")
        self.assertEqual(
            [event.kind for event in self.store.events(self.base)], ["approved"]
        )
        self.assertEqual(submit(), grants[0])
        with self.store.lease():
            self.assertEqual(submit(), grants[0])
        self.denied(
            "approval-conflict",
            self.make_controller().approve,
            self.base,
            replace(self.manifest, image_digest="4" * 64),
            PRINCIPAL,
            2000,
            decision_id=decision,
        )
        self.denied(
            "approval-conflict",
            self.make_controller().approve,
            self.base,
            self.manifest,
            PRINCIPAL,
            2001,
            decision_id=decision,
        )
        self.assertEqual(self.execute(grants[0].id).state, "completed")
        self.assertEqual(submit(), replace(grants[0], state="consumed"))
        self.denied("approval-invalid", self.execute, grants[0].id)
        self.assertNotEqual(self.approve(), grants[0].id)

    def test_failed_approval_event_rolls_back_decision_and_grant(self):
        decision = "d" * 32
        connect = sqlite3.connect

        def fail_commit(*args, **kwargs):
            db = connect(*args, **kwargs)
            db.set_authorizer(
                lambda action, operation, *_: (
                    sqlite3.SQLITE_DENY
                    if (action, operation) == (sqlite3.SQLITE_TRANSACTION, "COMMIT")
                    else sqlite3.SQLITE_OK
                )
            )
            return db

        def submit():
            return self.controller.approve(
                self.base, self.manifest, PRINCIPAL, 2000, decision_id=decision
            )

        # Reconciliation can commit before allocation. Exercise the decision transaction directly.
        with (
            patch("specguard.runner_store.sqlite3.connect", side_effect=fail_commit),
            self.store.lease(),
        ):
            self.denied(
                "storage-unavailable",
                self.store.approve,
                self.manifest,
                PRINCIPAL,
                lambda: self.now,
                2000,
                decision,
            )
        self.assertEqual(self.store.events(self.base), ())
        self.assertEqual(submit(), submit())

    def test_crash_after_consumption_before_intent_closes_without_replay(self):
        approval = self.approve()
        with (
            patch.object(self.adapter, "preflight", side_effect=Crash),
            self.assertRaises(Crash),
        ):
            self.execute(approval)
        events = self.store.events(self.base)
        self.assertEqual(
            [entry.kind for entry in events], ["approved", "approval-consumed"]
        )
        self.controller = self.make_controller()
        self.denied("approval-invalid", self.execute, approval)
        attempt = self.store.attempt(events[-1].attempt_id)
        self.assertEqual(
            (attempt.state, attempt.reason), ("incomplete", "interrupted-before-launch")
        )
        self.assertEqual(self.execute(self.approve()).state, "completed")

    def test_crash_after_intent_persists_block_and_recovery_requires_fresh_approval(
        self,
    ):
        first, old_pending = self.approve(), self.approve()

        def crash(attempt_id, _manifest, _inventory):
            self.assertEqual(self.store.attempt(attempt_id).state, "launch-intent")
            raise Crash()

        with (
            patch.object(self.adapter, "start", side_effect=crash),
            self.assertRaises(Crash),
        ):
            self.execute(first)
        intent = self.store.events(self.base)[-1]
        self.controller = self.make_controller()
        self.denied("cleanup-blocked", self.execute, old_pending)
        self.assertEqual(self.store.attempt(intent.attempt_id).state, "cleanup-blocked")
        self.controller = self.make_controller()
        self.denied("cleanup-blocked", self.approve)
        self.adapter.cleanup_ok = False
        self.denied(
            "cleanup-unverified", self.controller.recover, PRINCIPAL, intent.attempt_id
        )
        self.adapter.cleanup_ok = True
        self.assertEqual(
            self.controller.recover(PRINCIPAL, intent.attempt_id).state, "recovered"
        )
        self.denied("approval-invalid", self.execute, first)
        self.denied("approval-invalid", self.execute, old_pending)
        self.assertEqual(self.execute(self.approve()).state, "completed")

    def test_live_attempt_cannot_race_restart_recovery_or_another_launch(self):
        first, second = self.approve(), self.approve()
        started, release = Event(), Event()

        def hold(attempt_id, _manifest, _inventory):
            self.assertEqual(self.store.attempt(attempt_id).state, "launch-intent")
            started.set()
            if not release.wait(5):
                raise AssertionError("fixture release not received")

        with (
            patch.object(self.adapter, "start", side_effect=hold),
            ThreadPoolExecutor(1) as pool,
        ):
            pending = pool.submit(self.execute, first)
            try:
                self.assertTrue(started.wait(5))
                intent = self.store.events(self.base)[-1]
                contender = self.make_controller()
                self.denied(
                    "runner-busy",
                    contender.execute,
                    self.base,
                    self.manifest,
                    PRINCIPAL,
                    first,
                )
                self.denied(
                    "runner-busy",
                    contender.execute,
                    self.base,
                    self.manifest,
                    PRINCIPAL,
                    second,
                )
                self.denied(
                    "runner-busy", contender.recover, PRINCIPAL, intent.attempt_id
                )
                self.assertEqual(
                    self.store.attempt(intent.attempt_id).state, "launch-intent"
                )
            finally:
                release.set()
            self.assertEqual(pending.result(5).state, "completed")
        self.assertEqual(self.execute(second).state, "completed")

    def test_process_exit_during_simulated_run_leaves_durable_block(self):
        approval = self.approve()
        child = subprocess.run(
            [
                sys.executable,
                "-E",
                "-s",
                "-B",
                "-c",
                """
import os
import sys
from pathlib import Path
sys.path.insert(0, "tests")
from test_runner import IMAGE, INVOCATION, PRINCIPAL, FakeAdapter, baseline
from specguard.runner import RunnerController
from specguard.runner_contract import Manifest
from specguard.runner_store import RunnerStore

class CrashOnCollect(FakeAdapter):
    def collect(self, attempt_id):
        os._exit(79)

base = baseline()
controller = RunnerController(RunnerStore(Path(sys.argv[1])), CrashOnCollect(), clock=lambda: 1000)
controller.execute(base, Manifest.for_baseline(base, INVOCATION, IMAGE), PRINCIPAL, sys.argv[2])
""",
                str(self.path),
                approval,
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(child.returncode, 79, child.stderr)
        running = self.store.events(self.base)[-1]
        self.assertEqual(running.kind, "running")
        restarted = self.make_controller()
        self.assertEqual(restarted.reconcile(), running.attempt_id)
        self.assertEqual(restarted.reconcile(), running.attempt_id)
        self.assertEqual(
            self.store.attempt(running.attempt_id).reason, "interrupted-after-intent"
        )
        self.assertEqual(
            restarted.recover(OTHER, running.attempt_id).state, "recovered"
        )
        self.assertEqual(self.store.events(self.base)[-1].principal, OTHER)
        self.denied("approval-invalid", self.execute, approval)

    def test_separate_process_lease_and_crash_boundaries(self):
        for phase in ("lease", "before-commit", "after-consume", "after-intent"):
            with self.subTest(phase=phase):
                approval = self.approve()
                command = [
                    sys.executable,
                    "-E",
                    "-s",
                    "-B",
                    "-c",
                    """
import os
import sqlite3
import sys
from pathlib import Path
sys.path.insert(0, "tests")
from test_runner import IMAGE, INVOCATION, PRINCIPAL, FakeAdapter, baseline
from specguard.runner import RunnerController
from specguard.runner_contract import Manifest, RunnerDenied
from specguard.runner_store import RunnerStore

path, grant, phase = sys.argv[1:]
connect = sqlite3.connect
if phase == "before-commit":
    def injected_connect(*args, **kwargs):
        db = connect(*args, **kwargs)
        def authorizer(action, table, *_):
            if (action, table) == (sqlite3.SQLITE_INSERT, "runner_attempts"):
                os._exit(81)
            return sqlite3.SQLITE_OK
        db.set_authorizer(authorizer)
        return db
    sqlite3.connect = injected_connect

class BoundaryAdapter(FakeAdapter):
    def preflight(self, manifest):
        if phase == "after-consume":
            os._exit(82)

    def start(self, attempt, manifest, inventory):
        if phase == "after-intent":
            os._exit(83)

base = baseline()
controller = RunnerController(RunnerStore(Path(path)), BoundaryAdapter(), clock=lambda: 1000)
try:
    controller.execute(base, Manifest.for_baseline(base, INVOCATION, IMAGE), PRINCIPAL, grant)
except RunnerDenied as denied:
    if denied.code == "runner-busy":
        sys.exit(80)
    raise
""",
                    str(self.path),
                    approval,
                    phase,
                ]
                if phase == "lease":
                    with self.store.lease():
                        child = subprocess.run(
                            command,
                            stdin=subprocess.DEVNULL,
                            capture_output=True,
                            timeout=15,
                            check=False,
                        )
                    self.assertEqual(child.returncode, 80, child.stderr)
                    self.assertEqual(self.execute(approval).state, "completed")
                else:
                    child = subprocess.run(
                        command,
                        stdin=subprocess.DEVNULL,
                        capture_output=True,
                        timeout=15,
                        check=False,
                    )
                    self.assertEqual(
                        child.returncode,
                        {"before-commit": 81, "after-consume": 82, "after-intent": 83}[
                            phase
                        ],
                        child.stderr,
                    )
                    self.controller = self.make_controller()
                    events = [
                        event
                        for event in self.store.events(self.base)
                        if event.approval_id == approval
                    ]
                    if phase == "before-commit":
                        self.assertEqual([event.kind for event in events], ["approved"])
                        self.assertEqual(self.execute(approval).state, "completed")
                    elif phase == "after-consume":
                        self.assertEqual(events[-1].kind, "approval-consumed")
                        self.denied("approval-invalid", self.execute, approval)
                    else:
                        self.assertEqual(events[-1].kind, "launch-intent")
                        self.assertEqual(
                            self.controller.reconcile(), events[-1].attempt_id
                        )
                        self.assertEqual(
                            self.controller.recover(OTHER, events[-1].attempt_id).state,
                            "recovered",
                        )
                        self.denied("approval-invalid", self.execute, approval)

    def test_start_failure_timeout_and_cancellation_are_never_completed(self):
        for reason in (
            "timeout",
            "cancelled",
            "cpu-limit",
            "memory-limit",
            "process-limit",
            "disk-limit",
            "vm-exited",
        ):
            with self.subTest(reason=reason):
                self.adapter.reply = Observation(reason, None, b"partial output")
                attempt = self.execute(self.approve())
                self.assertEqual(
                    (attempt.state, attempt.reason, attempt.exit_status),
                    ("incomplete", reason, None),
                )
        with patch.object(
            self.adapter, "start", side_effect=RuntimeError("fixture-secret")
        ):
            attempt = self.execute(self.approve())
            self.assertEqual(
                (attempt.state, attempt.reason), ("incomplete", "startup-failed")
            )
            self.adapter.cleanup_ok = False
            attempt = self.execute(self.approve())
            self.assertEqual(
                (attempt.state, attempt.reason),
                ("cleanup-blocked", "cleanup-unverified"),
            )
        self.assertNotIn("fixture-secret", repr(self.store.events(self.base)))

    def test_failed_cleanup_and_malformed_or_oversized_output_remain_incomplete(self):
        self.adapter.reply = Observation("exited", True, b"invalid exit status")
        bad = self.execute(self.approve())
        self.assertEqual((bad.state, bad.reason), ("incomplete", "invalid-result"))
        self.adapter.reply = Observation("exited", 0, b"s" * 10_485_761)
        large = self.execute(self.approve())
        self.assertEqual(
            (large.state, large.reason, large.output_bytes, large.truncated),
            ("incomplete", "output-limit", 10_485_760, True),
        )
        self.adapter.reply = Observation("timeout", None, b"password=fixture-only")
        self.adapter.cleanup_ok = False
        blocked = self.execute(self.approve())
        self.assertEqual(
            (blocked.state, blocked.reason, blocked.exit_status),
            ("cleanup-blocked", "cleanup-unverified", None),
        )
        self.assertNotIn("fixture-only", repr(self.store.events(self.base)))
        self.denied(
            "cleanup-blocked",
            self.make_controller().approve,
            self.base,
            self.manifest,
            PRINCIPAL,
            2000,
            decision_id=uuid4().hex,
        )

    def test_cleanup_proof_must_match_exact_attempt(self):
        observe = self.adapter.cleanup
        with patch.object(
            self.adapter,
            "cleanup",
            side_effect=lambda request: replace(observe(request), attempt_id="f" * 32),
        ):
            attempt = self.execute(self.approve())
            self.assertEqual(attempt.state, "cleanup-blocked")
            self.denied(
                "cleanup-unverified", self.controller.recover, PRINCIPAL, attempt.id
            )

    def test_recovery_rejects_other_inventory_incomplete_scope_and_replayed_proof(self):
        self.adapter.cleanup_ok = False
        attempt = self.execute(self.approve())
        observer = FakeAdapter()
        observer.domain = "different-host"
        restarted = RunnerController(
            RunnerStore(self.path), observer, clock=lambda: self.now
        )
        self.denied("cleanup-unverified", restarted.recover, OTHER, attempt.id)
        observer.domain = self.adapter.domain
        observe = observer.cleanup
        captured = []

        def capture(request):
            proof = observe(request)
            captured.append(proof)
            return replace(proof, resources=())

        with patch.object(observer, "cleanup", side_effect=capture):
            self.denied("cleanup-unverified", restarted.recover, OTHER, attempt.id)
        with patch.object(observer, "cleanup", return_value=captured[0]):
            self.denied("cleanup-unverified", restarted.recover, OTHER, attempt.id)
        for change in (
            {"environment_id": "f" * 64},
            {"principal": PRINCIPAL},
            {"phase": "initial"},
        ):
            with patch.object(
                observer,
                "cleanup",
                side_effect=lambda request, change=change: replace(
                    observe(request), **change
                ),
            ):
                self.denied("cleanup-unverified", restarted.recover, OTHER, attempt.id)
        self.assertEqual(self.store.attempt(attempt.id).state, "cleanup-blocked")
        self.assertEqual(restarted.recover(OTHER, attempt.id).state, "recovered")
        self.denied("attempt-state-invalid", restarted.recover, OTHER, attempt.id)

    def test_cleanup_deadline_and_reused_evidence_keep_attempt_blocked(self):
        observe = self.adapter.cleanup
        captured = []

        def first(request):
            captured.append(observe(request).evidence_id)
            return replace(observe(request), evidence_id=captured[0])

        with patch.object(self.adapter, "cleanup", side_effect=first):
            self.assertEqual(self.execute(self.approve()).state, "completed")
            self.assertEqual(self.execute(self.approve()).state, "cleanup-blocked")
        blocked = self.controller.reconcile()
        elapsed = 0

        def too_late(request):
            nonlocal elapsed
            elapsed = request.deadline
            return observe(request)

        with (
            patch("specguard.runner_store.time.monotonic", side_effect=lambda: elapsed),
            patch.object(self.adapter, "cleanup", side_effect=too_late),
        ):
            self.denied(
                "cleanup-unverified", self.controller.recover, PRINCIPAL, blocked
            )
        self.assertEqual(self.store.attempt(blocked).state, "cleanup-blocked")

    def test_store_rejects_lifecycle_bypasses_and_recovery_without_proof(self):
        grant = self.approve()
        clock = lambda: self.now
        self.denied(
            "runner-lease-required",
            self.store.reserve,
            grant,
            PRINCIPAL,
            self.manifest,
            clock,
        )
        with self.store.lease():
            attempt = self.store.reserve(grant, PRINCIPAL, self.manifest, clock)
            self.denied(
                "attempt-state-invalid",
                self.store.progress,
                attempt,
                "approval-consumed",
                "running",
                clock,
            )
            self.denied(
                "attempt-state-invalid",
                self.store.finish,
                attempt,
                "approval-consumed",
                "completed",
                "exited",
                self.now,
                exit_status=0,
            )
            self.denied(
                "attempt-state-invalid",
                self.store.progress,
                attempt,
                "approval-consumed",
                "launch-intent",
                clock,
            )
            self.assertEqual(self.store.attempt(attempt).state, "approval-consumed")
            self.store.reconcile(self.now)
        self.adapter.cleanup_ok = False
        blocked = self.execute(self.approve())
        self.denied(
            "runner-lease-required", self.store.recover, blocked.id, PRINCIPAL, self.now
        )
        with self.store.lease():
            self.denied(
                "cleanup-unverified",
                self.store.recover,
                blocked.id,
                PRINCIPAL,
                self.now,
            )
        self.assertEqual(self.store.attempt(blocked.id).state, "cleanup-blocked")

    def test_consumption_and_attempt_insertion_roll_back_together(self):
        approval = self.approve()
        connect = sqlite3.connect

        def fail_event_insert(*args, **kwargs):
            db = connect(*args, **kwargs)
            db.set_authorizer(
                lambda action, table, *_: (
                    sqlite3.SQLITE_DENY
                    if action == sqlite3.SQLITE_INSERT and table == "runner_events"
                    else sqlite3.SQLITE_OK
                )
            )
            return db

        with patch(
            "specguard.runner_store.sqlite3.connect", side_effect=fail_event_insert
        ):
            self.denied("storage-unavailable", self.execute, approval)
        self.assertEqual(
            [event.kind for event in self.store.events(self.base)], ["approved"]
        )
        self.assertEqual(self.adapter.calls, [])
        self.assertEqual(self.execute(approval).state, "completed")

    def test_consumption_commit_error_rolls_back_authority_attempt_and_event(self):
        approval = self.approve()
        connect = sqlite3.connect

        def fail_commit(*args, **kwargs):
            db = connect(*args, **kwargs)
            db.set_authorizer(
                lambda action, operation, *_: (
                    sqlite3.SQLITE_DENY
                    if (action, operation) == (sqlite3.SQLITE_TRANSACTION, "COMMIT")
                    else sqlite3.SQLITE_OK
                )
            )
            return db

        with (
            self.store.lease(),
            patch("specguard.runner_store.sqlite3.connect", side_effect=fail_commit),
        ):
            self.denied(
                "storage-unavailable",
                self.store.reserve,
                approval,
                PRINCIPAL,
                self.manifest,
                lambda: self.now,
            )
        self.assertEqual(
            [event.kind for event in self.store.events(self.base)], ["approved"]
        )
        self.assertEqual(
            self.make_controller()
            .execute(self.base, self.manifest, PRINCIPAL, approval)
            .state,
            "completed",
        )

    def test_failed_state_write_after_start_cannot_release_attempt(self):
        approval = self.approve()
        connect = sqlite3.connect
        allocated = False

        def allocate(_attempt_id, _manifest, _inventory):
            nonlocal allocated
            allocated = True

        def inject(*args, **kwargs):
            db = connect(*args, **kwargs)
            if allocated:
                db.set_authorizer(
                    lambda action, table, column, *_: (
                        sqlite3.SQLITE_DENY
                        if (action, table, column)
                        == (sqlite3.SQLITE_UPDATE, "runner_attempts", "started_ms")
                        else sqlite3.SQLITE_OK
                    )
                )
            return db

        with (
            patch("specguard.runner_store.sqlite3.connect", side_effect=inject),
            patch.object(self.adapter, "start", side_effect=allocate),
        ):
            self.denied("storage-unavailable", self.execute, approval)
        self.assertTrue(allocated)
        self.assertIn("verify", self.adapter.calls)
        intent = self.store.events(self.base)[-1]
        self.assertEqual(intent.kind, "launch-intent")
        self.denied("cleanup-blocked", self.approve)
        self.assertEqual(self.store.attempt(intent.attempt_id).state, "cleanup-blocked")

    def test_cleanup_stops_inert_allocation_on_post_start_database_errors(self):
        for fault in ("intent", "start", "running", "result"):
            with self.subTest(fault=fault):
                grant = self.approve()
                allocated = set()
                cleaned = []
                connect = sqlite3.connect
                observe = self.adapter.cleanup

                def start(
                    attempt_id, _manifest, _inventory, allocated=allocated, fault=fault
                ):
                    allocated.add(attempt_id)
                    if fault == "start":
                        raise sqlite3.OperationalError(
                            "synthetic injected adapter failure"
                        )

                def cleanup(
                    request, allocated=allocated, cleaned=cleaned, observe=observe
                ):
                    self.assertIn(request.attempt_id, allocated)
                    self.assertGreater(request.deadline, 0)
                    cleaned.append(request.attempt_id)
                    allocated.remove(request.attempt_id)
                    return observe(request)

                def inject(
                    *args,
                    fault=fault,
                    connect=connect,
                    allocated=allocated,
                    cleaned=cleaned,
                    **kwargs,
                ):
                    db = connect(*args, **kwargs)

                    def authorize(action, table, column, *_):
                        denied = (
                            (
                                fault == "intent"
                                and action == sqlite3.SQLITE_INSERT
                                and table == "runner_cleanup_scopes"
                            )
                            or (
                                fault == "running"
                                and allocated
                                and (action, table, column)
                                == (
                                    sqlite3.SQLITE_UPDATE,
                                    "runner_attempts",
                                    "started_ms",
                                )
                            )
                            or (
                                fault == "result"
                                and cleaned
                                and (action, table, column)
                                == (
                                    sqlite3.SQLITE_UPDATE,
                                    "runner_attempts",
                                    "finished_ms",
                                )
                            )
                        )
                        return sqlite3.SQLITE_DENY if denied else sqlite3.SQLITE_OK

                    db.set_authorizer(authorize)
                    return db

                with (
                    patch.object(self.adapter, "start", side_effect=start),
                    patch.object(self.adapter, "cleanup", side_effect=cleanup),
                    patch("specguard.runner_store.sqlite3.connect", side_effect=inject),
                ):
                    if fault == "start":
                        failed = self.execute(grant)
                        self.assertEqual(
                            (failed.state, failed.reason),
                            ("incomplete", "startup-failed"),
                        )
                    else:
                        self.denied("storage-unavailable", self.execute, grant)
                self.assertFalse(allocated)
                self.assertEqual(len(cleaned), 0 if fault == "intent" else 1)
                restarted = self.make_controller()
                if fault in {"intent", "start"}:
                    self.assertIsNone(restarted.reconcile())
                else:
                    self.assertEqual(restarted.reconcile(), cleaned[0])
                    self.assertEqual(
                        restarted.recover(OTHER, cleaned[0]).state, "recovered"
                    )
                self.denied("approval-invalid", self.execute, grant)

    def test_tampered_manifest_cannot_be_recovered(self):
        self.adapter.cleanup_ok = False
        attempt = self.execute(self.approve())
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "UPDATE runner_attempts SET manifest = ? WHERE id = ?",
                (b"changed", attempt.id),
            )
        self.adapter.cleanup_ok = True
        self.denied(
            "storage-unavailable", self.controller.recover, PRINCIPAL, attempt.id
        )
        self.denied("storage-unavailable", self.approve)

    def test_vault_reads_attempt_history_without_changing_evidence_or_verdicts(self):
        context = AuditContext(self.base, analyze_staged_snapshot(self.base))
        vault = ControlledEvidenceVault(self.base.audit_id, EvidenceStore())
        original = vault.export_json(context)
        self.assertEqual(vault.runner_history(context, self.store), ())
        attempt = self.execute(self.approve())
        events = vault.runner_history(context, RunnerStore(self.path))
        self.assertEqual(
            (events[-1].attempt_id, events[-1].kind), (attempt.id, "completed")
        )
        self.assertEqual(vault.export_json(context), original)
        with self.assertRaisesRegex(ValueError, "current-staged-analysis-required"):
            vault.runner_history(
                replace(context, baseline=baseline(commit="c")), self.store
            )

    def test_vault_withholds_damaged_attempts_and_preserves_valid_history(self):
        context = AuditContext(self.base, analyze_staged_snapshot(self.base))
        vault = ControlledEvidenceVault(self.base.audit_id, EvidenceStore())
        original = vault.export_json(context)
        valid = self.execute(self.approve())
        completed = self.execute(self.approve())
        self.adapter.cleanup_ok = False
        blocked = self.execute(self.approve())
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "UPDATE runner_attempts SET manifest = ? WHERE id IN (?, ?)",
                (b"damaged fixture", completed.id, blocked.id),
            )
        events = vault.runner_history(context, RunnerStore(self.path))
        self.assertIn(
            "completed",
            [event.kind for event in events if event.attempt_id == valid.id],
        )
        self.assertEqual(
            len([event for event in events if event.kind == "approved"]), 3
        )
        for attempt in (completed, blocked):
            records = [event for event in events if event.attempt_id == attempt.id]
            self.assertEqual(
                [(e.kind, e.reason, e.manifest_digest) for e in records],
                [("attempt-altered", "manifest-integrity-failed", None)],
            )
        self.assertEqual(original, vault.export_json(context))

    def test_recovery_event_failure_rolls_back_verified_conclusion_and_preserves_block(
        self,
    ):
        self.adapter.cleanup_ok = False
        attempt = self.execute(self.approve())
        self.adapter.cleanup_ok = True
        connect = sqlite3.connect

        def fail_event(*args, **kwargs):
            db = connect(*args, **kwargs)
            db.set_authorizer(
                lambda action, table, *_: (
                    sqlite3.SQLITE_DENY
                    if (action, table) == (sqlite3.SQLITE_INSERT, "runner_events")
                    else sqlite3.SQLITE_OK
                )
            )
            return db

        with patch("specguard.runner_store.sqlite3.connect", side_effect=fail_event):
            self.denied(
                "storage-unavailable", self.controller.recover, OTHER, attempt.id
            )
        self.assertEqual(self.make_controller().reconcile(), attempt.id)
        self.assertEqual(self.store.attempt(attempt.id).state, "cleanup-blocked")
        self.assertEqual(
            self.make_controller().recover(OTHER, attempt.id).state, "recovered"
        )

    def test_legacy_upgrade_invalidates_unkeyed_grants_and_cannot_invent_cleanup_scope(
        self,
    ):
        path = self.path.with_name("legacy.db")
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(f"PRAGMA application_id={APPLICATION_ID}")
            db.execute("PRAGMA user_version=2")
            for statement in _RUNNER_SCHEMA_V2.values():
                db.execute(statement)
            for approval, state in (("a" * 32, "consumed"), ("b" * 32, "approved")):
                db.execute(
                    "INSERT INTO runner_approvals VALUES (?, ?, ?, ?, ?, 10, 3000, ?, 0)",
                    (
                        approval,
                        PRINCIPAL,
                        self.base.audit_id,
                        self.base.id,
                        self.manifest.digest,
                        state,
                    ),
                )
            db.execute(
                "INSERT INTO runner_attempts (id, approval_id, manifest, state) VALUES (?, ?, ?, 'launch-intent')",
                ("c" * 32, "a" * 32, self.manifest.canonical_bytes),
            )
        RunnerStore(path).lock_path.touch()
        self.denied("storage-unavailable", RunnerStore(path).events, self.base)
        store = RunnerStore.initialize(path)
        controller = RunnerController(store, self.adapter, clock=lambda: self.now)
        self.assertEqual(controller.reconcile(), "c" * 32)
        self.denied("cleanup-unverified", controller.recover, OTHER, "c" * 32)
        self.assertEqual(store.attempt("c" * 32).state, "cleanup-blocked")
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(
                db.execute(
                    "SELECT state FROM runner_approvals WHERE id = ?", ("b" * 32,)
                ).fetchone(),
                ("revoked",),
            )

    def test_foundation_upgrade_and_missing_or_foreign_database_fail_closed(self):
        other = self.path.with_name("foundation.db")
        with closing(sqlite3.connect(other)) as db:
            migrate(db)
        RunnerStore.initialize(other)
        with closing(sqlite3.connect(other)) as db:
            migrate(db)
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (5,))
        missing = self.path.with_name("missing.db")
        self.denied("storage-unavailable", RunnerStore(missing).events, self.base)
        self.assertFalse(missing.exists())
        with closing(sqlite3.connect(other)) as db, db:
            db.execute("DROP INDEX runner_one_active")
        self.denied("storage-unavailable", RunnerStore(other).events, self.base)

    def test_secret_inspection_at_metadata_and_history_boundaries(self):
        secret = "sk-synth-" + "X" * 20
        with self.assertRaises(ValueError):
            replace(self.manifest, audit_id=secret)
        with self.assertRaises(ValueError):
            Invocation("/usr/bin/pytest", (secret,))
        for domain, name in (
            (secret, "fixture"),
            ("fixture", secret),
            ("fixture", "password:synthetic"),
        ):
            with patch.object(
                self.adapter,
                "allocation_inventory",
                side_effect=lambda *_, domain=domain, name=name: ResourceInventory(
                    domain, (name,)
                ),
            ):
                result = self.execute(self.approve())
            self.assertEqual(
                (result.state, result.reason), ("incomplete", "allocation-plan-invalid")
            )
        self.adapter.reply = Observation("exited", 0, secret.encode())
        completed = self.execute(self.approve())
        self.assertEqual(completed.output_bytes, len(secret))
        observe = self.adapter.cleanup
        with patch.object(
            self.adapter,
            "cleanup",
            side_effect=lambda request: replace(observe(request), evidence_id=secret),
        ):
            blocked = self.execute(self.approve())
        self.assertEqual(blocked.state, "cleanup-blocked")
        self.denied(
            "cleanup-unverified", self.store_recover_bad_actor, secret, blocked.id
        )
        self.make_controller().recover(PRINCIPAL, blocked.id)
        with patch.object(self.adapter, "preflight", side_effect=RuntimeError(secret)):
            self.assertEqual(self.execute(self.approve()).reason, "preflight-failed")
        vault = ControlledEvidenceVault(self.base.audit_id, EvidenceStore())
        context = AuditContext(self.base, analyze_staged_snapshot(self.base))
        self.assertNotIn(secret, repr(vault.runner_history(context, self.store)))
        self.assertNotIn(secret.encode(), vault.export_json(context))
        with closing(sqlite3.connect(self.path)) as db:
            self.assertNotIn(secret, repr(list(db.iterdump())))
            for path in self.path.parent.glob("local.db*"):
                self.assertNotIn(secret.encode(), path.read_bytes())
        for failure in (RuntimeError(secret), None):
            with patch(
                "specguard.runner_contract.inspect_output_secrets",
                side_effect=failure,
                return_value=None,
            ):
                self.denied("storage-unavailable", self.approve)
                self.denied("metadata-unavailable", self.store.events, self.base)
        self.assertNotIn(secret, repr(self.store.events(self.base)))

    def store_recover_bad_actor(self, principal, attempt):
        with self.store.lease():
            self.store.cleanup_request(
                attempt, principal, self.store.recovery_scope(attempt), recovery=True
            )

    def test_sql_rejects_missing_consumption_intent_and_cleanup(self):
        grant = self.approve()
        with closing(sqlite3.connect(self.path)) as db, self.store.lease():
            with self.assertRaises(sqlite3.IntegrityError), db:
                db.execute(
                    "INSERT INTO runner_approvals VALUES (?,?,?,?,?,10,30,'approved',0)",
                    (
                        "f" * 32,
                        PRINCIPAL,
                        self.base.audit_id,
                        self.base.id,
                        self.manifest.digest,
                    ),
                )
                db.execute(
                    "UPDATE runner_approvals SET state='consumed' WHERE id=?",
                    ("f" * 32,),
                )
            with self.assertRaises(sqlite3.IntegrityError), db:
                db.execute(
                    "INSERT INTO runner_attempts(id,approval_id,manifest,state) VALUES ('fixture',?,?,'approval-consumed')",
                    (grant, self.manifest.canonical_bytes),
                )
            attempt = self.store.reserve(
                grant, PRINCIPAL, self.manifest, lambda: self.now
            )
            for query in (
                "UPDATE runner_attempts SET state='running',started_ms=10",
                "UPDATE runner_attempts SET state='completed',finished_ms=10,reason='exited',exit_status=0",
                "UPDATE runner_attempts SET state='launch-intent'",
                "UPDATE runner_approvals SET state='approved'",
                "DELETE FROM runner_attempts",
            ):
                with (
                    self.subTest(query=query),
                    self.assertRaises(sqlite3.IntegrityError),
                    db,
                ):
                    db.execute(query)
            scope = CleanupScope(
                self.manifest.digest,
                self.adapter.allocation_inventory(attempt, self.manifest),
                30,
            )
            self.store.progress(
                attempt,
                "approval-consumed",
                "launch-intent",
                lambda: self.now,
                scope=scope,
            )
            self.store.progress(attempt, "launch-intent", "running", lambda: self.now)
            with self.assertRaises(sqlite3.IntegrityError), db:
                db.execute(
                    "UPDATE runner_attempts SET state='completed',reason='exited',finished_ms=10,exit_status=0"
                )
            self.store.reconcile(self.now)
            with self.assertRaises(sqlite3.IntegrityError), db:
                db.execute("UPDATE runner_attempts SET state='recovered'")
        self.assertEqual(self.make_controller().reconcile(), attempt)

    def test_committed_byte_cap_applies_to_direct_store_and_multibyte_output(self):
        manifest = replace(
            self.manifest, policy=replace(self.manifest.policy, output_bytes=2)
        )
        for data, expected in (
            ("é".encode(), ("completed", False)),
            ("éx".encode(), ("incomplete", True)),
        ):
            self.adapter.reply = Observation("exited", 0, data)
            result = self.execute(self.approve(manifest), manifest)
            self.assertEqual((result.state, result.truncated), expected)
            self.assertEqual(result.output_bytes, 2)
        grant = self.approve(manifest)
        with self.store.lease():
            attempt = self.store.reserve(grant, PRINCIPAL, manifest, lambda: self.now)
            scope = CleanupScope(
                manifest.digest,
                self.adapter.allocation_inventory(attempt, manifest),
                30,
            )
            self.store.progress(
                attempt,
                "approval-consumed",
                "launch-intent",
                lambda: self.now,
                scope=scope,
            )
            self.store.progress(attempt, "launch-intent", "running", lambda: self.now)
            request = self.store.cleanup_request(attempt, PRINCIPAL, scope)
            proof = self.adapter.cleanup(request)
            for count in (3, -1, True, "2", 2.0):
                self.denied(
                    "attempt-state-invalid",
                    self.store.finish,
                    attempt,
                    "running",
                    "completed",
                    "exited",
                    self.now,
                    exit_status=0,
                    output=count,
                    request=request,
                    proof=proof,
                )
            with (
                closing(sqlite3.connect(self.path)) as db,
                self.assertRaises(sqlite3.IntegrityError),
                db,
            ):
                db.execute(
                    "UPDATE runner_cleanup_scopes SET evidence_id=? WHERE attempt_id=?",
                    ("c" * 64, attempt),
                )
                db.execute(
                    "UPDATE runner_attempts SET state='completed',finished_ms=1001,reason='exited',exit_status=0,output_bytes=3 WHERE id=?",
                    (attempt,),
                )
            self.assertEqual(self.store.attempt(attempt).state, "running")
            self.assertEqual(
                self.store.finish(
                    attempt,
                    "running",
                    "completed",
                    "exited",
                    self.now,
                    exit_status=0,
                    output=2,
                    request=request,
                    proof=proof,
                ).output_bytes,
                2,
            )

    def test_recovery_policy_and_expiry_under_sqlite_writer_lock(self):
        manifest = replace(
            self.manifest, policy=replace(self.manifest.policy, teardown_seconds=1)
        )
        grant = self.approve(manifest)
        with self.store.lease():
            attempt = self.store.reserve(grant, PRINCIPAL, manifest, lambda: self.now)
            scope = CleanupScope(
                manifest.digest, self.adapter.allocation_inventory(attempt, manifest), 1
            )
            self.denied(
                "allocation-plan-invalid",
                self.store.progress,
                attempt,
                "approval-consumed",
                "launch-intent",
                lambda: self.now,
                scope=replace(scope, teardown_seconds=30),
            )
            self.store.progress(
                attempt,
                "approval-consumed",
                "launch-intent",
                lambda: self.now,
                scope=scope,
            )
            self.store.reconcile(self.now)
            self.denied(
                "cleanup-unverified",
                self.store.cleanup_request,
                attempt,
                PRINCIPAL,
                replace(scope, teardown_seconds=30),
                recovery=True,
            )
        # The observer hands back a timely proof while a separate writer owns SQLite.
        # Expiry occurs only after the recovery transaction has requested its lock.
        entered, holding, waiting = Event(), Event(), Event()
        monotonic = [10.0]
        observe = self.adapter.cleanup
        original_connect = sqlite3.connect

        def observe_while_locked(request):
            entered.set()
            self.assertTrue(holding.wait(4))
            return observe(request)

        def traced_connect(*args, **kwargs):
            db = original_connect(*args, **kwargs)
            db.set_trace_callback(
                lambda sql: (
                    waiting.set()
                    if holding.is_set() and sql == "BEGIN IMMEDIATE"
                    else None
                )
            )
            return db

        with (
            closing(original_connect(self.path)) as writer,
            ThreadPoolExecutor(1) as pool,
            patch(
                "specguard.runner_store.time.monotonic",
                side_effect=lambda: monotonic[0],
            ),
            patch("specguard.runner_store.sqlite3.connect", side_effect=traced_connect),
            patch.object(self.adapter, "cleanup", side_effect=observe_while_locked),
        ):
            result = pool.submit(self.make_controller().recover, OTHER, attempt)
            try:
                self.assertTrue(entered.wait(4))
                writer.execute("BEGIN IMMEDIATE")
                holding.set()
                self.assertTrue(waiting.wait(4))
                monotonic[0] = 11.0
            finally:
                writer.rollback()
                holding.set()
            self.denied("cleanup-unverified", result.result, 5)
        self.assertEqual(self.make_controller().reconcile(), attempt)
        self.assertEqual(
            self.make_controller().recover(OTHER, attempt).state, "recovered"
        )

    def test_migration_rollback_reopen_and_provenance(self):
        self.approve()
        self.adapter.cleanup_ok = False
        prior = self.execute(self.approve())
        self.adapter.cleanup_ok = True
        self.controller.recover(OTHER, prior.id)
        pending = self.approve()
        for version, schema in (
            (2, _RUNNER_SCHEMA_V2),
            (3, _RUNNER_SCHEMA_V3),
            (4, _RUNNER_SCHEMA_V4),
        ):
            path = self.path.with_name(f"prior-{version}.db")
            with (
                closing(sqlite3.connect(self.path)) as current,
                closing(sqlite3.connect(path)) as db,
            ):
                db.execute("PRAGMA journal_mode=WAL")
                db.execute(f"PRAGMA application_id={APPLICATION_ID}")
                db.execute(f"PRAGMA user_version={version}")
                original = {}
                for table, ddl in schema.items():
                    db.execute(ddl)
                    if ddl.startswith("CREATE TABLE"):
                        original[table] = current.execute(
                            f"SELECT * FROM {table} ORDER BY rowid"
                        ).fetchall()
                        for row in original[table]:
                            placeholders = ",".join("?" for _ in row)
                            db.execute(
                                f"INSERT INTO {table} VALUES ({placeholders})", row
                            )
                db.commit()
                db.set_authorizer(
                    lambda op, key, *_: (
                        sqlite3.SQLITE_DENY
                        if (op, key) == (sqlite3.SQLITE_PRAGMA, "user_version")
                        and _[0] is not None
                        else sqlite3.SQLITE_OK
                    )
                )
                with self.assertRaises(sqlite3.DatabaseError):
                    migrate(db, runner=True)
                db.set_authorizer(None)
                self.assertEqual(
                    db.execute("PRAGMA user_version").fetchone(), (version,)
                )
                for table, rows in original.items():
                    self.assertEqual(
                        db.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall(),
                        rows,
                    )
                self.assertEqual(
                    dict(
                        db.execute(
                            "SELECT name,sql FROM sqlite_schema WHERE type='trigger'"
                        )
                    ),
                    {
                        name: ddl
                        for name, ddl in schema.items()
                        if ddl.startswith("CREATE TRIGGER")
                    },
                )
            RunnerStore(path).lock_path.touch()
            for _ in range(2):
                store = RunnerStore.initialize(path)
                with closing(sqlite3.connect(path)) as db:
                    for table, rows in original.items():
                        saved = db.execute(
                            f"SELECT * FROM {table} ORDER BY rowid"
                        ).fetchall()
                        if version == 2 and table == "runner_events":
                            self.assertEqual(saved[:-1], rows)
                            event = saved[-1]
                            self.assertEqual(
                                event[1:6],
                                (
                                    pending,
                                    None,
                                    "schema-migration",
                                    "approval-invalidated",
                                    "legacy-unkeyed-grant",
                                ),
                            )
                            self.assertGreater(event[6], self.now)
                        elif version == 2 and table == "runner_approvals":
                            self.assertEqual(
                                saved,
                                [
                                    (*r[:7], "revoked", r[8]) if r[0] == pending else r
                                    for r in rows
                                ],
                            )
                        else:
                            self.assertEqual(saved, rows)
                self.assertEqual(store.attempt(prior.id).state, "recovered")
                self.assertIn(
                    OTHER,
                    [
                        e.principal
                        for e in store.events(self.base)
                        if e.kind == "recovered"
                    ],
                )

    def test_over_limit_v4_history_recovers_without_promoting_the_result(self):
        manifest = replace(
            self.manifest, policy=replace(self.manifest.policy, output_bytes=1)
        )
        self.adapter.cleanup_ok = False
        self.adapter.reply = Observation("exited", 0, b"x")
        consumed = self.approve(manifest)
        pending = self.approve(manifest)
        blocked = self.execute(consumed, manifest)
        path = self.path.with_name("blocked-v4.db")
        with (
            closing(sqlite3.connect(self.path)) as source,
            closing(sqlite3.connect(path)) as db,
        ):
            source.backup(db)
            with db:
                db.execute("DROP TRIGGER runner_attempt_transition")
                db.execute("UPDATE runner_attempts SET output_bytes=2")
                db.execute(_RUNNER_SCHEMA_V4["runner_attempt_transition"])
                db.execute("PRAGMA user_version=4")
            original_attempt = db.execute("SELECT * FROM runner_attempts").fetchone()
            original_scope = db.execute(
                "SELECT * FROM runner_cleanup_scopes"
            ).fetchone()
            original_events = db.execute(
                "SELECT * FROM runner_events ORDER BY id"
            ).fetchall()
        RunnerStore(path).lock_path.touch()
        self.denied("storage-unavailable", RunnerStore(path).events, self.base)
        RunnerStore.initialize(path)

        def restart():
            return RunnerController(
                RunnerStore(path), self.adapter, clock=lambda: self.now
            )

        self.denied("cleanup-unverified", restart().recover, OTHER, blocked.id)
        self.assertEqual(restart().reconcile(), blocked.id)
        self.adapter.cleanup_ok = True
        connect = sqlite3.connect

        def fail_recovery_event(*args, **kwargs):
            db = connect(*args, **kwargs)
            db.set_authorizer(
                lambda action, table, *_: (
                    sqlite3.SQLITE_DENY
                    if (action, table) == (sqlite3.SQLITE_INSERT, "runner_events")
                    else sqlite3.SQLITE_OK
                )
            )
            return db

        with patch(
            "specguard.runner_store.sqlite3.connect", side_effect=fail_recovery_event
        ):
            self.denied("storage-unavailable", restart().recover, OTHER, blocked.id)
        self.assertEqual(restart().reconcile(), blocked.id)
        with closing(connect(path)) as db:
            self.assertEqual(
                db.execute("SELECT * FROM runner_attempts").fetchone(), original_attempt
            )
            self.assertEqual(
                db.execute("SELECT * FROM runner_cleanup_scopes").fetchone(),
                original_scope,
            )
            self.assertEqual(
                db.execute("SELECT * FROM runner_events ORDER BY id").fetchall(),
                original_events,
            )

        ack = restart().recover(OTHER, blocked.id)
        self.assertEqual((ack.id, ack.state), (blocked.id, "recovered"))
        controller = restart()
        self.assertIsNone(controller.reconcile())
        self.denied("result-policy-invalid", controller.store.attempt, blocked.id)
        ctx = AuditContext(self.base, analyze_staged_snapshot(self.base))
        vault = ControlledEvidenceVault(self.base.audit_id, EvidenceStore())
        before = vault.export_json(ctx)
        (event,) = [
            e
            for e in vault.runner_history(ctx, controller.store)
            if e.attempt_id == blocked.id
        ]
        self.assertEqual(
            (event.kind, event.reason, event.manifest_digest),
            ("attempt-altered", "result-policy-invalid", None),
        )
        with closing(connect(path)) as db:
            self.assertEqual(
                db.execute("SELECT * FROM runner_attempts").fetchone(),
                (*original_attempt[:3], "recovered", *original_attempt[4:]),
            )
            scope = db.execute("SELECT * FROM runner_cleanup_scopes").fetchone()
            self.assertEqual(scope[:-1], original_scope[:-1])
            self.assertIsNotNone(scope[-1])
            events = db.execute("SELECT * FROM runner_events ORDER BY id").fetchall()
            self.assertEqual(events[:-1], original_events)
            self.assertEqual(
                events[-1][1:],
                (
                    consumed,
                    blocked.id,
                    OTHER,
                    "recovered",
                    "cleanup-verified",
                    self.now,
                ),
            )
        for grant in (consumed, pending):
            self.denied(
                "approval-invalid",
                controller.execute,
                self.base,
                manifest,
                PRINCIPAL,
                grant,
            )
        fresh = controller.approve(
            self.base, manifest, PRINCIPAL, 2000, decision_id=uuid4().hex
        )
        self.adapter.reply = Observation("exited", 0, b"xx")
        result = controller.execute(self.base, manifest, PRINCIPAL, fresh.id)
        self.assertEqual(
            (result.state, result.reason, result.output_bytes, result.exit_status),
            ("incomplete", "output-limit", 1, None),
        )
        self.assertEqual(vault.export_json(ctx), before)

    def test_unsafe_legacy_metadata_refuses_upgrade_without_copying_it(self):
        path = self.path.with_name("unsafe-v3.db")
        secret = "sk-synth-" + "x" * 16
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            for ddl in _RUNNER_SCHEMA_V3.values():
                db.execute(ddl)
            db.execute(f"PRAGMA application_id={APPLICATION_ID}")
            db.execute("PRAGMA user_version=3")
            db.execute(
                "INSERT INTO runner_approvals VALUES (?,?,?,?,?,1,2,'approved',0)",
                ("a" * 32, PRINCIPAL, secret, self.base.id, self.manifest.digest),
            )
        RunnerStore(path).lock_path.touch()
        self.denied("storage-unavailable", RunnerStore.initialize, path)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (3,))
            self.assertEqual(
                db.execute("SELECT count(*) FROM runner_events").fetchone(), (0,)
            )

    def test_v3_overrun_is_withheld_without_rewriting_historical_results(self):
        path = self.path.with_name("overrun-v3.db")
        manifest = replace(
            self.manifest, policy=replace(self.manifest.policy, output_bytes=1)
        )
        grant, attempt = "a" * 32, "b" * 32
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            for ddl in _RUNNER_SCHEMA_V3.values():
                db.execute(ddl)
            db.execute(f"PRAGMA application_id={APPLICATION_ID}")
            db.execute("PRAGMA user_version=3")
            db.execute(
                "INSERT INTO runner_approvals VALUES (?,?,?,?,?,10,30,'consumed',0)",
                (grant, PRINCIPAL, self.base.audit_id, self.base.id, manifest.digest),
            )
            db.execute(
                "INSERT INTO runner_attempts VALUES (?,?,?,'completed','exited',11,12,0,2,0)",
                (attempt, grant, manifest.canonical_bytes),
            )
            db.execute(
                "INSERT INTO runner_events VALUES (1,?,?,?,'completed','exited',12)",
                (grant, attempt, PRINCIPAL),
            )
        RunnerStore(path).lock_path.touch()
        store = RunnerStore.initialize(path)
        self.denied("result-policy-invalid", store.attempt, attempt)
        (event,) = store.events(self.base)
        self.assertEqual(
            (event.kind, event.reason, event.manifest_digest),
            ("attempt-altered", "result-policy-invalid", None),
        )
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(
                db.execute("SELECT state,output_bytes FROM runner_attempts").fetchone(),
                ("completed", 2),
            )

    def test_disabled_qemu_adapter_never_launches(self):
        path = self.path.with_name("image.bin")
        image_data = b"synthetic image identity fixture"
        path.write_bytes(image_data)
        image = ApprovedImage(
            path, hashlib.sha256(image_data).hexdigest(), len(image_data)
        )
        inventory = QemuInventory("10.2.1", True, True)
        manifest = replace(self.manifest, image_digest=image.sha256)
        controller = RunnerController(
            self.store, QemuAdapter(inventory, image), clock=lambda: self.now
        )
        with patch(
            "subprocess.Popen", side_effect=AssertionError("unexpected host process")
        ):
            approval = controller.approve(
                self.base, manifest, PRINCIPAL, 2000, decision_id=uuid4().hex
            )
            attempt = controller.execute(self.base, manifest, PRINCIPAL, approval.id)
        self.assertEqual(
            (attempt.state, attempt.reason), ("incomplete", "runner-disabled")
        )
        self.assertIsNone(attempt.started_ms)

    def test_capability_inventory_and_image_checks_fail_closed(self):
        path = self.path.with_name("image.bin")
        path.write_bytes(b"image")
        image = ApprovedImage(path, hashlib.sha256(b"image").hexdigest(), 5)
        manifest = replace(self.manifest, image_digest=image.sha256)
        self.assertEqual(QemuAdapter().preflight(manifest), "qemu-unavailable")
        self.assertEqual(
            QemuAdapter(QemuInventory("10.2.1", False, None), image).preflight(
                manifest
            ),
            "kvm-unavailable",
        )
        self.assertEqual(
            QemuAdapter(QemuInventory("10.2.1", True, False), image).preflight(
                manifest
            ),
            "kvm-unverified",
        )
        qmp = QemuInventory("10.2.1", True, True)
        self.assertEqual(QemuAdapter(qmp).preflight(manifest), "image-unapproved")
        self.assertEqual(
            QemuAdapter(qmp, image).preflight(self.manifest), "image-mismatch"
        )
        path.write_bytes(b"other")
        self.assertEqual(QemuAdapter(qmp, image).preflight(manifest), "image-mismatch")
        path.unlink()
        self.assertEqual(
            QemuAdapter(qmp, image).preflight(manifest), "image-unavailable"
        )

    def test_image_check_distinguishes_descriptor_timestamp_representation_from_mutation(
        self,
    ):
        path = self.path.with_name("raw-image")
        path.write_bytes(b"raw fixture")
        image = ApprovedImage(path, hashlib.sha256(b"raw fixture").hexdigest(), 11)
        actual_fstat = os.fstat
        info = path.lstat()

        def descriptor(fd, changed=False):
            real = actual_fstat(fd)
            return SimpleNamespace(
                st_dev=real.st_dev,
                st_ino=real.st_ino,
                st_mode=real.st_mode,
                st_size=real.st_size,
                st_mtime_ns=real.st_mtime_ns,
                st_ctime_ns=info.st_ctime_ns + (2 if changed else 1),
            )

        with patch("specguard.runner_qemu.os.fstat", side_effect=descriptor):
            self.assertIsNone(image.check())
        with patch("specguard.runner_qemu.os.fstat") as fstat:
            fstat.side_effect = lambda fd: descriptor(fd, changed=fstat.call_count == 2)
            self.assertEqual(image.check(), "image-mismatch")

    def test_principal_is_attributed_without_reusing_session_proof(self):
        session = Session(clock=lambda: self.now)
        self.assertIsNone(session.authenticated_principal(b"bad"))
        token = session.exchange(session.begin().encode()).encode()
        principal = session.authenticated_principal(token)
        self.assertEqual(len(principal), 32)
        self.assertNotIn(principal.encode(), token)
        self.assertEqual(session.authenticated_principal(token), principal)
        session.clear()
        self.assertIsNone(session.authenticated_principal(token))
