"""Socket-free checks at the HTTPcore address, TLS and write boundary."""

import asyncio
import io
import logging
import os
import ssl
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpcore
import httpx
from anyio._backends._asyncio import SocketStream

from specguard.ai import ProviderRequest, SendDenied, TransportPolicy
from specguard.groq import ENDPOINT, GroqExchange, _GroqWire
from specguard.groq_https import _PinnedHTTPS, production_groq_exchange

ADDRESS = "192.0.0.9"
HOST = "api.groq.com"


class SyntheticStream(httpcore.AsyncNetworkStream):
    def __init__(
        self, *, peer=ADDRESS, hostname=HOST, authorize_at_tls=None, fail_write=False
    ):
        self.peer = peer
        self.hostname = hostname
        self.tls = None
        self.events = []
        self.writes = []
        self.authorize_at_tls = authorize_at_tls
        self.fail_write = fail_write
        writable = asyncio.Event()
        writable.set()
        self.writer = SocketStream(
            SimpleNamespace(write=self._submit),
            SimpleNamespace(write_event=writable, exception=None),
        )

    async def start_tls(self, ssl_context, server_hostname=None, timeout=None):
        self.events.append(
            (
                "tls",
                server_hostname,
                ssl_context.verify_mode,
                ssl_context.check_hostname,
            )
        )
        self.tls = SimpleNamespace(
            context=ssl_context,
            server_hostname=self.hostname,
            selected_alpn_protocol=lambda: "http/1.1",
        )
        if self.authorize_at_tls:
            self.authorize_at_tls()
        return self

    async def write(self, buffer, timeout=None):
        await self.writer.send(buffer)

    def _submit(self, buffer):
        self.events.append("write")
        self.writes.append(buffer)
        if self.fail_write:
            raise OSError("synthetic-dependency-error")

    async def read(self, max_bytes, timeout=None):
        return b"HTTP/1.1 307 Temporary Redirect\r\nContent-Length: 0\r\nLocation: https://other.invalid/\r\n\r\n"

    async def aclose(self):
        self.events.append("close")

    def get_extra_info(self, info):
        return {"ssl_object": self.tls, "server_addr": (self.peer, 443)}.get(info)


async def exchange(wire, request, stream, authorize):
    async def dial(backend, host, port, **options):
        assert (host, port) == (ADDRESS, 443)
        stream.events.append("dial")
        return stream

    exchange = GroqExchange(wire, lambda handoff: _PinnedHTTPS(ADDRESS, handoff))
    with patch.object(httpcore.AnyIOBackend, "connect_tcp", dial):

        def commit(write):
            authorize()
            write()

        return await exchange.send(request, commit)


class GroqHTTPSBoundaryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.wire = _GroqWire("fixture-transport-credential")
        self.body = self.wire.request_body(b"{}")
        self.request = ProviderRequest(ENDPOINT, self.body, TransportPolicy(ENDPOINT))

    async def exchange(self, stream, authorize):
        return await exchange(self.wire, self.request, stream, authorize)

    async def test_activation_gate_and_fixed_prepared_destination(self):
        with self.assertRaises(SendDenied):
            production_groq_exchange(self.wire, approved_address=ADDRESS)
        stream = SyntheticStream()
        self.request = self.request._replace(endpoint="https://other.invalid/")
        with self.assertRaisesRegex(ValueError, "endpoint-not-approved"):
            await self.exchange(stream, lambda: self.fail("unexpected authorization"))
        self.assertEqual(stream.events, [])

    async def test_same_pinned_peer_verified_tls_and_exact_write_without_redirect(self):
        stream = SyntheticStream()
        reply = await self.exchange(stream, lambda: stream.events.append("authorize"))
        self.assertEqual(reply.status, 307)
        self.assertEqual(
            stream.events[:4],
            ["dial", ("tls", HOST, ssl.CERT_REQUIRED, True), "authorize", "write"],
        )
        head, body = b"".join(stream.writes).split(b"\r\n\r\n", 1)
        self.assertTrue(
            head.startswith(b"POST /openai/v1/chat/completions HTTP/1.1\r\n")
        )
        self.assertIn(b"host: api.groq.com", head)
        self.assertEqual(body, self.body)
        self.assertEqual(stream.events.count("dial"), 1)

    async def test_unapproved_peer_invalid_tls_and_revoked_consent_write_nothing(self):
        for stream in (
            SyntheticStream(peer="192.0.0.10"),
            SyntheticStream(hostname="other.invalid"),
        ):
            with self.subTest(stream=stream), self.assertRaises(SendDenied):
                await self.exchange(
                    stream, lambda: self.fail("unexpected authorization")
                )
            self.assertEqual(stream.writes, [])
        revoked = False

        def revoke():
            nonlocal revoked
            revoked = True

        def authorize():
            self.assertTrue(revoked)
            raise SendDenied

        stream = SyntheticStream(authorize_at_tls=revoke)
        with self.assertRaises(SendDenied):
            await self.exchange(stream, authorize)
        self.assertEqual(stream.writes, [])

    async def test_partial_submission_spends_one_write_and_sanitizes_dependency_failure(
        self,
    ):
        stream = SyntheticStream(fail_write=True)
        logs = io.StringIO()
        logger = logging.getLogger("httpcore.http11")
        handler = logging.StreamHandler(logs)
        with (
            patch.object(logger, "disabled", False),
            patch.object(logger, "level", logging.DEBUG),
        ):
            logger.addHandler(handler)
            try:
                with self.assertRaisesRegex(ValueError, "^transport-failed$") as denied:
                    await self.exchange(
                        stream, lambda: stream.events.append("authorize")
                    )
            finally:
                logger.removeHandler(handler)
        self.assertEqual(stream.events.count("dial"), 1)
        self.assertEqual(stream.events.count("authorize"), 1)
        self.assertEqual(len(stream.writes), 1)
        self.assertNotIn("synthetic-dependency-error", logs.getvalue())
        self.assertTrue(denied.exception.__suppress_context__)

    async def test_direct_tls_context_has_no_ambient_keylog_or_trust_override(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "ambient-tls.log"
            environment = {"SSLKEYLOGFILE": str(path), "SSL_CERT_FILE": str(path)}
            with patch.dict(os.environ, environment):
                stream = SyntheticStream()
                await self.exchange(stream, lambda: None)
                context = stream.tls.context
                self.assertIsNone(context.keylog_filename)
                self.assertGreater(context.cert_store_stats()["x509_ca"], 0)
                self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
                self.assertFalse(path.exists())

    async def test_header_names_are_case_insensitive_but_duplicates_and_extras_fail(
        self,
    ):
        build = httpx.AsyncClient.build_request

        def reordered(client, *args, **kwargs):
            prepared = build(client, *args, **kwargs)
            prepared.headers = httpx.Headers(
                [
                    (name.upper(), value)
                    for name, value in reversed(prepared.headers.raw)
                ]
            )
            return prepared

        with patch.object(httpx.AsyncClient, "build_request", reordered):
            self.assertEqual(
                (await self.exchange(SyntheticStream(), lambda: None)).status, 307
            )

        for header in ((b"Connection", b"close"), (b"X-Fixture", b"substituted")):
            with self.subTest(header=header):

                def add_header(client, *args, header=header, **kwargs):
                    prepared = build(client, *args, **kwargs)
                    prepared.headers = httpx.Headers([*prepared.headers.raw, header])
                    return prepared

                stream = SyntheticStream()
                with (
                    patch.object(httpx.AsyncClient, "build_request", add_header),
                    self.assertRaisesRegex(ValueError, "^request-mismatch$"),
                ):
                    await self.exchange(
                        stream, lambda: self.fail("unexpected authorization")
                    )
                self.assertEqual(stream.events, [])
