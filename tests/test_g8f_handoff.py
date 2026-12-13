"""Negative controls for the standalone evidence-handoff verifier."""

import csv
import io
import json
import runpy
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from g8f_frozen_inputs import frozen_g8_checkout

RESULTS = "SG-05I-G8-case-results.csv"
ORACLES = "SG-05I-G8-fixture-oracles.json"


class HandoffVerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.implement = (
            cls.enterClassContext(frozen_g8_checkout()) / "codex-evidence/implement"
        )

    def setUp(self):
        self.verify = runpy.run_path(str(self.implement / "sg05i_g8_verify.py"))[
            "verify_manifest"
        ]
        self.contract = json.loads(
            (self.implement / "SG-05I-G8F-handoff-contract.json").read_bytes()
        )

    @contextmanager
    def handoff(self):
        with tempfile.TemporaryDirectory() as scratch:
            destination = Path(scratch)
            files = {RESULTS, ORACLES, "SG-05I-G7-fixture-manifest.csv"}
            files.update(
                entry["receipt"]
                for entry in self.contract["evidence_updates"].values()
                if "receipt" in entry
            )
            for name in files:
                (destination / name).write_bytes((self.implement / name).read_bytes())
            with patch.dict(self.verify.__globals__, IMPLEMENT=destination):
                yield destination

    def test_verified_updates_require_intact_observation_receipt(self):
        path = self.contract["evidence_updates"]["SG-R029-AC02"]["receipt"]
        with self.handoff() as destination:
            receipt = destination / path
            original = receipt.read_bytes()
            receipt.unlink()
            with self.assertRaises(AssertionError):
                self.verify()
            forged = json.loads(original)
            forged["cases"]["SG-R002-AC01"]["verdict"] = "verified"
            receipt.write_text(json.dumps(forged), encoding="utf-8")
            with self.assertRaises(AssertionError):
                self.verify()
            receipt.write_bytes(original)
            self.verify()

    def test_rejects_case_and_reference_mutations(self):
        mutations = ("swapped dispositions", "duplicate", "missing", "unscoped replay")
        for name in mutations:
            with self.subTest(name=name), self.handoff() as destination:
                target = destination / RESULTS
                rows = list(
                    csv.DictReader(io.StringIO(target.read_text(encoding="utf-8")))
                )
                index = {row["id"]: row for row in rows}
                if name == "swapped dispositions":
                    index["SG-R005-AC01"]["build_observation"] = "observed"
                    index["SG-R008-AC01"]["build_observation"] = "partial"
                elif name == "duplicate":
                    rows[-1] = rows[-2].copy()
                elif name == "missing":
                    rows.pop()
                else:
                    index["SG-R029-AC02"]["replay"] = index["MVP-01"]["replay"]
                with target.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows(rows)
                with self.assertRaises(AssertionError):
                    self.verify()

    def test_rejects_reversed_and_altered_scenario_expectations(self):
        for outcome in ("MVP-01", "MVP-04", "MVP-05"):
            with self.subTest(outcome=outcome), self.handoff() as destination:
                path = destination / ORACLES
                oracle = json.loads(path.read_bytes())
                selected = oracle["offline_scenarios"][outcome]
                if outcome == "MVP-01":
                    selected["criterion_verdicts"] = {
                        "SG-R001-AC01": "unresolved",
                        "SG-R002-AC01": "failed",
                    }
                elif outcome == "MVP-04":
                    selected["criterion_verdict_and_reason"]["SG-R007-AC01"][1] = (
                        "conflicting-evidence"
                    )
                else:
                    selected["mapped_verdict"] = "verified"
                path.write_text(json.dumps(oracle), encoding="utf-8")
                with self.assertRaises(AssertionError):
                    self.verify()
