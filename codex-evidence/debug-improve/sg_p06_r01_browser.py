"""Compare the bounded P06 UX on the original synthetic T02 browser fixture."""

import argparse
import json
import re
import sys
from functools import partial
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "test"))
import sg_p05_t02_browser as t02
from test_local_workflow import REPORT

TARGET = t02.TARGET
VIEW = t02.VIEW
UNAVAILABLE = t02.UNAVAILABLE


def screenshot(page, output, name):
    # Hide pinned identities while preserving box dimensions and scroll positions.
    private = page.locator(".baseline, .page-header .eyebrow, .record dl code")
    alert = page.locator(".workspace-status [role=alert]")
    original = alert.text_content() if alert.count() else None
    if original:
        alert.evaluate(
            "(node, text) => node.textContent = text",
            re.sub(r"\b[a-f0-9]{64}\b", "[fixture baseline]", original),
        )
    try:
        page.screenshot(
            path=output / f"{name}.png",
            animations="disabled",
            mask=[private],
            mask_color="#cbd7cc",
        )
    finally:
        if original:
            alert.evaluate("(node, text) => node.textContent = text", original)


def position(target):
    return {
        **t02.target_position(target),
        **target.evaluate("""node => {
            const {top, bottom, left, width, height} = node.getBoundingClientRect();
            const hit = document.elementFromPoint(left + width / 2, top + height / 2);
            return {
                fully_visible_and_unobscured: top >= 0 && bottom <= innerHeight && node.contains(hit),
                exact_focus: node === document.activeElement,
                visible_focus_outline: getComputedStyle(node).outlineStyle !== 'none'
            };
        }"""),
    }


def stage(page, commit, catalog, button):
    page.get_by_label("Pinned Git commit").select_option(commit)
    page.get_by_label("Specification format").select_option("yaml-v1")
    page.get_by_label("Specification file").set_input_files(
        {"name": "catalog.yaml", "mimeType": "application/yaml", "buffer": catalog}
    )
    page.get_by_role("button", name=button).click()


def wait_for_late_response(page, held, response):
    # Deliver a real response already received from the authorized loopback server.
    with page.expect_event(
        "requestfinished", predicate=lambda request: request.url.endswith(VIEW)
    ):
        held.fulfill(response=response)
    page.evaluate(
        """() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"""
    )


def assert_no_stale_render(page):
    assert page.evaluate("""() => {
        window.sgUiObserver.disconnect();
        return !window.sgStaleRender;
    }""")


def watch_for_stale_render(page, forbidden):
    page.evaluate(
        """forbidden => {
            window.sgStaleRender = false;
            window.sgUiObserver = new MutationObserver(() => {
                if (document.querySelector('main').innerText.includes(forbidden)) window.sgStaleRender = true;
            });
            window.sgUiObserver.observe(document.querySelector('main'), {subtree:true, childList:true, characterData:true});
        }""",
        forbidden,
    )


def verify_other_references(page, target, verdict):
    case_id = "SG-R024-AC01"
    t02.navigate(page, "Adversarial cases")
    page.get_by_label("Criterion revision").select_option(f"{case_id}:1")
    page.get_by_label("Rule type").select_option("numeric")
    page.get_by_label("Structured rule definition (JSON)").fill(
        json.dumps(
            {
                "field": "discount",
                "kind": "integer",
                "upper": {"value": 100, "inclusive": True},
                "valid_outcome": "accept",
                "violation_outcome": "reject",
            }
        )
    )
    page.get_by_label("Rationale").fill("Synthetic rule for the criterion link check.")
    page.get_by_role("button", name="Confirm rule and generate drafts").click()
    rule = (
        page.get_by_role("heading", name="Confirmed typed rules")
        .locator("..")
        .locator("details.record")
    )
    rule.locator("summary").click()
    rule.get_by_role("link", name=case_id, exact=True).click()
    case_target = page.get_by_role("heading", name=case_id, exact=True)
    expect(case_target).to_be_focused()
    assert position(case_target)["fully_visible_and_unobscured"]

    t02.navigate(page, "Evidence Vault")
    page.get_by_label("JUnit report").set_input_files(
        {"name": "fixture.xml", "mimeType": "application/xml", "buffer": REPORT}
    )
    page.get_by_role("button", name="Import report").click()
    page.locator("summary").filter(has_text="fixture.xml").click()
    result = page.locator("details.subrecord > summary").filter(
        has_text="test_example · test_field"
    )
    result.click()
    review = result.locator("..")
    review.get_by_label("Indexed test").select_option(
        label="test_field · test_example.py:1"
    )
    review.get_by_label("Assertion line").fill("2")
    review.get_by_label("Criterion", exact=True).select_option(TARGET)
    review.get_by_label("Assertion relevance").select_option("relevant")
    review.get_by_label("Observed assertion outcome").select_option("failed")
    review.get_by_label("Observation").fill(
        "Synthetic failure for the evidence reference check."
    )
    review.get_by_label("Rationale").fill(
        "Reviewed the indexed assertion in the synthetic fixture."
    )
    review.get_by_role("button", name="Record assertion review").click()
    review.get_by_role("link", name=TARGET, exact=True).click()
    expect(target).to_be_focused()
    target.locator("../..").get_by_role("link", name=TARGET, exact=True).click()
    expect(verdict).to_be_focused()
    observation = verdict.locator("..").get_by_role(
        "link", name=re.compile("Excluded observation")
    )
    observation.click()
    expect(page.get_by_role("main").locator("p:focus")).to_contain_text(TARGET)
    expect(
        page.get_by_text(
            "Synthetic failure for the evidence reference check.", exact=False
        )
    ).to_be_in_viewport()
    return "Cases and Evidence references focused their exact record; Verdicts opened its matching observation"


def verify_races(page, origin, current, old, link, summary, target):
    # A newer selection and stage supersede a held historical read.
    held_old = t02.hold_view(
        page, lambda: page.evaluate("hash => location.hash = hash", old)
    )
    old_response = held_old.fetch(max_redirects=0)
    assert old_response.status == 200
    expect(page.locator(".baseline")).to_have_count(0)
    latest_hash = current.replace("#verdicts", "#requirements")
    with page.expect_response(lambda response: response.url.endswith(VIEW)) as latest:
        page.evaluate("hash => location.hash = hash", latest_hash)
    assert latest.value.status == 200
    expect(target).to_be_visible()
    assert page.url == origin + "/" + latest_hash
    old_pin = old.split("baseline=")[1]
    watch_for_stale_render(page, old_pin)
    wait_for_late_response(page, held_old, old_response)
    assert_no_stale_render(page)
    expect(page.locator(".baseline")).not_to_contain_text(old_pin)

    # On an explicit historical reference, defer scrolling and focus until the matching read.
    page.evaluate("hash => location.hash = hash", old)
    expect(page.locator(".baseline")).to_contain_text(old_pin)
    expect(summary).to_be_visible()
    held = t02.hold_view(page, link.click)
    expect(target).to_have_count(0)
    assert t02.resume_view(page, held) == 200
    expect(target).to_be_focused()
    assert position(target)["fully_visible_and_unobscured"]
    expect(page.locator(".baseline")).to_contain_text(old_pin)
    expect(page.get_by_role("button", name="Propose revision")).to_be_disabled()

    # Supersede an explicit focus intent with user focus while its authorized read is held.
    reverse = target.locator("../..").get_by_role("link", name=TARGET)
    held = t02.hold_view(page, reverse.click)
    safe_focus = page.get_by_role("link", name="Overview", exact=True)
    safe_focus.focus()
    assert t02.resume_view(page, held) == 200
    expect(summary).to_be_visible()
    expect(safe_focus).to_be_focused()

    # Revoke after a real authorized 200 is buffered. A second protected read must return 403.
    held = t02.hold_view(page, link.click)
    stale = held.fetch(max_redirects=0)
    assert stale.status == 200
    assert (
        page.evaluate(
            "async () => (await fetch('/api/v1/session', {method:'DELETE'})).status"
        )
        == 204
    )
    # Keep the stage and change only the selected baseline so this is an actual protected 403.
    with page.expect_response(lambda response: response.url.endswith(VIEW)) as denied:
        page.evaluate(
            "hash => location.hash = hash",
            current.replace("#verdicts", "#requirements"),
        )
    assert denied.value.status == 403
    expect(page.get_by_text("Session request denied.", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="Start a local session")).to_be_visible()
    expect(page.get_by_text(UNAVAILABLE, exact=True)).to_have_count(0)
    watch_for_stale_render(page, old_pin)
    wait_for_late_response(page, held, stale)
    assert_no_stale_render(page)
    expect(page.locator(".baseline")).to_have_count(0)
    expect(target).to_have_count(0)
    return {
        "superseded_selection": "older 200 released after newer 200; no stale render",
        "historical_target": "focused after the held read; historical intake disabled",
        "user_focus_during_load": "retained",
        "authorization_loss": "real 403; buffered 200 could not restore the previous grant",
    }


def inspect(page, origin, code, commit, catalog, output, *, verify):
    page.goto(origin)
    page.get_by_label("Terminal code").fill(code)
    page.get_by_role("button", name="Start session").click()
    expect(page.get_by_text("No pinned baseline yet.", exact=False)).to_be_visible()
    t02.navigate(page, "Verdicts")
    expect(page.get_by_text("Stage a synthetic baseline", exact=False)).to_be_visible()
    t02.navigate(page, "Requirements")
    stage(page, commit, catalog, "Stage baseline")
    expect(page.get_by_text("Baseline staged.", exact=True)).to_be_visible()
    old_pin = page.url.split("baseline=")[1]

    unavailable = page.get_by_text(UNAVAILABLE, exact=True)
    status = page.locator(".workspace-status [role=status]")
    badge = page.locator(".page-header .badge")
    verdicts = page.get_by_role("heading", name="Criterion verdicts")
    held = t02.hold_view(page, lambda: t02.navigate(page, "Verdicts"))
    pending = {
        "status": status.inner_text(),
        "profile_unavailable": unavailable.is_visible(),
        "badge": badge.all_text_contents(),
        "verdicts_visible": verdicts.is_visible(),
    }
    screenshot(page, output, "pending")
    assert t02.resume_view(page, held) == 200
    expect(verdicts).to_be_visible()
    expect(badge).to_have_text("staged baseline")
    expect(unavailable).to_have_count(0)
    screenshot(page, output, "success")

    summary = page.locator("details.subrecord > summary").filter(
        has=page.get_by_text(TARGET, exact=True)
    )
    expect(summary).to_contain_text("unresolved")
    parent = summary.locator("..")
    summary.click()
    summary.focus()
    page.keyboard.press("Tab")
    link = parent.get_by_role("link", name=TARGET, exact=True)
    expect(link).to_be_focused()
    href = link.get_attribute("href")
    assert re.fullmatch(r"#requirements/" + TARGET + r"\?baseline=[0-9a-f]{64}", href)
    held = t02.hold_view(page, lambda: page.keyboard.press("Enter"))
    target = page.get_by_role("heading", name=TARGET, exact=True)
    expect(target).to_have_count(0)
    assert t02.resume_view(page, held) == 200
    expect(page).to_have_url(origin + "/" + href)
    desktop = position(target)
    screenshot(page, output, "desktop-keyboard")
    next_in_record = False
    if desktop["exact_focus"]:
        page.keyboard.press("Tab")
        next_in_record = target.evaluate(
            "node => node.closest('article').contains(document.activeElement)"
        )
    page.go_back()
    expect(summary).to_be_visible()
    page.go_forward()
    expect(target).to_be_visible()
    page.reload()
    expect(target).to_be_visible()
    expect(page).to_have_url(origin + "/" + href)
    reverse = target.locator("../..").get_by_role("link", name=TARGET)
    reverse.click()
    expect(parent).to_have_attribute("open", "")
    reverse_position = position(summary)

    page.set_viewport_size({"width": 390, "height": 844})
    page.emulate_media(reduced_motion="reduce")
    t02.navigate(page, "Traceability")
    trace = page.get_by_role("heading", name="Trace links").locator("..")
    trace.get_by_text(TARGET, exact=True).first.click()
    trace.get_by_role("link", name=TARGET, exact=True).click()
    expect(page).to_have_url(origin + "/" + href)
    mobile = position(target)
    screenshot(page, output, "mobile")

    page.set_viewport_size({"width": 1280, "height": 800})
    held = t02.hold_view(page, lambda: t02.navigate(page, "Verdicts"))
    held.abort("failed")
    expect(page.get_by_role("main").get_by_role("alert")).to_contain_text(
        "service is unreachable"
    )
    expect(status).not_to_have_text("Loading workspace…")
    expect(verdicts).to_have_count(0)
    expect(page.locator(".baseline")).to_have_count(0)
    screenshot(page, output, "failure")
    page.get_by_role("button", name="Refresh workspace").click()
    expect(verdicts).to_be_visible()
    expect(page.locator(".baseline")).to_contain_text(old_pin)
    screenshot(page, output, "recovery")
    t02.navigate(page, "GitHub Insights")
    expect(
        page.get_by_text("Live GitHub access is disabled in this profile.")
    ).to_be_visible()

    receipt = {
        "keyboard": desktop,
        "pointer_reverse": reverse_position,
        "mobile_reduced_motion": mobile,
        "tab_continues_within_record": next_in_record,
        "history_and_reload": "exact target and baseline retained",
        "pending": pending,
        "completion": "HTTP 200; verdicts visible; same baseline after retry",
        "failure": "transport alert; data cleared; refresh recovered",
        "github_default": "disabled",
    }
    if not verify:
        return receipt
    failures = []
    if (
        not all(
            item["fully_visible_and_unobscured"]
            and item["exact_focus"]
            and item["visible_focus_outline"]
            for item in (desktop, reverse_position, mobile)
        )
        or not next_in_record
    ):
        failures.append(
            "T01-01: explicit navigation needs visible, exact focus and a usable Tab sequence"
        )
    if (
        pending["profile_unavailable"]
        or pending["badge"]
        or pending["verdicts_visible"]
    ):
        failures.append("T01-02: held authorized read must present loading alone")
    if failures:
        return {**receipt, "failures": failures}

    receipt["other_references"] = verify_other_references(page, target, summary)
    t02.navigate(page, "Requirements")
    changed = catalog.replace(
        b"retains prior evidence and verdicts",
        b"retains all prior evidence and verdicts for the pinned revision",
        1,
    )
    assert changed != catalog
    stage(page, commit, changed, "Propose revision")
    expect(page.get_by_text("Revision proposal submitted.", exact=True)).to_be_visible()
    approve = page.get_by_role("button", name="Approve revision")
    form = approve.locator("xpath=ancestor::form")
    form.get_by_label("Change classification").select_option("semantic")
    form.get_by_label("Rationale").fill("Controlled revision for navigation checks.")
    approve.click()
    expect(status).to_have_text("Workspace updated.")
    current_pin = page.url.split("baseline=")[1]
    assert old_pin != current_pin
    current = f"#verdicts/{TARGET}?baseline={current_pin}"
    old = f"#verdicts/{TARGET}?baseline={old_pin}"
    page.evaluate("hash => location.hash = hash", current)
    expect(summary).to_be_visible()
    page.evaluate("location.hash = '#requirements/SG-R039-AC02?baseline=invalid'")
    expect(
        page.get_by_role("alert").filter(has_text="Invalid baseline selection")
    ).to_be_visible()
    expect(target).to_have_count(0)
    page.evaluate("hash => location.hash = hash", current)
    expect(summary).to_be_visible()
    receipt["invalid_selection"] = "no protected target or pin"
    receipt["controlled_ordering"] = verify_races(
        page, origin, current, old, link, summary, target
    )
    return receipt


def inspect_and_close(page, *args, verify):
    try:
        return inspect(page, *args, verify=verify)
    finally:
        page.context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    with patch.object(t02, "inspect", partial(inspect_and_close, verify=args.verify)):
        receipt = t02.run(args.output)
    del receipt["fixture_commit"]
    del receipt["fixture_tree"]
    result = json.dumps(receipt, indent=2) + "\n"
    (args.output / "browser.json").write_text(result, encoding="utf-8")
    print(result)
    sys.exit(bool(receipt.get("failures")))
