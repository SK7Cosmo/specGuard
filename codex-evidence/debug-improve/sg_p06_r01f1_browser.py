"""Replay the reverse response order and prior-grant denial on a disposable listener."""

import argparse
import asyncio
import json
import sys
from functools import partial
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect
from sg_p06_r01r1_browser import (
    CRITERION,
    controlled_reads,
    create_revision,
    deliver,
    deny_session,
    fixture,
    is_view,
    no_audit,
    observe_removed_content,
    pin,
    route_to,
    sign_in,
    stage,
    status,
    wait_for_pin,
)

from specguard.session import Session

DENIED = "Session request denied."


class RenewableFixtureSession(Session):
    """Issue a fresh one-time code on the listener loop for the reauthorization check."""

    def begin(self):
        self.loop = asyncio.get_running_loop()
        return super().begin()

    def reissue(self):
        async def begin():
            return self.begin()

        return asyncio.run_coroutine_threadsafe(begin(), self.loop).result(timeout=5)


def hold_selections(page, historical, anchor, current, hold):
    route_to(page, f"#verdicts/{CRITERION}?baseline={anchor}")
    wait_for_pin(page, anchor)
    older = hold(lambda: route_to(page, f"#verdicts/{CRITERION}?baseline={historical}"))
    later = hold(lambda: route_to(page, f"#verdicts/{CRITERION}?baseline={current}"))
    return older, later


def denial_then_success(page, historical, anchor, current, hold):
    older, later = hold_selections(page, historical, anchor, current, hold)
    cached = later.fetch(max_redirects=0)
    assert cached.status == 200
    deny_session(page)
    assert deliver(page, older) == 403
    denial_displayed = status(page).inner_text() == DENIED
    no_audit(page)
    observe_removed_content(page)
    assert deliver(page, later, cached) == 200
    restored = page.evaluate("""() => {
        window.sgAuditObserver.disconnect();
        return window.sgAuditRendered;
    }""")
    return {
        "superseded_same_grant_403_displayed_denial_before_200": denial_displayed,
        "buffered_newer_200_did_not_render_audit": not restored,
        "denial_persisted_after_buffered_200": status(page).inner_text() == DENIED,
    }


def prior_grant_denial(page, historical, anchor, current, hold, *, reissue):
    route_to(page, f"#verdicts/{CRITERION}?baseline={anchor}")
    wait_for_pin(page, anchor)
    older = hold(lambda: route_to(page, f"#verdicts/{CRITERION}?baseline={historical}"))
    deny_session(page)
    denied = older.fetch(max_redirects=0)
    assert denied.status == 403
    fixture.navigate(page, "Overview")
    expect(page.get_by_role("status").filter(has_text=DENIED)).to_have_text(DENIED)
    no_audit(page)

    sign_in(page, reissue())
    route_to(page, f"#verdicts/{CRITERION}?baseline={current}")
    wait_for_pin(page, current)
    assert deliver(page, older, denied) == 403
    wait_for_pin(page, current)
    expect(status(page)).not_to_have_text(DENIED)
    with page.expect_response(is_view) as refreshed:
        page.get_by_role("button", name="Refresh workspace").click()
    assert refreshed.value.status == 200
    wait_for_pin(page, current)
    return {"prior_grant_403_preserved_reauthorized_audit_and_refresh": True}


def inspect(page, origin, code, commit, catalog, _output, *, check):
    hold = controlled_reads(page)
    page.goto(origin)
    try:
        sign_in(page, code)
        expect(page.get_by_text("No pinned baseline yet.", exact=False)).to_be_visible()
        fixture.navigate(page, "Requirements")
        stage(page, commit, catalog, "Stage baseline")
        expect(status(page)).to_have_text("Baseline staged.")
        historical = pin(page)
        anchor = create_revision(page, commit, catalog, "the archived selection")
        current = create_revision(page, commit, catalog, "the current selection")
        assert len({historical, anchor, current}) == 3
        return {"ordering": check(page, historical, anchor, current, hold)}
    finally:
        page.context.close()


def run(output, check):
    with patch.object(fixture, "inspect", partial(inspect, check=check)):
        receipt = fixture.run(output.parent)
    del receipt["fixture_commit"]
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    reverse = run(args.output, denial_then_success)
    authority = RenewableFixtureSession()
    with patch("specguard.app.Session", return_value=authority):
        prior = run(args.output, partial(prior_grant_denial, reissue=authority.reissue))
    result = json.dumps(
        {"denial_then_success": reverse, "prior_grant": prior}, indent=2
    )
    args.output.write_text(result + "\n", encoding="utf-8")
    print(result)
    sys.exit(not all(all(receipt["ordering"].values()) for receipt in (reverse, prior)))
