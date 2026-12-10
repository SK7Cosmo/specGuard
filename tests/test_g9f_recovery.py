"""Observe the same interrupted report through Chrome and durable SQLite state."""

import json
import multiprocessing
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright
from test_g6f_browser import navigate
from test_g8_offline import (
    CRASHED_AT_COMMIT,
    bootstrap,
    post,
    stage,
    state,
    workflow_at,
)
from test_local_ingress import running_server
from test_local_workflow import GIT, NODE, REPORT, encoded, fixture_git
from test_local_workflow_browser import BROWSER

SOURCE = "pending.xml"
PENDING = REPORT.replace(b"test_field", b"test_retry")


def _serve_until_interrupted(channel, database, commit):
    workflow = workflow_at(database, commit)
    workflow._before_commit = lambda: os._exit(CRASHED_AT_COMMIT)
    with channel, running_server(workflow=workflow) as address:
        channel.send(address)
        channel.recv()


def _open_evidence(browser, origin, code):
    context = browser.new_context(service_workers="block")
    context.route(
        "**/*",
        lambda route: (
            route.continue_()
            if route.request.url.startswith(origin + "/")
            else route.abort()
        ),
    )
    page = context.new_page()
    page.goto(origin)
    page.get_by_label("Terminal code").fill(code)
    page.get_by_role("button", name="Start session").click()
    navigate(page, "Evidence Vault")
    expect(page.get_by_role("heading", name="Import JUnit XML")).to_be_visible()
    return context, page


def _upload(page):
    page.get_by_label("JUnit report").set_input_files(
        {
            "name": SOURCE,
            "mimeType": "application/xml",
            "buffer": PENDING,
        }
    )
    page.get_by_role("button", name="Import report", exact=True).click()


@unittest.skipUnless(
    BROWSER and GIT and NODE, "approved Chromium, Git and Node required"
)
class ReportRecoveryTests(unittest.TestCase):
    def test_crashed_import_reopens_with_its_reason_and_retries_exactly_once(self):
        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as playwright:
            root = Path(scratch).resolve()
            database = root / "audit.db"
            commit = fixture_git(root / "repo")
            with (
                running_server(workflow=workflow_at(database, commit)) as (
                    origin,
                    code,
                ),
                httpx.Client(base_url=origin, trust_env=False) as client,
            ):
                self.assertEqual(bootstrap(client, origin, code).status_code, 204)
                audit = stage(client, origin, commit).raise_for_status().json()
                baseline = audit["current"]
                audit = (
                    post(
                        client,
                        origin,
                        "report",
                        {
                            "baseline": baseline,
                            "version": audit["version"],
                            "source": "prior.xml",
                            "content": encoded(REPORT),
                        },
                        "prior-report",
                    )
                    .raise_for_status()
                    .json()
                )
                (route,) = [
                    i["id"] for i in audit["artifacts"] if i["kind"] == "fastapi-route"
                ]
                audit = (
                    post(
                        client,
                        origin,
                        "apply",
                        {
                            "baseline": baseline,
                            "version": audit["version"],
                            "operation_name": "manual_trace",
                            "arguments": {
                                "target": "SG-R001-AC01",
                                "artifact_id": route,
                                "rationale": "Reviewed the pinned fixture route.",
                            },
                        },
                        "prior-link",
                    )
                    .raise_for_status()
                    .json()
                )
                view_args = {"baseline": baseline}
                prior_export = (
                    post(client, origin, "export", view_args)
                    .raise_for_status()
                    .json()["export"]
                )
            prior = state(database)
            process_context = multiprocessing.get_context("spawn")
            parent, child = process_context.Pipe()
            crash = process_context.Process(
                target=_serve_until_interrupted, args=(child, database, commit)
            )
            crash.start()
            child.close()
            try:
                self.assertTrue(
                    parent.poll(25), "fault-injection service did not start"
                )
                origin, code = parent.recv()
                with playwright.chromium.launch(
                    executable_path=BROWSER, args=["--disable-background-networking"]
                ) as browser:
                    context, page = _open_evidence(browser, origin, code)
                    with page.expect_request("**/api/v1/workflow/report") as attempted:
                        _upload(page)
                    request = attempted.value
                    body = request.post_data_buffer
                    operation_key = request.headers["idempotency-key"]
                    expect(
                        page.get_by_role("alert").filter(
                            has_text="service is unreachable"
                        )
                    ).to_be_visible()
                    crash.join(20)
                    self.assertEqual(crash.exitcode, CRASHED_AT_COMMIT)
                    context.close()

                    # The failed write published neither the artifact nor the audit graph.
                    after_crash = state(database)
                    self.assertEqual(after_crash[:2], prior[:2])
                    self.assertEqual(
                        [row for row in after_crash[2] if row[0] == "report"],
                        [row for row in prior[2] if row[0] == "report"],
                    )
                    (intent,) = set(after_crash[2]) - set(prior[2])
                    self.assertEqual(intent[:2], ("report-intent", operation_key))
                    self.assertEqual(
                        json.loads(intent[3]),
                        {
                            "baseline": baseline,
                            "version": audit["version"],
                            "source": SOURCE,
                        },
                    )
                    with (
                        running_server(workflow=workflow_at(database, commit)) as (
                            reopened,
                            code,
                        ),
                        httpx.Client(base_url=reopened, trust_env=False) as client,
                    ):
                        self.assertEqual(
                            post(client, reopened, "view", view_args).status_code, 403
                        )
                        headers = {
                            "Origin": reopened,
                            "Content-Type": "application/json",
                            "Idempotency-Key": operation_key,
                        }
                        self.assertEqual(
                            client.post(
                                "/api/v1/workflow/report", headers=headers, content=body
                            ).status_code,
                            403,
                        )
                        self.assertEqual(state(database), after_crash)
                        context, page = _open_evidence(browser, reopened, code)
                        client.cookies.update(
                            {item["name"]: item["value"] for item in context.cookies()}
                        )
                        self.assertEqual(
                            post(client, reopened, "export", view_args)
                            .raise_for_status()
                            .json()["export"],
                            prior_export,
                        )
                        history = page.get_by_role(
                            "region", name="Report import recovery"
                        )
                        expect(history).to_contain_text(SOURCE)
                        expect(history).to_contain_text(
                            "No result was recorded for this report import."
                        )
                        page.reload()
                        expect(history).to_contain_text(SOURCE)
                        expect(
                            page.get_by_text("prior.xml", exact=False)
                        ).to_be_visible()
                        reopened_view = (
                            post(client, reopened, "view", view_args)
                            .raise_for_status()
                            .json()
                        )
                        (record,) = reopened_view["report_recovery"]
                        self.assertEqual(
                            (record["source"], record["status"]),
                            (SOURCE, "incomplete"),
                        )
                        self.assertNotIn(operation_key, json.dumps(reopened_view))

                        modified = json.loads(body) | {"source": "changed.xml"}
                        denied = client.post(
                            "/api/v1/workflow/report", headers=headers, json=modified
                        )
                        self.assertEqual(
                            (denied.status_code, denied.json()["code"]),
                            (409, "idempotency-conflict"),
                        )
                        expect(history).not_to_contain_text("changed.xml")
                        with page.expect_request(
                            "**/api/v1/workflow/report"
                        ) as retried:
                            _upload(page)
                        self.assertEqual(retried.value.post_data_buffer, body)
                        self.assertEqual(
                            retried.value.headers["idempotency-key"], operation_key
                        )
                        expect(
                            page.get_by_text("JUnit report imported.", exact=True)
                        ).to_be_visible()
                        expect(history).to_contain_text("Result recorded")
                        expect(history).to_contain_text(record["reference"])
                        for _ in range(2):
                            replay = (
                                client.post(
                                    "/api/v1/workflow/report",
                                    headers=headers,
                                    content=body,
                                )
                                .raise_for_status()
                                .json()
                            )
                            self.assertEqual(len(replay["audit"]["reports"]), 2)
                        self.assertEqual(
                            replay["audit"]["links"], audit["audit"]["links"]
                        )
                        self.assertEqual(
                            replay["report_recovery"][0]["reference"],
                            record["reference"],
                        )
                        stale = client.post(
                            "/api/v1/workflow/report",
                            headers=headers | {"Idempotency-Key": "unrelated-stale"},
                            json=modified,
                        )
                        self.assertEqual(
                            (stale.status_code, stale.json()["code"]),
                            (409, "stale-view"),
                        )
                        self.assertEqual(
                            post(client, reopened, "view", view_args)
                            .raise_for_status()
                            .json()["report_recovery"],
                            replay["report_recovery"],
                        )
                        page.reload()
                        expect(history).to_contain_text("Result recorded")
                        expect(history).to_contain_text(record["reference"])
                        context.close()

                    with closing(sqlite3.connect(database)) as db:
                        self.assertEqual(
                            db.execute("PRAGMA integrity_check").fetchone(), ("ok",)
                        )
                        committed = db.execute(
                            "SELECT count(*) FROM operations WHERE operation='report' AND key=?",
                            (operation_key,),
                        ).fetchone()
                        self.assertEqual(committed, (1,))
                    self.assertEqual(len(state(database)[1]), len(prior[1]) + 1)
            finally:
                parent.close()
                if crash.is_alive():
                    crash.terminate()
                    crash.join(5)
                crash.close()
