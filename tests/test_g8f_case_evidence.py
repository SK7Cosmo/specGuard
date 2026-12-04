"""Literal approved-case oracles exercised through the protected product."""

import json
import os
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

import httpx
from test_g8_offline import bootstrap, post
from test_local_workflow import GIT, NODE, encoded, fixture_git, fixture_git_command
from test_local_workflow_browser import _process

TEST_SOURCE = (
    b"def test_omitted():\n    assert 'records' in document\n\n"
    b"def test_unrelated():\n    value = 1\n\n"
    b"def test_present():\n    assert 'value' in document\n\n"
    b"def test_skipped():\n    assert 'skipped' in document\n\n"
    b"def test_missing():\n    assert 'missing' in document\n"
)

# Criterion number, specification outcome, indexed test and line,
# JUnit outcome, approved case status, criterion verdict and reason.
CASES = (
    (
        1,
        "Export includes records.",
        "test_omitted",
        2,
        "failed",
        "failed",
        "failed",
        "assertion-mismatch",
    ),
    (
        2,
        "Export includes owner.",
        "test_unrelated",
        5,
        "passed",
        "no-admissible-result",
        "unresolved",
        "unsupported-assertion",
    ),
    (
        3,
        "Export includes value.",
        "test_present",
        8,
        "passed",
        "passed",
        "verified",
        "assertion-supports-expectation",
    ),
    (
        4,
        "Export includes skipped.",
        "test_skipped",
        11,
        "skipped",
        "skipped",
        "unresolved",
        "test-skipped",
    ),
    (
        5,
        "Export includes missing.",
        "test_missing",
        14,
        None,
        "no-result",
        "unresolved",
        "no-admissible-assertion",
    ),
)


def criterion(number):
    return f"SG-R{number:03d}-AC01"


def specification(rows):
    return "".join(
        f"## SG-R{number:03d}\nSynthetic export obligation.\n"
        f"### {criterion(number)}\n{expected}\n"
        for number, expected, *_ in rows
    ).encode("ascii")


def junit(name, outcome):
    result = {"failed": "<failure/>", "passed": "", "skipped": "<skipped/>"}[outcome]
    return (
        f'<testsuite><testcase classname="test_behavior" name="{name}">'
        f"{result}</testcase></testsuite>"
    ).encode("ascii")


@unittest.skipUnless(GIT and NODE, "trusted installed Git and Node are required")
class ApprovedCaseEvidenceTests(unittest.TestCase):
    def ok(self, client, origin, operation, data, key=None):
        response = post(client, origin, operation, data, key)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def act(self, client, origin, view, operation, arguments, key):
        return self.ok(
            client,
            origin,
            "apply",
            {
                "baseline": view["current"],
                "version": view["version"],
                "operation_name": operation,
                "arguments": arguments | {"rationale": "Reviewed the pinned fixture."},
            },
            key,
        )

    def approve_and_link(self, client, origin, view, target, expected, name):
        view = self.act(
            client,
            origin,
            view,
            "confirm_rule",
            {
                "criterion": target,
                "criterion_revision": 1,
                "kind": "failure",
                "definition": {
                    "condition": "export",
                    "trigger": name,
                    "expected": expected,
                },
            },
            f"rule-{name}",
        )
        (draft,) = [
            row for row in view["drafts"] if row["criterion"]["object_id"] == target
        ]
        self.assertEqual(draft["expected"], expected)
        view = self.act(
            client,
            origin,
            view,
            "case_decision",
            {
                "case_id": draft["revision"]["object_id"],
                "action": "approve",
            },
            f"approve-{name}",
        )
        (case,) = [
            row
            for row in view["audit"]["cases"]
            if row["criterion"]["object_id"] == target
        ]
        (test,) = [row for row in view["artifacts"] if row["name"] == name]
        self.assertEqual(test["span"]["source"]["path"], "test_behavior.py")
        view = self.act(
            client,
            origin,
            view,
            "case_test",
            {
                "case_id": case["case"]["object_id"],
                "test_id": test["id"],
            },
            f"link-{name}",
        )
        return view, case["case"], test["id"]

    def test_approved_cases_join_results_and_verdicts_after_process_restart(self):
        source = specification(CASES)
        digest = sha256(source).hexdigest()
        reports = {
            name: junit(name, outcome)
            for _, _, name, _, outcome, *_ in CASES
            if outcome is not None
        }
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch).resolve()
            repo = root / "repo"
            fixture_git(repo)
            (repo / "test_behavior.py").write_bytes(TEST_SOURCE)
            fixture_git_command(repo, "add", "test_behavior.py")
            fixture_git_command(
                repo,
                "commit",
                "--no-verify",
                "--no-gpg-sign",
                "-qm",
                "synthetic case evidence",
            )
            commit = fixture_git_command(repo, "rev-parse", "HEAD").decode("ascii")
            profile = root / "profile.json"
            profile.write_text(
                json.dumps(
                    {
                        "database": str(root / "audit.db"),
                        "repository": str(repo),
                        "git": GIT,
                        "node": NODE,
                        "commits": [commit],
                        "report_origins": {
                            sha256(body).hexdigest(): {
                                "commit": commit,
                                "specification_digest": digest,
                                "acquisition_reference": name,
                            }
                            for name, body in reports.items()
                        },
                    }
                ),
                encoding="utf-8",
            )
            revisions = {}
            with (
                _process(profile) as (origin, code),
                httpx.Client(base_url=origin, trust_env=False) as client,
            ):
                self.assertEqual(bootstrap(client, origin, code).status_code, 204)
                view = self.ok(
                    client,
                    origin,
                    "stage",
                    {
                        "baseline": None,
                        "version": 0,
                        "format": "markdown",
                        "revision": commit,
                        "content": encoded(source),
                    },
                    "stage-cases",
                )
                baseline = view["current"]
                for number, expected, name, line, outcome, *_ in CASES:
                    target = criterion(number)
                    view, revision, test = self.approve_and_link(
                        client, origin, view, target, expected, name
                    )
                    revisions[target] = revision
                    if outcome is None:
                        continue
                    view = self.ok(
                        client,
                        origin,
                        "report",
                        {
                            "baseline": baseline,
                            "version": view["version"],
                            "source": name,
                            "content": encoded(reports[name]),
                        },
                        f"report-{name}",
                    )
                    (report,) = [
                        row for row in view["audit"]["reports"] if row["source"] == name
                    ]
                    (result,) = report["results"]
                    view = self.act(
                        client,
                        origin,
                        view,
                        "review_assertion",
                        {
                            "report_id": report["id"],
                            "result_id": result["id"],
                            "criterion_id": target,
                            "test_id": test,
                            "case_id": revision["object_id"],
                            "line": line,
                            "observed": outcome if outcome != "skipped" else None,
                            "observation": "Recorded the synthetic report and examined the pinned source.",
                            "relevance": "relevant",
                        },
                        f"observe-{name}",
                    )
                before = self.ok(client, origin, "export", {"baseline": baseline})[
                    "export"
                ]

            with (
                _process(profile) as (origin, code),
                httpx.Client(base_url=origin, trust_env=False) as client,
            ):
                self.assertEqual(bootstrap(client, origin, code).status_code, 204)
                view = self.ok(client, origin, "view", {"baseline": baseline})
                result = self.ok(client, origin, "export", {"baseline": baseline})
                self.assertEqual(result["export"], before)
                audit = json.loads(result["export"])
                self.assertEqual(view["audit"], audit)

        self.assertEqual(audit["baseline"]["commit"], commit)
        self.assertEqual(audit["baseline"]["specification_digest"], digest)
        cases = {row["criterion"]["object_id"]: row for row in audit["cases"]}
        verdicts = {row["criterion"]["object_id"]: row for row in audit["criteria"]}
        self.assertEqual(set(cases), set(revisions))
        self.assertEqual(
            len({row["object_id"] for row in revisions.values()}), len(CASES)
        )
        observations = {}
        for (
            number,
            expected,
            name,
            line,
            outcome,
            case_status,
            verdict,
            reason,
        ) in CASES:
            target = criterion(number)
            case = cases[target]
            self.assertEqual(case["case"], revisions[target])
            self.assertEqual(case["case"]["baseline_id"], baseline)
            self.assertEqual(
                (case["expected"], case["status"]), (expected, case_status)
            )
            self.assertTrue(case["reviewer"].startswith("operator-"))
            (link,) = case["test_links"]
            self.assertEqual((link["case"], link["test"]["name"]), (case["case"], name))
            self.assertEqual(link["reviewer"], case["reviewer"])
            actual = verdicts[target]
            self.assertEqual(actual["verdict"], verdict)
            self.assertIn(reason, actual["reason_codes"])
            self.assertEqual(
                bool(actual["evidence_ids"]), case_status in ("passed", "failed")
            )
            observed = {
                "case_revision": case["case"],
                "approved_expected": expected,
                "case_status": case_status,
                "verdict": verdict,
                "reason": reason,
                "reviewer": case["reviewer"],
                "indexed_test": name,
                "reviewed_line": line,
            }
            if outcome is not None:
                (report,) = [row for row in audit["reports"] if row["source"] == name]
                (result,) = report["results"]
                (assessment,) = [
                    row
                    for row in audit["assessments"]
                    if row["id"] in case["review_ids"]
                ]
                self.assertEqual(assessment["review"]["case"], case["case"])
                self.assertEqual(assessment["review"]["reviewer"], case["reviewer"])
                self.assertEqual(assessment["review"]["report_id"], report["id"])
                self.assertEqual(assessment["review"]["result_id"], result["id"])
                self.assertEqual(report["origin_status"], "matched")
                self.assertEqual(report["origin"]["commit"], commit)
                self.assertEqual(report["origin"]["specification_digest"], digest)
                self.assertEqual(report["receiving_baseline"]["id"], baseline)
                self.assertEqual(result["outcome"], outcome)
                observed.update(
                    report_id=report["id"],
                    result_id=result["id"],
                    report_outcome=outcome,
                    artifact_digest=report["artifact_digest"],
                    acquisition_reference=name,
                    report_sha256=sha256(reports[name]).hexdigest(),
                )
            else:
                self.assertEqual(case["review_ids"], [])
            observations[target] = observed
        receipt = os.environ.get("SPECGUARD_G8F_CASE_RECEIPT")
        if receipt:
            Path(receipt).write_text(
                json.dumps(
                    {
                        "candidate_case_ids": ["SG-R029-AC01", "SG-R029-AC02"],
                        "fixture_commit": commit,
                        "specification_sha256": digest,
                        "test_source_sha256": sha256(TEST_SOURCE).hexdigest(),
                        "baseline": baseline,
                        "reopened_export_sha256": sha256(
                            before.encode("ascii")
                        ).hexdigest(),
                        "cases": observations,
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )
