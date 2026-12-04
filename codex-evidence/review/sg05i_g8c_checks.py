"""Independent checks for the synthetic G8 closure profile."""

import csv
import json
import os
import runpy
import sys
import tempfile
import unittest
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

import httpx
import test_g8f_dispatch
from test_g8_offline import bootstrap, post, state
from test_local_ingress import running_server

from specguard.local_workflow import BODY_LIMITS, WORKFLOW_PATH, immediate
from specguard.session import Session

IMPLEMENT = ROOT / "codex-evidence/implement"
RESULTS = "SG-05I-G8-case-results.csv"
ORACLES = "SG-05I-G8-fixture-oracles.json"


class AdmissionChecks(unittest.TestCase):
    def setUp(self):
        fixture = test_g8f_dispatch.DispatchAdmissionTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.fixture = fixture

    def test_unauthenticated_route_inventory_and_dispatch_limit(self):
        fixture = self.fixture
        workflow = fixture.workflow
        self.assertEqual(
            set(BODY_LIMITS),
            {
                "view",
                "source",
                "export",
                "stage",
                "apply",
                "report",
                "ai-dispatch",
            },
        )
        with (
            running_server(workflow=workflow) as (origin, code),
            httpx.Client(base_url=origin, trust_env=False) as authorized,
            httpx.Client(base_url=origin, trust_env=False) as anonymous,
            patch.object(workflow, "_request", wraps=workflow._request) as parsed,
            patch.object(workflow, "_connect", wraps=workflow._connect) as opened,
            patch("specguard.local_workflow.immediate", wraps=immediate) as writer,
        ):
            self.assertEqual(bootstrap(authorized, origin, code).status_code, 204)
            for operation in BODY_LIMITS:
                with self.subTest(operation=operation):
                    url = f"{WORKFLOW_PATH}/{operation}"
                    headers = {"origin": origin, "idempotency-key": "inventory"}
                    denial = anonymous.post(url, json={}, headers=headers)
                    self.assertEqual(
                        (denial.status_code, denial.json()),
                        (403, {"error": "access_denied"}),
                    )
            refusal = authorized.post(
                f"{WORKFLOW_PATH}/ai-dispatch",
                content=b" " * (BODY_LIMITS["ai-dispatch"] + 1),
                headers={
                    "origin": origin,
                    "idempotency-key": "oversized",
                    "content-type": "application/json",
                },
            )
            self.assertEqual(refusal.status_code, 413)
            self.assertEqual(refusal.json()["code"], "body-limit")
            parsed.assert_not_called()
            opened.assert_not_called()
            writer.assert_not_called()
            fixture.provider.assert_not_called()

    def test_revoked_authority_at_validation_checkpoint(self):
        fixture = self.fixture
        workflow = fixture.workflow
        captured = []
        principal = Session.authenticated_principal

        def capture(session, proof):
            captured.append(session)
            return principal(session, proof)

        request = workflow._request

        def revoke_after_validation(*args):
            data = request(*args)
            captured[-1].clear()
            return data

        with (
            running_server(workflow=workflow) as (origin, code),
            httpx.Client(base_url=origin, trust_env=False) as client,
            patch.object(Session, "authenticated_principal", capture),
        ):
            self.assertEqual(bootstrap(client, origin, code).status_code, 204)
            approved = fixture.approved(client, origin)
            before = state(workflow.database)
            with (
                patch.object(workflow, "_request", side_effect=revoke_after_validation),
                patch.object(workflow, "_connect", wraps=workflow._connect) as opened,
                patch("specguard.local_workflow.immediate", wraps=immediate) as writer,
            ):
                result = post(client, origin, "ai-dispatch", approved, "g8c-revocation")
                self.assertEqual(
                    (result.status_code, result.json()),
                    (
                        403,
                        {
                            "code": "access_denied",
                            "message": "Local session required.",
                        },
                    ),
                )
                opened.assert_not_called()
                writer.assert_not_called()
                fixture.provider.assert_not_called()
            self.assertEqual(state(workflow.database), before)


@contextmanager
def handoff():
    verify = runpy.run_path(str(IMPLEMENT / "sg05i_g8_verify.py"))["verify_manifest"]
    files = (
        RESULTS,
        ORACLES,
        "SG-05I-G7-fixture-manifest.csv",
        "SG-05I-G8F-approved-case-observation.json",
        "SG-05I-G8F-browser-observation.json",
    )
    with tempfile.TemporaryDirectory() as scratch:
        copy = Path(scratch)
        for name in files:
            (copy / name).write_bytes((IMPLEMENT / name).read_bytes())
        with patch.dict(verify.__globals__, IMPLEMENT=copy):
            yield copy, verify


class HandoffChecks(unittest.TestCase):
    def test_fixture_identity_and_id_membership(self):
        mutations = ("criterion missing", "criterion duplicate", "fixture commit")
        for mutation in mutations:
            with self.subTest(mutation=mutation), handoff() as (copy, verify):
                if mutation == "fixture commit":
                    fixture = copy / "SG-05I-G8F-browser-observation.json"
                    receipt = json.loads(fixture.read_bytes())
                    receipt["baseline"]["commit"] = "0" * 40
                    fixture.write_text(json.dumps(receipt), encoding="utf-8")
                else:
                    matrix = copy / RESULTS
                    with matrix.open(encoding="utf-8", newline="") as stream:
                        rows = list(csv.DictReader(stream))
                    if mutation == "criterion missing":
                        rows.pop(0)
                    else:
                        rows[0]["id"] = rows[1]["id"]
                    with matrix.open("w", encoding="utf-8", newline="") as stream:
                        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                        writer.writeheader()
                        writer.writerows(rows)
                with self.assertRaises(AssertionError):
                    verify()
        with handoff() as (_, verify):
            verify()

    def test_scenario_actual_claim_matches_reviewed_outcome(self):
        with handoff() as (copy, verify):
            matrix = copy / RESULTS
            with matrix.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            mvp = next(row for row in rows if row["id"] == "MVP-01")
            mvp["actual_or_remaining"] = (
                "Protected Chrome export verified the omitted-field criterion."
            )
            with matrix.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaises(
                AssertionError, msg="Contradictory scenario claim accepted"
            ):
                verify()


class ReceiptChecks(unittest.TestCase):
    def test_fresh_browser_receipt_against_original_manual_actions(self):
        receipt = json.loads(
            Path(os.environ["SPECGUARD_G8F_BROWSER_RECEIPT"]).read_bytes()
        )
        baseline = receipt["baseline"]
        source = (
            b"## SG-R001\nSynthetic export obligation.\n"
            b"### SG-R001-AC01\nRespond quickly.\n"
            b"## SG-R002\nSynthetic export obligation.\n"
            b"### SG-R002-AC01\nRetain records and notify the reviewer.\n"
            b"## SG-R003\nSynthetic export obligation.\n"
            b"### SG-R003-AC01\nAccept at most 100 records.\n"
        )
        self.assertEqual(sha256(source).hexdigest(), baseline["specification_digest"])
        self.assertEqual(
            [
                (c["criterion"]["object_id"], c["reason"], c["rationale"])
                for c in receipt["clarifications"]
            ],
            [
                ("SG-R001-AC01", "vague", "No maximum response time is defined."),
                (
                    "SG-R002-AC01",
                    "compound",
                    "Retention and notification need separate checks.",
                ),
            ],
        )
        self.assertIsNone(receipt["numeric_clarification"])
        spans = {}
        for link in receipt["links"]:
            self.assertEqual(
                (link["target"]["object_id"], link["origin"], link["state"]),
                ("SG-R003", "manual", "confirmed"),
            )
            span = link["artifact"]["span"]
            self.assertEqual(span["source"]["commit"], baseline["commit"])
            self.assertEqual(span["source"]["tree"], baseline["tree"])
            spans[span["source"]["path"]] = (
                span["start_byte"],
                span["end_byte"],
                span["line"],
            )
        self.assertEqual(
            spans, {"service.py": (53, 102, 3), "test_example.py": (0, 50, 1)}
        )
        approved = receipt["approved_case"]
        self.assertEqual(
            (
                approved["case"]["baseline_id"],
                approved["case"]["revision"],
                approved["expected"],
            ),
            (baseline["id"], 3, "Accept exactly 100 records."),
        )
        self.assertEqual(
            receipt["untouched_draft"], {"expected": "Reject input.", "records": 101}
        )
        reviewers = {
            row["reviewer"] for row in receipt["clarifications"] + receipt["links"]
        }
        self.assertEqual(reviewers, {approved["reviewer"]})
        self.assertRegex(approved["reviewer"], r"^operator-[0-9a-f]{32}$")

    def test_fresh_approved_case_receipt_against_original_actions(self):
        receipt = json.loads(
            Path(os.environ["SPECGUARD_G8F_CASE_RECEIPT"]).read_bytes()
        )
        expected = {
            "SG-R001-AC01": (
                "test_omitted",
                2,
                "failed",
                "failed",
                "assertion-mismatch",
            ),
            "SG-R002-AC01": (
                "test_unrelated",
                5,
                "passed",
                "unresolved",
                "unsupported-assertion",
            ),
            "SG-R003-AC01": (
                "test_present",
                8,
                "passed",
                "verified",
                "assertion-supports-expectation",
            ),
            "SG-R004-AC01": (
                "test_skipped",
                11,
                "skipped",
                "unresolved",
                "test-skipped",
            ),
            "SG-R005-AC01": (
                "test_missing",
                14,
                None,
                "unresolved",
                "no-admissible-assertion",
            ),
        }
        self.assertEqual(set(receipt["cases"]), set(expected))
        reviewers, identifiers = set(), set()
        for criterion, observation in receipt["cases"].items():
            with self.subTest(criterion=criterion):
                test, line, outcome, verdict, reason = expected[criterion]
                self.assertEqual(
                    (
                        observation["indexed_test"],
                        observation["reviewed_line"],
                        observation.get("report_outcome"),
                        observation["verdict"],
                        observation["reason"],
                    ),
                    (test, line, outcome, verdict, reason),
                )
                revision = observation["case_revision"]
                self.assertEqual(
                    (revision["baseline_id"], revision["revision"]),
                    (receipt["baseline"], 2),
                )
                identifiers.add(revision["object_id"])
                reviewers.add(observation["reviewer"])
                if outcome is not None:
                    node = {
                        "failed": "<failure/>",
                        "passed": "",
                        "skipped": "<skipped/>",
                    }[outcome]
                    report = (
                        f'<testsuite><testcase classname="test_behavior" name="{test}">'
                        f"{node}</testcase></testsuite>"
                    ).encode()
                    self.assertEqual(
                        observation["report_sha256"], sha256(report).hexdigest()
                    )
                    self.assertEqual(observation["acquisition_reference"], test)
                else:
                    self.assertNotIn("report_id", observation)
        self.assertEqual(len(identifiers), 5)
        (reviewer,) = reviewers
        self.assertRegex(reviewer, r"^operator-[0-9a-f]{32}$")


if __name__ == "__main__":
    unittest.main(module=__name__)
