"""Exercise the reviewed handoff boundary against changed candidate data."""

import csv
import json
import runpy
import tempfile
import unittest
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from g8f_frozen_inputs import frozen_g8_checkout

CONTRACT = "SG-05I-G8F-handoff-contract.json"
RESULTS = "SG-05I-G8-case-results.csv"


class ObservationIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.implement = (
            cls.enterClassContext(frozen_g8_checkout()) / "codex-evidence/implement"
        )

    @contextmanager
    def handoff(self):
        verify = runpy.run_path(str(self.implement / "sg05i_g8_verify.py"))[
            "verify_manifest"
        ]
        files = [
            CONTRACT,
            RESULTS,
            "SG-05I-G7-fixture-manifest.csv",
            "SG-05I-G8-fixture-oracles.json",
            "SG-05I-G8F-approved-case-observation.json",
            "SG-05I-G8F-browser-observation.json",
        ]
        with tempfile.TemporaryDirectory() as scratch:
            copy = Path(scratch)
            for name in files:
                (copy / name).write_bytes((self.implement / name).read_bytes())
            with patch.dict(
                verify.__globals__, IMPLEMENT=copy, REVIEW_CONTRACT=copy / CONTRACT
            ):
                yield copy, verify

    def update_claim(self, copy, case, replacement):
        path = copy / RESULTS
        with path.open(encoding="utf-8", newline="") as source:
            rows = list(csv.DictReader(source))
        next(row for row in rows if row["id"] == case)["actual_or_remaining"] = (
            replacement
        )
        with path.open("w", encoding="utf-8", newline="") as target:
            writer = csv.DictWriter(target, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
        return sha256(
            json.dumps(rows, sort_keys=True, separators=(",", ":")).encode("ascii")
        ).hexdigest()

    def test_rejects_changed_claims_with_unchanged_dispositions_and_replays(self):
        for case, claim in (
            ("MVP-01", "Protected Chrome export verified the omitted-field criterion."),
            (
                "MVP-04",
                "The foreign passing result promoted the criterion to verified.",
            ),
            ("MVP-05", "All three reviewed assertions passed."),
            (
                "SG-R029-AC02",
                "The unrelated result verified the owner-field criterion.",
            ),
            (
                "SG-R003-AC01",
                "Invalid UTF-8 was accepted and replaced the current baseline.",
            ),
            ("SG-R005-AC01", "No remaining observation is required."),
            ("MVP-03", "A real guest was launched and verified."),
        ):
            with self.subTest(case=case), self.handoff() as (copy, verify):
                self.update_claim(copy, case, claim)
                with self.assertRaisesRegex(
                    AssertionError, "differs from the reviewed matrix"
                ):
                    verify()

    def test_self_declared_receipt_and_contract_cannot_authorize_forged_observation(
        self,
    ):
        with self.handoff() as (copy, verify):
            path = copy / CONTRACT
            contract = json.loads(path.read_bytes())
            update = contract["evidence_updates"]["SG-R029-AC02"]
            receipt = copy / update["receipt"]
            changed = json.loads(receipt.read_bytes())
            changed["cases"]["SG-R002-AC01"]["verdict"] = "verified"
            receipt.write_bytes(json.dumps(changed).encode("ascii"))
            for item in contract["evidence_updates"].values():
                if item.get("receipt") == receipt.name:
                    item["receipt_sha256"] = sha256(receipt.read_bytes()).hexdigest()
            path.write_bytes(json.dumps(contract).encode("ascii"))
            self.update_claim(
                copy, "SG-R029-AC02", "The unrelated assertion verified the criterion."
            )
            with self.assertRaisesRegex(
                AssertionError, "independently reviewed contract"
            ):
                verify()

    def test_reviewed_rewording_still_requires_original_evidence(self):
        with self.handoff() as (copy, verify):
            verify()
            reviewed_digest = self.update_claim(
                copy,
                "SG-R029-AC02",
                "After restart the approved omitted-field case remained failed. "
                "The approved unrelated case remained unresolved with unsupported-assertion.",
            )
            with self.assertRaisesRegex(
                AssertionError, "differs from the reviewed matrix"
            ):
                verify()
            # Simulate a maintainer adopting the separately reviewed wording in
            # the verifier trust root. No candidate input can set this value.
            with patch.dict(
                verify.__globals__, REVIEWED_RESULTS_SHA256=reviewed_digest
            ):
                verify()
                (copy / "SG-05I-G8F-approved-case-observation.json").unlink()
                with self.assertRaises(AssertionError):
                    verify()
