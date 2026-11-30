"""Independent v3 component checks. Only inert in-memory allocation is simulated."""

import hashlib
import sqlite3
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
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
from specguard.runner_store import CleanupScope, RunnerStore
from specguard.specification import (
    SpecFormat,
    inspect_output_secrets,
    stage_specification,
)
from specguard.static_analysis import analyze_staged_snapshot
from specguard.storage import _RUNNER_SCHEMA_V2, APPLICATION_ID

ACTOR = "a" * 32


class Observer:
    def __init__(self):
        self.inventory = ResourceInventory("observer-a", ("fixture.marker",))
        self.live = set()
        self.visits = []
        self.allow_cleanup = True
        self.after_start = lambda: None

    def preflight(self, manifest):
        return None

    def allocation_inventory(self, attempt, manifest):
        return self.inventory

    def start(self, attempt, manifest, inventory):
        self.live.add(attempt)
        self.after_start()

    def collect(self, attempt):
        return Observation("exited", 0, b"")

    def cleanup(self, request):
        self.visits.append((request, frozenset(self.live)))
        if self.allow_cleanup and request.inventory == self.inventory:
            self.live.discard(request.attempt_id)
        absent = self.allow_cleanup and request.attempt_id not in self.live
        return CleanupProof(
            request.attempt_id,
            absent,
            absent,
            request.environment_id,
            self.inventory.inventory_id,
            self.inventory.resources,
            request.principal,
            request.phase,
            request.challenge,
            hashlib.sha256(request.challenge.encode()).hexdigest(),
        )


class CandidateReview(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / "component.db"
        self.store = RunnerStore.initialize(self.path)
        spec = stage_specification(
            b"## SG-R033\nOne grant.\n### SG-R033-AC01\nUse once.\n",
            SpecFormat.MARKDOWN,
        )
        self.base = stage_baseline(
            "independent", spec, Snapshot("1" * 40, "2" * 40, {}, {}, frozenset())
        )
        self.manifest = Manifest.for_baseline(
            self.base, Invocation("/fixture/check", ("one",)), "3" * 64
        )
        self.now = 10
        self.observer = Observer()
        self.controller = self.reopen()

    def clock(self):
        return self.now

    def reopen(self, observer=None):
        return RunnerController(
            RunnerStore(self.path), observer or self.observer, clock=self.clock
        )

    def issue(self, decision=None, **overrides):
        args = {
            "baseline": self.base,
            "manifest": self.manifest,
            "principal": ACTOR,
            "expires_ms": 30,
            "decision_id": decision or uuid4().hex,
        }
        return self.reopen().approve(**(args | overrides))

    def execute(self, grant):
        return self.controller.execute(self.base, self.manifest, ACTOR, grant.id)

    def query(self, statement, args=()):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(statement, args).fetchall()

    def test_approval_single_decision_concurrent_payload_conflicts_and_restart(self):
        key = uuid4().hex
        gate = threading.Barrier(5, timeout=6)

        def retry(_):
            gate.wait()
            return self.issue(key)

        with ThreadPoolExecutor(5) as workers:
            grants = list(workers.map(retry, range(5)))
        self.assertEqual(len(set(grants)), 1)
        for change in (
            {"expires_ms": 31},
            {"principal": "b" * 32},
            {"manifest": replace(self.manifest, image_digest="4" * 64)},
        ):
            with self.assertRaisesRegex(RunnerDenied, "approval-conflict"):
                self.issue(key, **change)
        self.assertEqual(self.execute(grants[0]).state, "completed")
        self.assertEqual(self.issue(key), replace(grants[0], state="consumed"))
        with self.assertRaisesRegex(RunnerDenied, "approval-invalid"):
            self.execute(grants[0])
        for table in ("runner_decisions", "runner_approvals", "runner_attempts"):
            self.assertEqual(self.query(f"SELECT count(*) FROM {table}"), [(1,)])

    def test_actual_intent_samples_expiry_after_writer(self):
        grant = self.issue()
        ready = threading.Event()
        wait = threading.Event()
        locked = threading.Event()
        original = sqlite3.connect
        observer = self.observer

        def plan(*_):
            ready.set()
            if not locked.wait(5):
                raise AssertionError("missing writer")
            return observer.inventory

        def connect(*args, **kwargs):
            db = original(*args, **kwargs)
            db.set_trace_callback(
                lambda sql: (
                    wait.set() if locked.is_set() and sql == "BEGIN IMMEDIATE" else None
                )
            )
            return db

        with (
            closing(original(self.path)) as writer,
            patch.object(observer, "allocation_inventory", plan),
            patch.object(sqlite3, "connect", connect),
            ThreadPoolExecutor(1) as pool,
        ):
            future = pool.submit(self.execute, grant)
            try:
                self.assertTrue(ready.wait(5))
                writer.execute("BEGIN IMMEDIATE")
                locked.set()
                self.assertTrue(wait.wait(5))
                self.now = 30
            finally:
                writer.rollback()
                locked.set()
            self.assertEqual(future.result(timeout=6).reason, "approval-invalid")
        self.assertEqual(
            self.query("SELECT count(*) FROM runner_cleanup_scopes"), [(0,)]
        )
        self.assertFalse(observer.visits)

    def test_post_start_storage_fault_cleans_live_marker_before_return(self):
        grant = self.issue()
        original = sqlite3.connect
        armed = threading.Event()
        self.observer.after_start = armed.set

        def connect(*args, **kwargs):
            db = original(*args, **kwargs)
            if armed.is_set():
                db.set_authorizer(
                    lambda op, table, col, *_: (
                        sqlite3.SQLITE_DENY
                        if (op, table, col)
                        == (sqlite3.SQLITE_UPDATE, "runner_attempts", "started_ms")
                        else sqlite3.SQLITE_OK
                    )
                )
            return db

        with (
            patch.object(sqlite3, "connect", connect),
            self.assertRaisesRegex(RunnerDenied, "storage-unavailable"),
        ):
            self.execute(grant)
        ((request, allocated),) = self.observer.visits
        self.assertEqual(allocated, {request.attempt_id})
        self.assertFalse(self.observer.live)
        self.assertEqual(
            self.query("SELECT state FROM runner_attempts"), [("launch-intent",)]
        )
        self.assertEqual(self.reopen().reconcile(), request.attempt_id)
        with self.assertRaisesRegex(RunnerDenied, "cleanup-blocked"):
            self.issue()

    def test_disjoint_observer_and_stale_challenge_cannot_clear_block(self):
        self.observer.allow_cleanup = False
        blocked = self.execute(self.issue())
        self.assertEqual(blocked.state, "cleanup-blocked")
        spare = Observer()
        spare.inventory = replace(spare.inventory, inventory_id="observer-b")
        with self.assertRaisesRegex(RunnerDenied, "cleanup-unverified"):
            self.reopen(spare).recover(ACTOR, blocked.id)
        self.assertEqual(self.reopen().reconcile(), blocked.id)
        rejected_request = spare.visits[-1][0]
        spare.inventory = self.observer.inventory
        old_reply = spare.cleanup(rejected_request)
        with (
            patch.object(spare, "cleanup", return_value=old_reply),
            self.assertRaisesRegex(RunnerDenied, "cleanup-unverified"),
        ):
            self.reopen(spare).recover(ACTOR, blocked.id)
        self.assertEqual(self.reopen().reconcile(), blocked.id)
        self.observer.allow_cleanup = True
        self.assertEqual(self.reopen().recover(ACTOR, blocked.id).state, "recovered")
        self.assertNotEqual(
            rejected_request.challenge, self.observer.visits[-1][0].challenge
        )
        self.assertFalse(self.observer.live)

    def test_reserved_attempt_cannot_complete_at_store_boundary(self):
        grant = self.issue()
        with self.store.lease():
            attempt = self.store.reserve(grant.id, ACTOR, self.manifest, self.clock)
            with self.assertRaisesRegex(RunnerDenied, "attempt-state-invalid"):
                self.store.finish(
                    attempt,
                    "approval-consumed",
                    "completed",
                    "exited",
                    12,
                    exit_status=0,
                )
            with self.assertRaisesRegex(RunnerDenied, "attempt-state-invalid"):
                self.store.progress(attempt, "approval-consumed", "running", self.clock)
        self.assertEqual(
            self.query("SELECT state FROM runner_attempts"), [("approval-consumed",)]
        )

    def test_vault_integrity_preserves_preexisting_report_and_captured_verdict(self):
        ctx = AuditContext(self.base, analyze_staged_snapshot(self.base))
        vault = ControlledEvidenceVault(self.base.audit_id, EvidenceStore())
        imported = vault.import_report(
            self.base,
            b'<testsuite><testcase name="old"/></testsuite>',
            key="old",
            source="fixture",
            acquired_at=datetime(2026, 1, 1, tzinfo=UTC),
        )
        capture = vault.capture(ctx)
        old = vault.export_json(ctx)
        self.assertEqual(vault.reopen(ctx)["reports"][0]["id"], imported.id)
        self.assertEqual(vault.reopen(ctx)["verdict_history"][0]["id"], capture)
        valid = self.execute(self.issue())
        damaged = self.execute(self.issue())
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "UPDATE runner_attempts SET manifest=? WHERE id=?",
                (b"damaged", damaged.id),
            )
        history = vault.runner_history(ctx, RunnerStore(self.path))
        self.assertEqual(
            [
                (e.kind, e.manifest_digest)
                for e in history
                if e.attempt_id == damaged.id
            ],
            [("attempt-altered", None)],
        )
        self.assertIn(
            "completed", [e.kind for e in history if e.attempt_id == valid.id]
        )
        self.assertEqual(old, vault.export_json(ctx))

    def test_covered_inventory_label_withheld_before_persistence(self):
        covered = "sk-synth-" + "x" * 16
        self.assertEqual(inspect_output_secrets(covered.encode()), "api_token")
        with patch.object(
            self.observer,
            "allocation_inventory",
            side_effect=lambda *_: ResourceInventory(covered, ("fixture.marker",)),
        ):
            self.execute(self.issue())
        blobs = self.query("SELECT scope FROM runner_cleanup_scopes")
        self.assertFalse(
            any(covered.encode() in payload for (payload,) in blobs),
            "covered synthetic marker persisted in cleanup inventory",
        )

    def test_legacy_grant_invalidation_is_auditable(self):
        path = self.path.with_name("legacy.db")
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            for statement in _RUNNER_SCHEMA_V2.values():
                db.execute(statement)
            db.execute(f"PRAGMA application_id={APPLICATION_ID}")
            db.execute("PRAGMA user_version=2")
            db.execute(
                "INSERT INTO runner_approvals VALUES (?,?,?,?,?,10,30,'approved',0)",
                (
                    "f" * 32,
                    ACTOR,
                    self.base.audit_id,
                    self.base.id,
                    self.manifest.digest,
                ),
            )
            db.execute(
                "INSERT INTO runner_events(approval_id,principal,kind,at_ms) VALUES (?,?,'approved',10)",
                ("f" * 32, ACTOR),
            )
        RunnerStore(path).lock_path.touch()
        upgraded = RunnerStore.initialize(path)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(
                db.execute("SELECT state FROM runner_approvals").fetchone(),
                ("revoked",),
            )
        self.assertGreater(
            len(upgraded.events(self.base)),
            1,
            "migration changed authority without an audit event",
        )

    def test_store_validates_output_against_approved_policy(self):
        self.manifest = replace(
            self.manifest, policy=replace(self.manifest.policy, output_bytes=1)
        )
        grant = self.issue()
        with self.store.lease():
            attempt = self.store.reserve(grant.id, ACTOR, self.manifest, self.clock)
            scope = CleanupScope(
                self.manifest.digest,
                self.observer.inventory,
                self.manifest.policy.teardown_seconds,
            )
            self.store.progress(
                attempt, "approval-consumed", "launch-intent", self.clock, scope=scope
            )
            self.store.progress(attempt, "launch-intent", "running", self.clock)
            request = self.store.cleanup_request(attempt, ACTOR, scope)
            proof = self.observer.cleanup(request)
            try:
                result = self.store.finish(
                    attempt,
                    "running",
                    "completed",
                    "exited",
                    20,
                    exit_status=0,
                    output=2,
                    request=request,
                    proof=proof,
                )
            except RunnerDenied:
                return
            self.assertNotEqual(
                result.state,
                "completed",
                "two captured bytes exceeded the approved one-byte cap",
            )

    def test_cleanup_request_deadline_respects_committed_policy(self):
        self.manifest = replace(
            self.manifest, policy=replace(self.manifest.policy, teardown_seconds=1)
        )
        grant = self.issue()
        with self.store.lease():
            attempt = self.store.reserve(grant.id, ACTOR, self.manifest, self.clock)
            scope = CleanupScope(self.manifest.digest, self.observer.inventory, 1)
            self.store.progress(
                attempt, "approval-consumed", "launch-intent", self.clock, scope=scope
            )
            self.store.reconcile(11)
            saved = self.store.recovery_scope(attempt)
            self.assertEqual(saved.teardown_seconds, 1)
            try:
                request = self.store.cleanup_request(
                    attempt, ACTOR, replace(saved, teardown_seconds=30), recovery=True
                )
            except RunnerDenied:
                return
            self.assertLessEqual(
                request.deadline - time.monotonic(),
                1,
                "store issued a deadline longer than the durable recovery policy",
            )
