"""Record bounded Local Engineering UX observations with a synthetic Git pin."""

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from test_local_ingress import running_server
from test_local_workflow import GIT, NODE, fixture_git

from specguard.__main__ import load_synthetic_profile
from specguard.github_insights import GitHubInsights


def run(output: Path):
    output.mkdir(parents=True, exist_ok=True)
    fixture = (ROOT / "docs/REQUIREMENTS.yaml").read_bytes()
    external = []
    errors = []
    browser_executable = os.environ["SPECGUARD_WORKSPACE_BROWSER"]
    with tempfile.TemporaryDirectory() as scratch, sync_playwright() as pw:
        root = Path(scratch).resolve()
        commit = fixture_git(root / "repo")
        profile = root / "profile.json"
        profile.write_text(
            json.dumps(
                {
                    "database": str(root / "scratch.db"),
                    "repository": str(root / "repo"),
                    "git": GIT,
                    "node": NODE,
                    "commits": [commit],
                }
            ),
            encoding="utf-8",
        )
        with (
            running_server(
                workflow=load_synthetic_profile(profile),
                github_insights=GitHubInsights("SK7Cosmo/SpecGuard"),
            ) as (origin, code),
            pw.chromium.launch(
                executable_path=browser_executable,
                args=["--disable-background-networking"],
            ) as browser,
        ):
            context = browser.new_context(
                viewport={"width": 1280, "height": 800}, service_workers="block"
            )

            def same_origin(route):
                if route.request.url.startswith(origin + "/"):
                    route.continue_()
                else:
                    external.append(urlsplit(route.request.url).hostname)
                    route.abort()

            context.route("**/*", same_origin)
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(error.name))
            page.goto(origin)
            page.keyboard.press("Tab")
            expect(page.get_by_role("link", name="Skip to workspace content")).to_be_focused()
            page.keyboard.press("Enter")
            expect(page.get_by_role("main")).to_be_focused()
            page.get_by_label("Terminal code").fill(code)
            page.get_by_role("button", name="Start session").click()
            expect(page.get_by_text("No pinned baseline yet.", exact=False)).to_be_visible()
            page.get_by_role("link", name="Open specification intake").click()
            page.get_by_label("Pinned Git commit").select_option(commit)
            page.get_by_label("Specification format").select_option("yaml-v1")
            page.get_by_label("Specification file").set_input_files(
                {"name": "catalog.yaml", "mimeType": "application/yaml", "buffer": fixture}
            )
            page.get_by_role("button", name="Stage baseline").click()
            expect(page.get_by_text("Baseline staged.", exact=True)).to_be_visible()
            dna = page.get_by_role("heading", name="Requirement DNA").locator("..")
            expect(dna.locator("details.record")).to_have_count(54)

            held = []
            view_route = "**/api/v1/workflow/view"
            context.route(view_route, lambda route: held.append(route), times=1)
            with page.expect_request(lambda req: req.url.endswith("/api/v1/workflow/view")):
                page.get_by_role("link", name="Verdicts", exact=True).click()
            loading = page.get_by_text("Loading workspace…", exact=True)
            expect(loading).to_be_visible()
            during_loading = page.get_by_text(
                "Audit records are unavailable in this profile.", exact=True
            ).is_visible()
            page.screenshot(path=output / "SG-P05-T01-loading.png")
            assert len(held) == 1
            held.pop().continue_()
            expect(page.get_by_role("heading", name="Criterion verdicts")).to_be_visible()

            target_id = "SG-R039-AC02"
            verdict = page.locator("details.subrecord").filter(
                has=page.locator("summary code").get_by_text(target_id, exact=True)
            )
            verdict.locator("summary").click()
            verdict.get_by_role("link", name=target_id, exact=True).click()
            expect(page.get_by_role("heading", name="Requirement DNA")).to_be_visible()
            target = page.get_by_role("heading", name=target_id, exact=True)
            expect(target).to_be_visible()
            position = target.evaluate(
                "(element) => ({top: Math.round(element.getBoundingClientRect().top), "
                "height: innerHeight, scroll: Math.round(scrollY), focused: "
                "element === document.activeElement || element.contains(document.activeElement)})"
            )
            page.screenshot(path=output / "SG-P05-T01-trace-link.png")
            page.go_back()
            expect(page.get_by_role("heading", name="Criterion verdicts")).to_be_visible()
            page.go_forward()
            expect(target).to_be_visible()
            page.reload()
            expect(target).to_be_visible()

            page.get_by_role("link", name="GitHub Insights", exact=True).click()
            expect(
                page.get_by_text("Live GitHub access is disabled in this profile.", exact=True)
            ).to_be_visible()
            assert not external and not errors
            return {
                "browser": browser.version,
                "fixture_commit": commit,
                "catalog_sha256": hashlib.sha256(fixture).hexdigest(),
                "requirements_visible": 54,
                "keyboard_skip_link": "focused main",
                "unavailable_message_during_authorized_loading": during_loading,
                "trace_link_target": target_id,
                "trace_link_target_position_css_pixels": position,
                "target_in_initial_viewport": 0 <= position["top"] < position["height"],
                "trace_link_back_forward_reload": "target retained",
                "default_github": "disabled",
                "external_browser_requests": len(external),
                "page_errors": len(errors),
            }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    receipt = run(arguments.output)
    (arguments.output / "SG-P05-T01-browser.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(receipt, indent=2))
