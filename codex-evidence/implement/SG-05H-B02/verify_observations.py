"""Compare a B02 candidate rerun with the frozen observation population."""

import hashlib
import json
import re
import sys
from pathlib import Path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii"))


def read(path):
    return json.loads(path.read_bytes())


def verify(root, rerun, historical):
    packets = root / "codex-evidence/implement"
    original = packets / "SG-05H-B01A"
    frozen = {row["case_id"]: row for row in read(original / "expected-results.json")}
    positives = {row["case_id"] for row in read(original / "positives.json")}
    corrections = read(packets / "SG-05H-B01A-R1/codec-corrections.json")
    for row in corrections:
        del frozen[row["supersedes"]]
        frozen[row["case_id"]] = {"result": row["expected"], "sha256": row["expected_sha256"]}
    bindings = read(packets / "SG-05H-B01A-R3/bindings.json")
    supplemental = bindings["case_sha256"]
    assert (len(positives), len(frozen) - len(positives) - len(corrections), len(corrections), len(supplemental)) == (27, 198, 2, 185)
    assert len(bindings["graph_sha256"]) == 30

    raw = rerun.read_bytes()
    assert raw == historical.read_bytes(), "Rerun differs from BUILD observations"
    records = [json.loads(line) for line in raw.splitlines()]
    cases = {row["case"]: row for row in records}
    assert len(records) == len(cases) == 412 and cases.keys() == frozen.keys() | supplemental.keys()
    for case_id, row in cases.items():
        expected, actual = row["expected"], row["actual"]
        if case_id in supplemental:
            assert pin(expected) == supplemental[case_id][1] and actual == expected, case_id
        else:
            assert expected == frozen[case_id]["result"] and pin(expected) == frozen[case_id]["sha256"], case_id
            for key in actual.keys() & expected.keys():
                value = actual[key]
                if key == "body_fields":
                    value = {field: value[field] for field in expected[key]}
                assert value == expected[key], (case_id, key)
            if "diagnostic" in actual:
                assert re.fullmatch(r"[a-z][a-z_-]+", actual["diagnostic"]), case_id

    print("412 distinct cases: 27 codec positives, 198 inherited denials, 2 corrected guest denials, 185 supplemental cases.")
    print(f"Rerun and BUILD observation bytes match. SHA-256 {digest(raw)}")
    for row in corrections:
        case_id = row["case_id"]
        actual = cases[case_id]["actual"]
        effects = actual["side_effects"]
        assert all(effects[key] == 0 for key in ("new_publications", "ready_frames", "start_frames_sent", "accepted_starts"))
        assert actual["wire_rejection_bytes"] is None and actual["rejected_bytes_discarded"]
        print(f"{case_id}: after {actual['accepted_prefix_events']} accepted events, {actual['isolated_predicate']}; publication/READY/START all zero.")
    captured_equal = cases["B01A-P-CAP-STREAM-AGGREGATE-EQUAL"]["actual"]
    captured_over = cases["B01A-D-CAP-STREAM-AGGREGATE-OVER"]["actual"]
    assert captured_equal["total_at_boundary"] == 10 * 1024**2 and captured_over["diagnostic"] == "capacity"
    print("Captured STREAM aggregate: 10485760 accepted, plus one denied at the isolated counter boundary.")
    for case_id in sorted(case for case in cases if case.startswith("B01AR2-CUSTODY-") and case.endswith(("EQUAL", "PLUS1"))):
        actual = cases[case_id]["actual"]
        print(f"{case_id}: captured={actual['original_total']} admitted={actual['admitted_total']} staged={actual['staging_eligible']}")


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
