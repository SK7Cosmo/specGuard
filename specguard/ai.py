"""Process-local consent and shared request and response validation."""

from __future__ import annotations

import math
import re
import time
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from threading import Lock
from typing import NamedTuple, Protocol
from uuid import uuid4

from .ai_payload import (
    MAX_RESPONSE_BYTES,
    Prepared,
    ProposalRejection,
    Rejected,
    TraceProposal,
    build_payload,
    digest,
    normalize_response,
    require_clean,
    response_body,
    validate_endpoint,
    validate_request_payload,
)
from .baseline import StagedBaseline
from .specification import SECRET_POLICY_VERSION
from .static_analysis import analysis_matches_baseline

POLICY_VERSION = "sg-05g-controlled-v1"
MAX_OPERATIONS = 128
_LOCAL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")


class AIConfig(NamedTuple):
    enabled: bool = False
    endpoint: str | None = None

    def __repr__(self):
        return "AIConfig(endpoint withheld)"


_DISABLED = AIConfig()


class Preview(NamedTuple):
    id: str
    audit_id: str
    baseline_id: str
    endpoint: str
    payload: bytes
    payload_digest: str
    redacted_classes: tuple[str, ...]
    policy_version: str
    secret_policy_version: str

    def __repr__(self):
        return "Preview(payload and endpoint withheld)"


class Approval(NamedTuple):
    preview_id: str
    payload_digest: str
    endpoint_digest: str
    actor: str
    expires_at: float | None

    def __repr__(self):
        return "Approval(binding and actor withheld)"


class TransportPolicy(NamedTuple):
    allowed_endpoint: str
    verify_tls: bool = True
    trust_env: bool = False
    follow_redirects: bool = False
    connect_timeout: int = 3
    read_timeout: int = 20
    write_timeout: int = 5
    pool_timeout: int = 2
    max_response_bytes: int = MAX_RESPONSE_BYTES

    def __repr__(self):
        return "TransportPolicy(endpoint withheld)"


class ProviderRequest(NamedTuple):
    endpoint: str
    payload: bytes
    policy: TransportPolicy
    method: str = "POST"
    content_type: str = "application/json"

    def __repr__(self):
        return "ProviderRequest(payload and endpoint withheld)"


class ProviderReply(NamedTuple):
    status: int
    chunks: Iterable[bytes]
    close: Callable[[], None] | None = None

    def __repr__(self):
        return "ProviderReply(body withheld)"


class ControlledTransport(Protocol):
    def start(
        self, request: ProviderRequest, authorize: Callable[[], None]
    ) -> Callable[[], ProviderReply]:
        """Capture the dispatch under the consent lock.

        This is the linearization point. The double must capture the exact
        immutable request synchronously and return a response receiver without
        waiting or calling back into consent state. The receiver only produces
        the response to that capture. Call authorize immediately before
        capture, synchronously on the same thread and within start only.
        """
        ...


class ProviderWire(Protocol):
    endpoint: str
    policy_version: str

    def screen_source(self, content: bytes) -> None: ...

    def request_body(self, context: bytes) -> bytes: ...

    def normalize_reply(self, body, preview, prepared, targets, approval): ...


class SendDenied(Exception):
    """Signals that consent was lost while preparing a controlled request."""


class Result(NamedTuple):
    code: str
    proposals: tuple[TraceProposal, ...] = ()
    rejections: tuple[ProposalRejection, ...] = ()


class Activity(NamedTuple):
    code: str
    baseline_id: str | None
    payload_digest: str | None
    endpoint_digest: str | None
    redacted_classes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _Operation:
    binding: tuple
    result: Result | None = None


def _valid_local_id(value):
    return (
        type(value) is str
        and len(value) <= 128
        and _LOCAL_ID.fullmatch(value) is not None
    )


class ControlledAI:
    """A staged audit component with an explicitly injected synthetic transport."""

    def __init__(
        self,
        baseline,
        analysis,
        *,
        config=_DISABLED,
        transport: ControlledTransport | None = None,
        wire: ProviderWire | None = None,
        clock=time.monotonic,
    ):
        self._lock = Lock()
        self._clock = clock
        self._transport = transport
        self._wire = wire
        self._history = deque(maxlen=MAX_OPERATIONS * 4)
        self._operations = {}
        self._preview: Preview | None = None
        self._prepared: Prepared | None = None
        self._approval: Approval | None = None
        self.set_context(baseline, analysis)
        self.configure(config)

    def _event(self, code, preview=None):
        self._history.append(
            Activity(
                code,
                preview.baseline_id if preview else None,
                preview.payload_digest if preview else None,
                digest(preview.endpoint.encode("ascii")) if preview else None,
                preview.redacted_classes if preview else (),
            )
        )
        return Result(code)

    def history(self) -> tuple[Activity, ...]:
        """Sanitized process history. Provider text and bodies have no history projection."""
        with self._lock:
            return tuple(self._history)

    def _invalidate(self):
        self._preview = self._prepared = self._approval = None

    def set_context(self, baseline, analysis):
        with self._lock:
            self._invalidate()
            self._context_generation = object()
            self._baseline = self._analysis = None
            if not isinstance(
                baseline, StagedBaseline
            ) or not analysis_matches_baseline(analysis, baseline):
                return self._event("invalid-audit-context")
            self._baseline, self._analysis = baseline, analysis
            return Result("context-set")

    def configure(self, config):
        with self._lock:
            self._invalidate()
            self._endpoint = None
            if type(config) is not AIConfig or type(config.enabled) is not bool:
                self._config_code = "invalid-config"
            elif not config.enabled:
                self._config_code = "ai-disabled"
            else:
                try:
                    validate_endpoint(config.endpoint)
                    if self._wire and config.endpoint != self._wire.endpoint:
                        raise Rejected("endpoint-not-approved")
                except Rejected as error:
                    self._config_code = str(error)
                else:
                    self._endpoint = config.endpoint
                    self._config_code = "ready"
            return self._event(self._config_code)

    @property
    def _policy_version(self):
        if self._wire:
            return f"{POLICY_VERSION}/{self._wire.policy_version}"
        return POLICY_VERSION

    def preview(self, target_id, selections) -> Preview | Result:
        with self._lock:
            if self._endpoint is None:
                return self._event(self._config_code)
            if self._baseline is None:
                return self._event("invalid-audit-context")
            try:
                prepared = build_payload(
                    self._baseline,
                    self._analysis,
                    target_id,
                    selections,
                    screen_source=self._wire.screen_source if self._wire else None,
                )
                payload = prepared.payload
                if self._wire:
                    payload = self._wire.request_body(payload)
                    validate_request_payload(payload)
            except Rejected as error:
                self._invalidate()
                return self._event(str(error))
            except (KeyError, TypeError, UnicodeError, ValueError):
                self._invalidate()
                return self._event("invalid-request")
            if (
                self._preview
                and self._prepared == prepared
                and self._preview.payload == payload
                and self._preview.policy_version == self._policy_version
            ):
                return self._preview
            self._invalidate()
            self._preview = Preview(
                uuid4().hex,
                self._baseline.audit_id,
                self._baseline.id,
                self._endpoint,
                payload,
                digest(payload),
                prepared.redacted_classes,
                self._policy_version,
                SECRET_POLICY_VERSION,
            )
            self._prepared = prepared
            self._event("preview-built", self._preview)
            return self._preview

    def _current(self, preview):
        if self._endpoint is None:
            return self._config_code
        if (
            type(preview) is not Preview
            or preview is not self._preview
            or self._baseline is None
            or preview.audit_id != self._baseline.audit_id
            or preview.baseline_id != self._baseline.id
            or preview.endpoint != self._endpoint
            or preview.policy_version != self._policy_version
            or preview.secret_policy_version != SECRET_POLICY_VERSION
            or not analysis_matches_baseline(self._analysis, self._baseline)
        ):
            return "stale-preview"
        return None

    def approve(self, preview, *, actor, expires_at=None) -> Approval | Result:
        with self._lock:
            if error := self._current(preview):
                return self._event(error)
            if not _valid_local_id(actor):
                return self._event("invalid-approver")
            if expires_at is not None and (
                type(expires_at) not in {float, int}
                or not -math.inf < expires_at < math.inf
                or expires_at <= self._clock()
            ):
                return self._event("invalid-expiry")
            try:
                require_clean(actor.encode("ascii"))
            except Rejected as error:
                return self._event(str(error))
            self._approval = Approval(
                preview.id,
                digest(preview.payload),
                digest(preview.endpoint.encode("ascii")),
                actor,
                expires_at,
            )
            self._event("consent-approved", preview)
            return self._approval

    def decline(self, preview) -> Result:
        with self._lock:
            if error := self._current(preview):
                return self._event(error)
            self._approval = None
            return self._event("consent-declined", preview)

    def revoke(self, approval) -> Result:
        with self._lock:
            if self._approval is None or approval is not self._approval:
                return self._event("consent-required")
            self._approval = None
            return self._event("consent-revoked", self._preview)

    def _authorization_error(self, preview, approval):
        if error := self._current(preview):
            return error
        if self._approval is None or approval is not self._approval:
            return "consent-required"
        if approval.expires_at is not None and self._clock() >= approval.expires_at:
            return "consent-expired"
        if (
            approval.preview_id != preview.id
            or approval.payload_digest != preview.payload_digest
            or approval.payload_digest != digest(preview.payload)
            or approval.endpoint_digest != digest(preview.endpoint.encode("ascii"))
        ):
            return "stale-preview"
        return None

    def authorized_request(self, preview, approval):
        """Rebuild the exact transport input from the applicable local consent."""
        with self._lock:
            if error := self._authorization_error(preview, approval):
                return Result(error)
            try:
                validate_endpoint(preview.endpoint)
                validate_request_payload(preview.payload)
            except Rejected as error:
                self._invalidate()
                return Result(str(error))
            if error := self._authorization_error(preview, approval):
                return Result(error)
            return ProviderRequest(
                preview.endpoint, preview.payload, TransportPolicy(preview.endpoint)
            )

    def parse_authorized_reply(self, preview, approval, reply):
        with self._lock:
            if error := self._authorization_error(preview, approval):
                return Result(error)
            return self._parse_reply(
                reply,
                TransportPolicy(preview.endpoint),
                self._prepared,
                approval,
                self._baseline._requirement_ids | self._baseline._criterion_ids,
            )

    def dispatch(self, preview, approval, operation_id) -> Result:
        with self._lock:
            if error := self._authorization_error(preview, approval):
                return self._event(error)
            if self._transport is None:
                return self._event("transport-gated", preview)
            if not _valid_local_id(operation_id):
                return self._event("invalid-operation", preview)
            binding = (
                self._context_generation,
                preview.baseline_id,
                preview.policy_version,
                preview.secret_policy_version,
                approval.payload_digest,
                approval.endpoint_digest,
            )
            key = (preview.audit_id, operation_id)
            previous = self._operations.get(key)
            if previous is not None:
                if previous.binding != binding:
                    return self._event("operation-conflict", preview)
                return previous.result or Result("in-progress")
            if len(self._operations) >= MAX_OPERATIONS:
                return self._event("operation-limit", preview)
            try:
                require_clean(operation_id.encode("ascii"))
                validate_endpoint(preview.endpoint)
                validate_request_payload(preview.payload)
            except Rejected as error:
                self._invalidate()
                return self._event(str(error), preview)
            # Recheck expiry after inspection. Other state cannot change while
            # the lock is held through the exact immutable capture.
            if error := self._authorization_error(preview, approval):
                return self._event(error)
            policy = TransportPolicy(preview.endpoint)
            request = ProviderRequest(preview.endpoint, preview.payload, policy)
            prepared = self._prepared
            targets = self._baseline._requirement_ids | self._baseline._criterion_ids
            self._operations[key] = _Operation(binding)
            send_error = None

            def authorize():
                nonlocal send_error
                send_error = self._authorization_error(preview, approval)
                if send_error:
                    raise SendDenied

            try:
                receive = self._transport.start(request, authorize)
            except SendDenied:
                return self._finish(
                    key, binding, preview, Result(send_error or "transport-failed")
                )
            except TimeoutError:
                return self._finish(key, binding, preview, Result("provider-timeout"))
            except Exception:  # noqa: BLE001 - Transport failures may include private data.
                return self._finish(key, binding, preview, Result("transport-failed"))
        result = self._receive(receive, policy, prepared, approval, targets)
        with self._lock:
            if self._authorization_error(preview, approval):
                result = Result("authorization-changed")
            return self._finish(key, binding, preview, result)

    def _finish(self, key, binding, preview, result):
        self._operations[key] = _Operation(binding, result)
        self._event(result.code, preview)
        return result

    def _receive(self, receive, policy, prepared, approval, targets):
        try:
            reply = receive()
        except TimeoutError:
            return Result("provider-timeout")
        except Exception:  # noqa: BLE001 - Never surface provider data or transport errors.
            return Result("transport-failed")
        if type(reply) is not ProviderReply:
            return Result("invalid-response")
        try:
            result = self._parse_reply(reply, policy, prepared, approval, targets)
        except Exception:  # noqa: BLE001 - Unexpected failures must leave no proposals.
            result = Result("transport-failed")
        try:
            if reply.close is not None:
                reply.close()
        except Exception:  # noqa: BLE001 - A stream cleanup error may carry private data.
            return Result("transport-failed")
        return result

    def _parse_reply(self, reply, policy, prepared, approval, targets):
        try:
            if type(reply.status) is not int:
                return Result("invalid-response")
            if 300 <= reply.status < 400:
                return Result("provider-redirect")
            if not 200 <= reply.status < 300:
                return Result("provider-status")
            body = response_body(reply.chunks, policy.max_response_bytes)
            proposals, rejections = (
                self._wire.normalize_reply(
                    body, self._preview, prepared, targets, approval
                )
                if self._wire
                else normalize_response(
                    body,
                    prepared,
                    targets,
                    approval.payload_digest,
                    approval.endpoint_digest,
                )
            )
            return Result(
                "complete" if proposals else "no-valid-proposals", proposals, rejections
            )
        except Rejected as error:
            return Result(str(error))
