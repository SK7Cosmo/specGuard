"""Exercise the standard transport against HTTPS receivers on loopback only."""

import asyncio
import io
import logging
import os
import shutil
import ssl
import subprocess
import tempfile
import unittest
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from unittest.mock import patch

import httpcore
from test_groq import EXPECTED, KEY, URL

from specguard.ai import ProviderRequest, SendDenied, TransportPolicy
from specguard.groq import _GroqWire
from specguard.groq_standard import StandardGroqExchange

HOST = "api.groq.com"
CANARY = "synthetic-private-peer-header"
OPENSSL = shutil.which("openssl") or str(
    Path(shutil.which("git") or "git").resolve().parents[1] / "usr/bin/openssl.exe"
)


def certificate(directory, hostname):
    key, pem = directory / f"{hostname}.key", directory / f"{hostname}.pem"
    subprocess.run(
        [
            OPENSSL,
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-noenc",
            "-days",
            "2",
            "-subj",
            f"/CN={hostname}",
            "-addext",
            f"subjectAltName=DNS:{hostname}",
            "-keyout",
            str(key),
            "-out",
            str(pem),
        ],
        check=True,
        capture_output=True,
        timeout=15,
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(pem, key)
    return pem, context


@asynccontextmanager
async def receiver(context, respond, captures):
    async def handle(reader, writer):
        try:
            head = await reader.readuntil(b"\r\n\r\n")
            line, *fields = head.strip().split(b"\r\n")
            headers = [tuple(part.split(b": ", 1)) for part in fields]
            length = int({k.lower(): v for k, v in headers}[b"content-length"])
            body = await reader.readexactly(length)
            captures.append((line, headers, body))
            reply = respond(body)
            if reply is None:
                await reader.read()
            else:
                writer.write(reply)
                await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except ConnectionError:
                pass

    async with await asyncio.start_server(
        handle, "127.0.0.1", 0, ssl=context
    ) as server:
        yield server.sockets[0].getsockname()[1]


@contextmanager
def fixture_route(port, pem, *, redirect_port=None):
    original = httpcore.AnyIOBackend.connect_tcp

    async def dial(backend, host, requested_port, **options):
        if host != HOST or requested_port not in (443, redirect_port):
            raise AssertionError("Unexpected real-network destination")
        peer = port if requested_port == 443 else redirect_port
        return await original(backend, "127.0.0.1", peer, **options)

    with (
        patch.object(httpcore.AnyIOBackend, "connect_tcp", dial),
        patch("specguard.groq_standard.certifi.where", return_value=str(pem)),
    ):
        yield


def reply(status, body=b"", headers=b""):
    return (
        b"HTTP/1.1 "
        + status
        + b"\r\nContent-Length: "
        + str(len(body)).encode()
        + b"\r\nConnection: close\r\n"
        + headers
        + b"\r\n"
        + body
    )


@unittest.skipUnless(
    Path(OPENSSL).is_file(), "local OpenSSL is needed for fixture certificates"
)
class StandardGroqTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.pem, cls.context = certificate(Path(scratch.name), HOST)
        cls.other_pem, cls.other_context = certificate(
            Path(scratch.name), "wrong.invalid"
        )

    def setUp(self):
        self.exchange = StandardGroqExchange(_GroqWire(KEY))
        self.request = ProviderRequest(URL, EXPECTED, TransportPolicy(URL))

    async def test_exact_receiver_bytes_only_after_handoff_and_no_redirect(self):
        captures, redirects, handoffs = [], [], []

        def handoff(commit):
            self.assertEqual(captures, [])
            commit()
            handoffs.append(True)

        def denied(_commit):
            raise SendDenied

        async with receiver(
            self.context, lambda _: reply(b"200 OK"), redirects
        ) as other:
            redirect = reply(
                b"307 Temporary Redirect",
                headers=(
                    f"Location: https://{HOST}:{other}/never\r\nX-Canary: {CANARY}\r\n".encode()
                ),
            )
            async with receiver(self.context, lambda _: redirect, captures) as port:
                with fixture_route(port, self.pem, redirect_port=other):
                    with self.assertRaises(SendDenied):
                        await self.exchange.send(self.request, denied)
                    with self.assertRaisesRegex(ValueError, "endpoint-not-approved"):
                        await self.exchange.send(
                            self.request._replace(endpoint="https://wrong.invalid/"),
                            handoff,
                        )
                    self.assertEqual(captures, [])
                    self.assertEqual(
                        (await self.exchange.send(self.request, handoff)).status, 307
                    )
        self.assertEqual(handoffs, [True])
        self.assertEqual(redirects, [])
        self.assertEqual(len(captures), 1)
        line, headers, body = captures[0]
        self.assertEqual(line, b"POST /openai/v1/chat/completions HTTP/1.1")
        self.assertEqual(len(headers), 8)
        self.assertEqual(
            {k.lower(): v for k, v in headers},
            {
                b"host": b"api.groq.com",
                b"authorization": b"Bearer " + KEY.encode(),
                b"accept": b"application/json",
                b"accept-encoding": b"identity",
                b"content-type": b"application/json",
                b"content-length": str(len(EXPECTED)).encode(),
                b"connection": b"close",
                b"user-agent": b"SpecGuard/0.1",
            },
        )
        self.assertEqual(body, EXPECTED)

    async def test_certificate_validation_response_bounds_and_log_custody(self):
        captures = []

        def allow(commit):
            commit()

        with tempfile.TemporaryDirectory() as scratch:
            keylog = Path(scratch) / "keylog"
            with patch.dict(
                os.environ,
                {
                    "HTTPS_PROXY": "http://127.0.0.1:1",
                    "SSL_CERT_FILE": str(self.other_pem),
                    "SSLKEYLOGFILE": str(keylog),
                },
            ):
                async with receiver(
                    self.context, lambda _: reply(b"200 OK"), captures
                ) as port:
                    with (
                        fixture_route(port, self.other_pem),
                        self.assertRaisesRegex(ValueError, "transport-failed"),
                    ):
                        await self.exchange.send(self.request, allow)
                async with receiver(
                    self.other_context, lambda _: reply(b"200 OK"), captures
                ) as port:
                    with (
                        fixture_route(port, self.other_pem),
                        self.assertRaisesRegex(ValueError, "transport-failed"),
                    ):
                        await self.exchange.send(self.request, allow)
                self.assertEqual(captures, [])

                logger = logging.getLogger("httpcore.http11")
                log = io.StringIO()
                handler = logging.StreamHandler(log)
                level = logger.level
                logger.addHandler(handler)
                logger.setLevel(logging.DEBUG)
                try:
                    for label, response, error in (
                        (
                            "oversized",
                            reply(
                                b"200 OK",
                                b"x" * (1024**2 + 1),
                                f"X-Fixture: {CANARY}\r\n".encode(),
                            ),
                            ValueError,
                        ),
                        ("deadline", None, TimeoutError),
                    ):
                        with self.subTest(label=label):
                            async with receiver(
                                self.context,
                                lambda _, response=response: response,
                                captures,
                            ) as port:
                                with fixture_route(port, self.pem):
                                    with (
                                        patch(
                                            "specguard.groq.CANDIDATE_DEADLINE_SECONDS",
                                            0.5 if response is None else 30,
                                        ),
                                        self.assertRaises(error) as failure,
                                    ):
                                        await self.exchange.send(self.request, allow)
                                    self.assertNotIn(CANARY, repr(failure.exception))
                                    self.assertIsNone(failure.exception.__context__)
                    logger.debug("unrelated test event")
                finally:
                    logger.removeHandler(handler)
                    logger.setLevel(level)
                self.assertEqual(log.getvalue(), "unrelated test event\n")
                self.assertFalse(keylog.exists())
        self.assertEqual(len(captures), 2)
