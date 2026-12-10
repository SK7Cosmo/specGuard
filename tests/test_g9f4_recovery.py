"""Recovery must finish the selected caller's operation in the original audit."""

import json
import multiprocessing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
import test_g9_offline as g9
from playwright.sync_api import expect, sync_playwright
from test_g8_offline import (
    CRASHED_AT_COMMIT,
    bootstrap,
    post,
    stage,
    state,
    workflow_at,
)
from test_g9f_recovery import (
    PENDING,
    SOURCE,
    _open_evidence,
    _serve_until_interrupted,
    _upload,
)
from test_local_ingress import running_server
from test_local_workflow import (
    GIT,
    NODE,
    REPORT,
    LocalWorkflowHarness,
    encoded,
    fixture_git,
)
from test_local_workflow_browser import BROWSER

HEADER = "x-specguard-report-recovery"
STORAGE_REASON = "The audit store could not commit this report import."


def _serve_storage_failure(channel, database, pin):
    workflow = workflow_at(database, pin)
    with (
        patch.object(
            workflow,
            "_before_commit",
            side_effect=sqlite3.OperationalError("private fixture detail"),
        ),
        channel,
        running_server(workflow=workflow) as address,
    ):
        channel.send(address)
        channel.recv()


@unittest.skipUnless(
    BROWSER and GIT and NODE, "approved Chromium, Git and Node required"
)
class ApiBrowserRecovery(unittest.TestCase):
    def test_storage_diagnostic_survives_process_exit_and_browser_reload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            db = root / "audit.db"
            pin = fixture_git(root / "repo")
            with (
                running_server(workflow=workflow_at(db, pin)) as (origin, code),
                httpx.Client(base_url=origin, trust_env=False) as client,
            ):
                bootstrap(client, origin, code).raise_for_status()
                v = stage(client, origin, pin).raise_for_status().json()
            before = state(db)
            ctx = multiprocessing.get_context("spawn")
            parent, child = ctx.Pipe()
            server = ctx.Process(target=_serve_storage_failure, args=(child, db, pin))
            server.start()
            child.close()
            try:
                self.assertTrue(parent.poll(25))
                origin, code = parent.recv()
                with httpx.Client(base_url=origin, trust_env=False) as client:
                    bootstrap(client, origin, code).raise_for_status()
                    body = {
                        "source": SOURCE,
                        "content": encoded(PENDING),
                        "baseline": v["current"],
                        "version": v["version"],
                    }
                    response = post(client, origin, "report", body, "handled")
                    self.assertEqual(response.status_code, 503)
                parent.send("stop")
                server.join(20)
                self.assertEqual(server.exitcode, 0)
            finally:
                parent.close()
                if server.is_alive():
                    server.terminate()
                    server.join(5)
                server.close()
            self.assertEqual(state(db)[:2], before[:2])
            with (
                running_server(workflow=workflow_at(db, pin)) as (origin, code),
                sync_playwright() as pw,
                pw.chromium.launch(
                    executable_path=BROWSER, args=["--disable-background-networking"]
                ) as browser,
            ):
                session, page = _open_evidence(browser, origin, code)
                history = page.get_by_role("region", name="Report import recovery")
                expect(history).to_contain_text(STORAGE_REASON)
                page.reload()
                expect(history).to_contain_text(STORAGE_REASON)
                expect(history).not_to_contain_text("private fixture detail")
                _upload(page)
                expect(history).to_contain_text("Result recorded")
                expect(history).not_to_contain_text(STORAGE_REASON)
                page.reload()
                expect(history).to_contain_text("Result recorded")
                session.close()
            terminal = state(db)
            self.assertEqual(
                [r[1] for r in terminal[2] if r[0] == "report"], ["handled"]
            )
            self.assertEqual(len(terminal[1]), 1)

    def test_api_interruption_browser_retry_and_original_api_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            db = root / "audit.db"
            pin = fixture_git(root / "repo")
            with (
                running_server(workflow=workflow_at(db, pin)) as (origin, code),
                httpx.Client(base_url=origin, trust_env=False) as client,
            ):
                bootstrap(client, origin, code).raise_for_status()
                view = stage(client, origin, pin).raise_for_status().json()
                baseline = view["current"]
                selection = {"baseline": baseline}
                view = (
                    post(
                        client,
                        origin,
                        "report",
                        {
                            **selection,
                            "version": view["version"],
                            "source": "prior.xml",
                            "content": encoded(REPORT),
                        },
                        "prior-report",
                    )
                    .raise_for_status()
                    .json()
                )
                (route,) = [
                    r["id"] for r in view["artifacts"] if r["kind"] == "fastapi-route"
                ]
                view = (
                    post(
                        client,
                        origin,
                        "apply",
                        {
                            **selection,
                            "version": view["version"],
                            "operation_name": "manual_trace",
                            "arguments": {
                                "target": "SG-R001-AC01",
                                "artifact_id": route,
                                "rationale": "Reviewed the pinned route.",
                            },
                        },
                        "prior-link",
                    )
                    .raise_for_status()
                    .json()
                )
                prior = (
                    post(client, origin, "export", selection)
                    .raise_for_status()
                    .json()["export"]
                )
            before = state(db)
            body = {
                "version": view["version"],
                "baseline": baseline,
                "content": encoded(PENDING),
                "source": SOURCE,
            }
            key = "review-api-key"
            ctx = multiprocessing.get_context("spawn")
            parent, child = ctx.Pipe()
            service = ctx.Process(
                target=_serve_until_interrupted, args=(child, db, pin)
            )
            service.start()
            child.close()
            try:
                self.assertTrue(parent.poll(25))
                origin, code = parent.recv()
                with httpx.Client(base_url=origin, trust_env=False) as client:
                    bootstrap(client, origin, code).raise_for_status()
                    with self.assertRaises(
                        (httpx.ReadError, httpx.RemoteProtocolError)
                    ):
                        post(client, origin, "report", body, key)
                service.join(20)
                self.assertEqual(service.exitcode, CRASHED_AT_COMMIT)
            finally:
                parent.close()
                if service.is_alive():
                    service.terminate()
                    service.join(5)
                service.close()
            crashed = state(db)
            self.assertEqual(before[:2], crashed[:2])
            (intent,) = set(crashed[2]) - set(before[2])
            self.assertEqual(intent[:2], ("report-intent", key))
            with (
                running_server(workflow=workflow_at(db, pin)) as (origin, code),
                sync_playwright() as pw,
                pw.chromium.launch(
                    executable_path=BROWSER, args=["--disable-background-networking"]
                ) as browser,
            ):
                session, page = _open_evidence(browser, origin, code)
                with httpx.Client(
                    base_url=origin,
                    trust_env=False,
                    cookies={c["name"]: c["value"] for c in session.cookies()},
                ) as client:
                    self.assertEqual(
                        post(client, origin, "export", selection).json()["export"],
                        prior,
                    )
                    history = page.get_by_role("region", name="Report import recovery")
                    expect(history).to_contain_text("Select the same JUnit file")
                    (entry,) = post(client, origin, "view", selection).json()[
                        "report_recovery"
                    ]
                    self.assertTrue(entry["retry_available"])
                    with page.expect_request("**/api/v1/workflow/report") as attempted:
                        _upload(page)
                    self.assertNotEqual(attempted.value.headers["idempotency-key"], key)
                    self.assertEqual(
                        attempted.value.headers[HEADER], entry["reference"]
                    )
                    expect(
                        page.get_by_text("JUnit report imported.", exact=True)
                    ).to_be_visible()
                    page.reload()
                    expect(history).to_contain_text("Result recorded")
                    expect(history).to_contain_text(entry["reference"])
                    terminal = state(db)
                    (receipt,) = [r for r in terminal[2] if r[:2] == ("report", key)]
                    self.assertEqual(receipt[2:], (intent[2], baseline))
                    self.assertEqual(len(terminal[1]), len(before[1]) + 1)
                    self.assertTrue(set(before[1]).issubset(terminal[1]))
                    self.assertEqual(
                        len([r for r in terminal[2] if r[0] == "report"]), 2
                    )
                    for _ in range(2):
                        result = (
                            post(client, origin, "report", body, key)
                            .raise_for_status()
                            .json()
                        )
                        self.assertEqual(result["version"], view["version"] + 1)
                        self.assertEqual(len(result["audit"]["reports"]), 2)
                        self.assertEqual(
                            result["audit"]["links"], view["audit"]["links"]
                        )
                        self.assertEqual(
                            result["report_recovery"][0]["status"], "recorded"
                        )
                        self.assertEqual(state(db), terminal)
                    session.close()


class StorageRecovery(LocalWorkflowHarness):
    authenticated = g9.G9OfflineTests.authenticated
    ok = g9.G9OfflineTests.ok
    write = g9.G9OfflineTests.write
    review = g9.G9OfflineTests.review
    collect_evidence = g9.G9OfflineTests.collect_evidence
    export = g9.G9OfflineTests.export

    async def test_failed_commit_reopens_with_operation_diagnostic(self):
        async with self.authenticated(report_source=g9.SPEC) as client:
            view = await self.ok(client, "stage", self.stage(), "stage")
            view = await self.collect_evidence(client, view, [g9.FIELD_REVIEW])
            (route,) = [
                r["id"] for r in view["artifacts"] if r["kind"] == "fastapi-route"
            ]
            view = await self.review(
                client,
                view,
                "manual_trace",
                {"target": "SG-R001-AC01", "artifact_id": route},
                "prior-reviewed",
                "Reviewed the pinned route.",
            )
            baseline = view["current"]
            prior = await self.export(client, baseline)
            before = state(self.database)
            body = {
                "baseline": baseline,
                "version": view["version"],
                "content": encoded(REPORT.replace(b"test_field", b"test_second")),
                "source": SOURCE,
            }
            with patch.object(
                g9.LocalWorkflow,
                "_before_commit",
                side_effect=sqlite3.OperationalError("private simulated storage error"),
            ):
                response = await self.send(client, "report", body, "pending-report")
            self.assertEqual(
                (response.status_code, response.json()["code"]),
                (503, "audit-store-unavailable"),
            )
            self.assertNotIn("private simulated", response.text)
        async with self.authenticated(report_source=g9.SPEC) as client:
            self.assertEqual(await self.export(client, baseline), prior)
            rolled_back = state(self.database)
            self.assertEqual(rolled_back[:2], before[:2])
            (intent,) = set(rolled_back[2]) - set(before[2])
            self.assertEqual(intent[:2], ("report-intent", "pending-report"))
            for _ in range(2):
                opened = await self.ok(client, "view", {"baseline": baseline})
                (record,) = opened["report_recovery"]
                self.assertEqual(
                    (record["status"], record["reason"], record["retry_available"]),
                    ("incomplete", STORAGE_REASON, True),
                )
                self.assertNotIn("private simulated", json.dumps(opened))
                self.assertEqual(opened["audit"]["links"], view["audit"]["links"])
            for _ in range(2):
                result = await self.ok(client, "report", body, "pending-report")
                self.assertEqual(len(result["audit"]["reports"]), 2)
                self.assertEqual(result["version"], view["version"] + 1)
                (updated,) = result["report_recovery"]
                self.assertEqual(
                    (
                        updated["reference"],
                        updated["status"],
                        updated["retry_available"],
                    ),
                    (record["reference"], "recorded", False),
                )
                self.assertNotEqual(updated["reason"], STORAGE_REASON)
            end = state(self.database)
            receipts = [r for r in end[2] if r[:2] == ("report", "pending-report")]
            self.assertEqual(
                receipts, [("report", "pending-report", intent[2], baseline)]
            )
            self.assertEqual(len(end[1]), len(before[1]) + 1)

    async def test_selected_reference_isolated_by_key_audit_fields_and_revision(self):
        async with self.authenticated() as client:
            v = await self.ok(client, "stage", self.stage(), "stage")
            baseline = v["current"]
            body = {
                "baseline": baseline,
                "source": SOURCE,
                "content": encoded(PENDING),
                "version": v["version"],
            }
            with patch.object(
                g9.LocalWorkflow,
                "_before_commit",
                side_effect=sqlite3.OperationalError(),
            ):
                for key in ("one", "two"):
                    self.assertEqual(
                        (await self.send(client, "report", body, key)).status_code, 503
                    )
            view = await self.ok(client, "view", {"baseline": baseline})
            one, two = view["report_recovery"]
            self.assertNotEqual(one["reference"], two["reference"])
            frozen = state(self.database)

            async def resume(attempt, data):
                return await self.send(
                    client,
                    "report",
                    data,
                    "browser-request",
                    **{HEADER: attempt["reference"]},
                )

            for changes in (
                {"source": "another.xml"},
                {"content": encoded(REPORT)},
                {"baseline": "wrong"},
                {"version": v["version"] + 1},
            ):
                response = await resume(one, body | changes)
                self.assertEqual(
                    (response.status_code, response.json()["code"]),
                    (409, "recovery-conflict"),
                )
            for invalid in ("f" * 32, "bad"):
                response = await resume({"reference": invalid}, body)
                self.assertIn(response.status_code, (400, 409))
            modified = await self.send(
                client, "report", body | {"source": "another.xml"}, "one"
            )
            self.assertEqual(modified.json()["code"], "idempotency-conflict")
            with patch.object(self, "database", self.root / "other.db"):
                async with self.authenticated() as other:
                    await self.ok(other, "stage", self.stage(), "stage")
                    denied = await self.send(
                        other, "report", body, "one", **{HEADER: one["reference"]}
                    )
                    self.assertEqual(denied.json()["code"], "recovery-conflict")
            cookies = dict(client.cookies)
            client.cookies.clear()
            self.assertEqual((await resume(one, body)).status_code, 403)
            client.cookies.update(cookies)
            self.assertEqual(state(self.database), frozen)
            # Browser serialization changes field order. Choose the second caller.
            reordered = dict(reversed(list(body.items())))
            result = (await resume(two, reordered)).raise_for_status().json()
            first, second = result["report_recovery"]
            self.assertEqual(
                (first["status"], first["retry_available"], first["reason"]),
                ("incomplete", False, STORAGE_REASON),
            )
            self.assertEqual(
                (second["reference"], second["status"]), (two["reference"], "recorded")
            )
            terminal = state(self.database)
            self.assertEqual([r[1] for r in terminal[2] if r[0] == "report"], ["two"])
            self.assertEqual((await resume(one, body)).json()["code"], "stale-view")
            self.assertEqual(
                (await self.send(client, "report", body, "fresh")).json()["code"],
                "stale-view",
            )
            for _ in range(2):
                await self.ok(client, "report", body, "two")
                self.assertEqual((await resume(two, reordered)).status_code, 200)
            self.assertEqual(state(self.database), terminal)
            new = await self.ok(
                client, "report", body | {"version": result["version"]}, "separate"
            )
            self.assertEqual(new["version"], result["version"] + 1)
            self.assertEqual(
                [r[1] for r in state(self.database)[2] if r[0] == "report"],
                ["separate", "two"],
            )
            self.assertEqual(state(self.database)[1], terminal[1])
