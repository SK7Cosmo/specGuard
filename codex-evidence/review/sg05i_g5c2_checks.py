"""Targeted G5C2 review oracles. No sockets carry provider or TLS fixture traffic."""

import asyncio
import hashlib
import io
import json
import logging
import sqlite3
import ssl
import traceback
import unittest
from asyncio.proactor_events import _ProactorSocketTransport
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import patch

import httpcore
import httpx
from anyio._backends._asyncio import SocketStream, StreamProtocol
from httpcore._backends.anyio import AnyIOStream
from sg05i_g5c_checks import RawSink
from sg05i_g5r_checks import DESTINATION, PIN, IndependentAI, ObservedStream, envelope

from specguard import groq_https
from specguard.ai import ProviderRequest, SendDenied, TransportPolicy
from specguard.ai_payload import Rejected
from specguard.groq import GroqExchange, _GroqWire, mock_groq_exchange
from specguard.groq_https import (
    _PinnedAddress,
    _PinnedHTTPS,
    _supported_socket,
    production_groq_exchange,
)
from specguard.server import make_server
from specguard.session import IDLE_SECONDS

HOST = "api.groq.com"
PATH = "/openai/v1/chat/completions"
BEARER = "g5c2-review-canary.1202"
HANDSHAKE = b"inert client handshake output"
ABORTED_ENCODE = b"inert output from incomplete encode"


def socketless_proactor():
    """Instantiate exact runtime types and keep the real write in its queue branch."""
    loop = asyncio.get_running_loop()
    transport = object.__new__(_ProactorSocketTransport)
    transport._sock = None
    transport._loop = loop
    transport._buffer = transport._empty_waiter = None
    transport._eof_written = transport._closing = False
    transport._conn_lost = transport._pending_write = 0
    transport._high_water = 65536
    transport._protocol_paused = False
    transport._write_fut = loop.create_future()
    protocol = StreamProtocol()
    protocol.write_event = asyncio.Event()
    protocol.write_event.set()
    transport.set_protocol(protocol)
    return transport, protocol, AnyIOStream(SocketStream(transport, protocol))


class SupportedBoundary(unittest.IsolatedAsyncioTestCase):
    async def test_preserved_generic_fixture_is_rejected_before_tls(self):
        old_raw = AnyIOStream(SocketStream(RawSink(), StreamProtocol()))

        async def dial(*args, **kwargs):
            return old_raw

        backend = _PinnedAddress(PIN, lambda _: self.fail("unexpected authorization"))
        with (
            patch.object(httpcore.AnyIOBackend, "connect_tcp", dial),
            patch.object(ssl.SSLContext, "wrap_bio") as tls,
            self.assertRaises(SendDenied),
        ):
            await backend.connect_tcp(HOST, 443)
        tls.assert_not_called()
        self.assertTrue(old_raw._stream._transport.aborted)

    async def test_exact_concrete_backend_and_mismatch_controls(self):
        transport, protocol, raw = socketless_proactor()
        self.addCleanup(transport._write_fut.cancel)
        self.assertIs(_supported_socket(raw), raw._stream)

        class DerivedTransport(_ProactorSocketTransport):
            pass

        class DerivedStream(SocketStream):
            pass

        class DerivedRaw(AnyIOStream):
            pass

        unknown = object.__new__(DerivedTransport)
        unknown._sock = None
        for candidate in (
            AnyIOStream(SocketStream(RawSink(), protocol)),
            AnyIOStream(SocketStream(SimpleNamespace(write=lambda _: None), protocol)),
            AnyIOStream(SocketStream(unknown, protocol)),
            AnyIOStream(DerivedStream(transport, protocol)),
            DerivedRaw(raw._stream),
        ):
            with self.subTest(kind=type(candidate)), self.assertRaises(SendDenied):
                _supported_socket(candidate)
        host = {
            "platform": "win32",
            "version_info": (3, 12, 7),
            "implementation": SimpleNamespace(name="cpython"),
        }
        for change in (
            {"platform": "linux"},
            {"version_info": (3, 12, 8)},
            {"implementation": SimpleNamespace(name="pypy")},
        ):
            with (
                self.subTest(change=change),
                patch.object(groq_https, "sys", SimpleNamespace(**{**host, **change})),
                self.assertRaises(SendDenied),
            ):
                _supported_socket(raw)
        for target, attribute, wrong in (
            (ssl, "OPENSSL_VERSION_INFO", (3, 0, 0, 16, 0)),
            (asyncio, "get_running_loop", lambda: SimpleNamespace()),
        ):
            with patch.object(target, attribute, wrong), self.assertRaises(SendDenied):
                _supported_socket(raw)
        with (
            patch.object(groq_https, "version", return_value="0"),
            self.assertRaises(SendDenied),
        ):
            _PinnedHTTPS(PIN, lambda *_: None)
        with self.assertRaises(SendDenied):
            production_groq_exchange(_GroqWire(BEARER), approved_address=PIN)

    async def test_direct_redirect_malformed_http_and_io_are_confidential(self):
        wire = _GroqWire(BEARER)
        request = ProviderRequest(
            DESTINATION, wire.request_body(b"{}"), TransportPolicy(DESTINATION)
        )
        marker = BEARER.encode()
        for sample, expected in (
            (
                b"HTTP/1.1 307 Moved\r\nLocation: https://never.invalid:"
                + marker
                + b"/\r\n\r\n",
                307,
            ),
            (b"HTTP/1.1 200 OK\r\ninvalid " + marker + b"\r\n\r\n", "invalid-response"),
            (b"HTTP/1.1 " + marker + b"\r\n\r\n", "invalid-response"),
            (OSError(BEARER), "transport-failed"),
            (TimeoutError(BEARER), "timeout"),
        ):
            with self.subTest(expected=expected):
                stream = ObservedStream(
                    reply=sample if isinstance(sample, bytes) else None
                )

                async def read(*args, sample=sample, **kwargs):
                    if isinstance(sample, Exception):
                        raise sample
                    return sample

                async def dial(_self, host, port, stream=stream, **kwargs):
                    stream.dials.append((host, port))
                    return stream

                stream.read = read
                exchange = GroqExchange(
                    wire, lambda handoff: _PinnedHTTPS(PIN, handoff)
                )
                with patch.object(httpcore.AnyIOBackend, "connect_tcp", dial):
                    try:
                        result = await exchange.send(request, lambda submit: submit())
                    except (Rejected, TimeoutError) as exc:
                        category = "timeout" if type(exc) is TimeoutError else str(exc)
                        self.assertEqual(category, expected)
                        self.assertIsNone(exc.__cause__)
                        self.assertIsNone(exc.__context__)
                        frames = traceback.extract_tb(exc.__traceback__)
                        self.assertTrue(
                            all(
                                frame.name not in ("read", "_read_reply")
                                for frame in frames
                            )
                        )
                        self.assertTrue(
                            BEARER
                            not in repr(exc) + "".join(traceback.format_exception(exc))
                        )
                    else:
                        self.assertEqual(result.status, expected)
                self.assertEqual(stream.dials, [(PIN, 443)])

    async def test_shared_logging_survives_concurrent_exchange_outcomes(self):
        wire = _GroqWire(BEARER)
        request = ProviderRequest(
            DESTINATION, wire.request_body(b"{}"), TransportPolicy(DESTINATION)
        )
        logs = io.StringIO()
        handler = logging.StreamHandler(logs)
        loggers = [logging.getLogger(name) for name in ("httpx", "httpcore.http11")]
        started, release = asyncio.Event(), asyncio.Event()

        def flags():
            return [
                (log.disabled, log.propagate, log.level, tuple(log.handlers))
                for log in loggers
            ]

        def emit(label):
            for log in loggers:
                log.info("%s:%s", label, log.name)

        async def held(_):
            started.set()
            await release.wait()

        def fault(_):
            emit("during-failure")
            raise OSError(BEARER)

        for log in loggers:
            previous = log.level
            log.addHandler(handler)
            log.setLevel(logging.INFO)
            self.addCleanup(log.removeHandler, handler)
            self.addCleanup(log.setLevel, previous)
        configured = flags()
        emit("before")
        cancelled = asyncio.create_task(
            mock_groq_exchange(wire, held).send(request, lambda: None)
        )
        try:
            await asyncio.wait_for(started.wait(), 3)
            emit("while-held")
            with self.assertRaisesRegex(Rejected, "^transport-failed$"):
                await mock_groq_exchange(wire, fault).send(request, lambda: None)
            result = await mock_groq_exchange(
                wire, lambda _: httpx.Response(200, content=b"fixture")
            ).send(request, lambda: None)
            self.assertEqual(result.status, 200)
            emit("after-success")
        finally:
            cancelled.cancel(BEARER)
            with self.assertRaises(asyncio.CancelledError) as caught:
                await cancelled
            self.assertTrue(BEARER not in repr(caught.exception))
            self.assertIsNone(caught.exception.__context__)
        emit("after-cancel")
        self.assertEqual(configured, flags())
        output = logs.getvalue()
        for label in (
            "before",
            "while-held",
            "during-failure",
            "after-success",
            "after-cancel",
        ):
            self.assertEqual(output.count(label + ":"), 2)
        self.assertTrue(BEARER not in output)

    async def test_z_local_server_construction_preserves_unrelated_library_logs(self):
        names = ("httpx", "httpcore", "httpcore.connection", "httpcore.http11")
        observed = (
            *names,
            "uvicorn",
            "uvicorn.access",
            "uvicorn.error",
            "uvicorn.asgi",
        )
        previous = [
            (
                logger,
                list(logger.handlers),
                logger.level,
                logger.disabled,
                logger.propagate,
            )
            for logger in map(logging.getLogger, observed)
        ]

        def restore():
            for logger, handlers, level, disabled, propagate in previous:
                logger.handlers = handlers
                logger.setLevel(level)
                logger.disabled, logger.propagate = disabled, propagate

        self.addCleanup(restore)
        logs = io.StringIO()
        handler = logging.StreamHandler(logs)
        loggers = [logging.getLogger(name) for name in names]
        for logger in loggers:
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
            logger.propagate = False
            self.addCleanup(logger.removeHandler, handler)
            logger.info("startup-before-%s", logger.name)
        listener = SimpleNamespace(getsockname=lambda: ("127.0.0.1", 8765))
        make_server(listener, lambda _: None)
        for logger in loggers:
            logger.info("startup-after-%s", logger.name)
        self.assertEqual(logs.getvalue().count("startup-before-"), len(names))
        self.assertEqual(
            logs.getvalue().count("startup-after-"),
            len(names),
            "server construction removed unrelated library diagnostics",
        )


class CompleteRequest(IndependentAI):
    async def test_g5c2_replacement_socketless_proactor_end_to_end(self):
        for case in (
            "positive",
            "want-read",
            "want-write",
            "revoke",
            "expire",
            "session",
            "revision",
            "integrity",
            "cancel",
            "uncertain",
            "after-submit",
        ):
            with self.subTest(case=case):
                await self.check_boundary(case)

    async def check_boundary(self, case):
        self.database = self.root / f"{case}.db"
        client, workflow = await self.open()
        # A distinct bearer lets the boundary oracle provide its own exact header.
        workflow.ai.wire = _GroqWire(BEARER, allow_keyless_preview=True)
        staged = await self.stage_fixture(client)
        approved = await self.consent(client, await self.preview(client, staged))
        preview = approved["ai"]["preview"]
        request_body = preview["payload"].encode()
        transport, protocol, raw = socketless_proactor()
        pending_io = transport._write_fut
        self.addCleanup(pending_io.cancel)
        encoded, reply_waiting, release_reply = (
            asyncio.Event(),
            asyncio.Event(),
            asyncio.Event(),
        )
        dials, writes, plaintexts, locks, raw_reads = [], [], [], [], []
        actual_write = _ProactorSocketTransport.write
        row = self.proposed_row(staged)
        reply_bytes = envelope([row]).content

        def write(observed, data):
            if observed is not transport:
                return actual_write(observed, data)
            self.assertIs(type(data), bytes)
            with closing(sqlite3.connect(self.database, timeout=0)) as second:
                try:
                    second.execute("BEGIN IMMEDIATE")
                except sqlite3.OperationalError as exc:
                    locks.append(exc.sqlite_errorcode)
                else:
                    locks.append("writer-available")
            actual_write(observed, data)
            writes.append(data)
            if case == "uncertain" and data != HANDSHAKE:
                raise OSError(BEARER)

        async def dial(_self, address, port, **kwargs):
            dials.append((address, port))
            return raw

        def extra(info):
            return {"server_addr": (PIN, 443)}.get(info)

        async def raw_read(*args, **kwargs):
            raw_reads.append("peer")
            if len(raw_reads) == 1:
                return b"inert handshake input"
            reply_waiting.set()
            await release_reply.wait()
            return b"inert response input"

        def wrap(context, incoming, outgoing, **kwargs):
            def handshake():
                if not incoming.pending:
                    outgoing.write(HANDSHAKE)
                    raise ssl.SSLWantReadError
                incoming.read()

            def encode(plaintext):
                self.assertIs(type(plaintext), bytes)
                plaintexts.append(plaintext)
                protocol.write_event.clear()
                encoded.set()
                if case in ("want-read", "want-write"):
                    outgoing.write(ABORTED_ENCODE)
                    raise (
                        ssl.SSLWantReadError
                        if case == "want-read"
                        else ssl.SSLWantWriteError
                    )
                outgoing.write(hashlib.sha256(plaintext).digest())
                return len(plaintext)

            def read(_):
                if case == "after-submit" and not incoming.pending:
                    raise ssl.SSLWantReadError
                return (
                    f"HTTP/1.1 200 OK\r\nContent-Length: {len(reply_bytes)}\r\n\r\n".encode()
                    + reply_bytes
                )

            return SimpleNamespace(
                context=context,
                server_hostname=HOST,
                selected_alpn_protocol=lambda: "http/1.1",
                do_handshake=handshake,
                write=encode,
                read=read,
            )

        async def close():
            pass

        workflow.ai.exchange = GroqExchange(
            workflow.ai.wire, lambda handoff: _PinnedHTTPS(PIN, handoff)
        )
        key = self.key()
        with (
            patch.object(httpcore.AnyIOBackend, "connect_tcp", dial),
            patch.object(raw, "get_extra_info", extra),
            patch.object(raw, "read", raw_read),
            patch.object(raw, "aclose", close),
            patch.object(_ProactorSocketTransport, "write", write),
            patch.object(ssl.SSLContext, "wrap_bio", wrap),
        ):
            pending = asyncio.create_task(self.dispatch(client, approved, key))
            try:
                await asyncio.wait_for(encoded.wait(), 4)
                self.assertEqual(writes, [HANDSHAKE])
                self.assertEqual(locks, ["writer-available"])
                if case == "revoke":
                    await self.consent(client, approved, "revoke")
                elif case == "expire":
                    self.time += IDLE_SECONDS
                elif case == "session":
                    ended = await client.delete(
                        "/api/v1/session", headers={"origin": self.addr.origin}
                    )
                    self.assertEqual(ended.status_code, 204)
                elif case == "revision":
                    await self.revise(client, staged)
                elif case == "integrity":
                    with closing(sqlite3.connect(self.database)) as db, db:
                        db.execute("UPDATE audit SET state=?", (b"damaged-g5c2-state",))
                elif case == "cancel":
                    pending.cancel()
                protocol.write_event.set()
                if case == "after-submit":
                    await asyncio.wait_for(reply_waiting.wait(), 4)
                    self.assertEqual(len(writes), 2)
                    await self.consent(client, approved, "revoke")
            finally:
                protocol.write_event.set()
                release_reply.set()
                if case == "cancel":
                    with self.assertRaises(asyncio.CancelledError):
                        await pending
                else:
                    response = await pending
            queued = case in ("positive", "uncertain", "after-submit")
            self.assertEqual(len(dials), 1)
            self.assertEqual(
                raw_reads, ["peer", "peer"] if case == "after-submit" else ["peer"]
            )
            self.assertEqual(len(plaintexts), 1)
            head, payload = plaintexts[0].split(b"\r\n\r\n", 1)
            line, *fields = head.split(b"\r\n")
            self.assertEqual(line, f"POST {PATH} HTTP/1.1".encode())
            expected = {
                b"host": HOST.encode(),
                b"authorization": b"Bearer " + BEARER.encode(),
                b"accept": b"application/json",
                b"accept-encoding": b"identity",
                b"content-type": b"application/json",
                b"content-length": str(len(request_body)).encode(),
                b"connection": b"close",
                b"user-agent": b"SpecGuard/0.1",
            }
            self.assertEqual(len(fields), len(expected))
            pairs = (field.split(b": ", 1) for field in fields)
            self.assertTrue(
                {name.lower(): value for name, value in pairs} == expected,
                "framed headers differ from the independently specified header set",
            )
            self.assertEqual(payload, request_body)
            expected_writes = [HANDSHAKE]
            if queued:
                expected_writes.append(hashlib.sha256(plaintexts[0]).digest())
            self.assertEqual(writes, expected_writes)
            self.assertEqual(bytes(transport._buffer), b"".join(expected_writes))
            self.assertEqual(
                locks, ["writer-available"] + ([sqlite3.SQLITE_BUSY] if queued else [])
            )
            if case != "cancel":
                self.assertTrue(BEARER not in response.text)
            if case in ("positive", "uncertain", "after-submit"):
                self.assertEqual(response.status_code, 200)
                attempt = response.json()["ai"]["attempts"][-1]
                self.assertEqual(len(attempt["suggestions"]), int(case == "positive"))
                self.assertEqual(
                    attempt["send_outcome"],
                    "unknown" if case == "uncertain" else "submitted-or-partial",
                )
                previous = await self.export(client)
                self.assertTrue(BEARER not in json.dumps(previous))
            if case in ("cancel", "uncertain", "after-submit"):
                reopened, _ = await self.open()
                self.assertEqual(
                    (await self.dispatch(reopened, approved, key)).status_code, 200
                )
                self.assertEqual(
                    (await self.dispatch(reopened, approved)).status_code, 409
                )
                self.assertEqual(len(dials), 1)
        self.assert_disk_clean(BEARER)


def load_tests(loader, suite, pattern):
    return unittest.TestSuite(
        [
            loader.loadTestsFromTestCase(SupportedBoundary),
            unittest.TestSuite(
                CompleteRequest(name)
                for name in loader.getTestCaseNames(CompleteRequest)
                if name.startswith("test_g5c2_")
            ),
        ]
    )


if __name__ == "__main__":
    unittest.main()
