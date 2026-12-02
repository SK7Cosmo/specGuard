"""Socket-free controls for the one-batch TLS path and public failure boundary."""

import asyncio
import io
import logging
import ssl
import sys
import traceback
import unittest
from asyncio.proactor_events import _ProactorSocketTransport
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from anyio._backends._asyncio import SocketStream, StreamProtocol
from httpcore._backends.anyio import AnyIOStream
from test_groq_https import ADDRESS, HOST, SyntheticStream, exchange

from specguard.ai import ProviderRequest, SendDenied, TransportPolicy
from specguard.ai_payload import Rejected
from specguard.groq import ENDPOINT, _GroqWire, mock_groq_exchange
from specguard.groq_https import _BufferedTLS, _PinnedAddress, _supported_socket


def queued_proactor():
    loop = asyncio.get_running_loop()
    transport = object.__new__(_ProactorSocketTransport)
    transport._sock = None
    transport._loop = loop
    transport._closing = transport._eof_written = False
    transport._empty_waiter = transport._buffer = None
    transport._conn_lost = 0
    transport._pending_write = 0
    transport._write_fut = loop.create_future()
    transport._high_water = 65536
    transport._protocol_paused = False
    protocol = StreamProtocol()
    protocol.write_event = asyncio.Event()
    transport.set_protocol(protocol)
    raw = AnyIOStream(SocketStream(transport, protocol))
    return transport, protocol, raw


class BatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_handshake_can_flush_tls_control_on_retry(self):
        raw = SimpleNamespace(write=AsyncMock(), read=AsyncMock(return_value=b"peer"))
        secured = _BufferedTLS(raw, ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT))
        steps = iter((ssl.SSLWantWriteError, ssl.SSLWantReadError, None))

        def handshake():
            action = next(steps)
            secured.outgoing.write(b"handshake")
            if action:
                raise action

        secured.tls = SimpleNamespace(do_handshake=handshake)
        await secured.handshake()
        self.assertEqual(
            [c.args[0] for c in raw.write.await_args_list], [b"handshake"] * 3
        )
        self.assertEqual(raw.read.await_count, 1)
        for action in (ssl.SSLWantReadError, ssl.SSLWantWriteError, "short", "empty"):
            with self.subTest(action=action):
                stream = _BufferedTLS(raw, ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT))

                def encode(data, action=action, stream=stream):
                    if action != "empty":
                        stream.outgoing.write(b"unclassified control or partial output")
                    if action in (ssl.SSLWantReadError, ssl.SSLWantWriteError):
                        raise action
                    return 1 if action == "short" else len(data)

                stream.tls = SimpleNamespace(write=encode)
                with self.assertRaises(SendDenied):
                    stream.encode_request(b"complete request")
        self.assertEqual(raw.write.await_count, 3)

    @unittest.skipUnless(
        sys.platform == "win32"
        and sys.version_info[:3] == (3, 12, 7)
        and ssl.OPENSSL_VERSION_INFO == (3, 0, 0, 15, 0),
        "pinned Windows backend",
    )
    async def test_real_proactor_queue_after_wait_checks_authority_once(self):
        # A pending write forces the genuine Proactor.write into its buffer
        # branch. No socket or OS operation exists in this fixture.
        for outcome in ("allow", "revoke", "cancel", "want-read", "want-write"):
            with self.subTest(outcome=outcome):
                await self.check_proactor_outcome(outcome)

    async def check_proactor_outcome(self, outcome):
        transport, protocol, raw = queued_proactor()
        encoded = asyncio.Event()
        permitted = True
        calls = []

        def authorize(write):
            calls.append(permitted)
            if not permitted:
                raise SendDenied
            write()

        backend = _PinnedAddress(ADDRESS, authorize)

        def wrap(context, incoming, outgoing, **kwargs):
            def encode(data):
                self.assertEqual(data, b"entire request")
                outgoing.write(b"control")
                encoded.set()
                if outcome == "want-read":
                    raise ssl.SSLWantReadError
                if outcome == "want-write":
                    raise ssl.SSLWantWriteError
                outgoing.write(b"request-bearing")
                return len(data)

            return SimpleNamespace(
                context=context,
                server_hostname=HOST,
                selected_alpn_protocol=lambda: "http/1.1",
                do_handshake=lambda: None,
                write=encode,
            )

        with patch.object(ssl.SSLContext, "wrap_bio", wrap):
            task = asyncio.create_task(backend.submit(raw, b"entire request"))
            await asyncio.wait_for(encoded.wait(), 1)
            self.assertIsNone(transport._buffer)
            self.assertEqual(calls, [])
            if outcome == "cancel":
                task.cancel()
            permitted = outcome == "allow"
            protocol.write_event.set()
            if permitted:
                await task
            else:
                with self.assertRaises(
                    asyncio.CancelledError if outcome == "cancel" else SendDenied
                ):
                    await task
        self.assertEqual(
            calls,
            [True] if permitted else [False] if outcome == "revoke" else [],
        )
        self.assertEqual(
            transport._buffer, b"controlrequest-bearing" if permitted else None
        )
        transport._write_fut.cancel()

    async def test_raw_lookalikes_and_subclasses_fail_closed(self):
        class Derived(_ProactorSocketTransport):
            pass

        raw = object.__new__(Derived)
        raw._sock = None
        for transport in (
            asyncio.Transport(),
            SimpleNamespace(write=lambda data: None),
            raw,
        ):
            with self.subTest(kind=type(transport)), self.assertRaises(SendDenied):
                _supported_socket(
                    AnyIOStream(SocketStream(transport, StreamProtocol()))
                )


class ConfidentialityTests(unittest.IsolatedAsyncioTestCase):
    async def test_direct_malformed_wire_and_transport_failures_have_clean_chains(self):
        marker = "fixture-confidentiality-canary"
        wire = _GroqWire(marker)
        request = ProviderRequest(
            ENDPOINT, wire.request_body(b"{}"), TransportPolicy(ENDPOINT)
        )
        for response, expected in (
            (
                b"HTTP/1.1 307 Moved\r\nLocation: https://other.invalid:"
                + marker.encode()
                + b"/\r\n\r\n",
                307,
            ),
            (
                b"HTTP/1.1 200 OK\r\ninvalid " + marker.encode() + b"\r\n\r\n",
                "invalid-response",
            ),
            (b"HTTP/1.1 " + marker.encode() + b"\r\n\r\n", "invalid-response"),
            (OSError(marker), "transport-failed"),
        ):
            with self.subTest(expected=expected):
                stream = SyntheticStream()
                stream.read = AsyncMock(
                    side_effect=response if isinstance(response, Exception) else None,
                    return_value=response,
                )
                try:
                    reply = await exchange(wire, request, stream, lambda: None)
                except Rejected as exc:
                    self.assertEqual(str(exc), expected)
                    self.assertIsNone(exc.__context__)
                    self.assertIsNone(exc.__cause__)
                    self.assertNotIn(
                        marker, repr(exc) + "".join(traceback.format_exception(exc))
                    )
                else:
                    self.assertEqual(reply.status, expected)

    async def test_concurrent_clients_keep_diagnostics_during_failure_and_cancellation(
        self,
    ):
        wire = _GroqWire("fixture-isolation-credential")
        request = ProviderRequest(
            ENDPOINT, wire.request_body(b"{}"), TransportPolicy(ENDPOINT)
        )
        started, release = asyncio.Event(), asyncio.Event()

        async def held(_request):
            started.set()
            await release.wait()

        def failing(_request):
            raise Rejected(wire.credential)

        loggers = [logging.getLogger(name) for name in ("httpx", "httpcore.http11")]
        sink = io.StringIO()
        handler = logging.StreamHandler(sink)
        for logger in loggers:
            previous = logger.level
            logger.addHandler(handler)
            logger.setLevel(logging.DEBUG)
            self.addCleanup(logger.removeHandler, handler)
            self.addCleanup(logger.setLevel, previous)
        pending = asyncio.create_task(
            mock_groq_exchange(wire, held).send(request, lambda: None)
        )
        try:
            await asyncio.wait_for(started.wait(), 1)
            for logger in loggers:
                logger.debug("unrelated during")
            with self.assertRaisesRegex(Rejected, "^transport-failed$") as raised:
                await mock_groq_exchange(wire, failing).send(request, lambda: None)
            self.assertIsNone(raised.exception.__context__)
            reply = await mock_groq_exchange(wire, lambda _: httpx.Response(503)).send(
                request, lambda: None
            )
            self.assertEqual(reply.status, 503)
        finally:
            pending.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await pending
        for logger in loggers:
            logger.debug("unrelated after")
        self.assertEqual(sink.getvalue().count("unrelated during"), 2)
        self.assertEqual(sink.getvalue().count("unrelated after"), 2)
        self.assertNotIn(wire.credential, sink.getvalue())
