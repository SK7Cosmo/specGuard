"""Real Chromium DOM checks, with all requests routed to static files or synthetic code."""

import base64
import json
import mimetypes
import os
import unittest
from hashlib import sha256
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import expect, sync_playwright
from test_local_ingress import running_server
from test_workspace import (
    COMMIT,
    FIELD,
    MARKUP,
    NEXT_COMMIT,
    REVIEW,
    SPECIFICATION,
    AlterableStore,
    report,
    review_export,
    workspace,
)

from specguard.junit import ReportRejected
from specguard.workspace import WorkspaceError

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
CONTROLLED = FRONTEND / "out-controlled"
HOSTED = FRONTEND / "out-hosted"
ORIGIN = "https://specguard.test"
TEST_ROUTE = "/__sg_test__/operation"


def respond(workbench, message):
    """Translate test-only browser commands into actual in-process component calls."""
    operation = message.pop("operation")
    if operation == "view":
        return workbench.view(message["baseline"])
    if operation == "apply":
        workbench.apply(
            operation=message["operation_name"],
            baseline_id=message["baseline"],
            version=message["version"],
            arguments=message["arguments"],
        )
    elif operation == "stage":
        workbench.stage(
            message["version"],
            message["revision"],
            message["format"],
            base64.b64decode(message["content"], validate=True),
            parent=message["baseline"],
        )
    elif operation == "report":
        content = base64.b64decode(message["content"], validate=True)
        source = message["source"]
        key = sha256(
            json.dumps(
                [message["baseline"], source, sha256(content).hexdigest()]
            ).encode()
        ).hexdigest()
        workbench.apply(
            "import_report",
            message["baseline"],
            message["version"],
            {
                "content": content,
                "source": source,
                "key": key,
            },
        )
    elif operation == "export":
        return workbench.export_snapshot(message["baseline"])
    elif operation == "source":
        return workbench.source_page(
            message["baseline"], message["object"], message["offset"]
        )
    else:
        raise WorkspaceError("unavailable", "This fixture operation is unavailable.")
    return workbench.view()


def safe_failure_view(workbench, message):
    try:
        baseline = message.get("baseline")
        return workbench.view(baseline) if isinstance(baseline, str) else None
    except (WorkspaceError, OSError):
        return None


def fixture_routes(context, root, *, workbench=None, fail_first=False):
    requests = []

    def handle(route):
        nonlocal fail_first
        request = route.request
        if not request.url.startswith(ORIGIN + "/"):
            route.abort()
            return
        path = unquote(urlsplit(request.url).path)
        requests.append((request.method, path))
        if path == TEST_ROUTE and request.method == "POST" and workbench is not None:
            if fail_first:
                fail_first = False
                route.abort()
                return
            message = request.post_data_json
            operation = message.get("operation")
            try:
                value = respond(workbench, message)
            except WorkspaceError as error:
                route.fulfill(status=409, json=error.details)
            except ReportRejected as error:
                route.fulfill(
                    status=422,
                    json={
                        "code": error.code,
                        "line": error.line,
                        "message": "Correct the JUnit XML and retry the import.",
                        "view": safe_failure_view(workbench, message),
                    },
                )
            except (ValueError, TypeError, KeyError) as error:
                if operation == "report" and str(error) in (
                    "interrupted",
                    "import-store-unavailable",
                ):
                    route.fulfill(
                        status=503,
                        json={
                            "code": str(error),
                            "message": "The report could not be saved. Retry the same import.",
                            "view": safe_failure_view(workbench, message),
                        },
                    )
                    return
                if operation == "apply" and str(error) in (
                    "altered-artifact",
                    "missing-artifact",
                    "unreadable-artifact",
                ):
                    route.fulfill(
                        status=409,
                        json={
                            "code": str(error),
                            "message": "Artifact integrity could not be verified. Restore access and submit a fresh review.",
                        },
                    )
                    return
                route.fulfill(
                    status=422,
                    json={"message": "Review the selected records and retry."},
                )
            except OSError:
                route.fulfill(
                    status=503,
                    json={
                        "message": "Fixture evidence is unavailable. Restore access and retry."
                    },
                )
            else:
                if isinstance(value, bytes):
                    route.fulfill(
                        status=200, content_type="application/json", body=value
                    )
                else:
                    route.fulfill(status=200, json=value)
            return
        asset = (root / (path.lstrip("/") or "index.html")).resolve()
        if (
            request.method != "GET"
            or not asset.is_relative_to(root)
            or not asset.is_file()
        ):
            route.fulfill(status=404, body="Unavailable")
            return
        route.fulfill(
            status=200, path=asset, content_type=mimetypes.guess_type(asset)[0]
        )

    context.route("**/*", handle)
    return requests


def navigation(page, stage, *, title=None):
    page.get_by_role("navigation").get_by_role("link", name=stage, exact=True).click()
    expect(page.get_by_role("heading", level=1)).to_have_text(title or stage)


def fill_review(scope):
    scope.get_by_label("Reviewer", exact=True).fill(REVIEW["reviewer"])
    scope.get_by_label("Rationale", exact=True).fill(REVIEW["rationale"])


def record_screenshot(page, filename):
    if directory := os.environ.get("SPECGUARD_WORKSPACE_SCREENSHOTS"):
        page.evaluate("window.scrollTo(0, 0)")
        page.screenshot(path=Path(directory) / filename, full_page=True)


def stage_markdown(page, commit, source):
    page.get_by_label("Pinned Git commit").select_option(commit)
    page.get_by_label("Specification format").select_option("markdown")
    page.get_by_label("Specification file").set_input_files(
        {"name": "review.md", "mimeType": "text/markdown", "buffer": source}
    )
    page.get_by_role("button", name="Stage baseline").click()
    expect(page.get_by_role("status")).to_have_text("Baseline staged.")
    expect(page.locator(".baseline")).to_contain_text(sha256(source).hexdigest())


@unittest.skipUnless(
    os.environ.get("SPECGUARD_WORKSPACE_BROWSER"),
    "set SPECGUARD_WORKSPACE_BROWSER to an approved Chromium executable",
)
class WorkspaceBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(
            executable_path=os.environ["SPECGUARD_WORKSPACE_BROWSER"],
            args=["--disable-background-networking", "--disable-component-update"],
        )
        cls.addClassCleanup(cls.browser.close)

    def page(self):
        context = self.browser.new_context(
            service_workers="block", accept_downloads=True
        )
        self.addCleanup(context.close)
        page = context.new_page()
        page.set_default_timeout(6000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        return context, page

    def test_explicit_baseline_bookmarks_fail_closed_and_recover_deliberately(self):
        work = workspace()
        work.stage(0, COMMIT, "markdown", SPECIFICATION)
        first = work.view()
        work.stage(
            first["version"],
            NEXT_COMMIT,
            "markdown",
            SPECIFICATION.replace(b"contains", b"always contains"),
            parent=first["current"],
        )
        current = work.view()
        context, page = self.page()
        requests = fixture_routes(context, CONTROLLED, workbench=work)
        root = ORIGIN + f"/#requirements/{FIELD}"
        alert = page.get_by_role("main").get_by_role("alert")
        stage = page.get_by_role("button", name="Stage baseline")
        old = first["current"]
        bad = root + "?baseline=" + old[:-1]

        for suffix in (old[:-1], "", "f" * 64, f"{old}&baseline={current['current']}"):
            bookmark = root + "?baseline=" + suffix
            page.goto(bookmark)
            expect(alert).to_be_visible()
            expect(stage).to_have_count(0)
            expect(page.locator(".baseline")).to_have_count(0)
            self.assertEqual(page.url, bookmark)
        page.goto(bad)
        expect(alert).to_contain_text("Invalid baseline selection")
        before = requests.count(("POST", TEST_ROUTE))
        page.reload()
        expect(alert).to_contain_text("Invalid baseline selection")
        self.assertEqual(requests.count(("POST", TEST_ROUTE)), before)
        navigation(page, "Evidence Vault")
        expect(alert).to_be_visible()
        expect(page.get_by_role("button", name="Import report")).to_have_count(0)
        self.assertTrue(page.url.endswith("?baseline=" + old[:-1]))
        page.go_back()
        expect(alert).to_be_visible()
        self.assertEqual(page.url, bad)
        page.get_by_role("button", name="Open current baseline").click()
        expect(stage).to_be_enabled()
        expect(page.locator(".baseline")).to_contain_text(NEXT_COMMIT)
        page.go_back()
        expect(alert).to_be_visible()
        expect(stage).to_have_count(0)
        self.assertEqual(page.url, bad)
        page.go_forward()
        expect(stage).to_be_enabled()
        page.goto(root + "?baseline=" + old)
        expect(page.locator(".baseline")).to_contain_text(COMMIT)
        expect(stage).to_be_disabled()
        page.reload()
        expect(stage).to_be_disabled()
        self.assertTrue(page.url.endswith(old))

        held = []
        context.route("**" + TEST_ROUTE, lambda route: held.append(route), times=1)
        page.goto(root + "?baseline=" + current["current"])
        expect(page.get_by_role("status")).to_have_text("Loading workspace…")
        page.goto(bad)
        expect(alert).to_be_visible()
        with page.expect_response(lambda response: response.url.endswith(TEST_ROUTE)):
            held.pop().fulfill(json=current)
        page.evaluate(
            "new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
        )
        expect(stage).to_have_count(0)
        self.assertEqual(page.url, bad)
        page.goto(root)
        expect(stage).to_be_enabled()
        expect(page.locator(".baseline")).to_contain_text(NEXT_COMMIT)
        with self.assertRaisesRegex(WorkspaceError, "stale-parent"):
            work.stage(
                current["version"], COMMIT, "markdown", SPECIFICATION, parent=old
            )
        with self.assertRaisesRegex(WorkspaceError, "unknown-baseline"):
            work.apply("capture", old, current["version"], {})
        self.assertEqual(work.view(), current)

    def test_clarification_revision_history_and_delayed_selection(self):
        work = workspace(audit="remediation-clarification")
        context, page = self.page()
        fixture_routes(context, CONTROLLED, workbench=work)
        page.goto(ORIGIN + f"/#requirements/{FIELD}")
        first = f"## SG-R018\r\nInspect literal <b>markup</b>.\r\n### {FIELD}\r\nInspect the first format.\r\n".encode()
        second = first.replace(b"the first", b"the successor")
        stage_markdown(page, COMMIT, first)
        first_view = work.view()
        first_id = first_view["current"]
        clarification = (
            page.locator("details")
            .filter(has=page.get_by_text("Record a clarification", exact=True))
            .last
        )
        clarification.locator("summary").click()
        clarification.get_by_label("Clarification reason").select_option("vague")
        clarification.get_by_label("Reviewer").fill("First revision reader")
        clarification.get_by_label("Rationale").fill(
            "I inspected only the first revision."
        )
        stage_markdown(page, NEXT_COMMIT, second)
        next_view = work.view()
        next_id = next_view["current"]
        for baseline, version, code in (
            (first_id, first_view["version"], "stale-view"),
            (next_id, next_view["version"], "stale-clarification"),
        ):
            response = page.evaluate(
                """async ({ path, body }) => {
                  const response = await fetch(path, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(body),
                  });
                  return [response.status, (await response.json()).code];
                }""",
                {
                    "path": TEST_ROUTE,
                    "body": {
                        "operation": "apply",
                        "operation_name": "clarify_criterion",
                        "baseline": baseline,
                        "version": version,
                        "arguments": {
                            "criterion_id": FIELD,
                            "binding": first_view["requirements"][0]["criteria"][0][
                                "clarification_binding"
                            ],
                            "reason": "vague",
                            "reviewer": "First revision reader",
                            "rationale": "I inspected only the first revision.",
                        },
                    },
                },
            )
            self.assertEqual(response, [409, code])
            self.assertEqual(work.view(), next_view)
        expect(
            page.get_by_text("Inspect the successor format.", exact=True)
        ).to_be_visible()
        self.assertEqual(clarification.get_by_label("Rationale").input_value(), "")
        self.assertEqual(clarification.get_by_label("Reviewer").input_value(), "")
        self.assertEqual(
            clarification.get_by_label("Clarification reason").input_value(), ""
        )
        self.assertIsNone(work.view()["audit"]["criteria"][0]["clarification"])
        clarification.locator("summary").click()
        clarification.get_by_label("Clarification reason").select_option("compound")
        clarification.get_by_label("Reviewer").fill("Successor reviewer")
        clarification.get_by_label("Rationale").fill("I inspected the successor.")
        clarification.get_by_role("button", name="Save clarification").click()
        expect(page.get_by_role("status")).to_have_text("Workspace updated.")
        expect(
            page.get_by_text("I inspected the successor.", exact=False)
        ).to_be_visible()
        self.assertIsNone(work.view(first_id)["audit"]["criteria"][0]["clarification"])
        record_screenshot(page, "SG-05I-remediation-clarification.png")

        navigation(page, "History & export")
        page.get_by_role("button", name="Reopen baseline").first.click()
        expect(page.locator(".baseline")).to_contain_text(COMMIT)
        navigation(page, "Requirements")
        expect(page.get_by_role("button", name="Stage baseline")).to_be_disabled()
        navigation(page, "History & export")
        held = []

        def hold_one_view(route):
            body = route.request.post_data_json
            if body.get("operation") == "view" and body.get("baseline") == next_id:
                held.append(route)
            else:
                route.fallback()

        context.route("**" + TEST_ROUTE, hold_one_view)
        page.get_by_role("button", name="Reopen baseline").last.click()
        expect(page.get_by_role("status")).to_have_text("Loading workspace…")
        page.go_back()
        expect(page.get_by_role("heading", level=1)).to_have_text("Requirements")
        expect(page.locator(".baseline")).to_contain_text(COMMIT)
        self.assertIn(first_id, page.url)
        with page.expect_response(lambda response: response.url.endswith(TEST_ROUTE)):
            held.pop().fulfill(json=work.view(next_id))
        page.evaluate(
            "new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
        )
        expect(page.locator(".baseline")).to_contain_text(COMMIT)
        expect(page.get_by_role("button", name="Stage baseline")).to_be_disabled()
        self.assertEqual(work.view()["current"], next_id)

    def test_long_source_navigation_and_export_synchronize_visible_state(self):
        work = workspace(audit="remediation-export")
        context, page = self.page()
        fixture_routes(context, CONTROLLED, workbench=work)
        page.goto(ORIGIN + f"/#requirements/{FIELD}")
        text = (
            f"## SG-R018\r\nInspect literal <b>markup</b>.\r\n### {FIELD}\r\n"
            + "Inspect this field. " * 225
        )
        stage_markdown(page, COMMIT, (text + "\r\n").encode())
        page.locator("summary").filter(has_text="Accepted requirement source").click()
        criterion_source = page.locator("article details").filter(
            has=page.get_by_text("Accepted source span", exact=True)
        )
        criterion_source.locator("summary").click()
        expect(
            page.get_by_text("Read the full expectation in the source span.")
        ).to_be_visible()
        criterion_source.get_by_role("button", name="Next page").click()
        expect(
            criterion_source.get_by_role("button", name="First page")
        ).to_be_visible()
        expect(criterion_source.locator("pre")).to_contain_text("Inspect this field.")
        page.set_viewport_size({"width": 320, "height": 900})
        self.assertTrue(
            page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        )
        record_screenshot(page, "SG-05I-remediation-source.png")

        stage_markdown(page, NEXT_COMMIT, SPECIFICATION)
        navigation(page, "Evidence Vault")
        report_input = page.get_by_label("JUnit report")
        report_input.set_input_files(
            {"name": "bad.xml", "mimeType": "text/xml", "buffer": b"<bad"}
        )
        before = work.view()["version"]
        for attempt in (1, 2):
            page.get_by_role("button", name="Import report").click()
            expect(page.get_by_role("main").get_by_role("alert")).to_contain_text(
                "malformed-xml"
            )
            expect(page.get_by_text(f"Attempt {attempt}", exact=False)).to_be_visible()
            self.assertEqual(work.view()["version"], before + attempt)
        navigation(page, "Verdicts")
        item = page.locator("summary").filter(has_text=FIELD)
        expect(item).to_contain_text("unresolved")
        observed = review_export(work, "passed", "second-reviewer")
        expect(item).to_contain_text("unresolved")
        navigation(page, "History & export")
        with page.expect_download() as download:
            page.get_by_role("button", name="Download audit JSON").click()
        self.assertEqual(
            download.value.path().read_bytes(), work.export(observed["current"])
        )
        expect(page.get_by_role("status")).to_contain_text(
            "workspace shows the exported snapshot"
        )
        page.go_back()
        expect(item).to_contain_text("verified")

    def test_open_assertion_form_cannot_publish_a_review_after_artifact_damage(self):
        store = AlterableStore()
        work = workspace(store=store)
        work.stage(0, COMMIT, "markdown", SPECIFICATION)
        state = work.view()
        work.apply(
            "import_report",
            state["current"],
            state["version"],
            {
                "key": "review",
                "source": "review.xml",
                "content": report(("test_export", "passed")),
            },
        )
        doc = work.view()["audit"]["reports"][0]
        context, page = self.page()
        fixture_routes(context, CONTROLLED, workbench=work)
        page.goto(ORIGIN + "/#evidence")
        page.locator("summary").filter(has_text="review.xml").click()
        page.locator("summary").filter(
            has_text="tests.test_export · test_export"
        ).click()
        evidence = page.locator("details[open] > details[open]")
        test = next(
            row for row in work.view()["artifacts"] if row["name"] == "test_export"
        )
        evidence.get_by_label("Indexed test").select_option(test["id"])
        evidence.get_by_label("Assertion line").fill("4")
        evidence.get_by_label("Criterion", exact=True).select_option(FIELD)
        evidence.get_by_label("Assertion relevance").select_option("relevant")
        evidence.get_by_label("Observed assertion outcome").select_option("passed")
        evidence.get_by_label("Observation", exact=True).fill(
            "The field exists in the pinned test."
        )
        fill_review(evidence)
        store.altered.add(doc["artifact_digest"])
        evidence.get_by_role("button", name="Record assertion review").click()
        expect(page.get_by_role("main").get_by_role("alert")).to_contain_text(
            "altered-artifact"
        )
        store.altered.clear()
        restored = work.view()["audit"]
        self.assertEqual(restored["assessments"], [])
        self.assertEqual(restored["criteria"][0]["verdict"], "unresolved")
        evidence.get_by_role("button", name="Record assertion review").click()
        expect(page.get_by_text("admissible observation")).to_be_visible()
        self.assertEqual(work.view()["audit"]["criteria"][0]["verdict"], "verified")

    def test_controlled_intake_case_review_evidence_and_export(self):
        workbench = workspace()
        context, page = self.page()
        requests = fixture_routes(
            context, CONTROLLED, workbench=workbench, fail_first=True
        )
        page.goto(ORIGIN + "/#requirements")
        notice = page.get_by_role("main").get_by_role("alert")
        expect(notice).to_contain_text("unreachable")
        page.get_by_role("button", name="Refresh workspace").click()
        expect(
            page.get_by_text("No accepted specification is available.")
        ).to_be_visible()
        page.get_by_label("Pinned Git commit").select_option(COMMIT)
        page.get_by_label("Specification format").select_option("yaml-v1")
        file = page.get_by_label("Specification file")
        file.set_input_files(
            {
                "name": "invalid.yaml",
                "mimeType": "text/yaml",
                "buffer": b"schema_version: 1\nschema_version: 1",
            }
        )
        page.get_by_role("button", name="Stage baseline").click()
        expect(notice).to_contain_text("specification")
        page.get_by_label("Specification format").select_option("markdown")
        file.set_input_files(
            {"name": "review.md", "mimeType": "text/markdown", "buffer": SPECIFICATION}
        )
        page.get_by_role("button", name="Stage baseline").click()
        expect(page.get_by_role("status")).to_have_text("Baseline staged.")
        baseline = workbench.view()["current"]
        page.locator("summary").filter(has_text="SG-R018").first.click()
        expect(page.get_by_text(MARKUP, exact=True)).to_be_visible()
        self.assertEqual(page.locator("b[data-fixture]").count(), 0)
        expect(page.locator(".baseline")).to_contain_text(COMMIT)
        expect(page.locator(".baseline")).to_contain_text(
            sha256(SPECIFICATION).hexdigest()
        )
        for width in (390, 768, 1440):
            page.set_viewport_size({"width": width, "height": 900})
            self.assertTrue(
                page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            )
        record_screenshot(page, "SG-05I-requirements.png")

        navigation(page, "Traceability")
        expect(page.get_by_role("heading", name="Ghost findings")).to_be_visible()
        expect(page.locator(".baseline")).to_contain_text(baseline)
        finding_scope = (
            page.locator("details")
            .filter(
                has=page.get_by_role(
                    "button", name="Dismiss finding", include_hidden=True
                )
            )
            .first
        )
        finding_scope.locator("summary").click()
        fill_review(finding_scope)
        finding_scope.get_by_role("button", name="Dismiss finding").click()
        expect(page.get_by_text("dismissed", exact=True)).to_be_visible()

        navigation(page, "Adversarial cases")
        case = (
            page.locator("details")
            .filter(
                has=page.get_by_role(
                    "button", name="Approve saved draft", include_hidden=True
                )
            )
            .first
        )
        case.locator("summary").click()
        fill_review(case)
        case.get_by_label("Edited expected outcome").fill("Accept fixture order")
        case.get_by_role("button", name="Save edit").click()
        expect(page.get_by_role("status")).to_have_text("Workspace updated.")
        self.assertEqual(workbench.view()["audit"]["cases"], [])
        edited_case = page.locator("details").filter(
            has_text="Declared outcome · Accept fixture order"
        )
        edited_case.locator("summary").click()
        fill_review(edited_case)
        edited_case.get_by_role("button", name="Approve saved draft").click()
        expect(page.get_by_text("approved", exact=True)).to_be_visible()
        self.assertEqual(len(workbench.view()["drafts"]), 2)

        navigation(page, "Evidence Vault")
        upload = page.get_by_label("JUnit report")
        upload.set_input_files(
            {"name": "invalid.xml", "mimeType": "text/xml", "buffer": b"<broken"}
        )
        page.get_by_role("button", name="Import report").click()
        expect(notice).to_contain_text("malformed-xml")
        upload.set_input_files(
            {
                "name": "fixture.xml",
                "mimeType": "text/xml",
                "buffer": report(("test_export", "failed")),
            }
        )
        page.get_by_role("button", name="Import report").click()
        expect(page.get_by_role("status")).to_have_text("JUnit report imported.")
        page.locator("summary").filter(has_text="fixture.xml").click()
        page.locator("summary").filter(
            has_text="tests.test_export · test_export"
        ).click()
        evidence = page.locator("details[open] > details[open]")
        test = next(
            row for row in workbench.view()["artifacts"] if row["name"] == "test_export"
        )
        evidence.get_by_label("Indexed test").select_option(test["id"])
        expect(
            evidence.get_by_text('assert "evidence_ids" in export_record', exact=False)
        ).to_be_visible()
        evidence.get_by_label("Assertion line").fill("4")
        evidence.get_by_label("Criterion", exact=True).select_option(FIELD)
        evidence.get_by_label("Assertion relevance").select_option("relevant")
        evidence.get_by_label("Observed assertion outcome").select_option("failed")
        evidence.get_by_label("Observation", exact=True).fill(
            "The exported field was missing."
        )
        fill_review(evidence)
        evidence.get_by_role("button", name="Record assertion review").click()
        expect(page.get_by_text("admissible observation")).to_be_visible()

        navigation(page, "Verdicts")
        page.locator("summary").filter(has_text=FIELD).click()
        expect(page.get_by_text("assertion mismatch", exact=True)).to_be_visible()
        page.get_by_role("link", name="Supporting observation", exact=False).click()
        expect(page.get_by_role("heading", level=1)).to_have_text("Evidence Vault")
        expect(
            page.get_by_text("The exported field was missing.", exact=False)
        ).to_be_visible()
        navigation(page, "History & export")
        with page.expect_download() as download:
            page.get_by_role("button", name="Download audit JSON").click()
        payload = download.value.path().read_bytes()
        self.assertEqual(payload, workbench.export(baseline))
        self.assertEqual(json.loads(payload)["baseline"]["commit"], COMMIT)
        self.assertEqual(
            {method for method, path in requests if path == TEST_ROUTE}, {"POST"}
        )
        self.assertFalse(any(path.startswith("/api/") for _, path in requests))

    def test_conflict_stale_history_and_consent(self):
        store = AlterableStore()
        workbench = workspace(store=store)
        workbench.stage(0, COMMIT, "markdown", SPECIFICATION)
        review_export(workbench, "failed", "failure")
        conflicted = review_export(workbench, "passed", "passing")
        context, page = self.page()
        fixture_routes(context, CONTROLLED, workbench=workbench)
        page.goto(ORIGIN + f"/#verdicts/{FIELD}")
        expect(page.get_by_text("conflicting evidence", exact=True)).to_be_visible()
        expect(page.locator(".baseline")).to_contain_text(COMMIT)
        record_screenshot(page, "SG-05I-verdicts.png")
        store.altered.add(
            next(
                row["artifact_digest"]
                for row in conflicted["audit"]["reports"]
                if row["source"] == "passing.xml"
            )
        )
        navigation(page, "Evidence Vault")
        page.get_by_role("button", name="Refresh workspace").click()
        expect(
            page.locator("summary")
            .filter(has_text="passing.xml")
            .get_by_text("altered artifact", exact=True)
        ).to_be_visible()
        navigation(page, "Verdicts")
        page.locator("summary").filter(has_text=FIELD).click()
        expect(page.get_by_text("assertion mismatch", exact=True)).to_be_visible()
        workbench.stage(
            conflicted["version"],
            NEXT_COMMIT,
            "markdown",
            SPECIFICATION,
            parent=conflicted["current"],
        )
        navigation(page, "History & export")
        page.get_by_role("button", name="Refresh workspace").click()
        expect(
            page.get_by_text("This baseline is open for inspection and export.")
        ).to_be_visible()
        page.get_by_role("button", name="Reopen baseline").last.click()
        expect(page.locator(".baseline")).to_contain_text(NEXT_COMMIT)
        navigation(page, "Evidence Vault")
        expect(page.get_by_text("stale", exact=True)).to_have_count(2)
        self.assertEqual(
            page.get_by_role("button", name="Record assertion review").count(), 0
        )

        navigation(page, "Capabilities")
        expect(page.get_by_role("heading", name="Isolated runner")).to_be_visible()
        expect(
            page.get_by_text(
                "Runner attempts and recovery status are unavailable in this profile."
            )
        ).to_be_visible()
        artifact = next(
            row for row in workbench.view()["artifacts"] if row["name"] == "test_export"
        )
        page.get_by_label("Criterion").select_option(FIELD)
        page.get_by_label("Source excerpt").select_option(artifact["id"])
        page.get_by_role("button", name="Build preview").click()
        expect(
            page.get_by_text("https://provider.example.invalid/trace", exact=True)
        ).to_be_visible()
        for button, state in [
            ("Decline", "consent declined"),
            ("Approve exact preview", "consent approved"),
            ("Revoke consent", "consent revoked"),
        ]:
            page.get_by_role("button", name=button).click()
            expect(page.get_by_text(state, exact=True)).to_be_visible()
        self.assertEqual(page.get_by_role("button", name="Dispatch").count(), 0)

    def test_hosted_static_desktop_tablet_mobile_and_keyboard(self):
        context, page = self.page()
        requests = fixture_routes(context, HOSTED)
        page.goto(ORIGIN + "/")
        sample = page.get_by_role("region", name="Order export sample audit")
        expect(
            page.locator(".page-header").get_by_text("Saved sample", exact=True)
        ).to_be_visible()
        navigation(page, "Evidence Vault")
        expect(
            page.get_by_text("Audit records are unavailable in this profile.")
        ).to_be_visible()
        page.get_by_role("link", name="Open saved sample audit").press("Enter")
        expect(sample).to_be_focused()
        expect(
            sample.get_by_text(
                "Test execution, report import and live verification are unavailable here.",
                exact=False,
            )
        ).to_be_visible()
        expect(sample.get_by_text("Static snapshots", exact=True)).to_be_visible()
        expect(sample.get_by_text("1 of 3", exact=True)).to_be_visible()
        expect(sample.get_by_text("assertion mismatch", exact=False)).to_be_visible()
        expect(
            sample.get_by_text("The response omits the records field.", exact=True)
        ).to_be_visible()
        state = sample.get_by_label("Recorded audit state")
        state.select_option(label="Before import")
        expect(sample.get_by_text("0 of 3", exact=True)).to_be_visible()
        expect(
            sample.get_by_text("No reports had been imported in this snapshot.")
        ).to_be_visible()
        state.select_option(label="Imported, awaiting review")
        expect(
            sample.get_by_text("Awaiting assertion review in this snapshot.")
        ).to_have_count(2)
        expect(sample.get_by_text("0 of 3", exact=True)).to_be_visible()
        state.select_option(label="After assertion review")
        sample.get_by_role(
            "link", name="Specification and traceability", exact=True
        ).click()
        self.assertEqual(page.evaluate("location.hash"), "#sample-specification")
        sample.get_by_role("link", name="Supporting observation").first.click()
        self.assertEqual(page.evaluate("location.hash"), "#sample-review-SG-R001-AC01")
        for name in ("Stage sample audit", "Import authored sample JUnit", "Run tests"):
            expect(sample.get_by_role("button", name=name)).to_have_count(0)
        expect(
            page.get_by_role("heading", name="Codex development activity")
        ).to_be_visible()
        expect(page.get_by_text("Distinct tasks", exact=True)).to_be_visible()
        ledger_date = page.locator("time").inner_text()
        self.assertRegex(ledger_date, r"^\d{4}-\d{2}-\d{2}$")
        expect(page.locator("time")).to_have_attribute("datetime", ledger_date)
        recorded = (
            page.get_by_text("Recorded executions", exact=True)
            .locator("..")
            .locator("strong")
        )
        snapshot_total = recorded.inner_text()
        page.get_by_text("Records by activity", exact=True).click()
        page.get_by_label("Model", exact=True).select_option(index=1)
        expect(recorded).to_have_text(snapshot_total)
        expect(page.get_by_text("matching records", exact=False)).to_be_visible()
        page.goto(ORIGIN + "/")
        page.keyboard.press("Tab")
        expect(
            page.get_by_role("link", name="Skip to workspace content")
        ).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.get_by_role("main")).to_be_focused()
        for width in (1440, 768, 390):
            page.set_viewport_size({"width": width, "height": 900})
            for stage in (
                "Requirements",
                "Traceability",
                "Evidence Vault",
                "Capabilities",
            ):
                navigation(page, stage)
                self.assertTrue(
                    page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                )
                expect(
                    page.get_by_role("link", name=stage, exact=True)
                ).to_have_attribute("aria-current", "page")
        expect(
            page.get_by_role("heading", name="Saved sample walkthrough")
        ).to_be_visible()
        expect(
            page.get_by_text("Hosted Demo serves recorded evidence and cannot start tests.")
        ).to_be_visible()
        expect(page.get_by_role("button", name="Run Loan API tests")).to_have_count(0)
        expect(
            page.get_by_text("unavailable in this mode", exact=True).first
        ).to_be_visible()
        expect(
            page.get_by_text("qualification pending", exact=True).first
        ).to_be_visible()
        page.goto(ORIGIN + "/#verdicts/SG-R018-AC01")
        expect(page.get_by_role("heading", level=1)).to_have_text("Verdicts")
        expect(
            page.get_by_text("Audit records are unavailable in this profile.")
        ).to_be_visible()
        self.assertTrue(all(method in {"GET", "HEAD"} for method, _ in requests))
        self.assertFalse(
            any(path.startswith(("/api/", "/__sg_test__/")) for _, path in requests)
        )
        self.assertEqual(page.get_by_role("button", name="Start session").count(), 0)

    def test_local_browser_session_with_real_loopback_application(self):
        context, page = self.page()
        with running_server() as (origin, code):

            def handle(route):
                if not route.request.url.startswith(origin + "/"):
                    route.abort()
                    return
                route.continue_()

            context.route("**/*", handle)
            page.goto(origin)
            page.get_by_label("Terminal code").fill(code)
            page.get_by_role("button", name="Start session").click()
            expect(page.get_by_text("Session active.", exact=True)).to_be_visible()
            self.assertEqual(page.evaluate("document.cookie"), "")
            self.assertEqual(
                page.evaluate(
                    "fetch('/api/v1/audits').then(response => response.status)"
                ),
                403,
            )
            navigation(page, "Traceability")
            expect(
                page.get_by_text("Audit records are unavailable in this profile.")
            ).to_be_visible()
            navigation(page, "Overview")
            page.get_by_role("button", name="Sign out").click()
            expect(page.get_by_text("Session ended.", exact=True)).to_be_visible()
