"""Protected dispatch admission on a disposable IPv4 listener."""

import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

import httpx
from test_g8_offline import SESSION, WORKFLOW, bootstrap, post, stage, state
from test_local_ai import KEY, provider_reply
from test_local_ingress import running_server
from test_local_workflow import GIT, NODE, fixture_git

from specguard.git_snapshot import LocalGitRepository
from specguard.local_workflow import LocalWorkflow, immediate
from specguard.session import MAX_SECONDS


@unittest.skipUnless(GIT and NODE, "trusted installed Git and Node are required")
class DispatchAdmissionTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name).resolve()
        self.commit = fixture_git(root / "repo")
        self.provider = Mock(side_effect=provider_reply)
        self.workflow = LocalWorkflow(
            root / "audit.db",
            LocalGitRepository(root / "repo", Path(GIT), 15),
            (self.commit,),
            Path(NODE),
            ai_preview=True,
            ai_environment={"GROQ_API_KEY": KEY},
            groq_test_handler=self.provider,
        )
        self.now = 0

    def approved(self, client, origin):
        initial = stage(client, origin, self.commit)
        self.assertEqual(initial.status_code, 200, initial.text)
        view = initial.json()
        artifact = next(
            row["id"] for row in view["artifacts"] if row["kind"] == "fastapi-route"
        )
        for action in ("preview_ai", "consent_ai"):
            arguments = (
                {"artifact_id": artifact, "target_id": "SG-R001-AC01"}
                if action == "preview_ai"
                else {"preview_id": view["ai"]["preview"]["id"], "action": "approve"}
            )
            result = post(
                client,
                origin,
                "apply",
                {
                    "baseline": view["current"],
                    "version": view["version"],
                    "operation_name": action,
                    "arguments": arguments,
                },
                action,
            )
            self.assertEqual(result.status_code, 200, result.text)
            view = result.json()
        return {
            "baseline": view["current"],
            "version": view["version"],
            "preview_id": view["ai"]["preview"]["id"],
        }

    def test_dispatch_expiry_during_validation_has_no_store_or_provider_access(self):
        workflow = self.workflow
        with (
            running_server(lambda: self.now, workflow=workflow) as (origin, code),
            httpx.Client(base_url=origin, trust_env=False) as client,
        ):
            self.assertEqual(bootstrap(client, origin, code).status_code, 204)
            approved = self.approved(client, origin)
            before = state(workflow.database)
            request = workflow._request

            def expire_after_validation(*args):
                validated = request(*args)
                self.now = MAX_SECONDS
                return validated

            with (
                patch.object(workflow, "_request", side_effect=expire_after_validation),
                patch.object(workflow, "_connect", wraps=workflow._connect) as opened,
                patch("specguard.local_workflow.immediate", wraps=immediate) as writer,
            ):
                result = post(client, origin, "ai-dispatch", approved, "expire")
                self.assertEqual(result.status_code, 403)
                self.assertEqual(result.json()["code"], "access_denied")
                self.assertNotIn(approved["baseline"], result.text)
                self.assertNotIn(KEY, result.text)
                self.assertEqual((opened.call_count, writer.call_count), (0, 0))
                self.provider.assert_not_called()
            self.assertEqual(state(workflow.database), before)

    def test_dispatch_revoke_during_body_and_competing_request(self):
        workflow = self.workflow
        with (
            running_server(lambda: self.now, workflow=workflow) as (origin, code),
            httpx.Client(base_url=origin, trust_env=False) as client,
        ):
            self.assertEqual(bootstrap(client, origin, code).status_code, 204)
            approval = self.approved(client, origin)
            before = state(workflow.database)
            address = urlsplit(origin)
            body = json.dumps(approval).encode("ascii")
            cookie_name = f"sg_session_{address.port}"
            cookie = client.cookies.get(cookie_name)
            headers = "\r\n".join(
                (
                    f"POST {WORKFLOW}/ai-dispatch HTTP/1.1",
                    f"Host: {address.netloc}",
                    f"Origin: {origin}",
                    f"Cookie: {cookie_name}={cookie}",
                    "Content-Type: application/json",
                    f"Content-Length: {len(body)}",
                    "Idempotency-Key: revoked",
                    "Expect: 100-continue",
                    "Connection: close",
                    "",
                    "",
                )
            ).encode("ascii")
            with (
                patch.object(workflow, "_connect", wraps=workflow._connect) as opened,
                patch("specguard.local_workflow.immediate", wraps=immediate) as writer,
                socket.create_connection(
                    (address.hostname, address.port), timeout=5
                ) as channel,
                channel.makefile("rb") as response,
            ):
                malformed = post(
                    client, origin, "ai-dispatch", {"unexpected": True}, "malformed"
                )
                self.assertEqual(malformed.status_code, 422)
                channel.sendall(headers)
                self.assertEqual(response.readline().split()[1], b"100")
                self.assertEqual(response.readline(), b"\r\n")
                competing = post(client, origin, "ai-dispatch", approval, "competing")
                self.assertEqual(competing.status_code, 429)
                revoked = client.delete(SESSION, headers={"origin": origin})
                self.assertEqual(revoked.status_code, 204)
                channel.sendall(body)
                self.assertEqual(response.readline().split()[1], b"403")
                denied = response.read()
                self.assertIn(b'{"error":"access_denied"}', denied)
                self.assertNotIn(approval["baseline"].encode(), denied)
                self.assertNotIn(KEY.encode(), denied)
                self.assertEqual((opened.call_count, writer.call_count), (0, 0))
                self.provider.assert_not_called()
            self.assertEqual(state(workflow.database), before)

    def test_dispatch_permitted_once_through_mock(self):
        with (
            running_server(lambda: self.now, workflow=self.workflow) as (origin, code),
            httpx.Client(base_url=origin, trust_env=False) as client,
        ):
            self.assertEqual(bootstrap(client, origin, code).status_code, 204)
            approved = self.approved(client, origin)
            for _ in range(2):
                result = post(client, origin, "ai-dispatch", approved, "exact-retry")
                self.assertEqual(result.status_code, 200, result.text)
                self.assertEqual(result.json()["ai"]["state"], "complete")
                self.assertNotIn(KEY, result.text)
            self.provider.assert_called_once()
