"""Reconstruct the detached candidate and verify the exact two-case evidence delta."""

import hashlib
import json
from pathlib import Path
import runpy
import sys
import tarfile


PACKET = Path(__file__).resolve().parent
IMPLEMENT = PACKET.parent
ROOT = IMPLEMENT.parents[1]
PARENT_PACKET = IMPLEMENT / "SG-05H-B02F"
HARNESS = "tests/test_runner_v2_fixture.py"
CASES = {
    "CONFINEMENT-WRITER-REMAINS": ("writer_inventory", "closed_before_artifact_collection", "unknown_or_live"),
    "CONFINEMENT-LINK-COUNT": ("artifact_link_count", 1, 2),
}
SETUP = ("allocations", "unpauses", "publications", "ready", "start_intents",
         "possible_sends", "accepted_starts", "first_executions")
SINKS = ("admission", "admission_journal", "artifact", "history", "link", "receipt", "record", "seal")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_pins(directory, pins):
    for name, expected in pins.items():
        assert digest(directory / name) == expected, name


def reconstruct(work):
    pins = json.loads((PACKET / "candidate-pins.json").read_bytes())
    verify_pins(ROOT, pins["review_inputs_sha256"])
    bundle = PACKET / "candidate.bundle"
    assert digest(bundle) == pins["candidate_bundle_sha256"]

    independent = IMPLEMENT / "SG-05H-B02F-R"
    review = runpy.run_path(str(independent / "reconstruct.py"))
    review["inventory"](independent, 12)
    review["main"](work, False)
    git = review["git"]
    objects = work / "objects.git"
    parent, candidate = pins["reviewed_parent"], pins["candidate_commit"]
    print(git("bundle", "verify", str(bundle), cwd=objects))
    print(git("bundle", "unbundle", str(bundle), cwd=objects))
    identity = git("show", "-s", "--format=%H %T %P", candidate, cwd=objects)
    assert identity.split() == [candidate, pins["candidate_tree"], parent], identity
    assert git("diff", "--name-only", parent, candidate, cwd=objects) == HARNESS
    git("diff", "--check", parent, candidate, cwd=objects)

    archive = work / "revised.tar"
    git("archive", "--format=tar", "-o", str(archive), candidate, cwd=objects)
    assert digest(archive) == pins["candidate_source_archive_sha256"]
    with tarfile.open(archive) as source:
        source.extractall(work / "revised", filter="data")
    parent_pins = json.loads((PARENT_PACKET / "candidate-pins.json").read_bytes())
    assert parent == parent_pins["candidate_commit"]
    base_hashes = parent_pins["archive_file_sha256"]
    assert HARNESS in base_hashes and len(base_hashes) == 72
    assert base_hashes[HARNESS] != pins["candidate_harness_sha256"]
    verify_pins(work / "revised", base_hashes | {HARNESS: pins["candidate_harness_sha256"]})
    print(f"Verified {identity}; archive SHA-256 {digest(archive)}.")
    print(f"Exact sole Git delta: {HARNESS}; all 72 selected archive files verified.")


def compare(observations, transitions):
    pins = json.loads((PACKET / "candidate-pins.json").read_bytes())
    prior_observations = (PARENT_PACKET / "candidate-cases.jsonl").read_bytes()
    rerun = observations.read_bytes()
    assert rerun == prior_observations and len(rerun.splitlines()) == 412
    assert digest(observations) == pins["candidate_observations_sha256"]
    assert digest(transitions) == pins["candidate_transitions_sha256"]
    print(f"All 412 frozen observations are byte-identical to B02F; SHA-256 {digest(observations)}.")
    prior_rows = (PARENT_PACKET / "transitions.jsonl").read_bytes().splitlines(keepends=True)
    new_rows = transitions.read_bytes().splitlines(keepends=True)
    changed = set()
    for old, new in zip(prior_rows, new_rows, strict=True):
        if old == new:
            continue
        before, after = map(json.loads, (old, new))
        name = after["case"]
        assert name == before["case"] and name in CASES and name not in changed, name
        assert (before["transition"], before["ready"], before["starts"], before["collections"]) == (
            "inventory-launch", 0, 0, 0), name
        assert (after["field"], after["approved"], after["observed"]) == CASES[name], name
        assert all(type(after[key]) is int and after[key] == 1 for key in SETUP), name
        assert after["transition"] == "artifact-collection" and after["state_at_collection"] == "executed", name
        assert after["decision"] == "guest-confinement" and after["collections"] == 0, name
        assert after["durable_additions"] == dict.fromkeys(SINKS, 0), name
        assert after["prior_unchanged"] is after["reopen_unchanged"] is True, name
        changed.add(name)
        print(f"{name}: one READY and first execution, collection denied, zero durable additions, stable reopen.")
    assert changed == set(CASES), changed
    print(f"The other {len(new_rows) - len(changed)} transition rows are byte-identical, including 30 matched READY graphs.")
    print(f"Revised transition SHA-256 {digest(transitions)}.")


if __name__ == "__main__":
    action, *args = sys.argv[1:]
    {"reconstruct": reconstruct, "compare": compare}[action](*(Path(arg).resolve() for arg in args))
