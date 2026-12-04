"""Independent verification of the offline observation and contract anchors."""

import csv
import json
import os
import re
import runpy
import subprocess
import tempfile
import unittest
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
IMPLEMENT = ROOT / "codex-evidence/implement"
RESULTS = "SG-05I-G8-case-results.csv"
CONTRACT = "SG-05I-G8F-handoff-contract.json"
MANIFEST = "SG-05I-G7-fixture-manifest.csv"
ORACLES = "SG-05I-G8-fixture-oracles.json"
CASE = "SG-05I-G8F-approved-case-observation.json"
BROWSER = "SG-05I-G8F-browser-observation.json"


def read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(rows)


def canonical_digest(rows):
    canonical = json.dumps(
        rows, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    )
    return sha256(canonical.encode("ascii")).hexdigest()


@contextmanager
def sample():
    verify = runpy.run_path(str(IMPLEMENT / "sg05i_g8_verify.py"))["verify_manifest"]
    with tempfile.TemporaryDirectory() as scratch:
        copy = Path(scratch)
        for filename in (RESULTS, CONTRACT, MANIFEST, ORACLES, CASE, BROWSER):
            (copy / filename).write_bytes((IMPLEMENT / filename).read_bytes())
        with patch.dict(
            verify.__globals__, IMPLEMENT=copy, REVIEW_CONTRACT=copy / CONTRACT
        ):
            yield copy, verify


class Closure(unittest.TestCase):
    def test_history_anchors_and_all_statuses(self):
        reviewed_root = ROOT / "build/g8c-01a23c70"
        if not reviewed_root.is_dir():
            reviewed_root = ROOT.parent / "g8c-01a23c70"
        prior = reviewed_root / "codex-evidence/implement"
        report = (reviewed_root / "codex-evidence/review/SG-05I-G8C.md").read_text(
            encoding="utf-8"
        )
        rows = read(IMPLEMENT / RESULTS)
        self.assertEqual(rows, read(prior / RESULTS))
        self.assertEqual(
            (IMPLEMENT / CONTRACT).read_bytes(), (prior / CONTRACT).read_bytes()
        )
        dispositions = dict(
            re.findall(
                r"^\| (SG-R\d{3}-AC\d{2}) \| ([^|]+) \|",
                report.split("### Remaining five partials")[0],
                re.MULTILINE,
            )
        )
        rehearsals = {"MVP-01", "MVP-04", "MVP-05"}
        manifest = read(IMPLEMENT / MANIFEST)
        self.assertEqual([r["id"] for r in rows], [r["id"] for r in manifest])
        self.assertEqual(len(dispositions), 40)
        self.assertEqual(
            Counter(x["build_observation"] for x in rows),
            {"observed": 38, "partial": 5, "external-blocked": 15},
        )
        for row, original in zip(rows, manifest, strict=True):
            identity = row["id"]
            if original["tracks"] == "local":
                expected = (
                    "partial" if dispositions.get(identity) == "Partial" else "observed"
                )
                self.assertIn(identity, set(dispositions) | rehearsals)
            else:
                expected = "external-blocked"
            self.assertEqual(row["build_observation"], expected, identity)
        with sample() as (_, verify):
            self.assertEqual(
                canonical_digest(rows), verify.__globals__["REVIEWED_RESULTS_SHA256"]
            )
            self.assertEqual(
                sha256((prior / CONTRACT).read_bytes()).hexdigest(),
                verify.__globals__["REVIEWED_CONTRACT_SHA256"],
            )
            verify()

    def test_all_published_claims_are_bound(self):
        with sample() as (copy, verify):
            path = copy / RESULTS
            original = read(path)
            for index, original_row in enumerate(original):
                with self.subTest(identity=original_row["id"]):
                    changed = [row.copy() for row in original]
                    changed[index]["actual_or_remaining"] = (
                        "This case is independently cleared for formal acceptance."
                    )
                    write(path, changed)
                    with self.assertRaisesRegex(AssertionError, "reviewed matrix"):
                        verify()
            write(path, original)
            path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
            verify()

    def test_coordinated_input_substitution_and_partial_promotion(self):
        with sample() as (copy, verify):
            contract_path = copy / CONTRACT
            original_contract = contract_path.read_bytes()
            contract = json.loads(original_contract)
            matrix_path = copy / RESULTS
            rows = read(matrix_path)
            row = next(r for r in rows if r["id"] == "SG-R032-AC02")
            row["build_observation"] = "observed"
            row["actual_or_remaining"] = "The remaining Git observations are complete."
            write(matrix_path, rows)
            with self.assertRaises(AssertionError):
                verify()
            contract["reviewed_partial_criteria"].remove("SG-R032-AC02")
            alternate = copy / "candidate-declared-contract.json"
            alternate.write_text(json.dumps(contract), encoding="utf-8")
            with (
                patch.dict(verify.__globals__, REVIEW_CONTRACT=alternate),
                self.assertRaisesRegex(
                    AssertionError, "independently reviewed contract"
                ),
            ):
                verify()
            contract_path.write_bytes(original_contract + b"\n")
            with self.assertRaisesRegex(
                AssertionError, "independently reviewed contract"
            ):
                verify()

        with sample() as (copy, verify):
            receipt = copy / BROWSER
            edited = json.loads(receipt.read_bytes())
            edited["untouched_draft"]["expected"] = "Accept input."
            receipt.write_text(json.dumps(edited), encoding="utf-8")
            rows = read(copy / RESULTS)
            next(r for r in rows if r["id"] == "SG-R027-AC01")[
                "actual_or_remaining"
            ] = "The untouched 101-record draft expected acceptance."
            write(copy / RESULTS, rows)
            contract = json.loads((copy / CONTRACT).read_bytes())
            for update in contract["evidence_updates"].values():
                if update.get("receipt") == BROWSER:
                    update["receipt_sha256"] = sha256(receipt.read_bytes()).hexdigest()
            (copy / CONTRACT).write_text(json.dumps(contract), encoding="utf-8")
            with self.assertRaisesRegex(
                AssertionError, "independently reviewed contract"
            ):
                verify()

    def test_reviewed_update_requires_receipt(self):
        with sample() as (copy, verify):
            fields = read(copy / RESULTS)
            next(r for r in fields if r["id"] == "SG-R027-AC01")[
                "actual_or_remaining"
            ] = (
                "The edited 100-record draft was approved with attribution. After restart "
                "the 101-record case remained a draft with its reject-input outcome."
            )
            write(copy / RESULTS, fields)
            with self.assertRaisesRegex(AssertionError, "reviewed matrix"):
                verify()
            # Represent a separately reviewed maintainer adopting equivalent wording.
            with patch.dict(
                verify.__globals__, REVIEWED_RESULTS_SHA256=canonical_digest(fields)
            ):
                verify()
                (copy / BROWSER).unlink()
                with self.assertRaises(AssertionError):
                    verify()


class CheckoutRepro(unittest.TestCase):
    def test_windows_checkout_accepts_authentic_contract(self):
        path = IMPLEMENT / CONTRACT
        relative = path.relative_to(ROOT).as_posix()
        with sample() as (copy, verify):
            objects = copy / "objects"
            objects.mkdir()
            env = os.environ | {"GIT_OBJECT_DIRECTORY": str(objects)}

            def git(*args, **options):
                return subprocess.check_output(
                    ["git", "-c", "core.autocrlf=true", *args],
                    cwd=ROOT,
                    env=env,
                    **options,
                )

            oid = (
                git(
                    "hash-object",
                    "-w",
                    "--path",
                    relative,
                    "--stdin",
                    input=path.read_bytes(),
                )
                .decode()
                .strip()
            )
            checkout = git("cat-file", "--filters", f"--path={relative}", oid)
            self.assertEqual(git("cat-file", "blob", oid), path.read_bytes())
            self.assertNotEqual(checkout, path.read_bytes())
            self.assertEqual(checkout.replace(b"\r\n", b"\n"), path.read_bytes())
            (copy / CONTRACT).write_bytes(checkout)
            print(f"Authentic checkout SHA-256: {sha256(checkout).hexdigest()}")
            verify()


if __name__ == "__main__":
    unittest.main()
