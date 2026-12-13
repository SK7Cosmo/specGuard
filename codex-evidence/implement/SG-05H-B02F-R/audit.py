"""Check exact rerun output and observe where the frozen artifact controls stop."""

import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def compare(root, workspace, implement):
    packet = implement / "SG-05H-B02F"
    for rerun, retained in (("observations.jsonl", "candidate-cases.jsonl"),
                            ("transitions.jsonl", "transitions.jsonl")):
        raw = (workspace / rerun).read_bytes()
        assert raw == (packet / retained).read_bytes(), rerun
        print(f"Exact B02F {rerun} SHA-256 {sha(raw)}")

    old = read_rows(implement / "SG-05H-B01-build/candidate-cases.jsonl")
    new = read_rows(workspace / "observations.jsonl")
    controls = json.loads((root / "codex-evidence/implement/SG-05H-B01A-R2/custody-persistence.json").read_bytes())
    frozen = {row["case_id"]: row["expected"] for row in controls}
    field = "eligible_under_changed_baseline"
    changed = {}
    for prior, revised in zip(old, new, strict=True):
        if json.dumps(prior, sort_keys=True) == json.dumps(revised, sort_keys=True):
            continue
        name = revised["case"]
        assert prior["actual"][field] is False
        assert type(revised["actual"][field]) is type(frozen[name][field]) is int
        assert revised["actual"][field] == frozen[name][field] == 0
        assert revised["actual"] == revised["expected"] == frozen[name]
        normalized = revised | {"actual": revised["actual"] | {field: False}}
        assert json.dumps(prior, sort_keys=True) == json.dumps(normalized, sort_keys=True)
        changed[name] = (revised["actual"]["projection_after"], revised["actual"]["historical_graph_retained"])
    assert changed == {
        "B01AR2-DB-BASELINE-COMMIT-FIRST": ([1, 1, 1, 3, 1, 1], True),
        "B01AR2-DB-BASELINE-LOSS-FIRST": ([0, 0, 0, 0, 0, 0], False),
    }
    for name, (projection, historical) in changed.items():
        print(f"{name}: false -> integer 0; projection={projection}; historical_graph_retained={historical}")

    by_event = {}
    for row in read_rows(workspace / "transitions.jsonl"):
        by_event.setdefault(row["transition"], []).append(row)
    zero = [0] * 6
    admissions = [row for row in by_event["admission"] if row["decision"] != "committed"]
    assert admissions and all(row["projection"] == zero and row["receipts"] == row["journal"] == 0
                              and row["prior_unchanged"] and not row["stage_retained"] for row in admissions)
    stages = [row for row in by_event["staging-inspection"] if row["decision"] != "staged"]
    assert stages and all(row["confirmed_rows"] == zero and row["receipt_rows"] == row["guarded_surfaces_disclosed"] == 0
                          and not row["retained_stage"] and not row["rejected_sinks"] for row in stages)
    recovery = by_event["recovery-clear"]
    assert all(row["projected"] == 0 and row["prior_unchanged"] for row in recovery)
    assert all(row["attributed_clears"] == 0 and row["epoch_on_reopen"] is None
               for row in recovery if row["blocked_on_reopen"])
    matched, = [row for row in by_event["inventory-launch"] if row["case"] == "CONFINEMENT-EXACT"]
    assert (matched["ready"], matched["starts"], matched["collections"]) == (1, 1, 1)
    print(f"Zero unauthorized durable projections in {len(admissions)} losing admissions, "
          f"{len(stages)} staging denials and {len(recovery)} recovery traces.")


def audit_collection(root, workspace):
    sys.path[:0] = [str(root), str(root / "tests")]
    from specguard.runner_v2_fixture import FixtureAttempt, ProtocolDenied
    from test_runner_v2_fixture import FixtureOracles

    FixtureOracles.setUpClass()
    harness = FixtureOracles()
    collect = FixtureAttempt.collect
    for name in ("CONFINEMENT-WRITER-REMAINS", "CONFINEMENT-LINK-COUNT"):
        case = harness.cases[name]
        graph = harness.graphs[case["fixture"]["graph"]]
        controls = case["fixture"]["controls"]
        approved, offered = (controls[key] for key in ("approved_guest_profile_facts", "observed_guest_facts"))
        collection_entries = []

        def observe_collection(attempt, expected, actual):
            collection_entries.append(attempt.state)
            return collect(attempt, expected, actual)

        with TemporaryDirectory(dir=workspace) as tmp:
            with harness.fixture_store(Path(tmp) / "frozen.db") as store:
                with patch.object(FixtureAttempt, "collect", observe_collection):
                    result = harness.inventory_result(name, store, graph, controls)
                harness.assert_observation(result, case)
                assert collection_entries == ["stopped"]
                print(f"{name}: frozen observation passes; collection entered only in state {collection_entries[0]}.")

            with harness.fixture_store(Path(tmp) / "collection.db") as store:
                _, attempt = harness.consumed(store, graph)
                times = {key: int(value) for key, value in graph["time"].items()}
                protocol, transcript = harness.source_transcript(graph)
                inventory = harness.shared["profile"]["inventory"]
                attempt.paused(times["paused"], harness.shared, harness.shared["media"])
                attempt.unpause(times["unpause"], inventory, inventory)
                attempt.receive_source(times["ready"], protocol, transcript, harness.shared["invocation"],
                                       approved, approved, hello_at=times["hello"])
                attempt.start_intent(times["start_intent"])
                harness.finish_launch(attempt, times)
                assert attempt.state == "executed" and attempt.first_executions == 1
                before = store.evidence_snapshot()
                with harness.assertRaisesRegex(ProtocolDenied, "^guest-confinement$") as denial:
                    attempt.collect(approved, offered)
                assert denial.exception.wire_reply is None
                assert attempt.collections == 0 and store.evidence_snapshot() == before
                print(f"{name}: late matched check reached executed; mutated collection denied with zero "
                      "projection. The separate CONFINEMENT-EXACT companion collected successfully.")


if __name__ == "__main__":
    root, workspace, implement = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
    compare(root, workspace, implement)
    audit_collection(root, workspace)
