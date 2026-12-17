"""Browser verification for the credential-free development analytics dashboard."""

import json
import os
import re
import unittest

import httpx
from playwright.sync_api import expect, sync_playwright
from test_local_ingress import running_server
from test_workspace_browser import CONTROLLED, FRONTEND, HOSTED, ORIGIN, fixture_routes

PAGE = "/development-analytics.html"
ASSET = "/analytics/model-metrics.json"
BROWSER = os.environ.get("SPECGUARD_WORKSPACE_BROWSER")
ASSET_BYTES = (FRONTEND / "public" / ASSET.lstrip("/")).read_bytes()
METRICS = json.loads(ASSET_BYTES)


def fixture_response(status, body):
    def handle(route):
        route.fulfill(status=status, body=body)

    return handle


@unittest.skipUnless(
    BROWSER, "set SPECGUARD_WORKSPACE_BROWSER to an approved Chromium executable"
)
class DevelopmentAnalyticsBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(
            executable_path=BROWSER,
            args=["--disable-background-networking", "--disable-component-update"],
        )
        cls.addClassCleanup(cls.browser.close)

    def new_page(self):
        context = self.browser.new_context(
            viewport={"width": 1440, "height": 1000}, service_workers="block"
        )
        self.addCleanup(context.close)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        return context, page

    def verify_snapshot(self, page):
        expect(
            page.get_by_role("heading", name="Codex Development Analytics", exact=True)
        ).to_be_visible()
        expect(page.locator(".analytics-kpis dd").nth(0)).to_have_text(
            str(METRICS["recorded_execution_count"])
        )
        expect(page.locator(".analytics-kpis dd").nth(1)).to_have_text(
            str(METRICS["distinct_task_count"])
        )
        expect(page.locator(".analytics-kpis dd").nth(2)).to_have_text(
            str(METRICS["known_platform_session_count"])
        )

    def test_static_navigation_direct_load_and_no_protected_requests(self):
        for export in (FRONTEND / "out", CONTROLLED, HOSTED):
            with self.subTest(profile=export.name):
                self.assertEqual((export / ASSET.lstrip("/")).read_bytes(), ASSET_BYTES)
                context, page = self.new_page()
                fixture_routes(context, export)
                page.goto(ORIGIN)
                page.get_by_role(
                    "link", name="Codex Development Analytics", exact=True
                ).click()
                expect(page).to_have_url(ORIGIN + PAGE)
                self.verify_snapshot(page)

                direct_context, page = self.new_page()
                served = fixture_routes(direct_context, export)
                requests = []
                page.on("request", lambda request, seen=requests: seen.append(request))
                page.goto(ORIGIN + PAGE)
                self.verify_snapshot(page)
                self.assertIn(("GET", ASSET), served)
                self.assertTrue(
                    all(request.url.startswith(ORIGIN + "/") for request in requests)
                )
                self.assertFalse(any(path.startswith("/api/") for _, path in served))
                self.assertTrue(all(method == "GET" for method, _ in served))

    def test_charts_filters_explorer_and_responsive_keyboard_controls(self):
        context, page = self.new_page()
        fixture_routes(context, HOSTED)
        page.goto(ORIGIN + PAGE)
        self.verify_snapshot(page)
        page.keyboard.press("Tab")
        expect(
            page.get_by_role("link", name="Skip to analytics content")
        ).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.get_by_role("main")).to_be_focused()
        for width in (1440, 768, 390, 320):
            page.set_viewport_size({"width": width, "height": 900})
            self.assertTrue(
                page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            )
        page.set_viewport_size({"width": 1440, "height": 1000})
        empty_phase = next(
            (
                phase
                for phase in METRICS["phases"]
                if phase["recorded_execution_count"] == 0
            ),
            None,
        )
        if empty_phase:
            page.get_by_role("button", name=f"{empty_phase['display_name']} 0").click()
            expect(page.locator(".phase-detail")).to_contain_text(
                empty_phase["display_name"]
            )
        else:
            page.get_by_label("Task ID search").fill("NO-SUCH-TASK")
        expect(
            page.get_by_text("No execution records match these filters.", exact=False)
        ).to_be_visible()
        page.get_by_role("button", name="Reset filters").click()

        page.get_by_label("Model view").select_option("model")
        generic_sol = METRICS["model_distribution"]["sol"]
        expect(
            page.locator("#analysis").get_by_role(
                "button", name=re.compile(rf"^Sol {generic_sol} \d+(?:\.\d+)?%$")
            )
        ).to_be_visible()
        page.get_by_label("Compare by").select_option("effort")
        medium = METRICS["phase_by_reasoning_effort"]["build"]["medium"]
        page.get_by_role("button", name=f"Build, Medium, {medium} executions").click()
        expect(
            page.get_by_role("combobox", name="Lifecycle phase", exact=True)
        ).to_have_value("P04")
        expect(
            page.get_by_role("combobox", name="Reasoning effort", exact=True)
        ).to_have_value("medium")
        expect(page.locator(".filter-count")).to_contain_text(f"{medium} of")
        page.get_by_role("button", name="Reset filters").click()

        row = METRICS["timeline"][0]
        page.get_by_label("Task ID search").fill(row["task_id"])
        page.get_by_role("combobox", name="Recorded model", exact=True).select_option(
            row["model"]
        )
        page.get_by_role("combobox", name="Reasoning effort", exact=True).select_option(
            row["reasoning_effort"]
        )
        page.get_by_role("combobox", name="Execution mode", exact=True).select_option(
            row["execution_mode"]
        )
        page.get_by_role("combobox", name="Activity type", exact=True).select_option(
            row["activity_type"]
        )
        page.get_by_role("combobox", name="Recorded outcome", exact=True).select_option(
            row["completion_status"]
        )
        page.get_by_label("Inspect a day").select_option(row["date"])
        page.get_by_role("button", name="Filter to this day").click()
        expect(page.get_by_label("From date")).to_have_value(row["date"])
        expect(page.get_by_label("Through date")).to_have_value(row["date"])
        expect(
            page.get_by_role("rowheader", name=row["task_id"], exact=True)
        ).to_be_visible()
        page.get_by_role("button", name="Reset filters").click()
        page.get_by_role("button", name="Next", exact=True).click()
        expect(page.get_by_text("Page 2 of", exact=False)).to_be_visible()
        expect(page.get_by_role("rowheader", name="Monetary cost")).to_be_visible()
        expect(
            page.get_by_role("row", name="Input tokens Unavailable", exact=False)
        ).to_be_visible()

    def test_invalid_or_unavailable_asset_has_a_usable_fallback(self):
        for status, body in (
            (404, "Unavailable"),
            (200, "not JSON"),
            (200, '{"schema_version":1}'),
        ):
            with self.subTest(status=status, body=body):
                context, page = self.new_page()
                fixture_routes(context, HOSTED)
                context.route("**" + ASSET, fixture_response(status, body))
                page.goto(ORIGIN + PAGE)
                expect(page.get_by_role("status")).to_contain_text(
                    "Development analytics are unavailable"
                )
                expect(
                    page.get_by_role("link", name="Back to audit workspace")
                ).to_be_visible()

    def test_local_entry_point_serves_only_the_named_public_files_before_session(self):
        with running_server() as (origin, _):
            self.assertEqual(
                httpx.head(origin + PAGE, trust_env=False).status_code, 200
            )
            self.assertEqual(
                httpx.get(origin + ASSET, trust_env=False).content, ASSET_BYTES
            )
            self.assertEqual(
                httpx.post(
                    origin + ASSET, headers={"Origin": origin}, trust_env=False
                ).status_code,
                403,
            )
            self.assertEqual(
                httpx.get(
                    origin + "/analytics/MODEL_USAGE.csv", trust_env=False
                ).status_code,
                403,
            )
            self.assertEqual(
                httpx.get(origin + "/api/v1/session", trust_env=False).status_code, 403
            )
            context, page = self.new_page()
            context.route(
                "**/*",
                lambda route: (
                    route.continue_()
                    if route.request.url.startswith(origin + "/")
                    else route.abort()
                ),
            )
            page.goto(origin + PAGE)
            self.verify_snapshot(page)
            bars = page.locator(".bar-track > span")
            self.assertTrue(
                any(
                    width > 0
                    for width in bars.evaluate_all(
                        "bars => bars.map(bar => bar.offsetWidth)"
                    )
                )
            )
