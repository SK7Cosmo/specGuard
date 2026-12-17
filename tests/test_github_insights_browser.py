"""Exercise the built Local Engineering and Hosted Demo views with Chromium."""

import os
import tempfile
import unittest
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright
from test_github_insights import BASE, REPO, MockGitHub
from test_local_ingress import running_server
from test_local_workflow import GIT, NODE, SPEC, fixture_git
from test_workspace_browser import (
    CONTROLLED,
    FRONTEND,
    HOSTED,
    ORIGIN,
    fixture_routes,
    navigation,
)

from specguard.git_snapshot import LocalGitRepository
from specguard.github_insights import GITHUB_INSIGHTS_PATH
from specguard.local_workflow import LocalWorkflow

BROWSER = os.environ.get("SPECGUARD_WORKSPACE_BROWSER")


@unittest.skipUnless(
    BROWSER, "set SPECGUARD_WORKSPACE_BROWSER to an approved Chromium executable"
)
class GitHubInsightsBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(
            executable_path=BROWSER,
            args=["--disable-background-networking", "--disable-component-update"],
        )
        cls.addClassCleanup(cls.browser.close)

    def mobile_page(self):
        context = self.browser.new_context(
            viewport={"width": 320, "height": 800}, service_workers="block"
        )
        self.addCleanup(context.close)
        page = context.new_page()
        page.set_default_timeout(8000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        return context, page

    def assert_responsive(self, page):
        self.assertTrue(
            page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        )
        page.set_viewport_size({"width": 1440, "height": 900})
        self.assertTrue(
            page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        )

    def test_hosted_fixture_is_responsive_and_uses_only_exported_resources(self):
        context, page = self.mobile_page()
        served = fixture_routes(context, HOSTED)
        requests = []
        page.on("request", lambda request: requests.append(request))
        page.goto(ORIGIN)
        navigation(page, "GitHub Insights")
        expect(
            page.get_by_text("Synthetic GitHub fixture.", exact=False)
        ).to_be_visible()
        expect(page.get_by_role("heading", name="SK7Cosmo/SpecGuard")).to_be_visible()
        for heading in (
            "Recent commits",
            "Recent pull requests",
            "Recent workflow runs",
            "Languages by bytes",
        ):
            expect(page.get_by_role("heading", name=heading)).to_be_visible()
        main = page.get_by_role("main")
        expect(main.get_by_role("button")).to_have_count(0)
        expect(
            main.get_by_text(
                "Local Engineering implements a read-only GitHub API integration", exact=False
            )
        ).to_be_visible()
        repository = main.get_by_role("link", name="SpecGuard public GitHub repository")
        expect(repository).to_be_visible()
        expect(repository).to_have_attribute("href", "https://github.com/SK7Cosmo/SpecGuard")
        repository.focus()
        expect(repository).to_be_focused()
        self.assert_responsive(page)
        self.assertTrue(served)
        self.assertTrue(
            all(
                request.method == "GET" and request.url.startswith(ORIGIN + "/")
                for request in requests
            )
        )
        self.assertFalse(any(path.startswith("/api/") for _, path in served))
        for export, private_client, fixture_label in (
            (FRONTEND / "out", True, False),
            (HOSTED, False, True),
            (CONTROLLED, False, False),
        ):
            with self.subTest(export=export.name):
                files = [
                    path.read_bytes() for path in export.rglob("*") if path.is_file()
                ]
                self.assertTrue(files)
                self.assertEqual(
                    any(GITHUB_INSIGHTS_PATH.encode() in data for data in files),
                    private_client,
                )
                self.assertEqual(
                    any(b"Synthetic GitHub fixture." in data for data in files),
                    fixture_label,
                )
                self.assertFalse(
                    any(
                        b"https://api.github.com" in data or REPO.encode() in data
                        for data in files
                    )
                )

    @unittest.skipUnless(
        GIT and NODE, "Git and Node are required for the synthetic audit fixture"
    )
    def test_local_view_loads_refreshes_and_keeps_the_audit_separate(self):
        fixture = MockGitHub()
        fixture.payloads[""]["description"] += " " + "D" * 300
        fixture.payloads["/pulls"][0]["title"] = (
            "<strong>Inert title</strong> " + "L" * 120
        )
        fixture.payloads["/actions/runs"] = {"workflow_runs": []}
        context, page = self.mobile_page()
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch).resolve()
            commit = fixture_git(root / "repo")
            workflow = LocalWorkflow(
                root / "audit.db",
                LocalGitRepository(root / "repo", Path(GIT), 15),
                (commit,),
                Path(NODE),
            )
            with running_server(
                workflow=workflow, github_insights=fixture.service()
            ) as (origin, code):
                external = []

                def block_external(route):
                    if route.request.url.startswith(origin + "/"):
                        route.continue_()
                    else:
                        external.append(route.request.url)
                        route.abort()

                context.route("**/*", block_external)
                page.goto(origin + "/#github-insights")
                expect(
                    page.get_by_text(
                        "to start a session with the operator", exact=False
                    )
                ).to_be_visible()
                self.assertEqual(fixture.requests, [])
                navigation(page, "Overview")
                page.get_by_label("Terminal code").fill(code)
                page.get_by_role("button", name="Start session").click()
                expect(page.get_by_text("Session active.", exact=True)).to_be_visible()
                navigation(page, "Requirements")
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
                expect(page.get_by_text("Baseline staged.", exact=True)).to_be_visible()
                before = page.request.post(
                    origin + "/api/v1/workflow/view",
                    headers={"Origin": origin},
                    data={"baseline": None},
                ).json()
                self.assertIsNotNone(before["audit"])
                held = []
                route_pattern = "**" + GITHUB_INSIGHTS_PATH
                context.route(route_pattern, lambda route: held.append(route), times=1)
                with page.expect_request(
                    lambda request: request.url.endswith(GITHUB_INSIGHTS_PATH)
                ):
                    navigation(page, "GitHub Insights")
                expect(
                    page.get_by_text("Loading GitHub metadata…", exact=True)
                ).to_be_visible()
                self.assertEqual(len(held), 1)
                held.pop().continue_()
                expect(page.get_by_role("heading", name=REPO)).to_be_visible()
                expect(page.locator("main strong")).to_have_count(0)
                expect(
                    page.get_by_text("<strong>Inert title</strong>", exact=False)
                ).to_be_visible()
                expect(
                    page.get_by_text("No recent GitHub Actions runs.", exact=True)
                ).to_be_visible()
                expect(page.get_by_role("link", name="1234567")).to_have_attribute(
                    "href",
                    f"https://github.com/{REPO}/commit/{fixture.payloads['/commits'][0]['sha']}",
                )
                expect(page.get_by_text("80%", exact=True)).to_be_visible()
                expect(page.locator("main .baseline")).to_have_count(0)
                self.assert_responsive(page)
                refresh = page.get_by_role("button", name="Refresh GitHub metadata")
                fixture.time = 5
                fixture.responses["/languages"] = httpx.ConnectError(
                    "synthetic private diagnostic"
                )
                refresh.click()
                expect(page.get_by_text("stale", exact=True)).to_be_visible()
                expect(page.get_by_role("heading", name=REPO)).to_be_visible()
                expect(page.get_by_text("synthetic private diagnostic")).to_have_count(
                    0
                )
                fixture.time = 905
                refresh.click()
                expect(page.get_by_text("unavailable", exact=True)).to_be_visible()
                expect(page.get_by_role("heading", name=REPO)).to_have_count(0)
                fixture.time = 910
                fixture.responses[""] = httpx.Response(200, content=b"bad JSON")
                refresh.click()
                expect(page.get_by_text("error", exact=True)).to_be_visible()
                fixture.time = 915
                fixture.responses.clear()
                fixture.payloads[""]["stargazers_count"] = 41
                refresh.click()
                expect(page.get_by_text("41", exact=True)).to_be_visible()
                self.assertEqual(fixture.requests[-1].url.path, BASE + "/languages")
                after = page.request.post(
                    origin + "/api/v1/workflow/view",
                    headers={"Origin": origin},
                    data={"baseline": None},
                ).json()
                self.assertEqual(after, before)
                navigation(page, "Overview")
                page.get_by_role("button", name="Sign out").click()
                expect(page.get_by_text("Session ended.", exact=True)).to_be_visible()
                navigation(page, "GitHub Insights")
                expect(page.get_by_role("heading", name=REPO)).to_have_count(0)
                self.assertEqual(external, [])
