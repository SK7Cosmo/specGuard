"""Independent corrected oracles for the preserved G9F3 and G4A probes."""

import json
import multiprocessing
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from hashlib import sha256
from hmac import digest
from pathlib import Path
from unittest.mock import patch

import httpx
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from sg05i_g4a_checks import IndependentChecks
from test_g8_offline import bootstrap, post, stage, workflow_at
from test_g9f_recovery import (
    PENDING,
    SOURCE,
    _open_evidence,
    _serve_until_interrupted,
    _upload,
)
from test_local_ingress import running_server
from test_local_workflow import REPORT, SPEC, encoded, fixture_git
from test_local_workflow_browser import BROWSER

HEADER = "x-specguard-report-recovery"
PRIVATE_DETAIL = "Synthetic private fault detail"
STORAGE_REASON = "The audit store could not commit this report import."


def persisted(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        return (
            db.execute("SELECT * FROM audit").fetchall(),
            db.execute("SELECT * FROM artifacts ORDER BY digest").fetchall(),
            db.execute("SELECT * FROM operations ORDER BY operation,key").fetchall(),
        )


def supplied(client, base, raw, key, **headers):
    return client.post(
        "/api/v1/workflow/report",
        content=raw,
        headers={
            "Origin": base,
            "Content-Type": "application/json",
            "Idempotency-Key": key,
            **headers,
        },
    )


def serve_rollback(channel, database, pin):
    workflow = workflow_at(database, pin)
    with (
        patch.object(
            workflow,
            "_before_commit",
            side_effect=sqlite3.OperationalError(PRIVATE_DETAIL),
        ),
        channel,
        running_server(workflow=workflow) as address,
    ):
        channel.send(address)
        channel.recv()


class BrowserClosure(unittest.TestCase):
    def test_original_caller_receipt_after_hard_exit(self):
        self.check_reopen(abrupt=True)

    def test_handled_rollback_visible_after_process_restart(self):
        self.check_reopen(abrupt=False)

    def check_reopen(self, *, abrupt):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            database = root / "audit.db"
            pin = fixture_git(root / "repo")
            with (
                running_server(workflow=workflow_at(database, pin)) as (origin, code),
                httpx.Client(base_url=origin, trust_env=False) as client,
            ):
                self.assertEqual(bootstrap(client, origin, code).status_code, 204)
                v = stage(client, origin, pin).raise_for_status().json()
                selection = {"baseline": v["current"]}
                v = (
                    post(
                        client,
                        origin,
                        "report",
                        selection
                        | {
                            "version": v["version"],
                            "source": "prior.xml",
                            "content": encoded(REPORT),
                        },
                        "prior-report",
                    )
                    .raise_for_status()
                    .json()
                )
                (route,) = [
                    item["id"]
                    for item in v["artifacts"]
                    if item["kind"] == "fastapi-route"
                ]
                v = (
                    post(
                        client,
                        origin,
                        "apply",
                        selection
                        | {
                            "version": v["version"],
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
            frozen = persisted(database)
            body = {
                "version": v["version"],
                **selection,
                "content": encoded(PENDING),
                "source": SOURCE,
            }
            raw = json.dumps(body, indent=2).encode()
            key = "review-api-key" if abrupt else "pending-report"
            expected_binding = digest(frozen[0][0][3], raw, "sha256")
            ctx = multiprocessing.get_context("spawn")
            parent, child = ctx.Pipe()
            process = ctx.Process(
                target=_serve_until_interrupted if abrupt else serve_rollback,
                args=(child, database, pin),
            )
            process.start()
            child.close()
            try:
                self.assertTrue(parent.poll(25))
                origin, code = parent.recv()
                with httpx.Client(base_url=origin, trust_env=False) as client:
                    self.assertEqual(bootstrap(client, origin, code).status_code, 204)
                    if abrupt:
                        with self.assertRaises(
                            (httpx.ReadError, httpx.RemoteProtocolError)
                        ):
                            supplied(client, origin, raw, key)
                    else:
                        response = supplied(client, origin, raw, key)
                        self.assertEqual(
                            (response.status_code, response.json()["code"]),
                            (503, "audit-store-unavailable"),
                        )
                        self.assertNotIn(PRIVATE_DETAIL, response.text)
                        parent.send("stop")
                process.join(20)
                self.assertEqual(process.exitcode, 79 if abrupt else 0)
            finally:
                parent.close()
                if process.is_alive():
                    process.terminate()
                    process.join(5)
                process.close()

            rolled_back = persisted(database)
            self.assertEqual(rolled_back[:2], frozen[:2])
            self.assertTrue(set(frozen[2]).issubset(rolled_back[2]))
            (intent,) = set(rolled_back[2]) - set(frozen[2])
            self.assertEqual(intent[:3], ("report-intent", key, expected_binding))
            description = json.loads(intent[3])
            self.assertEqual(
                set(description),
                {"baseline", "version", "source", "field_binding"}
                | (set() if abrupt else {"failure"}),
            )
            self.assertEqual(
                description.get("failure"),
                None if abrupt else "audit-store-unavailable",
            )
            reference = digest(expected_binding, key.encode(), "sha256").hex()[:32]
            reason = (
                "No result was recorded for this report import."
                if abrupt
                else STORAGE_REASON
            )

            with (
                running_server(workflow=workflow_at(database, pin)) as (origin, code),
                httpx.Client(base_url=origin, trust_env=False) as client,
                sync_playwright() as playwright,
                playwright.chromium.launch(
                    executable_path=BROWSER, args=["--disable-background-networking"]
                ) as browser,
            ):
                self.assertEqual(
                    supplied(
                        client, origin, raw, key, **{HEADER: reference}
                    ).status_code,
                    403,
                )
                self.assertEqual(persisted(database), rolled_back)
                session, page = _open_evidence(browser, origin, code)
                client.cookies.update(
                    {item["name"]: item["value"] for item in session.cookies()}
                )
                self.assertEqual(
                    post(client, origin, "export", selection).json()["export"], prior
                )
                recovery = page.get_by_role("region", name="Report import recovery")
                for _ in range(2):
                    expect(recovery).to_contain_text(reason)
                    expect(recovery).to_contain_text(reference)
                    expect(recovery).to_contain_text("Select the same JUnit file")
                    expect(recovery).not_to_contain_text(PRIVATE_DETAIL)
                    page.reload()
                opened = (
                    post(client, origin, "view", selection).raise_for_status().json()
                )
                self.assertEqual(opened["audit"]["links"], v["audit"]["links"])
                self.assertEqual(opened["version"], v["version"])
                self.assertNotIn(key, json.dumps(opened["report_recovery"]))
                wrong = json.dumps(body | {"source": "changed.xml"}, indent=2).encode()
                for candidate, candidate_key, header, expected in (
                    (wrong, key, {}, "idempotency-conflict"),
                    (
                        wrong,
                        "different-transport",
                        {HEADER: reference},
                        "recovery-conflict",
                    ),
                ):
                    refused = supplied(
                        client, origin, candidate, candidate_key, **header
                    )
                    self.assertEqual(
                        (refused.status_code, refused.json()["code"]), (409, expected)
                    )
                    self.assertEqual(persisted(database), rolled_back)
                with page.expect_request("**/api/v1/workflow/report") as request:
                    _upload(page)
                self.assertEqual(request.value.headers[HEADER], reference)
                self.assertNotEqual(request.value.headers["idempotency-key"], key)
                self.assertNotEqual(request.value.post_data_buffer, raw)
                self.assertEqual(json.loads(request.value.post_data_buffer), body)
                expect(
                    page.get_by_text("JUnit report imported.", exact=True)
                ).to_be_visible()
                page.reload()
                expect(recovery).to_contain_text("Result recorded")
                expect(recovery).to_contain_text(reference)
                terminal = persisted(database)
                self.assertTrue(set(frozen[2]).issubset(terminal[2]))
                self.assertTrue(set(frozen[1]).issubset(terminal[1]))
                (new_artifact,) = set(terminal[1]) - set(frozen[1])
                self.assertEqual(sha256(new_artifact[1]).hexdigest(), new_artifact[0])
                self.assertEqual(
                    [
                        row
                        for row in terminal[2]
                        if row[0] == "report" and row[1] != "prior-report"
                    ],
                    [("report", key, expected_binding, selection["baseline"])],
                )
                stale = supplied(client, origin, raw, "fresh-key")
                self.assertEqual(
                    (stale.status_code, stale.json()["code"]), (409, "stale-view")
                )
                for _ in range(2):
                    replay = (
                        supplied(client, origin, raw, key).raise_for_status().json()
                    )
                    self.assertEqual(replay["version"], v["version"] + 1)
                    self.assertEqual(len(replay["audit"]["reports"]), 2)
                    self.assertEqual(replay["audit"]["links"], v["audit"]["links"])
                    self.assertEqual(
                        replay["report_recovery"][0]["reference"], reference
                    )
                    self.assertEqual(persisted(database), terminal)
                session.close()
            print(
                json.dumps(
                    {
                        "kind": "hard-exit" if abrupt else "handled-rollback",
                        "start_version": v["version"],
                        "end_version": replay["version"],
                        "reference": reference,
                        "operation_binding": expected_binding.hex(),
                        "prior_export_sha256": sha256(prior.encode()).hexdigest(),
                        "previous_artifacts": len(frozen[1]),
                        "new_artifact": new_artifact[0],
                        "terminal_receipt_count": 1,
                        "exact_replays": 2,
                        "previous_links": len(v["audit"]["links"]),
                    },
                    sort_keys=True,
                )
            )


class G4ARollback(IndependentChecks):
    async def test_corrected_transaction_and_sink_oracle(self):
        markers = (
            b"sk-synth-G4A_Synthetic_Only_12345",
            b"g4a-fixture-password-12345",
            b"-----BEGIN PRIVATE KEY-----",
        )
        # Preserve the archived probe's input variants and negative controls.
        yaml_source = b"""schema_version: 1
requirements:
  - id: SG-R001
    feature: Fixture
    type: functional
    description: Synthetic requirement.
    priority: P0
    acceptance_criteria:
      - id: SG-R001-AC01
        expected: Retain original bytes.
    verification_method: automated_test
    sources: []
    depends_on: []
"""
        inputs = (b"# " + markers[0], b'password: "' + markers[1] + b'"', markers[2])
        workflow = self.workflow()
        async with self.client(workflow) as client:
            view = await self.ok(client, "stage", self.stage(), "base")
            baseline = {"baseline": view["current"]}
            self.assertEqual(view["requirements"][0]["source"].encode(), SPEC)
            original = persisted(self.database)
            for format_, clean in (("markdown", SPEC), ("yaml-v1", yaml_source)):
                for index, value in enumerate(inputs):
                    response = await self.send(
                        client,
                        "stage",
                        self.stage(value + b"\n" + clean)
                        | baseline
                        | {"version": view["version"], "format": format_},
                        f"{format_}-{index}",
                    )
                    self.assertEqual(response.status_code, 422)
                    self.assertIn("secret", response.json()["code"])
                    self.assertTrue(
                        all(marker not in response.content for marker in markers)
                    )
            sentinel = self.root / "no-external-read.txt"
            sentinel.write_bytes(b"Independent retrieval sentinel")
            rejected = (
                b"<testsuite><testcase",
                b'<!DOCTYPE testsuite SYSTEM "'
                + sentinel.as_uri().encode()
                + b'"><testsuite/>',
                b'<!DOCTYPE testsuite SYSTEM "https://fixture.invalid/"><testsuite/>',
                b'<!DOCTYPE testsuite [<!ENTITY mark "fixture">]><testsuite>&mark;</testsuite>',
                b"<testsuites>"
                + b"<testsuite>" * 65
                + b"</testsuite>" * 65
                + b"</testsuites>",
            )
            body = baseline | {
                "version": view["version"],
                "source": "failing.xml",
                "content": encoded(REPORT),
            }
            for index, raw in enumerate(rejected):
                response = await self.send(
                    client,
                    "report",
                    body | {"source": "negative.xml", "content": encoded(raw)},
                    f"rejected-{index}",
                )
                self.assertEqual(response.status_code, 422)
                self.assertNotIn(sentinel.read_bytes(), response.content)
            self.assertEqual(persisted(self.database), original)
            prior = (await self.ok(client, "export", baseline))["export"]
            fault = sqlite3.OperationalError(PRIVATE_DETAIL)
            with patch.object(workflow, "_before_commit", side_effect=fault):
                response = await self.send(client, "report", body, "fault")
            self.assertEqual(
                (response.status_code, response.json()["code"]),
                (503, "audit-store-unavailable"),
            )
            self.assertNotIn(PRIVATE_DETAIL, response.text)
        async with self.client(self.workflow()) as client:
            rolled_back = persisted(self.database)
            self.assertEqual(rolled_back[:2], original[:2])
            self.assertTrue(set(original[2]).issubset(rolled_back[2]))
            (intent,) = set(rolled_back[2]) - set(original[2])
            self.assertEqual(intent[:2], ("report-intent", "fault"))
            self.assertEqual(
                json.loads(intent[3])["failure"], "audit-store-unavailable"
            )
            opened = await self.ok(client, "view", baseline)
            self.assertEqual(opened["version"], view["version"])
            self.assertEqual(opened["audit"]["reports"], [])
            (entry,) = opened["report_recovery"]
            self.assertEqual(
                (entry["reason"], entry["status"], entry["retry_available"]),
                (STORAGE_REASON, "incomplete", True),
            )
            export = (await self.ok(client, "export", baseline))["export"]
            self.assertEqual(export, prior)
            sinks = [export.encode(), json.dumps(opened).encode(), response.content]
            sinks += [path.read_bytes() for path in self.root.glob("audit.db*")]
            for marker in (*markers, PRIVATE_DETAIL.encode()):
                for sink in sinks:
                    self.assertNotIn(marker, sink)
                    self.assertNotIn(encoded(marker).encode(), sink)
            changed = await self.send(
                client, "report", body | {"source": "fail-retry"}, "fault"
            )
            self.assertEqual(
                (changed.status_code, changed.json()["code"]),
                (409, "idempotency-conflict"),
            )
            self.assertEqual(persisted(self.database), rolled_back)
            first = await self.ok(client, "report", body, "fault")
            committed = persisted(self.database)
            replay = await self.ok(client, "report", body, "fault")
            self.assertEqual(persisted(self.database), committed)
            self.assertEqual(
                [item["id"] for item in first["audit"]["reports"]],
                [item["id"] for item in replay["audit"]["reports"]],
            )
            self.assertEqual(len(replay["audit"]["reports"]), 1)
            self.assertEqual(len(committed[1]), len(rolled_back[1]) + 1)
            self.assertEqual(
                [row for row in committed[2] if row[:2] == ("report", "fault")],
                [("report", "fault", intent[2], baseline["baseline"])],
            )
            print(
                "G4A: prior state intact, one safe intent, changed source 409, exact retry and replay 200"
            )


if __name__ == "__main__":
    unittest.main(
        defaultTest=[
            "BrowserClosure",
            "G4ARollback.test_corrected_transaction_and_sink_oracle",
        ]
    )
