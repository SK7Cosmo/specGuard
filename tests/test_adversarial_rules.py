"""Expected outcomes transcribed from TEST_PLAN.md and the SG-04R D02 matrix."""

import hashlib
import unittest
from dataclasses import FrozenInstanceError, asdict, replace
from decimal import Decimal, localcontext
from types import MappingProxyType

from specguard.adversarial_rules import (
    Bound,
    CombinedFieldViolation,
    ConfirmedRule,
    DocumentedFailure,
    FieldRule,
    NumericRule,
    Transition,
    WorkflowRule,
    approve_case,
    edit_draft,
    generate_cases,
    link_case_test,
)
from specguard.baseline import stage_baseline
from specguard.domain import RevisionRef
from specguard.git_snapshot import Snapshot, SnapshotLocation
from specguard.specification import SpecFormat, stage_specification
from specguard.static_analysis import analyze_staged_snapshot, review_candidate

TEST_PATH = "tests/test_discount.py"
TEST_SOURCE = (
    b'raise RuntimeError("This synthetic source must never execute")\n'
    b'def test_discount():\n    """SG-R024-AC01"""\n    pass\n'
    b"def helper():\n    pass\n"
)
CRITERIA = (
    ("SG-R024", ("SG-R024-AC01",)),
    ("SG-R025", ("SG-R025-AC01",)),
    ("SG-R026", ("SG-R026-AC01", "SG-R026-AC02")),
)
MARKDOWN = "".join(
    f"## {requirement}\nSynthetic requirement.\n"
    + "".join(f"### {criterion}\nExplicit fixture outcome.\n" for criterion in criteria)
    for requirement, criteria in CRITERIA
).encode()
YAML = b"""schema_version: 1
requirements:
  - id: SG-R024
    feature: Synthetic
    type: functional
    description: Integer ceiling
    priority: P0
    acceptance_criteria:
      - id: SG-R024-AC01
        expected: Accept at or below 100 and reject above 100.
    verification_method: automated_test
    sources: []
    depends_on: []
"""


def baseline(format_=SpecFormat.MARKDOWN, *, audit="fixtures", moved=False):
    data = b"\n" + TEST_SOURCE if moved else TEST_SOURCE
    oid = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    commit, tree = ("a", "b") if moved else ("c", "d")
    location = SnapshotLocation(
        commit * 40, tree * 40, TEST_PATH, oid, "100644", len(data)
    )
    snapshot = Snapshot(
        location.commit,
        location.tree,
        MappingProxyType({TEST_PATH: location}),
        MappingProxyType({oid: data}),
        frozenset(),
    )
    spec = stage_specification(
        MARKDOWN if format_ == SpecFormat.MARKDOWN else YAML, format_
    )
    return stage_baseline(audit, spec, snapshot)


def confirmed(baseline_, name, criterion, definition, traces=()):
    return ConfirmedRule(
        RevisionRef(baseline_.audit_id, baseline_.id, name, 1),
        baseline_.criterion_ref(criterion),
        definition,
        reviewer="Rule reviewer",
        rationale="Checked against the source criterion",
        trace_links=traces,
    )


class AdversarialRulesTests(unittest.TestCase):
    def setUp(self):
        self.baseline = baseline()

    def rule(self, name, number, definition):
        return confirmed(self.baseline, name, f"SG-R0{number}", definition)

    def assert_numeric(self, rule, values):
        result = generate_cases(self.baseline, (rule,))
        self.assertEqual(result.diagnostics, ())
        self.assertEqual(
            [
                (str(case.inputs[0][1]), case.condition, case.expected)
                for case in result.drafts
            ],
            values,
        )
        for case in result.drafts:
            self.assertEqual(case.rules, (rule,))
            self.assertEqual(case.criterion, rule.criterion)
            self.assertEqual(case.state, "draft")
        self.assertEqual(len({case.revision for case in result.drafts}), len(values))

    def test_original_numeric_boundaries_and_joint_bounds(self):
        cases = (
            (
                NumericRule(
                    "discount", "integer", "accept", "reject", upper=Bound(100, True)
                ),
                [
                    ("99", "valid", "accept"),
                    ("100", "valid", "accept"),
                    ("101", "bound-violation", "reject"),
                ],
            ),
            (
                NumericRule(
                    "price",
                    "decimal",
                    "accept",
                    "reject",
                    lower=Bound("2.50", False),
                    step="0.01",
                    precision=2,
                ),
                [
                    ("2.49", "bound-violation", "reject"),
                    ("2.50", "bound-violation", "reject"),
                    ("2.51", "valid", "accept"),
                ],
            ),
            (
                NumericRule(
                    "items",
                    "integer",
                    "accept",
                    "reject",
                    lower=Bound(2, True),
                    upper=Bound(4, False),
                ),
                [
                    ("1", "bound-violation", "reject"),
                    ("2", "valid", "accept"),
                    ("3", "valid", "accept"),
                    ("4", "bound-violation", "reject"),
                    ("5", "bound-violation", "reject"),
                ],
            ),
            (
                NumericRule(
                    "total",
                    "decimal",
                    "accept",
                    "reject",
                    lower=Bound("0.10", False),
                    upper=Bound("0.12", True),
                    step="0.01",
                    precision=2,
                ),
                [
                    ("0.09", "bound-violation", "reject"),
                    ("0.10", "bound-violation", "reject"),
                    ("0.11", "valid", "accept"),
                    ("0.12", "valid", "accept"),
                    ("0.13", "bound-violation", "reject"),
                ],
            ),
            (
                NumericRule(
                    "exact",
                    "decimal",
                    "accept",
                    "reject",
                    upper=Bound("99999999999999999999999999.999999999999", True),
                    step="0.000000000001",
                    precision=12,
                ),
                [
                    ("99999999999999999999999999.999999999998", "valid", "accept"),
                    ("99999999999999999999999999.999999999999", "valid", "accept"),
                    (
                        "100000000000000000000000000.000000000000",
                        "bound-violation",
                        "reject",
                    ),
                ],
            ),
        )
        with localcontext() as context:
            context.prec = 2
            for definition, expected in cases:
                with self.subTest(field=definition.field):
                    self.assert_numeric(
                        self.rule("numeric", "24-AC01", definition), expected
                    )

    def test_contradictory_undeclared_and_nonexact_numeric_rules_emit_no_drafts(self):
        valid = NumericRule(
            "items",
            "decimal",
            "accept",
            "reject",
            lower=Bound("0.10", False),
            upper=Bound("0.12", False),
            step="0.01",
            precision=2,
        )
        cases = (
            (replace(valid, upper=Bound("0.11", False)), "contradictory-domain"),
            (replace(valid, upper=Bound("0.00", True)), "contradictory-domain"),
            (replace(valid, precision=None), "missing-precision"),
            (replace(valid, step=None), "missing-step"),
            (replace(valid, step="0.001"), "invalid-step"),
            (replace(valid, lower=Bound(0.1, True)), "invalid-bound"),
            (replace(valid, upper=Bound("NaN", True)), "invalid-bound"),
            (replace(valid, upper=Bound("0.1201", True)), "invalid-bound"),
            (replace(valid, violation_outcome=" "), "missing-outcome"),
        )
        for definition, code in cases:
            with self.subTest(code=code, definition=definition):
                result = generate_cases(
                    self.baseline, (self.rule("numeric", "24-AC01", definition),)
                )
                self.assertEqual(result.drafts, ())
                self.assertEqual([issue.code for issue in result.diagnostics], [code])

    def test_original_required_fields_and_impossible_isolated_violations(self):
        for field, example, outside in (
            ("tier", "free", "gold"),
            ("region", "east", "north"),
        ):
            rule = self.rule(
                field,
                "25-AC01",
                FieldRule(
                    field,
                    "string",
                    True,
                    example,
                    "accepted",
                    allowed_values=(example,),
                    missing_outcome="required",
                    wrong_type_example=7,
                    wrong_type_outcome="string required",
                    out_of_domain_example=outside,
                    out_of_domain_outcome="unknown value",
                ),
            )
            result = generate_cases(self.baseline, (rule,))
            self.assertEqual(result.diagnostics, ())
            self.assertEqual(
                [
                    (case.condition, case.inputs, case.expected)
                    for case in result.drafts
                ],
                [
                    ("valid", ((field, example),), "accepted"),
                    ("missing", (), "required"),
                    ("wrong-type", ((field, 7),), "string required"),
                    ("out-of-domain", ((field, outside),), "unknown value"),
                ],
            )
            self.assertTrue(
                all(case.criterion == rule.criterion for case in result.drafts)
            )

        flag = self.rule(
            "flag",
            "25-AC01",
            FieldRule(
                "active",
                "boolean",
                False,
                True,
                "accept",
                allowed_values=(False, True),
                wrong_type_example=1,
                wrong_type_outcome="boolean required",
            ),
        )
        result = generate_cases(self.baseline, (flag,))
        self.assertEqual(
            [(case.condition, case.inputs, case.expected) for case in result.drafts],
            [
                ("valid", (("active", True),), "accept"),
                ("wrong-type", (("active", 1),), "boolean required"),
            ],
        )
        self.assertEqual(
            [(issue.code, issue.condition) for issue in result.diagnostics],
            [("inapplicable", "missing"), ("inapplicable", "out-of-domain")],
        )
        empty = replace(flag, definition=replace(flag.definition, allowed_values=()))
        invalid = generate_cases(self.baseline, (empty,))
        self.assertEqual(invalid.drafts, ())
        self.assertEqual(invalid.diagnostics[0].code, "contradictory-domain")

    def test_combined_field_violation_has_explicit_outcome_and_isolated_controls(self):
        tier = self.rule(
            "tier",
            "25-AC01",
            FieldRule(
                "tier",
                "string",
                True,
                "basic",
                "accepted",
                allowed_values=("basic",),
                missing_outcome="tier required",
                wrong_type_example=False,
                wrong_type_outcome="tier type",
                out_of_domain_example="unknown",
                out_of_domain_outcome="tier domain",
            ),
        )
        count = self.rule(
            "count",
            "25-AC01",
            FieldRule(
                "count",
                "integer",
                True,
                1,
                "accepted",
                missing_outcome="count required",
                wrong_type_example="1",
                wrong_type_outcome="count type",
            ),
        )
        combined = self.rule(
            "combined",
            "25-AC01",
            CombinedFieldViolation(
                (("tier", "out-of-domain"), ("count", "missing")),
                "both inputs rejected",
            ),
        )
        unrelated = self.rule(
            "other",
            "25-AC01",
            FieldRule(
                "other",
                "boolean",
                False,
                True,
                "other accepted",
                wrong_type_example="true",
                wrong_type_outcome="boolean required",
            ),
        )
        result = generate_cases(self.baseline, (tier, count, combined, unrelated))
        self.assertEqual(
            result, generate_cases(self.baseline, (combined, unrelated, count, tier))
        )
        self.assertEqual(
            [
                (
                    case.rules[0].revision.object_id,
                    case.condition,
                    case.inputs,
                    case.expected,
                )
                for case in result.drafts
            ],
            [
                (
                    "combined",
                    "combined-violation",
                    (("tier", "unknown"),),
                    "both inputs rejected",
                ),
                ("count", "valid", (("count", 1), ("tier", "basic")), "accepted"),
                ("count", "missing", (("tier", "basic"),), "count required"),
                (
                    "count",
                    "wrong-type",
                    (("count", "1"), ("tier", "basic")),
                    "count type",
                ),
                ("other", "valid", (("other", True),), "other accepted"),
                ("other", "wrong-type", (("other", "true"),), "boolean required"),
                ("tier", "valid", (("count", 1), ("tier", "basic")), "accepted"),
                ("tier", "missing", (("count", 1),), "tier required"),
                ("tier", "wrong-type", (("count", 1), ("tier", False)), "tier type"),
                (
                    "tier",
                    "out-of-domain",
                    (("count", 1), ("tier", "unknown")),
                    "tier domain",
                ),
            ],
        )
        by_condition = {
            (case.rules[0].revision.object_id, case.condition): case
            for case in result.drafts
        }
        case = by_condition["combined", "combined-violation"]
        self.assertEqual(
            (case.inputs, case.expected),
            ((("tier", "unknown"),), "both inputs rejected"),
        )
        self.assertEqual(case.rules, (combined, count, tier))
        self.assertEqual(
            by_condition["tier", "out-of-domain"].inputs,
            (("count", 1), ("tier", "unknown")),
        )
        self.assertEqual(by_condition["count", "missing"].inputs, (("tier", "basic"),))
        self.assertEqual(by_condition["other", "valid"].inputs, (("other", True),))
        standalone = generate_cases(self.baseline, (tier, count))
        self.assertEqual(
            [case.inputs for case in standalone.drafts if case.condition == "valid"],
            [(("count", 1),), (("tier", "basic"),)],
        )
        disagree = replace(
            combined,
            revision=replace(combined.revision, object_id="disagree"),
            definition=replace(combined.definition, expected="different response"),
        )
        conflict = generate_cases(self.baseline, (tier, count, combined, disagree))
        self.assertNotIn(
            "combined-violation", [case.condition for case in conflict.drafts]
        )
        self.assertEqual(
            [
                diagnostic.rule.object_id
                for diagnostic in conflict.diagnostics
                if diagnostic.code == "conflicting-rule"
            ],
            ["combined", "disagree"],
        )
        for changed, code in (
            (replace(combined.definition, expected=None), "missing-outcome"),
            (
                replace(
                    combined.definition,
                    violations=(("tier", "missing"), ("count", "out-of-domain")),
                ),
                "inapplicable",
            ),
            (
                replace(
                    combined.definition,
                    violations=(("tier", "missing"), ("tier", "wrong-type")),
                ),
                "ambiguous-rule",
            ),
        ):
            issue = generate_cases(
                self.baseline, (tier, count, replace(combined, definition=changed))
            )
            self.assertNotIn(
                "combined-violation", [case.condition for case in issue.drafts]
            )
            self.assertIn(code, [diagnostic.code for diagnostic in issue.diagnostics])

    def test_combined_conflicts_use_the_emitted_setup_across_groups(self):
        # A valid smaller record may also be a larger record with a missing
        # field. Keep those outcomes compatible in the combined-only controls.
        def field(name, missing="accept"):
            return self.rule(
                name,
                "25-AC01",
                FieldRule(
                    name,
                    "integer",
                    True,
                    1,
                    "accept",
                    missing_outcome=missing,
                    wrong_type_example="bad",
                    wrong_type_outcome="integer required",
                ),
            )

        def combined(name, fields, expected):
            return self.rule(name, "25-AC01", CombinedFieldViolation(fields, expected))

        a, b, c = (field(name) for name in "abc")
        d = field("d", "d required")
        ab = combined("ab", (("a", "missing"), ("b", "missing")), "missing fields")
        abc = combined(
            "abc", (("a", "missing"), ("b", "missing"), ("c", "missing")), "all missing"
        )
        bc = combined("bc", (("b", "missing"), ("c", "missing")), "missing fields")
        distinct = combined(
            "distinct",
            (("a", "missing"), ("b", "missing"), ("c", "wrong-type")),
            "invalid c",
        )
        null = replace(
            d,
            revision=replace(d.revision, object_id="null"),
            definition=replace(d.definition, field="null", wrong_type_example=None),
        )
        empty = replace(
            d,
            revision=replace(d.revision, object_id="empty"),
            definition=replace(d.definition, field="empty", allowed_values=()),
        )
        impossible = combined(
            "impossible", (("a", "out-of-domain"), ("b", "missing")), "unreachable"
        )

        def generate(*rules):
            result = generate_cases(self.baseline, rules)
            self.assertEqual(result, generate_cases(self.baseline, reversed(rules)))
            return result

        def combined_drafts(result):
            return [
                case for case in result.drafts if case.condition == "combined-violation"
            ]

        def conflicts(result):
            return [
                issue.rule.object_id
                for issue in result.diagnostics
                if issue.code == "conflicting-rule"
            ]

        with self.subTest("nested and overlapping groups disagree"):
            result = generate(a, b, c, ab, abc, bc, distinct, impossible, null, empty)
            approvals = [
                approve_case(
                    self.baseline, case, reviewer="Approver", rationale="Checked"
                )
                for case in combined_drafts(result)
            ]
            self.assertEqual(
                [(case.draft.inputs, case.expected) for case in approvals],
                [((("c", "bad"),), "invalid c")],
            )
            self.assertEqual(conflicts(result), ["ab", "abc", "bc"])
            self.assertTrue(
                {
                    ("impossible", "inapplicable", "out-of-domain"),
                    ("null", "invalid-example", "wrong-type"),
                    ("empty", "contradictory-domain", None),
                }.issubset(
                    {
                        (issue.rule.object_id, issue.code, issue.condition)
                        for issue in result.diagnostics
                    }
                )
            )

        with self.subTest("different groups agree and keep all contributors"):
            agreed = replace(
                abc, definition=replace(abc.definition, expected="missing fields")
            )
            result = generate(a, b, c, ab, agreed, bc, distinct)
            self.assertEqual(conflicts(result), [])
            cases = combined_drafts(result)
            self.assertEqual(
                [(case.inputs, case.expected, case.rules) for case in cases],
                [
                    ((), "missing fields", (ab, a, b)),
                    ((), "missing fields", (agreed, a, b, c)),
                    ((), "missing fields", (bc, b, c)),
                    ((("c", "bad"),), "invalid c", (distinct, a, b, c)),
                ],
            )
            self.assertEqual(len({case.revision for case in cases}), 4)

        with self.subTest("combined and isolated claims share the same setup"):
            result = generate(a, b, d, ab)
            self.assertFalse(any(case.inputs == () for case in result.drafts))
            self.assertEqual(conflicts(result), ["ab", "d"])
            self.assertTrue(
                any(
                    case.rules == (d,) and case.inputs == (("d", 1),)
                    for case in result.drafts
                )
            )

        with self.subTest("isolated claims share the same setup"):
            result = generate(a, field("b", "b required"))
            self.assertFalse(any(case.inputs == () for case in result.drafts))
            self.assertEqual(conflicts(result), ["a", "b"])

    def test_decimal_field_inputs_cannot_share_identity_with_string_inputs(self):
        field = FieldRule(
            "count",
            "integer",
            False,
            1,
            "accepted",
            wrong_type_example=Decimal("2.50"),
            wrong_type_outcome="integer required",
        )
        exact = self.rule("count", "25-AC01", field)
        textual = replace(exact, definition=replace(field, wrong_type_example="2.50"))
        (decimal_case,) = [
            case
            for case in generate_cases(self.baseline, (exact,)).drafts
            if case.condition == "wrong-type"
        ]
        (string_case,) = [
            case
            for case in generate_cases(self.baseline, (textual,)).drafts
            if case.condition == "wrong-type"
        ]
        self.assertNotEqual(decimal_case.revision, string_case.revision)
        self.assertIs(type(decimal_case.inputs[0][1]), Decimal)
        self.assertIs(type(string_case.inputs[0][1]), str)

    def test_original_workflows_and_documented_failure(self):
        for initial, reviewed, final, action in (
            ("submitted", "reviewed", "paid", "pay"),
            ("opened", "authorized", "shipped", "ship"),
        ):
            rule = self.rule(
                "flow",
                "26-AC01",
                WorkflowRule(
                    (initial, reviewed, final),
                    (
                        Transition(
                            "review", initial, reviewed, True, "review recorded"
                        ),
                        Transition(action, reviewed, final, True, "completed"),
                        Transition(action, initial, final, False, "review required"),
                    ),
                ),
            )
            result = generate_cases(self.baseline, (rule,))
            self.assertEqual(result.diagnostics, ())
            self.assertEqual(
                [
                    (case.condition, dict(case.inputs), case.expected)
                    for case in result.drafts
                ],
                [
                    (
                        "allowed-transition",
                        {"action": "review", "from": initial, "to": reviewed},
                        "review recorded",
                    ),
                    (
                        "allowed-transition",
                        {"action": action, "from": reviewed, "to": final},
                        "completed",
                    ),
                    (
                        "rejected-transition",
                        {"action": action, "from": initial, "to": final},
                        "review required",
                    ),
                ],
            )
            self.assertTrue(
                all(case.criterion == rule.criterion for case in result.drafts)
            )
        timeout = self.rule(
            "timeout",
            "26-AC02",
            DocumentedFailure(
                "timeout",
                "fixture dependency exceeds declared timeout",
                "timeout notice",
            ),
        )
        prose = self.rule("prose", "26-AC02", "Something may go wrong")
        unspecified = self.rule(
            "unspecified",
            "26-AC02",
            DocumentedFailure("offline", "dependency unavailable", None),
        )
        result = generate_cases(self.baseline, (timeout, unspecified, prose))
        self.assertEqual(
            [
                (
                    case.condition,
                    dict(case.inputs),
                    case.expected,
                    case.criterion,
                    case.state,
                )
                for case in result.drafts
            ],
            [
                (
                    "documented-failure",
                    {
                        "condition": "timeout",
                        "trigger": "fixture dependency exceeds declared timeout",
                    },
                    "timeout notice",
                    timeout.criterion,
                    "draft",
                )
            ],
        )
        self.assertEqual(
            [(issue.rule.object_id, issue.code) for issue in result.diagnostics],
            [("prose", "unsupported-rule"), ("unspecified", "missing-outcome")],
        )

    def test_overlap_conflicts_withhold_outcomes_and_stale_rules_are_rejected(self):
        first = self.rule(
            "first",
            "24-AC01",
            NumericRule("total", "integer", "okay", "reject", upper=Bound(10, True)),
        )
        second = replace(
            first,
            revision=replace(first.revision, object_id="second"),
            definition=replace(
                first.definition, valid_outcome="other", upper=Bound(50, True)
            ),
        )
        result = generate_cases(self.baseline, (second, first))
        self.assertEqual(result.drafts, ())
        self.assertEqual(
            [(issue.rule.object_id, issue.code) for issue in result.diagnostics],
            [("first", "conflicting-rule"), ("second", "conflicting-rule")],
        )
        disjoint = replace(
            second,
            definition=NumericRule(
                "total",
                "integer",
                "okay",
                "reject",
                lower=Bound(11, True),
            ),
        )
        same_rule = replace(second, definition=first.definition)
        self.assertEqual(
            [
                issue.code
                for issue in generate_cases(
                    self.baseline, (first, disjoint)
                ).diagnostics
            ],
            ["contradictory-domain", "contradictory-domain"],
        )
        self.assertEqual(
            generate_cases(self.baseline, (first, same_rule)).diagnostics, ()
        )
        stale = replace(first, criterion=replace(first.criterion, revision=2))
        result = generate_cases(self.baseline, (stale,))
        self.assertEqual(result.drafts, ())
        self.assertEqual(result.diagnostics[0].code, "stale-revision")
        first = self.rule(
            "first",
            "26-AC01",
            WorkflowRule(
                ("a", "b"),
                (Transition("go", "a", "b", True, "allow"),),
            ),
        )
        second = self.rule(
            "second",
            "26-AC01",
            WorkflowRule(
                ("a", "b"),
                (Transition("go", "a", "b", False, "deny"),),
            ),
        )
        self.assertEqual(generate_cases(self.baseline, (first, second)).drafts, ())
        undeclared = replace(
            first,
            definition=replace(
                first.definition,
                transitions=(Transition("go", "a", "unknown", False, "explicit"),),
            ),
        )
        self.assertEqual(
            generate_cases(self.baseline, (undeclared,)).diagnostics[0].code,
            "undeclared-state",
        )
        failure = self.rule(
            "timeout", "26-AC02", DocumentedFailure("timeout", "same setup", "retry")
        )
        conflicting = self.rule(
            "reset", "26-AC02", DocumentedFailure("reset", "same setup", "stop")
        )
        other = self.rule(
            "other",
            "26-AC02",
            DocumentedFailure("unavailable", "different setup", "pause"),
        )
        result = generate_cases(self.baseline, (failure, conflicting, other))
        self.assertEqual(
            [(case.rules[0], case.expected) for case in result.drafts],
            [(other, "pause")],
        )
        self.assertEqual(
            [issue.code for issue in result.diagnostics],
            ["conflicting-rule", "conflicting-rule"],
        )

    def test_review_and_test_reference_are_scoped_and_keep_exact_provenance(self):
        for format_ in (SpecFormat.MARKDOWN, SpecFormat.YAML):
            with self.subTest(format_=format_):
                staged = baseline(format_)
                report = analyze_staged_snapshot(staged)
                self.assertEqual(len(report.candidates), 1)
                candidate = report.candidates[0]
                trace = review_candidate(
                    report,
                    candidate.id,
                    "confirmed",
                    reviewer="Trace reviewer",
                    rationale="Inspected",
                )
                rule = confirmed(
                    staged,
                    "ceiling",
                    "SG-R024-AC01",
                    NumericRule(
                        "discount",
                        "integer",
                        "accept",
                        "reject",
                        upper=Bound(100, True),
                    ),
                    (trace,),
                )
                result = generate_cases(staged, (rule,), analysis=report)
                self.assertEqual(
                    result, generate_cases(staged, (rule,), analysis=report)
                )
                self.assertEqual(result.diagnostics, ())
                self.assertEqual(
                    [case.inputs for case in result.drafts],
                    [(("discount", 99),), (("discount", 100),), (("discount", 101),)],
                )
                draft, untouched, _ = result.drafts
                self.assertEqual(draft.criterion, staged.criterion_ref("SG-R024-AC01"))
                self.assertEqual(draft.requirement, staged.requirement_ref("SG-R024"))
                self.assertEqual(draft.trace_links, (trace,))
                self.assertEqual(
                    (trace.artifact.span.source.path, trace.artifact.span.line),
                    (TEST_PATH, 2),
                )
                self.assertEqual(
                    trace.artifact.span.source.commit, staged.snapshot.commit
                )
                self.assertEqual(trace.signal_span.line, 3)
                edited = edit_draft(
                    staged,
                    draft,
                    "accept with reviewed response",
                    reviewer="Case reviewer",
                    rationale="Checked response",
                )
                approved = approve_case(
                    staged,
                    edited,
                    reviewer="Approver",
                    rationale="Confirmed against criterion",
                )
                self.assertEqual(
                    (draft.state, edited.state, approved.state, untouched.state),
                    ("draft", "draft", "approved", "draft"),
                )
                self.assertEqual(
                    (asdict(draft)["state"], asdict(approved)["state"]),
                    ("draft", "approved"),
                )
                self.assertEqual(edited.previous, draft)
                with self.assertRaises(FrozenInstanceError):
                    draft.expected = "changed"
                self.assertEqual(
                    (draft.expected, edited.expected, approved.expected),
                    (
                        "accept",
                        "accept with reviewed response",
                        "accept with reviewed response",
                    ),
                )
                self.assertEqual(
                    (edited.reviewer, approved.reviewer), ("Case reviewer", "Approver")
                )
                self.assertEqual(
                    approved.revision.revision, draft.revision.revision + 2
                )
                self.assertEqual(approved.criterion, draft.criterion)
                self.assertEqual(approved.trace_links, draft.trace_links)
                link = link_case_test(
                    staged,
                    report,
                    approved,
                    trace.artifact.id,
                    reviewer="Mapper",
                    rationale="Inspected reference",
                )
                self.assertEqual(
                    (link.case, link.test, link.criterion, link.reviewer),
                    (approved.revision, trace.artifact, draft.criterion, "Mapper"),
                )
                for unknown in (
                    "unknown",
                    next(item.id for item in report.artifacts if item.name == "helper"),
                ):
                    with self.assertRaises(ValueError):
                        link_case_test(
                            staged,
                            report,
                            approved,
                            unknown,
                            reviewer="Mapper",
                            rationale="Inspected",
                        )
                with self.assertRaises(ValueError):
                    link_case_test(
                        staged,
                        report,
                        untouched,
                        trace.artifact.id,
                        reviewer="Mapper",
                        rationale="Inspected",
                    )
                moved = baseline(format_, moved=True)
                with self.assertRaises(ValueError):
                    approve_case(moved, edited, reviewer="Approver", rationale="Stale")
                self.assertEqual(
                    generate_cases(moved, (rule,), analysis=report).diagnostics[0].code,
                    "stale-revision",
                )
                moved_report = analyze_staged_snapshot(moved)
                moved_trace = review_candidate(
                    moved_report,
                    moved_report.candidates[0].id,
                    "confirmed",
                    reviewer="Trace reviewer",
                    rationale="Inspected new location",
                )
                moved_rule = confirmed(
                    moved, "ceiling", "SG-R024-AC01", rule.definition, (moved_trace,)
                )
                moved_draft = generate_cases(
                    moved, (moved_rule,), analysis=moved_report
                ).drafts[0]
                self.assertNotEqual(moved_draft.revision, draft.revision)
                self.assertEqual(
                    (
                        draft.trace_links[0].artifact.span.line,
                        moved_draft.trace_links[0].artifact.span.line,
                    ),
                    (2, 3),
                )
                self.assertEqual(
                    moved_draft.trace_links[0].artifact.span.source.commit,
                    moved.snapshot.commit,
                )
                unconfirmed = replace(rule, trace_links=(candidate,))
                self.assertEqual(
                    generate_cases(staged, (unconfirmed,), analysis=report)
                    .diagnostics[0]
                    .code,
                    "invalid-trace",
                )
                self.assertEqual(
                    generate_cases(staged, (rule,)).diagnostics[0].code, "invalid-trace"
                )

    def test_review_branches_have_distinct_and_repeatable_references(self):
        staged = self.baseline
        report = analyze_staged_snapshot(staged)
        candidate = report.candidates[0]
        trace = review_candidate(
            report,
            candidate.id,
            "confirmed",
            reviewer="Trace reviewer",
            rationale="Inspected",
        )
        rule = confirmed(
            staged,
            "review-branches",
            "SG-R024-AC01",
            NumericRule(
                "discount", "integer", "accept", "reject", upper=Bound(100, True)
            ),
            (trace,),
        )

        def generate():
            return generate_cases(staged, (rule,), analysis=report)

        original = generate()
        draft, untouched, _ = original.drafts

        def edit(parent, outcome, reviewer="Editor"):
            return edit_draft(
                staged,
                parent,
                outcome,
                reviewer=reviewer,
                rationale="Inspected outcome",
            )

        def approve(parent, reviewer="Approver", rationale="Confirmed outcome"):
            return approve_case(staged, parent, reviewer=reviewer, rationale=rationale)

        def link(case):
            return link_case_test(
                staged,
                report,
                case,
                trace.artifact.id,
                reviewer="Mapper",
                rationale="Inspected test",
            )

        first = edit(draft, "response A")
        second = edit(draft, "response B")
        first_approval, second_approval = approve(first), approve(second)
        first_link, second_link = link(first_approval), link(second_approval)
        with self.subTest("sibling edits"):
            self.assertNotEqual(first.revision, second.revision)
            self.assertNotEqual(
                first.revision, edit(draft, first.expected, "Other editor").revision
            )
        with self.subTest("sibling approvals"):
            self.assertNotEqual(first_approval.revision, second_approval.revision)
            self.assertNotEqual(
                first_approval.revision, approve(first, "Other approver").revision
            )
            self.assertNotEqual(
                first_approval.revision,
                approve(first, rationale="Different rationale").revision,
            )
        with self.subTest("case-to-test identity"):
            self.assertNotEqual(first_link, second_link)
            outcomes = {
                case.revision: case.expected
                for case in (first_approval, second_approval)
            }
            self.assertEqual(
                [outcomes[first_link.case], outcomes[second_link.case]],
                ["response A", "response B"],
            )
        with self.subTest("approval and edit of the same predecessor"):
            self.assertNotEqual(first.revision, approve(draft).revision)
        with self.subTest("sequential edits with identical new payloads"):
            first_next, second_next = (
                edit(first, "response C"),
                edit(second, "response C"),
            )
            self.assertNotEqual(first_next.revision, second_next.revision)
            self.assertIs(first_next.previous, first)
            self.assertIs(second_next.previous, second)
            self.assertIs(first_next.previous.previous, draft)
            self.assertEqual(first_next.revision.revision, first.revision.revision + 1)
            self.assertIs(approve(first_next).draft, first_next)
        with self.subTest("replay, state and provenance"):
            self.assertEqual(edit(draft, "response A"), first)
            self.assertEqual(approve(first), first_approval)
            self.assertEqual(
                link(approve(edit(generate().drafts[0], "response A"))), first_link
            )
            self.assertEqual(generate(), original)
            self.assertEqual(
                (draft.state, first.state, first_approval.state, untouched.state),
                ("draft", "draft", "approved", "draft"),
            )
            self.assertEqual(
                (first.reviewer, first_approval.reviewer), ("Editor", "Approver")
            )
            self.assertEqual(
                (first.criterion, first.requirement, first.rules, first.trace_links),
                (draft.criterion, draft.requirement, draft.rules, draft.trace_links),
            )
            self.assertEqual(first_approval.criterion, draft.criterion)
            self.assertEqual(first_approval.trace_links, draft.trace_links)
            for record in (first, first_approval):
                self.assertEqual(record.revision.audit_id, draft.revision.audit_id)
                self.assertEqual(
                    record.revision.baseline_id, draft.revision.baseline_id
                )


if __name__ == "__main__":
    unittest.main()
