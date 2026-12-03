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

from specguard.__main__ import load_synthetic_profile
from specguard.git_snapshot import LocalGitRepository
from specguard.local_workflow import LocalWorkflow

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
                page.get_by_role("button", name="End session").click()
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
                    page.locator("summary").filter(has_text="fixture.xml").click()
                    expect(page.get_by_text("unproven", exact=True)).to_be_visible()
                    expect(
                        page.get_by_text("<b id='report-mark'>record</b>", exact=False)
                    ).to_be_visible()
                    expect(page.locator("#report-mark")).to_have_count(0)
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
