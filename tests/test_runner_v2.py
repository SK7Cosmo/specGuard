"""Independent SG-05H-B01A codec cases with the two approved R1 substitutions."""

import hashlib
import json
import unittest
from copy import deepcopy
from dataclasses import replace
from functools import cache
from pathlib import Path

from runner_v2_test_support import FixtureDetector, observe

from specguard.runner_v2 import (
    DrainObservation, FixtureProtocol, StartClock, fixture_profile_enabled, verify_attachment,
)
from specguard.runner_v2_source import MountObservation, SourcePlan
from specguard.runner_v2_wire import (
    HEADER, Binding, FrameDecoder, FrameKind, ProtocolDenied, advance_capacity, frame_capacity,
)


PACKETS = Path(__file__).resolve().parents[1] / "codex-evidence" / "implement"
ORIGINAL = PACKETS / "SG-05H-B01A"
R1 = PACKETS / "SG-05H-B01A-R1"
SUPERSEDED = frozenset({"B01A-D-ENTRY-WRONG-GIT-OID", "B01A-D-PATH-CASEFOLD-DIRECTORY"})
DISPOSITIONS = {
    "approved-manifest": "withhold_ready_and_start", "source-declaration-pin": "withhold_ready_and_start",
    "source-publication": "withhold_ready_and_start", "ready-pin": "withhold_sync_and_start",
    "start-cutoff": "refuse_start", "start-trailing": "refuse_start", "start-shutdown": "refuse_start",
    "capture-writers": "withhold_terminal_completion", "result-finality": "withhold_terminal_completion",
    "drain-deadline": "withhold_terminal_completion", "result-trailing": "withhold_terminal_completion",
    "result-required": "verification_incomplete", "inspection-withheld": "withhold_inspection_and_sink_disclosure",
    "capacity": "refuse_over_capacity", "profile-disabled": "refuse_dispatch", "attachment-pin": "refuse_reliance",
}


def load(path):
    return json.loads(path.read_bytes())


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def merge(base, overlay):
    result = deepcopy(base)
    for key, value in overlay.items():
        result[key] = merge(result[key], value) if isinstance(result.get(key), dict) and isinstance(value, dict) else value
    return result


class CodecOracles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {row["case_id"]: row["fixture"] for row in load(ORIGINAL / "positives.json")}
        cls.denials = {row["case_id"]: row["fixture"] for row in load(ORIGINAL / "denials.json")}
        cls.expected = {row["case_id"]: row["result"] for row in load(ORIGINAL / "expected-results.json")}
        cls.objects = {row["sha256"]: row for row in load(ORIGINAL / "bytes.json")}

    @classmethod
    @cache
    def materialize(cls, pin):
        item = cls.objects[pin]
        if "hex" in item:
            raw = bytes.fromhex(item["hex"])
        elif "concat" in item:
            raw = b"".join(cls.materialize(child) for child in item["concat"])
        else:
            raw = bytes.fromhex(item["repeat"]) * item["count"]
        assert len(raw) == item["size"] and digest(raw) == pin
        return raw

    def test_bind_fragmentation_and_encoding(self):
        for case_id in ("B01A-P-SHA1-TRANSCRIPT", "B01A-P-SHA256-TRANSCRIPT"):
            with self.subTest(case=case_id):
                fixture = self.cases[case_id]
                context = fixture["fixture_context"]
                event = fixture["events"][0]
                binding = Binding.from_hex(context["attempt_id"], context["nonce"], context["approved_manifest_sha256"])
                decoder = FrameDecoder("host", binding)
                raw = self.materialize(event["raw_bytes_sha256"])
                frames = []
                offset = 0
                for size in event["deliver_sizes"]:
                    frames.extend(decoder.feed(raw[offset:offset + size]))
                    offset += size
                frame, = frames
                expected = self.expected[case_id]["frames"][0]
                self.assertEqual(frame.kind, FrameKind.BIND)
                self.assertEqual(frame.fields, expected["body_fields"])
                self.assertEqual(digest(frame.encode()), expected["frame_bytes_sha256"])
                self.assertEqual(frame.encode(), raw)

    def test_reject_oversized_bind_before_body(self):
        context = self.cases["B01A-P-SHA1-TRANSCRIPT"]["fixture_context"]
        binding = Binding.from_hex(context["attempt_id"], context["nonce"], context["approved_manifest_sha256"])
        for case_id in ("B01A-D-BIND-OVER-LIMIT", "B01A-D-BIND-U32-HIGH"):
            with self.subTest(case=case_id):
                event, = self.denials[case_id]["events"]
                raw = self.materialize(event["raw_bytes_sha256"])
                decoder = FrameDecoder("host", binding)
                with self.assertRaises(ProtocolDenied) as caught:
                    list(decoder.feed(raw[:96]))
                self.assertEqual(caught.exception.before_body, self.expected[case_id]["pre_body_read_and_allocation_denied"])
                self.assertIsNone(caught.exception.wire_reply)

    def test_host_source_plan_matches_both_ready_controls(self):
        for case_id in ("B01A-P-SHA1-TRANSCRIPT", "B01A-P-SHA256-TRANSCRIPT"):
            with self.subTest(case=case_id):
                context = self.cases[case_id]["fixture_context"]
                before, *after = self.expected[case_id]["frames"]
                manifest = self.materialize(before["body_bytes_sha256"])
                objects = {bytes.fromhex(row["git_oid"]): (row["kind"], self.materialize(row["bytes_sha256"]))
                           for row in context["git_inventory"]}
                plan = SourcePlan.verify(manifest, objects, frozen=True)
                entries = [row["body_bytes_sha256"] for row in after if row["kind_decimal"] == FrameKind.ENTRY]
                self.assertEqual([digest(entry.encode()) for entry in plan.entries], entries)
                ready = next(row for row in after if row["kind_decimal"] == FrameKind.READY)
                self.assertEqual(plan.source_digest.hex(), ready["body_fields"]["source_sha256"])

    def test_corrected_guest_denials_have_no_publication_ready_or_start(self):
        for row in load(R1 / "codec-corrections.json"):
            with self.subTest(case=row["case_id"]):
                context = row["fixture"]
                binding = Binding.from_hex(context["attempt_id"], context["nonce"], context["approved_manifest_sha256"])
                protocol = FixtureProtocol(binding, context["approved_manifest_pins"],
                                           bytes.fromhex(context["agent_sha256"]), peer_attested=True)
                accepted = 0
                with self.assertRaises(ProtocolDenied) as caught:
                    for event in context["frames"]:
                        # Stop delivery at the first actual denial, preserving the unwritten suffix.
                        wire = bytes.fromhex(event["wire_hex"])
                        self.assertEqual(digest(wire), event["wire_sha256"])
                        list(protocol.feed(event["direction"], wire))
                        accepted += 1
                expected = row["expected"]
                self.assertEqual(accepted, expected["accepted_prefix_events"])
                self.assertEqual(caught.exception.reason, expected["isolated_predicate"])
                for key, count in expected["side_effects"].items():
                    self.assertEqual(protocol.effects[key], count, key)
                self.assertIsNone(caught.exception.wire_reply)
                self.assertTrue(protocol.rejected_data_discarded)
                actual = {"accepted_prefix_events": accepted, "denial_event_index": accepted,
                          "isolated_predicate": caught.exception.reason, "disposition": "terminate_attempt",
                          "rejected_bytes_discarded": protocol.rejected_data_discarded,
                          "wire_rejection_bytes": caught.exception.wire_reply,
                          "side_effects": {key: protocol.effects[key] for key in expected["side_effects"]}}
                observe(row["case_id"], expected, actual)

    def protocol(self, context, base):
        mount = context["read_only_map"]
        mount = MountObservation(tuple(map(bytes.fromhex, mount["leaves"])), tuple(map(bytes.fromhex, mount["directories"])),
                                 tuple(mount["modes"]), not mount.get("writable", False), True,
                                 context["confinement_preflight"])
        start = context["model_start"]
        clock = StartClock(start["h1_ns"], start["earliest_live_expiry_ns"], start["accept_guest_ns"])
        event = base["events"][0]
        plan = self.source_plan(context, self.materialize(event["raw_bytes_sha256"])[HEADER.size:])
        return FixtureProtocol(self.binding(context), context["approved_manifest_pins"],
                               bytes.fromhex(context["agent_sha256"]), peer_attested=True, source_plan=plan,
                               mount=mount, required_artifacts=[row["required"] for row in context["approved_artifacts"]],
                               start_clock=clock)

    @staticmethod
    def binding(context):
        return Binding.from_hex(context["attempt_id"], context["nonce"], context["approved_manifest_sha256"])

    def source_plan(self, context, manifest):
        objects = {bytes.fromhex(row["git_oid"]): (row["kind"], self.materialize(row["bytes_sha256"]))
                   for row in context["git_inventory"]}
        return SourcePlan.verify(manifest, objects,
                                 frozen=context.get("inventory_origin", "frozen_synthetic_snapshot") == "frozen_synthetic_snapshot")

    def deliver(self, protocol, context, events):
        frames = []
        for event in events:
            if "synthetic_event" in event:
                self.synthetic_event(protocol, context, event["synthetic_event"])
                continue
            wire = self.materialize(event["raw_bytes_sha256"])
            offset = 0
            for size in event["deliver_sizes"]:
                frames.extend(protocol.feed(event["direction"], wire[offset:offset + size]))
                offset += size
            self.assertEqual(offset, len(wire))
        return frames

    @staticmethod
    def synthetic_event(protocol, context, event):
        if event == "host_attested_graceful_write_shutdown_after_drain":
            protocol.host_shutdown(graceful=True, input_drained=True, authorized=True)
        elif event == "agent_capture_writers_closed":
            protocol.capture_closed(exclusive=context.get("capture_writers_closed", True))
        elif event in {"eof", "eof_without_attested_shutdown"}:
            protocol.eof()
        else:
            observed = DrainObservation(context.get("terminal_origin_ns", 8_000_000_000),
                                        context.get("attempt_deadline_ns", 600_000_000_000),
                                        context.get("last_completion_upper_bound_ns", 10_000_000_000),
                                        True, True, True, True, True, True, True)
            altered = {
                "transport_reset": {"queue_intact": False}, "forced_disconnect": {"graceful_shutdown": False},
                "writer_closure_unknown": {"writers_closed": False},
                "terminal_queue_loss_unknown": {"queue_intact": False},
                "overall_deadline_elapsed": {"attempt_deadline": observed.latest_completion},
                "final_attributed_counter_missing": {"final_counters": False},
                "agent_attested_graceful_write_shutdown": {"final_counters": False},
                "complete_corroborated_drain_with_final_transport_and_workload_counters": {},
            }
            protocol.drain(replace(observed, **altered[event]))

    def assert_frame(self, frame, expected):
        encoded = frame.encode()
        fields = frame.fields
        if "direction" not in expected:
            fields = {key: fields[key] for key in expected["body_fields"]}
        self.assertEqual(fields, expected["body_fields"])
        self.assertEqual(digest(encoded), expected["frame_bytes_sha256"])
        self.assertEqual(digest(encoded[HEADER.size:]), expected["body_bytes_sha256"])
        if "direction" in expected:
            self.assertEqual(frame.direction, expected["direction"])
            self.assertEqual(frame.kind, expected["kind_decimal"])
            self.assertEqual(frame.sequence, expected["sequence"])

    def test_start_acceptance_is_bound_to_validated_sync_tick(self):
        fixture = self.cases["B01A-P-SHA1-TRANSCRIPT"]
        context = fixture["fixture_context"]
        events = fixture["events"]
        shutdown = next(i for i, event in enumerate(events)
                        if event.get("synthetic_event") == "host_attested_graceful_write_shutdown_after_drain")
        started = self.materialize(events[shutdown + 1]["raw_bytes_sha256"])
        self.assertEqual(started[5], FrameKind.STARTED)
        g0 = 2_000_000_000
        cutoff = int.from_bytes(self.materialize(events[shutdown - 1]["raw_bytes_sha256"])[HEADER.size:], "big")
        valid_tick = context["model_start"]["accept_guest_ns"]
        self.assertLess(g0, valid_tick)
        self.assertLess(valid_tick, cutoff)

        for tick, accepted in ((0, False), (g0 - 1, False), (g0, True), (valid_tick, True), (cutoff, False)):
            with self.subTest(tick=tick):
                protocol = self.protocol(context, fixture)
                protocol.clock = replace(protocol.clock, accepted_guest_tick=tick)
                frames = self.deliver(protocol, context, events[:shutdown])
                self.assertEqual(next(frame.body[1] for frame in frames if frame.kind == FrameKind.SYNC_ACK), g0)
                matching_started = started[:HEADER.size] + tick.to_bytes(8, "big")
                if accepted:
                    self.synthetic_event(protocol, context, events[shutdown]["synthetic_event"])
                    frames = list(protocol.feed("agent", matching_started))
                    self.assertEqual([frame.kind for frame in frames], [FrameKind.STARTED])
                else:
                    with self.assertRaisesRegex(ProtocolDenied, "^start-shutdown$"):
                        self.synthetic_event(protocol, context, events[shutdown]["synthetic_event"])
                    with self.assertRaisesRegex(ProtocolDenied, "^channel-closed$"):
                        list(protocol.feed("agent", matching_started))
                    self.assertTrue(protocol.rejected_data_discarded)
                self.assertEqual(protocol.effects["accepted_starts"], int(accepted))
                self.assertEqual(protocol.effects["admission_count"], 0)
                self.assertEqual(protocol.effects["production_evidence_rows"], 0)

    def test_effective_codec_population(self):
        for case, fixture in (self.cases | self.denials).items():
            if case in SUPERSEDED:
                continue
            with self.subTest(case=case):
                expected = self.expected[case]
                actual = self.check_codec_case(fixture, expected)
                observe(case, expected, actual)

    def check_codec_case(self, fixture, expected):
        prefix = fixture.get("prefix")
        base = self.cases[prefix["case_id"]] if prefix else fixture
        context = merge(base.get("fixture_context", {}), fixture.get("fixture_context", {}))
        context = merge(context, fixture.get("context_overrides", {}))
        boundary = fixture.get("boundary")
        events = fixture["events"]
        protocol = None
        starting = {}
        actual = {}
        if boundary in (None, "simulated_inspection_only", "synthetic_drain_deadline_only"):
            protocol = self.protocol(context, base)
            if prefix:
                self.deliver(protocol, context, base["events"][:prefix["event_count"]])
            starting = protocol.effects
        try:
            if boundary in ("isolated_capacity_check", "isolated_sequence_check", "named_frame_fields_only"):
                event, = events
                raw = self.materialize(event["raw_bytes_sha256"])
                header = HEADER.unpack_from(raw)
                if boundary == "isolated_sequence_check":
                    isolated_binding = Binding.from_hex(context["attempt_id"], context["nonce"], header[-1].hex())
                else:
                    isolated_binding = self.binding(context.get("wire_identity", context))
                sequence = context["last_host_sequence"] + 1 if "last_host_sequence" in context else header[5]
                frame, = FrameDecoder(event["direction"], isolated_binding, next_sequence=sequence).feed(raw)
                if boundary == "isolated_capacity_check":
                    counter = context["counter"]
                    increment = frame_capacity(frame.kind, header[4])[counter]
                    self.assertEqual(increment, context["frame_increment"])
                    total = advance_capacity(counter, context["bytes_or_frames_before"], increment)
                    self.assertEqual(total, expected["total_at_boundary"])
                    self.assertEqual(digest(frame.encode()), expected["frame_bytes_sha256"])
                    actual.update(counter=counter, total_at_boundary=total, frame_bytes_sha256=digest(frame.encode()))
                else:
                    self.assert_frame(frame, expected)
                    raw_frame = frame.encode()
                    actual.update(body_fields=frame.fields, frame_bytes_sha256=digest(raw_frame),
                                  body_bytes_sha256=digest(raw_frame[HEADER.size:]))
            elif boundary == "host_pre_bind":
                self.source_plan(context, self.materialize(context["approved_manifest_body_sha256"]))
            elif boundary == "profile_gate":
                fixture_profile_enabled(context["fixture_run"], context["profile"] == "hosted_demo")
            elif boundary == "attachment_preflight":
                pin = context["attachment_sha256"]
                verify_attachment(self.materialize(events[0]["raw_bytes_sha256"]), bytes.fromhex(pin) if pin else None)
            elif boundary == "synthetic_channel_fact":
                main = self.cases["B01A-P-SHA1-TRANSCRIPT"]["fixture_context"]
                FixtureProtocol(self.binding(main), main["approved_manifest_pins"], bytes.fromhex(main["agent_sha256"]),
                                peer_attested=context["channel_fact"] == "single_attested_peer")
            else:
                frames = self.deliver(protocol, context, events)
                if "after_events" in context:
                    self.synthetic_event(protocol, context, context["after_events"])
                if "frames" in expected:
                    for frame, oracle in zip(frames, expected["frames"], strict=True):
                        self.assert_frame(frame, oracle)
                    self.assertEqual(protocol.source_state, expected["source_state"])
                    self.assertEqual(protocol.result_state, expected["result_state"])
                    actual.update(source_state=protocol.source_state, result_state=protocol.result_state, frames=[{
                        "name": frame.kind.name.lower(), "direction": frame.direction, "kind_decimal": int(frame.kind),
                        "sequence": frame.sequence, "body_fields": frame.fields, "frame_bytes_sha256": digest(frame.encode()),
                        "body_bytes_sha256": digest(frame.encode()[HEADER.size:]),
                    } for frame in frames])
                if boundary == "simulated_inspection_only":
                    detector = context["synthetic_detector"]
                    marker = self.materialize(detector["literal_bytes_sha256"])

                    inspect = FixtureDetector(detector["modeled_outcome"], marker)
                    inspected = protocol.inspect_stream(0, inspect)
                    self.assertEqual(inspected.hex(), expected["inspected_stream_sha256"])
                    actual["inspected_stream_sha256"] = inspected.hex()
                if boundary == "synthetic_drain_deadline_only":
                    self.assertEqual(protocol.result_state == "drained", expected["drain_complete"])
                    actual["drain_complete"] = protocol.result_state == "drained"
        except ProtocolDenied as denied:
            disposition = DISPOSITIONS.get(denied.reason, "terminate_attempt")
            if boundary == "host_pre_bind" and denied.reason.startswith("snapshot-"):
                disposition = "withhold_bind_and_source"
            elif boundary == "host_pre_bind" and denied.reason.startswith("source-"):
                disposition = "withhold_bind_and_source"
            self.assertEqual(disposition, expected["disposition"], denied.reason)
            self.assertRegex(str(denied), r"^[a-z][a-z_-]+$")
            self.assertIsNone(denied.wire_reply)
            if expected.get("pre_body_read_and_allocation_denied"):
                self.assertTrue(denied.before_body)
            if protocol and expected["rejected_bytes_discarded"]:
                self.assertTrue(protocol.rejected_data_discarded)
            actual.update(disposition=disposition, diagnostic=str(denied), wire_rejection_bytes=denied.wire_reply,
                          pre_body_read_and_allocation_denied=denied.before_body,
                          rejected_bytes_discarded=protocol.rejected_data_discarded if protocol else True)
        else:
            self.assertEqual(expected["disposition"], "accept_at_named_boundary")
            actual["disposition"] = "accept_at_named_boundary"
        if protocol:
            for key, count in expected["side_effects"].items():
                self.assertEqual(protocol.effects[key] - starting[key], count, key)
        actual["side_effects"] = {key: protocol.effects[key] - starting[key] if protocol else 0
                                  for key in expected["side_effects"]}
        self.assertEqual(actual["side_effects"], expected["side_effects"])
        return actual
