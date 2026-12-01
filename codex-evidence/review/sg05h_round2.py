"""Reviewer-owned controls for the v4 migration, evidence sinks and AI test schedule."""

import sqlite3
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from threading import Event
from unittest.mock import patch

import sg05h_rereview as prior

from specguard.evidence import AuditContext, ControlledEvidenceVault, EvidenceStore
from specguard.runner import RunnerController
from specguard.runner_contract import Observation, RunnerDenied, inspect_output_secrets
from specguard.runner_store import RunnerStore
from specguard.static_analysis import analyze_staged_snapshot
from specguard.storage import _RUNNER_SCHEMA_V3, APPLICATION_ID


class UpgradeAndEvidence(unittest.TestCase):
    def setUp(self):
        self.case = prior.CandidateReview()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)

    def test_raw_unkeyed_approval_cannot_be_reserved(self):
        c = self.case
        good = c.issue()
        unkeyed = "0" * 32
        with closing(sqlite3.connect(c.path)) as db, db:
            db.execute(
                "INSERT INTO runner_approvals SELECT ?,principal,audit_id,baseline_id,"
                "manifest_digest,issued_ms,expires_ms,state,revoked_before_intent "
                "FROM runner_approvals WHERE id=?",
                (unkeyed, good.id),
            )
        with self.assertRaises(RunnerDenied):
            c.execute(replace(good, id=unkeyed))
        self.assertEqual(c.query("SELECT count(*) FROM runner_attempts"), [(0,)])
        self.assertEqual(c.execute(good).state, "completed")

    def test_indeterminate_event_inspection_rolls_back_new_authority(self):
        c = self.case

        def inspect(value):
            if value == b"approved":
                return None
            return inspect_output_secrets(value)

        with (
            patch(
                "specguard.runner_contract.inspect_output_secrets", side_effect=inspect
            ),
            self.assertRaisesRegex(RunnerDenied, "metadata-unavailable"),
        ):
            c.issue()
        for table in ("runner_approvals", "runner_decisions", "runner_events"):
            self.assertEqual(c.query(f"SELECT count(*) FROM {table}"), [(0,)])
        self.assertEqual(c.issue().state, "approved")

    def test_overrun_and_cleanup_diagnostics_are_inert_for_vault(self):
        c = self.case
        c.manifest = replace(
            c.manifest, policy=replace(c.manifest.policy, output_bytes=1)
        )
        ctx = AuditContext(c.base, analyze_staged_snapshot(c.base))
        vault = ControlledEvidenceVault(c.base.audit_id, EvidenceStore())
        vault.capture(ctx)
        before = vault.export_json(ctx)
        marker = b"sk-synth-" + b"Z" * 16
        self.assertEqual(inspect_output_secrets(marker), "api_token")
        with patch.object(
            c.observer, "collect", return_value=Observation("exited", 0, marker)
        ):
            over = c.execute(c.issue())
        self.assertEqual(
            (over.state, over.reason, over.output_bytes, over.exit_status),
            ("incomplete", "output-limit", 1, None),
        )
        with patch.object(
            c.observer, "cleanup", side_effect=ValueError(marker.decode())
        ):
            blocked = c.execute(c.issue())
        self.assertEqual(blocked.state, "cleanup-blocked")
        self.assertEqual(c.reopen().recover(prior.ACTOR, blocked.id).state, "recovered")
        self.assertFalse(
            any(e.kind == "completed" for e in vault.runner_history(ctx, c.store))
        )
        self.assertEqual(vault.export_json(ctx), before)
        self.assertNotIn(marker, before)
        with closing(sqlite3.connect(c.path)) as db:
            self.assertNotIn(marker.decode(), "\n".join(db.iterdump()))
            for file in c.path.parent.glob(c.path.name + "*"):
                self.assertNotIn(marker, file.read_bytes())

    def _upgraded_block(self, historical_count):
        c = self.case
        c.manifest = replace(
            c.manifest, policy=replace(c.manifest.policy, output_bytes=1)
        )
        c.observer.allow_cleanup = False
        with patch.object(
            c.observer, "collect", return_value=Observation("exited", 0, b"x")
        ):
            blocked = c.execute(c.issue())
        path = c.path.with_name("legacy.db")
        with (
            closing(sqlite3.connect(c.path)) as source,
            closing(sqlite3.connect(path)) as target,
            target,
        ):
            target.execute("PRAGMA journal_mode=WAL")
            target.execute("PRAGMA foreign_keys=ON")
            target.execute(f"PRAGMA application_id={APPLICATION_ID}")
            target.execute("PRAGMA user_version=3")
            for statement in _RUNNER_SCHEMA_V3.values():
                target.execute(statement)
            for table in (
                "runner_approvals",
                "runner_decisions",
                "runner_attempts",
                "runner_cleanup_scopes",
                "runner_events",
            ):
                rows = source.execute(f"SELECT * FROM {table}").fetchall()
                placeholders = ",".join("?" for _ in rows[0])
                target.executemany(f"INSERT INTO {table} VALUES ({placeholders})", rows)
            # v3 finish accepted the global ceiling, including on the branch that
            # recorded unverified cleanup. Only the historical count varies.
            target.execute(
                "UPDATE runner_attempts SET output_bytes=?", (historical_count,)
            )
        RunnerStore(path).lock_path.touch()
        upgraded = RunnerStore.initialize(path)
        c.observer.allow_cleanup = True
        controller = RunnerController(upgraded, c.observer, clock=c.clock)
        self.assertEqual(controller.reconcile(), blocked.id)
        self.assertIn(blocked.id, c.observer.live)
        if historical_count > 1:
            self.assertEqual(
                [e.kind for e in upgraded.events(c.base) if e.attempt_id],
                ["attempt-altered"],
            )
        try:
            controller.recover(prior.ACTOR, blocked.id)
        except RunnerDenied as exc:
            with closing(sqlite3.connect(path)) as db:
                state = db.execute(
                    "SELECT state,output_bytes,evidence_id FROM runner_attempts "
                    "JOIN runner_cleanup_scopes ON attempt_id=id"
                ).fetchone()
            self.assertFalse(c.observer.live)
            restarted = RunnerController(RunnerStore(path), clock=c.clock)
            self.assertEqual(restarted.reconcile(), blocked.id)
            with self.assertRaisesRegex(RunnerDenied, "cleanup-blocked"):
                restarted.approve(
                    c.base, c.manifest, prior.ACTOR, 30, decision_id="5" * 32
                )
            self.fail(
                f"fresh cleanup observed absence, recovery returned {exc.code}, reopened {state}"
            )
        self.assertIsNone(controller.reconcile())
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(
                db.execute("SELECT state,output_bytes FROM runner_attempts").fetchone(),
                ("recovered", historical_count),
            )

    def test_verified_recovery_after_migrating_at_limit(self):
        self._upgraded_block(1)

    def test_verified_recovery_after_migrating_over_limit(self):
        self._upgraded_block(2)


class AISchedules(unittest.TestCase):
    def run_order(self, interleave):
        # Use the actual regression method, its in-memory Capture and its futures.
        # Change only the order in which the worker tasks may reach approve.
        tests_path = str(Path(__file__).resolve().parents[2] / "tests")
        with patch.object(sys, "path", [tests_path, *sys.path]):
            import test_ai
        case = test_ai.ControlledAITests()
        case.setUp()
        first_approved, second_approved, first_finished = Event(), Event(), Event()
        outcomes = []

        class ScheduledPool(ThreadPoolExecutor):
            submissions = 0

            def submit(self, fn, *args, **kwargs):
                index = self.submissions
                self.submissions += 1

                def worker():
                    if index:
                        gate = first_finished if interleave else first_approved
                        if not gate.wait(5):
                            raise AssertionError("schedule timeout")
                    value = fn(*args, **kwargs)
                    (second_approved if index else first_approved).set()
                    return value

                return super().submit(worker)

        dispatch = case.ai.dispatch

        def observe(*args):
            if not interleave and not second_approved.wait(5):
                raise AssertionError("schedule timeout")
            result = dispatch(*args)
            outcomes.append(result)
            first_finished.set()
            return result

        with (
            patch.object(test_ai, "ThreadPoolExecutor", ScheduledPool),
            patch.object(case.ai, "dispatch", observe),
        ):
            if interleave:
                with self.assertRaisesRegex(
                    AssertionError, "Element counts were not equal"
                ):
                    case.test_concurrent_approvals_only_latest_and_context_bound_result()
            else:
                case.test_concurrent_approvals_only_latest_and_context_bound_result()
        self.assertEqual(len(case.transport.requests), 1)
        if interleave:
            self.assertEqual([item.code for item in outcomes], ["complete", "complete"])
            self.assertIs(outcomes[0], outcomes[1])
        else:
            self.assertEqual(
                [item.code for item in outcomes],
                ["consent-required", "complete", "operation-conflict"],
            )

    def test_both_approvals_before_dispatch(self):
        self.run_order(False)

    def test_first_dispatch_before_second_approval(self):
        self.run_order(True)
