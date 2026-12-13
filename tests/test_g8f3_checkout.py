"""Check the evidence handoff from real, disposable Git checkouts."""

import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

from g8f_frozen_inputs import frozen_g8_checkout

IMPLEMENT = Path("codex-evidence/implement")
CONTRACT = IMPLEMENT / "SG-05I-G8F-handoff-contract.json"
MATRIX = IMPLEMENT / "SG-05I-G8-case-results.csv"
ORACLES = IMPLEMENT / "SG-05I-G8-fixture-oracles.json"
VERIFIER = IMPLEMENT / "sg05i_g8_verify.py"
GIT = shutil.which("git")
RAW_PINS = {
    CONTRACT: "45ecaa3c7100c9c89b8955baf4ecbf8b6cea9290c0aaae0a077ad15108141b7e",
    Path(
        "codex-evidence/review/SG-05I-G8R.md"
    ): "55fe2a0fa0d6f93e98f34889cc80a6ba91bf4a663344923473b842b3404e9ab7",
    Path(
        "codex-evidence/review/sg05i_g8r_checks.py"
    ): "09b5505a164549fbfa604cd6728f2fdc0bc0c4a77da103ef8a4e318912e094b6",
    VERIFIER: "f78f6203af2f8a160a6949290925421ce1f55edcc432dde40de578f50a2e743e",
}


@unittest.skipUnless(GIT, "an installed Git executable is required")
class EvidenceCheckoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen = cls.enterClassContext(frozen_g8_checkout())

    def test_authentic_handoff_survives_git_filters_and_still_rejects_changes(self):
        env = {
            key: os.environ[key] for key in ("PATH", "SystemRoot") if key in os.environ
        } | {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
        }

        def git(folder, *args):
            result = subprocess.run(
                [GIT, *args],
                cwd=folder,
                env=env,
                capture_output=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(
                result.returncode, 0, result.stderr.decode(errors="replace")
            )
            return result.stdout

        def verify(folder):
            return subprocess.run(
                [sys.executable, "-I", "-B", VERIFIER.as_posix()],
                cwd=folder,
                capture_output=True,
                timeout=30,
                check=False,
            )

        contract = json.loads((self.frozen / CONTRACT).read_bytes())
        pins = {
            Path(name): digest
            for name, digest in contract["independent_review_bytes_sha256"].items()
        }
        self.assertEqual(
            pins,
            {
                path: digest
                for path, digest in RAW_PINS.items()
                if path not in (CONTRACT, VERIFIER)
            },
        )
        sources = {Path(".gitattributes"), CONTRACT, MATRIX, ORACLES, VERIFIER}
        for key in (
            "original_input_sha256",
            "independent_review_bytes_sha256",
            "candidate_sha256",
        ):
            sources.update(map(Path, contract[key]))
        sources.update(
            map(Path, json.loads((self.frozen / ORACLES).read_bytes())["text_sha256"])
        )
        sources.update(
            IMPLEMENT / item["receipt"]
            for item in contract["evidence_updates"].values()
            if "receipt" in item
        )
        with (self.frozen / MATRIX).open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                sources.update(
                    Path(ref.partition("::")[0]) for ref in row["replay"].split("; ")
                )

        for mode in ("true", "false", "input"):
            with self.subTest(autocrlf=mode), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                source = root / "source"
                source.mkdir()
                git(source, "init", "-q", "--template=", "--object-format=sha1")
                git(source, "config", "--local", "core.autocrlf", mode)
                git(source, "config", "--local", "core.eol", "crlf")
                for path in sources:
                    destination = source / path
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes((self.frozen / path).read_bytes())
                binary = b"synthetic\0\r\n\xff\n"
                (source / "control.bin").write_bytes(binary)
                (source / "control.txt").write_bytes(b"ordinary\ntext\n")
                git(source, "add", "--all")
                git(
                    source,
                    "-c",
                    "user.name=Fixture",
                    "-c",
                    "user.email=fixture@example.invalid",
                    "commit",
                    "-qm",
                    "Checkout fixture",
                )

                checkout = root / "checkout"
                git(
                    source,
                    "worktree",
                    "add",
                    "-q",
                    "--detach",
                    str(checkout),
                    "HEAD",
                )
                self.assertEqual(
                    git(checkout, "config", "--get", "core.autocrlf").strip().decode(),
                    mode,
                )
                self.assertEqual(
                    git(checkout, "config", "--get", "core.eol").strip(), b"crlf"
                )
                for path, digest in RAW_PINS.items():
                    name = path.as_posix()
                    attrs = git(
                        checkout,
                        "check-attr",
                        "-z",
                        "text",
                        "eol",
                        "filter",
                        "working-tree-encoding",
                        "--",
                        name,
                    ).split(b"\0")[:-1]
                    self.assertEqual(
                        dict(zip(attrs[1::3], attrs[2::3], strict=True)),
                        {
                            b"text": b"set",
                            b"eol": b"lf",
                            b"filter": b"unspecified",
                            b"working-tree-encoding": b"unspecified",
                        },
                    )
                    blob = git(checkout, "cat-file", "blob", f"HEAD:{name}")
                    checked_out = (checkout / path).read_bytes()
                    self.assertEqual(blob, (self.frozen / path).read_bytes())
                    self.assertEqual(checked_out, blob)
                    self.assertEqual(sha256(checked_out).hexdigest(), digest)
                self.assertEqual(
                    git(checkout, "cat-file", "blob", "HEAD:control.bin"), binary
                )
                self.assertEqual((checkout / "control.bin").read_bytes(), binary)
                self.assertEqual(
                    git(checkout, "check-attr", "text", "eol", "--", "control.txt"),
                    b"control.txt: text: unspecified\ncontrol.txt: eol: unspecified\n",
                )
                if mode == "true":
                    self.assertEqual(
                        (checkout / "control.txt").read_bytes(), b"ordinary\r\ntext\r\n"
                    )

                authentic = verify(checkout)
                self.assertEqual(authentic.returncode, 0, authentic.stderr.decode())
                self.assertIn(b"58 unchanged case identities", authentic.stdout)
                matrix = checkout / MATRIX
                original = matrix.read_bytes()
                with matrix.open(encoding="utf-8", newline="") as stream:
                    rows = list(csv.DictReader(stream))
                next(row for row in rows if row["id"] == "MVP-01")[
                    "actual_or_remaining"
                ] = "Protected Chrome export verified the omitted-field criterion."
                with matrix.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=rows[0])
                    writer.writeheader()
                    writer.writerows(rows)
                refused = verify(checkout)
                self.assertNotEqual(refused.returncode, 0)
                self.assertIn(b"differs from the reviewed matrix", refused.stderr)
                matrix.write_bytes(original)
                for path in (CONTRACT, *pins):
                    target = checkout / path
                    original = target.read_bytes()
                    target.write_bytes(original + b" ")
                    refused = verify(checkout)
                    self.assertNotEqual(refused.returncode, 0)
                    expected = (
                        b"differs from the independently reviewed contract"
                        if path == CONTRACT
                        else path.as_posix().encode()
                    )
                    self.assertIn(expected, refused.stderr)
                    target.write_bytes(original)
                restored = verify(checkout)
                self.assertEqual(restored.returncode, 0, restored.stderr.decode())
