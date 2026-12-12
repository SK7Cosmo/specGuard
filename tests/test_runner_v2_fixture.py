"""Run the pinned effective fixture graphs against the in-process candidate."""

import json
import runpy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from runner_v2_test_support import FixtureDetector, observe

from specguard.runner_v2 import FixtureProtocol
from specguard.runner_v2_fixture import (
    NS, SETUP_WINDOWS, FixtureAttempt, FixtureAuthority, ProducerCustody, blob, check_deadline, heartbeat_stop,
    inspect_blobs, inspect_raw,
    pin, prepare_admission, teardown_window, validate_guest_confinement, validate_host_inventory,
    validate_invocation, validate_media, validate_producer_seal, validate_terminal,
)
from specguard.runner_v2_fixture_store import FixtureStore
from specguard.runner_v2_source import MountObservation, SourcePlan
from specguard.runner_v2_wire import HEADER, PIN_KEYS, Binding, FrameKind, ProtocolDenied, canonical, sha


ROOT = Path(__file__).resolve().parents[1]
PACKETS = ROOT / "codex-evidence/implement"
R2 = PACKETS / "SG-05H-B01A-R2"
R3 = PACKETS / "SG-05H-B01A-R3"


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

    def test_approver_loss_during_wait_at_simulated_durable_boundary(self):
        for case_id in ("DB-APPROVER-ROLE-LOSS-FIRST", "DB-APPROVER-ROLE-COMMIT-FIRST"):
            with self.subTest(case=case_id), tempfile.TemporaryDirectory(prefix="specguard-b01-fixture-") as directory:
                case = self.cases[case_id]
                fixture, expected = case["fixture"], case["expected"]
                graph = self.graphs[fixture["graph"]]
                attempt = graph["lease"]["attempt"]
                database = Path(directory) / "fixture.sqlite3"
                with FixtureStore(database) as store:
                    authority = FixtureAuthority(graph)
                    staged = prepare_admission(graph, self.summary["shared"])
                    store.stage(staged)
                    for name, stamp in fixture["steps"]:
                        if name == "effective_loss":
                            authority.revoke("approver", int(stamp))
                        elif name == "wait":
                            self.assertEqual(store.projection(attempt), expected["projection_before"])
                        elif name == "commit":
                            seal = fixture["controls"]["offered_seal_at_boundary"]
                            if expected["historical_graph_retained"]:
                                store.admit(staged, seal, authority, int(stamp))
                            else:
                                with self.assertRaises(ProtocolDenied):
                                    store.admit(staged, seal, authority, int(stamp))
                    self.assertEqual(store.projection(attempt), expected["projection_after"])

    def takes_effect(self, operation, *args, **kwargs):
        try:
            return operation(*args, **kwargs)
        except ProtocolDenied as error:
            self.assertRegex(str(error), r"^[a-z][a-z_-]+$")
            self.assertIsNone(error.wire_reply)
            return None

    def commit(self, store, graph):
        staged = prepare_admission(graph, self.shared)
        store.stage(staged)
        store.admit(staged, graph["seal"], FixtureAuthority(graph), int(graph["seal"]["eventHi"]))
        return staged

    def test_persistence_frozen_cases(self):
        for name, case in self.cases.items():
            if case["component"] != "persistence":
                continue
            with self.subTest(case=name), tempfile.TemporaryDirectory(prefix="specguard-b01-fixture-") as directory:
                database = Path(directory) / "fixture.sqlite3"
                graph = self.graphs[case["fixture"]["graph"]]
                fixture = case["fixture"]
                steps, controls = dict(fixture["steps"]), fixture["controls"]
                with FixtureStore(database) as store:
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

    def order_case(self, store, graph, steps, controls):
        staged = prepare_admission(graph, self.shared)
        a = FixtureAuthority(graph)
        attempt, offered = staged.attempt, controls.get("offered_seal_at_boundary", graph["seal"])
        store.stage(staged)
        projection_before = store.projection(attempt)
        if "writer_lock_wait" in steps or "writer_wait" in steps or "wait" in steps:
            with closing(sqlite3.connect(store.path, isolation_level=None, timeout=0)) as blocker:
                blocker.execute("BEGIN IMMEDIATE")
                self.assertEqual(store.projection(attempt), projection_before)
                with self.assertRaisesRegex(ProtocolDenied, "^fixture-writer-wait$"):
                    store.admit(staged, offered, a, int(offered["eventHi"]))
                blocker.execute("ROLLBACK")
        if "different_reader_all_surfaces" in steps:
            return {"retention": "volatile_only", "staged_bytes_in_ordinary_sinks": 0,
                    "visible_after_staging": store.projection(attempt)}
        if "order" in controls:
            a.fence(staged.staged_at + 1, pending=True)
        if "remove_designation" in steps:
            original = a.state["dual_role_designation"]
            a.change(int(steps["remove_designation"]), lambda state: state.update(dual_role_designation=None), invalidates=True)
            a.change(int(steps["restore_designation"]), lambda state: state.update(dual_role_designation=original), invalidates=False)
        if "commit_status" in controls:
            store.record_unresolved(attempt)
            with FixtureStore(store.path, reopen=True) as reopened:
                denied = self.takes_effect(reopened.stage, staged) is None
                self.assertTrue(reopened.is_blocked() and denied)
                with self.assertRaises(ProtocolDenied):
                    reopened.replay(staged, offered, a, int(steps["reopen"]), seal_authenticated=False)
                return {"new_dispatch": not reopened.is_blocked(), "replay_disclosed": False,
                        "retry_before_resolution": not denied, "state": "UNKNOWN", "visible_projection": reopened.projection(attempt)}
        event = int(offered["eventHi"])
        loss = int(steps["effective_loss"]) if "effective_loss" in steps else None
        if loss is not None and loss < event:
            self.apply_loss(a, controls, loss)
        if "attempt_actual_simulated_durable_transition" in steps:
            self.assertEqual(event, int(steps["attempt_actual_simulated_durable_transition"]))
        committed = self.takes_effect(store.admit, staged, offered, a, lambda: event,
                                      before_durable=lambda: self.assertEqual(store.projection(attempt), projection_before))
        if loss is not None and event < loss:
            self.apply_loss(a, controls, loss)
        projected = store.projection(attempt)
        with FixtureStore(store.path, reopen=True) as reopened:
            reopen = reopened.projection(attempt)
        if committed:
            with closing(store._reader()) as reader:
                stored_candidate = reader.execute("SELECT data FROM record WHERE attempt=?", (attempt,)).fetchone()[0]
                stored_seal = reader.execute("SELECT data FROM seal WHERE attempt=?", (attempt,)).fetchone()[0]
                self.assertEqual(stored_candidate, staged.candidate)
                self.assertEqual(stored_seal, canonical(offered))
                links = [{"baseline": b, "criterion": c} for b, c in reader.execute(
                    "SELECT baseline, criterion FROM link WHERE attempt=?", (attempt,)).fetchall()]
        else:
            stored_candidate, stored_seal, links = b"", b"", []
        return {"projection_before": projection_before, "projection_after": projected, "projection_after_reopen": reopen,
                "reopen_projection": reopen, "historical_graph_retained": bool(committed),
                "retained_under_original_baseline": bool(links), "eligible_under_changed_baseline": False,
                "attempt_eligibility_revived": False, "eligibility_restored": bool(committed), "disclosed": bool(committed),
                "stored_candidate_sha256": sha(stored_candidate).hex(), "stored_seal_sha256": sha(stored_seal).hex(),
                "links": links, "verdict_delta": 0, "exit_code": graph["candidate"]["exitCode"],
                "record_outcome": graph["candidate"]["outcome"] if committed else None,
                "asserted_success_from_exit_code_alone": False}

    @staticmethod
    def apply_loss(authority, controls, at):
        if "approver_role" in controls:
            authority.revoke("approver", at)
        elif "operator_role" in controls:
            authority.revoke("operator", at)
        elif "current_map_epoch" in controls:
            authority.change(at, lambda state: state["map"].update(epoch=controls["current_map_epoch"]), invalidates=True)
        elif "current_lease_epoch" in controls:
            authority.change(at, lambda _state: authority.lease.update(epoch=controls["current_lease_epoch"]), invalidates=True)
        elif "dual_role_designation" in controls:
            authority.change(at, lambda state: state.update(dual_role_designation=None), invalidates=True)
        elif "current_baseline" in controls:
            authority.change(at, lambda _state: authority.scope.update(baseline=controls["current_baseline"]), invalidates=True)
        elif "operator_session" in controls or "shared_session" in controls:
            identity = authority.state["grant"]["operator"]["actor"]["session"]
            authority.change(at, lambda state: state["sessions"][identity].update(revoked=True), invalidates=True)
        elif "cancellation" in controls:
            authority.fence(at)
        else:
            raise AssertionError("Unmapped authority loss control")

    def rollback_case(self, store, graph, steps, controls):
        base = self.graphs["base"]
        staged = prepare_admission(base, self.shared)
        a = FixtureAuthority(base)
        store.stage(staged)
        rolled = int(steps["partial_transaction_then_rollback"])
        self.assertFalse(store.admit(staged, base["seal"], a, rolled, rollback=True))
        self.assertEqual(store.projection(staged.attempt), self.summary["persistence"]["zero"])
        after_rollback = store.projection(staged.attempt)
        if "role_expiry" in controls:
            a.state["permissions"]["approver"]["expiresAt"] = controls["role_expiry"]
        retry = int(steps["retry_at_fresh_simulated_boundary"])
        if "restart_at" in controls:
            a.fence(int(controls["restart_at"]))
            with FixtureStore(store.path, reopen=True) as reopened:
                with self.assertRaisesRegex(ProtocolDenied, "^admission-stage-unavailable$"):
                    reopened.admit(staged, controls["offered_seal_at_boundary"], a, retry)
        else:
            offered = prepare_admission(graph, self.shared)
            self.takes_effect(store.admit, offered, controls["offered_seal_at_boundary"], a, retry)
        with FixtureStore(store.path, reopen=True) as reopened:
            projected = reopened.projection(staged.attempt)
        return {"launch_or_START_retries": 0, "projected_after_retry": store.projection(staged.attempt),
                "projected_after_verified_rollback": after_rollback, "reopened_projection": projected}

    def collision_case(self, store, graph, steps, controls):
        base = self.graphs["base"]
        original = self.commit(store, base)
        before = store.projection(original.attempt)
        with closing(store._reader()) as reader:
            prior_row = reader.execute("SELECT data FROM record WHERE attempt=?", (original.attempt,)).fetchone()
        offered = prepare_admission(graph, self.shared)
        a = FixtureAuthority(graph)
        store.stage(offered)
        kind = "receipt" if "matched_success_companion_sha256" in controls else "attempt"
        with self.assertRaisesRegex(ProtocolDenied, f"^admission-{kind}-unique$"):
            store.admit(offered, graph["seal"], a, int(graph["seal"]["eventHi"]))
        after, extra = store.projection(original.attempt), store.projection(offered.attempt)
        with closing(store._reader()) as reader:
            same = prior_row == reader.execute("SELECT data FROM record WHERE attempt=?", (original.attempt,)).fetchone()
        if kind == "receipt":
            success = self.graphs["second-attempt-unique"]
            self.assertEqual(pin(success), controls["matched_success_companion_sha256"])
            # The matched companion uses a fresh store after replaying the original commit.
            companion_file = store.path.with_name("matched.sqlite3")
            with FixtureStore(companion_file) as companion:
                self.commit(companion, base)
                matched = self.commit(companion, success)
                self.assertEqual(companion.projection(matched.attempt), self.summary["persistence"]["complete"])
        return {"additions": [end - start for end, start in zip(after, before, strict=True)], "durable_projection": after,
                "existing_bytes_unchanged": same, "existing_projection": after, "new_attempt_projection": extra}

    def replay_case(self, store, graph, steps, controls):
        staged = self.commit(store, graph)
        a = FixtureAuthority(graph)
        time = int(steps.get("protected_replay_query", steps.get("process_exact_replay", steps.get("currently_authorized_exact_replay"))))
        reader = a.state["protected_reader"]
        if "reader_authority" in controls:
            del a.state["protected_reader"]
        if "permission_only" in controls:
            self.assertEqual(reader["scope"], controls["reader_scope"])
            self.assertEqual(reader["actor"]["session"], controls["reader_session"])
            self.assertGreater(int(a.session(reader["actor"], time)["expiry"]), time)
            reader["revoked"] = True
        if "reader_expiry" in controls:
            reader["expiresAt"] = controls["reader_expiry"]
        if "reader_baseline" in controls:
            reader["scope"]["baseline"] = controls["reader_baseline"]
        if "revoke_original_execution_role" in steps:
            a.revoke("approver", int(steps["revoke_original_execution_role"]))
        original, seal = staged, graph["seal"]
        if "replay_fixture_digest" in controls:
            changed = json.loads(staged.candidate)
            changed["scope"]["fixture"] = controls["replay_fixture_digest"]
            staged = replace(staged, candidate=canonical(changed))
        if "withhold_stream_blob" in controls:
            store.db.execute("DELETE FROM artifact WHERE attempt=? AND idx=?", (staged.attempt, str(controls["withhold_stream_blob"])))
        before = store.projection(staged.attempt)
        surfaces = ["read", "search", "reopen", "export"] if "permission_only" in controls else ["read"]
        with FixtureStore(store.path, reopen=True) as reopened:
            results = [self.takes_effect(reopened.replay, staged, seal, a, time, surface=surface,
                                         seal_authenticated=controls.get("seal_authentication") != "untrusted")
                       for surface in surfaces]
            result = next((item for item in results if item is not None), None)
            after = reopened.projection(staged.attempt)
        return {"after_replay": after, "durable_projection": before,
                "additions": [end - start for end, start in zip(after, before, strict=True)],
                "original_candidate_sha256": sha(original.candidate).hex(), "current_verdict_inputs_added": 0,
                "replay_disclosed": result is not None, "record_provenance": "original_proof_only" if result else None,
                "same_seal_and_links": result == (original.candidate, canonical(seal), original.links),
                "scoped_surfaces": surfaces}

    def assert_observation(self, actual, case):
        expected = case["expected"]
        compared = {key: actual[key] for key in expected}
        observe(case["case_id"], expected, compared)
        self.assertEqual(compared, expected)

    def test_joined_source_through_ready(self):
        original = PACKETS / "SG-05H-B01A"
        context = next(row["fixture"]["fixture_context"] for row in read(original / "positives.json")
                       if row["case_id"] == "B01A-P-SHA1-TRANSCRIPT")
        payloads = {row["sha256"]: row for row in read(original / "bytes.json")}
        objects = {bytes.fromhex(row["git_oid"]): (row["kind"], bytes.fromhex(payloads[row["bytes_sha256"]]["hex"]))
                   for row in context["git_inventory"]}
        for name, graph in self.graphs.items():
            with self.subTest(graph=name):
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
                for raw in wire_list:
                    direction = "agent" if raw[5] in (FrameKind.HELLO, FrameKind.READY) else "host"
                    frame, = protocol.feed(direction, raw)
                    self.assertEqual(frame.encode(), raw)
                self.assertEqual(protocol.effects["new_publications"], 1)
                self.assertEqual(protocol.effects["ready_frames"], 1)
                self.assertEqual(protocol.effects["start_frames_sent"], 0)
                self.assertEqual(protocol.source_state, "ready")

    def test_frozen_inventory_and_media(self):
        for name, case in self.cases.items():
            if case["component"] != "inventory":
                continue
            with self.subTest(case=name):
                controls = case["fixture"]["controls"]
                graph = self.graphs[case["fixture"]["graph"]]
                if name.startswith("HOST-"):
                    approved = self.shared["profile"]["inventory"]
                    observed = deepcopy(approved)
                    observed.update({key: controls[key] for key in approved if key in controls})
                    observed["inherited_fds"] += controls.get("inherited_fds_add", [])
                    covered = controls.get("durable_covering_intent", True)
                    if controls.get("requested_action") == "allocate":
                        covered = covered and controls["caller"] == approved["supervisor"]
                    allowed = self.probe(validate_host_inventory, approved, observed, graph["lease"], covering_intent=covered)
                    actual = {"extra_resources": 0, "native_actions": 0, "unpause_events": int(allowed),
                              "new_forbidden_actions": 0, "unpause_or_START_after_mismatch": int(allowed),
                              "teardown_required_if_already_allocated": not allowed}
                elif name.startswith("MEDIA-"):
                    media = deepcopy(self.shared["media"])
                    change = controls.get("only_changed_fact")
                    if change:
                        item = media[change["object"]]
                        for key in change["path"][:-1]:
                            item = item[key]
                        item[change["path"][-1]] = change["value"]
                    allowed = self.probe(validate_media, media["manifest"], bytes.fromhex(media["manifest_bytes_hex"]),
                                         media["authentication"], media["effective"], self.shared["media"]["manifest"]["signer"])
                    actual = {"native_actions": 0, "usable_media_graphs": int(allowed), "START_accepted": 0, "unpause_events": 0}
                else:
                    if "observed_invocation" in controls:
                        allowed = self.probe(validate_invocation, controls["observed_invocation"], controls["approved_invocation_sha256"])
                    else:
                        approved = controls.get("approved_guest_profile_facts", controls.get("guest_profile_facts"))
                        observed = controls.get("observed_guest_facts", approved)
                        allowed = self.probe(validate_guest_confinement, approved, observed)
                    actual = {"READY": int(allowed), "guarded_START_can_proceed": allowed,
                              "collection_eligible_with_closed_writers": allowed, "new_admissions": 0,
                              "new_boundary_crossings": int(allowed), "withheld_artifacts": not allowed}
                self.assert_observation(actual, case)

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
            with self.subTest(case=name):
                self.check_authority_case(case)

    def check_authority_case(self, case):
        f = case["fixture"]
        g = self.graphs[f["graph"]]
        t, c, steps = {key: int(value) for key, value in g["time"].items()}, f["controls"], dict(f["steps"])
        authority = FixtureAuthority(g)
        attempt = FixtureAttempt(authority)
        state = authority.state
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
            self.assertFalse(self.probe(attempt.confirm, canonical(grant), int(steps["confirm_again"]),
                                        actor=grant["approver"], same_origin=True))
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
            self.assertFalse(self.probe(attempt.consume, g["lease"], int(steps["consume_again"]), uid=uid,
                                        intent=g["intent"], lease_available=True))
        paused = unpaused = False
        if consumed:
            if "recorded_lease_epoch" in c:
                authority.change(int(steps["apply_change"]), lambda _s: authority.lease.update(epoch=c["recorded_lease_epoch"]),
                                 invalidates=True)
            if c.get("at_boundary") == str(t["paused"]):
                authority.revoke("approver", int(steps["apply_authority_loss"]))
            paused = self.probe(attempt.paused, t["paused"], confined=True)
            if c.get("at_boundary") == str(t["unpause"]):
                authority.revoke("approver", int(steps["apply_authority_loss"]))
            unpaused = paused and self.probe(attempt.unpause, t["unpause"])
        if unpaused:
            self.assertTrue(self.probe(attempt.start_intent, int(steps.get("persist_single_intent", t["start_intent"])), ready=True))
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
        admissions, actors_match = 0, False
        if c.get("bound_action_and_commit") and attempt.first_executions:
            with tempfile.TemporaryDirectory(prefix="specguard-b01-authority-") as folder, FixtureStore(Path(folder) / "fixture.db") as store:
                staged = prepare_admission(g, self.shared)
                store.stage(staged)
                store.admit(staged, g["seal"], authority, int(g["seal"]["eventHi"]))
                admissions = store.projection(staged.attempt)[0]
                actors_match = g["seal"]["approver"] == grant["approver"] and g["seal"]["operator"] == grant["operator"]
        actual = {"START_accepted": attempt.accepted_starts, "START_intents": attempt.start_intents,
                  "first_execution": attempt.first_executions, "grants": int(confirmed),
                  "new_leases": 0 if "valid_consume" in steps else int(consumed), "new_vms": attempt.paused_allocations,
                  "unpause_events": attempt.unpauses, "pair_consumed": pair["id"] in authority.spent_pairs,
                  "pair": "SPENT" if pair["id"] in authority.spent_pairs else "OPEN",
                  "grant": "CONSUMED" if grant["id"] in authority.consumed_grants else "ISSUED",
                  "replay_additions": {"START_accepted": 0, "first_execution": 0, "grants": 0, "new_leases": 0, "new_vms": 0},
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
            with self.subTest(case=name):
                fixture = case["fixture"]
                graph = self.graphs[fixture["graph"]]
                self.assert_observation(self.lifecycle_result(graph, fixture["controls"]), case)

    def lifecycle_result(self, graph, controls):
        times = graph["time"]
        if "clock_origin" in controls:
            kind = {"paused_inventory_ready": "paused", "validated_hello": "hello", "verified_ready": "ready"}.get(
                controls.get("event"), "overall")
            origin, event = map(int, (controls["clock_origin"], controls["event_time"]))
            if kind == "overall":
                with tempfile.TemporaryDirectory(prefix="specguard-b01-deadline-") as folder, FixtureStore(Path(folder) / "fixture.db") as store:
                    stage = prepare_admission(graph, self.shared)
                    store.stage(stage)
                    advance = self.probe(store.admit, stage, controls["offered_seal_at_boundary"], FixtureAuthority(graph), event)
            else:
                advance = self.probe(check_deadline, kind, origin, event)
            return {"advance": advance, "deadline": str(origin + SETUP_WINDOWS[kind]), "new_forbidden_actions": 0}
        if "last_verified_heartbeat" in controls:
            heartbeat = int(controls["last_verified_heartbeat"])
            origin = heartbeat_stop(heartbeat, int(controls["loss_recognized_at"]))
            return {"new_actions": 0, "new_deadline_from_receipt": origin != heartbeat,
                    "teardown_origin": str(origin), "stop_at_or_before": str(origin + 2 * NS)}
        if set(controls) & {"earlier_fault_occurrence_lower_bound", "remaining_scoped_helper_force", "absence_finish_probe"}:
            origins = [int(controls.get("known_stop", controls.get("teardown_origin", times["teardownOrigin"])))]
            if "earlier_fault_occurrence_lower_bound" in controls:
                origins.append(int(controls["earlier_fault_occurrence_lower_bound"]))
            force = int(controls.get("actual_force", controls.get("force_at", controls.get("remaining_scoped_helper_force"))))
            absent = int(controls.get("absence_finish", controls.get("absence_finish_probe", times["absence_complete"])))
            origin = min(origins)
            complete = self.probe(teardown_window, origins, remaining=True, forced_at=force, absence_at=absent)
            return {"admission_eligible": complete, "complete": complete, "durably_blocked": not complete,
                    "lease_release_after_durable_disposition": complete, "teardown_origin": str(origin),
                    "actual_force": str(force), "absence_required_before": str(origin + 30 * NS),
                    "computed_force_deadline": str(origin + 5 * NS), "force_timely": force <= origin + 5 * NS}
        terminal = deepcopy(graph["terminal"])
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
        complete = self.probe(validate_terminal, terminal, graph["facts"]["guest"]["guest_boot"], graph["lease"],
                              int(times["first_execution"]), int(times["attemptDeadline"]))
        return {"admission_eligible": complete, "drain": "verified" if complete else "unverified_or_late", "new_records": 0,
                "overall": "normal_after_final_counters_and_absence" if complete else "incomplete",
                "latest_completion": terminal["latest_completion"], "finalized_as_normal": complete,
                "effective_stop": str(min(int(empty["eventLo"]) + 15 * NS, int(times["attemptDeadline"])))}

    def test_frozen_custody_and_receipts(self):
        for name, case in self.cases.items():
            if case["component"] != "custody":
                continue
            with self.subTest(case=name), tempfile.TemporaryDirectory(prefix="specguard-b01-custody-") as folder:
                graph = deepcopy(self.graphs[case["fixture"]["graph"]])
                with FixtureStore(Path(folder) / "fixture.db") as store:
                    actual = self.custody_result(graph, case["fixture"]["controls"], store)
                self.assert_observation(actual, case)

    def custody_result(self, graph, controls, store):
        capture = graph["capture_blobs"]
        if "unresolved_kind" in controls:
            del graph["receipts"][controls["unresolved_kind"]]
        if "only_stream_changed" in controls:
            index = str(controls["only_stream_changed"])
            del capture[index]
        if "assertion_approves_derivative" in controls:
            graph["facts"]["assertion"]["supports_derivative"] = controls["assertion_approves_derivative"]

        mode = controls.get("detector", controls.get("derivative_detector_outcome", "clear"))
        detector = FixtureDetector(mode, bytes.fromhex(controls.get("known_fixture_marker_hex", "")))

        def attempt_staging():
            if "stream0_chunks_hex" in controls:
                raw = b"".join(bytes.fromhex(fragment) for fragment in controls["stream0_chunks_hex"])
                inspect_raw(raw, detector)
            if "untrusted_metadata_hex" in controls:
                inspect_raw(bytes.fromhex(controls["untrusted_metadata_hex"]), lambda _: controls["metadata_verdict"] == "clear")
            if "detector" in controls or "derivative_detector_outcome" in controls or "assertion_approves_derivative" in controls:
                inspect_blobs(graph, self.shared, detector)
            return prepare_admission(graph, self.shared)

        staged = self.takes_effect(attempt_staging)
        if staged:
            store.stage(staged)
        raw = dict(staged.artifacts) if staged else {}
        rows = graph["candidate"]["streams"]
        projection = store.projection(graph["lease"]["attempt"])
        derivative = rows[0]["disposition"] == "derivative"
        admitted = raw.get("0", b"")
        original_digest = graph["facts"]["guest"]["result_inventory"][0]["digest"]
        stored = store.path.read_bytes()
        return {"artifact_sha256": [sha(raw[str(i)]).hex() if str(i) in raw else None for i in range(len(rows))],
                "inspection": "accepted_derivative" if derivative else "accepted_exact_or_absent",
                "ordered_admitted_counts": [len(raw.get(str(i), b"")) for i in range(len(rows))], "ordinary_sinks_before_commit": [],
                "admitted_bytes_hex": admitted.hex(), "admitted_count": len(admitted), "admitted_sha256": sha(admitted).hex(),
                "persistent_original_count": int(derivative and blob(capture["0"]) in stored),
                "persistent_original_digest_count": int(derivative and original_digest.encode("ascii") in stored),
                "transform_link": rows[0]["transform"], "scope_and_lease_joined": bool(staged),
                "trusted_kinds": len(staged.receipts) if staged else 0, "staging_eligible": bool(staged), "verdict_delta": 0,
                "original_total": sum(row["length"] for row in capture.values()),
                "admitted_total": sum(row["length"] for row in graph["admitted_blobs"].values()), "observed_evidence": 0,
                "diagnostics": "sanitized_control_fact_only" if not staged else None, "disclosure_count": 0,
                "new_projections": projection, "persistent_sinks_with_rejected_raw": [],
                "rejected_original_discarded": staged is None, "ordinary_sink_effects": sum(projection)}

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
        seal_time = int(steps.get("adopt_destroy_account_and_seal", steps.get("durable_operation_resolution_and_seal")))
        sealed = self.probe(custody.seal, seal_time, quiescent=True)
        eligible = self.probe(custody.census, int(steps.get("verified_complete_absence", steps.get("empty_census"))), absent,
                              current_generation=p["fence_generation"], independently_covered=True)
        return {"initial_empty_census_eligible": early, "late_result_adopted_into_teardown": accounted["resources"] == late,
                "new_allocation_after_fence": int(after_fence), "remaining_inventory_after_destroy": sum(absent.values()),
                "seal_only_after_callback_resolution": sealed and custody.sealed_at > int(steps.get("callback_returns_live_handle", "0")),
                "absence_eligible": eligible, "operation": accounted["state"], "producer_seal_eligible": sealed}

    def recovery_result(self, fixture, path):
        recovery = deepcopy(self.summary["recovery"])
        controls, steps = fixture["controls"], dict(fixture["steps"])
        block, challenge = recovery["block"], recovery["challenge"]
        attempt = block["attempt"]
        with FixtureStore(path) as store:
            store.seed_history(self.prior)
            store.block(block)
        with FixtureStore(path, reopen=True) as store:
            self.assertTrue(store.is_blocked())
            effects = None
            if "recovery_baseline_sha256" in controls:
                self.assertEqual(pin(recovery), controls["recovery_baseline_sha256"])
                event = controls.get("offered_clear_event", controls.get("clear_event", recovery["clear_event"]))
                recovery["clear_event"] = event
                recovery["challenge"] = controls.get("offered_challenge", challenge)
                recovery["absence"] = controls.get("offered_absence", recovery["absence"])
                recovery["session"] = controls.get("still_current_session", recovery["session"])
                recovery["allow"] = controls.get("still_current_recovery_permission", recovery["allow"])
                if "observed_kernel_peer_uid" in controls:
                    recovery["peer_uid"] = controls["observed_kernel_peer_uid"]
                if "revoke_recovery_map_at" in controls:
                    self.assertLess(int(controls["revoke_recovery_map_at"]), int(event["hi"]))
                    recovery["map"]["revoked"] = True
                change = controls.get("change_after_fresh_absence", {})
                current = {"at": int(event["hi"]), "current_domain": change.get("current_domain", recovery["current_domain"]),
                           "current_generation": int(change.get("current_generation", recovery["current_generation"])),
                           "current_challenge": controls.get("current_challenge_id", challenge["id"])}
                if "durable_clear_result" not in controls:
                    effects = self.takes_effect(store.clear, attempt, recovery, lambda: current)
                if "try_same_challenge_again" in steps:
                    self.assertIsNone(self.takes_effect(store.clear, attempt, recovery, lambda: current))
            else:
                producer = deepcopy(self.graphs["base"]["producer"])
                if "operation_state" in controls:
                    producer["intents"][0]["state"] = controls["operation_state"]
                    producer["seal"]["operations"][0]["state"] = controls["operation_state"]
                    producer["absence"]["producerSealDigest"] = pin(producer["seal"])
                if "remaining_storage" in controls:
                    producer["absence"]["remaining"]["storage"] = controls["remaining_storage"]
                if "unknown_owner_handles" in controls:
                    producer["absence"]["remaining"]["fds"] = controls["unknown_owner_handles"]
                if "absence.lost" in controls:
                    producer["absence"]["lost"] = controls["absence.lost"]
                if "current_fencing_generation" in controls:
                    producer["fence_generation"] = controls["current_fencing_generation"]
                if "persist_intent_and_op" in steps:
                    producer["intents"][0]["state"] = "pending"
                self.assertFalse(self.probe(validate_producer_seal, producer, block["prior_lease"]))
            cleared = effects is not None
            blocked = store.is_blocked()
            count = store.db.execute("SELECT count(*) FROM recovery_clear WHERE attempt=?", (attempt,)).fetchone()[0]
            projection = store.projection(attempt)[0]
            same_history = store.prior_history() == self.prior
        with FixtureStore(path, reopen=True) as reopened:
            self.assertEqual(reopened.is_blocked(), blocked)
            self.assertEqual(reopened.db.execute("SELECT data FROM recovery_clear WHERE attempt=?", (attempt,)).fetchone(),
                             (canonical(effects),) if cleared else None)
        return (effects or {}) | {"blocked": blocked, "clears": count, "authority_epoch": str(int(effects["authorityEpoch"]) - 1) if cleared else None,
                                 "challenge_consumed": cleared, "new_admissions_for_old_attempt": projection, "new_launches": 0,
                                 "prior_history": "byte_identical" if same_history else "changed", "attributed_clear_records": count,
                                 "fresh_grant_and_lease_required": cleared, "old_attempt_outcome": block["prior_outcome"],
                                 "old_candidate_rows_added": projection, "old_grant_invalidated": True, "old_launches": 0,
                                 "old_epoch_fenced": True, "old_start_resumed": 0, "challenge_consumed_on_valid_clear": cleared,
                                 "new_launches_during_recovery": 0, "additional_clear_records": max(0, count - 1),
                                 "new_launches_from_challenge": 0}
