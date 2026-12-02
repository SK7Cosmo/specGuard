"""Independent G5C oracles using synthetic data and no provider sockets."""

import asyncio
import base64
import hashlib
import io
import json
import logging
import socket
import sqlite3
import ssl
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpcore
import httpx
from anyio._backends._asyncio import SocketStream
from anyio.streams.tls import TLSStream
from httpcore._backends.anyio import AnyIOStream
from sg05i_g5r_checks import (
    BEARER,
    DESTINATION,
    PIN,
    IndependentAI,
    ObservedStream,
    envelope,
)

from specguard.ai import ProviderRequest, SendDenied, TransportPolicy
from specguard.groq import GroqExchange, _GroqWire, mock_groq_exchange
from specguard.groq_https import _PinnedAddress, _PinnedHTTPS
from specguard.local_workflow import LocalWorkflow

HOST = "api.groq.com"
CANARY = "g5c-unrelated-diagnostic-record"


class RawSink(asyncio.Transport):
    """An inert substitute with a normal asyncio transport interface."""

    def __init__(self):
        self.writes = []
        self.aborted = False
        self.socket = SimpleNamespace(
            family=socket.AF_INET,
            getpeername=lambda: (PIN, 443),
            getsockname=lambda: ("127.0.0.1", 49152),
        )

    def get_extra_info(self, name, default=None):
        return self.socket if name == "socket" else default

    def write(self, data):
        self.writes.append(data)

    def abort(self):
        self.aborted = True


def writer(sink):
    writable = asyncio.Event()
    writable.set()
    protocol = SimpleNamespace(write_event=writable, exception=None)
    return SocketStream(sink, protocol)


class TransportChecks(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.wire = _GroqWire(BEARER)
        self.request = ProviderRequest(
            DESTINATION, self.wire.request_body(b"{}"), TransportPolicy(DESTINATION)
        )

    async def test_unrelated_logging_survives_a_completed_exchange(self):
        records = io.StringIO()
        handler = logging.StreamHandler(records)
        loggers = [logging.getLogger(name) for name in ("httpx", "httpcore.http11")]
        prior = [(log.level, log.disabled, log.propagate) for log in loggers]
        for log in loggers:
            log.disabled, log.propagate = False, False
            log.setLevel(logging.INFO)
            log.addHandler(handler)
        try:
            for log in loggers:
                log.info("independent logging before exchange")
            exchange = mock_groq_exchange(
                self.wire, lambda request: httpx.Response(503)
            )
            reply = await exchange.send(self.request, lambda: None)
            self.assertEqual(reply.status, 503)
            for log in loggers:
                log.info("%s %s", CANARY, log.name)
        finally:
            for log, (level, disabled, propagate) in zip(loggers, prior, strict=True):
                log.removeHandler(handler)
                log.setLevel(level)
                log.disabled, log.propagate = disabled, propagate
        self.assertEqual(
            records.getvalue().count("independent logging before exchange"), 2
        )
        self.assertEqual(
            records.getvalue().count(CANARY),
            2,
            "exchange muted unrelated client logging",
        )

    async def test_malformed_redirect_exception_excludes_provider_data(self):
        stream = ObservedStream(
            reply=(
                b"HTTP/1.1 307 Temporary Redirect\r\nContent-Length: 0\r\n"
                b"Location: https://redirect.invalid:" + BEARER.encode() + b"/\r\n\r\n"
            )
        )

        async def dial(*args, **kwargs):
            stream.dials.append(PIN)
            return stream

        exchange = GroqExchange(self.wire, lambda handoff: _PinnedHTTPS(PIN, handoff))
        includes_canary = False
        with patch.object(httpcore.AnyIOBackend, "connect_tcp", dial):
            try:
                reply = await exchange.send(self.request, lambda submit: submit())
            except (httpx.HTTPError, ValueError) as error:
                includes_canary = BEARER in str(error)
            else:
                self.assertEqual(reply.status, 307)
        self.assertFalse(
            includes_canary, "exchange raised tainted redirect diagnostics"
        )
        self.assertEqual(stream.dials, [PIN])

    async def test_ambient_settings_do_not_change_the_pinned_context(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "undeclared-tls.log"
            with patch.dict(
                "os.environ", {"SSLKEYLOGFILE": str(path), "SSL_CERT_FILE": str(path)}
            ):
                adapter = _PinnedHTTPS(
                    PIN, lambda prepared, submit: self.fail("unexpected write")
                )
                try:
                    context = adapter.pool._ssl_context
                    self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
                    self.assertTrue(context.check_hostname)
                    self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
                    self.assertIsNone(context.keylog_filename)
                    self.assertGreater(context.cert_store_stats()["x509_ca"], 0)
                    self.assertFalse(path.exists())
                finally:
                    await adapter.aclose()

    async def test_rejects_raw_transport_outside_supported_backend(self):
        sink = RawSink()
        stream = AnyIOStream(writer(sink))

        async def dial(*args, **kwargs):
            return stream

        backend = _PinnedAddress(PIN, lambda submit: self.fail("unexpected write"))
        with patch.object(httpcore.AnyIOBackend, "connect_tcp", dial):
            try:
                with self.assertRaises(SendDenied):
                    await backend.connect_tcp(HOST, 443)
            finally:
                await stream.aclose()
        self.assertEqual(sink.writes, [])

    async def test_tls_control_flush_cannot_consume_first_application_authority(self):
        sink = RawSink()
        tcp = writer(sink)
        connection = AnyIOStream(tcp)
        waiting = asyncio.Event()
        proceed = asyncio.Event()
        authority = True
        approvals = 0

        async def dial(*args, **kwargs):
            return connection

        async def receive(_stream, max_bytes=65536):
            waiting.set()
            await proceed.wait()
            return b"inert peer TLS control input"

        async def wrap(
            transport, *, ssl_context, hostname, standard_compatible, **kwargs
        ):
            incoming, outgoing = ssl.MemoryBIO(), ssl.MemoryBIO()

            def write(plaintext):
                if not incoming.pending:
                    outgoing.write(b"inert TLS-only record")
                    raise ssl.SSLWantReadError
                outgoing.write(b"inert application data marker")
                return len(plaintext)

            pseudo_ssl = SimpleNamespace(
                context=ssl_context,
                server_hostname=hostname,
                selected_alpn_protocol=lambda: "http/1.1",
                get_channel_binding=lambda: None,
                cipher=lambda: None,
                version=lambda: "TLSv1.2",
                write=write,
                read=lambda count: (
                    b"HTTP/1.1 503 Unavailable\r\nContent-Length: 0\r\n\r\n"
                ),
            )
            return TLSStream(
                transport, standard_compatible, pseudo_ssl, incoming, outgoing
            )

        def authorize(submit):
            nonlocal approvals
            if not authority:
                raise SendDenied
            approvals += 1
            submit()

        exchange = GroqExchange(self.wire, lambda handoff: _PinnedHTTPS(PIN, handoff))
        with (
            patch.object(httpcore.AnyIOBackend, "connect_tcp", dial),
            patch.object(TLSStream, "wrap", wrap),
            patch.object(SocketStream, "receive", receive),
        ):
            task = asyncio.create_task(exchange.send(self.request, authorize))
            try:
                await asyncio.wait_for(waiting.wait(), 3)
                self.assertEqual(sink.writes, [b"inert TLS-only record"])
                authority = False
            finally:
                proceed.set()
                try:
                    await task
                except (SendDenied, ValueError):
                    pass
        self.assertNotIn(
            b"inert application data marker",
            sink.writes,
            f"application data accepted after revocation; initial checks={approvals}",
        )

    async def test_strict_prepared_envelope_rejects_independent_faults(self):
        build = httpx.AsyncClient.build_request
        changes = {
            "destination": {"url": "https://alternate.invalid/"},
            "method": {"method": "GET"},
            "body": {"content": self.request.payload + b" "},
            "duplicate": {"append": (b"Host", b"api.groq.com")},
            "unexpected": {"append": (b"Transfer-Encoding", b"chunked")},
            "credential": {
                "replace": (b"authorization", b"Bearer g5c-different-bearer")
            },
        }
        captures = []

        def provider(request):
            captures.append(request)
            return httpx.Response(200)

        for name, change in changes.items():
            with self.subTest(change=name):

                def mutate(client, *args, change=change, **kwargs):
                    original = build(client, *args, **kwargs)
                    headers = list(original.headers.raw)
                    if added := change.get("append"):
                        headers.append(added)
                    if replaced := change.get("replace"):
                        headers = [
                            (key, val)
                            for key, val in headers
                            if key.lower() != replaced[0]
                        ]
                        headers.append(replaced)
                    return httpx.Request(
                        change.get("method", original.method),
                        change.get("url", original.url),
                        content=change.get("content", original.content),
                        headers=headers,
                    )

                with (
                    patch.object(httpx.AsyncClient, "build_request", mutate),
                    self.assertRaisesRegex(ValueError, "^request-mismatch$"),
                ):
                    await mock_groq_exchange(self.wire, provider).send(
                        self.request, lambda: self.fail("unexpected authorization")
                    )
                self.assertEqual(captures, [])


class ClosureWorkflow(IndependentAI):
    async def test_closure_redirect_exception_stays_out_of_protected_sinks(self):
        client, workflow = await self.open()
        staged = await self.stage_fixture(client)
        approval = await self.consent(client, await self.preview(client, staged))
        location = "https://redirect.invalid:" + BEARER + "/"
        stream = ObservedStream(
            reply=(
                b"HTTP/1.1 307 Temporary Redirect\r\nContent-Length: 0\r\nLocation: "
                + location.encode()
                + b"\r\n\r\n"
            )
        )
        with self.attach(workflow, stream):
            response = await self.dispatch(client, approval)
        self.assertEqual(response.status_code, 200)
        attempt = response.json()["ai"]["attempts"][-1]
        self.assertIn(
            attempt["status"],
            ("transport-failed", "provider-redirect", "invalid-response"),
        )
        self.assertEqual(attempt["suggestions"], [])
        self.assertEqual(len(stream.dials), 1)
        self.assertTrue(BEARER not in response.text)
        self.assertTrue(BEARER not in json.dumps(await self.export(client)))
        self.assert_disk_clean(BEARER)

    async def test_closure_writer_exclusion_and_contention(self):
        client, workflow = await self.open()
        staged = await self.stage_fixture(client)
        approval = await self.consent(client, await self.preview(client, staged))
        stream = ObservedStream()
        outcomes = []

        def observe(data):
            if not outcomes:
                with closing(sqlite3.connect(self.database, timeout=0)) as rival:
                    try:
                        rival.execute("BEGIN IMMEDIATE")
                    except sqlite3.OperationalError as error:
                        outcomes.append(error.sqlite_errorcode)
                    else:
                        outcomes.append("contender became writer during submission")
            stream.socket_writes.append(data)

        stream.writer._transport.write = observe
        with self.attach(workflow, stream):
            result = await self.dispatch(client, approval)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(outcomes, [sqlite3.SQLITE_BUSY])
        self.assertTrue(stream.socket_writes)
        with closing(sqlite3.connect(self.database, timeout=0)) as rival:
            rival.execute("BEGIN IMMEDIATE")

        approval = await self.consent(client, await self.preview(client, staged))
        blocked = ObservedStream(gate="write")
        key = self.key()
        with self.attach(workflow, blocked):
            send = asyncio.create_task(self.dispatch(client, approval, key))
            try:
                await asyncio.wait_for(blocked.ready.wait(), 3)
                with closing(sqlite3.connect(self.database, timeout=0)) as rival:
                    rival.execute("BEGIN IMMEDIATE")
                    blocked.release()
                    response = await send
                    self.assertEqual(response.status_code, 503)
            finally:
                blocked.release()
                await send
        self.assertEqual(blocked.socket_writes, [])
        restarted, _ = await self.open()
        self.assertEqual(
            (await self.dispatch(restarted, approval, key)).status_code, 200
        )
        self.assertEqual((await self.dispatch(restarted, approval)).status_code, 409)

    async def test_closure_partial_submission_and_cancellation_are_single_use(self):
        client, workflow = await self.open()
        staged = await self.stage_fixture(client)
        approval = await self.consent(client, await self.preview(client, staged))
        stream = ObservedStream()

        def fail_after_prefix(data):
            stream.socket_writes.append(data[:3])
            raise OSError("disposable-simulated-transport-error")

        stream.writer._transport.write = fail_after_prefix
        key = self.key()
        with self.attach(workflow, stream):
            result = await self.dispatch(client, approval, key)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(stream.socket_writes, [b"POS"])
        self.assertEqual(len(stream.dials), 1)
        self.assertNotIn("disposable-simulated-transport-error", result.text)
        self.assertEqual(result.json()["ai"]["attempts"][-1]["send_outcome"], "unknown")
        self.assertEqual((await self.dispatch(client, approval, key)).status_code, 200)
        self.assertEqual((await self.dispatch(client, approval)).status_code, 409)

        approval = await self.consent(client, await self.preview(client, staged))
        stopped = ObservedStream(gate="write")
        with self.attach(workflow, stopped):
            task = asyncio.create_task(self.dispatch(client, approval))
            try:
                await asyncio.wait_for(stopped.ready.wait(), 3)
            finally:
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
        self.assertEqual(stopped.socket_writes, [])
        self.assertEqual((await self.dispatch(client, approval)).status_code, 409)

    async def test_closure_post_submit_revocation_withholds_proposal(self):
        submitted, finish = asyncio.Event(), asyncio.Event()

        async def provider(request):
            submitted.set()
            await finish.wait()
            return envelope([row])

        client, _ = await self.open(provider)
        staged = await self.stage_fixture(client)
        row = self.proposed_row(staged)
        approval = await self.consent(client, await self.preview(client, staged))
        pending = asyncio.create_task(self.dispatch(client, approval))
        try:
            await asyncio.wait_for(submitted.wait(), 3)
            await self.consent(client, approval, "revoke")
        finally:
            finish.set()
            result = await pending
        self.assertEqual(result.status_code, 200)
        attempt = result.json()["ai"]["attempts"][-1]
        self.assertEqual(attempt["status"], "consent-revoked")
        self.assertEqual(attempt["send_outcome"], "submitted-or-partial")
        self.assertEqual(attempt["suggestions"], [])
        self.assertEqual(
            result.json()["audit"]["criteria"], staged["audit"]["criteria"]
        )

    async def test_closure_migration_rollback_preserves_reviews_artifacts_and_keys(
        self,
    ):
        client, _ = await self.open(lambda request: envelope([row]))
        staged = await self.stage_fixture(client)
        row = self.proposed_row(staged)
        with closing(sqlite3.connect(self.database)) as db:
            old_graph = db.execute("SELECT state, integrity FROM audit").fetchone()
        await self.open()
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(
                old_graph, db.execute("SELECT state, integrity FROM audit").fetchone()
            )
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (1,))
        self.assertEqual((await self.export(client))["schema_version"], 2)

        report = b'<testsuite><testcase name="g5c-provenance"/></testsuite>'
        upload = await self.send(
            client,
            "report",
            {
                "baseline": staged["current"],
                "version": staged["version"],
                "source": "g5c.xml",
                "content": base64.b64encode(report).decode(),
            },
            self.key(),
        )
        self.assertEqual(upload.status_code, 200)
        active = upload.json()
        approved = await self.consent(client, await self.preview(client, active))
        sent = (await self.dispatch(client, approved)).json()
        suggestion = sent["ai"]["attempts"][-1]["suggestions"][0]
        reviewed = await self.command(
            client,
            sent,
            "review_ai",
            {
                "suggestion_id": suggestion["id"],
                "decision": "confirm",
                "rationale": "Reviewed the pinned span.",
            },
        )
        self.assertEqual(reviewed.status_code, 200)
        await self.revise(client, reviewed.json())
        historical = await self.export(client, staged["current"])
        self.assertEqual(historical["schema_version"], 3)
        self.assertEqual((await self.export(client))["schema_version"], 2)
        details = historical["ai_activity"][-1]
        self.assertEqual(details["authorization"], "historical")
        self.assertEqual(details["reviews"][0]["start_byte"], row["start_byte"])
        self.assertIsNotNone(details["approval_deadline"])

        with closing(sqlite3.connect(self.database)) as db, db:
            document = json.loads(db.execute("SELECT state FROM audit").fetchone()[0])
            self.assertEqual((document["graph_schema"], document["ai_schema"]), (2, 1))
            for record in document["ai_attempts"][1:]:
                record[:] = [
                    entry
                    for entry in record
                    if entry[0] not in ("approval_deadline", "send_outcome")
                ]
            core = document["record"]
            draft = json.dumps(
                [*core, document["ai_attempts"]], separators=(",", ":")
            ).encode()
            db.execute(
                "UPDATE audit SET state=?,integrity=?",
                (draft, hashlib.sha256(draft).hexdigest()),
            )
            db.execute("PRAGMA user_version=1")

        def persisted():
            with closing(sqlite3.connect(self.database)) as db:
                return tuple(
                    db.execute(query).fetchall()
                    for query in (
                        "PRAGMA user_version",
                        "SELECT state,integrity FROM audit",
                        "SELECT * FROM artifacts ORDER BY digest",
                        "SELECT * FROM operations ORDER BY operation,key",
                    )
                )

        old = persisted()
        self.assertTrue(old[2])
        with (
            patch.object(
                LocalWorkflow, "_before_commit", side_effect=sqlite3.OperationalError
            ),
            self.assertRaises(sqlite3.OperationalError),
        ):
            await self.open()
        self.assertEqual(persisted(), old)
        restarted, _ = await self.open()
        recovered = await self.export(restarted, staged["current"])
        self.assertEqual(persisted()[0], [(2,)])
        self.assertEqual(persisted()[2:], old[2:])
        for field in ("criteria", "baseline", "links", "reports", "revision_history"):
            self.assertEqual(recovered[field], historical[field])
        restored = recovered["ai_activity"][-1]
        self.assertIsNone(restored["approval_deadline"])
        self.assertEqual(restored["send_outcome"], "unknown")
        for field in (
            "decision",
            "endpoint_digest",
            "payload_digest",
            "reviews",
            "status",
        ):
            self.assertEqual(restored[field], details[field])


def load_tests(loader, suite, pattern):
    return unittest.TestSuite(
        [
            loader.loadTestsFromTestCase(TransportChecks),
            unittest.TestSuite(
                ClosureWorkflow(name)
                for name in loader.getTestCaseNames(ClosureWorkflow)
                if name.startswith("test_closure_")
            ),
        ]
    )


if __name__ == "__main__":
    unittest.main()
