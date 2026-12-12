"""Independently observe grant and selection ordering with the disposable P05 fixture."""

import argparse
import json
from functools import partial
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect
from sg_p06_r01f1_browser import RenewableFixtureSession
from sg_p06_r01r1_browser import (
    controlled_reads,
    create_revision,
    fixture,
    pin,
    sign_in,
    stage,
)

VIEW = "/api/v1/workflow/view"
SESSION = "/api/v1/session"
AUDIT = ".baseline, [data-record-target]"
DENIED = "Session request denied."
LOADING = "Loading workspace…"


def verdicts(page, selected):
    page.evaluate(
        "hash => { location.hash = hash; }",
        f"#verdicts/SG-R039-AC02?baseline={selected}",
    )


def snapshot(page):
    return page.evaluate(
        """audit => {
            const main = document.querySelector("main");
            return {
                status: main.querySelector(".workspace-status [role=status]")?.textContent ?? "",
                baseline: main.querySelector(".baseline div:nth-child(2) code")?.textContent ?? null,
                audit_nodes: main.querySelectorAll(audit).length,
                profile_unavailable: main.textContent.includes("unavailable in this profile"),
                selected: new URLSearchParams(location.hash.split("?")[1]).get("baseline"),
            };
        }""",
        AUDIT,
    )


def expect_audit(page, selected):
    expect(page.locator(".baseline")).to_contain_text(selected)
    expect(page.get_by_role("heading", name="Criterion verdicts")).to_be_visible()
    state = snapshot(page)
    assert selected == state["baseline"] == state["selected"], state
    assert state["audit_nodes"] > 0 and state["status"] not in (LOADING, DENIED), state
    assert not state["profile_unavailable"], state
    return state


def hold_view(page, selected, hold):
    route = hold(lambda: verdicts(page, selected))
    state = snapshot(page)
    assert state["status"] == LOADING, state
    assert state["selected"] == selected and not state["audit_nodes"], state
    assert not state["profile_unavailable"], state
    request = route.request
    assert request.method == "POST" and request.post_data_json["baseline"] == selected
    return route


def release(page, route, server_response):
    selected = route.request.post_data_json["baseline"]

    def matches(request):
        return (
            request.url.endswith(VIEW)
            and request.post_data_json["baseline"] == selected
        )

    with (
        page.expect_response(lambda response: matches(response.request)) as delivered,
        page.expect_event("requestfinished", predicate=matches),
    ):
        route.fulfill(response=server_response)
    assert delivered.value.status == server_response.status
    page.evaluate(
        "() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
    )
    return delivered.value.status


def session_status(page, method):
    return page.evaluate(
        """async ([path, method]) => (await fetch(path, {method, cache: "no-store"})).status""",
        [SESSION, method],
    )


def denied_state(state):
    return (
        state["status"] == DENIED
        and not state["audit_nodes"]
        and not state["profile_unavailable"]
    )


def same_grant(page, older, current_pin, hold, *, deny_first):
    newer = hold_view(page, current_pin, hold)
    success = newer.fetch(max_redirects=0)
    assert (
        success.status == 200
        and success.json()["audit"]["baseline"]["id"] == current_pin
    )
    assert session_status(page, "DELETE") == 204
    denial = older.fetch(max_redirects=0)
    assert denial.status == 403
    if deny_first:
        first = release(page, older, denial)
        before_success = snapshot(page)
        page.evaluate(
            """selector => {
                window.reviewAuditAppeared = false;
                window.reviewObserver = new MutationObserver(records => {
                    window.reviewAuditAppeared ||= records.some(record =>
                        [...record.addedNodes].some(node => node.nodeType === 1 &&
                            (node.matches(selector) || node.querySelector(selector))));
                });
                window.reviewObserver.observe(document.querySelector("main"), {
                    subtree: true, childList: true,
                });
            }""",
            AUDIT,
        )
        second = release(page, newer, success)
        appeared = page.evaluate("""() => {
            window.reviewObserver.disconnect();
            return window.reviewAuditAppeared;
        }""")
        final = snapshot(page)
        checks = {
            "denial_before_success": denied_state(before_success),
            "no_audit_dom_insertions_after_denial": not appeared,
            "denial_survived_buffered_success": denied_state(final),
        }
        interim = before_success
    else:
        first = release(page, newer, success)
        interim = expect_audit(page, current_pin)
        second = release(page, older, denial)
        final = snapshot(page)
        checks = {"denial_withdrew_visible_audit": denied_state(final)}
    return {
        "delivery_order": [first, second],
        "interim": interim,
        "final": final,
        "checks": checks,
    }


def prior_grant(page, older, current_pin, authority):
    assert session_status(page, "DELETE") == 204
    denial = older.fetch(max_redirects=0)
    assert denial.status == 403
    fixture.navigate(page, "Overview")
    expect(page.get_by_role("status").filter(has_text=DENIED)).to_have_text(DENIED)
    assert not snapshot(page)["audit_nodes"]
    with page.expect_response(
        lambda response: (
            response.url.endswith(SESSION) and response.request.method == "POST"
        )
    ) as exchange:
        sign_in(page, authority.reissue())
    assert exchange.value.ok
    verdicts(page, current_pin)
    before = expect_audit(page, current_pin)
    released = release(page, older, denial)
    after = snapshot(page)
    with page.expect_response(
        lambda response: response.url.endswith(VIEW)
    ) as refreshed:
        page.get_by_role("button", name="Refresh workspace").click()
    assert refreshed.value.status == 200
    assert refreshed.value.json()["audit"]["baseline"]["id"] == current_pin
    expect(page.locator(".workspace-status [role=status]")).to_have_text(
        "Workspace refreshed."
    )
    expect_audit(page, current_pin)
    return {
        "exchange_status": exchange.value.status,
        "delivery_order": [released, refreshed.value.status],
        "before_delayed_denial": before,
        "after_delayed_denial": after,
        "checks": {"prior_denial_preserved_reauthorized_audit": before == after},
    }


def inspect(page, origin, code, commit, catalog, _output, *, scenario, authority):
    hold = controlled_reads(page)
    page.goto(origin)
    try:
        sign_in(page, code)
        fixture.navigate(page, "Requirements")
        stage(page, commit, catalog, "Stage baseline")
        expect(page.locator(".workspace-status [role=status]")).to_have_text(
            "Baseline staged."
        )
        historical = pin(page)
        anchor = create_revision(page, commit, catalog, "the intermediate F2 selection")
        current = create_revision(page, commit, catalog, "the latest F2 selection")
        assert len({historical, anchor, current}) == 3
        verdicts(page, anchor)
        expect_audit(page, anchor)
        session_reads = []

        def record_session_read(request):
            if request.url.endswith(SESSION) and request.method == "GET":
                session_reads.append(True)

        page.on("request", record_session_read)
        older = hold_view(page, historical, hold)
        if scenario == "prior_grant_denial":
            result = prior_grant(page, older, current, authority)
        else:
            result = same_grant(
                page, older, current, hold, deny_first=scenario == "denial_then_success"
            )
            assert not session_reads, "An intervening authority check changed the grant"
            assert session_status(page, "GET") == 403
            result["session_probe_after_observation"] = 403
        return result
    finally:
        page.context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = {}
    for scenario in (
        "success_then_denial",
        "denial_then_success",
        "prior_grant_denial",
    ):
        authority = RenewableFixtureSession()
        with (
            patch("specguard.app.Session", return_value=authority),
            patch.object(
                fixture,
                "inspect",
                partial(inspect, scenario=scenario, authority=authority),
            ),
        ):
            receipt = fixture.run(args.output.parent)
        del receipt["fixture_commit"]
        result[scenario] = receipt
    rendered = json.dumps(result, indent=2) + "\n"
    args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return int(not all(all(receipt["checks"].values()) for receipt in result.values()))


if __name__ == "__main__":
    raise SystemExit(main())
