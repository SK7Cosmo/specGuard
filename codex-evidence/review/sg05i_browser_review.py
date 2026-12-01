"""Independent SG-05I observations. Run from the repository root with Chrome 158.

Only the reviewed fixture transport, synthetic snapshot and loopback shell are used.
"""

import hashlib
import json
import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]

from test_local_ingress import running_server
from test_workspace import COMMIT, FIELD, NEXT_COMMIT, workspace
from test_workspace_browser import CONTROLLED, ORIGIN, fixture_routes

AUDIT = "independent-review"
EXPECTED = "The exported audit contains evidence_ids."
FIRST = (
    "## SG-R018\r\nInspect literal <b>markup</b>.\r\n"
    f"### {FIELD}\r\n{EXPECTED}\r\n"
).encode()
SECOND = FIRST.replace(EXPECTED.encode(), b"Inspect the successor format.")
DEST = Path(__file__).resolve().parent


def stage(page, commit, content):
    page.get_by_label("Pinned Git commit").select_option(commit)
    page.get_by_label("Specification format").select_option("markdown")
    page.get_by_label("Specification file").set_input_files(
        {"name": "review.md", "mimeType": "text/markdown", "buffer": content}
    )
    page.get_by_role("button", name="Stage baseline").click()
    expect(page.get_by_role("status")).to_have_text("Baseline staged.")
    expect(page.locator(".baseline")).to_contain_text(hashlib.sha256(content).hexdigest())


def current(work):
    view = work.view()
    return view["current"], view["version"]


def check_session(browser):
    with running_server() as (origin, code):
        ctx = browser.new_context(service_workers="block")
        external = []

        def restrict(route):
            if route.request.url.startswith(origin + "/"):
                route.continue_()
            else:
                external.append(route.request.resource_type)
                route.abort()

        ctx.route("**/*", restrict)
        page = ctx.new_page()
        page.goto(origin)
        page.get_by_label("Terminal code").fill(code)
        page.get_by_role("button", name="Start session").click()
        expect(page.get_by_text("Session active.", exact=True)).to_be_visible()
        assert not page.evaluate("document.cookie.includes('sg_session_')")
        assert code not in page.url
        assert page.evaluate("!localStorage.length && !sessionStorage.length")
        page.reload()
        page.get_by_role("button", name="End session").click()
        expect(page.get_by_text("Session ended.", exact=True)).to_be_visible()
        assert ctx.request.get(origin + "/api/v1/session").status == 403 and not external
        ctx.close()
        print("Legacy functional oracle on installed Chrome passed")


def check_workspace(browser):
    work = workspace(audit=AUDIT)
    ctx = browser.new_context(service_workers="block", accept_downloads=True)
    page = ctx.new_page()
    faults = []
    page.on("pageerror", lambda error: faults.append(str(error)))
    requests = fixture_routes(ctx, CONTROLLED, workbench=work, fail_first=True)
    nav = page.get_by_role("navigation")
    page.goto(ORIGIN + "/#requirements/" + FIELD)
    expect(page.get_by_role("main").get_by_role("alert")).to_contain_text("unreachable")
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="Skip to workspace content")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.get_by_role("main")).to_be_focused()
    waiting = []
    ctx.route("**/__sg_test__/operation", lambda route: waiting.append(route), times=1)
    page.get_by_role("button", name="Refresh workspace").click()
    expect(page.get_by_role("status")).to_have_text("Loading workspace…")
    expect(page.get_by_role("button", name="Refresh workspace")).to_be_disabled()
    waiting.pop().fulfill(json=work.view())
    expect(page.get_by_text("No accepted specification is available.")).to_be_visible()
    stage(page, COMMIT, FIRST)
    old, _ = current(work)
    expect(page.get_by_text("Inspect literal <b>markup</b>.")).to_be_visible()
    criterion = work.view()["requirements"][0]["criteria"][0]
    loc = criterion["location"]
    assert criterion["source"].encode() == FIRST[loc["start_byte"]:loc["end_byte"]]
    review = page.locator("details").filter(has=page.get_by_text("Record a clarification", exact=True)).last
    review.locator("summary").first.click()
    review.get_by_label("Clarification reason").select_option("vague")
    review.get_by_label("Reviewer").fill("First revision reader")
    review.get_by_label("Rationale").fill("I inspected only the first revision.")
    stage(page, NEXT_COMMIT, SECOND)
    expect(page.get_by_text("Inspect the successor format.", exact=True)).to_be_visible()
    retained = review.get_by_label("Rationale").input_value()
    print("Unsubmitted A rationale after staging B:", repr(retained))
    if retained:
        review.get_by_role("button", name="Save clarification").click()
        expect(page.get_by_role("status")).to_have_text("Workspace updated.")
        print("Clarification recorded against B:", work.view()["audit"]["criteria"][0]["clarification"]["rationale"])
        assert work.view(old)["audit"]["criteria"][0]["clarification"] is None
        page.evaluate("window.scrollTo(0, 0)")
        page.screenshot(path=DEST / "SG-05I-review-clarification.png", full_page=True)

    # Revisit a Requirements history entry made while the first revision was open.
    nav.get_by_role("link", name="History & export").click()
    page.get_by_role("button", name="Reopen baseline").first.click()
    expect(page.locator(".baseline")).to_contain_text(COMMIT)
    nav.get_by_role("link", name="Requirements", exact=True).click()
    print("Historical intake stage button enabled:", page.get_by_role("button", name="Stage baseline").is_enabled())
    nav.get_by_role("link", name="History & export").click()
    page.get_by_role("button", name="Reopen baseline").last.click()
    expect(page.locator(".baseline")).to_contain_text(NEXT_COMMIT)
    page.go_back()
    expect(page.get_by_role("heading", level=1)).to_have_text("Requirements")
    print("Revision after Back to historical Requirements:", page.locator(".baseline dd").first.inner_text())

    # An ordinary long, clean accepted criterion can exceed the metadata projection limit.
    long_source = FIRST.replace(EXPECTED.encode(), b"Inspect this field. " * 225)
    stage(page, COMMIT, long_source)
    req = work.view()["requirements"][0]
    crit = req["criteria"][0]
    print("Clean long criterion:", len(long_source), "bytes; expected/source available:",
          bool(crit["expected"]), bool(crit["source"]), "requirement source available:", "source" in req)
    layouts = {}
    for width in (1440, 768, 320):
        page.set_viewport_size({"width": width, "height": 900})
        for section in ("Requirements", "Traceability", "Evidence Vault", "Capabilities"):
            nav.get_by_role("link", name=section, exact=True).click()
            expect(page.get_by_role("heading", level=1)).to_have_text(section)
            layouts[width, section] = page.evaluate("document.documentElement.scrollWidth - innerWidth")
    print("Horizontal overflow in pixels:", layouts)
    nav.get_by_role("link", name="Requirements", exact=True).click()
    if not page.get_by_text("Expectation withheld", exact=True).is_visible():
        page.locator("summary").filter(has_text="SG-R018").first.click()
    page.evaluate("window.scrollTo(0, 0)")
    page.screenshot(path=DEST / "SG-05I-review-mobile.png", full_page=True)
    nav.get_by_role("link", name="History & export").click()
    page.get_by_role("button", name="Reopen baseline").first.click()
    expect(page.get_by_text("This baseline is open for inspection and export.", exact=False)).to_be_visible()
    nav.get_by_role("link", name="Requirements", exact=True).click()
    if page.get_by_role("button", name="Stage baseline").is_enabled():
        previous, _ = current(work)
        stage(page, COMMIT, FIRST)
        print("From historical intake, active pointer changed:", previous != current(work)[0])
    assert not faults and all(not path.startswith("/api/") for _, path in requests)
    ctx.close()


def check_evidence(browser):
    work = workspace(audit=AUDIT)
    work.stage(0, COMMIT, "markdown", FIRST)
    baseline, version = current(work)
    report = b'<testsuite><testcase classname="tests.test_export" name="test_export"/></testsuite>'
    work.apply("import_report", baseline, version, {"key": "independent", "source": "review.xml", "content": report})
    data = work.view()
    assert data["audit"]["criteria"][0]["verdict"] == "unresolved"
    artifact = next(item for item in data["artifacts"] if item["name"] == "test_export")
    doc = data["audit"]["reports"][0]
    ctx = browser.new_context(service_workers="block", accept_downloads=True)
    page = ctx.new_page()
    fixture_routes(ctx, CONTROLLED, workbench=work)
    page.goto(ORIGIN + "/#verdicts/" + FIELD)
    summary = page.locator("summary").filter(has_text=FIELD)
    expect(summary).to_contain_text("unresolved")
    work.apply("review_assertion", baseline, data["version"], {
        "report_id": doc["id"], "result_id": doc["results"][0]["id"], "criterion_id": FIELD,
        "test_id": artifact["id"], "line": 4, "observed": "passed", "observation": "Field is present",
        "relevance": "relevant", "reviewer": "Second reviewer", "rationale": "Read pinned assertion",
    })
    displayed = summary.inner_text()
    page.get_by_role("navigation").get_by_role("link", name="History & export").click()
    with page.expect_download() as download:
        page.get_by_role("button", name="Download audit JSON").click()
    raw = download.value.path().read_bytes()
    assert raw == work.export(baseline)
    exported = json.loads(raw)["criteria"][0]
    print("Before export:", repr(displayed), "download:", exported["verdict"])
    page.go_back()
    expect(summary).to_be_visible()
    print("After export and Back:", repr(summary.inner_text()))
    page.get_by_role("button", name="Refresh workspace").click()
    expect(summary).to_contain_text(exported["verdict"])
    ctx.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ["SPECGUARD_WORKSPACE_BROWSER"],
            args=["--disable-background-networking", "--disable-component-update"],
        )
        try:
            print("Chrome", browser.version)
            check_workspace(browser)
            check_evidence(browser)
            check_session(browser)
        finally:
            browser.close()
