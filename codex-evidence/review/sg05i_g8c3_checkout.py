"""Independently check publication bytes in fresh disposable Git clones."""

import csv
import json
import os
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMPLEMENT = "codex-evidence/implement/"
CONTRACT = IMPLEMENT + "SG-05I-G8F-handoff-contract.json"
VERIFIER = IMPLEMENT + "sg05i_g8_verify.py"
MATRIX = IMPLEMENT + "SG-05I-G8-case-results.csv"
RECEIPT = IMPLEMENT + "SG-05I-G8F-browser-observation.json"
PINS = {
    CONTRACT: "45ecaa3c7100c9c89b8955baf4ecbf8b6cea9290c0aaae0a077ad15108141b7e",
    "codex-evidence/review/SG-05I-G8R.md": "55fe2a0fa0d6f93e98f34889cc80a6ba91bf4a663344923473b842b3404e9ab7",
    "codex-evidence/review/sg05i_g8r_checks.py": "09b5505a164549fbfa604cd6728f2fdc0bc0c4a77da103ef8a4e318912e094b6",
    VERIFIER: "f78f6203af2f8a160a6949290925421ce1f55edcc432dde40de578f50a2e743e",
}
PNG = "codex-evidence/review/SG-05I-review-mobile.png"
FIXTURES = {
    PNG: (ROOT / PNG).read_bytes(),
    "check-fixtures/mixed-utf8.bin": b"\xef\xbb\xbfexact\r\n\x00binary\n\xff\r",
    "check-fixtures/ordinary.txt": b"ordinary\ntext\n",
}
ENV = {
    key: os.environ[key]
    for key in ("PATH", "SystemRoot", "TEMP", "TMP")
    if key in os.environ
}
ENV.update(
    GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="file"
)


def git(cwd, *args):
    run = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=ENV,
        capture_output=True,
        timeout=45,
        check=False,
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")
    return run.stdout


def configure(repo, mode):
    git(repo, "config", "--local", "core.autocrlf", mode)
    git(repo, "config", "--local", "core.eol", "crlf")


def candidate_files():
    contract = json.loads((ROOT / CONTRACT).read_bytes())
    oracles = json.loads(
        (ROOT / IMPLEMENT / "SG-05I-G8-fixture-oracles.json").read_bytes()
    )
    paths = set(PINS) | {MATRIX, IMPLEMENT + "SG-05I-G8-fixture-oracles.json"}
    for key in (
        "original_input_sha256",
        "candidate_sha256",
        "independent_review_bytes_sha256",
    ):
        paths.update(contract[key])
    paths.update(oracles["text_sha256"])
    paths.update(
        IMPLEMENT + v["receipt"]
        for v in contract["evidence_updates"].values()
        if "receipt" in v
    )
    with (ROOT / MATRIX).open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            paths.update(ref.split("::", 1)[0] for ref in row["replay"].split("; "))
    return {name: (ROOT / name).read_bytes() for name in paths} | FIXTURES


def verify(repo, rejection=None):
    run = subprocess.run(
        [sys.executable, "-I", "-B", VERIFIER],
        cwd=repo,
        capture_output=True,
        timeout=45,
        check=False,
    )
    if rejection is None:
        assert run.returncode == 0, run.stderr.decode()
        result = run.stdout.decode()
        assert "58 unchanged" in result and "('criterion', 'observed'): 35" in result
        assert (
            "('criterion', 'partial'): 5" in result
            and "('scenario', 'observed'): 3" in result
        )
    else:
        assert run.returncode != 0 and rejection.encode() in run.stderr, (
            run.stderr.decode()
        )


def attributes(repo, path):
    raw = (
        git(
            repo,
            "check-attr",
            "-z",
            "text",
            "eol",
            "filter",
            "working-tree-encoding",
            "--",
            path,
        )
        .decode()
        .split("\0")[:-1]
    )
    return dict(zip(raw[1::3], raw[2::3], strict=True))


def mutation_checks(repo):
    files = {name: (repo / name).read_bytes() for name in (MATRIX, CONTRACT, RECEIPT)}
    for name in (
        CONTRACT,
        "codex-evidence/review/SG-05I-G8R.md",
        "codex-evidence/review/sg05i_g8r_checks.py",
    ):
        path = repo / name
        body = path.read_bytes()
        path.write_bytes(body + b"\n")
        verify(repo, "independently reviewed contract" if name == CONTRACT else name)
        path.write_bytes(body)
    path = repo / MATRIX
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    mvp = next(row for row in rows if row["id"] == "MVP-01")
    mvp["actual_or_remaining"] = (
        "Protected Chrome export verified the omitted-field criterion."
    )
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    verify(repo, "differs from the reviewed matrix")
    receipt = json.loads(files[RECEIPT])
    receipt["untouched_draft"]["expected"] = "Accept input."
    altered = json.dumps(receipt).encode()
    (repo / RECEIPT).write_bytes(altered)
    contract = json.loads(files[CONTRACT])
    for update in contract["evidence_updates"].values():
        if update.get("receipt") == Path(RECEIPT).name:
            update["receipt_sha256"] = sha256(altered).hexdigest()
    (repo / CONTRACT).write_text(json.dumps(contract), encoding="utf-8")
    verify(repo, "independently reviewed contract")
    for name, original in files.items():
        (repo / name).write_bytes(original)
    verify(repo)


def roundtrip(folder, mode, corrected):
    folder.mkdir()
    source = folder / "source"
    source.mkdir()
    git(source, "init", "-q", "--template=")
    configure(source, mode)
    files = candidate_files()
    if corrected:
        files[".gitattributes"] = (ROOT / ".gitattributes").read_bytes()
    for name, body in files.items():
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
    git(source, "add", "--", ".")
    git(
        source,
        "-c",
        "user.name=Offline reviewer",
        "-c",
        "user.email=offline@example.invalid",
        "commit",
        "-qm",
        "Synthetic checkout fixture",
    )
    clone = folder / "clone"
    git(folder, "clone", "-q", "--no-checkout", str(source), str(clone))
    configure(clone, mode)
    commit = git(source, "rev-parse", "HEAD").decode().strip()
    git(clone, "checkout", "-q", "--detach", commit)
    assert not (clone / ".git/info/attributes").exists()
    result = {}
    for path, expected in PINS.items():
        original = files[path]
        staged = git(source, "cat-file", "blob", f":{path}")
        blob = git(clone, "cat-file", "blob", f"HEAD:{path}")
        worktree = (clone / path).read_bytes()
        assert original == staged == blob
        hashes = [
            sha256(body).hexdigest() for body in (original, staged, blob, worktree)
        ]
        assert hashes[:3] == [expected] * 3
        observed_attrs = attributes(clone, path)
        if corrected:
            assert hashes == [expected] * 4
            assert observed_attrs == {
                "text": "set",
                "eol": "lf",
                "filter": "unspecified",
                "working-tree-encoding": "unspecified",
            }
        else:
            assert worktree != original and worktree.replace(b"\r\n", b"\n") == original
            assert set(observed_attrs.values()) == {"unspecified"}
        result[path] = {"sha256": hashes, "attributes": observed_attrs}
    for path in (*FIXTURES, "docs/REQUIREMENTS.yaml", "uv.lock"):
        assert set(attributes(clone, path).values()) == {"unspecified"}
    for path in (PNG, "check-fixtures/mixed-utf8.bin"):
        assert git(clone, "cat-file", "blob", f"HEAD:{path}") == files[path]
        assert (clone / path).read_bytes() == files[path]
    ordinary = FIXTURES["check-fixtures/ordinary.txt"]
    expected = ordinary.replace(b"\n", b"\r\n") if mode == "true" else ordinary
    assert (clone / "check-fixtures/ordinary.txt").read_bytes() == expected
    if corrected:
        verify(clone)
        mutation_checks(clone)
    else:
        assert (
            result[CONTRACT]["sha256"][3]
            == "f73d48d3f8ae9df9a374bfd3dd54c679f4103dfcad3cc3c7c697ffd7eeba34b4"
        )
        verify(clone, "independently reviewed contract")
    return result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="sg-g8c3-") as scratch:
        root = Path(scratch)
        results = {"historical": roundtrip(root / "old", "true", False)}
        for autocrlf in ("true", "false", "input"):
            results[autocrlf] = roundtrip(root / autocrlf, autocrlf, True)
        print(json.dumps(results, indent=2))
