"""In-process V2 transcript validation without product, process or transport access."""

from dataclasses import dataclass

from .runner_v2_source import SourceReceiver
from .runner_v2_wire import CHUNK, MAX_U64, PIN_KEYS, FrameDecoder, FrameKind, ProtocolDenied, require, sha


SOURCE_FRAMES = frozenset({FrameKind.BEGIN, FrameKind.ENTRY, FrameKind.DATA, FrameKind.END})
EFFECTS = ("accepted_starts", "admission_count", "accepted_ready_frames", "bind_frames", "completed_execution_records",
           "native_dispatch_count", "new_model_publications", "new_publications", "ordinary_sink_disclosures",
           "ordinary_sink_writes", "production_evidence_rows", "production_verdict_changes", "ready_frames",
           "source_frames", "start_frames_sent", "start_resends", "sync_frames")


def fixture_profile_enabled(is_fixture, is_hosted):
    require(is_fixture is True and is_hosted is False, "profile-disabled")


def verify_attachment(raw, pin):
    require(type(pin) is bytes and len(pin) == 32 and sha(raw) == pin, "attachment-pin")


def guest_cutoff(h0, h1, g0, earliest_live_expiry, attempt_deadline=MAX_U64):
    require(all(type(tick) is int and 0 <= tick <= MAX_U64
                for tick in (h0, h1, g0, earliest_live_expiry, attempt_deadline)), "start-clock")
    require(0 <= h1 - h0 <= 250_000_000 and max(h1, g0) <= MAX_U64 - 2_000_000_000, "start-clock")
    host_cutoff = min(h1 + 2_000_000_000, earliest_live_expiry, attempt_deadline)
    cutoff = min(g0 + 2_000_000_000, host_cutoff - (h1 - g0) - 10_000_000)
    require(host_cutoff > h1 and g0 < cutoff <= MAX_U64, "start-clock")
    return cutoff


def drain_deadline(terminal_origin, attempt_deadline, completion_upper):
    require(all(type(tick) is int and 0 <= tick <= MAX_U64
                for tick in (terminal_origin, attempt_deadline, completion_upper)), "drain-clock")
    require(terminal_origin <= MAX_U64 - 15_000_000_000
            and terminal_origin <= completion_upper < min(terminal_origin + 15_000_000_000, attempt_deadline),
            "drain-deadline")


@dataclass(frozen=True, slots=True)
class StartClock:
    host_ack: int
    earliest_live_expiry: int
    accepted_guest_tick: int
    attempt_deadline: int = MAX_U64
    same_boot_no_reset: bool = True
    correlation_proved: bool = True


@dataclass(frozen=True, slots=True)
class DrainObservation:
    terminal_origin: int
    attempt_deadline: int
    latest_completion: int
    workload_empty: bool
    writers_closed: bool
    graceful_shutdown: bool
    queue_intact: bool
    eof_and_drained: bool
    final_counters: bool
    same_peer: bool


class FixtureProtocol:
    def __init__(self, binding, pins, agent_digest, *, peer_attested, source_plan=None, mount=None,
                 required_artifacts=(), start_clock=None):
        require(peer_attested is True, "channel-peer")
        require(set(pins) == PIN_KEYS and len(agent_digest) == 32, "profile-shape")
        self.binding = binding
        self.pins = dict(pins)
        self.agent_digest = agent_digest
        self.plan = source_plan
        self.mount = mount
        self.artifacts = tuple(required_artifacts)
        require(len(self.artifacts) <= 16 and all(type(flag) is bool for flag in self.artifacts), "artifact-policy")
        self.clock = start_clock
        self._readers = {direction: FrameDecoder(direction, binding) for direction in ("host", "agent")}
        self._stage = "bind"
        self._counts = dict.fromkeys(EFFECTS, 0)
        self._source = None
        self._published = None
        self._source_digest = None
        self._h0 = self._g0 = self._cutoff = None
        self._synced_clock = None
        self._capture_closed = False
        self._streams = {}
        self._last_stream = -1
        self._last_chunk = 0
        self._result = None

    @property
    def effects(self):
        return dict(self._counts)

    @property
    def rejected_data_discarded(self):
        return (self._stage == "denied" and self._source is None and not self._streams and self._result is None
                and not any(reader.pending for reader in self._readers.values()))

    @property
    def result_state(self):
        if self._result is not None and self._result.status != 0:
            return "incomplete"
        if self._stage == "drained":
            return "drained"
        return "provisional" if self._stage == "result" else "none"

    @property
    def source_state(self):
        if self._stage == "denied":
            return "denied"
        return "ready" if self._published is not None and self._counts["ready_frames"] else "unready"

    def _discard(self):
        self._stage = "denied"
        self._source = self._result = self._published = None
        self._streams.clear()
        for reader in self._readers.values():
            reader.discard()

    def feed(self, direction, raw):
        try:
            require(self._stage != "denied" and direction in self._readers, "channel-closed")
            if raw:
                if direction == "host" and self._stage == "shutdown":
                    raise ProtocolDenied("start-trailing")
                if self._stage in ("result", "drained"):
                    raise ProtocolDenied("result-trailing")
            for frame in self._readers[direction].feed(raw):
                self._accept(frame)
                yield frame
            if self._readers[direction].pending:
                if self._stage == "shutdown" and direction == "host":
                    raise ProtocolDenied("start-trailing")
                if self._stage == "result":
                    raise ProtocolDenied("result-trailing")
        except ProtocolDenied as error:
            denial = error
            if self._stage == "shutdown" and direction == "host":
                denial = ProtocolDenied("start-trailing")
            elif self._stage == "result":
                denial = ProtocolDenied("result-trailing")
            self._discard()
            raise denial from None

    def _accept(self, frame):
        kind, body = frame.kind, frame.body
        if self._stage == "source" and kind in SOURCE_FRAMES - {FrameKind.BEGIN}:
            self._source_frame(kind, body)
        elif self._stage == "output" and kind in (FrameKind.STREAM, FrameKind.RESULT):
            require(self._capture_closed, "capture-writers")
            if kind == FrameKind.STREAM:
                self._stream(body)
            else:
                self._accept_result(body)
        else:
            self._transition(kind, body)

    def _transition(self, kind, body):
        match self._stage, kind:
            case "bind", FrameKind.BIND:
                require(all(body[key] == self.pins[key] for key in PIN_KEYS), "approved-manifest")
                require(self.plan is None or self.plan.manifest_digest == self.binding.manifest, "approved-manifest")
                self._source = SourceReceiver(body, self.plan)
                self._counts["bind_frames"] += 1
                self._stage = "hello"
            case "hello", FrameKind.HELLO:
                require(body == self.agent_digest, "agent-pin")
                self._stage = "begin"
            case "begin", FrameKind.BEGIN:
                self._source.begin(body)
                self._counts["source_frames"] += 1
                self._stage = "source"
            case "ready", FrameKind.READY:
                require(self.plan is not None and body == self._source_digest == self.plan.source_digest, "ready-pin")
                self._counts["ready_frames"] += 1
                self._counts["accepted_ready_frames"] += 1
                self._stage = "sync"
            case "sync", FrameKind.SYNC:
                self._h0, = body
                self._counts["sync_frames"] += 1
                self._stage = "ack"
            case "ack", FrameKind.SYNC_ACK:
                h0, g0 = body
                clock = self.clock
                require(h0 == self._h0 and clock is not None and clock.same_boot_no_reset is True
                        and clock.correlation_proved is True, "sync-ack")
                self._cutoff = guest_cutoff(h0, clock.host_ack, g0, clock.earliest_live_expiry, clock.attempt_deadline)
                self._g0, self._synced_clock = g0, clock
                self._stage = "start"
            case "start", FrameKind.START:
                require(body == (self._cutoff,), "start-cutoff")
                self._counts["start_frames_sent"] += 1
                self._stage = "shutdown"
            case "started", FrameKind.STARTED:
                require(body == (self._synced_clock.accepted_guest_tick,), "started-tick")
                self._stage = "output"
            case "shutdown", _:
                raise ProtocolDenied("start-trailing")
            case "result" | "drained", _:
                raise ProtocolDenied("result-trailing")
            case _:
                raise ProtocolDenied("protocol-order")

    def _source_frame(self, kind, body):
        match kind:
            case FrameKind.ENTRY:
                self._source.entry(body)
            case FrameKind.DATA:
                self._source.data(body)
            case FrameKind.END:
                self._published = self._source.end(body, self.mount)
                self._counts["new_model_publications"] += 1
                self._counts["new_publications"] += 1
                self._source_digest = body
                self._stage = "ready"
        self._counts["source_frames"] += 1

    def host_shutdown(self, *, graceful, input_drained, authorized):
        try:
            require(self._stage == "shutdown" and graceful is True and input_drained is True and authorized is True
                    and not self._readers["host"].pending
                    and self._g0 <= self._synced_clock.accepted_guest_tick < self._cutoff,
                    "start-shutdown")
            self._readers["host"].finish()
            self._counts["accepted_starts"] += 1
            self._stage = "started"
        except ProtocolDenied:
            self._discard()
            raise

    def capture_closed(self, *, exclusive):
        require(self._stage == "output", "protocol-order")
        self._capture_closed = exclusive is True

    def eof(self):
        reason = {"shutdown": "start-shutdown", "result": "result-finality"}.get(self._stage, "channel-eof")
        self._discard()
        raise ProtocolDenied(reason)

    def _stream(self, chunk):
        index = chunk.index
        require(self._last_stream <= index < 2 + len(self.artifacts), "stream-inventory")
        if index != self._last_stream:
            self._streams[index] = bytearray()
        else:
            require(self._last_chunk == CHUNK, "stream-chunk-size")
        content = self._streams[index]
        require(chunk.offset == len(content), "stream-offset")
        content.extend(chunk.content)
        self._last_stream = index
        self._last_chunk = len(chunk.content)

    def _accept_result(self, result):
        required = (True, True, *self.artifacts)
        require(len(result.records) == len(required), "result-inventory")
        for needed, record in zip(required, result.records, strict=True):
            data = self._streams.get(record.stream, b"")
            if record.present:
                require(record.length == len(data) and sha(data) == record.digest, "result-digest")
            else:
                require(not data, "result-absence")
                require(not needed, "result-required")
        self._result = result
        self._stage = "result"

    def drain(self, observation):
        try:
            require(self._stage == "result" and all(value is True for value in (
                observation.workload_empty, observation.writers_closed, observation.graceful_shutdown,
                observation.queue_intact, observation.eof_and_drained, observation.final_counters,
                observation.same_peer)), "result-finality")
            require(not self._readers["agent"].pending, "result-trailing")
            drain_deadline(observation.terminal_origin, observation.attempt_deadline, observation.latest_completion)
            self._readers["agent"].finish()
            self._stage = "drained"
        except ProtocolDenied:
            self._discard()
            raise

    def inspect_stream(self, stream, detector):
        """Run the fixture detector over the full exact stream, returning only its digest."""
        try:
            require(self._stage in ("result", "drained") and 0 <= stream < len(self._result.records),
                    "inspection-unavailable")
            data = bytes(self._streams.get(stream, b""))
            require(detector(data) is True, "inspection-withheld")
            return sha(data)
        except Exception:  # Detector details may contain material from the rejected stream.
            self._discard()
        raise ProtocolDenied("inspection-withheld")
