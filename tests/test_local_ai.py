import asyncio
import hashlib
import json
import sqlite3
import ssl
import sys
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import httpcore
import httpx
from test_groq_standard import (
    HOST,
    OPENSSL,
    certificate,
    fixture_route,
    receiver,
    reply,
)
from test_groq_tls_batch import queued_proactor
from test_local_workflow import GIT, NODE, SPEC, LocalWorkflowHarness

from specguard.__main__ import load_synthetic_profile
from specguard.app import create_app
from specguard.groq import ENDPOINT, MODEL, GroqExchange
from specguard.groq_https import production_groq_exchange
from specguard.local_workflow import LocalWorkflow
from specguard.local_workflow_records import decode, encode
from specguard.session import MAX_SECONDS

KEY = "synthetic-fixture-credential"


def provider_reply(request, rationale="Fixture suggestion"):
    context = json.loads(json.loads(request.content)["messages"][1]["content"])
    excerpt = context["excerpts"][0]
    row = {
        "span_id": excerpt["span_id"],
        "rationale": rationale,
        "uncertainty": "medium",
    }
    content = json.dumps({"schema": "specguard-trace-spans-v1", "proposals": [row]})
    return httpx.Response(
        200,
        json={
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {"role": "assistant", "content": content},
                }
            ]
        },
    )


class LocalAITests(LocalWorkflowHarness):
    async def open(self, **options):
        codes = []
        clock = options.pop("clock", None)
        app = create_app(
            self.addr,
            codes.append,
            workflow=self.workflow(**options),
            **({"clock": clock} if clock else {}),
        )
        lifetime = app.router.lifespan_context(app)
        await lifetime.__aenter__()
        self.addAsyncCleanup(lifetime.__aexit__, None, None, None)
        client = await self.session(app)
        return client, codes[-1]

    async def prepare(self, client, view, key="preview", artifact=None):
        artifact = artifact or next(
            row["id"] for row in view["artifacts"] if row["kind"] == "fastapi-route"
        )
        reply = await self.apply(
            client,
            view,
            "preview_ai",
            {
                "target_id": "SG-R001-AC01",
                "artifact_id": artifact,
            },
            key,
        )
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    async def apply(self, client, view, name, arguments, key):
        return await self.send(
            client,
            "apply",
            {
                "baseline": view["current"],
                "version": view["version"],
                "operation_name": name,
                "arguments": arguments,
            },
            key,
        )

    async def consent(self, client, view, action, key=None):
        reply = await self.apply(
            client,
            view,
            "consent_ai",
            {
                "preview_id": view["ai"]["preview"]["id"],
                "action": action,
            },
            key or action,
        )
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    async def dispatch(self, client, view, key="send"):
        return await self.send(
            client,
            "ai-dispatch",
            {
                "baseline": view["current"],
                "version": view["version"],
                "preview_id": view["ai"]["preview"]["id"],
            },
            key,
        )

    async def test_launcher_live_opt_in_is_denied_before_credential_or_store_access(
        self,
    ):
        profile = self.root / "profile.json"
        values = {
            "database": str(self.database),
            "repository": str(self.root / "repo"),
            "git": GIT,
            "node": NODE,
            "commits": [self.commit],
            "ai_preview": True,
            "ai_live": True,
        }
        environment = Mock()
        profile.write_text(json.dumps(values), encoding="utf-8")
        with (
            patch("specguard.__main__.os", SimpleNamespace(environ=environment)),
            patch("specguard.groq_standard.StandardGroqExchange") as factory,
            self.assertRaisesRegex(ValueError, "not authorized"),
        ):
            load_synthetic_profile(profile)
        environment.get.assert_not_called()
        factory.assert_not_called()
        self.assertFalse(self.database.exists())

        profile.write_text(
            json.dumps(
                {
                    key: value
                    for key, value in values.items()
                    if not key.startswith("ai_")
                }
            ),
            encoding="utf-8",
        )
        with patch("specguard.__main__.os", SimpleNamespace(environ=environment)):
            default = load_synthetic_profile(profile)
        self.assertFalse(default.ai.enabled)
        self.assertIsNone(default.ai.exchange)
        environment.get.assert_not_called()

        for override in (
            {"ai_preview": False},
            {"ai_live": 1},
            {"ai_live_peer": "192.0.0.9"},
        ):
            with self.subTest(override=override):
                profile.write_text(json.dumps(values | override), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Invalid local"):
                    load_synthetic_profile(profile)
        with self.assertRaisesRegex(ValueError, "Invalid local AI profile"):
            self.workflow(
                ai_preview=True, ai_live=True, groq_test_handler=provider_reply
            )

    @unittest.skipUnless(
        sys.platform == "win32"
        and sys.version_info[:3] == (3, 12, 7)
        and ssl.OPENSSL_VERSION_INFO == (3, 0, 0, 15, 0),
        "pinned Windows backend",
    )
    async def test_current_authority_at_request_bearing_batch(self):
        for change in ("allow", "revoke", "expiry", "session", "revision", "corrupt"):
            with self.subTest(change=change):
                await self.check_batch_authority(change)

    async def check_batch_authority(self, change):
        self.database = self.root / f"batch-{change}.db"
        with (
            patch("specguard.groq_https._DISPATCH_APPROVED", True),
            patch("specguard.groq_https._APPROVED_GROQ_ADDRESS", "192.0.0.9"),
        ):
            workflow = self.workflow(
                ai_preview=True, ai_environment={"GROQ_API_KEY": KEY}
            )
            workflow.ai.transport = "groq-https"
            workflow.ai.exchange = production_groq_exchange(
                workflow.ai.wire, approved_address="192.0.0.9"
            )
        now = [100.0]
        with patch.object(self, "workflow", return_value=workflow):
            client, code = await self.open(clock=lambda: now[0])
        await self.bootstrap(client, code)
        stage = (await self.send(client, "stage", self.stage(), "stage")).json()
        self.assertEqual(stage["ai"]["mode"], "groq-https")
        self.assertTrue(stage["ai"]["dispatch_available"])
        approved = await self.consent(
            client, await self.prepare(client, stage), "approve"
        )
        self.assertEqual(approved["ai"]["attempts"][-1]["transport"], "groq-https")
        transport, protocol, raw = queued_proactor()
        self.addCleanup(transport._write_fut.cancel)
        encoded = asyncio.Event()

        def wrap(context, incoming, outgoing, *, server_hostname):
            def encode(data):
                self.assertTrue(data.startswith(b"POST "))
                outgoing.write(b"inert-request-batch")
                encoded.set()
                return len(data)

            return SimpleNamespace(
                context=context,
                server_hostname=server_hostname,
                selected_alpn_protocol=lambda: "http/1.1",
                do_handshake=lambda: None,
                write=encode,
                read=lambda _: b"HTTP/1.1 503 Unavailable\r\nContent-Length: 0\r\n\r\n",
            )

        with (
            patch.object(
                httpcore.AnyIOBackend, "connect_tcp", AsyncMock(return_value=raw)
            ),
            patch.object(raw, "get_extra_info", return_value=("192.0.0.9", 443)),
            patch.object(raw, "aclose", AsyncMock()),
            patch.object(ssl.SSLContext, "wrap_bio", wrap),
        ):
            task = asyncio.create_task(self.dispatch(client, approved))
            try:
                await asyncio.wait_for(encoded.wait(), 3)
                self.assertIsNone(transport._buffer)
                if change == "revoke":
                    await self.consent(client, approved, "revoke")
                elif change == "expiry":
                    now[0] += MAX_SECONDS
                elif change == "session":
                    result = await client.delete(
                        "/api/v1/session", headers={"origin": self.addr.origin}
                    )
                    self.assertEqual(result.status_code, 204)
                elif change == "revision":
                    proposed = (
                        await self.send(
                            client,
                            "stage",
                            {
                                **self.stage(
                                    SPEC.replace(b"required field", b"required fields")
                                ),
                                "baseline": stage["current"],
                                "version": stage["version"],
                            },
                            "revise",
                        )
                    ).json()
                    revised = await self.apply(
                        client,
                        proposed,
                        "decide_revision",
                        {
                            "proposal": proposed["revision_proposals"][0]["id"],
                            "decision": "approve",
                            "classification": "semantic",
                            "rationale": "Changed the required fields.",
                            "lineage": {},
                        },
                        "accept-revision",
                    )
                    self.assertEqual(revised.status_code, 200)
                elif change == "corrupt":
                    with closing(sqlite3.connect(self.database)) as db, db:
                        db.execute("UPDATE audit SET state=?", (b"damaged",))
            finally:
                protocol.write_event.set()
                result = await task
        if change == "allow":
            self.assertEqual(
                result.json()["ai"]["attempts"][-1]["send_outcome"],
                "submitted-or-partial",
            )
            self.assertEqual(transport._buffer, b"inert-request-batch")
            for field in ("criteria", "reports", "links", "verdict_history"):
                self.assertEqual(result.json()["audit"][field], stage["audit"][field])
            reopened, code = await self.open(ai_preview=True)
            await self.bootstrap(reopened, code)
            view = (await self.send(reopened, "view", {"baseline": None})).json()
            self.assertEqual(view["ai"]["mode"], "gated")
            self.assertIsNone(view["ai"]["preview"])
            self.assertEqual(view["ai"]["attempts"][-1]["transport"], "groq-https")
            export = (await self.send(reopened, "export", {"baseline": None})).json()
            activity = json.loads(export["export"])["ai_activity"][-1]
            self.assertEqual(activity["authorization"], "historical")
            self.assertEqual(activity["transport"], "groq-https")
            self.assertEqual(activity["send_outcome"], "submitted-or-partial")
            self.assertNotIn(KEY, export["export"])
        else:
            self.assertIn(result.status_code, (200, 403, 422))
            self.assertIsNone(transport._buffer)

    async def test_default_disabled_keeps_audit_available(self):
        client, code = await self.open()
        await self.bootstrap(client, code)
        stage = (await self.send(client, "stage", self.stage(), "stage")).json()
        self.assertIsNone(stage["ai"])
        blocked = await self.apply(
            client,
            stage,
            "preview_ai",
            {
                "target_id": "SG-R001-AC01",
                "artifact_id": stage["artifacts"][0]["id"],
            },
            "disabled",
        )
        self.assertEqual(blocked.json()["code"], "ai-disabled")
        self.assertEqual(
            (await self.send(client, "view", {"baseline": None})).json(), stage
        )

    @unittest.skipUnless(
        Path(OPENSSL).is_file(), "local fixture certificates require OpenSSL"
    )
    async def test_standard_qualification_scope_decline_review_reopen_and_single_use(
        self,
    ):
        scope = {
            "source": "synthetic",
            "commit": self.commit,
            "specification_sha256": hashlib.sha256(SPEC).hexdigest(),
        }
        client, code = await self.open(ai_preview=True, ai_scope=scope)
        await self.bootstrap(client, code)
        stage = (await self.send(client, "stage", self.stage(), "stage")).json()
        preview = (await self.prepare(client, stage))["ai"]["preview"]
        grant = (self.commit, scope["specification_sha256"], preview["digest"])
        with patch("specguard.groq_standard._APPROVED_QUALIFICATION", grant):
            with self.assertRaisesRegex(ValueError, "authorized synthetic profile"):
                self.workflow(
                    ai_preview=True, ai_live=True, ai_scope=scope | {"source": "public"}
                )
            with self.assertRaisesRegex(ValueError, "credential is unavailable"):
                self.workflow(ai_preview=True, ai_live=True, ai_scope=scope)
            client, code = await self.open(
                ai_preview=True,
                ai_live=True,
                ai_scope=scope,
                ai_environment={"GROQ_API_KEY": KEY},
            )
        await self.bootstrap(client, code)
        view = (await self.send(client, "view", {"baseline": None})).json()
        prepared = await self.prepare(client, view, "standard-preview")
        self.assertEqual(prepared["ai"]["source_scope"], "synthetic")
        self.assertTrue(prepared["ai"]["dispatch_available"])

        pem, context = certificate(self.root, HOST)
        captures = []

        def respond(body):
            suggestion = provider_reply(SimpleNamespace(content=body))
            return reply(b"200 OK", suggestion.content)

        async with receiver(context, respond, captures) as port:
            with fixture_route(port, pem):
                decline = await self.consent(client, prepared, "decline")
                self.assertGreaterEqual(
                    (await self.dispatch(client, decline, "declined-send")).status_code,
                    400,
                )
                self.assertEqual(captures, [])
                fresh = await self.prepare(client, decline, "fresh-preview")
                approved = await self.consent(client, fresh, "approve")
                result = await self.dispatch(client, approved)
                self.assertEqual(result.status_code, 200, result.text)
                completed = result.json()
                attempt = completed["ai"]["attempts"][-1]
                self.assertEqual(attempt["send_outcome"], "handed-off")
                self.assertEqual(attempt["transport"], "groq-https-standard")
                self.assertEqual(
                    captures[0][2], fresh["ai"]["preview"]["payload"].encode()
                )
                (suggestion,) = attempt["suggestions"]
                self.assertEqual(
                    (suggestion["provenance"], suggestion["state"]),
                    ("inferred", "awaiting-review"),
                )
                for key in ("criteria", "links", "reports", "verdict_history"):
                    self.assertEqual(completed["audit"][key], view["audit"][key])
                reviewed = await self.apply(
                    client,
                    completed,
                    "review_ai",
                    {
                        "suggestion_id": suggestion["id"],
                        "decision": "confirm",
                        "rationale": "Checked the proposed location against the fixture.",
                    },
                    "review-standard",
                )
                self.assertEqual(reviewed.status_code, 200, reviewed.text)
                fresh = await self.prepare(client, reviewed.json(), "spent-preview")
                self.assertFalse(fresh["ai"]["dispatch_available"])
                approved_again = await self.consent(
                    client, fresh, "approve", "another-approval"
                )
                blocked = await self.dispatch(client, approved_again, "another-send")
                self.assertEqual(blocked.json()["code"], "ai-qualification-spent")
                self.assertEqual(len(captures), 1)

        reopened, code = await self.open(ai_preview=True)
        await self.bootstrap(reopened, code)
        result = await self.send(reopened, "export", {"baseline": None})
        exported = result.json()["export"]
        activity = [
            row
            for row in json.loads(exported)["ai_activity"]
            if row["send_outcome"] == "handed-off"
        ]
        self.assertEqual(len(activity), 1)
        self.assertEqual(activity[0]["reviews"][0]["state"], "confirmed")
        self.assertNotIn(KEY, exported)

        backup = self.root / "restore.db"
        with (
            closing(sqlite3.connect(self.database)) as database,
            closing(sqlite3.connect(backup)) as restored,
        ):
            database.backup(restored)
            self.assertEqual(
                restored.execute("PRAGMA integrity_check").fetchone(), ("ok",)
            )
        self.database = backup
        with patch("specguard.groq_standard._APPROVED_QUALIFICATION", grant):
            restored_client, code = await self.open(
                ai_preview=True,
                ai_live=True,
                ai_scope=scope,
                ai_environment={"GROQ_API_KEY": KEY},
            )
        await self.bootstrap(restored_client, code)
        restored = (await self.send(restored_client, "view", {"baseline": None})).json()
        fresh = await self.prepare(restored_client, restored, "restore-preview")
        self.assertFalse(fresh["ai"]["dispatch_available"])
        approved = await self.consent(
            restored_client, fresh, "approve", "restore-approval"
        )
        refused = await self.dispatch(restored_client, approved, "restore-send")
        self.assertEqual(refused.json()["code"], "ai-qualification-spent")
        self.assertEqual(len(captures), 1)

    async def test_exact_single_use_review_and_restart(self):
        captured = []

        def handler(request):
            captured.append(request)
            return provider_reply(request, "<b id='provider-node'>Fixture</b>")

        client, code = await self.open(
            ai_preview=True,
            groq_test_handler=handler,
            ai_environment={"GROQ_API_KEY": KEY},
        )
        denied = await self.send(client, "ai-dispatch", {"forbidden": KEY}, "denied")
        self.assertEqual(denied.status_code, 403)
        await self.bootstrap(client, code)
        stage = (await self.send(client, "stage", self.stage(), "stage")).json()
        view = await self.prepare(client, stage)
        self.assertEqual(view["ai"]["mode"], "httpx-mock")
        preview = view["ai"]["preview"]
        self.assertEqual(preview["endpoint"], ENDPOINT)
        self.assertEqual(json.loads(preview["payload"])["model"], MODEL)
        self.assertNotIn(KEY, preview["payload"])
        self.assertEqual(
            hashlib.sha256(preview["payload"].encode()).hexdigest(), preview["digest"]
        )
        self.assertEqual((await self.dispatch(client, view, "before")).status_code, 409)
        approved = await self.consent(client, view, "approve")
        sent = await self.dispatch(client, approved)
        self.assertEqual(sent.status_code, 200, sent.text)
        updated = sent.json()
        self.assertEqual(captured[0].content, preview["payload"].encode())
        self.assertEqual(str(captured[0].url), ENDPOINT)
        self.assertEqual(captured[0].headers["authorization"], "Bearer " + KEY)
        suggestion = updated["ai"]["attempts"][-1]["suggestions"][0]
        self.assertEqual(suggestion["provenance"], "inferred")
        self.assertEqual(suggestion["state"], "awaiting-review")
        self.assertEqual(updated["audit"]["criteria"], stage["audit"]["criteria"])
        self.assertEqual(updated["audit"]["links"], stage["audit"]["links"])
        self.assertEqual((await self.dispatch(client, approved)).status_code, 200)
        self.assertEqual(
            (await self.dispatch(client, approved, "replay")).status_code, 409
        )
        self.assertEqual(len(captured), 1)

        reopened, code = await self.open()
        await self.bootstrap(reopened, code)
        selection = {"baseline": stage["current"]}
        current = (await self.send(reopened, "view", selection)).json()
        self.assertEqual(current["ai"]["mode"], "disabled")
        self.assertEqual(current["ai"]["attempts"][-1]["transport"], "httpx-mock")
        self.assertIsNone(current["ai"]["preview"])
        self.assertEqual(current["ai"]["attempts"][-1]["suggestions"][0], suggestion)
        export = (await self.send(reopened, "export", selection)).json()["export"]
        self.assertNotIn("provider-node", export)
        self.assertNotIn(KEY, export)
        reviewed = await self.apply(
            reopened,
            current,
            "review_ai",
            {
                "suggestion_id": suggestion["id"],
                "decision": "confirm",
                "rationale": "Verified the trace association against pinned source.",
            },
            "review",
        )
        self.assertEqual(reviewed.status_code, 200, reviewed.text)
        self.assertEqual(
            reviewed.json()["audit"]["criteria"], stage["audit"]["criteria"]
        )
        self.assertEqual(
            len(reviewed.json()["audit"]["links"]), len(stage["audit"]["links"]) + 1
        )
        rendered = json.loads(
            (await self.send(reopened, "export", selection)).json()["export"]
        )
        self.assertEqual(rendered["schema_version"], 3)
        (activity,) = rendered["ai_activity"]
        self.assertEqual(
            (activity["authorization"], activity["send_outcome"]),
            ("historical", "submitted-or-partial"),
        )
        self.assertIsNotNone(activity["approval_deadline"])
        (review,) = activity["reviews"]
        for field in ("path", "start_byte", "end_byte"):
            self.assertEqual(review[field], suggestion[field])
        with closing(sqlite3.connect(self.database)) as db:
            self.assertNotIn(
                KEY.encode(), db.execute("SELECT state FROM audit").fetchone()[0]
            )

    async def test_competing_dispatch_and_revocation(self):
        entered, release = asyncio.Event(), asyncio.Event()
        calls = 0

        async def handler(request):
            nonlocal calls
            calls += 1
            entered.set()
            await release.wait()
            return provider_reply(request)

        client, code = await self.open(
            ai_preview=True,
            groq_test_handler=handler,
            ai_environment={"GROQ_API_KEY": KEY},
        )
        await self.bootstrap(client, code)
        stage = (await self.send(client, "stage", self.stage(SPEC), "stage")).json()
        approved = await self.consent(
            client, await self.prepare(client, stage), "approve"
        )
        pending = asyncio.create_task(self.dispatch(client, approved))
        try:
            await asyncio.wait_for(entered.wait(), 3)
            self.assertEqual(
                (await self.dispatch(client, approved, "race")).status_code, 409
            )
            revoked = await self.consent(client, approved, "revoke")
            self.assertEqual(revoked["ai"]["state"], "consent-revoked")
        finally:
            release.set()
            result = await pending
        self.assertEqual(calls, 1)
        self.assertEqual(result.json()["ai"]["attempts"][-1]["suggestions"], [])

    async def test_changed_content_and_revision_require_fresh_approval(self):
        captures = []

        def handler(request):
            captures.append(request)
            return provider_reply(request)

        client, code = await self.open(
            ai_preview=True,
            groq_test_handler=handler,
            ai_environment={"GROQ_API_KEY": KEY},
        )
        await self.bootstrap(client, code)
        stage = (await self.send(client, "stage", self.stage(), "stage")).json()
        first = await self.consent(client, await self.prepare(client, stage), "approve")
        different = next(
            row["id"] for row in stage["artifacts"] if row["kind"] == "python-test"
        )
        second = await self.prepare(client, stage, "change-content", different)
        self.assertNotEqual(
            first["ai"]["preview"]["digest"], second["ai"]["preview"]["digest"]
        )
        self.assertEqual(
            (await self.dispatch(client, first, "stale-content")).json()["code"],
            "stale-preview",
        )
        declined = await self.consent(client, second, "decline")
        self.assertEqual(
            (await self.dispatch(client, declined, "after-decline")).json()["code"],
            "consent-required",
        )
        third = await self.consent(
            client,
            await self.prepare(client, stage, "third"),
            "approve",
            "third-approval",
        )
        pending = (
            await self.send(
                client,
                "stage",
                {
                    **self.stage(SPEC.replace(b"required field", b"required fields")),
                    "baseline": stage["current"],
                    "version": stage["version"],
                },
                "revision",
            )
        ).json()
        revision = await self.apply(
            client,
            pending,
            "decide_revision",
            {
                "proposal": pending["revision_proposals"][0]["id"],
                "decision": "approve",
                "classification": "semantic",
                "rationale": "The export must contain more fields.",
                "lineage": {},
            },
            "confirm-revision",
        )
        self.assertEqual(revision.status_code, 200, revision.text)
        self.assertEqual(
            (await self.dispatch(client, third, "stale-revision")).json()["code"],
            "stale-view",
        )
        self.assertEqual(captures, [])
        current = await self.prepare(client, revision.json(), "fourth")
        approved = await self.consent(client, current, "approve", "fourth-approval")
        reply = await self.dispatch(client, approved)
        self.assertEqual(reply.status_code, 200, reply.text)
        suggestion = reply.json()["ai"]["attempts"][-1]["suggestions"][0]
        self.assertEqual(
            suggestion["target"]["baseline_id"], revision.json()["current"]
        )
        self.assertEqual(suggestion["target"]["revision"], 2)
        self.assertEqual(len(captures), 1)

    async def test_expired_session_at_final_handoff_and_no_pre_authority_receive(self):
        now = 0

        def clock():
            return now

        async def expired(exchange, request, authorize):
            nonlocal now
            now = MAX_SECONDS
            authorize()
            self.fail("expired authority reached capture")

        client, code = await self.open(
            ai_preview=True,
            groq_test_handler=provider_reply,
            ai_environment={"GROQ_API_KEY": KEY},
            clock=clock,
        )

        async def forbidden_body():
            self.fail("unauthenticated body was read")
            yield b"{}"

        denied = await client.post(
            "/api/v1/workflow/ai-dispatch",
            content=forbidden_body(),
            headers={
                "origin": self.addr.origin,
                "content-length": "2",
                "content-type": "application/json",
                "idempotency-key": "denied",
            },
        )
        self.assertEqual(denied.status_code, 403)
        await self.bootstrap(client, code)
        stage = (await self.send(client, "stage", self.stage(), "stage")).json()
        approved = await self.consent(
            client, await self.prepare(client, stage), "approve"
        )
        with patch.object(GroqExchange, "send", expired):
            self.assertEqual((await self.dispatch(client, approved)).status_code, 403)
        self.assertEqual(
            (await self.send(client, "view", {"baseline": None})).status_code, 403
        )

    async def test_audit_change_rejects_approval_for_identical_outbound_bytes(self):
        captures = []

        def handler(request):
            captures.append(request.content)
            return provider_reply(request)

        options = {
            "ai_preview": True,
            "groq_test_handler": handler,
            "ai_environment": {"GROQ_API_KEY": KEY},
        }
        client, code = await self.open(**options)
        await self.bootstrap(client, code)
        first = (await self.send(client, "stage", self.stage(), "stage")).json()
        approved = await self.consent(
            client, await self.prepare(client, first), "approve"
        )
        self.database = self.root / "other.db"
        other, code = await self.open(**options)
        await self.bootstrap(other, code)
        second = (await self.send(other, "stage", self.stage(), "stage")).json()
        self.assertNotEqual(first["audit_id"], second["audit_id"])
        preview = await self.prepare(other, second)
        prior = approved["ai"]["preview"]
        self.assertEqual(preview["ai"]["preview"]["payload"], prior["payload"])
        denied = await self.send(
            other,
            "ai-dispatch",
            {
                "baseline": second["current"],
                "version": second["version"],
                "preview_id": prior["id"],
            },
            "wrong-audit",
        )
        self.assertEqual(
            (denied.status_code, denied.json()["code"]), (409, "stale-preview")
        )
        self.assertEqual(captures, [])
        response = await self.dispatch(
            other, await self.consent(other, preview, "approve")
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(captures, [prior["payload"].encode()])

    async def test_keyless_preview_and_gated_dispatch(self):
        client, code = await self.open(ai_preview=True)
        await self.bootstrap(client, code)
        stage = (await self.send(client, "stage", self.stage(), "stage")).json()
        prepared = await self.prepare(client, stage)
        self.assertFalse(prepared["ai"]["dispatch_available"])
        self.assertEqual(prepared["ai"]["mode"], "gated")
        denied = await self.apply(
            client,
            prepared,
            "consent_ai",
            {
                "preview_id": prepared["ai"]["preview"]["id"],
                "action": "approve",
                "endpoint": "https://other.invalid/",
            },
            "override",
        )
        self.assertEqual(denied.status_code, 422)
        prepared = await self.prepare(client, stage, "after-invalid-consent")
        with patch.object(
            LocalWorkflow, "_before_commit", side_effect=sqlite3.OperationalError
        ):
            failed = await self.apply(
                client,
                prepared,
                "consent_ai",
                {
                    "preview_id": prepared["ai"]["preview"]["id"],
                    "action": "approve",
                },
                "failed-approve",
            )
        self.assertEqual(failed.status_code, 503)
        self.assertEqual(
            (await self.dispatch(client, prepared, "rolled-back")).json()["code"],
            "stale-preview",
        )
        prepared = await self.prepare(client, stage, "after-rollback")
        approved = await self.consent(client, prepared, "approve")
        gated = (await self.dispatch(client, approved)).json()
        self.assertEqual(gated["ai"]["attempts"][-1]["status"], "transport-gated")
        self.assertEqual(gated["ai"]["attempts"][-1]["transport"], "gated")
        self.assertEqual(gated["ai"]["attempts"][-1]["send_outcome"], "not-submitted")
        self.assertEqual(gated["audit"]["criteria"], stage["audit"]["criteria"])

    async def test_sanitized_failures_and_no_redirect_retry(self):
        captures = []
        outcome = "redirect"

        def handler(request):
            captures.append(str(request.url))
            if outcome == "redirect":
                return httpx.Response(
                    307, headers={"location": "https://other.invalid/"}, content=KEY
                )
            if outcome == "timeout":
                raise httpx.ReadTimeout(KEY)
            if outcome == "key":
                return provider_reply(request, KEY)
            return httpx.Response(200, content=b"{malformed")

        client, code = await self.open(
            ai_preview=True,
            groq_test_handler=handler,
            ai_environment={"GROQ_API_KEY": KEY},
        )
        await self.bootstrap(client, code)
        unsafe = await self.send(
            client, "stage", self.stage(SPEC + KEY.encode()), "secret"
        )
        self.assertEqual(unsafe.status_code, 422)
        self.assertNotIn(KEY, unsafe.text)
        stage = (await self.send(client, "stage", self.stage(), "stage")).json()
        for index, (outcome, status) in enumerate(
            (
                ("redirect", "provider-redirect"),
                ("timeout", "provider-timeout"),
                ("malformed", "invalid-response"),
                ("key", "unsafe-content"),
            )
        ):
            with self.subTest(outcome=outcome):
                preview = await self.prepare(client, stage, f"preview-{index}")
                approved = await self.consent(
                    client, preview, "approve", f"approve-{index}"
                )
                response = await self.dispatch(client, approved, f"send-{index}")
                self.assertEqual(response.status_code, 200, response.text)
                self.assertNotIn(KEY, response.text)
                updated = response.json()
                self.assertEqual(updated["ai"]["attempts"][-1]["status"], status)
                self.assertEqual(updated["ai"]["attempts"][-1]["suggestions"], [])
                self.assertEqual(
                    updated["audit"]["criteria"], stage["audit"]["criteria"]
                )
        self.assertEqual(captures, [ENDPOINT] * 4)

    async def test_migration_is_atomic_and_legacy_non_ai_graph_is_preserved(self):
        def stored():
            with closing(sqlite3.connect(self.database)) as db:
                return db.execute("PRAGMA user_version").fetchone()[0], db.execute(
                    "SELECT state,integrity FROM audit"
                ).fetchone()

        client, code = await self.open(ai_preview=True)
        await self.bootstrap(client, code)
        stage = (await self.send(client, "stage", self.stage(), "stage")).json()
        original = stored()
        self.assertEqual(original[0], 1)
        self.workflow()
        self.assertEqual(stored(), original)
        self.assertEqual(stage["audit"]["schema_version"], 2)

        approved = await self.consent(
            client, await self.prepare(client, stage), "approve"
        )
        self.assertEqual(stored()[0], 2)
        doc = json.loads(stored()[1][0])
        self.assertEqual((doc["graph_schema"], doc["ai_schema"]), (2, 1))
        attempts = decode(doc["ai_attempts"], {})
        for attempt in attempts:
            del attempt["approval_deadline"], attempt["send_outcome"]
        legacy = json.dumps(
            [*doc["record"], encode(attempts)], separators=(",", ":")
        ).encode()
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("PRAGMA user_version=1")
            db.execute(
                "UPDATE audit SET state=?,integrity=?",
                (legacy, hashlib.sha256(legacy).hexdigest()),
            )
        before = stored()
        with (
            patch.object(
                LocalWorkflow, "_before_commit", side_effect=sqlite3.OperationalError
            ),
            self.assertRaises(sqlite3.OperationalError),
        ):
            self.workflow()
        self.assertEqual(stored(), before)
        reopened, code = await self.open()
        await self.bootstrap(reopened, code)
        self.assertEqual(stored()[0], 2)
        report = (await self.send(reopened, "export", {"baseline": None})).json()
        audit = json.loads(report["export"])
        self.assertEqual(audit["schema_version"], 3)
        self.assertEqual(audit["criteria"], stage["audit"]["criteria"])
        (attempt,) = audit["ai_activity"]
        self.assertEqual(attempt["payload_digest"], approved["ai"]["preview"]["digest"])
        self.assertIsNone(attempt["approval_deadline"])
        self.assertEqual(attempt["authorization"], "historical")
        self.assertEqual(
            report["view"]["ai"]["attempts"][-1]["status"], "consent-inactive"
        )

        for change in (
            {"graph_schema": 99},
            {"ai_schema": 99},
            {"ai_attempts": ["list", "bad"]},
        ):
            damaged = json.dumps({**json.loads(stored()[1][0]), **change}).encode()
            with closing(sqlite3.connect(self.database)) as db, db:
                db.execute(
                    "UPDATE audit SET state=?,integrity=?",
                    (damaged, hashlib.sha256(damaged).hexdigest()),
                )
            unchanged = stored()
            with self.assertRaises(ValueError):
                self.workflow()
            self.assertEqual(stored(), unchanged)

    async def test_final_send_fails_when_only_the_durable_operation_binding_changes(
        self,
    ):
        captures = []

        def handler(request):
            captures.append(request.content)
            return provider_reply(request)

        client, code = await self.open(
            ai_preview=True,
            groq_test_handler=handler,
            ai_environment={"GROQ_API_KEY": KEY},
        )
        await self.bootstrap(client, code)
        stage = (await self.send(client, "stage", self.stage(), "stage")).json()
        approval = await self.consent(
            client, await self.prepare(client, stage), "approve"
        )
        send = GroqExchange.send

        async def altered(exchange, request, authorize):
            with closing(sqlite3.connect(self.database)) as db, db:
                db.execute(
                    "UPDATE operations SET binding=zeroblob(32) WHERE operation='ai-dispatch'"
                )
            return await send(exchange, request, authorize)

        with patch.object(GroqExchange, "send", altered):
            response = await self.dispatch(client, approval)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(captures, [])
        result = response.json()["ai"]["attempts"][-1]
        self.assertEqual(
            (result["status"], result["send_outcome"]),
            ("authorization-changed", "not-submitted"),
        )
        self.assertEqual((await self.dispatch(client, approval)).status_code, 409)

    async def test_cancel_after_mock_submission_leaves_uncertainty_without_replay(self):
        entered = asyncio.Event()
        captured = []

        async def handler(request):
            captured.append(request.content)
            entered.set()
            await asyncio.Event().wait()

        client, code = await self.open(
            ai_preview=True,
            groq_test_handler=handler,
            ai_environment={"GROQ_API_KEY": KEY},
        )
        await self.bootstrap(client, code)
        stage = (await self.send(client, "stage", self.stage(), "stage")).json()
        approval = await self.consent(
            client, await self.prepare(client, stage), "approve"
        )
        task = asyncio.create_task(self.dispatch(client, approval))
        try:
            await asyncio.wait_for(entered.wait(), 3)
        finally:
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        reopened, code = await self.open()
        await self.bootstrap(reopened, code)
        replay = await self.dispatch(reopened, approval)
        self.assertEqual(replay.status_code, 200)
        attempt = replay.json()["ai"]["attempts"][-1]
        self.assertEqual(
            (attempt["status"], attempt["send_outcome"]), ("interrupted", "unknown")
        )
        self.assertEqual(len(captured), 1)
