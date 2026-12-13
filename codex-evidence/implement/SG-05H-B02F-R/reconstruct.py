"""Bind the closure inputs and extract verified Git archives into a fresh directory."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile


ROOT = Path(__file__).resolve().parents[3]
IMPLEMENT = ROOT / "codex-evidence/implement"
BASELINE = "28933b6a718b1edb206543772557e9ee0134da35"
CANDIDATE = "da556bb0a5369b3e2e3a9dd64b52109488bd69a4"
OPENING = "d34217c99489d3de6606865f98b79b8385c21107"
DELTA = {
    "specguard/runner_v2_fixture.py",
    "specguard/runner_v2_fixture_store.py",
    "tests/runner_v2_test_support.py",
    "tests/test_runner_v2_fixture.py",
}
GIT_ENV = os.environ | {
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_NO_LAZY_FETCH": "1",
    "GIT_NO_REPLACE_OBJECTS": "1",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_files(directory, pins):
    for name, expected in pins.items():
        actual = digest(directory / name)
        assert actual == expected, (name, expected, actual)


def inventory(directory, count):
    pins = {}
    for line in (directory / "SHA256SUMS").read_text(encoding="ascii").splitlines():
        expected, name = line.split("  ", 1)
        assert re.fullmatch(r"[0-9a-f]{64}", expected) and name not in pins, line
        pins[name] = expected
    assert len(pins) == count
    verify_files(directory, pins)
    return pins


def git(*args, cwd=ROOT):
    result = subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = result.stdout.decode("utf-8", errors="replace").strip()
    if result.returncode:
        raise RuntimeError(output)
    return output


def main(work, check_opening_records):
    old = IMPLEMENT / "SG-05H-B01-build"
    new = IMPLEMENT / "SG-05H-B02F"
    old_manifest = json.loads((old / "candidate-pins.json").read_bytes())
    new_manifest = json.loads((new / "candidate-pins.json").read_bytes())
    inventory(old, 81)
    listed = inventory(new, 18)
    assert listed == new_manifest["execution_attachments_sha256"] | {
        "candidate-pins.json": digest(new / "candidate-pins.json")}
    assert set(listed) | {"SHA256SUMS"} == {entry.name for entry in new.iterdir()}
    verify_files(ROOT, new_manifest["review_inputs_sha256"])
    print("81 BUILD and 18 B02F attachments verified, including exact B02 review inputs.")
    print("B02F inventory SHA-256", digest(new / "SHA256SUMS"))
    if check_opening_records:
        verify_files(ROOT, new_manifest["execution_records_sha256"])
        print("All 9 B02F execution-record hashes verified before closure metadata updates.")
    assert old_manifest["candidate_commit"] == new_manifest["reviewed_parent"] == BASELINE
    assert old_manifest["base_commit"] == new_manifest["workspace_opening_commit"] == OPENING
    assert new_manifest["candidate_commit"] == CANDIDATE
    assert digest(old / "candidate.bundle") == old_manifest["candidate_bundle_sha256"] == new_manifest["reviewed_parent_bundle_sha256"]
    assert digest(new / "candidate.bundle") == new_manifest["candidate_bundle_sha256"]
    print("Reviewed bundle SHA-256", old_manifest["candidate_bundle_sha256"])
    print("Revised bundle SHA-256", new_manifest["candidate_bundle_sha256"])

    work.mkdir(parents=True, exist_ok=False)
    git_dir = work / "objects.git"
    print(git("-c", "init.defaultBranch=isolated", "init", "--bare", str(git_dir)))
    shared = Path(git("rev-parse", "--absolute-git-dir")) / "objects"
    (git_dir / "objects/info/alternates").write_bytes((shared.as_posix() + "\n").encode("utf-8"))
    pinned = {"baseline": old_manifest["file_sha256"], "candidate": new_manifest["archive_file_sha256"]}
    assert len(pinned["baseline"]) == len(pinned["candidate"]) == 72
    assert pinned["baseline"].keys() == pinned["candidate"].keys()
    assert {name for name in pinned["baseline"] if pinned["baseline"][name] != pinned["candidate"][name]} == DELTA

    for label, directory, manifest, commit, parent in (
        ("baseline", old, old_manifest, BASELINE, OPENING),
        ("candidate", new, new_manifest, CANDIDATE, BASELINE),
    ):
        bundle = directory / "candidate.bundle"
        print(git("bundle", "verify", str(bundle), cwd=git_dir))
        print(git("bundle", "unbundle", str(bundle), cwd=git_dir))
        identity = git("show", "-s", "--format=%H %T %P", commit, cwd=git_dir)
        assert identity.split() == [commit, manifest["candidate_tree"], parent], identity
        print(label, identity)
        archive = work / f"{label}.tar"
        git("archive", "--format=tar", "-o", str(archive), commit, cwd=git_dir)
        expected = manifest["candidate_source_archive_sha256"]
        if label == "baseline":
            assert expected == new_manifest["reviewed_parent_archive_sha256"]
        assert digest(archive) == expected, (label, digest(archive), expected)
        with tarfile.open(archive) as source:
            source.extractall(work / label, filter="data")
        verify_files(work / label, pinned[label])
        print(f"{label} archive SHA-256 {expected}; 72 archive file hashes verified")

    actual_delta = set(git("diff", "--name-only", BASELINE, CANDIDATE, cwd=git_dir).splitlines())
    assert actual_delta == DELTA == set(new_manifest["modified_candidate_paths"])
    git("diff", "--check", BASELINE, CANDIDATE, cwd=git_dir)
    print("Direct ancestry and exact four-file implementation delta verified:", ", ".join(sorted(actual_delta)))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), "--check-opening-records" in sys.argv[2:])
