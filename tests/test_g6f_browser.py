"""G6 remediation on the hydrated Local Engineering page and real loopback API."""

import tempfile
import unittest
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from test_local_ingress import running_server
from test_local_workflow import GIT, NODE, SPEC, fixture_git
from test_local_workflow_browser import BROWSER

from specguard.git_snapshot import LocalGitRepository
from specguard.local_workflow import LocalWorkflow
from specguard.session import IDLE_SECONDS

SESSION = "/api/v1/session"
WORKFLOW = "/api/v1/workflow"
VIEW = WORKFLOW + "/view"
INITIAL_DIGEST = sha256(SPEC).hexdigest()


def stage(page, commit, content, button):
    page.get_by_label("Pinned Git commit").select_option(commit)
    page.get_by_label("Specification format").select_option("markdown")
    page.get_by_label("Specification file").set_input_files(
        {"name": "spec.md", "mimeType": "text/markdown", "buffer": content}
    )
    page.get_by_role("button", name=button, exact=True).click()


def navigate(page, stage):
    page.get_by_role("link", name=stage, exact=True).click()
    expect(page.get_by_role("heading", level=1)).to_have_text(stage)


@unittest.skipUnless(
    BROWSER and GIT and NODE, "approved browser, Git and Node required"
)
class G6FHydrationTests(unittest.TestCase):
    @contextmanager
    def profile(self):
        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as pw:
            root = Path(scratch).resolve()
            commit = fixture_git(root / "repo")
            workflow = LocalWorkflow(
                root / "audit.db",
                LocalGitRepository(root / "repo", Path(GIT), 15),
                (commit,),
                Path(NODE),
            )
            now = [1000]
            with (
                pw.chromium.launch(
                    executable_path=BROWSER, args=["--disable-background-networking"]
                ) as browser,
                running_server(clock=lambda: now[0], workflow=workflow) as (
                    origin,
                    code,
                ),
            ):
                ctx = browser.new_context(service_workers="block")
                ctx.add_init_script("""(() => {
                    const fetch = window.fetch.bind(window);
                    const delay = window.sgResponse = { next: null, held: null };
                    window.fetch = (url, init) => {
                        if ((init?.method ?? "GET") + " " + url !== delay.next) return fetch(url, init);
                        delay.next = null;
                        return fetch(url, init).then(response => new Promise(release => {
                            delay.held = { response, release };
                            document.documentElement.setAttribute("data-sg-response", "held");
                        }));
                    };
                })();""")
                faults = {}
                external = []

                def intercept(route):
                    url = route.request.url
                    if not url.startswith(origin + "/"):
                        external.append(url)
                        route.abort()
                        return
                    rule = faults.pop(
                        (route.request.method, url.removeprefix(origin)), None
                    )
                    if rule == "abort":
                        route.abort()
                    else:
                        route.continue_()

                ctx.route("**/*", intercept)
                page = ctx.new_page()
                page.goto(origin)
                page.get_by_label("Terminal code").fill(code)
                page.get_by_role("button", name="Start session").click()
                expect(page.get_by_text("Session active.", exact=True)).to_be_visible()
                navigate(page, "Requirements")
                stage(page, commit, SPEC, "Stage baseline")
                expect(page.get_by_text("Baseline staged.", exact=True)).to_be_visible()
                navigate(page, "Capabilities")
                expect(
                    page.get_by_text("Current audit baseline.", exact=True)
                ).to_be_visible()
                yield ctx, page, origin, commit, now, faults
                self.assertEqual(external, [])

    def assert_withheld(self, page):
        expect(page.get_by_text(INITIAL_DIGEST, exact=True)).to_have_count(0)
        expect(page.get_by_text("Current audit baseline.", exact=True)).to_have_count(0)
        expect(page.get_by_role("button", name="Approve invocation")).to_have_count(0)
        expect(page.get_by_role("button", name="Propose revision")).to_have_count(0)

    def hold_refresh(self, page, method, path):
        page.evaluate("key => window.sgResponse.next = key", f"{method} {path}")
        page.get_by_role("button", name="Refresh workspace").click()
        expect(page.locator("html")).to_have_attribute("data-sg-response", "held")
        self.assert_withheld(page)

    def release(self, page):
        status, body = page.evaluate("""async () => {
            const { response, release } = window.sgResponse.held;
            const body = await response.clone().json();
            window.sgResponse.held = null;
            document.documentElement.removeAttribute("data-sg-response");
            release(response);
            await new Promise(resolve => setTimeout(resolve, 0));
            return [response.status, body];
        }""")
        self.assertEqual(status, 200)
        return body

    def test_discovery_transport_failures_clear_cache_and_recover_only_after_recheck(
        self,
    ):
        with self.profile() as (_, page, origin, _, _, faults):
            for path, previous_stage in (
                (SESSION, "Overview"),
                (WORKFLOW, "Requirements"),
            ):
                with self.subTest(path=path):
                    navigate(page, previous_stage)
                    expect(
                        page.locator("header").get_by_text(INITIAL_DIGEST, exact=True)
                    ).to_be_visible()
                    faults[("GET", path)] = "abort"
                    with page.expect_event(
                        "requestfailed",
                        predicate=lambda req, path=path: req.url == origin + path,
                    ):
                        navigate(page, "Capabilities")
                    expect(
                        page.get_by_text("Local service unavailable.", exact=True)
                    ).to_be_visible()
                    self.assert_withheld(page)
                    page.get_by_role("button", name="Refresh workspace").click()
                    expect(
                        page.get_by_text("Current audit baseline.", exact=True)
                    ).to_be_visible()
                    expect(page.get_by_text(INITIAL_DIGEST, exact=True)).to_be_visible()

    def test_late_discovery_cannot_restore_authority_after_expiry_navigation_or_reload(
        self,
    ):
        with self.profile() as (_, page, origin, _, now, _):
            self.hold_refresh(page, "GET", WORKFLOW)
            now[0] += IDLE_SECONDS + 1
            with page.expect_response(
                lambda response: response.url == origin + SESSION
            ) as expired:
                navigate(page, "Traceability")
            self.assertEqual(expired.value.status, 403)
            self.assertEqual(self.release(page), {"available": True})
            self.assert_withheld(page)
            navigate(page, "Capabilities")
            with page.expect_response(
                lambda response: response.url == origin + SESSION
            ) as after_reload:
                page.reload()
            self.assertEqual(after_reload.value.status, 403)
            self.assert_withheld(page)
            navigate(page, "Overview")
            expect(page.get_by_role("button", name="Start session")).to_be_visible()

    def test_capabilities_revalidates_pinned_revision_after_second_tab_approval(self):
        with self.profile() as (ctx, page, origin, commit, _, faults):
            pinned = page.url.split("baseline=")[1]
            self.hold_refresh(page, "POST", VIEW)

            writer = ctx.new_page()
            writer.goto(origin + "#requirements?baseline=" + pinned)
            revised = SPEC.replace(b"Synthetic requirement.", b"Reviewed requirement.")
            stage(writer, commit, revised, "Propose revision")
            expect(
                writer.get_by_text("Revision proposal submitted.", exact=True)
            ).to_be_visible()
            approve = writer.get_by_role("button", name="Approve revision")
            form = approve.locator("xpath=ancestor::form")
            form.get_by_label("Change classification").select_option("wording")
            form.get_by_label("Rationale").fill("The acceptance outcome is unchanged.")
            approve.click()
            expect(writer.get_by_text("Workspace updated.", exact=True)).to_be_visible()
            expect(
                writer.locator("header").get_by_text(
                    sha256(revised).hexdigest(), exact=True
                )
            ).to_be_visible()

            navigate(page, "Traceability")
            navigate(page, "Capabilities")
            panel = page.get_by_role("region", name="Isolated runner")
            expect(
                panel.get_by_text("Historical baseline.", exact=True)
            ).to_be_visible()
            self.assertEqual(page.url.split("baseline=")[1], pinned)
            expect(page.get_by_text(commit, exact=True)).to_be_visible()
            expect(page.get_by_text(INITIAL_DIGEST, exact=True)).to_be_visible()
            self.assertEqual(self.release(page)["current"], pinned)
            expect(
                panel.get_by_text("Historical baseline.", exact=True)
            ).to_be_visible()
            expect(
                panel.get_by_text("Current audit baseline.", exact=True)
            ).to_have_count(0)

            faults[("POST", VIEW)] = "abort"
            with page.expect_event(
                "requestfailed", predicate=lambda req: req.url == origin + VIEW
            ):
                page.get_by_role("button", name="Refresh workspace").click()
            expect(
                page.get_by_text("Could not open baseline", exact=False)
            ).to_be_visible()
            self.assert_withheld(page)
            self.assertEqual(page.url.split("baseline=")[1], pinned)
            page.get_by_role("button", name="Refresh workspace").click()
            expect(
                panel.get_by_text("Historical baseline.", exact=True)
            ).to_be_visible()
