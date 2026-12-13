"""Controlled, in-memory case design from reviewer-confirmed SG-05C rules."""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field, replace
from decimal import Decimal
from itertools import combinations
from typing import Literal

from .baseline import StagedBaseline
from .domain import RevisionRef, validate_reviewer_details
from .specification import CRITERION_ID
from .static_analysis import (
    TEST_KINDS,
    Artifact,
    StaticAnalysis,
    TraceLink,
    manual_link,
    review_candidate,
)

type Primitive = str | bool | int | Decimal
type Inputs = tuple[tuple[str, Primitive], ...]
type FieldViolation = Literal["missing", "wrong-type", "out-of-domain"]

_FIELD_TYPES = {"string": str, "boolean": bool, "integer": int, "decimal": Decimal}
_FIELD_VIOLATIONS = ("missing", "wrong-type", "out-of-domain")
_DECIMAL_LITERAL = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")
_MAX_DIGITS = 38
_MAX_PRECISION = 12


@dataclass(frozen=True)
class Bound:
    value: int | str
    inclusive: bool


@dataclass(frozen=True)
class NumericRule:
    field: str
    kind: Literal["integer", "decimal"]
    valid_outcome: str | None
    violation_outcome: str | None
    lower: Bound | None = None
    upper: Bound | None = None
    step: int | str | None = None
    precision: int | None = None


@dataclass(frozen=True)
class FieldRule:
    field: str
    kind: Literal["string", "boolean", "integer", "decimal"]
    required: bool
    valid_example: Primitive
    valid_outcome: str | None
    allowed_values: tuple[Primitive, ...] | None = None
    missing_outcome: str | None = None
    wrong_type_example: Primitive | None = None
    wrong_type_outcome: str | None = None
    out_of_domain_example: Primitive | None = None
    out_of_domain_outcome: str | None = None


@dataclass(frozen=True)
class CombinedFieldViolation:
    violations: tuple[tuple[str, FieldViolation], ...]
    expected: str | None


@dataclass(frozen=True)
class Transition:
    action: str
    source: str
    destination: str
    allowed: bool
    expected: str | None


@dataclass(frozen=True)
class WorkflowRule:
    states: tuple[str, ...]
    transitions: tuple[Transition, ...]


@dataclass(frozen=True)
class DocumentedFailure:
    condition: str
    trigger: str
    expected: str | None


type RuleDefinition = (
    NumericRule | FieldRule | CombinedFieldViolation | WorkflowRule | DocumentedFailure
)


@dataclass(frozen=True)
class ConfirmedRule:
    revision: RevisionRef
    criterion: RevisionRef
    definition: RuleDefinition = field(repr=False)
    reviewer: str = field(repr=False)
    rationale: str = field(repr=False)
    trace_links: tuple[TraceLink, ...] = ()


@dataclass(frozen=True)
class DraftCase:
    revision: RevisionRef
    criterion: RevisionRef
    requirement: RevisionRef
    rules: tuple[ConfirmedRule, ...]
    condition: str
    inputs: Inputs = field(repr=False)
    expected: str = field(repr=False)
    trace_links: tuple[TraceLink, ...]
    reviewer: str | None = field(default=None, repr=False)
    rationale: str | None = field(default=None, repr=False)
    previous: DraftCase | None = field(default=None, repr=False)
    state: Literal["draft"] = field(default="draft", init=False)


@dataclass(frozen=True)
class ApprovedCase:
    revision: RevisionRef
    draft: DraftCase
    reviewer: str = field(repr=False)
    rationale: str = field(repr=False)
    state: Literal["approved"] = field(default="approved", init=False)

    @property
    def criterion(self) -> RevisionRef:
        return self.draft.criterion

    @property
    def expected(self) -> str:
        return self.draft.expected

    @property
    def trace_links(self) -> tuple[TraceLink, ...]:
        return self.draft.trace_links


@dataclass(frozen=True)
class CaseTestLink:
    case: RevisionRef
    criterion: RevisionRef
    test: Artifact
    analyzer_version: str
    reviewer: str = field(repr=False)
    rationale: str = field(repr=False)


@dataclass(frozen=True)
class RuleDiagnostic:
    rule: RevisionRef
    code: str
    condition: str | None = None


@dataclass(frozen=True)
class Generation:
    drafts: tuple[DraftCase, ...]
    diagnostics: tuple[RuleDiagnostic, ...]


class _Invalid(ValueError):
    def __init__(self, code: str, condition: str | None = None):
        super().__init__(code)
        self.code = code
        self.condition = condition


@dataclass(frozen=True)
class _Sample:
    condition: str
    inputs: Inputs
    expected: str


@dataclass(frozen=True)
class _Interval:
    lower: int | None
    upper: int | None
    precision: int

    def admits(self, value: int) -> bool:
        return (self.lower is None or self.lower <= value) and (
            self.upper is None or value <= self.upper
        )


@dataclass(frozen=True)
class _Prepared:
    rule: ConfirmedRule
    samples: tuple[_Sample, ...]
    inapplicable: tuple[str, ...] = ()
    interval: _Interval | None = None


def _text(value) -> bool:
    return type(value) is str and bool(value.strip())


def _outcome(value, condition: str) -> str:
    if not _text(value):
        raise _Invalid("missing-outcome", condition)
    return value


def _decimal_parts(value: Decimal) -> tuple[int, int]:
    sign, digits, exponent = value.as_tuple()
    return (-1 if sign else 1) * int("".join(map(str, digits))), exponent


def _valid_decimal(value: Decimal) -> bool:
    if not value.is_finite():
        return False
    parts = value.as_tuple()
    return len(parts.digits) <= _MAX_DIGITS and -_MAX_PRECISION <= parts.exponent <= 0


def _primitive(value) -> bool:
    if type(value) is Decimal:
        return _valid_decimal(value)
    if type(value) is int:
        return abs(value) < 10**_MAX_DIGITS
    return type(value) in (str, bool)


def _ticks(value, kind: str, precision: int, code: str) -> int:
    if kind == "integer":
        if type(value) is int and _primitive(value):
            return value
        raise _Invalid(code)
    if type(value) is not str or not _DECIMAL_LITERAL.fullmatch(value):
        raise _Invalid(code)
    decimal = Decimal(value)
    if not _valid_decimal(decimal):
        raise _Invalid(code)
    coefficient, exponent = _decimal_parts(decimal)
    scale = precision + exponent
    if scale < 0:
        coefficient, remainder = divmod(coefficient, 10**-scale)
        if remainder:
            raise _Invalid(code)
        return coefficient
    return coefficient * 10**scale


def _numeric(rule: ConfirmedRule, definition: NumericRule) -> _Prepared:
    kind = definition.kind
    if kind == "integer":
        if definition.precision is not None:
            raise _Invalid("invalid-precision")
        if definition.step is not None and (
            type(definition.step) is not int or definition.step != 1
        ):
            raise _Invalid("invalid-step")
        precision, step = 0, 1
    elif kind == "decimal":
        precision = definition.precision
        if precision is None:
            raise _Invalid("missing-precision")
        if type(precision) is not int or not 0 <= precision <= _MAX_PRECISION:
            raise _Invalid("invalid-precision")
        if definition.step is None:
            raise _Invalid("missing-step")
        step = _ticks(definition.step, kind, precision, "invalid-step")
        if step <= 0:
            raise _Invalid("invalid-step")
    else:
        raise _Invalid("unsupported-domain")

    values = []
    endpoints = []
    for bound, shift in ((definition.lower, 1), (definition.upper, -1)):
        if bound is None:
            endpoints.append(None)
            continue
        if type(bound) is not Bound or type(bound.inclusive) is not bool:
            raise _Invalid("invalid-bound")
        value = _ticks(bound.value, kind, precision, "invalid-bound")
        endpoints.append(value if bound.inclusive else value + shift)
        values.extend((value - step, value, value + step))
    if not values:
        raise _Invalid("missing-bound")
    lower, upper = endpoints
    if lower is not None and upper is not None and lower > upper:
        raise _Invalid("contradictory-domain")
    interval = _Interval(lower, upper, precision)
    valid = _outcome(definition.valid_outcome, "valid")
    rejected = _outcome(definition.violation_outcome, "bound-violation")
    samples = []
    for ticks in sorted(set(values)):
        value = ticks
        if kind == "decimal":
            digits = tuple(map(int, str(abs(ticks))))
            value = Decimal((int(ticks < 0), digits, -precision))
        condition, expected = (
            ("valid", valid)
            if interval.admits(ticks)
            else ("bound-violation", rejected)
        )
        samples.append(_Sample(condition, ((definition.field, value),), expected))
    return _Prepared(rule, tuple(samples), interval=interval)


def numeric_rule_key(rule: ConfirmedRule) -> tuple | None:
    """Compare valid numeric rules using their exact domain and planned cases."""
    definition = rule.definition
    if type(definition) is not NumericRule:
        return None
    try:
        prepared = _prepare(rule)
    except _Invalid:
        return None
    return (
        definition.field,
        definition.kind,
        definition.valid_outcome,
        definition.violation_outcome,
        prepared.interval,
        prepared.samples,
    )


def _field(rule: ConfirmedRule, definition: FieldRule) -> _Prepared:
    if type(definition.kind) is not str or definition.kind not in _FIELD_TYPES:
        raise _Invalid("unsupported-domain")
    kind = _FIELD_TYPES[definition.kind]
    if type(definition.required) is not bool:
        raise _Invalid("invalid-required-status")
    allowed = definition.allowed_values
    if allowed is not None:
        if type(allowed) is not tuple or any(
            type(value) is not kind or not _primitive(value) for value in allowed
        ):
            raise _Invalid("invalid-allowed-values")
        if not allowed:
            raise _Invalid("contradictory-domain")
    example = definition.valid_example
    if (
        type(example) is not kind
        or not _primitive(example)
        or (allowed is not None and example not in allowed)
    ):
        raise _Invalid("invalid-example", "valid")
    field_name = definition.field
    samples = [
        _Sample(
            "valid",
            ((field_name, example),),
            _outcome(definition.valid_outcome, "valid"),
        )
    ]
    inapplicable = []
    if definition.required:
        samples.append(
            _Sample("missing", (), _outcome(definition.missing_outcome, "missing"))
        )
    else:
        inapplicable.append("missing")
    wrong = definition.wrong_type_example
    if not _primitive(wrong) or type(wrong) is kind:
        raise _Invalid("invalid-example", "wrong-type")
    samples.append(
        _Sample(
            "wrong-type",
            ((field_name, wrong),),
            _outcome(definition.wrong_type_outcome, "wrong-type"),
        )
    )
    if allowed is None or (kind is bool and set(allowed) == {False, True}):
        inapplicable.append("out-of-domain")
    else:
        outside = definition.out_of_domain_example
        if type(outside) is not kind or not _primitive(outside) or outside in allowed:
            raise _Invalid("invalid-example", "out-of-domain")
        samples.append(
            _Sample(
                "out-of-domain",
                ((field_name, outside),),
                _outcome(definition.out_of_domain_outcome, "out-of-domain"),
            )
        )
    return _Prepared(rule, tuple(samples), tuple(inapplicable))


def _workflow(rule: ConfirmedRule, definition: WorkflowRule) -> _Prepared:
    states = definition.states
    if type(states) is not tuple or not states or not all(map(_text, states)):
        raise _Invalid("missing-states")
    if len(set(states)) != len(states):
        raise _Invalid("ambiguous-rule")
    if type(definition.transitions) is not tuple or not definition.transitions:
        raise _Invalid("missing-transitions")
    samples = {}
    for transition in definition.transitions:
        if (
            type(transition) is not Transition
            or not _text(transition.action)
            or type(transition.allowed) is not bool
        ):
            raise _Invalid("invalid-transition")
        if transition.source not in states or transition.destination not in states:
            raise _Invalid("undeclared-state")
        condition = (
            "allowed-transition" if transition.allowed else "rejected-transition"
        )
        expected = _outcome(transition.expected, condition)
        inputs = (
            ("action", transition.action),
            ("from", transition.source),
            ("to", transition.destination),
        )
        sample = _Sample(condition, inputs, expected)
        if inputs in samples and samples[inputs] != sample:
            raise _Invalid("conflicting-rule", condition)
        samples[inputs] = sample
    return _Prepared(rule, tuple(samples.values()))


def _prepare(rule: ConfirmedRule) -> _Prepared:
    definition = rule.definition
    if isinstance(definition, (NumericRule, FieldRule)) and not _text(definition.field):
        raise _Invalid("missing-field")
    if type(definition) is NumericRule:
        return _numeric(rule, definition)
    if type(definition) is FieldRule:
        return _field(rule, definition)
    if type(definition) is WorkflowRule:
        return _workflow(rule, definition)
    if type(definition) is DocumentedFailure:
        if not _text(definition.condition) or not _text(definition.trigger):
            raise _Invalid("missing-failure-setup")
        condition = "documented-failure"
        inputs = (("condition", definition.condition), ("trigger", definition.trigger))
        return _Prepared(
            rule,
            (_Sample(condition, inputs, _outcome(definition.expected, condition)),),
        )
    raise _Invalid("unsupported-rule")


def _field_conflict(first: _Prepared, second: _Prepared) -> str | None:
    left, right = first.rule.definition, second.rule.definition
    if left.kind != right.kind:
        return "contradictory-domain"
    if first.interval is not None and second.interval is not None:
        a, b = first.interval, second.interval
        if a.precision != b.precision:
            return "ambiguous-rule"
        starts = [bound for bound in (a.lower, b.lower) if bound is not None]
        ends = [bound for bound in (a.upper, b.upper) if bound is not None]
        if starts and ends and max(starts) > min(ends):
            return "contradictory-domain"
        # The outcome is constant between consecutive acceptance endpoints.
        probes = {0}
        for edge in starts + ends:
            probes.update((edge - 1, edge, edge + 1))
        for value in probes:
            left_expected = (
                left.valid_outcome if a.admits(value) else left.violation_outcome
            )
            right_expected = (
                right.valid_outcome if b.admits(value) else right.violation_outcome
            )
            if left_expected != right_expected:
                return "conflicting-rule"
        return None
    if type(left) is not FieldRule or type(right) is not FieldRule:
        return "ambiguous-rule"
    left_domain = None if left.allowed_values is None else set(left.allowed_values)
    right_domain = None if right.allowed_values is None else set(right.allowed_values)
    if (
        left_domain is not None
        and right_domain is not None
        and left_domain.isdisjoint(right_domain)
    ):
        return "contradictory-domain"
    if left.kind == "boolean":
        left_domain = left_domain if left_domain is not None else {False, True}
        right_domain = right_domain if right_domain is not None else {False, True}
    left_outcomes = {sample.condition: sample.expected for sample in first.samples}
    right_outcomes = {sample.condition: sample.expected for sample in second.samples}
    for condition in left_outcomes.keys() & right_outcomes.keys():
        if left_outcomes[condition] != right_outcomes[condition]:
            return "conflicting-rule"
    if left.required != right.required or left_domain != right_domain:
        return "ambiguous-rule"
    return None


def _current(baseline: StagedBaseline, revision: RevisionRef, criterion: RevisionRef):
    if not isinstance(revision, RevisionRef) or not isinstance(criterion, RevisionRef):
        raise TypeError("Revision references are required")
    if (
        (revision.audit_id, revision.baseline_id) != (baseline.audit_id, baseline.id)
        or not CRITERION_ID.fullmatch(criterion.object_id)
        or baseline.criterion_ref(criterion.object_id) != criterion
    ):
        raise ValueError("Stale criterion or object revision")


def _requirement_ref(baseline: StagedBaseline, criterion: RevisionRef) -> RevisionRef:
    return baseline.requirement_ref(criterion.object_id.split("-AC", 1)[0])


def _current_analysis(baseline: StagedBaseline, report: StaticAnalysis | None):
    if not isinstance(report, StaticAnalysis) or (
        report.baseline_id,
        report.commit,
        report.snapshot_id,
        report.specification_id,
    ) != (
        baseline.id,
        baseline.snapshot.commit,
        baseline.snapshot.id,
        baseline.specification.id,
    ):
        raise ValueError("A current staged analysis is required")


def _validate_source(
    baseline: StagedBaseline, rule: ConfirmedRule, analysis: StaticAnalysis | None
):
    try:
        _current(baseline, rule.revision, rule.criterion)
    except (TypeError, ValueError) as exc:
        raise _Invalid("stale-revision") from exc
    try:
        validate_reviewer_details(rule.reviewer, rule.rationale)
    except ValueError as exc:
        raise _Invalid("missing-review") from exc
    if type(rule.trace_links) is not tuple:
        raise _Invalid("invalid-trace")
    if not rule.trace_links:
        return
    try:
        _current_analysis(baseline, analysis)
        requirement = _requirement_ref(baseline, rule.criterion)
        seen = set()
        for link in rule.trace_links:
            if (
                type(link) is not TraceLink
                or not _text(link.id)
                or link.id in seen
                or link.target not in (rule.criterion, requirement)
                or link.state != "confirmed"
            ):
                raise ValueError("Invalid trace association")
            if link.origin == "manual":
                checked = manual_link(
                    analysis,
                    link.target,
                    link.artifact,
                    reviewer=link.reviewer,
                    rationale=link.rationale,
                )
            else:
                checked = review_candidate(
                    analysis,
                    link.id,
                    "confirmed",
                    reviewer=link.reviewer,
                    rationale=link.rationale,
                )
            if checked != link:
                raise ValueError("Trace association differs from the indexed reference")
            seen.add(link.id)
    except ValueError as exc:
        raise _Invalid("invalid-trace") from exc


def _input_key(inputs: Inputs) -> tuple:
    # Records compare by their present, typed fields, independent of field order.
    return tuple(
        (name, type(value), value)
        for name, value in sorted(inputs, key=lambda pair: pair[0])
    )


def _conflicting_field_cases(pending):
    claims = defaultdict(list)
    for entries in pending.values():
        for index, (rule, sample, _) in enumerate(entries):
            # Workflow actions and failure triggers use separate setup contracts.
            if isinstance(
                rule.definition, (FieldRule, NumericRule, CombinedFieldViolation)
            ):
                claims[rule.criterion, _input_key(sample.inputs)].append(
                    (rule, index, sample.expected)
                )
    for claims_for_setup in claims.values():
        if len({expected for _, _, expected in claims_for_setup}) > 1:
            for rule, index, _ in claims_for_setup:
                yield rule, index


def _combined(
    rule: ConfirmedRule, definitions: dict[str, list[_Prepared]]
) -> tuple[_Sample, tuple[_Prepared, ...]]:
    combined = rule.definition
    if type(combined.violations) is not tuple or len(combined.violations) < 2:
        raise _Invalid("missing-combined-conditions")
    expected = _outcome(combined.expected, "combined-violation")
    fields = {}
    for selector in combined.violations:
        if (
            type(selector) is not tuple
            or len(selector) != 2
            or not _text(selector[0])
            or selector[1] not in _FIELD_VIOLATIONS
        ):
            raise _Invalid("invalid-combined-condition")
        name, condition = selector
        if name in fields:
            raise _Invalid("ambiguous-rule", condition)
        if name not in definitions:
            raise _Invalid("unknown-field", condition)
        if len(definitions[name]) != 1:
            raise _Invalid("ambiguous-rule", condition)
        item = definitions[name][0]
        case = next(
            (sample for sample in item.samples if sample.condition == condition), None
        )
        if case is None:
            raise _Invalid("inapplicable", condition)
        fields[name] = (item, case)
    selected = tuple(value for _, value in sorted(fields.items()))
    if len({item.samples[0].expected for item, _ in selected}) > 1:
        raise _Invalid("conflicting-rule", "valid")
    inputs = tuple(pair for _, sample in selected for pair in sample.inputs)
    return _Sample("combined-violation", inputs, expected), tuple(
        item for item, _ in selected
    )


def _isolated_record(
    item: _Prepared, sample: _Sample, group: tuple[_Prepared, ...]
) -> tuple[_Sample, tuple[ConfirmedRule, ...]]:
    inputs = tuple(
        pair
        for member in group
        for pair in (sample if member is item else member.samples[0]).inputs
    )
    return replace(sample, inputs=inputs), tuple(
        member.rule for member in group if member is not item
    )


def _encode_decimal(value):
    if type(value) is Decimal:
        return {"decimal": str(value)}
    raise TypeError(f"Unsupported case value type {type(value).__name__}")


def _record(baseline, source, sample, others) -> DraftCase:
    rules = (source, *others)
    canonical = json.dumps(
        ["sg-05e-v1", [asdict(rule) for rule in rules], asdict(sample)],
        default=_encode_decimal,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )
    identity = hashlib.sha256(canonical.encode("ascii")).hexdigest()
    trace_links = tuple(
        dict.fromkeys(link for rule in rules for link in rule.trace_links)
    )
    revision = RevisionRef(
        source.criterion.audit_id, source.criterion.baseline_id, identity, 1
    )
    return DraftCase(
        revision,
        source.criterion,
        _requirement_ref(baseline, source.criterion),
        rules,
        sample.condition,
        sample.inputs,
        sample.expected,
        trace_links,
    )


def generate_cases(
    baseline: StagedBaseline,
    rules: Iterable[ConfirmedRule],
    *,
    analysis: StaticAnalysis | None = None,
) -> Generation:
    """Return deterministic drafts and explicit rule diagnostics in a controlled harness."""
    if not isinstance(baseline, StagedBaseline):
        raise TypeError("A staged baseline is required")
    rules = tuple(rules)
    if any(
        type(rule) is not ConfirmedRule or not isinstance(rule.revision, RevisionRef)
        for rule in rules
    ):
        raise TypeError("Rules require a typed revision and confirmation envelope")
    entries = defaultdict(list)
    for rule in rules:
        entries[rule.revision.object_id].append(rule)

    diagnostics: dict[RevisionRef, list[RuleDiagnostic]] = defaultdict(list)

    def issue(rule, code, condition=None):
        item = RuleDiagnostic(rule.revision, code, condition)
        if item not in diagnostics[rule.revision]:
            diagnostics[rule.revision].append(item)

    prepared = []
    combined_rules = []
    by_field = defaultdict(lambda: defaultdict(list))
    by_trigger = defaultdict(list)
    invalid = set()
    for _, duplicates in sorted(entries.items()):
        if len(duplicates) > 1:
            for rule in duplicates:
                issue(rule, "ambiguous-rule")
            continue
        rule = duplicates[0]
        try:
            _validate_source(baseline, rule, analysis)
            if type(rule.definition) is CombinedFieldViolation:
                combined_rules.append(rule)
                continue
            item = _prepare(rule)
        except _Invalid as exc:
            issue(rule, exc.code, exc.condition)
            continue
        prepared.append(item)
        definition = rule.definition
        if isinstance(definition, (NumericRule, FieldRule)):
            by_field[rule.criterion][definition.field].append(item)
        else:
            for sample in item.samples:
                trigger = (
                    definition.trigger
                    if type(definition) is DocumentedFailure
                    else sample.inputs
                )
                by_trigger[rule.criterion, type(definition), trigger].append(
                    (rule, sample)
                )

    def flag_conflict(first, second, code):
        for rule in (first, second):
            issue(rule, code)
            invalid.add(rule.revision)

    for fields in by_field.values():
        for items in fields.values():
            for first, second in combinations(items, 2):
                code = _field_conflict(first, second)
                if code is not None:
                    flag_conflict(first.rule, second.rule, code)
    for claims in by_trigger.values():
        for (first, a), (second, b) in combinations(claims, 2):
            if (a.condition, a.expected) != (b.condition, b.expected):
                flag_conflict(first, second, "conflicting-rule")

    field_records = defaultdict(lambda: defaultdict(list))
    for item in prepared:
        rule = item.rule
        if rule.revision not in invalid and type(rule.definition) is FieldRule:
            field_records[rule.criterion][rule.definition.field].append(item)

    pending = defaultdict(list)
    groups = defaultdict(dict)
    for rule in combined_rules:
        try:
            sample, members = _combined(rule, field_records[rule.criterion])
        except _Invalid as exc:
            issue(rule, exc.code, exc.condition)
            continue
        contributors = tuple(member.rule for member in members)
        group_key = tuple(contributor.revision for contributor in contributors)
        for contributor in contributors:
            groups[contributor.revision][group_key] = members
        pending[rule.revision].append((rule, sample, contributors))

    for item in prepared:
        rule = item.rule
        if rule.revision in invalid:
            continue
        for condition in item.inapplicable:
            issue(rule, "inapplicable", condition)
        for sample in item.samples:
            if rule.revision not in groups:
                pending[rule.revision].append((rule, sample, ()))
                continue
            for group in groups[rule.revision].values():
                isolated, contributors = _isolated_record(item, sample, group)
                pending[rule.revision].append((rule, isolated, contributors))

    withheld = set()
    for rule, index in _conflicting_field_cases(pending):
        issue(rule, "conflicting-rule")
        withheld.add((rule.revision, index))

    revision_order = lambda ref: (
        ref.object_id,
        ref.revision,
        ref.baseline_id,
        ref.audit_id,
    )
    return Generation(
        tuple(
            _record(baseline, *entry)
            for revision in sorted(pending, key=revision_order)
            for index, entry in enumerate(pending[revision])
            if (revision, index) not in withheld
        ),
        tuple(
            item
            for revision in sorted(diagnostics, key=revision_order)
            for item in diagnostics[revision]
        ),
    )


def _review_revision(
    parent: RevisionRef,
    operation: Literal["edit", "approve"],
    expected: str,
    reviewer: str,
    rationale: str,
) -> RevisionRef:
    # The counter records lineage depth. Sibling decisions at the same depth
    # need independent identities, even when they share the same predecessor.
    canonical = json.dumps(
        ["sg-05e-review-v1", operation, asdict(parent), expected, reviewer, rationale],
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")
    return replace(
        parent,
        object_id=hashlib.sha256(canonical).hexdigest(),
        revision=parent.revision + 1,
    )


def edit_draft(
    baseline: StagedBaseline,
    draft: DraftCase,
    expected: str,
    *,
    reviewer: str,
    rationale: str,
) -> DraftCase:
    if type(draft) is not DraftCase:
        raise ValueError("A draft case is required")
    _current(baseline, draft.revision, draft.criterion)
    validate_reviewer_details(reviewer, rationale)
    expected = _outcome(expected, draft.condition)
    return replace(
        draft,
        revision=_review_revision(
            draft.revision, "edit", expected, reviewer, rationale
        ),
        expected=expected,
        reviewer=reviewer,
        rationale=rationale,
        previous=draft,
    )


def approve_case(
    baseline: StagedBaseline, draft: DraftCase, *, reviewer: str, rationale: str
) -> ApprovedCase:
    """Construct a controlled approval record for the exact reviewed draft."""
    if type(draft) is not DraftCase:
        raise ValueError("A draft case is required")
    _current(baseline, draft.revision, draft.criterion)
    validate_reviewer_details(reviewer, rationale)
    expected = _outcome(draft.expected, draft.condition)
    return ApprovedCase(
        _review_revision(draft.revision, "approve", expected, reviewer, rationale),
        draft,
        reviewer,
        rationale,
    )


def link_case_test(
    baseline: StagedBaseline,
    analysis: StaticAnalysis,
    case: ApprovedCase,
    test_id: str,
    *,
    reviewer: str,
    rationale: str,
) -> CaseTestLink:
    """Construct an attributed association with a named test in the current index."""
    if type(case) is not ApprovedCase:
        raise ValueError("An approved case is required")
    _current(baseline, case.revision, case.criterion)
    _current_analysis(baseline, analysis)
    validate_reviewer_details(reviewer, rationale)
    for artifact in analysis.artifacts:
        if artifact.id == test_id and artifact.kind in TEST_KINDS:
            return CaseTestLink(
                case.revision,
                case.criterion,
                artifact,
                analysis.analyzer_version,
                reviewer,
                rationale,
            )
    raise ValueError("Unknown executable test reference")
