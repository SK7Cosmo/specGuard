"""Replay product boundary checks in a disposable, in-memory audit."""

import argparse
import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from specguard.adversarial_rules import (
    Bound,
    ConfirmedRule,
    FieldRule,
    NumericRule,
    generate_cases,
)
from specguard.baseline import stage_baseline
from specguard.domain import RevisionRef
from specguard.evidence import ControlledEvidenceVault, EvidenceStore, ReportOrigin
from specguard.git_snapshot import LocalGitRepository, Snapshot
from specguard.runner_contract import Invocation
from specguard.specification import AcceptedSpec, SpecFormat, stage_specification
from specguard.static_analysis import StaticAnalysis, analyze_staged_snapshot

REVISION = "3c04a45b9afe098b45c3ca04a758270be8013997"
AUDIT = "loan-api-compatibility"
PACKAGE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("git", type=Path)
    args = parser.parse_args()

    spec = stage_specification(
        (PACKAGE / "loan-api-specification.md").read_bytes(), SpecFormat.MARKDOWN
    )
    assert isinstance(spec, AcceptedSpec), spec
    criteria = [item.id for req in spec.requirements for item in req.criteria]
    assert len(spec.requirements) == 6 and len(set(criteria)) == 13

    snapshot = LocalGitRepository(
        args.repository.resolve(), args.git.resolve(), 15
    ).pin(REVISION)
    assert isinstance(snapshot, Snapshot), snapshot
    for path in snapshot.locations:
        assert not path.endswith((".xml", ".bundle"))
        content = snapshot.read(path)
        assert isinstance(content, bytes), path
        assert not re.search(rb"SG-R[0-9]{3}", content), path

    baseline = stage_baseline(AUDIT, spec, snapshot)
    analysis = analyze_staged_snapshot(baseline)
    assert isinstance(analysis, StaticAnalysis), analysis
    assert analysis.artifacts and not analysis.candidates

    rule_definitions = (
        (
            "SG-R904-AC01",
            NumericRule(
                "amount_usd",
                "integer",
                "Amount eligible",
                "Amount ineligible",
                lower=Bound(2000, True),
                upper=Bound(50000, True),
            ),
        ),
        (
            "SG-R901-AC02",
            FieldRule(
                "email",
                "string",
                True,
                "applicant@example.test",
                "Email accepted",
                missing_outcome="HTTP 422",
                wrong_type_example=99,
                wrong_type_outcome="HTTP 422",
            ),
        ),
    )
    rules = tuple(
        ConfirmedRule(
            RevisionRef(AUDIT, baseline.id, f"sample-rule-{index}", 1),
            baseline.criterion_ref(criterion),
            definition,
            "Compatibility fixture",
            "Rule read from the submitted product specification.",
        )
        for index, (criterion, definition) in enumerate(rule_definitions, 1)
    )
    generated = generate_cases(baseline, rules, analysis=analysis)
    assert {case.criterion.object_id for case in generated.drafts} == {
        criterion for criterion, _ in rule_definitions
    }, generated.diagnostics

    # The separate importer check has no effect on a primary audit.
    vault = ControlledEvidenceVault(AUDIT, EvidenceStore())
    report = vault.import_report(
        baseline,
        (PACKAGE / "loan-api-junit.xml").read_bytes(),
        key="loan-api-import-check",
        source="Independent pytest run",
        acquired_at=datetime.now(UTC),
        origin_required=True,
        origin=ReportOrigin(REVISION, spec.sha256, "loan-api-junit.xml"),
    )
    outcomes = Counter(result.outcome for result in report.results)
    assert outcomes == {"passed": 31, "failed": 3}
    assert all(not result.identity_withheld for result in report.results)
    assert report.origin_status == "matched"

    invocation = Invocation(
        "/opt/loan-api/bin/python",
        ("-B", "-m", "pytest", "-q", "--tb=short", "--junitxml=loan-api-junit.xml"),
    )
    print(
        json.dumps(
            {
                "revision": snapshot.commit,
                "tree": snapshot.tree,
                "spec_sha256": spec.sha256,
                "requirements": len(spec.requirements),
                "criteria": criteria,
                "static_coverage": analysis.coverage,
                "static_artifacts": len(analysis.artifacts),
                "static_notices": [
                    {"path": item.path, "reason": item.reason}
                    for item in analysis.notices
                ],
                "exact_id_candidates": len(analysis.candidates),
                "generation_drafts": len(generated.drafts),
                "generation_diagnostics": [
                    {"code": item.code, "condition": item.condition}
                    for item in generated.diagnostics
                ],
                "junit": {
                    kind: outcomes[kind]
                    for kind in ("passed", "failed", "skipped", "error")
                },
                "report_origin_status": report.origin_status,
                "guest_invocation_shape_valid": invocation.directory == ".",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
