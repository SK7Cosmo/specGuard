"""Production loopback browser and independent process restart with synthetic data."""

import hashlib
import json
import multiprocessing
import os
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

from test_local_ai import KEY, provider_reply
from test_local_ingress import running_server
from test_local_workflow import GIT, NODE, REPORT, SPEC, fixture_git

from scripts.prepare_sample_audit import prepare
from specguard.__main__ import load_synthetic_profile
from specguard.git_snapshot import LocalGitRepository
from specguard.local_workflow import LocalWorkflow
from specguard.sample_audit import (
    ACQUISITION,
    COMMIT,
    REPORT_DIGEST,
    REPORT_NAME,
    SPECIFICATION_DIGEST,
)

BROWSER = os.environ.get("SPECGUARD_WORKSPACE_BROWSER")


def _serve(channel, profile):
    with (
        channel,
        running_server(workflow=load_synthetic_profile(profile)) as (origin, code),
    ):
        channel.send((origin, code))
        channel.recv()


@contextmanager
def _process(profile):
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=_serve, args=(child, profile))
    process.start()
    child.close()
    try:
        if not parent.poll(25):
            raise RuntimeError("Synthetic Local Engineering process did not start")
        yield parent.recv()
        parent.send("stop")
        process.join(10)
        if process.exitcode != 0:
            raise RuntimeError(
                "Synthetic Local Engineering process did not stop cleanly"
            )
    finally:
        parent.close()
        if process.is_alive():
            process.terminate()
            process.join(5)


@unittest.skipUnless(
    BROWSER and GIT and NODE, "approved browser, Git and Node are required"
)
class LocalWorkflowBrowserTests(unittest.TestCase):
    def test_distinct_report_reusing_sample_acquisition_has_no_suggestions(self):
        from playwright.sync_api import expect, sync_playwright

        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as pw:
            root = Path(scratch).resolve()
            profile = prepare(root / "sample", Path(GIT), Path(NODE))
            report = (
                (profile.parent / REPORT_NAME)
                .read_bytes()
                .replace(
                    b'  <testcase classname="test_review" name="test_export_ready"/>\n',
                    b"",
                )
            )
            digest = hashlib.sha256(report).hexdigest()
            self.assertEqual(
                digest,
                "10946450dc1f4f4916c40d665d2a6ab93f917601d1b9eba5cf451947b98459bc",
            )
            configured = json.loads(profile.read_bytes())
            origins = configured["report_origins"]
            origins[digest] = origins[REPORT_DIGEST]
            profile.write_text(json.dumps(configured), encoding="utf-8")
            with (
                running_server(workflow=load_synthetic_profile(profile)) as (
                    origin,
                    code,
                ),
                pw.chromium.launch(
                    executable_path=BROWSER, args=["--disable-background-networking"]
                ) as browser,
            ):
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
                page.get_by_role("button", name="Stage sample audit").click()
                page.get_by_role("link", name="Evidence Vault", exact=True).click()
                page.get_by_label("JUnit report").set_input_files(
                    {
                        "name": "distinct-report.xml",
                        "mimeType": "application/xml",
                        "buffer": report,
                    }
                )
                page.get_by_role("button", name="Import report", exact=True).click()
                distinct = page.locator("details.record").filter(
                    has_text="distinct-report.xml"
                )
                distinct.locator("summary").first.click()
                expect(distinct.get_by_text("matched", exact=True)).to_be_visible()
                expect(distinct.get_by_text(ACQUISITION, exact=True)).to_be_visible()
                distinct.locator("details.subrecord summary").click()
                with self.subTest(control="unrelated report has no suggestions"):
                    expect(distinct.get_by_label("Indexed test")).to_have_value("")
                    expect(distinct.get_by_label("Observation")).to_have_value("")
                with self.subTest(control="authored import stays available"):
                    expect(
                        page.get_by_role("button", name="Import authored sample JUnit")
                    ).to_be_visible()
                page.get_by_role("link", name="Overview", exact=True).click()
                expect(page.get_by_role("link", name="unresolved 3")).to_be_visible()
                context.close()

    def test_prepared_sample_summary_evidence_and_persisted_export(self):
        from playwright.sync_api import expect, sync_playwright

        approved = (
            Path(__file__).resolve().parents[1]
            / "frontend/components/hosted-sample.json"
        )
        projection = json.loads(approved.read_bytes())

        def check_snapshot(page, index):
            with page.expect_download() as event:
                page.get_by_role("button", name="Download audit JSON").click()
            audit = json.loads(Path(event.value.path()).read_bytes())
            expected = projection["snapshots"][index]
            rows = audit["criteria"]
            self.assertEqual(audit["baseline"]["commit"], COMMIT)
            self.assertEqual(
                audit["baseline"]["specification_digest"], SPECIFICATION_DIGEST
            )
            self.assertEqual(audit["coverage"]["status"], projection["static_scope"])
            self.assertEqual(
                [
                    [
                        row["criterion"]["object_id"],
                        row["verdict"],
                        *row["reason_codes"],
                    ]
                    for row in rows
                ],
                expected["criteria"],
            )
            self.assertEqual(
                sum(bool(row["evidence_ids"]) for row in rows),
                expected["supporting_observations"],
            )
            self.assertEqual(
                sum(row["verified"] for row in audit["requirements"]),
                expected["verified_requirements"],
            )
            self.assertEqual(len(audit["reports"]), expected["reports"])
            (case,) = audit["cases"]
            self.assertEqual(case["status"], projection["case"]["status"])
            self.assertEqual(case["expected"], projection["case"]["expected"])
            self.assertEqual(
                case["test_links"][0]["test"]["name"], projection["case"]["test"]
            )
            return audit

        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as pw:
            root = Path(scratch).resolve()
            profile = prepare(root / "sample", Path(GIT), Path(NODE))
            with pw.chromium.launch(
                executable_path=BROWSER, args=["--disable-background-networking"]
            ) as browser:

                def open_session(origin, code):
                    context = browser.new_context(
                        viewport={"width": 390, "height": 900}, service_workers="block"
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
                    expect(
                        page.get_by_role("button", name="Stage sample audit")
                    ).to_have_count(0)
                    expect(
                        page.get_by_role("heading", name="Explore sample audit")
                    ).to_be_visible()
                    expect(
                        page.get_by_role("heading", name="Audit your repository")
                    ).to_be_visible()
                    page.get_by_label("Terminal code").fill(code)
                    page.get_by_role("button", name="Start session").click()
                    return context, page

                def read_view(context, origin):
                    response = context.request.post(
                        origin + "/api/v1/workflow/view",
                        data={"baseline": None},
                        headers={"Origin": origin},
                    )
                    self.assertEqual(response.status, 200, response.text())
                    return response.json()

                with _process(profile) as (origin, code):
                    context, page = open_session(origin, code)
                    expect(page.locator(".workspace-mode")).to_have_text("Sample audit")
                    sample = page.get_by_role(
                        "region", name="Order export sample audit"
                    )
                    sample.get_by_text(
                        "Inspect sample Markdown and pinned source"
                    ).click()
                    expect(sample.get_by_text(COMMIT, exact=True)).to_be_visible()
                    sample.get_by_role("button", name="Stage sample audit").click()
                    summary = page.get_by_role("region", name="Audit summary")
                    expect(summary.get_by_text("0 of 3", exact=True)).to_be_visible()
                    expect(
                        summary.get_by_role("link", name="unresolved 3")
                    ).to_be_visible()

                    sample.get_by_role("link", name="accepted requirements").click()
                    expect(
                        page.get_by_text(
                            "The Order export sample specification is already staged.",
                            exact=False,
                        )
                    ).to_be_visible()
                    expect(
                        page.get_by_role(
                            "heading", name="Propose a new specification revision"
                        )
                    ).to_be_visible()
                    expect(page.get_by_label("Pinned Git commit")).to_have_value(COMMIT)
                    expect(
                        page.get_by_role("heading", name="Prepare a specification")
                    ).to_be_visible()
                    expect(
                        page.get_by_role("button", name="Propose revision")
                    ).to_be_visible()
                    page.get_by_text("YAML v1 example", exact=True).click()
                    expect(
                        page.locator("pre").get_by_text(
                            "schema_version: 1", exact=False
                        )
                    ).to_be_visible()
                    page.get_by_role("link", name="Traceability", exact=True).click()
                    expect(
                        page.get_by_role("heading", name="Trace links")
                    ).to_be_visible()
                    manual = page.locator("details").filter(
                        has=page.get_by_text(
                            "Add a manual link",
                            exact=True,
                        )
                    )
                    manual.locator("summary").click()
                    manual.get_by_label("Requirement or criterion").select_option(
                        "SG-R002-AC01"
                    )
                    artifacts = manual.get_by_label("Indexed artifact")
                    artifacts.select_option(
                        artifacts.get_by_role("option")
                        .filter(
                            has_text="export_orders",
                        )
                        .first.get_attribute("value")
                    )
                    manual.get_by_label("Rationale").fill(
                        "The pinned export endpoint supplies the status."
                    )
                    manual.get_by_role("button", name="Save confirmed link").click()
                    expect(
                        manual.get_by_text("Confirmed trace link saved.", exact=True)
                    ).to_be_visible()
                    page.get_by_role(
                        "link", name="Adversarial cases", exact=True
                    ).click()
                    rules = page.locator("section").filter(
                        has=page.get_by_role("heading", name="Confirmed typed rules")
                    )
                    expect(rules.get_by_label("Rule type")).to_have_value("numeric")
                    criterion = rules.get_by_label("Criterion revision")
                    definition = rules.get_by_label("Structured rule definition (JSON)")
                    expect(
                        rules.get_by_text("Predefined sample rule", exact=False)
                    ).to_be_visible()
                    self.assertGreaterEqual(definition.bounding_box()["height"], 250)
                    self.assertLessEqual(
                        definition.bounding_box()["x"]
                        + definition.bounding_box()["width"],
                        390,
                    )
                    preset = definition.input_value()
                    rules.get_by_label("Rationale").fill(
                        "Discount 100 is explicitly included."
                    )
                    criterion.select_option("SG-R002-AC01:1")
                    expect(definition).to_have_value("")
                    expect(
                        rules.get_by_text("Manual rule required", exact=False)
                    ).to_be_visible()
                    expect(rules.get_by_label("Rule type")).to_have_value("")
                    rules.get_by_label("Rule type").select_option("failure")
                    definition.fill('{"condition":"manual draft"}')
                    criterion.select_option("SG-R024-AC01:1")
                    expect(definition).to_have_value(preset)
                    expect(rules.get_by_label("Rationale")).to_have_value(
                        "Discount 100 is explicitly included."
                    )
                    criterion.select_option("SG-R002-AC01:1")
                    expect(definition).to_have_value('{"condition":"manual draft"}')
                    view = read_view(context, origin)
                    wrong = context.request.post(
                        origin + "/api/v1/workflow/apply",
                        data={
                            "baseline": view["current"],
                            "version": view["version"],
                            "operation_name": "confirm_rule",
                            "arguments": {
                                "criterion": "SG-R002-AC01",
                                "criterion_revision": 1,
                                "kind": "numeric",
                                "definition": json.loads(preset),
                                "rationale": "This review is attached to the wrong criterion.",
                            },
                        },
                        headers={
                            "Origin": origin,
                            "Idempotency-Key": "wrong-sample-rule",
                        },
                    )
                    self.assertEqual(wrong.status, 422, wrong.text())
                    self.assertEqual(wrong.json()["code"], "rule-criterion-mismatch")
                    criterion.select_option("SG-R024-AC01:1")
                    confirm = rules.get_by_role(
                        "button", name="Confirm rule and generate drafts"
                    )
                    submissions = []

                    def collect_submission(request):
                        if request.url == origin + "/api/v1/workflow/apply":
                            submissions.append(request)

                    page.on("request", collect_submission)
                    confirm.evaluate("(button) => { button.click(); button.click(); }")
                    cases = page.locator("section").filter(
                        has=page.get_by_role("heading", name="Case review")
                    )
                    expect(cases.locator("details.record")).to_have_count(3)
                    expect(
                        rules.get_by_text(
                            "Rule confirmed. Generated 3 case drafts.", exact=True
                        )
                    ).to_be_visible()
                    page.remove_listener("request", collect_submission)
                    self.assertEqual(len(submissions), 1)
                    rules.get_by_label("Rationale").fill(
                        "The same rule was checked again."
                    )
                    confirm.click()
                    expect(
                        rules.get_by_text(
                            "Existing rule retained. No new drafts were generated.",
                            exact=True,
                        )
                    ).to_be_visible()
                    expect(cases.locator("details.record")).to_have_count(3)
                    draft = cases.locator("details.record").filter(
                        has=page.locator("pre").get_by_text("100", exact=False)
                    )
                    draft.locator("summary").click()
                    draft.get_by_label("Rationale").fill(
                        "Discount 100 must be accepted."
                    )
                    draft.get_by_role("button", name="Approve saved draft").click()
                    expect(
                        cases.get_by_text("Case approved.", exact=False)
                    ).to_be_visible()
                    case = page.locator("details.record").filter(
                        has=page.locator("summary").get_by_text("approved", exact=True)
                    )
                    case.locator("summary").click()
                    options = case.get_by_label("Indexed test").get_by_role("option")
                    test = options.filter(has_text="test_discount").get_attribute(
                        "value"
                    )
                    case.get_by_label("Indexed test").select_option(test)
                    case.get_by_label("Rationale").fill(
                        "Pinned test covers the boundary."
                    )
                    case.get_by_role(
                        "button", name="Link approved case to test"
                    ).click()
                    expect(
                        case.locator("p").filter(has_text="test_discount")
                    ).to_be_visible()
                    page.get_by_role("link", name="Overview", exact=True).click()
                    check_snapshot(page, 0)

                    page.get_by_role("link", name="Evidence Vault", exact=True).click()
                    page.get_by_role(
                        "button", name="Import authored sample JUnit"
                    ).click()
                    expect(
                        page.get_by_text("JUnit report imported.", exact=True)
                    ).to_be_visible()
                    report = page.locator("details.record").filter(
                        has_text="order-export-synthetic.xml"
                    )
                    report.locator("summary").first.click()
                    expect(report.get_by_text("matched", exact=True)).to_be_visible()
                    expect(
                        page.get_by_role("button", name="Import authored sample JUnit")
                    ).to_have_count(0)
                    page.get_by_role("link", name="Overview", exact=True).click()
                    expect(summary.get_by_text("0 of 3", exact=True)).to_be_visible()
                    check_snapshot(page, 1)

                    page.get_by_role("link", name="Evidence Vault", exact=True).click()
                    report.locator("summary").first.click()
                    for test_name, verdict in (
                        ("test_missing_records", "failed"),
                        ("test_export_ready", "passed"),
                    ):
                        result = report.locator("details.subrecord").filter(
                            has=page.locator("summary").filter(has_text=test_name)
                        )
                        result.locator("summary").click()
                        expect(
                            result.get_by_label("Observed assertion outcome")
                        ).to_have_value(verdict)
                        result.get_by_label("Rationale").fill(
                            "Assertion and authored fixture result agree."
                        )
                        result.get_by_role(
                            "button", name="Record assertion review"
                        ).click()
                        expect(
                            result.get_by_text("admissible observation", exact=True)
                        ).to_be_visible()
                        expect(
                            result.get_by_text("Assertion review recorded.", exact=True)
                        ).to_be_visible()
                        result.get_by_label("Rationale").fill(
                            "Same decision after checking the pinned line again."
                        )
                        result.get_by_role(
                            "button", name="Record assertion review"
                        ).click()
                        expect(
                            page.get_by_text(
                                "Existing assertion review retained.", exact=True
                            )
                        ).to_be_visible()
                        expect(
                            result.get_by_text("admissible observation", exact=True)
                        ).to_have_count(1)

                    page.get_by_role("link", name="Overview", exact=True).click()
                    expect(summary.get_by_text("1 of 3", exact=True)).to_be_visible()
                    expect(
                        summary.get_by_text("Criteria with supporting observations")
                        .locator("..")
                        .locator("strong")
                    ).to_have_text("2")
                    for status in ("verified", "failed", "unresolved"):
                        expect(
                            summary.get_by_role("link", name=f"{status} 1")
                        ).to_be_visible()
                    summary.get_by_role("link", name="SG-R001-AC01").click()
                    expect(
                        page.get_by_text("assertion mismatch", exact=True)
                    ).to_be_visible()
                    observation = page.get_by_role(
                        "link", name="Supporting observation", exact=False
                    )
                    review_id = (
                        observation.get_attribute("href").split("/", 1)[1].split("?")[0]
                    )
                    observation.click()
                    record = page.locator(f'[data-record-target="{review_id}"]')
                    expect(record).to_be_focused()
                    expect(
                        record.get_by_text("admissible observation", exact=True)
                    ).to_be_visible()
                    self.assertTrue(
                        page.evaluate(
                            "document.documentElement.scrollWidth <= innerWidth"
                        )
                    )
                    page.get_by_role("link", name="Overview", exact=True).click()
                    before = check_snapshot(page, 2)
                    before_view = read_view(context, origin)
                    self.assertEqual(len(before["assessments"]), 2)
                    self.assertTrue(
                        any(link["state"] == "confirmed" for link in before["links"])
                    )
                    self.assertEqual(
                        {
                            identifier
                            for row in before["criteria"]
                            for identifier in row["evidence_ids"]
                        },
                        {item["id"] for item in before["assessments"]},
                    )
                    page.get_by_role("link", name="Evidence Vault", exact=True).click()
                    page.get_by_role("button", name="Sign out").click()
                    expect(
                        page.get_by_text("Session ended.", exact=True)
                    ).to_be_visible()
                    expect(summary).to_have_count(0)
                    expect(sample).to_have_count(0)
                    expect(page).to_have_url(origin + "/#overview")
                    self.assertEqual(
                        context.request.get(origin + "/api/v1/workflow").status, 403
                    )
                    context.close()

                with _process(profile) as (origin, code):
                    context, page = open_session(origin, code)
                    summary = page.get_by_role("region", name="Audit summary")
                    expect(summary.get_by_text("1 of 3", exact=True)).to_be_visible()
                    self.assertEqual(check_snapshot(page, 2), before)
                    reopened = read_view(context, origin)
                    for key in ("version", "rules", "drafts", "sample_audit"):
                        self.assertEqual(reopened[key], before_view[key], key)
                    sample = page.get_by_role(
                        "region", name="Order export sample audit"
                    )
                    expect(sample).to_be_visible()
                    expect(
                        sample.get_by_role("button", name="Stage sample audit")
                    ).to_have_count(0)
                    sample.get_by_role(
                        "link", name="Adversarial cases", exact=True
                    ).click()
                    expect(
                        page.get_by_text("Existing confirmed rule", exact=False)
                    ).to_be_visible()
                    restored = json.loads(
                        page.get_by_label(
                            "Structured rule definition (JSON)"
                        ).input_value()
                    )
                    self.assertEqual(
                        {key: restored[key] for key in json.loads(preset)},
                        json.loads(preset),
                    )
                    page.get_by_role("link", name="Evidence Vault", exact=True).click()
                    expect(
                        page.get_by_role("button", name="Import authored sample JUnit")
                    ).to_have_count(0)
                    report = page.locator("details.record").filter(
                        has_text="order-export-synthetic.xml"
                    )
                    report.locator("summary").first.click()
                    result = report.locator("details.subrecord").filter(
                        has=page.locator("summary").filter(has_text="test_export_ready")
                    )
                    result.locator("summary").click()
                    expect(
                        result.get_by_text("Suggested sample review.", exact=False)
                    ).to_be_visible()
                    context.close()

                custom = root / "custom.json"
                config = json.loads(profile.read_text(encoding="utf-8"))
                config.pop("report_origins")
                config["database"] = str(root / "custom.db")
                custom.write_text(json.dumps(config), encoding="utf-8")
                with _process(custom) as (origin, code):
                    context, page = open_session(origin, code)
                    expect(page.locator(".workspace-mode")).to_have_text("Custom audit")
                    fresh = read_view(context, origin)
                    self.assertNotIn("audit", fresh)
                    self.assertNotIn("sample_audit", fresh)
                    page.get_by_role("link", name="Open specification intake").click()
                    expect(
                        page.get_by_role("heading", name="Specification intake")
                    ).to_be_visible()
                    page.get_by_label("Pinned Git commit").select_option(COMMIT)
                    page.get_by_label("Specification format").select_option("markdown")
                    page.get_by_label("Specification file").set_input_files(
                        {
                            "name": "order-export.md",
                            "mimeType": "text/markdown",
                            "buffer": before_view["sample_audit"][
                                "specification"
                            ].encode(),
                        }
                    )
                    page.get_by_role("button", name="Stage baseline").click()
                    expect(
                        page.get_by_role("heading", name="Current staged specification")
                    ).to_be_visible()
                    audit = read_view(context, origin)["audit"]
                    self.assertEqual(audit["baseline"]["commit"], COMMIT)
                    self.assertEqual(
                        audit["baseline"]["specification_digest"], SPECIFICATION_DIGEST
                    )
                    self.assertNotEqual(
                        audit["baseline"]["id"], before["baseline"]["id"]
                    )
                    self.assertEqual(audit["reports"], [])
                    self.assertEqual(audit["assessments"], [])
                    self.assertEqual(audit["cases"], [])
                    context.close()

    def test_runner_controls_are_inert_in_authenticated_local_browser(self):
        from playwright.sync_api import expect, sync_playwright

        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as pw:
            root = Path(scratch).resolve()
            commit = fixture_git(root / "repo")
            workflow = LocalWorkflow(
                root / "audit.db",
                LocalGitRepository(root / "repo", Path(GIT), 15),
                (commit,),
                Path(NODE),
            )
            with (
                pw.chromium.launch(
                    executable_path=BROWSER, args=["--disable-background-networking"]
                ) as browser,
                running_server(workflow=workflow) as (origin, code),
            ):
                context = browser.new_context(
                    viewport={"width": 390, "height": 844}, service_workers="block"
                )
                external = []
                mutations = []

                def restrict(route):
                    request = route.request
                    if not request.url.startswith(origin + "/"):
                        external.append(request.url)
                        route.abort()
                    else:
                        if request.method not in ("GET", "HEAD"):
                            mutations.append((request.method, request.url))
                        route.continue_()

                context.route("**/*", restrict)
                page = context.new_page()
                page.goto(origin)
                buttons = (
                    "Approve invocation",
                    "Run tests",
                    "Cancel run",
                    "Recover runner",
                )
                runner = page.get_by_role("region", name="Isolated runner")
                capabilities = page.get_by_role("link", name="Capabilities", exact=True)
                capabilities.click()
                expect(runner.get_by_role("button")).to_have_count(0)
                page.get_by_role("link", name="Overview", exact=True).click()
                page.get_by_label("Terminal code").fill(code)
                page.get_by_role("button", name="Start session").click()
                capabilities.click()
                expect(
                    runner.get_by_text("Stage a baseline to see its runner status.")
                ).to_be_visible()
                expect(
                    page.get_by_text("configuration required", exact=True)
                ).to_be_visible()
                expect(
                    runner.get_by_text("qualification pending", exact=True)
                ).to_be_visible()

                page.get_by_role("link", name="Requirements", exact=True).click()
                page.get_by_label("Pinned Git commit").select_option(commit)
                page.get_by_label("Specification format").select_option("markdown")
                page.get_by_label("Specification file").set_input_files(
                    {"name": "spec.md", "mimeType": "text/markdown", "buffer": SPEC}
                )
                page.get_by_role("button", name="Stage baseline").click()
                expect(page.get_by_text("Baseline staged.", exact=True)).to_be_visible()
                capabilities.click()
                expect(
                    runner.get_by_text("Current audit baseline.", exact=True)
                ).to_be_visible()
                expect(page.get_by_text(commit, exact=True)).to_be_visible()
                expect(
                    runner.get_by_text("D03, D08, D09, D11", exact=False)
                ).to_be_visible()
                self.assertTrue(
                    page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                )
                before = list(mutations)
                for name in buttons:
                    button = runner.get_by_role("button", name=name, exact=True)
                    expect(button).to_be_disabled()
                    expect(button).to_have_attribute(
                        "aria-describedby", "runner-restrictions"
                    )
                    button.evaluate("button => button.click()")
                # The authorized view refresh is the only POST on navigation/reload.
                page.reload()
                expect(runner.get_by_role("button", name="Run tests")).to_be_disabled()
                self.assertEqual(
                    mutations[len(before) :],
                    [("POST", origin + "/api/v1/workflow/view")],
                )

                page.get_by_role("link", name="Overview", exact=True).click()
                page.get_by_role("button", name="Sign out").click()
                expect(page.get_by_text("Session ended.", exact=True)).to_be_visible()
                capabilities.click()
                expect(runner.get_by_role("button")).to_have_count(0)
                self.assertEqual(external, [])

    def test_protected_ai_exact_preview_inert_suggestion_and_review(self):
        from playwright.sync_api import expect, sync_playwright

        captures = []

        def provider(request):
            captures.append(request.content)
            return provider_reply(
                request, "<b id='injected-ai-node'>Fixture rationale</b>"
            )

        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as pw:
            root = Path(scratch).resolve()
            commit = fixture_git(root / "repo")
            workflow = LocalWorkflow(
                root / "audit.db",
                LocalGitRepository(root / "repo", Path(GIT), 15),
                (commit,),
                Path(NODE),
                ai_preview=True,
                groq_test_handler=provider,
                ai_environment={"GROQ_API_KEY": KEY},
            )
            browser = pw.chromium.launch(
                executable_path=BROWSER, args=["--disable-background-networking"]
            )
            try:
                with running_server(workflow=workflow) as (origin, code):
                    context = browser.new_context(service_workers="block")
                    external = []

                    def restrict(route):
                        url = route.request.url
                        if url.startswith(origin + "/"):
                            route.continue_()
                        else:
                            external.append(url)
                            route.abort()

                    context.route("**/*", restrict)
                    page = context.new_page()
                    page.goto(origin)
                    expect(
                        page.get_by_role("heading", name="AI trace assistance")
                    ).to_have_count(0)
                    page.get_by_label("Terminal code").fill(code)
                    page.get_by_role("button", name="Start session").click()
                    page.get_by_role("link", name="Requirements", exact=True).click()
                    page.get_by_label("Pinned Git commit").select_option(commit)
                    page.get_by_label("Specification format").select_option("markdown")
                    page.get_by_label("Specification file").set_input_files(
                        {
                            "name": "spec.md",
                            "mimeType": "text/markdown",
                            "buffer": SPEC,
                        }
                    )
                    page.get_by_role("button", name="Stage baseline").click()
                    expect(
                        page.get_by_text("Baseline staged.", exact=True)
                    ).to_be_visible()
                    page.get_by_role("link", name="Capabilities").click()
                    panel = page.get_by_role(
                        "heading", name="AI trace assistance"
                    ).locator("xpath=ancestor::section")
                    expect(
                        panel.get_by_text(
                            "Suggestions come from an in-process fixture.", exact=False
                        )
                    ).to_be_visible()
                    expect(
                        panel.get_by_role(
                            "button", name="Send approved request to Groq"
                        )
                    ).to_have_count(0)
                    panel.get_by_label("Trace target").select_option("SG-R001-AC01")
                    excerpt = panel.get_by_label("Source excerpt")
                    excerpt.select_option(
                        label=excerpt.locator("option")
                        .filter(has_text="service.py")
                        .first.text_content()
                    )
                    panel.get_by_role("button", name="Build Groq preview").click()
                    expect(
                        panel.get_by_role("heading", name="Exact request body")
                    ).to_be_visible()
                    body = panel.locator("pre").text_content()
                    self.assertNotIn(KEY, body)
                    panel.get_by_role("button", name="Approve exact preview").click()
                    expect(
                        panel.get_by_role("button", name="Get fixture suggestions")
                    ).to_be_visible()
                    self.assertEqual(captures, [])
                    panel.get_by_role("button", name="Get fixture suggestions").click()
                    expect(
                        panel.get_by_text("awaiting review", exact=True)
                    ).to_be_visible()
                    expect(
                        panel.get_by_text("In-process fixture", exact=True)
                    ).to_be_visible()
                    self.assertEqual(captures, [body.encode("utf-8")])
                    expect(
                        panel.get_by_text(
                            "<b id='injected-ai-node'>Fixture rationale</b>", exact=True
                        )
                    ).to_be_visible()
                    expect(page.locator("#injected-ai-node")).to_have_count(0)
                    panel.get_by_label("Review rationale").fill(
                        "I reviewed the pinned route."
                    )
                    panel.get_by_role("button", name="Confirm trace link").click()
                    expect(panel.get_by_text("confirmed", exact=True)).to_be_visible()
                    self.assertEqual(external, [])
                    context.close()
            finally:
                browser.close()

    def test_protected_browser_intake_revision_report_export_and_restart(self):
        from playwright.sync_api import expect, sync_playwright

        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as pw:
            root = Path(scratch).resolve()
            commit = fixture_git(root / "repo")
            database = root / "audit.db"
            profile = root / "profile.json"
            hostile = b'<script id="sg-test-script">window.sgUnexpected = true</script>'
            content = SPEC.replace(b"Synthetic requirement.", hostile)
            expected_digest = hashlib.sha256(content).hexdigest()
            report_xml = REPORT.replace(
                b"test_field", b"&lt;b id='report-mark'&gt;record&lt;/b&gt;"
            )
            profile.write_text(
                json.dumps(
                    {
                        "database": str(database),
                        "repository": str(root / "repo"),
                        "git": GIT,
                        "node": NODE,
                        "commits": [commit],
                    }
                ),
                encoding="utf-8",
            )
            browser = pw.chromium.launch(
                executable_path=BROWSER, args=["--disable-background-networking"]
            )

            def open_browser(origin, code):
                context = browser.new_context(service_workers="block")
                external = []

                def restrict(route):
                    if route.request.url.startswith(origin + "/"):
                        route.continue_()
                    else:
                        external.append(route.request.url)
                        route.abort()

                context.route("**/*", restrict)
                page = context.new_page()
                page.goto(origin)
                self.assertEqual(
                    page.request.get(origin + "/api/v1/workflow").status, 403
                )
                page.get_by_label("Terminal code").fill(code)
                page.get_by_role("button", name="Start session").click()
                expect(page.get_by_text("Session active.", exact=True)).to_be_visible()
                page.get_by_role("link", name="Requirements", exact=True).click()
                expect(page.get_by_label("Pinned Git commit")).to_be_visible()
                return context, page, external

            def upload(page, source):
                page.get_by_label("Pinned Git commit").select_option(commit)
                page.get_by_label("Specification format").select_option("markdown")
                page.get_by_label("Specification file").set_input_files(
                    {
                        "name": "spec.md",
                        "mimeType": "text/markdown",
                        "buffer": source,
                    }
                )

            try:
                with _process(profile) as (origin, code):
                    context, page, external = open_browser(origin, code)
                    upload(page, content)
                    page.get_by_role("button", name="Stage baseline").click()
                    expect(
                        page.get_by_text("Baseline staged.", exact=True)
                    ).to_be_visible()
                    expect(page.locator("#sg-test-script")).to_have_count(0)
                    self.assertIsNone(page.evaluate("window.sgUnexpected"))
                    page.get_by_role("link", name="Evidence Vault", exact=True).click()
                    intake = page.locator("section").filter(
                        has=page.get_by_role("heading", name="Import JUnit XML")
                    )
                    page.get_by_label("JUnit report").set_input_files(
                        {
                            "name": "fixture.xml",
                            "mimeType": "text/xml",
                            "buffer": report_xml,
                        }
                    )
                    page.get_by_role("button", name="Import report").click()
                    expect(
                        page.get_by_text("JUnit report imported.", exact=True)
                    ).to_be_visible()
                    page.get_by_role("button", name="Import report").click()
                    expect(
                        intake.get_by_text("Report already imported.", exact=False)
                    ).to_be_visible()
                    page.locator("summary").filter(has_text="fixture.xml").click()
                    expect(page.get_by_text("unproven", exact=True)).to_be_visible()
                    expect(
                        page.get_by_text("<b id='report-mark'>record</b>", exact=False)
                    ).to_be_visible()
                    expect(page.locator("#report-mark")).to_have_count(0)
                    page.get_by_label("JUnit report").set_input_files(
                        {
                            "name": "bad.xml",
                            "mimeType": "text/xml",
                            "buffer": b"<testsuite>",
                        }
                    )
                    page.get_by_role("button", name="Import report").click()
                    expect(intake.get_by_role("alert")).to_be_visible()
                    page.get_by_role("link", name="Requirements", exact=True).click()
                    upload(page, content.replace(b"required field", b"required fields"))
                    page.get_by_role("button", name="Propose revision").click()
                    expect(
                        page.get_by_text("Revision proposal submitted.", exact=True)
                    ).to_be_visible()
                    approve = page.get_by_role("button", name="Approve revision")
                    form = approve.locator("xpath=ancestor::form")
                    form.get_by_label("Change classification").select_option("semantic")
                    form.get_by_label("Rationale").fill(
                        "The expected export shape has changed."
                    )
                    approve.click()
                    expect(
                        page.get_by_text("Workspace updated.", exact=True)
                    ).to_be_visible()
                    self.assertEqual(external, [])
                    context.close()

                with _process(profile) as (origin, code):
                    context, page, external = open_browser(origin, code)
                    expect(
                        page.get_by_text("semantic", exact=False).first
                    ).to_be_visible()
                    page.get_by_role(
                        "link", name="History & export", exact=True
                    ).click()
                    historical = page.locator("article").filter(
                        has_text=expected_digest
                    )
                    historical.get_by_role("button", name="Reopen baseline").click()
                    expect(
                        page.get_by_text(
                            "This baseline is open for inspection", exact=False
                        )
                    ).to_be_visible()
                    expect(
                        page.get_by_text("Baseline opened.", exact=False)
                    ).to_be_visible()
                    expect(
                        page.get_by_text("Historical capture", exact=False)
                    ).to_be_visible()
                    page.get_by_role(
                        "button", name="Recheck baseline integrity"
                    ).click()
                    expect(
                        page.get_by_text(
                            "Baseline integrity recheck completed.", exact=False
                        )
                    ).to_be_visible()
                    with page.expect_download() as downloaded:
                        page.get_by_role("button", name="Download audit JSON").click()
                    payload = json.loads(
                        downloaded.value.path().read_text(encoding="utf-8")
                    )
                    self.assertEqual(payload["baseline"]["commit"], commit)
                    self.assertEqual(
                        payload["baseline"]["specification_digest"], expected_digest
                    )
                    self.assertEqual(
                        payload["criteria"][0]["criterion"]["object_id"], "SG-R001-AC01"
                    )
                    self.assertEqual(payload["criteria"][0]["verdict"], "unresolved")
                    self.assertEqual(payload["reports"][0]["origin_status"], "unproven")
                    self.assertIsNone(payload["reports"][0]["origin"])
                    self.assertTrue(
                        any(
                            item["state"] == "approved"
                            and item["classification"] == "semantic"
                            for item in payload["revision_history"]
                        )
                    )
                    self.assertEqual(external, [])
                    context.close()
            finally:
                browser.close()
