"""Independent SG-05I-G5R review oracles. Every provider stream is socket-free."""

import asyncio
import base64
import hashlib
import importlib.util
import io
import json
import logging
import os
import sqlite3
import sys
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpcore
import httpx
from anyio._backends._asyncio import SocketStream

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from test_local_workflow import NODE, LocalWorkflowHarness, fixture_git_command

from specguard.ai_payload import Rejected
from specguard.app import create_app
from specguard.groq import GroqExchange
from specguard.groq_https import _PinnedHTTPS
from specguard.local_workflow import LocalWorkflow
from specguard.session import IDLE_SECONDS

DESTINATION = "https://api.groq.com/openai/v1/chat/completions"
PRE_G5 = "f5d64cecfb8a2f23a2af1c49e5706202e008d127"
PIN = "192.0.0.9"  # Simulated peer, never dialed.
BEARER = "g5r-bearer-canary.20261201.Q7"
TARGET = "SG-R071-AC01"
SPEC = (
    b"## SG-R071\nExport content.\n"
    b"### SG-R071-AC01\nThe route includes an audit label.\n"
)
QUOTE = "    return {'label': 'review-only'}"
SOURCE = (
    "from fastapi import APIRouter\nrouter = APIRouter()\n"
    "@router.get('/independent')\ndef independent():\n"
    + QUOTE
    + "\nraise RuntimeError('source must stay inert')\n"
)
FIXTURES = {
    "api_token": "sk-synth-G5rTokenReviewQ7Z2",
    "password_assignment": "password=G5rPasswordReviewQ7",
    "private_key": "-----BEGIN PRIVATE KEY----- G5rPemReviewQ7",
}


def envelope(rows, **message):
    return httpx.Response(
        200,
        json={
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {
                        "role": "assistant",
                        "content": json.dumps(
                            {"schema": "specguard-trace-v1", "proposals": rows}
                        ),
                        **message,
                    },
                }
            ]
        },
    )


def route_artifact(view, path):
    return next(
        row
        for row in view["artifacts"]
        if row["kind"] == "fastapi-route" and row["span"]["source"]["path"] == path
    )


class ObservedStream(httpcore.AsyncNetworkStream):
    """Fake TLS, real AnyIO write scheduling, and an inert raw write collector."""

    def __init__(self, *, gate=None, reply=None):
        self.gate = gate
        self.ready = asyncio.Event()
        self.resume_tls = asyncio.Event()
        self.writable = asyncio.Event()
        if gate != "write":
            self.writable.set()
        self.socket_writes = []
        self.dials = []
        self.tls = None
        self.reply = reply or b"HTTP/1.1 503 Unavailable\r\nContent-Length: 0\r\n\r\n"
        self.writer = SocketStream(
            SimpleNamespace(write=self.socket_writes.append),
            SimpleNamespace(write_event=self.writable, exception=None),
        )

    async def start_tls(self, ssl_context, server_hostname=None, timeout=None):
        self.tls = SimpleNamespace(
            context=ssl_context,
            server_hostname=server_hostname,
            selected_alpn_protocol=lambda: "http/1.1",
        )
        if self.gate == "tls":
            self.ready.set()
            await self.resume_tls.wait()
        return self

    async def write(self, data, timeout=None):
        if not self.socket_writes and self.gate == "write":
            self.ready.set()
        await self.writer.send(data)

    async def read(self, max_bytes, timeout=None):
        reply, self.reply = self.reply, b""
        return reply

    async def aclose(self):
        pass

    def get_extra_info(self, info):
        return {"ssl_object": self.tls, "server_addr": (PIN, 443)}.get(info)

    def release(self):
        self.resume_tls.set()
        self.writable.set()


class IndependentAI(LocalWorkflowHarness):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        repo = self.root / "repo"
        (repo / "independent.py").write_bytes(SOURCE.encode())
        for name, marker in FIXTURES.items():
            source = SOURCE.replace("/independent", "/" + name) + "# " + marker + "\n"
            (repo / (name + ".py")).write_bytes(source.encode())
        fixture_git_command(repo, "add", ".")
        fixture_git_command(
            repo, "commit", "--no-verify", "--no-gpg-sign", "-qm", "G5R"
        )
        self.original_pin = self.commit
        self.commit = fixture_git_command(repo, "rev-parse", "HEAD").decode()
        self.time = 100.0
        self.serial = 0

    def key(self):
        self.serial += 1
        return f"g5r-{self.serial}"

    async def open(self, handler=None, *, enabled=True, database=None, login=True):
        codes = []
        workflow = LocalWorkflow(
            database or self.database,
            self.repository,
            (self.original_pin, self.commit),
            Path(NODE),
            ai_preview=enabled,
            ai_environment={"GROQ_API_KEY": BEARER},
            groq_test_handler=handler,
        )
        app = create_app(
            self.addr, codes.append, workflow=workflow, clock=lambda: self.time
        )
        lifetime = app.router.lifespan_context(app)
        await lifetime.__aenter__()
        self.addAsyncCleanup(lifetime.__aexit__, None, None, None)
        client = await self.session(app)
        if login:
            await self.bootstrap(client, codes[0])
        return client, workflow

    async def view(self, client, baseline=None):
        result = await self.send(client, "view", {"baseline": baseline})
        self.assertEqual(result.status_code, 200)
        return result.json()

    async def stage_fixture(self, client, former=None):
        data = self.stage(
            SPEC if former is None else SPEC.replace(b"audit label", b"audit owner")
        )
        if former:
            data.update(baseline=former["current"], version=former["version"])
        result = await self.send(client, "stage", data, self.key())
        self.assertEqual(result.status_code, 200)
        return result.json()

    async def command(self, client, view, action, args):
        return await self.send(
            client,
            "apply",
            {
                "baseline": view["current"],
                "version": view["version"],
                "operation_name": action,
                "arguments": args,
            },
            self.key(),
        )

    async def preview(self, client, view, path="independent.py"):
        artifact = route_artifact(view, path)
        result = await self.command(
            client,
            view,
            "preview_ai",
            {"target_id": TARGET, "artifact_id": artifact["id"]},
        )
        self.assertEqual(result.status_code, 200)
        return result.json()

    async def consent(self, client, view, action="approve"):
        result = await self.command(
            client,
            view,
            "consent_ai",
            {"preview_id": view["ai"]["preview"]["id"], "action": action},
        )
        self.assertEqual(result.status_code, 200)
        return result.json()

    async def dispatch(self, client, view, key=None):
        return await self.send(
            client,
            "ai-dispatch",
            {
                "baseline": view["current"],
                "version": view["version"],
                "preview_id": view["ai"]["preview"]["id"],
            },
            key or self.key(),
        )

    async def export(self, client, baseline=None):
        result = await self.send(client, "export", {"baseline": baseline})
        self.assertEqual(result.status_code, 200)
        return json.loads(result.json()["export"])

    async def revise(self, client, older):
        proposal = await self.stage_fixture(client, older)
        result = await self.command(
            client,
            proposal,
            "decide_revision",
            {
                "proposal": proposal["revision_proposals"][-1]["id"],
                "decision": "approve",
                "classification": "semantic",
                "rationale": "Changed the expected field.",
                "lineage": {},
            },
        )
        self.assertEqual(result.status_code, 200)
        return result.json()

    def attach(self, workflow, stream):
        workflow.ai.exchange = GroqExchange(
            workflow.ai.wire, lambda handoff: _PinnedHTTPS(PIN, handoff)
        )

        async def dial(_backend, host, port, **options):
            stream.dials.append((host, port))
            self.assertEqual((host, port), (PIN, 443))
            return stream

        return patch.object(httpcore.AnyIOBackend, "connect_tcp", dial)

    async def observe_race(self, gate, change):
        database = self.root / f"{gate}-{change}.db"
        client, workflow = await self.open(database=database)
        stream = ObservedStream(gate=gate)
        with self.attach(workflow, stream):
            staged = await self.stage_fixture(client)
            approved = await self.consent(client, await self.preview(client, staged))
            send = asyncio.create_task(self.dispatch(client, approved))
            try:
                await asyncio.wait_for(stream.ready.wait(), 5)
                if change == "revoke":
                    await self.consent(client, approved, "revoke")
                elif change == "session":
                    revoked = await client.delete(
                        "/api/v1/session", headers={"origin": self.addr.origin}
                    )
                    self.assertEqual(revoked.status_code, 204)
                elif change == "expiry":
                    self.time += IDLE_SECONDS
                elif change == "revision":
                    await self.revise(client, staged)
                elif change == "integrity":
                    with closing(sqlite3.connect(database)) as db, db:
                        db.execute(
                            "UPDATE audit SET state=?", (b"invalid-review-state",)
                        )
            finally:
                stream.release()
                response = await send
        self.assertIn(response.status_code, (200, 403, 422))
        self.assertTrue(
            not stream.socket_writes,
            f"{change}: {len(stream.socket_writes)} writes after the {gate} barrier",
        )

    def proposed_row(self, view):
        artifact = route_artifact(view, "independent.py")
        offset = SOURCE.index(QUOTE)
        return {
            "target_id": TARGET,
            "artifact_id": artifact["id"],
            "path": "independent.py",
            "start_byte": offset,
            "end_byte": offset + len(QUOTE),
            "quote": QUOTE,
            "rationale": "The synthetic marker labels the result.",
            "uncertainty": "low",
        }

    async def test_pre_handoff_invalidation(self):
        for change in ("revoke", "expiry", "session", "revision"):
            with self.subTest(change=change):
                await self.observe_race("tls", change)

    async def test_invalidation_while_raw_write_is_backpressured(self):
        for change in ("revoke", "expiry", "session", "revision"):
            with self.subTest(change=change):
                await self.observe_race("write", change)

    async def test_final_reservation_requires_a_valid_persisted_graph(self):
        await self.observe_race("tls", "integrity")

    async def test_debug_traces_withhold_tainted_response_headers(self):
        stream = ObservedStream(
            reply=(
                b"HTTP/1.1 307 Temporary Redirect\r\nContent-Length: 0\r\n"
                b"Location: https://redirect.invalid/?token="
                + BEARER.encode()
                + b"\r\n\r\n"
            )
        )
        client, workflow = await self.open()
        with self.attach(workflow, stream):
            staged = await self.stage_fixture(client)
            approved = await self.consent(client, await self.preview(client, staged))
            logger = logging.getLogger("httpcore")
            messages = io.StringIO()
            handler = logging.StreamHandler(messages)
            level, propagate = logger.level, logger.propagate
            logger.addHandler(handler)
            logger.setLevel(logging.DEBUG)
            logger.propagate = False
            try:
                response = await self.dispatch(client, approved)
            finally:
                logger.removeHandler(handler)
                logger.setLevel(level)
                logger.propagate = propagate
        self.assertEqual(
            response.json()["ai"]["attempts"][-1]["status"], "provider-redirect"
        )
        self.assertEqual(stream.dials, [(PIN, 443)])
        self.assertTrue(BEARER not in response.text, "response leaked synthetic bearer")
        self.assertTrue(
            BEARER not in messages.getvalue(),
            "dependency debug logs exposed the synthetic response canary",
        )

    async def test_process_environment_cannot_enable_tls_key_logging(self):
        self.assertFalse(
            sys.flags.ignore_environment, "run this oracle without -E or -I"
        )
        filename = self.root / "unexpected-tls-secrets.log"
        with patch.dict(os.environ, {"SSLKEYLOGFILE": str(filename)}):
            transport = _PinnedHTTPS(PIN, lambda request: None)
            await transport.aclose()
            del transport
        self.assertFalse(
            filename.exists(), "ambient SSLKEYLOGFILE created a TLS key-log sink"
        )

    async def test_denied_routes_do_not_receive_request_body(self):
        client, _ = await self.open(login=False)
        for route in ("view", "export", "apply", "ai-dispatch"):
            with self.subTest(route=route):

                async def content():
                    self.fail("denied route received a body")
                    yield b"{}"

                result = await client.post(
                    "/api/v1/workflow/" + route,
                    headers={
                        "origin": self.addr.origin,
                        "content-length": "2",
                        "content-type": "application/json",
                        "idempotency-key": self.key(),
                    },
                    content=content(),
                )
                self.assertEqual(result.status_code, 403)
        disabled, _ = await self.open(enabled=False)
        staged = await self.stage_fixture(disabled)
        artifact = route_artifact(staged, "independent.py")
        result = await self.command(
            disabled,
            staged,
            "preview_ai",
            {"target_id": TARGET, "artifact_id": artifact["id"]},
        )
        self.assertEqual(result.json()["code"], "ai-disabled")

    async def test_rollback_replay_does_not_resend_a_consumed_approval(self):
        captures = []

        def provider(request):
            captures.append(request)
            return envelope([row])

        client, workflow = await self.open(provider)
        staged = await self.stage_fixture(client)
        row = self.proposed_row(staged)
        approved = await self.consent(client, await self.preview(client, staged))
        key = self.key()
        with patch.object(
            workflow, "_before_commit", side_effect=sqlite3.OperationalError
        ):
            self.assertEqual(
                (await self.dispatch(client, approved, key)).status_code, 503
            )
            self.assertEqual(captures, [])
        with patch.object(
            workflow, "_before_commit", side_effect=[None, sqlite3.OperationalError]
        ):
            self.assertEqual(
                (await self.dispatch(client, approved, key)).status_code, 503
            )
        self.assertEqual(len(captures), 1)
        restarted, _ = await self.open(provider)
        observed = await self.dispatch(restarted, approved, key)
        self.assertEqual(observed.status_code, 200)
        attempt = observed.json()["ai"]["attempts"][-1]
        self.assertEqual(
            (attempt["status"], attempt["suggestions"]), ("interrupted", [])
        )
        self.assertEqual((await self.dispatch(restarted, approved)).status_code, 409)
        self.assertEqual(len(captures), 1)
        audit = await self.export(restarted)
        self.assertEqual(audit["criteria"], staged["audit"]["criteria"])
        self.assertEqual(audit["ai_activity"][-1]["status"], "outcome-unavailable")

    async def test_reader_compatibility_and_schema_markers(self):
        import specguard

        names = ("local_audit", "local_workflow")
        modules = {}
        for name in names:
            module_name = f"specguard.{name}"
            source = fixture_git_command(ROOT, "show", f"{PRE_G5}:specguard/{name}.py")
            path = self.root / f"pre_g5_{name}.py"
            path.write_bytes(source)
            spec = importlib.util.spec_from_file_location(module_name, path)
            module = importlib.util.module_from_spec(spec)
            with (
                patch.dict(sys.modules, {**modules, module_name: module}),
                patch.object(
                    specguard, "local_audit", modules.get("specguard.local_audit")
                ),
            ):
                spec.loader.exec_module(module)
            modules[module_name] = module
        original_workflow = modules["specguard.local_workflow"]
        old = original_workflow.LocalWorkflow(
            self.database, self.repository, (self.original_pin, self.commit), Path(NODE)
        )
        staged = old.perform(
            "stage", json.dumps(self.stage(SPEC)).encode(), self.key(), lambda: True
        )
        old_export = old.perform("export", b'{"baseline":null}', None, lambda: True)
        old_export = json.loads(old_export["export"])
        client, _ = await self.open()
        self.assertEqual(
            (await self.view(client))["audit"]["baseline"], staged["audit"]["baseline"]
        )
        approved = await self.consent(client, await self.preview(client, staged))
        with self.assertRaises(original_workflow.WorkflowFailure) as refused:
            old.perform("view", b'{"baseline":null}', None, lambda: True)
        self.assertEqual(refused.exception.status, 422)
        fresh, _ = await self.open(enabled=False)
        report = await self.export(fresh)
        self.assertEqual(await self.export(fresh, approved["current"]), report)
        self.assertEqual(report["criteria"], old_export["criteria"])
        self.assertEqual(report["revision_history"], old_export["revision_history"])
        self.assertIn("ai_activity", report)
        self.assertNotEqual(
            report["schema_version"],
            old_export["schema_version"],
            "AI-bearing and legacy exports share a format identifier",
        )

    async def test_prepared_headers_cannot_be_substituted(self):
        captures = []

        def provider(request):
            captures.append(request)
            return envelope([])

        client, _ = await self.open(provider)
        staged = await self.stage_fixture(client)
        build = httpx.AsyncClient.build_request
        for field, value in (
            ("host", "redirect.invalid"),
            ("authorization", "Bearer another-g5r-value"),
            ("content-type", "text/plain"),
            ("user-agent", "g5r-substituted"),
            ("connection", "upgrade"),
        ):
            with self.subTest(field=field):
                captures.clear()
                approved = await self.consent(
                    client, await self.preview(client, staged)
                )

                def substitute(
                    client_, method, url, field=field, value=value, **kwargs
                ):
                    request = build(client_, method, url, **kwargs)
                    if str(request.url) == DESTINATION:
                        request.headers[field] = value
                    return request

                with patch.object(httpx.AsyncClient, "build_request", substitute):
                    response = await self.dispatch(client, approved)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    len(captures), 0, f"{field} substitution reached capture"
                )

    async def test_exact_capture_independent_success_rejections_review_and_history(
        self,
    ):
        captures = []

        def provider(request):
            captures.append(request)
            return envelope(
                [
                    row,
                    {**row, "target_id": "SG-R999-AC99"},
                    {**row, "path": "imaginary.py"},
                    {**row, "end_byte": 999_999},
                ]
            )

        client, _ = await self.open(provider)
        staged = await self.stage_fixture(client)
        verdicts, links = staged["audit"]["criteria"], staged["audit"]["links"]
        row = self.proposed_row(staged)
        preview = await self.preview(client, staged)
        shown = preview["ai"]["preview"]
        self.assertEqual(shown["endpoint"], DESTINATION)
        self.assertEqual(shown["model"], "openai/gpt-oss-120b")
        self.assertEqual(
            shown["digest"], hashlib.sha256(shown["payload"].encode()).hexdigest()
        )
        content = json.loads(json.loads(shown["payload"])["messages"][1]["content"])
        self.assertEqual(len(content["excerpts"]), 1)
        excerpt = content["excerpts"][0]
        self.assertEqual(excerpt["path"], "independent.py")
        self.assertEqual(
            excerpt["text"], SOURCE[excerpt["start_byte"] : excerpt["end_byte"]]
        )
        declined = await self.consent(client, preview, "decline")
        self.assertEqual((await self.dispatch(client, declined)).status_code, 409)
        self.assertEqual(captures, [])
        approved = await self.consent(client, await self.preview(client, staged))
        key = self.key()
        success = (await self.dispatch(client, approved, key)).json()
        self.assertEqual(len(captures), 1)
        self.assertEqual(
            (captures[0].method, str(captures[0].url)), ("POST", DESTINATION)
        )
        self.assertEqual(captures[0].content, shown["payload"].encode())
        self.assertEqual(captures[0].headers["authorization"], "Bearer " + BEARER)
        self.assertTrue(BEARER.encode() not in captures[0].content)
        attempt = success["ai"]["attempts"][-1]
        self.assertEqual(
            attempt["rejections"],
            ["unknown-target", "unknown-artifact", "invalid-span"],
        )
        (suggestion,) = attempt["suggestions"]
        self.assertEqual(
            (suggestion["provenance"], suggestion["state"]),
            ("inferred", "awaiting-review"),
        )
        self.assertEqual(
            (suggestion["start_byte"], suggestion["end_byte"]),
            (row["start_byte"], row["end_byte"]),
        )
        self.assertEqual(
            (success["audit"]["criteria"], success["audit"]["links"]), (verdicts, links)
        )
        restarted, _ = await self.open(provider)
        self.assertEqual(
            (await self.dispatch(restarted, approved, key)).status_code, 200
        )
        self.assertEqual((await self.dispatch(restarted, approved)).status_code, 409)
        self.assertEqual(len(captures), 1)
        reopened = await self.view(restarted)
        self.assertEqual(reopened["ai"]["attempts"][-1]["suggestions"], [suggestion])
        args = {
            "suggestion_id": suggestion["id"],
            "decision": "confirm",
            "rationale": "I inspected the pinned handler.",
        }
        invalid = await self.command(
            restarted, reopened, "review_ai", {**args, "rationale": BEARER}
        )
        self.assertGreaterEqual(invalid.status_code, 400)
        reviewed = await self.command(restarted, reopened, "review_ai", args)
        self.assertEqual(reviewed.status_code, 200)
        self.assertEqual(len(reviewed.json()["audit"]["links"]), len(links) + 1)
        newer = await self.revise(restarted, reviewed.json())
        stale = await self.command(restarted, newer, "review_ai", args)
        self.assertEqual(stale.status_code, 409)
        exported = await self.export(restarted, staged["current"])
        record = exported["ai_activity"][-1]
        self.assertEqual(
            (record["decision"], record["payload_digest"], record["endpoint"]),
            ("approve", shown["digest"], DESTINATION),
        )
        (review,) = record["reviews"]
        self.assertEqual(
            (review["state"], review["target"], review["review"]["rationale"]),
            ("confirmed", suggestion["target"], args["rationale"]),
        )
        self.assertTrue(BEARER not in json.dumps(exported))
        self.assert_disk_clean(BEARER)

    async def test_covered_classes_fail_closed_and_fallback(self):
        captures = []
        replies = iter(
            [
                httpx.Response(200, json={"choices": []}),
                httpx.Response(429),
                httpx.Response(200, content=b"x" * (1024**2 + 1)),
                envelope([], tool_calls=[{"type": "function"}]),
                TimeoutError(BEARER),
                httpx.Response(307, headers={"location": "https://redirect.invalid/"}),
                RuntimeError(BEARER),
                None,
            ]
        )

        def provider(request):
            captures.append(request.content)
            if len(captures) <= len(FIXTURES):
                return envelope([])
            response = next(replies)
            if isinstance(response, Exception):
                raise response
            if response is None:
                return envelope([{**row, "target_id": "SG-R999-AC99"}])
            return response

        client, _ = await self.open(provider)
        staged = await self.stage_fixture(client)
        row = self.proposed_row(staged)
        reader = sqlite3.connect(self.database)
        self.addCleanup(reader.close)
        reader.execute("BEGIN")
        reader.execute("SELECT integrity FROM audit").fetchone()
        for index, (name, secret) in enumerate(FIXTURES.items(), 1):
            preview = await self.preview(client, staged, name + ".py")
            shown = preview["ai"]["preview"]
            self.assertIn(name, shown["redacted_classes"])
            self.assertTrue(secret not in shown["payload"])
            approved = await self.consent(client, preview)
            response = await self.dispatch(client, approved)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(secret.encode() not in captures[index - 1])
        expected = {
            "invalid-response",
            "provider-status",
            "response-limit",
            "provider-timeout",
            "provider-redirect",
            "transport-failed",
            "no-valid-proposals",
        }
        results = set()
        for _ in range(8):
            approved = await self.consent(client, await self.preview(client, staged))
            response = await self.dispatch(client, approved)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(BEARER not in response.text)
            outcome = response.json()
            attempt = outcome["ai"]["attempts"][-1]
            self.assertEqual(attempt["suggestions"], [])
            self.assertEqual(outcome["audit"]["criteria"], staged["audit"]["criteria"])
            results.add(attempt["status"])
        self.assertEqual(results, expected)
        self.assertEqual(len(captures), 11)
        with patch(
            "specguard.ai_payload.inspect_output_secrets",
            side_effect=RuntimeError(BEARER),
        ):
            withheld = await self.preview(client, staged)
        self.assertEqual(withheld["ai"]["state"], "inspection-incomplete")
        self.assertIsNone(withheld["ai"]["preview"])
        self.assertEqual(len(captures), 11)
        approved = await self.consent(client, await self.preview(client, staged))
        with patch(
            "specguard.groq.validate_request_payload",
            side_effect=Rejected("unsafe-content"),
        ):
            failure = await self.dispatch(client, approved)
        self.assertEqual(
            failure.json()["ai"]["attempts"][-1]["status"], "unsafe-content"
        )
        self.assertEqual(len(captures), 11)
        report = (
            b'<testsuite><testcase name="trail"><system-out>'
            + ("\n".join(FIXTURES.values()).encode() + b"\n")
            + b"</system-out></testcase></testsuite>"
        )
        result = await self.send(
            client,
            "report",
            {
                "baseline": staged["current"],
                "version": staged["version"],
                "source": "local",
                "content": base64.b64encode(report).decode(),
            },
            self.key(),
        )
        self.assertEqual(result.status_code, 200)
        restored, _ = await self.open(enabled=False)
        reopened = await self.view(restored)
        self.assertEqual(reopened["audit"]["criteria"], staged["audit"]["criteria"])
        artifact = self.proposed_row(staged)["artifact_id"]
        manual = await self.command(
            restored,
            reopened,
            "manual_trace",
            {
                "target": TARGET,
                "artifact_id": artifact,
                "rationale": "Manual fallback.",
            },
        )
        self.assertEqual(manual.status_code, 200)
        serialized = json.dumps(await self.export(restored))
        self.assertTrue(self.database.with_name(self.database.name + "-wal").is_file())
        for canary in (*FIXTURES.values(), BEARER):
            self.assertTrue(canary not in serialized)
            self.assert_disk_clean(canary)

    def assert_disk_clean(self, canary):
        for path in self.root.glob("*.db*"):
            self.assertTrue(
                canary.encode() not in path.read_bytes(), f"canary reached {path.name}"
            )


if __name__ == "__main__":
    unittest.main()
