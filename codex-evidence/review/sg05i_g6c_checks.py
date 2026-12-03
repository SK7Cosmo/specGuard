"""Independent G6C closure oracles using the existing synthetic workflow fixture."""
import asyncio
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from playwright.sync_api import expect
import test_g6f_browser as fixtures
from test_g6f_browser import SESSION, VIEW, WORKFLOW, INITIAL_DIGEST
import test_local_workflow as fixture
from test_local_workflow_browser import BROWSER
from specguard.app import create_app

@unittest.skipUnless(BROWSER, "review browser required")
class ClosurePage(unittest.TestCase):
    def panel(self, page):
        return page.get_by_role("region", name="Isolated runner")

    def test_http_denial_overrides_held_session_success(self):
        h = fixtures.G6FHydrationTests()
        with h.profile() as (context, page, origin, _, _, _):
            baseline = parse_qs(urlsplit(page.url).fragment.split("?", 1)[1])["baseline"][0]
            requests = []
            page.on("request", lambda request: requests.append((request.method, request.url)))
            h.hold_refresh(page, "GET", SESSION)
            other = context.request
            self.assertEqual(other.delete(origin + SESSION, headers={"origin": origin}).status, 204)
            page.evaluate("window.location.hash = '#evidence?baseline=' + " + repr(baseline))
            expect(page.get_by_role("heading", level=1)).to_have_text("Evidence Vault")
            expect(page.get_by_role("button", name="Refresh workspace")).to_be_enabled()
            self.assertEqual(h.release(page), {"session": "active"})
            expect(page.get_by_text(INITIAL_DIGEST, exact=True)).to_have_count(0)
            expect(page.get_by_role("button", name="Import report")).to_have_count(0)
            self.assertNotIn(("POST", origin + VIEW), requests)
            page.goto(origin + "#capabilities?baseline=" + baseline)
            expect(page.get_by_role("button", name="Refresh workspace")).to_be_enabled()
            h.assert_withheld(page)

    def test_history_restoration_revalidates_and_recovers(self):
        h = fixtures.G6FHydrationTests()
        with h.profile() as (_, page, origin, _, _, faults):
            location = page.url
            panel = self.panel(page)
            faults[("GET", WORKFLOW)] = "abort"
            with page.expect_event("requestfailed", predicate=lambda r: r.url == origin + WORKFLOW):
                page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))")
            h.assert_withheld(page)
            expect(page.get_by_text("Local service unavailable.", exact=True)).to_be_visible()
            self.assertEqual(page.url, location)
            with page.expect_response(lambda r: r.url == origin + VIEW) as view:
                page.get_by_role("button", name="Refresh workspace").click()
            self.assertEqual(view.value.status, 200)
            expect(panel.get_by_text("Current audit baseline.", exact=True)).to_be_visible()
            for name in ("Approve invocation", "Run tests", "Cancel run", "Recover runner"):
                expect(panel.get_by_role("button", name=name, exact=True)).to_be_disabled()
            self.assertEqual(page.url, location)


PATHS = (
    "/api/v1/runner-approvals", "/api/v1/runs",
    "/api/v1/runs/cancel", "/api/v1/runs/recovery",
)
NAMES = ("approve_runner", "run", "cancel_run", "recover_run")


class ClosureAdmission(fixture.LocalWorkflowHarness):
    async def test_alternate_paths_and_all_retries_preserve_product_evidence(self):
        workflow = self.workflow()
        codes = []
        app = create_app(self.addr, codes.append, workflow=workflow)
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[0])
            staged = (await self.send(client, "stage", self.stage(), "baseline")).json()
            baseline = staged["current"]
            stored = await self.send(client, "report", {
                "baseline": baseline, "version": staged["version"],
                "source": "control.xml", "content": fixture.encoded(fixture.REPORT),
            }, "existing-report")
            self.assertEqual(stored.status_code, 200)
            self.assertEqual(len(stored.json()["audit"]["reports"]), 1)
            key = {"baseline": baseline}
            original = (await self.send(client, "export", key)).content
            def contents():
                return {
                    file.name: file.read_bytes()
                    for file in self.database.parent.glob(self.database.name + "*")
                }

            before = contents()
            admissions = []
            read_count = 0

            async def checked_body():
                nonlocal read_count
                read_count += 1
                yield b"{}"

            async def apply(name, same_key):
                reply = await self.send(client, "apply", {
                    **key, "version": stored.json()["version"],
                    "operation_name": name, "arguments": {},
                }, "review-" + same_key)
                self.assertEqual((reply.status_code, reply.json()["code"]), (422, "invalid-request"))
                admissions.append(name)

            with (
                patch.object(workflow, "_connect", wraps=workflow._connect) as connect,
                patch.object(workflow, "_restore", wraps=workflow._restore) as restore,
            ):
                for name in NAMES:
                    for _ in range(2):
                        await apply(name, name)
                await asyncio.gather(*(apply(name, "same") for name in NAMES * 2))
                for route in PATHS:
                    response = await client.post(route, content=checked_body(), headers={
                        "origin": self.addr.origin, "content-length": "2",
                    })
                    self.assertEqual((response.status_code, response.json()), (403, {"error": "access_denied"}))
                connect.assert_not_called()
                restore.assert_not_called()
            self.assertEqual(len(admissions), 16)
            self.assertEqual(read_count, 0)
            self.assertEqual(contents(), before)
            self.assertEqual((await self.send(client, "export", key)).content, original)


if __name__ == "__main__":
    unittest.main()
