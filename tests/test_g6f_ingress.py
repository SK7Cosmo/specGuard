"""G6F admission, session and evidence preservation at the protected API."""

import asyncio
from unittest.mock import AsyncMock, Mock, patch

import httpx
import test_local_workflow as fixtures
from test_local_ingress import running_server

from specguard.app import create_app
from specguard.session import IDLE_SECONDS

SESSION = "/api/v1/session"
WORKFLOW = "/api/v1/workflow"
RUNNER_PATHS = tuple(
    "/api/v1/audits/synthetic" + suffix
    for suffix in ("/runner-approvals", "/runs", "/runs/cancel", "/runs/recovery")
)
UNSUPPORTED = ("approve_runner", "run", "cancel_run", "recover_run")


class G6FAdmissionTests(fixtures.LocalWorkflowHarness):
    async def test_runner_apply_denials_precede_store_and_preserve_artifact_bytes(self):
        codes = []
        workflow = self.workflow()
        app = create_app(self.addr, codes.append, workflow=workflow)
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            staged = (await self.send(client, "stage", self.stage(), "stage")).json()
            selection = {"baseline": staged["current"]}
            imported = await self.send(
                client,
                "report",
                {
                    **selection,
                    "version": staged["version"],
                    "source": "fixture.xml",
                    "content": fixtures.encoded(fixtures.REPORT),
                },
                "report",
            )
            self.assertEqual(imported.status_code, 200)
            self.assertEqual(len(imported.json()["audit"]["reports"]), 1)
            exported = await self.send(client, "export", selection)
            self.assertEqual(exported.status_code, 200)

            def disk():
                return {
                    item.name: item.read_bytes()
                    for item in self.database.parent.glob("audit.db*")
                }

            before = disk()
            version = imported.json()["version"]

            async def unsupported(name, **fields):
                return await self.send(
                    client,
                    "apply",
                    {
                        **selection,
                        "version": version,
                        "operation_name": name,
                        "arguments": {},
                        **fields,
                    },
                    "retry-" + str(name),
                )

            with patch.object(workflow, "_connect", wraps=workflow._connect) as connect:
                original = [
                    await unsupported(name) for name in UNSUPPORTED for _ in range(2)
                ]
                concurrent = await asyncio.gather(
                    *(unsupported(name) for name in UNSUPPORTED * 2)
                )
                malformed = [
                    await unsupported(["run"]),
                    await unsupported(
                        "decide_revision", arguments={"reviewer": "spoofed"}
                    ),
                    await unsupported("decide_revision", arguments=[]),
                ]
                for reply in [*original, *concurrent, *malformed]:
                    self.assertEqual(
                        (reply.status_code, reply.json()["code"]),
                        (422, "invalid-request"),
                    )
                connect.assert_not_called()
            self.assertEqual(disk(), before)
            self.assertEqual(
                (await self.send(client, "export", selection)).content, exported.content
            )

            proposed = (
                await self.send(
                    client,
                    "stage",
                    {
                        **self.stage(
                            fixtures.SPEC.replace(
                                b"Synthetic requirement.", b"Reviewed requirement."
                            )
                        ),
                        **selection,
                        "version": version,
                    },
                    "proposal",
                )
            ).json()
            accepted = await self.send(
                client,
                "apply",
                {
                    **selection,
                    "version": proposed["version"],
                    "operation_name": "decide_revision",
                    "arguments": {
                        "proposal": proposed["revision_proposals"][0]["id"],
                        "classification": "wording",
                        "decision": "approve",
                        "rationale": "The expected result remains the same.",
                        "lineage": {},
                    },
                },
                "approve",
            )
            self.assertEqual(accepted.status_code, 200, accepted.text)
            self.assertNotEqual(accepted.json()["current"], selection["baseline"])

    async def test_16_dedicated_asgi_denials_before_body_and_workflow(self):
        workflow = Mock(finish_native=AsyncMock())
        codes = []
        now = [1000]
        app = create_app(
            self.addr, codes.append, clock=lambda: now[0], workflow=workflow
        )

        async def unreadable():
            self.fail("Disabled runner endpoint received the request body")
            yield b"unreachable"

        async with app.router.lifespan_context(app):
            client = await self.session(app)
            for phase in ("missing", "valid", "repeated", "expired"):
                if phase == "valid":
                    await self.bootstrap(client, codes[-1])
                    self.assertEqual((await client.get(WORKFLOW)).status_code, 200)
                elif phase == "expired":
                    now[0] += IDLE_SECONDS + 1
                replies = await asyncio.gather(
                    *(
                        client.post(
                            path,
                            content=unreadable(),
                            headers={
                                "origin": self.addr.origin,
                                "content-length": "17",
                            },
                        )
                        for path in RUNNER_PATHS
                    )
                )
                for path, reply in zip(RUNNER_PATHS, replies, strict=True):
                    with self.subTest(phase=phase, path=path):
                        self.assertEqual(
                            (reply.status_code, reply.json()),
                            (403, {"error": "access_denied"}),
                        )
                        self.assertEqual(reply.headers["cache-control"], "no-store")
            workflow.perform.assert_not_called()
            workflow.dispatch_ai.assert_not_called()

    def test_eight_real_loopback_responses_keep_runner_paths_disabled(self):
        workflow = Mock(finish_native=AsyncMock())
        with (
            running_server(workflow=workflow) as (origin, code),
            httpx.Client(base_url=origin, trust_env=False) as client,
        ):
            self.assertEqual(
                client.post(
                    SESSION, headers={"origin": origin, "x-specguard-bootstrap": code}
                ).status_code,
                204,
            )
            self.assertEqual(client.get(WORKFLOW).status_code, 200)
            for path in RUNNER_PATHS:
                with self.subTest(path=path):
                    reply = client.post(
                        path, json={"fixture": "disabled"}, headers={"origin": origin}
                    )
                    self.assertEqual(
                        (reply.status_code, reply.json()),
                        (403, {"error": "access_denied"}),
                    )
                    self.assertEqual(reply.headers["cache-control"], "no-store")
            self.assertEqual(
                client.delete(SESSION, headers={"origin": origin}).status_code, 204
            )
            reply = client.post(
                WORKFLOW + "/view", json={"baseline": None}, headers={"origin": origin}
            )
            self.assertEqual(
                (reply.status_code, reply.json()), (403, {"error": "access_denied"})
            )
        workflow.perform.assert_not_called()
        workflow.dispatch_ai.assert_not_called()
