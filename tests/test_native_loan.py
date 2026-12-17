"""Native runner replay against the owner-provisioned Loan API environment."""

import asyncio
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from test_local_ingress import running_server
from test_local_workflow import GIT, NODE, LocalWorkflowHarness, encoded

from specguard.app import create_app
from specguard.evidence import ReportOrigin
from specguard.git_snapshot import LocalGitRepository
from specguard.junit import parse_junit
from specguard.local import LocalAddress
from specguard.local_workflow import LocalWorkflow
from specguard.native_loan import COMMIT

PACKAGE = Path(__file__).resolve().parents[1] / "codex-evidence/implement/SG-SUB-04C"
SPEC = (PACKAGE / "loan-api-specification.md").read_bytes()
IMPORTED = (PACKAGE / "loan-api-junit.xml").read_bytes()
REPOSITORY = os.environ.get("SPECGUARD_LOAN_REPOSITORY")
DEPENDENCIES = os.environ.get("SPECGUARD_LOAN_SITE_PACKAGES")
RECEIPTS = os.environ.get("SPECGUARD_LOAN_RECEIPTS")
BROWSER = os.environ.get("SPECGUARD_WORKSPACE_BROWSER")
FAILED = {
    "test_underwriting_boundaries[credit_score-679-reasons1]",
    "test_underwriting_boundaries[monthly_debt_usd-2000-reasons6]",
    "test_approved_rate_by_credit_band_and_term[740-37-7.75]",
}
BASE_RATES = (
    "test_approved_rate_by_credit_band_and_term[739-36-8.00]",
    "test_approved_rate_by_credit_band_and_term[740-36-6.50]",
)


@unittest.skipUnless(
    sys.platform == "win32" and REPOSITORY and DEPENDENCIES and GIT and NODE,
    "requires the owner-provisioned Windows Loan API environment",
)
class NativeLoanTests(LocalWorkflowHarness):
    async def asyncSetUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.database = self.root / "audit.db"
        self.commit = COMMIT
        self.repository = LocalGitRepository(Path(REPOSITORY), Path(GIT), 15)
        self.addr = LocalAddress(8765)
        self.options = {
            "native_loan": {"site_packages": DEPENDENCIES},
            "report_origins": {
                sha256(IMPORTED).hexdigest(): ReportOrigin(
                    COMMIT, sha256(SPEC).hexdigest(), "loan-fallback-04c"
                )
            },
        }

    async def ok(self, client, operation, data, key=None):
        response = await self.send(client, operation, data, key)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    async def act(self, client, view, name, arguments, key):
        return await self.ok(
            client,
            "apply",
            {
                "baseline": view["current"],
                "version": view["version"],
                "operation_name": name,
                "arguments": arguments
                | {
                    "rationale": "Compared the pinned source with the Loan API specification."
                },
            },
            key,
        )

    async def terminal(self, client, baseline, run_id):
        async with asyncio.timeout(40):
            while True:
                view = await self.ok(client, "view", {"baseline": baseline})
                run = next(
                    item
                    for item in view["native_execution"]["runs"]
                    if item["id"] == run_id
                )
                if run["status"] not in ("running", "cancelling"):
                    return view, run
                await asyncio.sleep(0.1)

    async def start(self, client, view, key):
        selection = {"baseline": view["current"], "version": view["version"]}
        started = await self.ok(client, "native-start", selection, key)
        run = started["native_execution"]["runs"][0]
        self.assertEqual(run["status"], "running")
        return run["id"], selection

    async def test_real_suite_review_repeat_failure_and_reopen(self):
        codes = []
        app = create_app(
            self.addr, codes.append, workflow=self.workflow(**self.options)
        )
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            denied = await self.send(
                client, "native-start", {"baseline": "x", "version": 0}, "denied"
            )
            self.assertEqual(denied.status_code, 403)
            await self.bootstrap(client, codes[-1])
            view = await self.ok(client, "stage", self.stage(SPEC), "stage")
            baseline = view["current"]
            invalid = await self.send(
                client,
                "native-start",
                {"baseline": baseline, "version": view["version"], "command": "pytest"},
                "bad",
            )
            self.assertEqual(invalid.status_code, 422)
            credit = "SG-R902-AC01"
            view = await self.act(
                client,
                view,
                "confirm_rule",
                {
                    "criterion": credit,
                    "criterion_revision": 1,
                    "kind": "failure",
                    "definition": {
                        "condition": "Otherwise eligible loan",
                        "trigger": "Credit score of 679",
                        "expected": "Reject with credit_score_below_minimum.",
                    },
                },
                "credit-rule",
            )
            (draft,) = view["drafts"]
            case_id = draft["revision"]["object_id"]
            view = await self.act(
                client,
                view,
                "case_decision",
                {
                    "case_id": case_id,
                    "action": "approve",
                },
                "approve-credit",
            )
            (approved,) = view["audit"]["cases"]
            case_id = approved["case"]["object_id"]
            tests = {item["name"]: item["id"] for item in view["artifacts"]}
            view = await self.act(
                client,
                view,
                "case_test",
                {
                    "case_id": case_id,
                    "test_id": tests["test_underwriting_boundaries"],
                },
                "link-credit",
            )
            first, selection = await self.start(client, view, "first")
            replay = await self.ok(client, "native-start", selection, "first")
            self.assertEqual(
                [run["id"] for run in replay["native_execution"]["runs"]], [first]
            )
            concurrent = await self.send(client, "native-start", selection, "overlap")
            self.assertEqual(concurrent.status_code, 409, concurrent.text)
            view, run = await self.terminal(client, baseline, first)
            self.assertEqual(run["status"], "completed", run)
            self.assertEqual(
                run["counts"], {"passed": 31, "failed": 3, "skipped": 0, "error": 0}
            )
            self.assertEqual(run["exit_code"], 1)
            self.assertGreater(run["duration_ms"], 0)
            self.assertIn("AssertionError", run["log"])
            self.assertEqual(run["audit_id"], view["audit_id"])
            self.assertEqual(run["commit"], COMMIT)
            self.assertEqual(run["specification_digest"], sha256(SPEC).hexdigest())
            junit = (
                await self.ok(
                    client, "native-junit", {"baseline": baseline, "run": first}
                )
            )["junit"].encode()
            self.assertEqual(sha256(junit).hexdigest(), run["junit_digest"])
            self.assertEqual(
                {case.name for case in parse_junit(junit) if case.outcome == "failed"},
                FAILED,
            )
            self.assertNotIn(b" hostname=", junit)
            (report,) = view["audit"]["reports"]
            self.assertEqual(report["id"], run["report_id"])
            self.assertEqual(report["origin"]["acquisition_reference"], first)
            self.assertEqual(report["origin_status"], "matched")
            self.assertTrue(
                all(
                    item["verdict"] == "unresolved"
                    for item in view["audit"]["criteria"]
                )
            )
            results = {item["name"]: item for item in report["results"]}
            reviews = (
                (
                    credit,
                    "test_underwriting_boundaries[credit_score-679-reasons1]",
                    118,
                    case_id,
                    "The response gave no rejection reason for score 679.",
                ),
                (
                    "SG-R903-AC01",
                    "test_underwriting_boundaries[monthly_debt_usd-2000-reasons6]",
                    118,
                    None,
                    "A loan at the exact DTI cap was rejected.",
                ),
                (
                    "SG-R905-AC03",
                    "test_approved_rate_by_credit_band_and_term[740-37-7.75]",
                    159,
                    None,
                    "At 37 months the rate was 6.50 instead of 7.75.",
                ),
                *(
                    (
                        "SG-R905-AC02",
                        name,
                        159,
                        None,
                        "The 36-month rate matched the specified tier.",
                    )
                    for name in BASE_RATES
                ),
            )
            for index, (criterion, name, line, case, observation) in enumerate(reviews):
                result = results[name]
                view = await self.act(
                    client,
                    view,
                    "review_assertion",
                    {
                        "report_id": report["id"],
                        "result_id": result["id"],
                        "criterion_id": criterion,
                        "case_id": case,
                        "test_id": tests[name.partition("[")[0]],
                        "line": line,
                        "observed": result["outcome"],
                        "observation": observation,
                        "relevance": "relevant",
                    },
                    f"review-{index}",
                )
            expected = {
                credit: "failed",
                "SG-R903-AC01": "failed",
                "SG-R905-AC02": "verified",
                "SG-R905-AC03": "failed",
            }
            self.assertEqual(len(view["audit"]["criteria"]), 13)
            for item in view["audit"]["criteria"]:
                self.assertEqual(
                    item["verdict"],
                    expected.get(item["criterion"]["object_id"], "unresolved"),
                    item,
                )
            self.assertEqual(view["audit"]["cases"][0]["status"], "failed")
            second, _ = await self.start(client, view, "second")
            view, repeated = await self.terminal(client, baseline, second)
            self.assertEqual(repeated["counts"], run["counts"])
            self.assertNotEqual(repeated["id"], run["id"])
            self.assertNotEqual(repeated["report_id"], report["id"])
            other = next(
                r for r in view["audit"]["reports"] if r["id"] == repeated["report_id"]
            )
            self.assertFalse(
                {r["id"] for r in other["results"]}
                & {r["id"] for r in report["results"]}
            )
            self.assertTrue(
                all(
                    item["review"]["report_id"] == report["id"]
                    for item in view["audit"]["assessments"]
                )
            )
            view = await self.ok(
                client,
                "report",
                {
                    "baseline": baseline,
                    "version": view["version"],
                    "source": "fallback.xml",
                    "content": encoded(IMPORTED),
                },
                "report-import",
            )
            self.assertEqual(len(view["audit"]["reports"]), 3)
            self.assertEqual(
                next(
                    r for r in view["audit"]["reports"] if r["source"] == "fallback.xml"
                )["origin_status"],
                "matched",
            )
            before = (await self.ok(client, "export", {"baseline": baseline}))["export"]
        reopened = create_app(self.addr, codes.append, workflow=self.workflow())
        async with reopened.router.lifespan_context(reopened):
            client = await self.session(reopened)
            await self.bootstrap(client, codes[-1])
            after = (await self.ok(client, "export", {"baseline": baseline}))["export"]
            self.assertEqual(before, after)
            opened = await self.ok(client, "view", {"baseline": baseline})
            self.assertEqual(
                opened["native_execution"]["availability"], "profile-disabled"
            )
            denied = await self.send(
                client,
                "native-start",
                {"baseline": baseline, "version": opened["version"]},
                "disabled",
            )
            self.assertEqual(denied.json()["code"], "native-unavailable")
        if RECEIPTS:
            output = Path(RECEIPTS)
            output.mkdir(parents=True, exist_ok=True)
            (output / "native-junit.xml").write_bytes(junit)
            (output / "audit.json").write_text(before + "\n", encoding="utf-8")

    async def test_native_timeout_cancel_and_dependency_failure_do_not_admit_evidence(
        self,
    ):
        workflow = self.workflow(**self.options)
        codes = []
        app = create_app(self.addr, codes.append, workflow=workflow)
        spawn = workflow.native._execute_worker
        with patch.object(
            workflow.native,
            "_execute_worker",
            side_effect=lambda root, temporary, stop, _: spawn(
                root, temporary, stop, time.monotonic() + 0.75
            ),
        ):
            async with app.router.lifespan_context(app):
                client = await self.session(app)
                await self.bootstrap(client, codes[-1])
                view = await self.ok(client, "stage", self.stage(SPEC), "stage")
                baseline = view["current"]
                attempt, _ = await self.start(client, view, "timeout")
                view, timed_out = await self.terminal(client, baseline, attempt)
                self.assertEqual(timed_out["status"], "timed-out", timed_out)
                self.assertIsNotNone(timed_out["exit_code"])
                self.assertFalse(view["audit"]["reports"])

        ready = threading.Event()
        cancellation = threading.Event()

        def pause_after_spawn(root, temporary, stop, deadline):
            checked = False

            def check():
                nonlocal checked
                if checked:
                    ready.set()
                    cancellation.wait(10)
                checked = True
                return stop()

            return spawn(root, temporary, check, deadline)

        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            with patch.object(
                workflow.native, "_execute_worker", side_effect=pause_after_spawn
            ):
                attempt, _ = await self.start(client, view, "cancel")
                try:
                    self.assertTrue(await asyncio.to_thread(ready.wait, 6))
                    cancelled = await self.ok(
                        client, "native-cancel", {"baseline": baseline, "run": attempt}
                    )
                    self.assertEqual(
                        cancelled["native_execution"]["runs"][0]["status"], "cancelling"
                    )
                finally:
                    cancellation.set()
                view, cancelled = await self.terminal(client, baseline, attempt)
                self.assertEqual(cancelled["status"], "cancelled")
                self.assertFalse(view["audit"]["reports"])

            missing = self.root / "site-packages"
            missing.mkdir()
            with patch.object(workflow.native, "dependencies", missing):
                attempt, _ = await self.start(client, view, "failed")
                view, failed = await self.terminal(client, baseline, attempt)
                self.assertEqual(failed["status"], "execution-failed")
                self.assertIn("do not match uv.lock", failed["log"])
                self.assertFalse(view["audit"]["reports"])
            self.assertFalse(list(self.root.glob("sg-loan-*")))
            if RECEIPTS:
                output = Path(RECEIPTS)
                output.mkdir(parents=True, exist_ok=True)
                (output / "negative-runs.json").write_text(
                    json.dumps(view["native_execution"]["runs"], indent=2) + "\n",
                    encoding="utf-8",
                )


@unittest.skipUnless(
    sys.platform == "win32"
    and REPOSITORY
    and DEPENDENCIES
    and GIT
    and NODE
    and BROWSER,
    "requires the owner-provisioned Windows Loan API environment and browser",
)
class NativeLoanBrowserTests(unittest.TestCase):
    def test_local_execution_from_evidence_vault(self):
        from playwright.sync_api import expect, sync_playwright

        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as pw:
            workflow = LocalWorkflow(
                Path(scratch).resolve() / "audit.db",
                LocalGitRepository(Path(REPOSITORY), Path(GIT), 15),
                (COMMIT,),
                Path(NODE),
                native_loan={"site_packages": DEPENDENCIES},
            )
            with (
                running_server(workflow=workflow) as (origin, code),
                pw.chromium.launch(
                    executable_path=BROWSER, args=["--disable-background-networking"]
                ) as browser,
            ):
                context = browser.new_context(
                    service_workers="block", viewport={"width": 390, "height": 900}
                )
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
                page.get_by_role("link", name="Requirements", exact=True).click()
                page.get_by_label("Pinned Git commit").select_option(COMMIT)
                page.get_by_label("Specification format").select_option("markdown")
                page.get_by_label("Specification file").set_input_files(
                    str(PACKAGE / "loan-api-specification.md")
                )
                page.get_by_role("button", name="Stage baseline").click()
                page.get_by_role("link", name="Evidence Vault", exact=True).click()
                run_panel = page.get_by_role("region", name="Native test execution")
                expect(
                    page.get_by_role("heading", name="Import JUnit XML")
                ).to_be_visible()
                run_panel.get_by_role("button", name="Run Loan API tests").press(
                    "Enter"
                )
                expect(
                    run_panel.get_by_role("button", name="Cancel native run")
                ).to_be_visible()
                expect(
                    run_panel.get_by_role("button", name="Download Process Log")
                ).to_have_count(0)
                expect(
                    run_panel.get_by_text("Native test execution completed.")
                ).to_be_visible(timeout=55000)

                def stored_runs():
                    response = page.request.post(
                        f"{origin}/api/v1/workflow/view",
                        headers={"Origin": origin},
                        data={"baseline": None},
                    )
                    self.assertEqual(response.status, 200, response.text())
                    return response.json()["native_execution"]["runs"]

                def assert_log_download(receipt):
                    run = run_panel.locator("details.record").filter(
                        has_text=receipt["id"]
                    )
                    if run.get_attribute("open") is None:
                        run.locator("summary").first.click()
                    display = run.get_by_text("Process log", exact=True)
                    if not run.locator("pre").is_visible():
                        display.click()
                    expect(run.locator("pre")).to_be_visible()
                    self.assertEqual(run.locator("pre").text_content(), receipt["log"])
                    with page.expect_download() as download:
                        run.get_by_role("button", name="Download Process Log").click()
                    self.assertEqual(
                        download.value.suggested_filename,
                        f"{receipt['id']}-process.log",
                    )
                    self.assertEqual(
                        Path(download.value.path()).read_bytes(),
                        receipt["log"].encode("utf-8"),
                    )
                    return run

                (first,) = stored_runs()
                run = assert_log_download(first)
                with page.expect_download() as download:
                    run.get_by_role("button", name="Download JUnit").click()
                cases = parse_junit(Path(download.value.path()).read_bytes())
                self.assertEqual(
                    {case.name for case in cases if case.outcome == "failed"}, FAILED
                )

                missing = Path(scratch) / "site-packages"
                missing.mkdir()
                with patch.object(workflow.native, "dependencies", missing):
                    run_panel.get_by_role("button", name="Run Loan API tests").click()
                    expect(
                        run_panel.get_by_text("Native run execution failed.")
                    ).to_be_visible(timeout=55000)
                second, retained = stored_runs()
                self.assertEqual(first, retained)
                self.assertNotEqual(first["log"], second["log"])
                failed = assert_log_download(second)
                expect(
                    failed.get_by_role("button", name="Download JUnit")
                ).to_have_count(0)
                assert_log_download(first)
                run.get_by_role("link", name="Review native report").click()
                expect(
                    page.get_by_text("Native execution · junit-v1", exact=True)
                ).to_be_visible()
                self.assertTrue(
                    page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                )
                context.close()
