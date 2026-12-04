"""Check the G7 handoff against the approved acceptance sources without running the product."""

import csv
import re
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "codex-evidence"
MANIFEST = EVIDENCE / "implement/SG-05I-G7-fixture-manifest.csv"
HANDOFF = EVIDENCE / "implement/SG-05I-G7.md"


def markdown_rows(text, pattern):
    return [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in text.splitlines()
        if re.match(pattern, line)
    ]


def register_mappings():
    register = (ROOT / "docs/adr/SG-03D-m3-mandatory-conditions.md").read_text(encoding="utf-8")
    original = register.split("## Source records", 1)[0]
    rows = markdown_rows(original, r"^\| D\d{2} ")
    assert [row[0][:3] for row in rows] == [f"D{number:02d}" for number in range(1, 13)]
    assert all(row[7] == "OPEN" for row in rows)
    mappings = {}
    for row in rows[:-1]:
        gate = row[0][:3]
        fragments = row[2].split(", ")
        for fragment in fragments:
            match = re.fullmatch(r"(SG-R\d{3})-AC(\d{2})(?:–AC(\d{2}))?", fragment)
            assert match, (gate, fragment)
            requirement, first, last = match.groups()
            for number in range(int(first), int(last or first) + 1):
                mappings.setdefault(f"{requirement}-AC{number:02d}", []).append(gate)
    assert rows[-1][2] == "All 53 P0 criteria across SG-R001–SG-R039; MVP-01–MVP-05"
    return mappings


def main():
    plan = (ROOT / "docs/TEST_PLAN.md").read_text(encoding="utf-8")
    catalog = yaml.safe_load((ROOT / "docs/REQUIREMENTS.yaml").read_text(encoding="utf-8"))
    sections = re.split(r"^## (P[012]) acceptance cases$", plan, flags=re.M)
    plan_cases = {}
    for priority, section in zip(sections[1::2], sections[2::2], strict=True):
        rows = markdown_rows(section, r"^\| SG-R\d{3}-AC\d{2} \|")
        assert len({case_id for case_id, *_ in rows}) == len(rows)
        plan_cases[priority] = {
            case_id: (method, action, expected) for case_id, method, action, expected in rows
        }
    assert {priority: len(cases) for priority, cases in plan_cases.items()} == {"P0": 53, "P1": 12, "P2": 3}

    requirements = catalog["requirements"]
    assert Counter(requirement["priority"] for requirement in requirements) == {"P0": 39, "P1": 12, "P2": 3}
    catalog_cases = {}
    for requirement in requirements:
        for criterion in requirement["acceptance_criteria"]:
            case_id = criterion["id"]
            assert case_id.startswith(requirement["id"] + "-") and case_id not in catalog_cases, case_id
            priority = requirement["priority"]
            method, _, expected = plan_cases[priority][case_id]
            assert requirement["verification_method"].replace("_", " ") == method, case_id
            assert criterion["expected"] == expected, case_id
            catalog_cases[case_id] = requirement["id"]
    assert set(catalog_cases) == set().union(*plan_cases.values())

    scenarios = markdown_rows(plan, r"^\| MVP-\d{2} \|")
    scenario_ids = [row[0] for row in scenarios]
    assert scenario_ids == [f"MVP-{number:02d}" for number in range(1, 6)]
    with MANIFEST.open(encoding="utf-8", newline="") as source:
        manifest = list(csv.DictReader(source))
    assert all(None not in row and None not in row.values() for row in manifest)
    p0 = plan_cases["P0"]
    assert [row["id"] for row in manifest] == [*p0, *scenario_ids]
    original_gates = register_mappings()
    assert original_gates.keys() <= p0.keys()
    handoff = HANDOFF.read_text(encoding="utf-8")
    fixture_ids = set(re.findall(r"^\| `([A-Z]+)` \|", handoff, re.M))
    related = {}
    for row in manifest:
        case_id = row["id"]
        assert row["priority"] == "P0" and row["status"] == "pending", case_id
        assert row["product_entry_points"] and row["reusable_evidence"], case_id
        assert row["fixtures"] and set(row["fixtures"].split()) <= fixture_ids, case_id
        tracks = row["tracks"].split()
        assert tracks in (["local"], ["local", "https"], ["runner"]), case_id
        assert ("HTTPS" in row["fixtures"].split()) == ("https" in tracks), case_id
        assert ("RUNNER" in row["fixtures"].split()) == ("runner" in tracks), case_id
        assert all((EVIDENCE / path).is_file() for path in row["reusable_evidence"].split()), case_id
        assert row["register_gates"].split() == [*original_gates.get(case_id, []), "D12"], case_id
        if case_id in p0:
            assert row["requirement_id"] == catalog_cases[case_id], case_id
            assert (row["method"], row["original_fixture_action"], row["original_expected"]) == p0[case_id], case_id
            assert not (row["original_scenario_evidence"] or row["related_criteria"]), case_id
        else:
            _, action, evidence = scenarios[scenario_ids.index(case_id)]
            assert row["original_fixture_action"] == action and row["original_scenario_evidence"] == evidence, case_id
            assert not (row["requirement_id"] or row["method"] or row["original_expected"]), case_id
            criteria = row["related_criteria"].split()
            assert criteria and len(set(criteria)) == len(criteria) and set(criteria) <= p0.keys(), case_id
            assert set(re.findall(r"SG-R\d{3}-AC\d{2}", action)) <= set(criteria), case_id
            related[case_id] = set(criteria)

    seed_rows = markdown_rows(plan.split("## End-to-end acceptance", 1)[0], r"^\| [^|]+ \| .* \| .*MVP-")
    for _, _, references in seed_rows:
        for scenario in re.findall(r"MVP-\d{2}", references):
            assert set(re.findall(r"SG-R\d{3}-AC\d{2}", references)) <= related[scenario], scenario

    counts = Counter(row["tracks"] for row in manifest)
    print("54 requirements and 68 catalog/test-plan pairs agree by ID, priority, method, and expected result.")
    print(f"Manifest: {len(p0)} P0 cases, {len(scenarios)} MVP scenarios, 12 open gates, {dict(counts)}. All pending.")


if __name__ == "__main__":
    main()
