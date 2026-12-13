"""Bounded Runner V2 wire format for the inert, in-process fixture path."""

import hashlib
import json
import re
import struct
from dataclasses import dataclass, field
from enum import IntEnum


HEADER = struct.Struct(">4sBBHII16s32s32s")
CHUNK = 65_536
MAX_ENTRIES = 20_000
MAX_BLOB = 16 * 1024**2
MAX_SOURCE = 512 * 1024**2
MAX_STREAM = 10 * 1024**2
MAX_U32 = 2**32 - 1
MAX_U64 = 2**64 - 1
BEGIN = struct.Struct(">IQ")
ENTRY_PREFIX = struct.Struct(">IH")
ENTRY_SIZE = struct.Struct(">Q32s")
DATA = struct.Struct(">IQ")
STREAM = struct.Struct(">HQ")
RESULT = struct.Struct(">BBH")
RECORD = struct.Struct(">HBQ32s")
OID_SIZES = {"sha1": 20, "sha256": 32}
PIN_KEYS = frozenset({"contract", "profile", "policy", "proof", "baseline", "invocation"})
MANIFEST_KEYS = PIN_KEYS | {"source", "gitFormat", "commit", "tree"}


class ProtocolDenied(ValueError):
    """Only fixed reasons cross the fixture diagnostic boundary."""

    wire_reply = None

    def __init__(self, reason, *, before_body=False):
        self.reason = reason
        self.before_body = before_body
        super().__init__(reason)


def require(condition, reason):
    if not condition:
        raise ProtocolDenied(reason)


def sha(raw):
    return hashlib.sha256(raw).digest()


def is_hex(value, width):
    return type(value) is str and len(value) == width and re.fullmatch(r"[0-9a-f]+", value) is not None


def canonical(value):
    # V2 manifest members are ASCII strings with a closed set of ASCII keys.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def decode_manifest(raw):
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError, RecursionError):
        raise ProtocolDenied("manifest-syntax") from None
    require(type(value) is dict and value.keys() == MANIFEST_KEYS, "manifest-schema")
    require(all(type(item) is str for item in value.values()), "manifest-schema")
    require(value["gitFormat"] in OID_SIZES, "manifest-git-format")
    require(all(is_hex(value[key], 64) for key in PIN_KEYS | {"source"}), "manifest-digest")
    width = 2 * OID_SIZES[value["gitFormat"]]
    require(all(is_hex(value[key], width) and value[key] != "0" * width for key in ("tree", "commit")),
            "manifest-oid")
    # This also rejects duplicate keys, escaped ASCII, BOMs and noncanonical whitespace/order.
    require(canonical(value) == raw, "manifest-canonical")
    return value


class FrameKind(IntEnum):
    BIND = 1
    HELLO = 2
    BEGIN = 3
    ENTRY = 4
    DATA = 5
    END = 6
    READY = 7
    SYNC = 8
    SYNC_ACK = 9
    START = 10
    STARTED = 11
    STREAM = 12
    RESULT = 13


HOST_KINDS = frozenset({FrameKind.BIND, FrameKind.BEGIN, FrameKind.ENTRY, FrameKind.DATA,
                        FrameKind.END, FrameKind.SYNC, FrameKind.START})
BODY_LIMITS = {
    FrameKind.BIND: (1, 4096), FrameKind.HELLO: (32, 32), FrameKind.BEGIN: (12, 12),
    FrameKind.ENTRY: (69, 1104), FrameKind.DATA: (13, 12 + CHUNK), FrameKind.END: (32, 32),
    FrameKind.READY: (32, 32), FrameKind.SYNC: (8, 8), FrameKind.SYNC_ACK: (16, 16),
    FrameKind.START: (8, 8), FrameKind.STARTED: (8, 8), FrameKind.STREAM: (11, 10 + CHUNK),
    FrameKind.RESULT: (RESULT.size + 2 * RECORD.size, RESULT.size + 18 * RECORD.size),
}
DIGEST_NAMES = {FrameKind.HELLO: "agent_sha256", FrameKind.END: "ordered_entry_sha256",
                FrameKind.READY: "source_sha256"}
TIME_NAMES = {FrameKind.SYNC: ("h0_ns",), FrameKind.SYNC_ACK: ("echo_h0_ns", "g0_ns"),
              FrameKind.START: ("exclusive_cutoff_ns",), FrameKind.STARTED: ("linearized_guest_tick_ns",)}
CAPACITY = {"host_frames": 60_000, "agent_frames": 512, "host_noncontent_bytes": 32 * 1024**2,
            "agent_noncontent_bytes": 128 * 1024, "source_content_bytes": MAX_SOURCE,
            "stream_content_bytes": MAX_STREAM}


@dataclass(frozen=True, slots=True)
class Binding:
    attempt: bytes
    nonce: bytes = field(repr=False)
    manifest: bytes

    def __post_init__(self):
        require(len(self.attempt) == 16 and any(self.attempt) and len(self.nonce) == len(self.manifest) == 32,
                "binding-shape")

    @classmethod
    def from_hex(cls, attempt, nonce, manifest):
        require(is_hex(attempt, 32) and is_hex(nonce, 64) and is_hex(manifest, 64), "binding-shape")
        return cls(bytes.fromhex(attempt), bytes.fromhex(nonce), bytes.fromhex(manifest))


def path_components(path):
    parts = path.split(b"/")
    require(1 <= len(path) <= 1024 and len(parts) <= 32 and all(
        re.fullmatch(rb"[A-Za-z0-9_.-]{1,128}", part) and part.lower() not in {b".", b"..", b".git"}
        for part in parts), "source-path")
    return parts


@dataclass(frozen=True, slots=True)
class Entry:
    ordinal: int
    path: bytes
    mode: int
    oid: bytes
    length: int
    digest: bytes

    def encode(self):
        return (ENTRY_PREFIX.pack(self.ordinal, len(self.path)) + self.path + bytes((self.mode, len(self.oid)))
                + self.oid + ENTRY_SIZE.pack(self.length, self.digest))

    @classmethod
    def decode(cls, raw):
        ordinal, path_len = ENTRY_PREFIX.unpack_from(raw)
        path_end = ENTRY_PREFIX.size + path_len
        require(path_end + 2 <= len(raw), "entry-layout")
        path = raw[ENTRY_PREFIX.size:path_end]
        path_components(path)
        mode, oid_len = raw[path_end:path_end + 2]
        oid_end = path_end + 2 + oid_len
        require(mode in (0, 1) and oid_len in OID_SIZES.values() and oid_end + ENTRY_SIZE.size == len(raw),
                "entry-layout")
        oid = raw[path_end + 2:oid_end]
        size, digest = ENTRY_SIZE.unpack_from(raw, oid_end)
        require(any(oid) and size <= MAX_BLOB, "entry-identity-or-size")
        return cls(ordinal, path, mode, oid, size, digest)


@dataclass(frozen=True, slots=True)
class Chunk:
    index: int
    offset: int
    content: bytes = field(repr=False)


@dataclass(frozen=True, slots=True)
class StreamRecord:
    stream: int
    present: bool
    length: int
    digest: bytes


@dataclass(frozen=True, slots=True)
class Result:
    status: int
    detail: int
    records: tuple[StreamRecord, ...]

    @classmethod
    def decode(cls, raw):
        status, detail, count = RESULT.unpack_from(raw)
        require(status <= 3 and (status == 0 or (1 <= detail <= 64 if status == 1 else detail == 0)),
                "result-status")
        require(2 <= count <= 18 and len(raw) == RESULT.size + count * RECORD.size, "result-layout")
        records = []
        for expected, (stream, present, length, digest) in enumerate(RECORD.iter_unpack(raw[RESULT.size:])):
            require(stream == expected and present in (0, 1), "result-record")
            require(present or (expected >= 2 and length == 0 and digest == bytes(32)), "result-absence")
            records.append(StreamRecord(stream, bool(present), length, digest))
        return cls(status, detail, tuple(records))

    def encode(self):
        return RESULT.pack(self.status, self.detail, len(self.records)) + b"".join(
            RECORD.pack(row.stream, row.present, row.length, row.digest) for row in self.records)


def decode_body(kind, raw):
    if kind == FrameKind.BIND:
        return decode_manifest(raw)
    if kind in DIGEST_NAMES:
        return raw
    if kind == FrameKind.BEGIN:
        count, size = BEGIN.unpack(raw)
        require(1 <= count <= MAX_ENTRIES and size <= MAX_SOURCE, "source-declaration")
        return count, size
    if kind == FrameKind.ENTRY:
        return Entry.decode(raw)
    if kind in (FrameKind.DATA, FrameKind.STREAM):
        layout = DATA if kind == FrameKind.DATA else STREAM
        return Chunk(*layout.unpack_from(raw), raw[layout.size:])
    if kind == FrameKind.RESULT:
        return Result.decode(raw)
    return struct.unpack(">" + "Q" * len(TIME_NAMES[kind]), raw)


def encode_body(kind, value):
    if kind == FrameKind.BIND:
        return canonical(value)
    if kind in DIGEST_NAMES:
        return value
    if kind == FrameKind.BEGIN:
        return BEGIN.pack(*value)
    if kind in (FrameKind.ENTRY, FrameKind.RESULT):
        return value.encode()
    if kind in (FrameKind.DATA, FrameKind.STREAM):
        layout = DATA if kind == FrameKind.DATA else STREAM
        return layout.pack(value.index, value.offset) + value.content
    return struct.pack(">" + "Q" * len(TIME_NAMES[kind]), *value)


@dataclass(frozen=True, slots=True)
class Frame:
    kind: FrameKind
    sequence: int
    binding: Binding
    body: object = field(repr=False)

    @property
    def direction(self):
        return "host" if self.kind in HOST_KINDS else "agent"

    def encode(self):
        body = encode_body(self.kind, self.body)
        low, high = BODY_LIMITS[self.kind]
        require(low <= len(body) <= high and 0 <= self.sequence <= MAX_U32, "frame-shape")
        decode_body(self.kind, body)
        require(self.kind != FrameKind.BIND or sha(body) == self.binding.manifest, "manifest-binding")
        return HEADER.pack(b"SGRP", 2, self.kind, 0, len(body), self.sequence, self.binding.attempt,
                           self.binding.nonce, self.binding.manifest) + body

    @property
    def fields(self):
        """Project parsed fields without displaying source or output bytes."""
        body = self.body
        if self.kind == FrameKind.BIND:
            return dict(body)
        if self.kind in DIGEST_NAMES:
            return {DIGEST_NAMES[self.kind]: body.hex()}
        if self.kind == FrameKind.BEGIN:
            return {"entry_count": body[0], "content_bytes": body[1]}
        if self.kind == FrameKind.ENTRY:
            return {"ordinal": body.ordinal, "path_hex": body.path.hex(), "mode": body.mode,
                    "oid": body.oid.hex(), "content_length": body.length, "content_sha256": body.digest.hex()}
        if self.kind in (FrameKind.DATA, FrameKind.STREAM):
            name = "ordinal" if self.kind == FrameKind.DATA else "stream"
            return {name: body.index, "offset": body.offset, "content_bytes_sha256": sha(body.content).hex()}
        if self.kind == FrameKind.RESULT:
            return {"status": body.status, "detail": body.detail, "records": [
                {"stream": row.stream, "present": row.present, "length": row.length, "digest": row.digest.hex()}
                for row in body.records]}
        return dict(zip(TIME_NAMES[self.kind], body, strict=True))


def advance_capacity(counter, used, increment):
    require(0 <= used <= CAPACITY[counter] and 0 <= increment <= CAPACITY[counter] - used, "capacity")
    return used + increment


def frame_capacity(kind, size):
    direction = "host" if kind in HOST_KINDS else "agent"
    overhead = {FrameKind.DATA: DATA.size, FrameKind.STREAM: STREAM.size}
    charges = {f"{direction}_frames": 1, f"{direction}_noncontent_bytes": HEADER.size + overhead.get(kind, size)}
    if kind in overhead:
        counter = "source_content_bytes" if kind == FrameKind.DATA else "stream_content_bytes"
        charges[counter] = size - overhead[kind]
    return charges


class FrameDecoder:
    """Parse arbitrary fragments without copying a body before its header passes."""

    def __init__(self, direction, binding, *, next_sequence=0):
        require(direction in ("host", "agent"), "channel-direction")
        self.direction = direction
        self.binding = binding
        self.sequence = next_sequence
        self.counters = dict.fromkeys(CAPACITY, 0)
        self._buffer = bytearray()
        self._body_header = None
        self._closed = False

    @property
    def pending(self):
        return bool(self._buffer or self._body_header)

    def _header(self):
        magic, version, kind, flags, size, sequence, attempt, nonce, manifest = HEADER.unpack(self._buffer)
        require(magic == b"SGRP" and version == 2 and flags == 0, "frame-preamble")
        try:
            kind = FrameKind(kind)
        except ValueError:
            raise ProtocolDenied("frame-kind") from None
        low, high = BODY_LIMITS[kind]
        if size > high:
            raise ProtocolDenied("frame-body-limit", before_body=True)
        require(size >= low, "frame-body-length")
        require((kind in HOST_KINDS) == (self.direction == "host"), "frame-direction")
        require(sequence == self.sequence, "frame-sequence")
        require((attempt, nonce) == (self.binding.attempt, self.binding.nonce), "frame-identity")
        require(kind == FrameKind.BIND or manifest == self.binding.manifest, "frame-identity")
        charges = frame_capacity(kind, size)
        self.counters.update({key: advance_capacity(key, self.counters[key], increment)
                              for key, increment in charges.items()})
        return kind, size, manifest

    def feed(self, raw):
        require(not self._closed, "channel-closed")
        remaining = memoryview(raw)
        try:
            while remaining:
                target = HEADER.size if self._body_header is None else self._body_header[1]
                size = min(target - len(self._buffer), len(remaining))
                self._buffer.extend(remaining[:size])
                remaining = remaining[size:]
                if len(self._buffer) != target:
                    continue
                if self._body_header is None:
                    self._body_header = self._header()
                    self._buffer.clear()
                    continue
                kind, _, manifest = self._body_header
                body = bytes(self._buffer)
                self._body_header = None
                self._buffer.clear()
                if kind == FrameKind.BIND:
                    require(sha(body) == manifest, "manifest-binding")
                    require(manifest == self.binding.manifest, "approved-manifest")
                frame = Frame(kind, self.sequence, self.binding, decode_body(kind, body))
                self.sequence += 1
                yield frame
        except ProtocolDenied:
            self.discard()
            raise

    def finish(self):
        require(not self.pending, "partial-frame")
        self.discard()

    def discard(self):
        self._closed = True
        self._body_header = None
        self._buffer.clear()
