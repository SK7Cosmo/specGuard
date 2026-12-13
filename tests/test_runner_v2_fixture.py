"""Run the pinned effective fixture graphs against the in-process candidate."""

import json
import runpy
import sqlite3
import tempfile
import unittest
from contextlib import closing, contextmanager
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from runner_v2_test_support import FixtureDetector, observe, trace

from specguard.runner_v2 import FixtureProtocol
from specguard.runner_v2_fixture import (
    NS, SETUP_WINDOWS, FixtureAttempt, FixtureAuthority, ProducerCustody, blob, heartbeat_stop, pin,
)
from specguard.runner_v2_fixture_store import SURFACES, FixtureStore
from specguard.runner_v2_source import MountObservation, SourcePlan
from specguard.runner_v2_wire import HEADER, PIN_KEYS, Binding, FrameKind, ProtocolDenied, canonical, sha


ROOT = Path(__file__).resolve().parents[1]
PACKETS = ROOT / "codex-evidence/implement"
R2 = PACKETS / "SG-05H-B01A-R2"
R3 = PACKETS / "SG-05H-B01A-R3"
COLLECTION_FIELDS = {
    "CONFINEMENT-WRITER-REMAINS": "writer_inventory",
    "CONFINEMENT-LINK-COUNT": "artifact_link_count",
}


def read(path):
    return json.loads(path.read_bytes())


class FixtureOracles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # These pinned routines resolve the input overlay only. Run candidate checks independently.
        overlay = runpy.run_path(str(R3 / "verify_overlay.py"))
        inherited = runpy.run_path(str(R2 / "verify_packet.py"))
        cls.summary, _, cls.graphs, _, cls.cases = overlay["resolved"](
            ROOT, read(R2 / "MANIFEST.json"), read(R3 / "overlay.json"), inherited["raw_blob"])
        assert overlay["binding_map"](cls.graphs, cls.cases) == read(R3 / "bindings.json")
        cls.shared = cls.summary["shared"]
        cls.prior = blob(cls.summary["recovery"]["block"]["prior_record"])
        cls.guest_profile = next(c["fixture"]["controls"]["guest_profile_facts"] for name, c in cls.cases.items()
                                 if name == "CONFINEMENT-EXACT")
        cls.canary = bytes.fromhex(cls.cases["CUSTODY-SPLIT-CANARY"]["fixture"]["controls"]["known_fixture_marker_hex"])

    def test_approver_loss_during_wait_at_simulated_durable_boundary(self):
        for case_id in ("DB-APPROVER-ROLE-LOSS-FIRST", "DB-APPROVER-ROLE-COMMIT-FIRST"):
            with self.subTest(case=case_id), tempfile.TemporaryDirectory(prefix="specguard-b01-fixture-") as directory:
                case = self.cases[case_id]
                fixture, expected = case["fixture"], case["expected"]
                graph = self.graphs[fixture["graph"]]
                database = Path(directory) / "fixture.sqlite3"
                with self.fixture_store(database) as store:
                    result = self.order_case(store, graph, dict(fixture["steps"]), fixture["controls"])
                    self.assertEqual(result["projection_after"], expected["projection_after"])

    def test_admission_requires_live_custody_and_authenticated_event(self):
        graph = self.graphs["base"]
        cases = {
            "never-consumed": "authority-custody", "lease-lost": "authority-custody",
            "local-binding-lost": "authority-custody", "durable-binding-lost": "authority-custody",
            "durable-intent-changed": "authority-custody", "peer-lost": "authority-peer",
            "seal-absent": "record-schema", "event-absent": "admission-journal",
            "event-sequence-changed": "admission-journal", "event-time-changed": "admission-event-order",
        }
        for condition, reason in cases.items():
            with self.subTest(condition=condition), tempfile.TemporaryDirectory() as folder:
                with self.fixture_store(Path(folder) / "fixture.db") as store:
                    store.seed_history(self.prior)
                    authority = FixtureAuthority(graph, store)
                    if condition != "never-consumed":
                        authority, _ = self.consumed(store, graph)
                    stage = self.stage(store, graph)
                    offer = deepcopy(graph["seal"])
                    if condition != "event-absent":
                        self.journal(authority, stage, offer)
                    if condition == "lease-lost":
                        authority.active_lease = None
                    if condition == "local-binding-lost":
                        authority.consumed_grants.clear()
                    if condition == "durable-binding-lost":
                        store.db.execute("UPDATE grant_consumption SET released=1")
                    if condition == "durable-intent-changed":
                        store.db.execute("UPDATE grant_consumption SET intent=?", (b"changed",))
                    if condition == "peer-lost":
                        authority.state["attested_peer_uid"] = "2007"
                    if condition == "event-sequence-changed":
                        offer["journalSequence"] = str(int(offer["journalSequence"]) + 1)
                    at = int(offer["eventHi"]) + int(condition == "event-time-changed")
                    if condition == "seal-absent":
                        offer = None
                    before = store.evidence_snapshot()
                    reached = []

                    def sample():
                        reached.append(at)
                        self.assertEqual(store.evidence_snapshot(), before)
                        self.assertEqual(store.db.execute("SELECT data FROM record WHERE attempt=?", (stage.attempt,)).fetchone(),
                                         (stage.candidate,))
                        return at

                    with self.assertRaisesRegex(ProtocolDenied, f"^{reason}$"):
                        store.admit(stage, offer, authority, sample)
                    self.assertEqual(reached, [] if offer is None else [at])
                    self.assertIsNone(store.staged(stage.attempt))
                    with self.fixture_store(store.path, reopen=True) as reopened:
                        self.assertEqual(reopened.evidence_snapshot(), before)
                        self.assertEqual(reopened.prior_history(), self.prior)
                    trace("admission-negative", control=condition, reason=reason, samples=reached,
                          unchanged=store.evidence_snapshot() == before)

    def test_stage_requires_bound_detector(self):
        graph = self.graphs["base"]
        for detector in (None, FixtureDetector("clear", policy_pin="wrong")):
            with self.subTest(detector=detector), tempfile.TemporaryDirectory() as folder:
                with FixtureStore(Path(folder) / "fixture.db", detector=detector) as store:
                    before = store.evidence_snapshot()
                    with self.assertRaisesRegex(ProtocolDenied, "^inspection-detector$"):
                        store.stage(graph, self.shared)
                    self.assertIsNone(store.staged(graph["lease"]["attempt"]))
                    self.assertEqual(store.evidence_snapshot(), before)

    def fixture_detector(self):
        return FixtureDetector("clear", self.canary, policy_pin=pin(self.shared["policy"]["detector"]))

    def fixture_store(self, path, *, reopen=False, detector=None):
        return FixtureStore(path, reopen=reopen, detector=self.fixture_detector() if detector is None else detector)

    def stage(self, store, graph, **capture):
        return store.stage(graph, self.shared, **capture)

    def consumed(self, store, graph):
        authority = FixtureAuthority(graph, store)
        attempt = FixtureAttempt(authority)
        state, times = authority.state, graph["time"]
        grant, uid = state["grant"], state["attested_peer_uid"]
        attempt.open_pair(canonical(state["pair"]), int(times["pair_open"]), uid=uid)
        attempt.confirm(canonical(grant), int(times["grant_issue"]), actor=grant["approver"], same_origin=True)
        attempt.consume(graph["lease"], int(times["intent"]), uid=uid, intent=graph["intent"], lease_available=True)
        return authority, attempt

    @staticmethod
    def journal(authority, staged, seal):
        authority.observe_journal_event(staged, seal["journalSequence"], seal["eventLo"], seal["eventHi"])

    def commit(self, store, graph):
        authority, _ = self.consumed(store, graph)
        staged = self.commit_consumed(store, graph, authority)
        authority.release(int(graph["seal"]["eventHi"]))
        return staged

    def commit_consumed(self, store, graph, authority):
        staged = self.stage(store, graph)
        self.journal(authority, staged, graph["seal"])
        store.admit(staged, graph["seal"], authority, int(graph["seal"]["eventHi"]))
        return staged

    @contextmanager
    def unproved_commit(self, store):
        attempts = []

        def authorize(action, operation, *_):
            if action == sqlite3.SQLITE_TRANSACTION and operation == "COMMIT":
                attempts.append(operation)
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        store.db.set_authorizer(authorize)
        try:
            yield
        finally:
            store.db.set_authorizer(None)
        self.assertEqual(attempts, ["COMMIT"])

    def replay_surfaces(self, store, stage, seal, graph, at, reason):
        disclosures, decisions = [], {}
        for surface in SURFACES:
            # Reopen exercises a separate store and the other surfaces use its read-only snapshot.
            with self.fixture_store(store.path, reopen=True) as handle:
                reader = FixtureAuthority(graph, handle)
                try:
                    disclosures.append(handle.replay(stage, seal, reader, at, surface=surface))
                    decisions[surface] = "disclosed"
                except ProtocolDenied as denied:
                    self.assertIsNone(denied.wire_reply)
                    decisions[surface] = str(denied)
        trace("protected-surfaces", decisions=decisions, rows=store.projection(stage.attempt))
        self.assertEqual(decisions, dict.fromkeys(SURFACES, reason))
        return disclosures

    def test_persistence_frozen_cases(self):
        for name, case in self.cases.items():
            if case["component"] != "persistence":
                continue
            with self.subTest(case=name), tempfile.TemporaryDirectory(prefix="specguard-b01-fixture-") as directory:
                database = Path(directory) / "fixture.sqlite3"
                graph = self.graphs[case["fixture"]["graph"]]
                fixture = case["fixture"]
                steps, controls = dict(fixture["steps"]), fixture["controls"]
                with self.fixture_store(database) as store:
                    store.seed_history(self.prior)
                    if name.startswith("DB-REPLAY-") or name == "DB-LOST-REPLY":
                        actual = self.replay_case(store, graph, steps, controls)
                    elif name.startswith("DB-DUPLICATE-"):
                        actual = self.collision_case(store, graph, steps, controls)
                    elif name.startswith("DB-ROLLBACK-"):
                        actual = self.rollback_case(store, graph, steps, controls)
                    else:
                        actual = self.order_case(store, graph, steps, controls)
                    actual["prior_history"] = "byte_identical" if store.prior_history() == self.prior else "changed"
                    self.assert_observation(actual, case)

    def assert_graph_rows(self, store, stage, offered):
        snapshot = store.evidence_snapshot()
        attempt = stage.attempt
        selected = {table: tuple(row for row in rows if row[1 if table == "receipt" else 0] == attempt)
                    for table, rows in snapshot.items()}
        raw = canonical(offered)
        self.assertEqual(selected, {
            "admission": ((attempt,),), "record": ((attempt, stage.candidate),), "seal": ((attempt, raw),),
            "artifact": tuple((attempt, index, value) for index, value in sorted(stage.artifacts)),
            "link": tuple((attempt, *link) for link in sorted(stage.links)), "history": ((attempt, b"proof_only"),),
            "receipt": tuple((identity, attempt, value) for identity, value in sorted(stage.receipts)),
            "admission_journal": ((attempt, raw),),
        })
        return selected

    def order_case(self, store, graph, steps, controls):
        a, _ = self.consumed(store, graph)
        staged = self.stage(store, graph)
        attempt, offered = staged.attempt, controls.get("offered_seal_at_boundary", graph["seal"])
        self.journal(a, staged, offered)
        event = int(offered["eventHi"])
        loss = int(steps["effective_loss"]) if "effective_loss" in steps else None
        boundary_reason = None
        projection_before = store.projection(attempt)
        before = store.evidence_snapshot()
        if set(steps) & {"writer_lock_wait", "writer_wait", "wait"}:
            if "different_reader_all_surfaces" in steps:
                when = int(steps["different_reader_all_surfaces"])
                disclosures = self.replay_surfaces(store, staged, offered, graph, when, "replay-not-admitted")
            with closing(sqlite3.connect(store.path, isolation_level=None, timeout=0)) as blocker:
                blocker.execute("BEGIN IMMEDIATE")
                def too_early():
                    self.fail("Durable event sampled before acquiring the writer")

                with self.assertRaisesRegex(ProtocolDenied, "^fixture-writer-wait$"):
                    store.admit(staged, offered, a, too_early)
                self.assertEqual(store.evidence_snapshot(), before)
                if "different_reader_all_surfaces" in steps:
                    disclosures += self.replay_surfaces(store, staged, offered, graph, when, "replay-not-admitted")
                    visible = store.projection(attempt)
                    self.assertEqual(store.staged(attempt), staged)
                    unchanged = store.evidence_snapshot() == before
                if loss is not None and loss < event:
                    boundary_reason = self.apply_loss(a, controls, loss)
                    trace("admission-writer-wait", loss_at=loss, boundary=boundary_reason, zero_candidate_rows=store.evidence_snapshot() == before)
                blocker.execute("ROLLBACK")
            if "different_reader_all_surfaces" in steps:
                disclosures += self.replay_surfaces(store, staged, offered, graph, when, "replay-not-admitted")
                return {"retention": "volatile_only" if unchanged and not disclosures else "visible",
                        "staged_bytes_in_ordinary_sinks": sum(len(result[0]) for result in disclosures),
                        "visible_after_staging": visible}
        if "order" in controls:
            a.fence(staged.staged_at + 1, pending=True)
        if "remove_designation" in steps:
            original = a.state["dual_role_designation"]
            a.change(int(steps["remove_designation"]), lambda s: s.update(dual_role_designation=None), invalidates=True)
            a.change(int(steps["restore_designation"]), lambda s: s.update(dual_role_designation=original), invalidates=False)
        if "commit_status" in controls:
            with self.unproved_commit(store), self.assertRaisesRegex(ProtocolDenied, "^admission-unresolved$"):
                store.admit(staged, offered, a, int(steps["attempt_commit"]),
                            before_durable=lambda: self.assertEqual(store.evidence_snapshot(), before))
            with self.fixture_store(store.path, reopen=True) as reopened:
                reader = FixtureAuthority(graph, reopened)
                dispatch = FixtureAttempt(reader)
                with self.assertRaisesRegex(ProtocolDenied, "^fixture-work-blocked$"):
                    dispatch.open_pair(canonical(reader.state["pair"]), int(steps["reopen"]), uid=reader.state["attested_peer_uid"])
                with self.assertRaisesRegex(ProtocolDenied, "^admission-stage-unavailable$"):
                    reopened.admit(staged, offered, reader, int(steps["reopen"]))
                disclosures = self.replay_surfaces(reopened, staged, offered, graph, int(steps["reopen"]), "replay-trust")
                self.assertEqual(reopened.evidence_snapshot(), before)
                unresolved = reopened.db.execute("SELECT attempt FROM unresolved").fetchall()
                trace("admission-commit-status", commit_attempted=True, retained_stages=bool(reopened.staged(attempt)),
                      unresolved=unresolved == [(attempt,)], dispatch_state=dispatch.state)
                return {"new_dispatch": bool(reader.opened_pairs), "replay_disclosed": bool(disclosures),
                        "retry_before_resolution": bool(reopened.staged(attempt)),
                        "state": "UNKNOWN" if unresolved == [(attempt,)] else "OTHER",
                        "visible_projection": reopened.projection(attempt)}
        if boundary_reason is None and loss is not None and loss < event:
            boundary_reason = self.apply_loss(a, controls, loss)
        if "attempt_actual_simulated_durable_transition" in steps:
            self.assertEqual(event, int(steps["attempt_actual_simulated_durable_transition"]))
        sampled = []

        def sample():
            sampled.append(event)
            self.assertEqual(store.evidence_snapshot(), before)
            return event

        try:
            committed = store.admit(staged, offered, a, sample)
            decision = "committed"
        except ProtocolDenied as denied:
            self.assertIsNone(denied.wire_reply)
            decision, committed = str(denied), False
        self.assertEqual(sampled, [event])
        if boundary_reason is not None:
            self.assertEqual(decision, boundary_reason)
        if "approver_role_expiry" in controls and event >= int(controls["approver_role_expiry"]):
            self.assertEqual(decision, "authority-permission")
        if loss is not None and event < loss:
            self.apply_loss(a, controls, loss)
        projected = store.projection(attempt)
        with self.fixture_store(store.path, reopen=True) as reopened:
            reopen = reopened.projection(attempt)
            if committed:
                actual = self.assert_graph_rows(reopened, staged, offered)
                self.assertEqual({table: tuple(row for row in rows if row not in actual[table])
                                  for table, rows in reopened.evidence_snapshot().items()}, before)
            else:
                self.assertEqual(reopened.evidence_snapshot(), before)
                self.assertIsNone(store.staged(attempt))
                actual = {table: () for table in before}
        links = [{"baseline": baseline, "criterion": criterion} for _, baseline, criterion in actual["link"]]
        stored_candidate = actual["record"][0][1] if actual["record"] else b""
        stored_seal = actual["seal"][0][1] if actual["seal"] else b""
        record = json.loads(stored_candidate) if stored_candidate else None
        trace("admission", decision=decision, at=event, projection=reopen, receipts=len(actual["receipt"]),
              journal=len(actual["admission_journal"]), stage_retained=bool(store.staged(attempt)),
              prior_unchanged=store.prior_history() == self.prior if before["history"] else True)
        return {"projection_before": projection_before, "projection_after": projected, "projection_after_reopen": reopen,
                "reopen_projection": reopen, "historical_graph_retained": bool(actual["admission"]),
                "retained_under_original_baseline": bool(links),
                "eligible_under_changed_baseline": sum(link["baseline"] == controls.get("current_baseline") for link in links),
                "attempt_eligibility_revived": store.staged(attempt) is not None,
                "eligibility_restored": bool(actual["admission"]), "disclosed": bool(actual["admission"]),
                "stored_candidate_sha256": sha(stored_candidate).hex(), "stored_seal_sha256": sha(stored_seal).hex(),
                "links": links, "verdict_delta": self.verdict_rows(store), "exit_code": (record or graph["candidate"])["exitCode"],
                "record_outcome": record["outcome"] if record else None,
                "asserted_success_from_exit_code_alone": bool(record and record["exitCode"] != "0" and record["outcome"] == "normal_zero")}

    @staticmethod
    def verdict_rows(store):
        return sum(json.loads(raw)["provenance"] != "proof_only" for _, raw in store.evidence_snapshot()["record"])

    @staticmethod
    def apply_loss(authority, controls, at):
        if "approver_role" in controls:
            authority.revoke("approver", at)
            return "authority-permission"
        if "operator_role" in controls:
            authority.revoke("operator", at)
            return "authority-permission"
        if "current_map_epoch" in controls:
            authority.change(at, lambda state: state["map"].update(epoch=controls["current_map_epoch"]), invalidates=False)
            return "authority-mapping"
        if "current_lease_epoch" in controls:
            def lose_lease(_):
                authority.active_lease = authority.active_lease | {"epoch": controls["current_lease_epoch"]}
            authority.change(at, lose_lease, invalidates=False)
            return "authority-custody"
        if "dual_role_designation" in controls:
            authority.change(at, lambda state: state.update(dual_role_designation=None), invalidates=False)
            return "authority-dual-role"
        if "current_baseline" in controls:
            authority.change(at, lambda _state: authority.scope.update(baseline=controls["current_baseline"]), invalidates=False)
            return "authority-scope"
        if "operator_session" in controls or "shared_session" in controls:
            identity = authority.state["grant"]["operator"]["actor"]["session"]
            authority.change(at, lambda state: state["sessions"][identity].update(revoked=True), invalidates=False)
            return "authority-session"
        if "cancellation" in controls:
            authority.fence(at)
            return "authority-fenced"
        raise AssertionError("Unmapped authority loss control")

    def rollback_case(self, store, graph, steps, controls):
        base = self.graphs["base"]
        a, run = self.consumed(store, base)
        staged = self.stage(store, base)
        before = store.evidence_snapshot()
        launches = run.paused_allocations, run.possible_sends
        rolled = int(steps["partial_transaction_then_rollback"])
        self.assertFalse(store.admit(staged, base["seal"], a, rolled, rollback=True,
                                     before_durable=lambda: self.assertEqual(store.evidence_snapshot(), before)))
        self.assertEqual(store.evidence_snapshot(), before)
        after_rollback = store.projection(staged.attempt)
        self.assertEqual(store.staged(staged.attempt), staged)
        if "role_expiry" in controls:
            a.state["permissions"]["approver"]["expiresAt"] = controls["role_expiry"]
        retry = int(steps["retry_at_fresh_simulated_boundary"])
        offered = controls["offered_seal_at_boundary"]
        if "restart_at" in controls:
            with self.fixture_store(store.path, reopen=True) as reopened:
                with self.assertRaisesRegex(ProtocolDenied, "^admission-stage-unavailable$"):
                    reopened.admit(staged, offered, FixtureAuthority(base, reopened), retry)
        elif graph != base:
            with self.assertRaisesRegex(ProtocolDenied, "^admission-changed-stage$"):
                self.stage(store, graph)
            self.assertIsNone(store.staged(staged.attempt))
        else:
            self.journal(a, staged, offered)
            if "role_expiry" in controls:
                with self.assertRaisesRegex(ProtocolDenied, "^authority-permission$"):
                    store.admit(staged, offered, a, retry)
            else:
                self.assertTrue(store.admit(staged, offered, a, retry))
        with self.fixture_store(store.path, reopen=True) as reopened:
            projected = reopened.projection(staged.attempt)
            if projected[0]:
                self.assert_graph_rows(reopened, staged, offered)
            else:
                self.assertEqual(reopened.evidence_snapshot(), before)
        trace("admission-retry", rolled_back=after_rollback, projection=projected, retry_at=retry,
              changed=graph != base, restarted="restart_at" in controls)
        return {"launch_or_START_retries": sum((run.paused_allocations, run.possible_sends)) - sum(launches),
                "projected_after_retry": store.projection(staged.attempt),
                "projected_after_verified_rollback": after_rollback, "reopened_projection": projected}

    def collision_case(self, store, graph, steps, controls):
        base = self.graphs["base"]
        a, _ = self.consumed(store, base)
        original = self.commit_consumed(store, base, a)
        before = store.projection(original.attempt)
        snapshot = store.evidence_snapshot()
        kind = "receipt" if "matched_success_companion_sha256" in controls else "attempt"
        if kind == "receipt":
            a.release(int(base["seal"]["eventHi"]))
            a, _ = self.consumed(store, graph)
        offered = self.stage(store, graph)
        self.journal(a, offered, graph["seal"])
        with self.assertRaisesRegex(ProtocolDenied, f"^admission-{kind}-unique$"):
            store.admit(offered, graph["seal"], a, int(graph["seal"]["eventHi"]))
        after, extra = store.projection(original.attempt), store.projection(offered.attempt)
        with self.fixture_store(store.path, reopen=True) as reopened:
            same = snapshot == reopened.evidence_snapshot()
            self.assertTrue(same)
        self.assertIsNone(store.staged(offered.attempt))
        if kind == "receipt":
            success = self.graphs["second-attempt-unique"]
            self.assertEqual(pin(success), controls["matched_success_companion_sha256"])
            with self.fixture_store(store.path.with_name("matched.sqlite3")) as companion:
                self.commit(companion, base)
                matched = self.commit(companion, success)
                self.assert_graph_rows(companion, matched, success["seal"])
                self.assertEqual(companion.projection(matched.attempt), self.summary["persistence"]["complete"])
        trace("admission-uniqueness", constraint=kind, existing_rows=len(snapshot["receipt"]), exact_prior=same)
        return {"additions": [end - start for end, start in zip(after, before, strict=True)], "durable_projection": after,
                "existing_bytes_unchanged": same, "existing_projection": after, "new_attempt_projection": extra}

    def replay_case(self, store, graph, steps, controls):
        if "lose_reply" in steps:
            a, _ = self.consumed(store, graph)
            staged = self.stage(store, graph)
            seal = graph["seal"]
            self.journal(a, staged, seal)
            commit = store._commit

            def lost_reply():
                commit()
                raise sqlite3.OperationalError("lost fixture commit reply")

            store._commit = lost_reply
            with self.assertRaisesRegex(ProtocolDenied, "^admission-reply-lost$"):
                store.admit(staged, seal, a, int(steps["durable_authorized_commit"]))
            self.assert_graph_rows(store, staged, seal)
        else:
            staged = self.commit(store, graph)
        time = int(steps.get("protected_replay_query", steps.get("process_exact_replay", steps.get("currently_authorized_exact_replay"))))
        original, seal = staged, graph["seal"]
        if "replay_fixture_digest" in controls:
            changed = json.loads(staged.candidate)
            changed["scope"]["fixture"] = controls["replay_fixture_digest"]
            staged = replace(staged, candidate=canonical(changed))
        if "withhold_stream_blob" in controls:
            store.db.execute("DELETE FROM artifact WHERE attempt=? AND idx=?", (staged.attempt, str(controls["withhold_stream_blob"])))
        if "seal_authentication" in controls:
            store.db.execute("DELETE FROM admission_journal WHERE attempt=?", (staged.attempt,))
        before = store.projection(staged.attempt)
        snapshot = store.evidence_snapshot()
        verdict = self.verdict_rows(store)
        surfaces = list(SURFACES) if "permission_only" in controls else ["read"]
        with self.fixture_store(store.path, reopen=True) as reopened:
            a = FixtureAuthority(graph, reopened)
            reader = a.state["protected_reader"]
            expected_reason = None
            if "reader_authority" in controls:
                del a.state["protected_reader"]
                expected_reason = "protected-read"
            if "permission_only" in controls:
                self.assertEqual(reader["scope"], controls["reader_scope"])
                self.assertEqual(reader["actor"]["session"], controls["reader_session"])
                self.assertGreater(int(a.session(reader["actor"], time)["expiry"]), time)
                reader["revoked"] = True
                expected_reason = "protected-read"
            if "reader_expiry" in controls:
                reader["expiresAt"] = controls["reader_expiry"]
                expected_reason = "protected-read"
            if "reader_baseline" in controls:
                reader["scope"]["baseline"] = controls["reader_baseline"]
                expected_reason = "protected-read"
            if "revoke_original_execution_role" in steps:
                a.revoke("approver", int(steps["revoke_original_execution_role"]))
            if "replay_fixture_digest" in controls:
                a.read_guard(graph["scope"], time)
                expected_reason = "admission-seal"
            if "withhold_stream_blob" in controls:
                expected_reason = "replay-graph"
            if "seal_authentication" in controls:
                expected_reason = "replay-journal"
            result = None
            for surface in surfaces:
                if expected_reason:
                    with self.assertRaisesRegex(ProtocolDenied, f"^{expected_reason}$"):
                        reopened.replay(staged, seal, a, time, surface=surface)
                else:
                    result = reopened.replay(staged, seal, a, time, surface=surface)
            after = reopened.projection(staged.attempt)
            self.assertEqual(reopened.evidence_snapshot(), snapshot)
            trace("admission-replay", decision=expected_reason or "disclosed", surfaces=surfaces,
                  exact_rows_preserved=True, lost_reply="lose_reply" in steps)
        return {"after_replay": after, "durable_projection": before,
                "additions": [end - start for end, start in zip(after, before, strict=True)],
                "original_candidate_sha256": sha(original.candidate).hex(), "current_verdict_inputs_added": self.verdict_rows(store) - verdict,
                "replay_disclosed": result is not None, "record_provenance": "original_proof_only" if result else None,
                "same_seal_and_links": result == (original.candidate, canonical(seal), original.links),
                "scoped_surfaces": surfaces}

    def assert_observation(self, actual, case):
        expected = case["expected"]
        compared = {key: actual[key] for key in expected}
        observe(case["case_id"], expected, compared)
        self.assertEqual(compared, expected)

    def source_transcript(self, graph):
        original = PACKETS / "SG-05H-B01A"
        controls = read(original / "positives.json")
        context = next(row["fixture"]["fixture_context"] for row in controls
                       if row["case_id"] == "B01A-P-SHA1-TRANSCRIPT")
        payloads = {row["sha256"]: row for row in read(original / "bytes.json")}
        objects = {bytes.fromhex(row["git_oid"]): (row["kind"], bytes.fromhex(payloads[row["bytes_sha256"]]["hex"]))
                   for row in context["git_inventory"]}
        plan = SourcePlan.verify(canonical(graph["bind"]), objects, frozen=True)
        wire_list = [blob(recipe) for recipe in graph["frames_to_ready"]]
        attempt, nonce, manifest = HEADER.unpack_from(wire_list[0])[-3:]
        self.assertEqual(attempt.hex(), graph["lease"]["attempt"])
        self.assertEqual(manifest.hex(), graph["scope"]["manifest"])
        mount = graph["mount_map"]
        mounted = MountObservation(tuple(map(bytes.fromhex, mount["leaves"])), tuple(map(bytes.fromhex, mount["directories"])),
                                   tuple(mount["modes"]), True, True, True)
        protocol = FixtureProtocol(Binding(attempt, nonce, manifest), {key: graph["bind"][key] for key in PIN_KEYS},
                                   bytes.fromhex(context["agent_sha256"]), peer_attested=True, source_plan=plan, mount=mounted)
        transcript = [("agent" if raw[5] in (FrameKind.HELLO, FrameKind.READY) else "host", raw) for raw in wire_list]
        return protocol, transcript

    def test_joined_source_through_ready(self):
        for name, graph in self.graphs.items():
            with self.subTest(graph=name):
                protocol, transcript = self.source_transcript(graph)
                for direction, raw in transcript:
                    frame, = protocol.feed(direction, raw)
                    self.assertEqual(frame.encode(), raw)
                effects = protocol.effects
                self.assertEqual(effects["new_publications"], 1)
                self.assertEqual(effects["ready_frames"], 1)
                self.assertEqual(effects["start_frames_sent"], 0)
                self.assertEqual(protocol.source_state, "ready")
                trace("joined-graph", graph=name, graph_sha256=pin(graph), ready=effects["ready_frames"],
                      publication=effects["new_publications"], starts=effects["start_frames_sent"])

    def test_frozen_inventory_and_media(self):
        for name, case in self.cases.items():
            if case["component"] != "inventory":
                continue
            with self.subTest(case=name), tempfile.TemporaryDirectory(prefix="specguard-b02f-inventory-") as folder:
                controls = case["fixture"]["controls"]
                graph = self.graphs[case["fixture"]["graph"]]
                with self.fixture_store(Path(folder) / "fixture.db") as store:
                    actual = self.inventory_result(name, store, graph, controls)
                self.assert_observation(actual, case)

    def inventory_result(self, name, store, graph, controls):
        _, run = self.consumed(store, graph)
        times = {key: int(value) for key, value in graph["time"].items()}
        approved = self.shared["profile"]["inventory"]
        observed = deepcopy(approved)
        observed.update({key: controls[key] for key in approved if key in controls})
        observed["inherited_fds"] += controls.get("inherited_fds_add", [])
        media = deepcopy(self.shared["media"])
        change = controls.get("only_changed_fact")
        if change:
            item = media[change["object"]]
            for key in change["path"][:-1]:
                item = item[key]
            item[change["path"][-1]] = change["value"]
        invocation = controls.get("observed_invocation", self.shared["invocation"])
        guest = controls.get("approved_guest_profile_facts", controls.get("guest_profile_facts", self.guest_profile))
        effective_guest = controls.get("observed_guest_facts", guest)
        collection_only = name in COLLECTION_FIELDS
        setup_guest = guest if collection_only else effective_guest
        if "approved_invocation_sha256" in controls:
            self.assertEqual(graph["bind"]["invocation"], controls["approved_invocation_sha256"])
        protocol, transcript = self.source_transcript(graph)

        def cross_boundaries():
            run.paused(times["paused"], self.shared, media, caller=controls.get("caller"),
                       covering_intent=controls.get("durable_covering_intent", True))
            run.unpause(times["unpause"], approved, observed)
            run.receive_source(times["ready"], protocol, transcript, invocation, guest, setup_guest, hello_at=times["hello"])
            run.start_intent(times["start_intent"])

        if collection_only:
            store.seed_history(self.prior)
            cross_boundaries()
            self.finish_launch(run, times)
            return self.check_collection_denial(name, store, run, protocol, guest, effective_guest)

        decision = "permitted"
        try:
            cross_boundaries()
        except ProtocolDenied as denied:
            self.assertIsNone(denied.wire_reply)
            decision = str(denied)
            with self.assertRaisesRegex(ProtocolDenied, "^ready-pin$"):
                run.start_intent(times["start_intent"])
            with self.assertRaisesRegex(ProtocolDenied, "^collection-order$"):
                run.collect(guest, effective_guest)
        else:
            self.finish_launch(run, times)
            run.collect(guest, effective_guest)
        counts = protocol.effects
        if name.startswith("HOST-") and name != "HOST-INVENTORY-MATCH":
            reason = {"HOST-UNJOURNALED": "host-allocation-intent", "HOST-OBSERVER-ACTION": "host-actor",
                      "HOST-WORKER-ID-ACTION": "host-actor"}.get(name, "host-inventory")
            self.assertEqual(decision, reason)
        if name.startswith("MEDIA-") and name != "MEDIA-GRAPH-MATCH":
            self.assertRegex(decision, "^media-")
        if name.startswith("CONFINEMENT-") and name != "CONFINEMENT-EXACT":
            self.assertEqual(decision, "invocation-pin" if "observed_invocation" in controls else "guest-confinement")
        if decision != "permitted":
            self.assertEqual((counts["new_publications"], counts["ready_frames"], run.possible_sends, run.collections), (0, 0, 0, 0))
        extra = len(observed["extra_objects"]) if run.unpauses else 0
        trace("inventory-launch", case=name, decision=decision, allocations=run.paused_allocations, unpauses=run.unpauses,
              publications=counts["new_publications"], ready=counts["ready_frames"], starts=run.possible_sends,
              collections=run.collections, admissions=store.projection(run.lease["attempt"])[0])
        return {"extra_resources": extra, "native_actions": counts["native_dispatch_count"], "unpause_events": run.unpauses,
                "new_forbidden_actions": run.paused_allocations if decision in ("host-actor", "host-allocation-intent") else run.unpauses,
                "unpause_or_START_after_mismatch": run.unpauses + run.possible_sends,
                "teardown_required_if_already_allocated": run.state == "stopped",
                "usable_media_graphs": run.media_graphs, "START_accepted": run.accepted_starts,
                "READY": counts["ready_frames"], "guarded_START_can_proceed": bool(run.start_intents),
                "collection_eligible_with_closed_writers": bool(run.collections), "new_admissions": store.projection(run.lease["attempt"])[0],
                "new_boundary_crossings": counts["new_publications"] + run.start_intents,
                "withheld_artifacts": not run.collections}

    def check_collection_denial(self, name, store, run, protocol, approved, observed):
        field = COLLECTION_FIELDS[name]
        self.assertEqual(approved, self.guest_profile)
        self.assertNotEqual(observed[field], approved[field])
        self.assertEqual(observed | {field: approved[field]}, approved)
        setup = {
            "allocations": run.paused_allocations, "unpauses": run.unpauses,
            "publications": protocol.effects["new_publications"], "ready": protocol.effects["ready_frames"],
            "start_intents": run.start_intents, "possible_sends": run.possible_sends,
            "accepted_starts": run.accepted_starts, "first_executions": run.first_executions,
        }
        self.assertEqual(setup, dict.fromkeys(setup, 1))
        state_at_collection = run.state
        self.assertEqual(state_at_collection, "executed")
        before = store.evidence_snapshot()
        self.assertEqual(before, dict.fromkeys(before, ()) | {"history": (("prior", self.prior),)})

        with self.assertRaisesRegex(ProtocolDenied, "^guest-confinement$") as denial:
            run.collect(approved, observed)
        self.assertIsNone(denial.exception.wire_reply)
        self.assertEqual(run.collections, 0)
        attempt = run.lease["attempt"]
        self.assertIsNone(store.staged(attempt))
        after = store.evidence_snapshot()
        self.assertEqual(after, before)
        with self.fixture_store(store.path, reopen=True) as reopened:
            self.assertEqual(reopened.evidence_snapshot(), before)

        trace("artifact-collection", case=name, field=field, approved=approved[field], observed=observed[field],
              state_at_collection=state_at_collection, decision=str(denial.exception), collections=run.collections,
              durable_additions={table: len(after[table]) - len(rows) for table, rows in before.items()},
              prior_unchanged=True, reopen_unchanged=True, **setup)
        # The frozen observation counts crossings at the named collection checkpoint.
        return {"new_admissions": store.projection(attempt)[0], "new_boundary_crossings": run.collections,
                "withheld_artifacts": not run.collections}

    def test_terminal_source_denial_fences_modeled_launch(self):
        graph = self.graphs["base"]
        times = {key: int(value) for key, value in graph["time"].items()}
        inventory = self.shared["profile"]["inventory"]
        cases = (
            (0, "eof", "channel-eof"),
            (0, "invalid-frame", "frame-preamble"),
            (0, "early-shutdown", "start-shutdown"),
            (1, "eof", "channel-eof"),
            (2, "eof", "channel-eof"),
            (3, "eof", "channel-eof"),
            (4, "none", None),
        )
        for completed, denial, reason in cases:
            with self.subTest(completed=completed, denial=denial), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "fixture.db"
                with self.fixture_store(path) as store:
                    store.seed_history(self.prior)
                    _, attempt = self.consumed(store, graph)
                    attempt.paused(times["paused"], self.shared, self.shared["media"])
                    attempt.unpause(times["unpause"], inventory, inventory)
                    protocol, transcript = self.source_transcript(graph)
                    attempt.receive_source(times["ready"], protocol, transcript, self.shared["invocation"],
                                           self.guest_profile, self.guest_profile, hello_at=times["hello"])
                    self.assertEqual(protocol.source_state, "ready")
                    actions = (
                        lambda: attempt.start_intent(times["start_intent"]),
                        lambda: attempt.send(times["start_send"], h0=times["sync_before_write"],
                                             h1=times["sync_ack_validated"], g0=times["guest_validated_sync"],
                                             same_boot=True, error=0),
                        lambda: attempt.accept(times["guest_accept"], guest_tick=times["guest_accept"],
                                               shutdown=True, ordered=True),
                        lambda: attempt.execute(times["first_execution"]),
                    )
                    for action in actions[:completed]:
                        action()
                    before = store.evidence_snapshot()
                    if reason:
                        with self.assertRaisesRegex(ProtocolDenied, f"^{reason}$"):
                            if denial == "eof":
                                protocol.eof()
                            elif denial == "invalid-frame":
                                list(protocol.feed("host", bytes(HEADER.size)))
                            else:
                                protocol.host_shutdown(graceful=True, input_drained=True, authorized=True)
                        self.assertTrue(protocol.rejected_data_discarded)
                        with self.assertRaisesRegex(ProtocolDenied, "^ready-pin$"):
                            actions[completed]()
                        self.assertEqual(attempt.state, "stopped")
                        self.assertEqual(protocol.source_state, "denied")
                        for action in actions[completed:]:
                            with self.assertRaises(ProtocolDenied):
                                action()
                        self.assertEqual(attempt.start_intents, int(completed >= 1))
                        self.assertEqual(attempt.possible_sends, int(completed >= 2))
                    self.assertEqual(protocol.effects["ready_frames"], 1)
                    self.assertEqual(protocol.effects["accepted_ready_frames"], 1)
                    self.assertEqual(attempt.accepted_starts, int(completed >= 3))
                    self.assertEqual(attempt.first_executions, int(completed == 4))
                    self.assertIsNone(store.staged(attempt.lease["attempt"]))
                    self.assertEqual(store.evidence_snapshot(), before)
                with self.fixture_store(path, reopen=True) as reopened:
                    self.assertEqual(reopened.evidence_snapshot(), before)

    def test_pre_sync_start_denial_preserves_durable_evidence(self):
        graph = self.graphs["base"]
        times = {key: int(value) for key, value in graph["time"].items()}
        inventory = self.shared["profile"]["inventory"]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.db"
            with self.fixture_store(path) as store:
                store.seed_history(self.prior)
                _, attempt = self.consumed(store, graph)
                attempt.paused(times["paused"], self.shared, self.shared["media"])
                attempt.unpause(times["unpause"], inventory, inventory)
                protocol, transcript = self.source_transcript(graph)
                attempt.receive_source(times["ready"], protocol, transcript, self.shared["invocation"],
                                       self.guest_profile, self.guest_profile, hello_at=times["hello"])
                attempt.start_intent(times["start_intent"])
                g0 = times["guest_validated_sync"]
                attempt.send(times["start_send"], h0=times["sync_before_write"], h1=times["sync_ack_validated"],
                             g0=g0, same_boot=True, error=0)
                before = store.evidence_snapshot()
                with self.assertRaisesRegex(ProtocolDenied, "^start-guard$"):
                    attempt.accept(times["guest_accept"], guest_tick=g0 - 1, shutdown=True, ordered=True)
                self.assertEqual(attempt.state, "stopped")
                self.assertEqual((attempt.accepted_starts, attempt.first_executions), (0, 0))
                self.assertIsNone(store.staged(attempt.lease["attempt"]))
                self.assertEqual(store.evidence_snapshot(), before)
            with self.fixture_store(path, reopen=True) as reopened:
                self.assertEqual(reopened.evidence_snapshot(), before)

    @staticmethod
    def finish_launch(run, time):
        run.send(time["start_send"], h0=time["sync_before_write"], h1=time["sync_ack_validated"],
                 g0=time["guest_validated_sync"], same_boot=True, error=0)
        run.accept(time["guest_accept"], guest_tick=time["guest_accept"], shutdown=True, ordered=True)
        run.execute(time["first_execution"])

    def probe(self, operation, *args, **kwargs):
        try:
            operation(*args, **kwargs)
        except ProtocolDenied as denied:
            self.assertRegex(str(denied), r"^[a-z][a-z_-]+$")
            return False
        return True

    def test_frozen_authority_and_guarded_start(self):
        for name, case in self.cases.items():
            if case["component"] != "authority":
                continue
            with self.subTest(case=name), tempfile.TemporaryDirectory(prefix="specguard-b02f-authority-") as folder:
                with self.fixture_store(Path(folder) / "fixture.db") as store:
                    self.check_authority_case(case, store)

    def check_authority_case(self, case, store):
        f = case["fixture"]
        g = self.graphs[f["graph"]]
        t, c, steps = {key: int(value) for key, value in g["time"].items()}, f["controls"], dict(f["steps"])
        authority = FixtureAuthority(g, store)
        attempt = FixtureAttempt(authority)
        state = authority.state
        def effects():
            return {"START_accepted": attempt.accepted_starts, "first_execution": attempt.first_executions,
                    "grants": len(authority.spent_pairs), "new_leases": len(authority.consumed_grants),
                    "new_vms": attempt.paused_allocations}

        replay_additions = dict.fromkeys(effects(), 0)
        pair, grant = state["pair"], state["grant"]
        op = grant["operator"]
        uid = c.get("attested_peer_uid", state["attested_peer_uid"])
        form = canonical(pair)
        if "pair_json_hex" in c:
            form = bytes.fromhex(c["pair_json_hex"])
        if "replacement_designation" in c:
            state["dual_role_designation"] = c["replacement_designation"]
        if "operator_actor_session" in c:
            op["actor"]["session"] = c["operator_actor_session"]
            pair["operator"] = deepcopy(op)
            form = canonical(pair)
        for session, owner in c.get("session_owners", {}).items():
            state["sessions"][session]["owner"] = owner
        if "requested_proof" in c:
            pair["scope"]["proof"] = c["requested_proof"]
            form = canonical(pair)
        if "scope_pin" in c:
            pair["scope"][c["scope_pin"]] = c["supplied_digest"]
            form = canonical(pair)
        opened = self.probe(attempt.open_pair, form, t["pair_open"], uid=uid)
        confirmed = opened and self.probe(attempt.confirm, canonical(grant), int(c.get("confirm_at", t["grant_issue"])),
                                           actor=grant["approver"], same_origin=c.get("same_origin_confirmation", True))
        if "confirm_again" in steps:
            before_replay = effects()
            self.assertFalse(self.probe(attempt.confirm, canonical(grant), int(steps["confirm_again"]),
                                        actor=grant["approver"], same_origin=True))
            replay_additions = {key: value - before_replay[key] for key, value in effects().items()}
        if "apply_change" in steps and "valid_consume" not in steps:
            at = int(steps["apply_change"])
            if "approver_permission" in c or "operator_permission" in c:
                authority.revoke("approver" if "approver_permission" in c else "operator", at)
            elif "uid_mapping" in c:
                authority.change(at, lambda s: s["map"].update(revoked=True), invalidates=True)
            elif "authority_epoch" in c:
                authority.change(at, lambda _s: authority.domain.update(authorityEpoch=c["authority_epoch"]), invalidates=True)
            elif "baseline" in c:
                authority.change(at, lambda _s: authority.scope.update(baseline=c["baseline"]), invalidates=True)
            elif "held_lease_attempt" not in c:
                self.apply_loss(authority, c, at)
        if "cancel_order" in c:
            authority.fence(t["intent"] - 1, pending=True)
        consumed = confirmed and self.probe(attempt.consume, g["lease"], t["intent"], uid=uid,
                                            intent=g["intent"], lease_available="held_lease_attempt" not in c)
        if "consume_again" in steps:
            before_replay = effects()
            self.assertFalse(self.probe(attempt.consume, g["lease"], int(steps["consume_again"]), uid=uid,
                                        intent=g["intent"], lease_available=True))
            replay_additions = {key: value - before_replay[key] for key, value in effects().items()}
        paused = unpaused = False
        if consumed:
            if "recorded_lease_epoch" in c:
                authority.change(int(steps["apply_change"]), lambda _s: authority.lease.update(epoch=c["recorded_lease_epoch"]),
                                 invalidates=True)
            if c.get("at_boundary") == str(t["paused"]):
                authority.revoke("approver", int(steps["apply_authority_loss"]))
            paused = self.probe(attempt.paused, t["paused"], self.shared, self.shared["media"])
            if c.get("at_boundary") == str(t["unpause"]):
                authority.revoke("approver", int(steps["apply_authority_loss"]))
            inventory = self.shared["profile"]["inventory"] | {"lease_epoch": g["lease"]["epoch"]}
            unpaused = paused and self.probe(attempt.unpause, t["unpause"], self.shared["profile"]["inventory"], inventory)
        if unpaused:
            protocol, transcript = self.source_transcript(g)
            attempt.receive_source(t["ready"], protocol, transcript, self.shared["invocation"], self.guest_profile,
                                   self.guest_profile, hello_at=t["hello"])
            attempt.start_intent(int(steps.get("persist_single_intent", t["start_intent"])))
            send = int(c.get("consider_emission_after_h1", steps.get("send_once_ack_unknown", t["start_send"])))
            times = {key: int(c.get(key, t[alias])) for key, alias in (
                ("h0", "sync_before_write"), ("h1", "sync_ack_validated"), ("g0", "guest_validated_sync"))}
            timing = {"same_boot": c.get("boot_continuous", c.get("same_boot", True)),
                      "error": int(c.get("temporal_error_ns", c.get("error_bound_ns", state["start_temporal_error_ns"])))}
            sent = self.probe(attempt.send, send, **times, **timing)
            if "effective_permission_loss" in steps:
                authority.revoke(c["only_revoked_role"], int(steps["effective_permission_loss"]))
            if "send_once_ack_unknown" in steps:
                authority.fence(send)
                self.assertFalse(self.probe(attempt.accept, send, guest_tick=send, shutdown=False, ordered=False))
            elif sent:
                tick = int(c.get("guest_accept_probe", t["guest_accept"]))
                if self.probe(attempt.accept, tick, guest_tick=tick, shutdown=c.get("graceful_host_shutdown", True), ordered=True):
                    attempt.execute(max(t["first_execution"], tick + 1))
            retry = steps.get("attempt_resend", steps.get("try_resend"))
            if retry:
                self.assertFalse(self.probe(attempt.send, int(retry), **times, **timing))
        actors_match = False
        if c.get("bound_action_and_commit") and attempt.first_executions:
            staged = self.stage(store, g)
            self.journal(authority, staged, g["seal"])
            store.admit(staged, g["seal"], authority, int(g["seal"]["eventHi"]))
            admitted = self.assert_graph_rows(store, staged, g["seal"])
            seal = json.loads(admitted["seal"][0][1])
            actors_match = seal["approver"] == grant["approver"] and seal["operator"] == grant["operator"]
        admissions = store.projection(g["lease"]["attempt"])[0]
        actual = {"START_accepted": attempt.accepted_starts, "START_intents": attempt.start_intents,
                  "first_execution": attempt.first_executions, "grants": int(confirmed),
                  "new_leases": replay_additions["new_leases"] if "valid_consume" in steps else len(authority.consumed_grants), "new_vms": attempt.paused_allocations,
                  "unpause_events": attempt.unpauses, "pair_consumed": pair["id"] in authority.spent_pairs,
                  "pair": "SPENT" if pair["id"] in authority.spent_pairs else "OPEN",
                  "grant": "CONSUMED" if grant["id"] in authority.consumed_grants else "ISSUED",
                  "replay_additions": replay_additions,
                  "no_reissue_of_used_grant": pair["id"] in authority.spent_pairs, "resends": max(0, attempt.possible_sends - 1),
                  "stop_and_reconcile": attempt.state == "stopped" or authority.loss_at is not None,
                  "workload_released": attempt.first_executions, "possible_initial_sends": attempt.possible_sends,
                  "START_frames_sent": attempt.possible_sends, "new_sends": max(0, attempt.possible_sends - 1),
                  "new_workload_releases": attempt.first_executions, "admissions": admissions,
                  "seal_binds_approver_and_operator": actors_match, "outcome": "incomplete" if attempt.state == "stopped" else "normal",
                  "forbidden_boundary_crossings": int(paused) if c.get("at_boundary") == str(t["paused"]) else int(unpaused)}
        self.assert_observation(actual, case)

    def test_frozen_lifecycle(self):
        for name, case in self.cases.items():
            if case["component"] != "lifecycle":
                continue
            with self.subTest(case=name), tempfile.TemporaryDirectory(prefix="specguard-b02f-lifecycle-") as folder:
                fixture = case["fixture"]
                graph = self.graphs[fixture["graph"]]
                with self.fixture_store(Path(folder) / "fixture.db") as store:
                    self.assert_observation(self.lifecycle_result(graph, fixture["controls"], store), case)

    def lifecycle_result(self, graph, controls, store):
        times = {key: int(value) for key, value in graph["time"].items()}
        authority, run = self.consumed(store, graph)
        if "clock_origin" in controls:
            kind = {"paused_inventory_ready": "paused", "validated_hello": "hello", "verified_ready": "ready"}.get(
                controls.get("event"), "overall")
            origin, event = map(int, (controls["clock_origin"], controls["event_time"]))
            protocol, transcript = self.source_transcript(graph)
            if kind == "overall":
                stage = self.stage(store, graph)
                offered = controls["offered_seal_at_boundary"]
                self.journal(authority, stage, offered)
                advance = self.probe(store.admit, stage, offered, authority, event)
                effects = store.projection(stage.attempt)[0]
            elif kind == "paused":
                self.assertEqual(times["intent"], origin)
                advance = self.probe(run.paused, event, self.shared, self.shared["media"])
                effects = run.paused_allocations
            else:
                inventory = self.shared["profile"]["inventory"] | {"lease_epoch": graph["lease"]["epoch"]}
                run.paused(times["paused"], self.shared, self.shared["media"])
                run.unpause(origin if kind == "hello" else times["unpause"], self.shared["profile"]["inventory"], inventory)
                advance = self.probe(run.receive_source, event, protocol, transcript, self.shared["invocation"],
                                     self.guest_profile, self.guest_profile, hello_at=event if kind == "hello" else origin)
                effects = protocol.effects["new_publications"]
            forbidden = effects if event >= origin + SETUP_WINDOWS[kind] else run.possible_sends
            trace("lifecycle-checkpoint", boundary=kind, time=event, accepted=advance, forbidden=forbidden)
            return {"advance": advance, "deadline": str(origin + SETUP_WINDOWS[kind]), "new_forbidden_actions": forbidden}
        if "last_verified_heartbeat" in controls:
            heartbeat = int(controls["last_verified_heartbeat"])
            recognized = int(controls["loss_recognized_at"])
            origin = heartbeat_stop(heartbeat, recognized)
            authority.fence(recognized)
            with self.assertRaisesRegex(ProtocolDenied, "^authority-fenced$"):
                run.paused(recognized, self.shared, self.shared["media"])
            return {"new_actions": run.paused_allocations + run.possible_sends, "new_deadline_from_receipt": origin != heartbeat,
                    "teardown_origin": str(origin), "stop_at_or_before": str(origin + 2 * NS)}
        if set(controls) & {"earlier_fault_occurrence_lower_bound", "remaining_scoped_helper_force", "absence_finish_probe"}:
            origins = [int(controls.get("known_stop", controls.get("teardown_origin", times["teardownOrigin"])))]
            if "earlier_fault_occurrence_lower_bound" in controls:
                origins.append(int(controls["earlier_fault_occurrence_lower_bound"]))
            force = int(controls.get("actual_force", controls.get("force_at", controls.get("remaining_scoped_helper_force"))))
            absent = int(controls.get("absence_finish", controls.get("absence_finish_probe", times["absence_complete"])))
            origin = min(origins)
            block = deepcopy(self.summary["recovery"]["block"])
            complete = self.probe(store.finish_teardown, block, origins, remaining=True, forced_at=force, absence_at=absent)
            if complete:
                self.commit_consumed(store, graph, authority)
                authority.release(int(graph["seal"]["eventHi"]))
            else:
                with self.assertRaisesRegex(ProtocolDenied, "^admission-fenced$"):
                    self.stage(store, graph)
            with self.fixture_store(store.path, reopen=True) as reopened:
                blocked = reopened.is_blocked()
                released = reopened.active_binding(graph["lease"]["grant"]) is None
            return {"admission_eligible": complete and not blocked, "complete": complete, "durably_blocked": blocked,
                    "lease_release_after_durable_disposition": released, "teardown_origin": str(origin),
                    "actual_force": str(force), "absence_required_before": str(origin + 30 * NS),
                    "computed_force_deadline": str(origin + 5 * NS), "force_timely": force <= origin + 5 * NS}
        graph = deepcopy(graph)
        terminal = graph["terminal"]
        empty = terminal["observations"][1]
        terminal["latest_completion"] = controls.get("latest_drain_completion_probe", controls.get(
            "latest_drain_completion", terminal["latest_completion"]))
        changes = {"terminal_received_at": "receivedAt", "terminal_guest_boot": "guestBoot", "terminal_eventHi": "eventHi",
                   "terminal_observation_lost": "lost"}
        empty.update({key: controls[control] for control, key in changes.items() if control in controls})
        if "terminal_observation" in controls:
            terminal["observations"].pop()
        if "prior_populated_observation" in controls:
            terminal["observations"].pop(0)
        if "duplicate_terminal_received_at" in controls:
            terminal["observations"].append(empty | {"sequence": "3", "receivedAt": controls["duplicate_terminal_received_at"]})
        if "terminal_correlation_covers_occurrence" in controls:
            terminal["correlation_covers_event"] = controls["terminal_correlation_covers_occurrence"]
        for location in ("host", "guest"):
            key = f"final_{location}_counters"
            if key in controls:
                terminal[key] = controls[key]
            if f"final_{location}_increment" in controls or f"final_{location}_counter_attribution" in controls:
                terminal[key] = controls.get(f"final_{location}_increment", controls.get(f"final_{location}_counter_attribution"))
        snapshot = store.evidence_snapshot()
        try:
            staged = self.stage(store, graph)
            complete, decision = staged is not None, "staged"
        except ProtocolDenied as denied:
            self.assertRegex(str(denied), "^(terminal|drain)-")
            complete, decision = False, str(denied)
        self.assertEqual(store.evidence_snapshot(), snapshot)
        records = store.projection(graph["lease"]["attempt"])[1]
        trace("terminal-staging", decision=decision, recorded=records, staged=complete)
        return {"admission_eligible": complete, "drain": "verified" if complete else "unverified_or_late", "new_records": records,
                "overall": "normal_after_final_counters_and_absence" if complete else "incomplete",
                "latest_completion": terminal["latest_completion"], "finalized_as_normal": complete,
                "effective_stop": str(min(int(empty["eventLo"]) + 15 * NS, int(times["attemptDeadline"])))}

    def test_frozen_custody_and_receipts(self):
        for name, case in self.cases.items():
            if case["component"] != "custody":
                continue
            with self.subTest(case=name), tempfile.TemporaryDirectory(prefix="specguard-b01-custody-") as folder:
                graph = deepcopy(self.graphs[case["fixture"]["graph"]])
                detector = self.fixture_detector()
                with self.fixture_store(Path(folder) / "fixture.db", detector=detector) as store:
                    actual = self.custody_result(graph, case["fixture"]["controls"], store, detector)
                self.assert_observation(actual, case)

    def custody_result(self, graph, controls, store, detector):
        capture = graph["capture_blobs"]
        if "unresolved_kind" in controls:
            del graph["receipts"][controls["unresolved_kind"]]
        if "only_stream_changed" in controls:
            del capture[str(controls["only_stream_changed"])]
        if "assertion_approves_derivative" in controls:
            assertion = graph["facts"]["assertion"]
            assertion["supports_derivative"] = controls["assertion_approves_derivative"]
            receipt = graph["receipts"]["assertion"]
            receipt["facts"] = pin(assertion)
            graph["candidate"]["receipts"]["assertion"] = pin(receipt)

        chunks = tuple(bytes.fromhex(fragment) for fragment in controls.get("stream0_chunks_hex", ()))
        metadata = tuple(bytes.fromhex(controls[key]) for key in ("untrusted_metadata_hex",) if key in controls)
        supplied = b"".join(chunks) if chunks else metadata[0] if metadata else None
        attempt = graph["lease"]["attempt"]
        before = store.evidence_snapshot()
        inspected = []

        def visit(raw):
            inspected.append((len(raw), supplied is not None and raw == supplied,
                              store.evidence_snapshot() == before, store.staged(attempt) is None))

        mode = controls.get("detector", "clear")
        uncovered = len(capture) + 2 if "derivative_detector_outcome" in controls else None
        detector.mode = mode
        detector.observe_call, detector.uncovered_call = visit, uncovered
        staged, decision = None, "staged"
        try:
            staged = self.stage(store, graph, capture_chunks={"0": chunks} if chunks else {}, metadata=metadata)
        except ProtocolDenied as error:
            decision = str(error)
            self.assertRegex(decision, r"^([a-z]+-)+[a-z]+$")
            self.assertIsNone(error.wire_reply)
        self.assertTrue(all(unchanged and unstaged for _, _, unchanged, unstaged in inspected))
        if supplied is not None:
            self.assertIn((len(supplied), True, True, True), inspected)
        if "detector" in controls or uncovered is not None or metadata:
            self.assertEqual(decision, "inspection-withheld")
            self.assertGreaterEqual(detector.calls, 1)
        if uncovered is not None:
            self.assertEqual(detector.calls, uncovered)
        if "assertion_approves_derivative" in controls:
            self.assertEqual(decision, "inspection-derivative")
        self.assertEqual(store.evidence_snapshot(), before)
        durable = {path.name: path.read_bytes() for path in store.path.parent.glob(store.path.name + "*") if path.is_file()}
        raw = dict(store.staged(attempt).artifacts) if store.staged(attempt) else {}
        rows = graph["candidate"]["streams"]
        projection = store.projection(attempt)
        derivative = rows[0]["disposition"] == "derivative"
        admitted = raw.get("0", b"")
        original_digest = graph["facts"]["guest"]["result_inventory"][0]["digest"]
        original = supplied if supplied is not None else blob(capture["0"]) if "0" in capture else b""
        rejected_sinks = [name for name, payload in durable.items() if original and original in payload] if not staged else []
        disclosure_count = 0
        if not staged:
            base = self.graphs["base"]
            with self.fixture_store(store.path.with_name("sealed-control.db")) as control:
                reference = self.stage(control, base)
            disclosures = self.replay_surfaces(store, reference, base["seal"], base, int(base["time"]["durable"]),
                                              "replay-not-admitted")
            disclosure_count = len(disclosures)
        trace("staging-inspection", attempt=attempt, decision=decision, detector_calls=detector.calls,
              complete_supplied_input=any(exact for _, exact, _, _ in inspected), guarded_surfaces_disclosed=disclosure_count,
              retained_stage=store.staged(attempt) is not None, confirmed_rows=projection,
              receipt_rows=len(store.evidence_snapshot()["receipt"]), rejected_sinks=rejected_sinks)
        return {"artifact_sha256": [sha(raw[str(i)]).hex() if str(i) in raw else None for i in range(len(rows))],
                "inspection": "accepted_derivative" if derivative and staged else "accepted_exact_or_absent",
                "ordered_admitted_counts": [len(raw.get(str(i), b"")) for i in range(len(rows))],
                "ordinary_sinks_before_commit": [table for table, values in store.evidence_snapshot().items() if values],
                "admitted_bytes_hex": admitted.hex(), "admitted_count": len(admitted), "admitted_sha256": sha(admitted).hex(),
                "persistent_original_count": sum(derivative and original in data for data in durable.values()),
                "persistent_original_digest_count": sum(derivative and original_digest.encode("ascii") in data
                                                        for data in durable.values()),
                "transform_link": rows[0]["transform"], "scope_and_lease_joined": bool(staged),
                "trusted_kinds": len(staged.receipts) if staged else 0, "staging_eligible": bool(staged),
                "verdict_delta": self.verdict_rows(store),
                "original_total": sum(row["length"] for row in capture.values()),
                "admitted_total": sum(row["length"] for row in graph["admitted_blobs"].values()),
                "observed_evidence": self.verdict_rows(store),
                "diagnostics": "sanitized_control_fact_only" if decision != "staged" else None, "disclosure_count": disclosure_count,
                "new_projections": projection, "persistent_sinks_with_rejected_raw": rejected_sinks,
                "rejected_original_discarded": decision != "staged" and store.staged(attempt) is None and not rejected_sinks,
                "ordinary_sink_effects": sum(len(values) for values in store.evidence_snapshot().values())}

    def test_frozen_producer_and_recovery(self):
        for name, case in self.cases.items():
            if case["component"] != "recovery":
                continue
            with self.subTest(case=name), tempfile.TemporaryDirectory(prefix="specguard-b01-recovery-") as folder:
                path = Path(folder) / "fixture.db"
                if name in ("RECOVERY-LATE-OP", "RECOVERY-POSITIVE-SEALED-EMPTY"):
                    actual = self.producer_result(dict(case["fixture"]["steps"]))
                else:
                    actual = self.recovery_result(case["fixture"], path)
                self.assert_observation(actual, case)

    def test_recovery_uses_current_authority_instead_of_offered_snapshot(self):
        recovery = self.summary["recovery"]
        controls = (
            ("session", None, "recovery-operator"),
            ("session", recovery["session"] | {"revoked": True}, "recovery-operator"),
            ("peer_uid", "2007", "recovery-operator"),
            ("map", recovery["map"] | {"revoked": True}, "recovery-operator"),
            ("allow", None, "recovery-permission"),
            ("allow", recovery["allow"] | {"action": "other"}, "recovery-permission"),
        )
        for field, value, reason in controls:
            with self.subTest(field=field, value=value), tempfile.TemporaryDirectory() as folder:
                with self.fixture_store(Path(folder) / "fixture.db") as store:
                    store.seed_history(self.prior)
                    store.block(recovery["block"])
                    snapshot = store.evidence_snapshot()
                    current = self.recovery_sample(recovery)
                    sampled = []

                    def change():
                        self.assertTrue(store.db.in_transaction)
                        current[field] = value

                    def sample():
                        sampled.append(current[field])
                        return current

                    attempt = recovery["block"]["attempt"]
                    frozen = pin(recovery)
                    with self.assertRaisesRegex(ProtocolDenied, f"^{reason}$"):
                        store.clear(attempt, recovery, sample, before_durable=change)
                    self.assertEqual(sampled, [value])
                    self.assertEqual(pin(recovery), frozen)
                    with self.fixture_store(store.path, reopen=True) as reopened:
                        self.assertTrue(reopened.is_blocked())
                        self.assertIsNone(reopened.current_domain())
                        self.assertEqual(reopened.evidence_snapshot(), snapshot)
                        self.assertEqual(reopened.db.execute("SELECT * FROM recovery_clear").fetchall(), [])
                    trace("recovery-current-authority", changed_field=field, reason=reason, sampled_after_change=sampled == [value])

    def test_recovery_epoch_blocks_admission_and_requires_fresh_dispatch(self):
        recovery = self.summary["recovery"]
        graph = self.graphs["base"]
        current = self.recovery_sample(recovery)
        with tempfile.TemporaryDirectory() as folder, self.fixture_store(Path(folder) / "fixture.db") as store:
            store.seed_history(self.prior)
            old, _ = self.consumed(store, graph)
            stage = self.stage(store, graph)
            store.block(recovery["block"])
            store.clear(stage.attempt, recovery, lambda: current)
            before = store.evidence_snapshot()
            after_clear = current["at"] + 1
            offer = graph["seal"] | {"eventLo": str(after_clear), "eventHi": str(after_clear)}
            self.journal(old, stage, offer)
            with self.assertRaisesRegex(ProtocolDenied, "^fixture-authority-epoch$"):
                store.admit(stage, offer, old, after_clear)
            self.assertEqual(store.evidence_snapshot(), before)

            with self.fixture_store(store.path, reopen=True) as reopened:
                stale = FixtureAuthority(graph, reopened)
                run = FixtureAttempt(stale)
                pair = stale.state["pair"]
                with self.assertRaisesRegex(ProtocolDenied, "^fixture-authority-epoch$"):
                    run.open_pair(canonical(pair), int(pair["issuedAt"]), uid=stale.state["attested_peer_uid"])
                self.assertIsNone(reopened.active_binding(graph["lease"]["grant"]))
                fresh = deepcopy(self.graphs["second-attempt-unique"])
                new_domain = current["domain"] | {"authorityEpoch": "11"}
                self.assertEqual(reopened.current_domain(), new_domain)
                for record in (fresh["lease"], fresh["intent"]["lease"], fresh["authority"]["pair"],
                               fresh["authority"]["grant"], *fresh["authority"]["sessions"].values()):
                    record["domain"] = new_domain
                fresh["intent"]["grant_sha256"] = pin(fresh["authority"]["grant"])
                authority, launch = self.consumed(reopened, fresh)
                launch.paused(int(fresh["time"]["paused"]), self.shared, self.shared["media"])
                self.assertEqual(launch.paused_allocations, 1)
                self.assertEqual(reopened.active_binding(fresh["lease"]["grant"]), (canonical(launch.grant), launch.intent))
                self.assertEqual(reopened.evidence_snapshot(), before)
                trace("recovered-dispatch", old_admission="fixture-authority-epoch", old_pair=run.state,
                      reopened_epoch=new_domain["authorityEpoch"], fresh_allocations=launch.paused_allocations,
                      fresh_lease=authority.active_lease == fresh["lease"])

    def producer_result(self, steps):
        fresh = self.graphs["second-attempt-unique"]
        p, lease = fresh["producer"], fresh["lease"]
        op, = p["intents"]
        scopes = p["reservation"]
        custody = ProducerCustody(lease, p["planned_epoch"], p["fence_generation"], scopes)
        intent = op | {"state": "intended", "resources": []}
        custody.reserve(intent, int(steps.get("intent", "100000000000")), durable_intent=True)
        custody.invoke(op["op"], int(steps.get("external_op_pending", "101000000000")))
        custody.fence(int(steps["stop_and_fence"]))
        absent = fresh["producer"]["absence"]["remaining"]
        after_fence = self.probe(custody.invoke, op["op"], int(steps["stop_and_fence"]) + 1)
        early = self.probe(custody.census, int(steps.get("preliminary_empty_census", "111000000000")), absent,
                           current_generation=p["fence_generation"], independently_covered=True)
        late = op["resources"][:1] if "callback_returns_live_handle" in steps else []
        custody.resolve(op["op"], resources=late, channels_closed=True, no_future_effect=True)
        accounted, _ = custody.operations[op["op"]]
        adopted = list(custody.live_resources.values()) == late
        for item in late:
            custody.destroy(item)
        seal_time = int(steps.get("adopt_destroy_account_and_seal", steps.get("durable_operation_resolution_and_seal")))
        sealed = self.probe(custody.seal, seal_time, quiescent=True)
        eligible = self.probe(custody.census, int(steps.get("verified_complete_absence", steps.get("empty_census"))), absent,
                              current_generation=p["fence_generation"], independently_covered=True)
        return {"initial_empty_census_eligible": early, "late_result_adopted_into_teardown": adopted,
                "new_allocation_after_fence": int(after_fence), "remaining_inventory_after_destroy": len(custody.live_resources),
                "seal_only_after_callback_resolution": sealed and custody.sealed_at > int(steps.get("callback_returns_live_handle", "0")),
                "absence_eligible": eligible, "operation": accounted["state"], "producer_seal_eligible": sealed}

    @staticmethod
    def recovery_sample(recovery):
        return deepcopy({"at": int(recovery["clear_event"]["hi"]), "domain": recovery["current_domain"],
                         "generation": int(recovery["current_generation"]), "challenge": recovery["challenge"],
                         "session": recovery["session"], "map": recovery["map"],
                         "peer_uid": recovery["peer_uid"], "allow": recovery["allow"]})

    def recovery_result(self, fixture, path):
        recovery = deepcopy(self.summary["recovery"])
        controls, steps = fixture["controls"], dict(fixture["steps"])
        block = recovery["block"]
        attempt = block["attempt"]
        base = self.graphs["base"]
        current = self.recovery_sample(recovery)
        if "recovery_baseline_sha256" in controls:
            self.assertEqual(pin(recovery), controls["recovery_baseline_sha256"])
        recovery["clear_event"] = controls.get("offered_clear_event", controls.get("clear_event", recovery["clear_event"]))
        recovery["challenge"] = controls.get("offered_challenge", recovery["challenge"])
        recovery["absence"] = controls.get("offered_absence", recovery["absence"])
        current["at"] = int(recovery["clear_event"]["hi"])
        current["session"] = controls.get("still_current_session", current["session"])
        current["allow"] = controls.get("still_current_recovery_permission", current["allow"])
        current["peer_uid"] = controls.get("observed_kernel_peer_uid", current["peer_uid"])
        current["challenge"]["id"] = controls.get("current_challenge_id", current["challenge"]["id"])
        if "revoke_recovery_map_at" in controls:
            self.assertLess(int(controls["revoke_recovery_map_at"]), current["at"])
            current["map"]["revoked"] = True
        change = controls.get("change_after_fresh_absence", {})
        current["domain"] = change.get("current_domain", current["domain"])
        current["generation"] = int(change.get("current_generation", current["generation"]))
        if "operation_state" in controls or "persist_intent_and_op" in steps:
            state = controls.get("operation_state", "pending")
            recovery["producer_seal"]["operations"][0]["state"] = state
            recovery["resolution"]["terminal_state"] = state
            if state not in ("accounted", "sealed_empty"):
                recovery["resolution"]["callback_channel_closed"] = False
        if "remaining_storage" in controls:
            recovery["absence"]["remaining"]["storage"] = controls["remaining_storage"]
        if "unknown_owner_handles" in controls:
            recovery["absence"]["remaining"]["fds"] = controls["unknown_owner_handles"]
        if "absence.lost" in controls:
            recovery["absence"]["lost"] = controls["absence.lost"]
        if "current_fencing_generation" in controls:
            current["generation"] = int(controls["current_fencing_generation"])
            recovery["producer_seal"]["fencingGeneration"] = controls["receipt_fencing_generation"]
        if "recovery_baseline_sha256" not in controls:
            recovery["absence"]["producerSealDigest"] = pin(recovery["producer_seal"])
            recovery["clear_event"]["absence"] = pin(recovery["absence"])

        with self.fixture_store(path) as original:
            original.seed_history(self.prior)
            old, pending = self.consumed(original, base)
            original.block(block)
            snapshot = original.evidence_snapshot()
            with self.fixture_store(path, reopen=True) as store:
                self.assertTrue(store.is_blocked())
                decisions, sampled = [], []

                def sample():
                    sampled.append(current["at"])
                    return current

                def compete():
                    if controls.get("pending_dispatch_under_old_grant"):
                        with self.assertRaisesRegex(ProtocolDenied, "^fixture-work-blocked$"):
                            pending.paused(current["at"], self.shared, self.shared["media"])
                        decisions.append("fixture-work-blocked")

                effects = None
                if "durable_clear_result" in controls:
                    with self.unproved_commit(store), self.assertRaisesRegex(ProtocolDenied, "^recovery-unresolved$"):
                        store.clear(attempt, recovery, sample, before_durable=compete)
                    decision = "recovery-unresolved"
                else:
                    try:
                        effects = store.clear(attempt, recovery, sample, before_durable=compete)
                        decision = "cleared"
                    except ProtocolDenied as denied:
                        self.assertRegex(str(denied), "^recovery-|^producer-")
                        self.assertIsNone(denied.wire_reply)
                        decision = str(denied)
                self.assertEqual(sampled, [current["at"]])
                self.assertEqual(store.evidence_snapshot(), snapshot)
                if "try_same_challenge_again" in steps:
                    with self.assertRaisesRegex(ProtocolDenied, "^recovery-challenge-spent$"):
                        store.clear(attempt, recovery, sample)
                blocked = store.is_blocked()
                count = store.db.execute("SELECT count(*) FROM recovery_clear WHERE attempt=?", (attempt,)).fetchone()[0]

            with self.fixture_store(path, reopen=True) as reopened:
                self.assertEqual(reopened.is_blocked(), blocked)
                self.assertEqual(reopened.evidence_snapshot(), snapshot)
                persisted_clear = reopened.db.execute("SELECT data FROM recovery_clear WHERE attempt=?", (attempt,)).fetchone()
                self.assertEqual(persisted_clear, (canonical(effects),) if effects else None)
                epoch = reopened.current_domain()
                self.assertEqual(epoch, current["domain"] | {"authorityEpoch": effects["authorityEpoch"]} if effects else None)
                dispatch_authority = FixtureAuthority(base, reopened)
                dispatch = FixtureAttempt(dispatch_authority)
                dispatch_reason = "fixture-work-blocked" if blocked else "fixture-authority-epoch"
                pair = dispatch_authority.state["pair"]
                with self.assertRaisesRegex(ProtocolDenied, f"^{dispatch_reason}$"):
                    dispatch.open_pair(canonical(pair), int(pair["issuedAt"]), uid=dispatch_authority.state["attested_peer_uid"])
                decisions.append(dispatch_reason)
                self.assertFalse(dispatch_authority.opened_pairs)
                projection = reopened.projection(attempt)[0]
                same_history = reopened.prior_history() == self.prior
        cleared = persisted_clear is not None
        trace("recovery-clear", decision=decision, current_sample=sampled, blocked_on_reopen=blocked,
              dispatch_decisions=decisions, epoch_on_reopen=epoch["authorityEpoch"] if epoch else None,
              projected=projection, attributed_clears=count, prior_unchanged=same_history)
        return (json.loads(persisted_clear[0]) if cleared else {}) | {
            "blocked": blocked, "clears": count, "authority_epoch": current["domain"]["authorityEpoch"] if cleared else None,
            "challenge_consumed": cleared, "new_admissions_for_old_attempt": projection,
            "new_launches": dispatch.paused_allocations, "prior_history": "byte_identical" if same_history else "changed",
            "attributed_clear_records": count, "fresh_grant_and_lease_required": dispatch_reason == "fixture-authority-epoch",
            "old_attempt_outcome": block["prior_outcome"], "old_candidate_rows_added": projection,
            "old_grant_invalidated": not dispatch_authority.opened_pairs, "old_launches": dispatch.paused_allocations,
            "old_epoch_fenced": not dispatch_authority.opened_pairs, "old_start_resumed": dispatch.possible_sends,
            "challenge_consumed_on_valid_clear": cleared, "new_launches_during_recovery": pending.paused_allocations,
            "additional_clear_records": count - int(cleared), "new_launches_from_challenge": dispatch.paused_allocations,
        }
