import base64
import hashlib
import json
import os
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import httpx

from specguard.app import create_app
from specguard.evidence import ReportOrigin
from specguard.git_snapshot import LocalGitRepository
from specguard.local import LocalAddress
from specguard.local_workflow import LocalWorkflow
from specguard.session import MAX_SECONDS
from specguard.specification import stage_specification

SPEC = b"## SG-R001\r\nSynthetic requirement.  \r\n### SG-R001-AC01\r\nThe export contains the required field.\r\n"
REPORT = b'<testsuite><testcase classname="test_example" name="test_field"><failure/></testcase></testsuite>'
NODE = shutil.which("node")
GIT = shutil.which("git")


def encoded(value):
    return base64.b64encode(value).decode("ascii")


def fixture_git_command(path, *args, input=None):
    env = {
        name: os.environ[name] for name in ("SystemRoot", "PATH") if name in os.environ
    } | {
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ALLOW_PROTOCOL": "",
        "GIT_PROTOCOL_FROM_USER": "0",
    }
    return subprocess.check_output(
        [GIT, "-c", "core.autocrlf=false", *args],
        cwd=path,
        env=env,
        input=input,
        timeout=15,
    ).strip()


def fixture_git(path):
    def git(*args):
        return fixture_git_command(path, *args)

    path.mkdir()
    git("init", "-q", "--template=", "--object-format=sha1")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "user.name", "SpecGuard fixture")
    (path / "service.py").write_text(
        "from fastapi import APIRouter\nrouter = APIRouter()\n"
        "@router.get('/fixture')\ndef example():\n    pass\n"
        "raise RuntimeError('must never execute')\n",
        encoding="utf-8",
    )
    (path / "test_example.py").write_text(
        "def test_field():\n    assert 'required' in result\n",
        encoding="utf-8",
    )
    (path / "pages").mkdir()
    (path / "pages/index.jsx").write_text(
        "import React from 'react';\nexport default function Home() { return <p>fixture</p>; }\n",
        encoding="utf-8",
    )
    git("add", ".")
    git("commit", "--no-verify", "--no-gpg-sign", "-qm", "synthetic")
    return git("rev-parse", "HEAD").decode()


@unittest.skipUnless(GIT and NODE, "trusted installed Git and Node are required")
class LocalWorkflowHarness(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.commit = fixture_git(self.root / "repo")
        self.database = self.root / "audit.db"
        self.repository = LocalGitRepository(self.root / "repo", Path(GIT), 15)
        self.addr = LocalAddress(8765)

    def workflow(self, **options):
        return LocalWorkflow(
            self.database, self.repository, (self.commit,), Path(NODE), **options
        )

    async def session(self, app):
        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 1234)),
            base_url=self.addr.origin,
        )
        self.addAsyncCleanup(client.aclose)
        return client

    async def bootstrap(self, client, code):
        reply = await client.post(
            "/api/v1/session",
            headers={"origin": self.addr.origin, "x-specguard-bootstrap": code},
        )
        self.assertEqual(reply.status_code, 204)

    async def send(self, client, operation, data, key=None, **headers):
        if key is not None:
            headers["idempotency-key"] = key
        return await client.post(
            "/api/v1/workflow/" + operation,
            json=data,
            headers={"origin": self.addr.origin, **headers},
        )

    def stage(self, content=SPEC):
        return {
            "baseline": None,
            "version": 0,
            "revision": self.commit,
            "format": "markdown",
            "content": encoded(content),
        }


class LocalWorkflowTests(LocalWorkflowHarness):
    async def test_protected_upload_limits_identify_refused_input_and_preserve_audit(
        self,
    ):
        codes = []
        app = create_app(self.addr, codes.append, workflow=self.workflow())
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            staged = await self.send(client, "stage", self.stage(), "stage")
            self.assertEqual(staged.status_code, 200, staged.text)
            view = staged.json()
            baseline = view["current"]
            imported = await self.send(
                client,
                "report",
                {
                    "baseline": baseline,
                    "version": view["version"],
                    "source": "prior.xml",
                    "content": encoded(REPORT),
                },
                "prior",
            )
            self.assertEqual(imported.status_code, 200, imported.text)
            view = imported.json()
            for operation, limit, content, code in (
                ("stage", "SPEC_BYTES", SPEC, "spec_byte_limit"),
                ("report", "MAX_REPORT_BYTES", REPORT, "report-byte-limit"),
                ("report", "MAX_REPORT_BYTES", REPORT[:10], "malformed-xml"),
                (
                    "report",
                    "MAX_REPORT_BYTES",
                    b"<testsuite>" * 65 + b"</testsuite>" * 65,
                    "xml-depth-limit",
                ),
            ):
                with self.subTest(code=code):
                    data = (
                        self.stage(content)
                        if operation == "stage"
                        else {"source": "refused.xml", "content": encoded(content)}
                    )
                    data |= {"baseline": baseline, "version": view["version"]}
                    if "byte" in code:
                        with patch(
                            f"specguard.local_workflow.{limit}", len(content) - 1
                        ):
                            refused = await self.send(client, operation, data, code)
                    else:
                        refused = await self.send(client, operation, data, code)
                    self.assertEqual(refused.status_code, 422, refused.text)
                    self.assertEqual(refused.json()["code"], code)
            reopened = await self.send(client, "view", {"baseline": baseline})
            self.assertEqual(reopened.json()["version"], view["version"])
            self.assertEqual(
                reopened.json()["audit"]["reports"], view["audit"]["reports"]
            )

    async def test_absolute_expiry_during_request_validation_denies_before_store(self):
        workflow = self.workflow()
        request = workflow._request
        now = [0]

        def expire_after_validation(*args):
            data = request(*args)
            now[0] = MAX_SECONDS
            return data

        for operation, payload, key in (
            ("view", {"baseline": None}, None),
            ("source", {"baseline": "fixture", "object": "fixture", "offset": 0}, None),
            ("export", {"baseline": "fixture"}, None),
            ("stage", self.stage(), "expiry-stage"),
            (
                "report",
                {
                    "baseline": "fixture",
                    "version": 0,
                    "source": "fixture.xml",
                    "content": encoded(REPORT),
                },
                "expiry-report",
            ),
            (
                "apply",
                {
                    "baseline": "fixture",
                    "version": 0,
                    "operation_name": "review_scope",
                    "arguments": {},
                },
                "expiry-review",
            ),
        ):
            with self.subTest(operation=operation):
                now[0] = 0
                codes = []
                app = create_app(
                    self.addr, codes.append, clock=lambda: now[0], workflow=workflow
                )
                async with app.router.lifespan_context(app):
                    client = await self.session(app)
                    await self.bootstrap(client, codes[-1])
                    with (
                        patch.object(
                            workflow, "_request", side_effect=expire_after_validation
                        ),
                        patch.object(
                            workflow, "_connect", wraps=workflow._connect
                        ) as opened,
                    ):
                        denied = await self.send(client, operation, payload, key)
                        self.assertEqual(denied.status_code, 403)
                        opened.assert_not_called()

    async def test_disabled_runner_status_follows_selected_revision_and_session(self):
        codes = []
        workflow = self.workflow()
        app = create_app(self.addr, codes.append, workflow=workflow)
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            with patch.object(workflow, "_restore", wraps=workflow._restore) as restore:
                denied = await self.send(client, "view", {"baseline": None})
                self.assertEqual(denied.json(), {"error": "access_denied"})
                restore.assert_not_called()
            await self.bootstrap(client, codes[-1])

            def runner(selection, baseline=None):
                return {
                    "state": "unavailable",
                    "open_gates": ["D03", "D08", "D09", "D11"],
                    "selection": selection,
                    "baseline": baseline,
                    "commit": self.commit if baseline else None,
                }

            empty = await self.send(client, "view", {"baseline": None})
            self.assertEqual(empty.json()["runner"], runner("unstaged"))
            first = (await self.send(client, "stage", self.stage(), "first")).json()
            baseline = first["current"]
            self.assertEqual(first["runner"], runner("current", baseline))
            # Same Git commit, distinct specification bytes and baseline identity.
            pending = (
                await self.send(
                    client,
                    "stage",
                    {
                        **self.stage(
                            SPEC.replace(
                                b"Synthetic requirement.", b"Reviewed requirement."
                            )
                        ),
                        "baseline": baseline,
                        "version": first["version"],
                    },
                    "wording",
                )
            ).json()
            self.assertEqual(pending["runner"], runner("current", baseline))
            approved = (
                await self.send(
                    client,
                    "apply",
                    {
                        "baseline": baseline,
                        "version": pending["version"],
                        "operation_name": "decide_revision",
                        "arguments": {
                            "proposal": pending["revision_proposals"][0]["id"],
                            "classification": "wording",
                            "decision": "approve",
                            "rationale": "The acceptance outcome is unchanged.",
                            "lineage": {},
                        },
                    },
                    "approve-revision",
                )
            ).json()
            current = approved["current"]
            self.assertNotEqual(current, baseline)
            self.assertEqual(approved["runner"], runner("current", current))
            historical = await self.send(client, "view", {"baseline": baseline})
            self.assertEqual(
                historical.json()["runner"], runner("historical", baseline)
            )
            self.assertIsNone(historical.json()["runner_history"])
            unknown = await self.send(client, "view", {"baseline": "f" * 64})
            self.assertEqual(unknown.status_code, 422)
            self.assertNotIn("runner", unknown.json())

            revoked = await client.delete(
                "/api/v1/session", headers={"origin": self.addr.origin}
            )
            self.assertEqual(revoked.status_code, 204)
            denied = await self.send(client, "view", {"baseline": current})
            self.assertEqual(denied.status_code, 403)
            self.assertNotIn("runner", denied.json())

        app = create_app(self.addr, codes.append, workflow=self.workflow())
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            reopened = await self.send(client, "view", {"baseline": None})
            self.assertEqual(reopened.json()["runner"], runner("current", current))

    async def test_protected_runner_routes_deny_before_receive_or_store_access(self):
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
                    "source": "synthetic.xml",
                    "content": encoded(REPORT),
                },
                "imported-report",
            )
            self.assertEqual(imported.status_code, 200)
            self.assertEqual(len(imported.json()["audit"]["reports"]), 1)
            original_export = await self.send(client, "export", selection)
            self.assertEqual(original_export.status_code, 200)
            audit_id = staged["audit_id"]

            async def unreadable_body():
                self.fail("A disabled runner route received a request body")
                yield b"unreachable"

            with patch.object(
                workflow, "_connect", side_effect=AssertionError("audit read")
            ):
                for prefix in (f"/api/v1/audits/{audit_id}", "/api/v1/workflow"):
                    for suffix in (
                        "/runner-approvals",
                        "/runs",
                        "/runs/cancel",
                        "/runs/recovery",
                    ):
                        path = prefix + suffix
                        with self.subTest(path=path):
                            reply = await client.post(
                                path,
                                content=unreadable_body(),
                                headers={
                                    "origin": self.addr.origin,
                                    "content-type": "application/json",
                                    "content-length": "17",
                                },
                            )
                            self.assertEqual(reply.status_code, 403)
                            self.assertEqual(reply.json(), {"error": "access_denied"})
                            self.assertEqual(reply.headers["cache-control"], "no-store")

            for operation in ("approve_runner", "run", "cancel_run", "recover_run"):
                with self.subTest(operation=operation):
                    result = await self.send(
                        client,
                        "apply",
                        {
                            **selection,
                            "version": imported.json()["version"],
                            "operation_name": operation,
                            "arguments": {},
                        },
                        operation,
                    )
                    self.assertEqual(result.status_code, 422)
                    self.assertEqual(result.json()["code"], "invalid-request")
            intact = await self.send(client, "view", {"baseline": None})
            self.assertEqual(intact.json(), imported.json())
            after = await self.send(client, "export", selection)
            self.assertEqual(after.json(), original_export.json())
            with closing(sqlite3.connect(self.database)) as db:
                self.assertEqual(
                    db.execute("SELECT key FROM operations ORDER BY key").fetchall(),
                    [("imported-report",), ("stage",)],
                )

    async def test_continuing_requirement_owns_criterion_replacement_after_restart(
        self,
    ):
        a = (
            SPEC
            + b"\n## SG-R002\nAnother obligation.\n### SG-R002-AC01\nIt has a criterion.\n"
        )
        b = a.replace(b"-AC01", b"-AC02")
        codes = []
        app = create_app(self.addr, codes.append, workflow=self.workflow())
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            base = (await self.send(client, "stage", self.stage(a), "first")).json()
            pending = (
                await self.send(
                    client,
                    "stage",
                    {
                        **self.stage(b),
                        "baseline": base["current"],
                        "version": base["version"],
                    },
                    "proposal",
                )
            ).json()

        app = create_app(self.addr, codes.append, workflow=self.workflow())
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            data = {
                "baseline": base["current"],
                "version": pending["version"],
                "operation_name": "decide_revision",
                "arguments": {
                    "proposal": pending["revision_proposals"][0]["id"],
                    "classification": "replacement",
                    "decision": "approve",
                    "rationale": "Review the criteria.",
                    "lineage": {
                        "SG-R001-AC01": ["SG-R002-AC02"],
                        "SG-R002-AC01": ["SG-R001-AC02"],
                    },
                },
            }
            failed = await self.send(client, "apply", data, "crossed")
            self.assertEqual(
                (failed.status_code, failed.json()["code"]), (422, "criterion-lineage")
            )
            intact = (
                await self.send(client, "view", {"baseline": base["current"]})
            ).json()
            self.assertEqual(intact, pending)
            data["arguments"]["lineage"] = {
                "SG-R001-AC01": ["SG-R001-AC02"],
                "SG-R002-AC01": ["SG-R002-AC02"],
            }
            approved = await self.send(client, "apply", data, "corrected")
            self.assertEqual(approved.status_code, 200, approved.text)
            self.assertEqual(
                approved.json()["revision_proposals"][0]["state"], "approved"
            )

    async def test_protected_stage_durable_round_trip_and_idempotency(self):
        codes = []
        app = create_app(self.addr, codes.append, workflow=self.workflow())
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            self.assertEqual(
                (await self.send(client, "stage", self.stage(), "once")).status_code,
                403,
            )
            await self.bootstrap(client, codes[0])
            response = await self.send(client, "stage", self.stage(), "once")
            self.assertEqual(response.status_code, 200, response.text)
            view = response.json()
            baseline = view["current"]
            self.assertEqual(view["audit"]["baseline"]["commit"], self.commit)
            self.assertEqual(
                view["audit"]["baseline"]["specification_digest"],
                hashlib.sha256(SPEC).hexdigest(),
            )
            self.assertEqual(view["requirements"][0]["source"].encode(), SPEC)
            kinds = {row["kind"] for row in view["artifacts"]}
            self.assertTrue(
                {"fastapi-route", "next-pages-page", "python-test"} <= kinds, kinds
            )
            self.assertEqual(
                (await self.send(client, "stage", self.stage(), "once")).json()[
                    "current"
                ],
                baseline,
            )
            self.assertEqual(
                (
                    await self.send(client, "stage", self.stage(SPEC + b"\n"), "once")
                ).status_code,
                409,
            )
            old_cookie = client.cookies.get("sg_session_8765")
        restart = create_app(self.addr, codes.append, workflow=self.workflow())
        async with restart.router.lifespan_context(restart):
            client = await self.session(restart)
            client.cookies.set(
                "sg_session_8765", old_cookie, domain="127.0.0.1", path="/"
            )
            self.assertEqual(
                (await self.send(client, "view", {"baseline": baseline})).status_code,
                403,
            )
            await self.bootstrap(client, codes[-1])
            response = await self.send(client, "view", {"baseline": baseline})
            self.assertEqual(response.status_code, 200, response.text)
            view = response.json()
            self.assertEqual(view["current"], baseline)
            self.assertEqual(view["requirements"][0]["source"].encode(), SPEC)

    async def test_foundation_rejects_before_receive_and_sanitizes_or_rolls_back(self):
        workflow = self.workflow()
        codes = []
        app = create_app(self.addr, codes.append, workflow=workflow)
        receives = []
        sent = []

        async def receive():
            receives.append(True)
            return {"type": "http.request", "body": b"forbidden"}

        async def send(message):
            sent.append(message)

        async with app.router.lifespan_context(app):
            await app(
                {
                    "type": "http",
                    "method": "POST",
                    "path": "/api/v1/workflow/stage",
                    "query_string": b"",
                    "scheme": "http",
                    "client": ("127.0.0.1", 4444),
                    "server": ("127.0.0.1", 8765),
                    "headers": [
                        (b"host", self.addr.authority.encode()),
                        (b"origin", self.addr.origin.encode()),
                    ],
                },
                receive,
                send,
            )
            self.assertEqual((sent[0]["status"], receives), (403, []))
            client = await self.session(app)
            await self.bootstrap(client, codes[0])
            marker = b"this-is-only-a-synthetic-password-value"
            denied = await self.send(
                client,
                "stage",
                self.stage(SPEC + b"\npassword = " + marker + b"\n"),
                "secret",
            )
            self.assertEqual(denied.status_code, 422, denied.text)
            self.assertNotIn(marker, denied.content)
            with patch(
                "specguard.workspace.stage_specification",
                side_effect=lambda content, format_: stage_specification(
                    content, format_, inspector=None
                ),
            ):
                unavailable = await self.send(
                    client, "stage", self.stage(), "scanner-unavailable"
                )
            self.assertEqual(unavailable.status_code, 422)
            self.assertEqual(unavailable.json()["code"], "inspection_incomplete")
            with patch.object(
                workflow,
                "_before_commit",
                side_effect=sqlite3.OperationalError("fixture fault"),
            ):
                failed = await self.send(client, "stage", self.stage(), "fault")
            self.assertEqual(failed.status_code, 503, failed.text)
            self.assertIsNone(
                (await self.send(client, "view", {"baseline": None})).json()["current"]
            )
            self.assertEqual(
                (await self.send(client, "stage", self.stage(), "fault")).status_code,
                200,
            )
        for path in self.root.glob("audit.db*"):
            self.assertNotIn(marker, path.read_bytes())

    async def test_authority_at_commit_and_ingress_limits(self):
        workflow = self.workflow()
        codes = []
        now = 0
        app = create_app(self.addr, codes.append, clock=lambda: now, workflow=workflow)
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            self.assertEqual(
                (
                    await self.send(
                        client,
                        "stage",
                        self.stage(),
                        "wrong-host",
                        host="127.0.0.1:8766",
                    )
                ).status_code,
                403,
            )
            self.assertEqual(
                (
                    await self.send(
                        client,
                        "stage",
                        self.stage(),
                        "foreign",
                        origin="https://other.invalid",
                    )
                ).status_code,
                403,
            )
            self.assertEqual(
                (
                    await client.post(
                        "/api/v1/workflow/stage",
                        json=self.stage(),
                        headers={"idempotency-key": "originless"},
                    )
                ).status_code,
                403,
            )
            oversized = await self.send(
                client, "stage", self.stage(), "over", **{"content-length": "25000000"}
            )
            self.assertEqual(oversized.status_code, 413)

            def expire():
                nonlocal now
                now = MAX_SECONDS

            with patch.object(workflow, "_before_commit", side_effect=expire):
                response = await self.send(client, "stage", self.stage(), "expired")
            self.assertEqual(response.status_code, 403)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertIsNone(db.execute("SELECT state FROM audit").fetchone()[0])
            self.assertEqual(
                db.execute("SELECT count(*) FROM operations").fetchone()[0], 0
            )

    async def test_revision_approval_and_origin_survive_reopen(self):
        codes = []
        origins = {
            hashlib.sha256(REPORT).hexdigest(): ReportOrigin(
                self.commit,
                hashlib.sha256(SPEC).hexdigest(),
                "fixture-acquisition-record",
            )
        }
        app = create_app(
            self.addr, codes.append, workflow=self.workflow(report_origins=origins)
        )
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            view = (await self.send(client, "stage", self.stage(), "initial")).json()
            original = view["current"]

            async def mutate(operation, data, key):
                nonlocal view
                response = await self.send(
                    client,
                    operation,
                    {
                        "baseline": view["current"],
                        "version": view["version"],
                        **data,
                    },
                    key,
                )
                self.assertEqual(response.status_code, 200, response.text)
                view = response.json()

            test = next(
                row for row in view["artifacts"] if row["kind"] == "python-test"
            )
            for content, key, status in (
                (REPORT + b"\n", "unknown", "unproven"),
                (REPORT, "known", "matched"),
            ):
                await mutate(
                    "report",
                    {"source": "synthetic.xml", "content": encoded(content)},
                    key,
                )
                report = next(
                    item
                    for item in view["audit"]["reports"]
                    if item["origin_status"] == status
                )
                await mutate(
                    "apply",
                    {
                        "operation_name": "review_assertion",
                        "arguments": {
                            "report_id": report["id"],
                            "result_id": report["results"][0]["id"],
                            "criterion_id": "SG-R001-AC01",
                            "test_id": test["id"],
                            "line": 2,
                            "observed": "failed",
                            "observation": "The required field is absent.",
                            "relevance": "relevant",
                            "rationale": "Reviewed the assertion for the required field.",
                        },
                    },
                    "review-" + key,
                )
                verdict = view["audit"]["criteria"][0]
                self.assertEqual(
                    verdict["verdict"],
                    "unresolved" if status == "unproven" else "failed",
                )
                if status == "unproven":
                    self.assertIn("unproven-report-origin", verdict["reason_codes"])
                    self.assertIsNone(report["origin"])
            await mutate(
                "stage",
                {
                    "revision": self.commit,
                    "format": "markdown",
                    "content": encoded(
                        SPEC.replace(b"required field", b"required fields")
                    ),
                },
                "pending",
            )
            self.assertEqual(view["current"], original)
            proposal = view["revision_proposals"][0]["id"]
            await mutate(
                "apply",
                {
                    "operation_name": "decide_revision",
                    "arguments": {
                        "proposal": proposal,
                        "decision": "approve",
                        "classification": "semantic",
                        "rationale": "The expected shape changed.",
                        "lineage": {},
                    },
                },
                "approval",
            )
            current = view["current"]
            self.assertNotEqual(current, original)
            self.assertEqual(view["audit"]["criteria"][0]["criterion"]["revision"], 2)
            self.assertIn(
                "stale-baseline", view["audit"]["criteria"][0]["reason_codes"]
            )
        restart = create_app(
            self.addr, codes.append, workflow=self.workflow(report_origins=origins)
        )
        async with restart.router.lifespan_context(restart):
            client = await self.session(restart)
            await self.bootstrap(client, codes[-1])
            response = await self.send(client, "export", {"baseline": original})
            self.assertEqual(response.status_code, 200, response.text)
            exported = json.loads(response.json()["export"])
            self.assertEqual(
                exported["baseline"]["specification_digest"],
                hashlib.sha256(SPEC).hexdigest(),
            )
            self.assertEqual(exported["criteria"][0]["verdict"], "failed")
            self.assertEqual(exported["criteria"][0]["criterion"]["revision"], 1)
            known = next(
                report
                for report in exported["reports"]
                if report["origin_status"] == "matched"
            )
            self.assertEqual(
                known["origin"]["acquisition_reference"], "fixture-acquisition-record"
            )
            self.assertRegex(
                exported["assessments"][0]["review"]["reviewer"],
                r"^operator-[a-f0-9]{32}$",
            )

            with closing(sqlite3.connect(self.database)) as db, db:
                (stored,) = db.execute(
                    "SELECT body FROM artifacts WHERE digest=?",
                    (known["artifact_digest"],),
                ).fetchone()
                db.execute(
                    "UPDATE artifacts SET body=? WHERE digest=?",
                    (stored[:-1] + b" ", known["artifact_digest"]),
                )
            response = await self.send(client, "export", {"baseline": original})
            damaged = json.loads(response.json()["export"])
            self.assertEqual(damaged["criteria"][0]["verdict"], "unresolved")
            self.assertIn("altered-artifact", damaged["criteria"][0]["reason_codes"])
            latest = (await self.send(client, "view", {"baseline": current})).json()
            response = await self.send(
                client,
                "report",
                {
                    "baseline": current,
                    "version": latest["version"],
                    "source": "synthetic.xml",
                    "content": encoded(REPORT),
                },
                "reimport-damaged-address",
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(
                all(
                    report["integrity"] == "altered-artifact"
                    for report in response.json()["audit"]["reports"]
                )
            )
            with closing(sqlite3.connect(self.database)) as db, db:
                db.execute(
                    "DELETE FROM artifacts WHERE digest=?", (known["artifact_digest"],)
                )
            nested = (await self.send(client, "view", {"baseline": current})).json()[
                "audit"
            ]["verdict_history"][0]
            direct = (await self.send(client, "view", {"baseline": original})).json()[
                "audit"
            ]
            self.assertEqual(nested["criteria"], direct["criteria"])
            self.assertEqual(nested["reports"], direct["reports"])
            self.assertEqual(nested["reports"][0]["integrity"], "missing-artifact")
            self.assertEqual(nested["criteria"][0]["verdict"], "unresolved")
            self.assertEqual(nested["as_recorded"]["criteria"][0]["verdict"], "failed")
            self.assertEqual(nested["as_recorded"]["reports"][0]["integrity"], "intact")
            latest = (await self.send(client, "view", {"baseline": current})).json()
            payload = {
                "baseline": current,
                "version": latest["version"],
                "source": "synthetic.xml",
                "content": encoded(REPORT),
            }
            for _ in range(2):
                response = await self.send(
                    client, "report", payload, "reimport-missing-address"
                )
                self.assertEqual(response.status_code, 200, response.text)
                self.assertTrue(
                    all(
                        report["integrity"] == "missing-artifact"
                        for report in response.json()["audit"]["reports"]
                    )
                )

    async def test_unavailable_pin_decline_restore_and_active_failure(self):
        root = self.root / "repo"
        fixture_git_command(
            root,
            "commit",
            "--allow-empty",
            "--no-verify",
            "--no-gpg-sign",
            "-qm",
            "candidate",
        )
        candidate = fixture_git_command(root, "rev-parse", "HEAD").decode()
        codes = []

        def service():
            workflow = LocalWorkflow(
                self.database, self.repository, (self.commit, candidate), Path(NODE)
            )
            return create_app(self.addr, codes.append, workflow=workflow)

        app = service()
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            active = (await self.send(client, "stage", self.stage(), "first")).json()[
                "current"
            ]
            await self.send(
                client,
                "stage",
                {
                    **self.stage(SPEC + b"\n"),
                    "baseline": active,
                    "version": 1,
                    "revision": candidate,
                },
                "proposal",
            )

        def object_path(oid):
            return root / ".git" / "objects" / oid[:2] / oid[2:]

        obj = object_path(candidate)
        exact = obj.read_bytes()
        obj.chmod(stat.S_IREAD | stat.S_IWRITE)
        obj.write_bytes(b"invalid object")
        app = service()
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            view = (await self.send(client, "view", {"baseline": active})).json()
            proposal = view["revision_proposals"][0]
            self.assertEqual(proposal["availability"], "unavailable")
            self.assertEqual(
                (await self.send(client, "export", {"baseline": active})).status_code,
                200,
            )
            data = {
                "baseline": active,
                "version": view["version"],
                "operation_name": "decide_revision",
                "arguments": {
                    "proposal": proposal["id"],
                    "decision": "approve",
                    "classification": "semantic",
                    "lineage": {},
                    "rationale": "Review recorded candidate.",
                },
            }
            failed = await self.send(client, "apply", data, "approve")
            self.assertEqual(
                (failed.status_code, failed.json()["code"]),
                (422, "snapshot-unavailable"),
            )
            unchanged = (await self.send(client, "view", {"baseline": active})).json()
            self.assertEqual(unchanged, view)
            data["arguments"]["decision"] = "decline"
            response = await self.send(client, "apply", data, "decline")
            self.assertEqual(
                response.json()["revision_proposals"][0]["state"], "declined"
            )

        obj.write_bytes(exact)
        active_obj = object_path(self.commit)
        active_exact = active_obj.read_bytes()
        active_obj.chmod(stat.S_IREAD | stat.S_IWRITE)
        active_obj.write_bytes(b"invalid active object")
        app = service()
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            failed = await self.send(client, "view", {"baseline": active})
            self.assertEqual(
                (failed.status_code, failed.json()["code"]),
                (422, "snapshot-unavailable"),
            )
        active_obj.write_bytes(active_exact)
        app = service()
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            view = (await self.send(client, "view", {"baseline": active})).json()
            self.assertEqual(view["current"], active)
            self.assertEqual(view["revision_proposals"][0]["availability"], "available")
            response = await self.send(
                client,
                "stage",
                {
                    **self.stage(SPEC + b"\n"),
                    "baseline": active,
                    "version": view["version"],
                    "revision": candidate,
                },
                "repropose",
            )
            self.assertEqual(response.status_code, 200, response.text)
            view = response.json()
            data["version"] = view["version"]
            data["arguments"].update(
                proposal=view["revision_proposals"][-1]["id"], decision="approve"
            )
            response = await self.send(client, "apply", data, "approve-restored")
            self.assertEqual(response.status_code, 200, response.text)
            current = response.json()["current"]

        active_obj.write_bytes(b"invalid historical object")
        app = service()
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            response = await self.send(client, "view", {"baseline": current})
            self.assertEqual(response.status_code, 200, response.text)
            entry = response.json()["audit"]["verdict_history"][0]
            self.assertEqual(entry["evaluation"], "snapshot-unavailable")
            self.assertEqual(entry["criteria"], [])
            self.assertEqual(entry["as_recorded"]["baseline"]["id"], active)
            self.assertEqual(
                (await self.send(client, "view", {"baseline": active})).status_code, 422
            )

    async def test_typed_rules_and_attributed_case_workflow(self):
        from test_local_workflow_reference import REFERENCE

        expected = json.loads(
            (REFERENCE / "SG-05I-G2-check-results.json").read_text(encoding="utf-8")
        )
        source = (
            b"## SG-R024\nValidate discount bounds.\n### SG-R024-AC01\n"
            b"Accept an integer discount up to and including 100 and a decimal price strictly above 2.50.\n"
            b"## SG-R026\nCheck payment and timeout behavior.\n### SG-R026-AC01\n"
            b"Allow payment from review and reject payment from draft.\n### SG-R026-AC02\n"
            b"When the gateway times out, retry is available.\n"
        )
        codes = []
        app = create_app(self.addr, codes.append, workflow=self.workflow())
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            response = await self.send(client, "stage", self.stage(source), "initial")
            self.assertEqual(response.status_code, 200, response.text)
            view = response.json()
            baseline = view["current"]

            async def review(name, arguments, key, expected_status=200):
                nonlocal view
                response = await self.send(
                    client,
                    "apply",
                    {
                        "baseline": baseline,
                        "version": view["version"],
                        "operation_name": name,
                        "arguments": arguments,
                    },
                    key,
                )
                self.assertEqual(response.status_code, expected_status, response.text)
                if expected_status == 200:
                    view = response.json()

            for definition in (
                {
                    "field": "discount",
                    "kind": "integer",
                    "upper": {"value": 100, "inclusive": True},
                },
                {
                    "field": "price",
                    "kind": "decimal",
                    "lower": {"value": "2.50", "inclusive": False},
                    "step": "0.01",
                    "precision": 2,
                },
            ):
                arguments = {
                    "criterion": "SG-R024-AC01",
                    "criterion_revision": 1,
                    "kind": "numeric",
                    "rationale": "Confirmed against the accepted source.",
                    "definition": {
                        **definition,
                        "valid_outcome": "accept",
                        "violation_outcome": "reject",
                    },
                }
                await review(
                    "confirm_rule",
                    {**arguments, "criterion_revision": 2},
                    definition["kind"] + "-stale",
                    422,
                )
                await review(
                    "confirm_rule",
                    {**arguments, "reviewer": "spoof"},
                    definition["kind"] + "-spoof",
                    422,
                )
                await review("confirm_rule", arguments, definition["kind"])

            actual = [
                case["inputs"][0][1:] + [case["expected"]] for case in view["drafts"]
            ]
            self.assertCountEqual(actual, expected["D02"]["numeric_rows"][:6])
            original = view
            integer_rule = {
                "criterion": "SG-R024-AC01",
                "criterion_revision": 1,
                "kind": "numeric",
                "rationale": "Rechecked the same integer boundary.",
                "definition": {
                    "kind": "integer",
                    "field": "discount",
                    "lower": None,
                    "upper": {"value": 100, "inclusive": True},
                    "step": 1,
                    "valid_outcome": "accept",
                    "violation_outcome": "reject",
                },
            }
            await review("confirm_rule", integer_rule, "integer-retry")
            self.assertEqual(len(view["drafts"]), len(original["drafts"]))
            await review("confirm_rule", integer_rule, "integer-retry")
            await review("confirm_rule", integer_rule, "integer-new-key")
            self.assertEqual(view["version"], original["version"])
            self.assertEqual(view["rules"], original["rules"])
            self.assertEqual(view["drafts"], original["drafts"])
            await review(
                "case_decision",
                {
                    "case_id": view["drafts"][0]["revision"]["object_id"],
                    "action": "edit",
                    "expected": "Updated declared outcome",
                    "rationale": "Kept as an explicit revised draft.",
                },
                "edit-generated",
            )
            edited = view["drafts"]
            await review("confirm_rule", integer_rule, "retry-after-edit")
            self.assertEqual(view["drafts"], edited)
            self.assertEqual(view["audit"]["cases"], [])
            draft = view["drafts"][0]
            await review(
                "confirm_rule",
                {
                    "criterion": "SG-R026-AC01",
                    "criterion_revision": 1,
                    "kind": "workflow",
                    "rationale": "Payment depends on the reviewed state.",
                    "definition": {
                        "states": ["draft", "review", "paid"],
                        "transitions": [
                            {
                                "action": "pay",
                                "source": "review",
                                "destination": "paid",
                                "allowed": True,
                                "expected": "accepted",
                            },
                            {
                                "action": "pay",
                                "source": "draft",
                                "destination": "paid",
                                "allowed": False,
                                "expected": "rejected",
                            },
                        ],
                    },
                },
                "payment-rule",
            )
            workflow_cases = {}
            for case in view["drafts"]:
                if case["criterion"]["object_id"] == "SG-R026-AC01":
                    inputs = dict(case["inputs"])
                    workflow_cases[
                        "/".join(inputs[key] for key in ("from", "action", "to"))
                    ] = case["expected"]
            self.assertEqual(
                workflow_cases,
                {
                    key: value
                    for key, value in expected["D02"]["workflow_oracle"].items()
                    if "/pay/" in key
                },
            )
            await review(
                "confirm_rule",
                {
                    "criterion": "SG-R026-AC02",
                    "criterion_revision": 1,
                    "kind": "failure",
                    "rationale": "The specification names this timeout.",
                    "definition": {
                        "condition": "timeout",
                        "trigger": "gateway-timeout",
                        "expected": "retry available",
                    },
                },
                "timeout-rule",
            )
            (timeout,) = [
                case
                for case in view["drafts"]
                if case["criterion"]["object_id"] == "SG-R026-AC02"
            ]
            self.assertEqual(
                {
                    "trigger": dict(timeout["inputs"])["trigger"],
                    "outcome": timeout["expected"],
                },
                expected["D02"]["documented_failure"],
            )
            await review(
                "case_decision",
                {
                    "case_id": draft["revision"]["object_id"],
                    "action": "approve",
                    "rationale": "This outcome matches the declared boundary.",
                },
                "approve",
            )
            case = view["audit"]["cases"][0]
            self.assertEqual(case["expected"], draft["expected"])
            self.assertEqual(case["status"], "no-result")
            self.assertEqual(len(view["drafts"]), 8)
            approved = view
            await review("confirm_rule", integer_rule, "retry-after-approval")
            self.assertEqual(view["rules"], approved["rules"])
            self.assertEqual(view["drafts"], approved["drafts"])
            self.assertEqual(view["audit"]["cases"], approved["audit"]["cases"])

    async def test_loaded_field_rule_preserves_identity_across_case_approval(self):
        codes = []
        app = create_app(self.addr, codes.append, workflow=self.workflow())
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            staged = await self.send(client, "stage", self.stage(), "stage")
            self.assertEqual(staged.status_code, 200, staged.text)
            view = staged.json()
            baseline = view["current"]

            async def apply(operation, arguments, key):
                return await self.send(
                    client,
                    "apply",
                    {
                        "baseline": baseline,
                        "version": view["version"],
                        "operation_name": operation,
                        "arguments": arguments,
                    },
                    key,
                )

            field = {
                "criterion": "SG-R001-AC01",
                "criterion_revision": 1,
                "kind": "field",
                "rationale": "Reviewed against the staged criterion.",
                "definition": {
                    "field": "count",
                    "kind": "integer",
                    "required": True,
                    "valid_example": 7,
                    "valid_outcome": "accept",
                    "missing_outcome": "reject missing",
                    "wrong_type_example": True,
                    "wrong_type_outcome": "reject wrong type",
                },
            }
            confirmed = await apply("confirm_rule", field, "confirm-field")
            self.assertEqual(confirmed.status_code, 200, confirmed.text)
            view = confirmed.json()
            (rule,) = view["rules"]
            self.assertEqual(len(view["drafts"]), 3)
            loaded = rule["definition"]
            self.assertNotIn("allowed_values", field["definition"])
            self.assertIn("allowed_values", loaded)
            self.assertIsNone(loaded["allowed_values"])
            field = {
                **field,
                "definition": loaded,
                "rationale": "Rechecked the loaded field rule.",
            }

            async def assert_unchanged(key):
                retry = await apply("confirm_rule", field, key)
                self.assertEqual(retry.status_code, 200, retry.text)
                actual = retry.json()
                for name in ("rules", "drafts", "version"):
                    self.assertEqual(actual[name], view[name])
                self.assertEqual(actual["audit"]["cases"], view["audit"]["cases"])

            await assert_unchanged("before-approval")
            approval = await apply(
                "case_decision",
                {
                    "case_id": view["drafts"][0]["revision"]["object_id"],
                    "action": "approve",
                    "rationale": "The case matches the declared outcome.",
                },
                "approve-case",
            )
            self.assertEqual(approval.status_code, 200, approval.text)
            view = approval.json()
            self.assertEqual(len(view["audit"]["cases"]), 1)
            self.assertEqual(len(view["drafts"]), 2)
            await assert_unchanged("after-approval")

            for change in ({"valid_example": 8}, {"wrong_type_example": 1}):
                with self.subTest(change=change):
                    rejected = await apply(
                        "confirm_rule",
                        {**field, "definition": {**loaded, **change}},
                        f"modified-{next(iter(change))}",
                    )
                    self.assertEqual(rejected.status_code, 422, rejected.text)
                    self.assertEqual(rejected.json()["code"], "rules-reviewed")
            await assert_unchanged("after-rejected-changes")

    async def test_decline_wording_replacement_split_retirement_and_id_reuse(self):
        def requirement(number, wording):
            identifier = f"SG-R{number:03d}"
            return f"## {identifier}\n{wording}.\n### {identifier}-AC01\nVerify {wording}.\n".encode()

        stable = requirement(4, "scope")
        a = requirement(1, "first obligation")
        b = requirement(2, "replacement obligation")
        c = requirement(3, "first child")
        e = requirement(5, "second child")
        codes = []
        app = create_app(self.addr, codes.append, workflow=self.workflow())
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            response = await self.send(
                client, "stage", self.stage(a + stable), "stage-a"
            )
            self.assertEqual(response.status_code, 200, response.text)
            view = response.json()
            first = view["current"]

            async def change(
                key, source, classification, lineage, decision="approve", status=200
            ):
                nonlocal view
                parent = view["current"]
                proposed = await self.send(
                    client,
                    "stage",
                    {
                        **self.stage(source),
                        "baseline": parent,
                        "version": view["version"],
                    },
                    "stage-" + key,
                )
                self.assertEqual(proposed.status_code, 200, proposed.text)
                view = proposed.json()
                self.assertEqual(view["current"], parent)
                response = await self.send(
                    client,
                    "apply",
                    {
                        "operation_name": "decide_revision",
                        "baseline": parent,
                        "version": view["version"],
                        "arguments": {
                            "proposal": view["revision_proposals"][-1]["id"],
                            "decision": decision,
                            "classification": classification,
                            "lineage": lineage,
                            "rationale": "Reviewed the proposed lineage against this snapshot.",
                        },
                    },
                    "decision-" + key,
                )
                self.assertEqual(response.status_code, status, response.text)
                if status == 200:
                    view = response.json()
                return response

            await change("declined", b + stable, "replacement", {}, "decline")
            self.assertEqual(view["current"], first)
            await change(
                "wording",
                stable + requirement(1, "the first obligation"),
                "wording",
                {},
            )
            self.assertTrue(
                all(
                    row["criterion"]["revision"] == 1
                    for row in view["audit"]["criteria"]
                )
            )
            await change(
                "replacement",
                b + stable,
                "replacement",
                {
                    "SG-R001": ["SG-R002"],
                    "SG-R001-AC01": ["SG-R002-AC01"],
                },
            )
            await change(
                "split",
                c + e + stable,
                "split",
                {
                    "SG-R002": ["SG-R003", "SG-R005"],
                    "SG-R002-AC01": ["SG-R003-AC01", "SG-R005-AC01"],
                },
            )
            await change("retirement", c + stable, "retirement", {})
            self.assertEqual(
                {
                    item["requirement"]["object_id"]
                    for item in view["audit"]["requirements"]
                },
                {"SG-R003", "SG-R004"},
            )
            attempted = await change(
                "reuse", a + c + stable, "semantic", {}, status=422
            )
            self.assertEqual(attempted.json()["code"], "retired-id")
            original = await self.send(client, "view", {"baseline": first})
            self.assertEqual(
                original.json()["audit"]["requirements"][0]["requirement"]["object_id"],
                "SG-R001",
            )
