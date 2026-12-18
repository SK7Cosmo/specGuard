"""Disposable replay of the approved audit and bounded public SpecGuard metadata."""
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time

from playwright.sync_api import expect, sync_playwright
from specguard.__main__ import load_synthetic_profile
from specguard.github_insights import GITHUB_INSIGHTS_PATH, GitHubInsights
from test_local_ingress import running_server

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT / "codex-evidence/implement"))
from sg05i_g10_github_proof import ProofTransport, direct_transport, REPOSITORY


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if sys.argv[1:] == ["--replay-observed-snapshot"]:
        return replay_observed_snapshot()
    assert sys.argv[1:] == ["--authorized-live-proof"]
    prior = ROOT / "build/sg-sub-09a/capture"
    original = prior / "audit.db"
    original_hash = digest(original)
    db = OUT / "audit-copy.db"
    with sqlite3.connect(original.as_uri() + "?mode=ro", uri=True) as source, sqlite3.connect(db) as dest:
        source.backup(dest)
    profile = json.loads((prior / "profile.json").read_bytes())
    profile["database"] = str(db)
    profile_path = OUT / "profile.json"
    profile_path.write_text(json.dumps(profile), encoding="utf-8")
    evidence = {"repository": REPOSITORY, "loan_commit": profile["commits"][0], "original_audit_sha256": original_hash}
    transport = ProofTransport(direct_transport)
    transport.batch_limit = 1
    with sync_playwright() as pw, pw.chromium.launch(
        executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe",
        args=["--disable-background-networking", "--disable-component-update"],
    ) as browser:
        for live in (False, True):
            service = GitHubInsights(REPOSITORY, transport=transport if live else None)
            with running_server(workflow=load_synthetic_profile(profile_path), github_insights=service) as (origin, code):
                with browser.new_context(service_workers="block", viewport={"width": 1440, "height": 810}, device_scale_factor=4/3) as context:
                    context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
                    page = context.new_page()
                    page.goto(origin)
                    page.get_by_label("Terminal code").fill(code)
                    page.get_by_role("button", name="Start session").click()
                    expect(page.get_by_role("link", name="Requirements", exact=True)).to_be_visible()
                    def view():
                        response = context.request.post(origin + "/api/v1/workflow/view", headers={"Origin": origin}, data={"baseline": None})
                        assert response.ok
                        return response.json()
                    before = view()
                    assert before["audit"] is not None
                    with page.expect_response(lambda response: response.url.endswith(GITHUB_INSIGHTS_PATH)) as first:
                        page.get_by_role("link", name="GitHub Insights", exact=True).click()
                    result = first.value.json()
                    if not live:
                        assert result["reason"] == "live-disabled" and result["snapshot"] is None
                        expect(page.get_by_text("Live GitHub access is disabled in this profile.")).to_be_visible()
                        page.screenshot(path=OUT / "github-gated-reproduced.png", animations="disabled")
                        evidence["offline"] = result
                    else:
                        evidence["initial"] = result
                        evidence["transport_calls"] = transport.attempts
                        (OUT / "github-receipt.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
                        assert result["state"] == "ready", result["reason"]
                        assert result["snapshot"]["repository"]["name"] == REPOSITORY
                        assert len(transport.attempts) == 5 and not transport.denials
                        expect(page.get_by_role("heading", name=REPOSITORY)).to_be_visible()
                        expect(page.get_by_text("GitHub metadata loaded.")).to_be_visible()
                        for title in ("Recent commits", "Recent pull requests", "Recent workflow runs", "Languages by bytes"):
                            expect(page.get_by_role("heading", name=title)).to_be_visible()
                        page.screenshot(path=OUT / "github-live.png", animations="disabled")
                        cached = context.request.get(origin + GITHUB_INSIGHTS_PATH).json()
                        assert cached == result and len(transport.attempts) == 5
                        time.sleep(5.1)
                        transport.batch_limit = 2
                        refresh = page.get_by_role("button", name="Refresh GitHub metadata")
                        with page.expect_response(lambda response: response.url.endswith(GITHUB_INSIGHTS_PATH) and response.request.method == "POST") as updated:
                            refresh.click()
                        refreshed = updated.value.json()
                        evidence["refreshed"] = refreshed
                        assert refreshed["state"] == "ready" and len(transport.attempts) == 10 and not transport.denials
                        expect(page.get_by_text("GitHub metadata loaded.")).to_be_visible()
                        page.screenshot(path=OUT / "github-refreshed.png", animations="disabled")
                        evidence["cache_identical"] = True
                        evidence["refresh_fetched_at_changed"] = result["fetched_at"] != refreshed["fetched_at"]
                        assert evidence["refresh_fetched_at_changed"]
                    assert view() == before
    assert digest(original) == original_hash
    evidence.update(audit_unchanged=True, transport_denials=transport.denials, browser=browser.version)
    (OUT / "github-receipt.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print("GitHub metadata proof passed", flush=True)


def replay_observed_snapshot():
    """Capture the lower portion of the exact previously observed response offline."""
    recorded = json.loads((OUT / "github-receipt.json").read_bytes())["refreshed"]
    assert recorded["state"] == "ready"

    class ObservedSnapshot:
        async def read(self, *, refresh=False):
            assert not refresh
            return recorded

    with running_server(workflow=load_synthetic_profile(OUT / "profile.json"), github_insights=ObservedSnapshot()) as (origin, code), sync_playwright() as pw, pw.chromium.launch(
        executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe",
        args=["--disable-background-networking", "--disable-component-update"],
    ) as browser:
        with browser.new_context(service_workers="block", viewport={"width": 1440, "height": 810}, device_scale_factor=4/3) as context:
            context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
            page = context.new_page()
            page.goto(origin)
            page.get_by_label("Terminal code").fill(code)
            page.get_by_role("button", name="Start session").click()
            with page.expect_response(lambda response: response.url.endswith(GITHUB_INSIGHTS_PATH)) as fetched:
                page.get_by_role("link", name="GitHub Insights", exact=True).click()
            assert fetched.value.json() == recorded
            expect(page.get_by_role("heading", name="Recent workflow runs")).to_be_visible()
            page.get_by_role("heading", name="Recent workflow runs").evaluate("node => scrollBy(0, node.getBoundingClientRect().top - 90)")
            expect(page.get_by_role("heading", name="Languages by bytes")).to_be_in_viewport()
            page.screenshot(path=OUT / "github-activity-observed.png", animations="disabled")


if __name__ == "__main__":
    main()
