"""Manual review observations on the hydrated protected product."""

import json
import os
import re
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

from test_g6f_browser import navigate
from test_g6f_browser import stage as stage_browser
from test_g8f_case_evidence import specification
from test_local_workflow import GIT, NODE, fixture_git, fixture_git_command
from test_local_workflow_browser import BROWSER, _process

SOURCE = specification(
    (
        (1, "Respond quickly."),
        (2, "Retain records and notify the reviewer."),
        (3, "Accept at most 100 records."),
    )
)
CLARIFICATIONS = (
    ("SG-R001-AC01", "vague", "No maximum response time is defined."),
    ("SG-R002-AC01", "compound", "Retention and notification need separate checks."),
)
REVISED_OUTCOME = "Accept exactly 100 records."


@unittest.skipUnless(
    BROWSER and GIT and NODE, "approved browser, Git and Node required"
)
class ProtectedManualReviewTests(unittest.TestCase):
    def test_clarifications_manual_links_and_draft_choices_reopen(self):
        from playwright.sync_api import expect, sync_playwright

        def changed(page, message="Workspace updated."):
            expect(page.get_by_text(message, exact=True)).to_be_visible()

        def open_audit(origin, code):
            context = browser.new_context(service_workers="block")

            def same_origin(route):
                self.assertTrue(route.request.url.startswith(origin + "/"))
                route.continue_()

            context.route("**/*", same_origin)
            page = context.new_page()
            page.set_default_timeout(8000)
            page.goto(origin)
            page.get_by_label("Terminal code").fill(code)
            page.get_by_role("button", name="Start session").click()
            expect(page.get_by_text("Session active.", exact=True)).to_be_visible()
            return context, page

        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as playwright:
            root = Path(scratch).resolve()
            repo = root / "repo"
            commit = fixture_git(repo)
            profile = root / "profile.json"
            profile.write_text(
                json.dumps(
                    {
                        "database": str(root / "audit.db"),
                        "repository": str(repo),
                        "git": GIT,
                        "node": NODE,
                        "commits": [commit],
                    }
                ),
                encoding="utf-8",
            )
            with playwright.chromium.launch(
                executable_path=BROWSER, args=["--disable-background-networking"]
            ) as browser:
                with _process(profile) as (origin, code):
                    context, page = open_audit(origin, code)
                    navigate(page, "Requirements")
                    stage_browser(page, commit, SOURCE, "Stage baseline")
                    expect(
                        page.get_by_text("Baseline staged.", exact=True)
                    ).to_be_visible()
                    for target, reason, rationale in CLARIFICATIONS:
                        group = page.locator("details.record").filter(
                            has=page.locator("summary code").get_by_text(
                                target.split("-AC")[0], exact=True
                            )
                        )
                        group.locator("summary").first.click()
                        group.get_by_text("Record a clarification", exact=True).click()
                        group.get_by_label("Clarification reason").select_option(reason)
                        save = group.get_by_role("button", name="Save clarification")
                        self.assertFalse(
                            save.evaluate("(button) => button.form.checkValidity()")
                        )
                        save.click()
                        expect(
                            group.get_by_role("button", name="Save clarification")
                        ).to_be_visible()
                        group.get_by_label("Rationale").fill(rationale)
                        save.click()
                        changed(page)
                        expect(page.get_by_text(rationale, exact=False)).to_be_visible()

                    navigate(page, "Traceability")
                    for label in (
                        "example · service.py:3",
                        "test_field · test_example.py:1",
                    ):
                        form = page.locator("details").filter(
                            has=page.get_by_text("Add a manual link", exact=True)
                        )
                        if not form.get_by_role(
                            "button", name="Save confirmed link"
                        ).is_visible():
                            form.get_by_text("Add a manual link", exact=True).click()
                        form.get_by_label("Requirement or criterion").select_option(
                            "SG-R003"
                        )
                        form.get_by_label("Indexed artifact").select_option(label=label)
                        form.get_by_label("Rationale").fill(
                            "Inspected the pinned source location."
                        )
                        save_link = form.get_by_role("button", name="Save confirmed link")
                        save_link.click()
                        expect(save_link).to_be_enabled()
                        changed(page, "Confirmed trace link saved.")

                    navigate(page, "Adversarial cases")
                    page.get_by_label("Criterion revision").select_option(
                        "SG-R003-AC01:1"
                    )
                    page.get_by_label("Rule type").select_option("numeric")
                    page.get_by_label("Structured rule definition (JSON)").fill(
                        json.dumps(
                            {
                                "field": "records",
                                "kind": "integer",
                                "upper": {"value": 100, "inclusive": True},
                                "valid_outcome": "Accept input.",
                                "violation_outcome": "Reject input.",
                            }
                        )
                    )
                    button = page.get_by_role(
                        "button", name="Confirm rule and generate drafts"
                    )
                    rule_form = page.locator("form").filter(has=button)
                    rule_form.get_by_label("Rationale").fill(
                        "Reviewed the inclusive limit."
                    )
                    button.click()
                    changed(page, "Rule confirmed. Generated 3 case drafts.")
                    case_panel = page.locator("section").filter(
                        has=page.get_by_role("heading", name="Case review")
                    )
                    drafts = case_panel.locator("details.record")
                    expect(drafts).to_have_count(3)
                    draft = drafts.filter(
                        has=page.locator(
                            "pre", has_text=re.compile(r'"records"\s*,\s*100\b')
                        )
                    )
                    draft.locator("summary").click()
                    draft.get_by_label("Edited expected outcome").fill(REVISED_OUTCOME)
                    draft.get_by_label("Rationale").fill(
                        "Clarified the declared case outcome."
                    )
                    draft.get_by_role("button", name="Save edit").click()
                    changed(page, "Draft edit saved.")
                    draft.locator("summary").click()
                    expect(
                        draft.get_by_text(REVISED_OUTCOME, exact=False)
                    ).to_be_visible()
                    draft.get_by_label("Rationale").fill(
                        "Approved the saved case revision."
                    )
                    draft.get_by_role("button", name="Approve saved draft").click()
                    changed(page, "Case approved. You can now link a pinned test.")
                    context.close()

                with _process(profile) as (origin, code):
                    context, page = open_audit(origin, code)
                    navigate(page, "Adversarial cases")
                    expect(
                        page.get_by_text(REVISED_OUTCOME, exact=False)
                    ).to_be_visible()
                    draft = page.locator("details.record").filter(
                        has=page.locator(
                            "pre", has_text=re.compile(r'"records"\s*,\s*101\b')
                        )
                    )
                    draft.locator("summary").click()
                    expect(
                        draft.get_by_text(
                            "Declared outcome · Reject input.", exact=True
                        )
                    ).to_be_visible()
                    navigate(page, "History & export")
                    with page.expect_download() as download:
                        page.get_by_role("button", name="Download audit JSON").click()
                    exported = download.value.path().read_bytes()
                    audit = json.loads(exported)
                    context.close()

            self.assertEqual(audit["baseline"]["commit"], commit)
            self.assertEqual(
                audit["baseline"]["specification_digest"], sha256(SOURCE).hexdigest()
            )
            rows = {row["criterion"]["object_id"]: row for row in audit["criteria"]}
            for target, reason, rationale in CLARIFICATIONS:
                row = rows[target]
                self.assertEqual(row["verdict"], "unresolved")
                self.assertIn("clarification-required", row["reason_codes"])
                self.assertEqual(row["clarification"]["reason"], reason)
                self.assertEqual(row["clarification"]["rationale"], rationale)
                self.assertTrue(
                    row["clarification"]["reviewer"].startswith("operator-")
                )
            self.assertIsNone(rows["SG-R003-AC01"]["clarification"])
            (approved,) = audit["cases"]
            self.assertEqual(approved["expected"], REVISED_OUTCOME)
            self.assertTrue(approved["reviewer"].startswith("operator-"))
            expected_spans = {}
            for path, start, end, line in (
                ("service.py", b"@router.get", b"    pass", 3),
                (
                    "test_example.py",
                    b"def test_field",
                    b"    assert 'required' in result",
                    1,
                ),
            ):
                raw = fixture_git_command(repo, "show", f"{commit}:{path}")
                expected_spans[path] = (
                    raw.index(start),
                    raw.index(end) + len(end),
                    line,
                )
            links = {}
            for link in audit["links"]:
                self.assertEqual(
                    (link["target"]["object_id"], link["origin"], link["state"]),
                    ("SG-R003", "manual", "confirmed"),
                )
                self.assertTrue(link["reviewer"].startswith("operator-"))
                span = link["artifact"]["span"]
                links[span["source"]["path"]] = (
                    span["start_byte"],
                    span["end_byte"],
                    span["line"],
                )
            self.assertEqual(links, expected_spans)
            receipt = os.environ.get("SPECGUARD_G8F_BROWSER_RECEIPT")
            if receipt:
                Path(receipt).write_text(
                    json.dumps(
                        {
                            "candidate_case_ids": [
                                "SG-R006-AC01",
                                "SG-R010-AC01",
                                "SG-R027-AC01",
                            ],
                            "baseline": audit["baseline"],
                            "clarifications": [
                                rows[x[0]]["clarification"] for x in CLARIFICATIONS
                            ],
                            "numeric_clarification": rows["SG-R003-AC01"][
                                "clarification"
                            ],
                            "links": audit["links"],
                            "fixture_spans": expected_spans,
                            "approved_case": approved,
                            "untouched_draft": {
                                "records": 101,
                                "expected": "Reject input.",
                            },
                            "export_sha256": sha256(exported).hexdigest(),
                        },
                        indent=2,
                        sort_keys=True,
                    )
                    + "\n",
                    encoding="utf-8",
                    newline="\n",
                )
