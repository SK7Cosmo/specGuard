"""The bounded, provider-neutral trace proposal wire format."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from hashlib import sha256
from typing import Literal, NamedTuple

from .domain import RevisionRef
from .specification import (
    CRITERION_ID,
    REQUIREMENT_ID,
    SECRET_PATTERNS,
    inspect_output_secrets,
)

SCHEMA = "specguard-trace-v1"
MAX_REQUEST_BYTES = 32 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024
MAX_SOURCE_INSPECTION_BYTES = 1024 * 1024
MAX_TEXT_BYTES = 4096
MAX_SELECTIONS = 8
MAX_PROPOSALS = 32
MAX_CHUNKS = 4096
REDACTED = "[REDACTED]"
_HOST = r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?"
_ENDPOINT = re.compile(
    rf"https://(?P<host>{_HOST})(?::(?P<port>[1-9][0-9]{{0,4}}))?"
    r"(?P<path>/[A-Za-z0-9._~/-]*)(?:\?[A-Za-z0-9._~=&+,-]+)?"
)
_ROW_FIELDS = {
    "target_id",
    "artifact_id",
    "path",
    "start_byte",
    "end_byte",
    "quote",
    "rationale",
    "uncertainty",
}


EXCHANGE_REJECTIONS = frozenset(
    {
        "response-limit",
        "invalid-response",
        "credential-unavailable",
        "unsafe-content",
        "endpoint-not-approved",
        "consent-expired",
        "consent-required",
        "stale-preview",
        "inspection-incomplete",
        "request-limit",
        "request-mismatch",
        "transport-failed",
    }
)


def digest(content: bytes) -> str:
    return sha256(content).hexdigest()


class Rejected(ValueError):
    """Carries only fixed diagnostic codes supplied by this module."""


class Selection(NamedTuple):
    artifact_id: str
    start_byte: int
    end_byte: int


@dataclass(frozen=True, slots=True)
class Excerpt:
    selection: Selection
    path: str = field(repr=False)
    text: str = field(repr=False)
    redacted: bool


@dataclass(frozen=True, slots=True)
class Prepared:
    payload: bytes = field(repr=False)
    target: RevisionRef = field(repr=False)
    excerpts: tuple[Excerpt, ...] = field(repr=False)
    redacted_classes: tuple[str, ...]


class TraceProposal(NamedTuple):
    """Untrusted reviewer input, separate from TraceLink and Evidence Vault records."""

    target_identity: tuple[str, str, str, int]
    artifact_id: str
    path: str
    start_byte: int
    end_byte: int
    quote: str
    rationale: str
    uncertainty: Literal["low", "medium", "high"]
    payload_digest: str
    endpoint_digest: str
    schema = SCHEMA
    provenance = "inferred"
    state = "awaiting-review"

    @property
    def target(self) -> RevisionRef:
        return RevisionRef(*self.target_identity)

    def __repr__(self):
        return "TraceProposal(untrusted text withheld)"


class ProposalRejection(NamedTuple):
    row: int
    code: str


def inspection(content) -> str | None:
    try:
        result = inspect_output_secrets(content)
    except Exception:  # noqa: BLE001 - The detector exception may contain source.
        result = None
    if result is True:
        return None
    if type(result) is str and result in SECRET_PATTERNS:
        return result
    raise Rejected("inspection-incomplete")


def require_clean(content):
    if inspection(content):
        raise Rejected("unsafe-content")


def validate_request_payload(payload):
    if len(payload) > MAX_REQUEST_BYTES:
        raise Rejected("request-limit")
    require_clean(payload)


def validate_endpoint(endpoint):
    # An exact configured destination is required. This parser establishes a
    # conservative URL representation, with no DNS or network implications.
    match = (
        _ENDPOINT.fullmatch(endpoint)
        if type(endpoint) is str and len(endpoint) <= 2048
        else None
    )
    if (
        match is None
        or len(match["host"]) > 253
        or (match["port"] and int(match["port"]) > 65535)
        or "//" in match["path"]
        or any(part in {".", ".."} for part in match["path"].split("/"))
    ):
        raise Rejected("endpoint-not-approved")
    if inspection(endpoint.encode("ascii")):
        raise Rejected("endpoint-not-approved")


def _encode_text(value, limit=MAX_TEXT_BYTES):
    if type(value) is not str or len(value) > limit:
        raise Rejected("invalid-text")
    try:
        raw = value.encode("utf-8")
    except UnicodeError:
        raise Rejected("invalid-text") from None
    if len(raw) > limit or any(
        char < " " and char not in "\t\r\n" or char == "\x7f" for char in value
    ):
        raise Rejected("invalid-text")
    return raw


def _target(baseline, target_id):
    for requirement in baseline.specification.requirements:
        if requirement.id == target_id:
            return baseline.requirement_ref(target_id), requirement.description
        for criterion in requirement.criteria:
            if criterion.id == target_id:
                return baseline.criterion_ref(target_id), criterion.expected
    raise Rejected("invalid-selection")


def _excerpt(selection, artifacts, snapshot, inspected, screen_source):
    artifact = artifacts.get(selection.artifact_id)
    if artifact is None:
        raise Rejected("invalid-selection")
    path = artifact.span.source.path
    start, end = selection.start_byte, selection.end_byte
    if not artifact.span.start_byte <= start < end <= artifact.span.end_byte:
        raise Rejected("invalid-selection")
    if end - start > MAX_TEXT_BYTES:
        raise Rejected("request-limit")
    require_clean(_encode_text(selection.artifact_id))
    require_clean(_encode_text(path))
    if path not in inspected:
        location = snapshot.location(path)
        if location != artifact.span.source:
            raise Rejected("invalid-selection")
        if sum(len(raw) for raw, _ in inspected.values()) + location.byte_length > (
            MAX_SOURCE_INSPECTION_BYTES
        ):
            raise Rejected("request-limit")
        raw = snapshot.read(path)
        if type(raw) is not bytes or len(raw) != location.byte_length:
            raise Rejected("invalid-selection")
        # Inspect the whole pinned object before slicing so that choosing a
        # partial secret cannot evade the covered-class check.
        if screen_source is not None:
            screen_source(raw)
        inspected[path] = (raw, inspection(raw))
    raw, covered = inspected[path]
    if artifact.span.source != snapshot.location(path) or end > len(raw):
        raise Rejected("invalid-selection")
    piece = raw[start:end]
    try:
        text = piece.decode("utf-8")
    except UnicodeError:
        raise Rejected("invalid-text") from None
    _encode_text(text)
    covered = covered or inspection(piece)
    return Excerpt(
        selection, path, REDACTED if covered else text, bool(covered)
    ), covered


def build_payload(baseline, analysis, target_id, selections, *, screen_source=None):
    if (
        type(target_id) is not str
        or len(target_id) > 12
        or not (
            REQUIREMENT_ID.fullmatch(target_id) or CRITERION_ID.fullmatch(target_id)
        )
        or type(selections) is not tuple
        or not 1 <= len(selections) <= MAX_SELECTIONS
        or any(
            type(item) is not Selection
            or type(item.artifact_id) is not str
            or len(item.artifact_id) > 256
            or type(item.start_byte) is not int
            or type(item.end_byte) is not int
            for item in selections
        )
        or len({item.artifact_id for item in selections}) != len(selections)
    ):
        raise Rejected("invalid-selection")
    target, target_text = _target(baseline, target_id)
    if screen_source is not None:
        screen_source(baseline.specification.original)
    redacted = inspection(_encode_text(target_text))
    classes = {redacted} if redacted else set()
    selected_ids = {item.artifact_id for item in selections}
    artifacts = {}
    for artifact in analysis.artifacts:
        if artifact.id in selected_ids:
            if artifact.id in artifacts:
                raise Rejected("invalid-selection")
            artifacts[artifact.id] = artifact
    inspected, excerpts, rows = {}, [], []
    # Sort selections to make logically identical requests byte-identical.
    for selection in sorted(selections):
        excerpt, covered = _excerpt(
            selection, artifacts, baseline.snapshot, inspected, screen_source
        )
        excerpts.append(excerpt)
        if covered:
            classes.add(covered)
        rows.append(
            {
                "artifact_id": selection.artifact_id,
                "path": excerpt.path,
                "start_byte": selection.start_byte,
                "end_byte": selection.end_byte,
                "text": excerpt.text,
            }
        )
    payload = json.dumps(
        {
            "schema": SCHEMA,
            "target": {"id": target_id, "text": REDACTED if redacted else target_text},
            "excerpts": rows,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    validate_request_payload(payload)
    return Prepared(payload, target, tuple(excerpts), tuple(sorted(classes)))


def _stream(chunks):
    # A transport iterator may fail lazily, and even its exception type and
    # message are untrusted at this boundary.
    try:
        yield from chunks
    except TimeoutError:
        raise Rejected("provider-timeout") from None
    except Exception:  # noqa: BLE001 - Never surface transport exceptions.
        raise Rejected("transport-failed") from None


def response_body(chunks, limit):
    result = bytearray()
    for index, chunk in enumerate(_stream(chunks)):
        if index >= MAX_CHUNKS:
            raise Rejected("response-limit")
        if type(chunk) is not bytes or not chunk:
            raise Rejected("invalid-response")
        if len(chunk) > limit - len(result):
            raise Rejected("response-limit")
        result.extend(chunk)
    return bytes(result)


def _unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def _non_json_constant(_value):
    raise ValueError


def decode_json(body):
    try:
        return json.loads(
            body.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_non_json_constant,
        )
    except (ValueError, RecursionError):
        raise Rejected("invalid-response") from None


def decode_proposal_rows(body, schema, fields):
    data = decode_json(body)
    if (
        type(data) is not dict
        or data.keys() != {"schema", "proposals"}
        or data["schema"] != schema
        or type(data["proposals"]) is not list
    ):
        raise Rejected("invalid-response")
    rows = data["proposals"]
    if len(rows) > MAX_PROPOSALS:
        raise Rejected("response-limit")
    for row in rows:
        if (
            type(row) is not dict
            or row.keys() != fields
            or any(
                type(value) is not (int if key in {"start_byte", "end_byte"} else str)
                for key, value in row.items()
            )
            or row["uncertainty"] not in {"low", "medium", "high"}
        ):
            raise Rejected("invalid-response")
    return rows


def _proposal(row, prepared, targets, excerpts, payload_digest, endpoint_digest):
    target_id = row["target_id"]
    if target_id != prepared.target.object_id:
        raise Rejected(
            "unrequested-target" if target_id in targets else "unknown-target"
        )
    excerpt = excerpts.get(row["artifact_id"])
    if excerpt is None or excerpt.path != row["path"]:
        raise Rejected("unknown-artifact")
    start, end = row["start_byte"], row["end_byte"]
    selection = excerpt.selection
    if not selection.start_byte <= start < end <= selection.end_byte:
        raise Rejected("invalid-span")
    quote = _encode_text(row["quote"])
    if (
        excerpt.redacted
        or quote
        != excerpt.text.encode("utf-8")[
            start - selection.start_byte : end - selection.start_byte
        ]
    ):
        raise Rejected("invalid-quote")
    require_clean(quote)
    rationale = _encode_text(row["rationale"], 1024)
    if not rationale.strip():
        raise Rejected("invalid-text")
    require_clean(rationale)
    target = prepared.target
    return TraceProposal(
        (target.audit_id, target.baseline_id, target.object_id, target.revision),
        selection.artifact_id,
        excerpt.path,
        start,
        end,
        row["quote"],
        row["rationale"],
        row["uncertainty"],
        payload_digest,
        endpoint_digest,
    )


def normalize_response(body, prepared, targets, payload_digest, endpoint_digest):
    return normalize_rows(
        decode_proposal_rows(body, SCHEMA, _ROW_FIELDS),
        prepared,
        targets,
        payload_digest,
        endpoint_digest,
    )


def normalize_rows(
    rows, prepared, targets, payload_digest, endpoint_digest, *, resolve=None
):
    excerpts = {excerpt.selection.artifact_id: excerpt for excerpt in prepared.excerpts}
    grouped, rejections = {}, []
    for index, row in enumerate(rows, start=1):
        try:
            proposal = _proposal(
                resolve(row) if resolve is not None else row,
                prepared,
                targets,
                excerpts,
                payload_digest,
                endpoint_digest,
            )
        except Rejected as error:
            if str(error) == "inspection-incomplete":
                raise
            rejections.append(ProposalRejection(index, str(error)))
            continue
        grouped.setdefault(proposal.artifact_id, []).append((index, proposal))
    accepted = []
    for group in grouped.values():
        first = group[0][1]
        if any(candidate != first for _, candidate in group):
            rejections.extend(
                ProposalRejection(i, "conflicting-proposal") for i, _ in group
            )
        else:
            accepted.append(first)
            rejections.extend(
                ProposalRejection(i, "duplicate-proposal") for i, _ in group[1:]
            )
    return tuple(accepted), tuple(sorted(rejections))
