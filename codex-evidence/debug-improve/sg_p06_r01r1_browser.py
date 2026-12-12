"""Independent P06 browser checks, using the P05 disposable listener and Git fixture."""

import argparse
import json
import re
import sys
from functools import partial
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "test"))
import sg_p05_t02_browser as fixture

CRITERION = "SG-R039-AC02"
OTHER = "SG-R039-AC01"
VIEW = "/api/v1/workflow/view"
SESSION = "/api/v1/session"
LOADING = "Loading workspace…"


def status(page):
    return page.locator(".workspace-status [role=status]")


def pin(page):
    return re.search(r"baseline=([0-9a-f]{64})$", page.url)[1]


def wait_for_pin(page, selected):
    expect(page.locator(".baseline")).to_contain_text(selected)


def route_to(page, fragment):
    page.evaluate("fragment => { location.hash = fragment; }", fragment)


def is_view(event):
    return event.url.endswith(VIEW)


def controlled_reads(page):
    slots = []

    def intercept(route):
        if slots:
            slots.pop(0).append(route)
        else:
            route.continue_()

    page.route("**" + VIEW, intercept)

    def hold(navigate):
        requests = []
        slots.append(requests)
        with page.expect_request(is_view):
            navigate()
        expect(status(page)).to_have_text(LOADING)
        assert len(requests) == 1
        return requests[0]

    return hold


def render_frame(page):
    page.evaluate(
        "() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))"
    )


def deliver(page, route, response=None):
    with (
        page.expect_event("requestfinished", predicate=is_view),
        page.expect_response(is_view) as result,
    ):
        if response is None:
            route.continue_()
        else:
            route.fulfill(response=response)
    render_frame(page)
    return result.value.status


def no_audit(page):
    expect(page.locator(".baseline, [data-record-target]")).to_have_count(0)
    expect(page.get_by_role("heading", name="Criterion verdicts")).to_have_count(0)


def assert_pending(page):
    expect(page.get_by_text(LOADING, exact=True)).to_have_count(1)
    expect(page.locator(".page-header .badge")).to_have_count(0)
    expect(page.get_by_text("unavailable in this profile", exact=False)).to_have_count(
        0
    )
    expect(page.get_by_role("main").get_by_role("alert")).to_have_count(0)
    expect(page.get_by_role("button", name="Refresh workspace")).to_be_disabled()
    no_audit(page)


def sign_in(page, code):
    fixture.navigate(page, "Overview")
    page.get_by_label("Terminal code").fill(code)
    page.get_by_role("button", name="Start session").click()
    expect(page.get_by_role("button", name="End session")).to_be_enabled()


def stage(page, commit, catalog, action):
    page.get_by_label("Pinned Git commit").select_option(commit)
    page.get_by_label("Specification format").select_option("yaml-v1")
    page.get_by_label("Specification file").set_input_files(
        {"name": "review.yaml", "mimeType": "application/yaml", "buffer": catalog}
    )
    page.get_by_role("button", name=action, exact=True).click()


def target_geometry(target):
    expect(target).to_be_focused()
    result = target.evaluate("""node => {
        const {left, top, right, bottom} = node.getBoundingClientRect();
        const samples = [0.2, 0.5, 0.8].map(ratio =>
            document.elementFromPoint(left + (right-left) * ratio, (top+bottom) / 2));
        return {
            top: Math.round(top), bottom: Math.round(bottom),
            viewport: [innerWidth, innerHeight],
            unobscured: left >= 0 && right <= innerWidth && top >= 0 && bottom <= innerHeight
                && samples.every(element => node.contains(element)),
            outline: getComputedStyle(node).outlineStyle !== 'none',
            tag: node.tagName
        };
    }""")
    assert result["unobscured"] and result["outline"], result
    return result


def verdict(page, criterion=CRITERION):
    return page.locator("details.subrecord > summary").filter(
        has=page.get_by_text(criterion, exact=True)
    )


def requirement(page, criterion=CRITERION):
    return page.get_by_role("heading", name=criterion, exact=True)


def forward_link(page, criterion=CRITERION):
    summary = verdict(page, criterion)
    if summary.locator("..").get_attribute("open") is None:
        summary.click()
    return summary.locator("..").get_by_role("link", name=criterion, exact=True)


def reverse_link(page, criterion=CRITERION):
    return (
        requirement(page, criterion)
        .locator("xpath=ancestor::article")
        .get_by_role("link", name=criterion, exact=True)
    )


def assert_fragment(page, href):
    expect(page).to_have_url(re.compile(re.escape(href) + "$"))


def verify_navigation(page, origin, selected, hold):
    fixture.navigate(page, "Verdicts")
    summary = verdict(page)
    summary.click()
    summary.focus()
    page.keyboard.press("Tab")
    start = forward_link(page)
    expect(start).to_be_focused()
    href = start.get_attribute("href")
    assert href == f"#requirements/{CRITERION}?baseline={selected}"
    held = hold(lambda: page.keyboard.press("Enter"))
    no_audit(page)
    assert deliver(page, held) == 200
    assert_fragment(page, href)
    desktop = target_geometry(requirement(page))
    page.keyboard.press("Tab")
    assert requirement(page).evaluate(
        "node => node.closest('article').contains(document.activeElement)"
    )

    page.go_back()
    expect(summary).to_be_visible()
    wait_for_pin(page, selected)
    page.go_forward()
    expect(requirement(page)).to_be_visible()
    assert_fragment(page, href)
    page.reload()
    expect(requirement(page)).to_be_visible()
    direct = page.context.new_page()
    try:
        direct.goto(origin + "/" + href)
        expect(requirement(direct)).to_be_visible()
        wait_for_pin(direct, selected)
    finally:
        direct.close()

    reverse_link(page).click()
    pointer = target_geometry(summary)
    for criterion in (CRITERION, OTHER, CRITERION):
        forward_link(page, criterion).click()
        target_geometry(requirement(page, criterion))
        assert_fragment(page, f"#requirements/{criterion}?baseline={selected}")
        reverse_link(page, criterion).click()
        target_geometry(verdict(page, criterion))

    page.set_viewport_size({"width": 390, "height": 844})
    page.emulate_media(reduced_motion="reduce")
    fixture.navigate(page, "Traceability")
    trace = page.get_by_role("heading", name="Trace links").locator("..")
    trace.locator("summary").filter(has_text=CRITERION).click()
    trace.get_by_role("link", name=CRITERION, exact=True).click()
    mobile = target_geometry(requirement(page))
    assert_fragment(page, href)

    # An in-place disclosure changes the DOM without issuing a new navigation intent.
    detail = (
        requirement(page)
        .locator("xpath=ancestor::article")
        .get_by_text("Accepted source span", exact=True)
    )
    detail.click()
    expect(detail).to_be_focused()
    page.evaluate("window.scrollBy(0, 120)")
    render_frame(page)
    scroll = page.evaluate("window.scrollY")
    assert scroll > 0
    render_frame(page)
    assert page.evaluate("window.scrollY") == scroll
    expect(detail).to_be_focused()

    # Observe explicit target movement across a same-fragment rehydration.
    page.evaluate(
        """criterion => {
        const calls = {focus: 0, scroll: 0};
        const focus = HTMLElement.prototype.focus;
        const scroll = Element.prototype.scrollIntoView;
        HTMLElement.prototype.focus = function (...args) {
            if (this.dataset.recordTarget === criterion) calls.focus++;
            return focus.apply(this, args);
        };
        Element.prototype.scrollIntoView = function (...args) {
            if (this.dataset.recordTarget === criterion) calls.scroll++;
            return scroll.apply(this, args);
        };
        window.sgEndRecordObservation = () => {
            HTMLElement.prototype.focus = focus;
            Element.prototype.scrollIntoView = scroll;
            return calls;
        };
    }""",
        CRITERION,
    )
    refresh = page.get_by_role("button", name="Refresh workspace")
    held = hold(lambda: refresh.evaluate("button => button.click()"))
    assert deliver(page, held) == 200
    expect(requirement(page)).to_be_visible()
    assert page.evaluate("window.sgEndRecordObservation()") == {"focus": 0, "scroll": 0}

    page.set_viewport_size({"width": 1280, "height": 800})
    held = hold(reverse_link(page).click)
    # Start from a persistent control, then send actual keyboard navigation.
    page.get_by_role("link", name="Overview", exact=True).focus()
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="Requirements", exact=True)).to_be_focused()
    page.evaluate("window.sgUserFocus = document.activeElement")
    assert deliver(page, held) == 200
    expect(summary).to_be_visible()
    assert page.evaluate("document.activeElement === window.sgUserFocus")
    return {
        "desktop": desktop,
        "reverse": pointer,
        "mobile": mobile,
        "keyboard_continuation": True,
        "repeat_same_and_different_targets": True,
        "location_history_reload_and_bookmark": True,
        "disclosure_focus_and_scroll_retained": True,
        "same_fragment_rehydration_did_not_refocus_or_rescroll": True,
        "user_tab_superseded_intent": True,
    }


def compare_unchanged_export(page, selected, action):
    def read_export():
        fixture.navigate(page, "History & export")
        wait_for_pin(page, selected)
        with page.expect_download() as downloaded:
            page.get_by_role("button", name="Download audit JSON").click()
        return json.loads(downloaded.value.path().read_bytes())

    before = read_export()
    action()
    after = read_export()
    assert before["baseline"]["id"] == selected
    assert before == after
    return len(after["criteria"])


def deny_session(page):
    assert (
        page.evaluate(
            """async path => (await fetch(path, {method: 'DELETE'})).status""", SESSION
        )
        == 204
    )


def verify_recovery(page, selected, hold):
    def loads():
        held = hold(lambda: fixture.navigate(page, "Verdicts"))
        assert_pending(page)
        assert deliver(page, held) == 200
        expect(verdict(page)).to_be_visible()
        wait_for_pin(page, selected)

        fixture.navigate(page, "Traceability")
        expect(page.get_by_role("heading", name="Trace links")).to_be_visible()
        held = hold(lambda: fixture.navigate(page, "Verdicts"))
        assert_pending(page)
        held.abort("connectionfailed")
        alert = page.get_by_role("main").get_by_role("alert")
        expect(alert).to_contain_text("service is unreachable")
        expect(status(page)).not_to_have_text(LOADING)
        no_audit(page)
        page.get_by_role("button", name="Refresh workspace").click()
        wait_for_pin(page, selected)

        route_to(page, "#verdicts/SG-R039-AC02?baseline=invalid")
        expect(alert).to_contain_text("Invalid baseline selection")
        no_audit(page)
        route_to(page, f"#verdicts/{CRITERION}?baseline={'f' * 64}")
        expect(alert).to_contain_text("Could not open baseline")
        no_audit(page)
        page.get_by_role("button", name="Open current baseline").click()
        wait_for_pin(page, selected)

        # A transient workflow-discovery failure must remain distinguishable from a disabled profile.
        page.route("**/api/v1/workflow", lambda item: item.fulfill(status=503), times=1)
        page.get_by_role("button", name="Refresh workspace").click()
        expect(status(page)).to_have_text("Local service unavailable.")
        no_audit(page)
        page.get_by_role("button", name="Refresh workspace").click()
        wait_for_pin(page, selected)

    return {
        "pending_200_failure_refresh": True,
        "invalid_and_missing_selection": True,
        "discovery_503_recovery": True,
        "equal_export_criterion_count": compare_unchanged_export(page, selected, loads),
    }


def create_revision(page, commit, catalog, edition):
    fixture.navigate(page, "Requirements")
    changed = catalog.replace(
        b"retains prior evidence and verdicts",
        f"retains prior evidence and verdicts for {edition}".encode(),
        1,
    )
    assert changed != catalog
    stage(page, commit, changed, "Propose revision")
    approve = page.get_by_role("button", name="Approve revision")
    form = approve.locator("xpath=ancestor::form")
    form.get_by_label("Change classification").select_option("semantic")
    form.get_by_label("Rationale").fill("Independent synthetic revision.")
    approve.click()
    expect(status(page)).to_have_text("Workspace updated.")
    return pin(page)


def observe_removed_content(page):
    page.evaluate("""() => {
        const main = document.querySelector('main');
        window.sgAuditRendered = false;
        window.sgAuditObserver = new MutationObserver(() => {
            if (main.querySelector('.baseline, [data-record-target]')) window.sgAuditRendered = true;
        });
        window.sgAuditObserver.observe(main, {subtree: true, childList: true});
    }""")


def no_restoration(page):
    no_audit(page)
    assert page.evaluate("""() => {
        window.sgAuditObserver.disconnect();
        return !window.sgAuditRendered;
    }""")


def verify_ordering(page, historical, anchor, current, hold):
    old = f"#verdicts/{CRITERION}?baseline={historical}"
    new = f"#verdicts/{CRITERION}?baseline={current}"
    initial = f"#verdicts/{CRITERION}?baseline={anchor}"
    route_to(page, initial)
    wait_for_pin(page, anchor)

    older = hold(lambda: route_to(page, old))
    cached = older.fetch(max_redirects=0)
    assert cached.status == 200
    later = hold(lambda: route_to(page, new))
    assert deliver(page, later) == 200
    wait_for_pin(page, current)
    assert deliver(page, older, cached) == 200
    wait_for_pin(page, current)
    assert_fragment(page, new)

    route_to(page, old)
    wait_for_pin(page, historical)
    held = hold(forward_link(page).click)
    no_audit(page)
    assert deliver(page, held) == 200
    target_geometry(requirement(page))
    wait_for_pin(page, historical)
    expect(page.get_by_role("button", name="Propose revision")).to_be_disabled()

    route_to(page, initial)
    wait_for_pin(page, anchor)

    older = hold(lambda: route_to(page, old))
    cached = older.fetch(max_redirects=0)
    assert cached.status == 200
    later = hold(lambda: route_to(page, new))
    deny_session(page)
    assert deliver(page, later) == 403
    expect(status(page)).to_have_text("Session request denied.")
    no_audit(page)
    observe_removed_content(page)
    assert deliver(page, older, cached) == 200
    no_restoration(page)

    return {
        "older_200_after_newer_200_no_stale_pin": True,
        "historical_target_read_only": True,
        "active_403_removes_audit": True,
        "older_200_after_active_403_no_render": True,
    }


def verify_late_denial(page, historical, anchor, current, hold):
    old = f"#verdicts/{CRITERION}?baseline={historical}"
    new = f"#verdicts/{CRITERION}?baseline={current}"
    initial = f"#verdicts/{CRITERION}?baseline={anchor}"
    route_to(page, initial)
    wait_for_pin(page, anchor)
    older = hold(lambda: route_to(page, old))
    later = hold(lambda: route_to(page, new))
    cached = later.fetch(max_redirects=0)
    assert cached.status == 200
    deny_session(page)
    denied = older.fetch(max_redirects=0)
    assert denied.status == 403
    assert deliver(page, later, cached) == 200
    wait_for_pin(page, current)
    assert deliver(page, older, denied) == 403
    late_denial_cleared = not page.locator(".baseline").count()
    ui_denial_displayed = status(page).inner_text() == "Session request denied."
    backend_still_denies = (
        page.evaluate(
            """async path => (await fetch(path, {cache: 'no-store'})).status""", SESSION
        )
        == 403
    )
    assert backend_still_denies
    page.get_by_role("button", name="Refresh workspace").click()
    no_audit(page)
    expect(page.get_by_role("button", name="Refresh workspace")).to_be_enabled()
    return {
        "superseded_same_grant_403_removes_audit": late_denial_cleared,
        "superseded_same_grant_403_displayed_denial": ui_denial_displayed,
        "backend_remained_denied": backend_still_denies,
        "refresh_cleared_remaining_audit": True,
    }


def inspect(page, origin, code, commit, catalog, _output, *, late_denial_only):
    hold = controlled_reads(page)
    page.goto(origin)
    try:
        sign_in(page, code)
        expect(page.get_by_text("No pinned baseline yet.", exact=False)).to_be_visible()
        fixture.navigate(page, "Requirements")
        stage(page, commit, catalog, "Stage baseline")
        expect(status(page)).to_have_text("Baseline staged.")
        original = pin(page)
        result = {}
        if not late_denial_only:
            result["navigation"] = verify_navigation(page, origin, original, hold)
            result["recovery"] = verify_recovery(page, original, hold)
        anchor = create_revision(page, commit, catalog, "the archived selection")
        current = create_revision(page, commit, catalog, "the current selection")
        assert len({original, anchor, current}) == 3
        check = verify_late_denial if late_denial_only else verify_ordering
        result["ordering"] = check(page, original, anchor, current, hold)
        return result
    finally:
        page.context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--late-denial-only", action="store_true")
    args = parser.parse_args()
    with patch.object(fixture, "inspect", partial(inspect, late_denial_only=True)):
        late = fixture.run(args.output.parent)
    receipt = late
    if not args.late_denial_only:
        with patch.object(fixture, "inspect", partial(inspect, late_denial_only=False)):
            receipt = fixture.run(args.output.parent)
        assert late["fixture_tree"] == receipt["fixture_tree"]
        receipt["ordering"].update(late["ordering"])
    del receipt["fixture_commit"]
    result = json.dumps(receipt, indent=2) + "\n"
    args.output.write_text(result, encoding="utf-8")
    print(result)
    sys.exit(not all(receipt["ordering"].values()))
