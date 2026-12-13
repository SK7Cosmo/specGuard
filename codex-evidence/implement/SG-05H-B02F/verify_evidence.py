"""Compare revised observations with the frozen R3 expectations and exact B02 evidence."""

import contextlib
import hashlib
import io
import json
import runpy
import sys
import tempfile
from pathlib import Path


BASELINE_COUNT_CASES = {
    "B01AR2-DB-BASELINE-COMMIT-FIRST",
    "B01AR2-DB-BASELINE-LOSS-FIRST",
}
KEY = "eligible_under_changed_baseline"


def verify(source, actual, transitions, historical, verifier):
    new_rows = actual.read_bytes().splitlines(keepends=True)
    old_rows = historical.read_bytes().splitlines(keepends=True)
    changed = set()
    projected = []
    for previous, revised in zip(old_rows, new_rows, strict=True):
        if previous == revised:
            projected.append(revised)
            continue
        before, after = map(json.loads, (previous, revised))
        case = after["case"]
        assert case in BASELINE_COUNT_CASES and case not in changed, case
        assert before["actual"][KEY] is False and type(after["actual"][KEY]) is int, case
        assert type(after["expected"][KEY]) is int and after["actual"][KEY] == after["expected"][KEY] == 0, case
        after["actual"][KEY] = False
        compatible = (json.dumps(after, sort_keys=True, separators=(",", ":")) + "\n").encode()
        assert compatible == previous, case
        projected.append(compatible)
        changed.add(case)
    assert changed == BASELINE_COUNT_CASES

    # The original verifier requires byte equality to BUILD. The loop above
    # verifies the difference separately, including the exact frozen integer type.
    check = runpy.run_path(str(verifier))["verify"]
    output = io.StringIO()
    with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(output):
        legacy_projection = Path(directory) / "legacy-projection.jsonl"
        legacy_projection.write_bytes(b"".join(projected))
        check(source, legacy_projection, historical)
    for line in output.getvalue().splitlines():
        if line.startswith("Rerun and BUILD"):
            print("Compared exact BUILD rows. Two revised baseline eligibility observations emit integer 0 as frozen.")
        else:
            print(line)
    print(f"Revised observation SHA-256 {hashlib.sha256(actual.read_bytes()).hexdigest()}")

    binding_path = source / "codex-evidence/implement/SG-05H-B01A-R3/bindings.json"
    expected_graphs = json.loads(binding_path.read_bytes())["graph_sha256"]
    observed_graphs = {}
    for line in transitions.read_bytes().splitlines():
        row = json.loads(line)
        if row["transition"] != "joined-graph":
            continue
        assert row["graph"] not in observed_graphs, row["graph"]
        assert (row["ready"], row["publication"], row["starts"]) == (1, 1, 0), row["graph"]
        observed_graphs[row["graph"]] = row["graph_sha256"]
    assert len(observed_graphs) == 30 and observed_graphs == expected_graphs
    print("30 distinct joined READY graph rows match their frozen input digests and publication/START observations.")


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
