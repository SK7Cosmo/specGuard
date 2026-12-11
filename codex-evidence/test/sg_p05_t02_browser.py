"""Independently observe T01 navigation and load states on a disposable listener."""

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from test_local_ingress import running_server
from test_local_workflow import GIT, NODE, fixture_git, fixture_git_command

from specguard.__main__ import load_synthetic_profile
from specguard.github_insights import GitHubInsights

TARGET = "SG-R039-AC02"
VIEW = "/api/v1/workflow/view"
UNAVAILABLE = "Audit records are unavailable in this profile."


def navigate(page, name):
    page.get_by_role("navigation", name="Workspace views").get_by_role(
        "link", name=name, exact=True
    ).click()


def hold_view(page, action):
    pending = []
    page.route("**" + VIEW, lambda route: pending.append(route), times=1)
    with page.expect_request(lambda request: request.url.endswith(VIEW)):
        action()
    expect(page.locator(".workspace-status [role=status]")).to_have_text(
        "Loading workspace…"
    )
    assert len(pending) == 1
    return pending[0]


def resume_view(page, held):
    with page.expect_response(lambda response: response.url.endswith(VIEW)) as result:
        held.continue_()
    return result.value.status


def target_position(target):
    expect(target).to_be_visible()
    return target.evaluate(
        """target => {
            const box = target.getBoundingClientRect();
            const active = document.activeElement;
            const record = target.closest('article.subrecord, details.subrecord');
            return {
                top: Math.round(box.top), bottom: Math.round(box.bottom),
                viewport: [innerWidth, innerHeight], scroll: Math.round(scrollY),
                visible_in_viewport: box.bottom > 0 && box.top < innerHeight,
                focused_in_record: record.contains(active), active_tag: active.tagName
            };
        }"""
    )


def inspect(page, origin, code, commit, catalog, output):
    page.goto(origin)
    page.get_by_label("Terminal code").fill(code)
    page.get_by_role("button", name="Start session").click()
    expect(page.get_by_text("No pinned baseline yet.", exact=False)).to_be_visible()
    navigate(page, "Verdicts")
    expect(page.get_by_text("Stage a synthetic baseline", exact=False)).to_be_visible()
    expect(page.get_by_text(UNAVAILABLE, exact=True)).to_have_count(0)

    navigate(page, "Requirements")
    page.get_by_label("Pinned Git commit").select_option(commit)
    page.get_by_label("Specification format").select_option("yaml-v1")
    page.get_by_label("Specification file").set_input_files(
        {"name": "catalog.yaml", "mimeType": "application/yaml", "buffer": catalog}
    )
    page.get_by_role("button", name="Stage baseline").click()
    expect(page.get_by_text("Baseline staged.", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="Requirement DNA")).to_be_visible()

    held = hold_view(page, lambda: navigate(page, "Verdicts"))
    unavailable = page.get_by_text(UNAVAILABLE, exact=True)
    expect(unavailable).to_be_visible()
    status = page.locator(".workspace-status [role=status]")
    expect(status).to_have_text("Loading workspace…")
    badge = page.locator(".page-header .badge")
    expect(badge).to_have_text("audit unavailable")
    page.screenshot(path=output / "SG-P05-T02-loading.png", animations="disabled")
    assert resume_view(page, held) == 200
    expect(page.get_by_role("heading", name="Criterion verdicts")).to_be_visible()
    expect(unavailable).to_have_count(0)
    expect(badge).to_have_text("staged baseline")

    verdict_summary = page.locator("details.subrecord > summary").filter(
        has=page.get_by_text(TARGET, exact=True)
    )
    verdict_summary.click()
    verdict_summary.focus()
    page.keyboard.press("Tab")
    verdict_link = verdict_summary.locator("..").get_by_role("link", name=TARGET)
    expect(verdict_link).to_be_focused()
    href = verdict_link.get_attribute("href")
    assert re.fullmatch(r"#requirements/" + TARGET + r"\?baseline=[0-9a-f]{64}", href)
    page.keyboard.press("Enter")
    expect(page).to_have_url(origin + "/" + href)
    target = page.get_by_role("heading", name=TARGET, exact=True)
    desktop = target_position(target)
    assert not desktop["visible_in_viewport"] and not desktop["focused_in_record"]
    page.screenshot(path=output / "SG-P05-T02-trace.png", animations="disabled")
    page.go_back()
    expect(verdict_summary).to_be_visible()
    page.go_forward()
    expect(target).to_be_visible()
    page.reload()
    expect(target).to_be_visible()
    expect(page).to_have_url(origin + "/" + href)

    target.locator("../..").get_by_role("link", name=TARGET).click()
    expect(verdict_summary.locator("..")).to_have_attribute("open", "")
    reverse = target_position(verdict_summary)

    page.set_viewport_size({"width": 390, "height": 844})
    navigate(page, "Traceability")
    trace = page.get_by_role("heading", name="Trace links").locator("..")
    trace.get_by_text(TARGET, exact=True).first.click()
    trace.get_by_role("link", name=TARGET, exact=True).click()
    expect(page).to_have_url(origin + "/" + href)
    mobile = target_position(target)
    assert not mobile["visible_in_viewport"] and not mobile["focused_in_record"]

    held = hold_view(page, lambda: navigate(page, "Verdicts"))
    held.abort("failed")
    expect(page.get_by_role("main").get_by_role("alert")).to_contain_text(
        "service is unreachable"
    )
    expect(status).not_to_have_text("Loading workspace…")
    expect(page.get_by_role("heading", name="Criterion verdicts")).to_have_count(0)
    expect(unavailable).to_be_visible()
    page.get_by_role("button", name="Refresh workspace").click()
    expect(page.get_by_role("heading", name="Criterion verdicts")).to_be_visible()

    navigate(page, "GitHub Insights")
    expect(
        page.get_by_text("Live GitHub access is disabled in this profile.")
    ).to_be_visible()

    held = hold_view(page, lambda: navigate(page, "Verdicts"))
    revoke_status = page.evaluate(
        "async () => (await fetch('/api/v1/session', {method:'DELETE'})).status"
    )
    assert revoke_status == 204
    denied = resume_view(page, held)
    assert denied == 403
    expect(status).to_have_text("Session request denied.")
    expect(unavailable).to_be_visible()
    expect(page.locator(".baseline")).to_have_count(0)
    expect(page.get_by_role("heading", name="Criterion verdicts")).to_have_count(0)
    return {
        "navigation": {
            "verdict_to_criterion_keyboard": desktop,
            "criterion_to_verdict_pointer": reverse,
            "trace_to_criterion_mobile": mobile,
            "selected_criterion": TARGET,
            "history_and_reload": "correct selected record and pin retained",
        },
        "states": {
            "authorized_unstaged": "intake prompt, no unavailable message",
            "pending": ["Loading workspace…", "audit unavailable", UNAVAILABLE],
            "authorized_success": "200; criterion verdicts; staged baseline",
            "transport_failure": "intercepted transport failure; no data; failure alert and generic unavailable copy; refresh recovered",
            "revoked": "real 403 after session revocation; denial message and generic unavailable copy; no protected data",
            "github_default": "disabled",
        },
    }


def run(output):
    output.mkdir(parents=True, exist_ok=True)
    catalog = (ROOT / "docs/REQUIREMENTS.yaml").read_bytes()
    with tempfile.TemporaryDirectory() as scratch, sync_playwright() as playwright:
        root = Path(scratch)
        repo = root / "fixture"
        fixture_git(repo)
        with (repo / "service.py").open("a", encoding="utf-8") as source:
            source.write(f"\n# Trace fixture for {TARGET}\n")
        fixture_git_command(repo, "add", "service.py")
        fixture_git_command(
            repo, "commit", "--no-verify", "--no-gpg-sign", "-qm", "trace"
        )
        commit = fixture_git_command(repo, "rev-parse", "HEAD").decode()
        tree = fixture_git_command(repo, "rev-parse", "HEAD^{tree}").decode()
        profile = root / "profile.json"
        profile.write_text(
            json.dumps(
                {
                    "database": str(root / "review.sqlite"),
                    "repository": str(repo),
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
            playwright.chromium.launch(
                executable_path=os.environ["SPECGUARD_WORKSPACE_BROWSER"],
                args=["--disable-background-networking", "--disable-component-update"],
            ) as browser,
        ):
            context = browser.new_context(
                viewport={"width": 1280, "height": 800}, service_workers="block"
            )
            external = []
            errors = []

            def local_only(route):
                if route.request.url.startswith(origin + "/"):
                    route.continue_()
                else:
                    external.append(True)
                    route.abort()

            context.route("**/*", local_only)
            page = context.new_page()
            page.on("pageerror", lambda _: errors.append(True))
            receipt = inspect(page, origin, code, commit, catalog, output)
            assert not external and not errors
            return {
                "chromium": browser.version,
                "fixture_commit": commit,
                "fixture_tree": tree,
                "catalog_sha256": hashlib.sha256(catalog).hexdigest(),
                "external_browser_requests": len(external),
                "page_errors": len(errors),
                **receipt,
            }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output
    result = json.dumps(run(output), indent=2) + "\n"
    (output / "SG-P05-T02-browser.json").write_text(result, encoding="utf-8")
    print(result)
