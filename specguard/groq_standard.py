"""Verified HTTPS for the fixed Groq origin and explicitly authorized fixture."""

import logging
import ssl
from contextvars import ContextVar

import certifi
import httpx

from .groq import GroqExchange

# An activation grant supplies (commit, specification SHA-256, preview SHA-256).
_APPROVED_QUALIFICATION = None
_provider_exchange = ContextVar("groq_provider_exchange", default=False)


def approved_qualification():
    if _APPROVED_QUALIFICATION is None:
        raise ValueError("Live Groq is not authorized")
    return _APPROVED_QUALIFICATION


def _safe_dependency_log(_record):
    return not _provider_exchange.get()


class _StandardTransport(httpx.AsyncHTTPTransport):
    def __init__(self, handoff):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_verify_locations(certifi.where())
        super().__init__(
            verify=context,
            trust_env=False,
            http1=True,
            http2=False,
            retries=0,
            limits=httpx.Limits(max_connections=1, max_keepalive_connections=0),
        )
        self._handoff = handoff

    async def handle_async_request(self, request):
        # Enter the authorization guard before delegating to the HTTPS client.
        # The guard owns the last synchronous application decision.
        self._handoff(request, lambda: None)
        return await super().handle_async_request(request)


class StandardGroqExchange(GroqExchange):
    def __init__(self, wire):
        super().__init__(wire, _StandardTransport)
        # The pinned HTTP/1.1 backend can log raw peer headers at DEBUG.
        # Keep unrelated records and handler configuration intact.
        for name in ("httpx", "httpcore.connection", "httpcore.http11"):
            logging.getLogger(name).addFilter(_safe_dependency_log)

    async def send(self, request, authorize):
        token = _provider_exchange.set(True)
        try:
            return await super().send(request, authorize)
        finally:
            _provider_exchange.reset(token)
