"""In-process Evidence Vault and deterministic criterion evaluation harness."""

import json
import secrets
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from hashlib import sha256
from hmac import digest as keyed_digest
from threading import Lock
from typing import TYPE_CHECKING, Literal

from .adversarial_rules import ApprovedCase, CaseTestLink, approve_case, link_case_test
from .baseline import StagedBaseline
from .domain import RevisionRef, validate_reviewer_details
from .junit import (
    MAX_REPORT_BYTES,
    PARSER_VERSION,
    Outcome,
    ReportRejected,
    parse_junit,
    safe_text,
)
from .native_loan import matches as is_approved_loan
from .static_analysis import (
    TEST_KINDS,
    GhostFinding,
    SourceSpan,
    StaticAnalysis,
    TraceLink,
    analysis_matches_baseline,
    reviewable_assertions,
)

if TYPE_CHECKING:
    from .runner_store import AuditEvent, RunnerStore

EVALUATOR_VERSION = "criterion-verdict-v1"
ASSERTION_INSPECTOR_VERSION = "python-field-membership-v1"


def _json(value):
    return json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    ).encode("ascii")


def _id(*parts):
    return sha256(_json(parts)).hexdigest()


def junit_artifact(cases):
    return _json({"schema_version": 1, "results": [asdict(case) for case in cases]})


def _safe_required(value):
    if not isinstance(value, str) or not value.strip() or safe_text(value) is None:
        raise ValueError("unsafe-or-missing-evidence-metadata")


def _project(value):
    if isinstance(value, str):
        return safe_text(value)
    if isinstance(value, dict):
        return {key: _project(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_project(item) for item in value]
    return value


@dataclass(frozen=True)
class _BaselineRef:
    audit_id: str
    id: str
    commit: str
    tree: str
    specification_digest: str

    @classmethod
    def from_staged(cls, baseline):
        return cls(
            baseline.audit_id,
            baseline.id,
            baseline.snapshot.commit,
            baseline.snapshot.tree,
            baseline.specification.sha256,
        )


@dataclass(frozen=True)
class ImportedResult:
    id: str
    classname: str | None
    name: str | None
    outcome: Outcome
    identity_withheld: bool


@dataclass(frozen=True)
class ReportOrigin:
    commit: str
    specification_digest: str
    acquisition_reference: str


@dataclass(frozen=True)
class ImportedReport:
    id: str
    baseline: _BaselineRef
    source: str
    acquired_at: str
    artifact_digest: str
    results: tuple[ImportedResult, ...]
    provenance: Literal["imported"] = field(default="imported", init=False)
    parser_version: str = PARSER_VERSION
    artifact_format: str = "sanitized-junit-results-v1"
    origin_status: str | None = None
    origin: ReportOrigin | None = None


@dataclass(frozen=True)
class AssertionReview:
    report_id: str
    result_id: str
    criterion: RevisionRef
    test_id: str
    line: int
    statement: str = field(repr=False)
    expected: str = field(repr=False)
    observed: Literal["passed", "failed"] | None
    observation: str = field(repr=False)
    relevance: Literal["relevant", "irrelevant", "unverified"]
    reviewer: str = field(repr=False)
    rationale: str = field(repr=False)
    case: RevisionRef | None = None
    requirement: RevisionRef | None = None
    case_expected: str | None = field(default=None, repr=False)
    provenance: Literal["reviewer-confirmed", "inferred"] = "reviewer-confirmed"


@dataclass(frozen=True)
class Clarification:
    criterion: RevisionRef
    reason: Literal["vague", "compound"]
    reviewer: str = field(repr=False)
    rationale: str = field(repr=False)


@dataclass(frozen=True)
class AuditContext:
    baseline: StagedBaseline
    analysis: StaticAnalysis
    cases: tuple[ApprovedCase, ...] = ()
    case_links: tuple[CaseTestLink, ...] = ()
    links: tuple[TraceLink, ...] = ()
    findings: tuple[GhostFinding, ...] | None = None
    clarifications: tuple[Clarification, ...] = ()
    scope_dependencies: tuple[tuple[str, tuple[str, ...]], ...] = ()


@dataclass(frozen=True)
class _Assessment:
    id: str
    review: AssertionReview
    analyzer_version: str
    assertion_span: SourceSpan | None
    assertion_digest: str | None
    case_link: CaseTestLink | None
    reason: str | None


def _assessment_claim(assessment):
    review = replace(assessment.review, reviewer="", observation="", rationale="")
    return replace(assessment, id="", review=review)


@dataclass(frozen=True)
class _Operation:
    key: str
    baseline_id: str
    attempt: int
    report_id: str | None = None
    reason: str | None = None
    line: int | None = None
    case_number: int | None = None


@dataclass(frozen=True)
class _State:
    reports: dict[str, ImportedReport] = field(default_factory=dict)
    artifacts: dict[str, bytes] = field(default_factory=dict)
    operations: dict[str, tuple[_Operation, ...]] = field(default_factory=dict)
    bindings: dict[str, bytes] = field(default_factory=dict)
    assessments: dict[str, _Assessment] = field(default_factory=dict)
    history: dict[str, bytes] = field(default_factory=dict)


class EvidenceStore:
    """Synthetic memory store. Each publication replaces the entire committed state."""

    def __init__(self):
        self._lock = Lock()
        self._binding_key = secrets.token_bytes(32)
        self._state = _State()
        self._audit_id = None

    def read_artifact(self, digest):
        return self._state.artifacts.get(digest)

    def before_import_publish(self):
        """Fault-injection seam in the synthetic harness, before state publication."""


def _commit_import(state, operation, binding, **changes):
    key = operation.key
    return replace(
        state,
        bindings={**state.bindings, key: binding},
        operations={
            **state.operations,
            key: (*state.operations.get(key, ()), operation),
        },
        **changes,
    )


def _criterion_refs(baseline):
    return {
        criterion.id: (
            baseline.requirement_ref(requirement.id),
            baseline.criterion_ref(criterion.id),
            criterion,
        )
        for requirement in baseline.specification.requirements
        for criterion in requirement.criteria
    }


def _check_context(context, audit_id):
    baseline, analysis = context.baseline, context.analysis
    if baseline.audit_id != audit_id or not analysis_matches_baseline(
        analysis, baseline
    ):
        raise ValueError("current-staged-analysis-required")


def _cases(context):
    cases = {}
    for case in context.cases:
        if (
            type(case) is not ApprovedCase
            or case
            != approve_case(
                context.baseline,
                case.draft,
                reviewer=case.reviewer,
                rationale=case.rationale,
            )
            or case.revision in cases
        ):
            raise ValueError("invalid-approved-case")
        cases[case.revision] = case
    links = {}
    for link in context.case_links:
        case = cases.get(link.case)
        if case is None or link != link_case_test(
            context.baseline,
            context.analysis,
            case,
            link.test.id,
            reviewer=link.reviewer,
            rationale=link.rationale,
        ):
            raise ValueError("invalid-case-test-link")
        key = (link.case, link.test.id)
        if key in links:
            raise ValueError("duplicate-case-test-link")
        links[key] = link
    return cases, links


def _observation_reason(review, result, case, expected, assertion_digest):
    if review.relevance != "relevant":
        return f"{review.relevance}-assertion"
    if result.outcome in ("skipped", "error"):
        return f"test-{result.outcome}"
    if review.expected != expected or (
        case is not None and (review.case_expected or review.expected) != case.expected
    ):
        return "expected-outcome-mismatch"
    if (
        assertion_digest is None
        or assertion_digest != sha256(review.statement.encode("utf-8")).hexdigest()
    ):
        return "unsupported-assertion"
    if review.observed is None:
        return "unverified-assertion-outcome"
    if result.outcome != review.observed:
        return "assertion-outcome-disagrees"
    return None


def _assertion(baseline, test, line):
    sites = [
        site
        for site in reviewable_assertions(baseline.snapshot, test)
        if site.line == line
    ]
    if len(sites) != 1:
        return None, None
    site = sites[0]
    location = test.span.source
    if site.source != location or baseline.snapshot.location(location.path) != location:
        return None, None
    raw = baseline.snapshot.read(location.path)
    if not isinstance(raw, bytes) or not (
        test.span.start_byte
        <= site.start_byte
        < site.end_byte
        <= test.span.end_byte
        <= len(raw)
    ):
        return None, None
    return site, sha256(raw[site.start_byte : site.end_byte]).hexdigest()


def _report_integrity(store, report):
    artifact = store.read_artifact(report.artifact_digest)
    if artifact is None:
        return "missing-artifact"
    return (
        "intact"
        if sha256(artifact).hexdigest() == report.artifact_digest
        else "altered-artifact"
    )


def _require_intact_report(store, report):
    try:
        integrity = _report_integrity(store, report)
    except (OSError, TypeError):
        raise ValueError("unreadable-artifact") from None
    if integrity != "intact":
        raise ValueError(integrity)


def _review_state(assessment, context, integrity, test_index, case_links, assertions):
    review = assessment.review
    if review.criterion.baseline_id != context.baseline.id:
        return "stale-baseline"
    if integrity[review.report_id] != "intact":
        return integrity[review.report_id]
    if review.case is not None and assessment.case_link != case_links.get(
        (review.case, review.test_id)
    ):
        return "stale-case-association"
    test = test_index.get(review.test_id)
    if test is None or assessment.analyzer_version != context.analysis.analyzer_version:
        return "stale-test-artifact"
    key = (test.id, review.line)
    if key not in assertions:
        assertions[key] = _assertion(context.baseline, test, review.line)
    if (assessment.assertion_span, assessment.assertion_digest) != assertions[key]:
        return "stale-test-artifact"
    return assessment.reason


def _contradictory_reviews(assessments):
    subjects = defaultdict(list)
    for assessment, reason in assessments:
        review = assessment.review
        if reason not in (None, "irrelevant-assertion", "assertion-outcome-disagrees"):
            continue
        if (
            assessment.assertion_digest
            != sha256(review.statement.encode("utf-8")).hexdigest()
        ):
            continue
        key = (
            review.report_id,
            review.result_id,
            review.test_id,
            review.line,
            review.case,
            review.expected,
            review.case_expected or review.expected,
        )
        subjects[key].append((assessment.id, reason))
    return {
        identifier
        for members in subjects.values()
        if {None, "irrelevant-assertion"} <= {reason for _, reason in members}
        or {None, "assertion-outcome-disagrees"} <= {reason for _, reason in members}
        for identifier, _ in members
    }


def _verdict(ref, requirement, expected, assessments, notice_ids, clarification):
    evidence_ids = []
    outcomes = set()
    reasons = set()
    for assessment, reason in assessments:
        if reason:
            if reason != "equivalent-assertion-review":
                reasons.add(reason)
        else:
            evidence_ids.append(assessment.id)
            outcomes.add(assessment.review.observed)
    verdict = "unresolved"
    if clarification is not None:
        reasons.add("clarification-required")
    if len(outcomes) > 1:
        reasons.add("conflicting-evidence")
    elif (
        outcomes
        and clarification is None
        and "conflicting-assertion-reviews" not in reasons
    ):
        verdict = "verified" if outcomes == {"passed"} else "failed"
        reasons.add(
            "assertion-supports-expectation"
            if verdict == "verified"
            else "assertion-mismatch"
        )
    if not outcomes:
        reasons.add("no-admissible-assertion")
        if notice_ids:
            reasons.add("unsupported-scope")
    return {
        "criterion": asdict(ref),
        "requirement": asdict(requirement),
        "expected": expected,
        "verdict": verdict,
        "reason_codes": sorted(reasons),
        "evidence_ids": sorted(evidence_ids),
        "evidence_set_digest": _id(
            "criterion-evidence-set-v1",
            sorted((assessment.id, reason) for assessment, reason in assessments),
        ),
        "review_ids": sorted(assessment.id for assessment, _ in assessments),
        "scope_notice_ids": sorted(notice_ids)
        if "unsupported-scope" in reasons
        else [],
        "clarification": asdict(clarification) if clarification else None,
        "evaluator_version": EVALUATOR_VERSION,
    }


def _case_status(assessments):
    reasons = {reason for _, reason in assessments}
    outcomes = {item.review.observed for item, reason in assessments if reason is None}
    if len(outcomes) > 1 or "conflicting-assertion-reviews" in reasons:
        return "conflicting-evidence"
    if outcomes:
        return next(iter(outcomes))
    if reasons == {"test-skipped"}:
        return "skipped"
    if reasons == {"test-error"}:
        return "error"
    return "no-admissible-result" if reasons else "no-result"


class ControlledEvidenceVault:
    """Evaluate synthetic audit inputs under the open gates. No route binds this harness."""

    def __init__(self, audit_id: str, store: EvidenceStore):
        _safe_required(audit_id)
        with store._lock:
            if store._audit_id not in (None, audit_id):
                raise ValueError("audit-scope-mismatch")
            store._audit_id = audit_id
        self.audit_id = audit_id
        self.store = store

    def import_report(
        self,
        baseline: StagedBaseline,
        content: bytes,
        *,
        key: str,
        source: str,
        acquired_at: datetime,
        origin_required: bool = False,
        origin: ReportOrigin | None = None,
    ) -> ImportedReport:
        if baseline.audit_id != self.audit_id:
            raise ValueError("audit-scope-mismatch")
        _safe_required(key)
        _safe_required(source)
        if not isinstance(acquired_at, datetime) or acquired_at.utcoffset() is None:
            raise ValueError("acquisition-time-required")
        if type(content) is not bytes or len(content) > MAX_REPORT_BYTES:
            parse_junit(
                content
            )  # Preflight rejection without hashing or retaining oversized input.
        acquisition = acquired_at.astimezone(UTC).isoformat()
        binding = keyed_digest(
            self.store._binding_key,
            _json(
                [
                    baseline.id,
                    source,
                    sha256(content).hexdigest(),
                    asdict(origin) if origin else None,
                ]
            ),
            "sha256",
        )
        with self.store._lock:
            state = self.store._state
            if key in state.bindings and state.bindings[key] != binding:
                raise ValueError("idempotency-conflict")
            prior = state.operations.get(key, ())
            if prior and prior[-1].report_id is not None:
                return state.reports[prior[-1].report_id]
            operation = _Operation(key, baseline.id, len(prior) + 1)
            try:
                cases = parse_junit(content)
                artifact = junit_artifact(cases)
                digest = sha256(artifact).hexdigest()
                origin_status = None
                if origin_required:
                    origin_status = (
                        "unproven"
                        if origin is None
                        else "matched"
                        if (origin.commit, origin.specification_digest)
                        == (baseline.snapshot.commit, baseline.specification.sha256)
                        else "different-baseline"
                    )
                report_id = _id(
                    "imported-junit-v1",
                    baseline.id,
                    source,
                    digest,
                    *(
                        [origin_status, asdict(origin) if origin else None]
                        if origin_required
                        else []
                    ),
                )
                report = state.reports.get(report_id)
                if report is None:
                    results = tuple(
                        ImportedResult(_id(report_id, index), **asdict(case))
                        for index, case in enumerate(cases)
                    )
                    report = ImportedReport(
                        report_id,
                        _BaselineRef.from_staged(baseline),
                        source,
                        acquisition,
                        digest,
                        results,
                        origin_status=origin_status,
                        origin=origin,
                    )
                self.store.before_import_publish()
            except ReportRejected as exc:
                failure = replace(
                    operation,
                    reason=exc.code,
                    line=exc.line,
                    case_number=exc.case_number,
                )
                self.store._state = _commit_import(state, failure, binding)
                raise
            except InterruptedError:
                self.store._state = _commit_import(
                    state, replace(operation, reason="interrupted"), binding
                )
                raise ValueError("interrupted") from None
            except OSError:
                failure = replace(operation, reason="import-store-unavailable")
                self.store._state = _commit_import(state, failure, binding)
                raise ValueError(failure.reason) from None
            self.store._state = _commit_import(
                state,
                replace(operation, report_id=report_id),
                binding,
                reports={**state.reports, report_id: report},
                artifacts={
                    **state.artifacts,
                    digest: state.artifacts.get(digest, artifact),
                },
            )
            return report

    def import_attempts(self, key: str) -> int:
        """Count committed attempts, including sanitized failures."""
        _safe_required(key)
        with self.store._lock:
            return len(self.store._state.operations.get(key, ()))

    def record_review(self, context: AuditContext, review: AssertionReview) -> str:
        return self._record_review(context, review)[0]

    def record_review_decision(
        self, context: AuditContext, review: AssertionReview
    ) -> bool:
        """Return whether this decision added a new assessment."""
        return self._record_review(context, review)[1]

    def _record_review(self, context, review) -> tuple[str, bool]:
        _check_context(context, self.audit_id)
        if review.provenance != "reviewer-confirmed":
            raise ValueError("ineligible-provenance")
        validate_reviewer_details(review.reviewer, review.rationale)
        for value in (
            review.reviewer,
            review.rationale,
            review.statement,
            review.expected,
            review.observation,
        ):
            _safe_required(value)
        if review.case_expected is not None:
            _safe_required(review.case_expected)
        if (
            review.relevance not in ("relevant", "irrelevant", "unverified")
            or review.observed not in (None, "passed", "failed")
            or type(review.line) is not int
            or review.line < 1
        ):
            raise ValueError("invalid-assertion-review")
        baseline, analysis = context.baseline, context.analysis
        criteria = _criterion_refs(baseline)
        if review.requirement is not None:
            try:
                baseline.requirement_ref(review.requirement.object_id)
            except ValueError:
                raise ValueError("unknown-requirement") from None
        if review.criterion.object_id not in criteria:
            raise ValueError("unknown-criterion")
        parent, criterion, source = criteria[review.criterion.object_id]
        if review.criterion != criterion:
            raise ValueError("stale-criterion")
        if review.requirement is not None and review.requirement != parent:
            raise ValueError("requirement-mismatch")
        test = next(
            (
                item
                for item in analysis.artifacts
                if item.id == review.test_id and item.kind in TEST_KINDS
            ),
            None,
        )
        if test is None:
            raise ValueError("unknown-test")
        cases, case_links = _cases(context)
        case = cases.get(review.case)
        if review.case is not None:
            if case is None:
                raise ValueError("unknown-approved-case")
            if case.criterion != criterion or (review.case, test.id) not in case_links:
                raise ValueError("case-test-association-mismatch")
        with self.store._lock:
            state = self.store._state
            report = state.reports.get(review.report_id)
            if report is None:
                raise ValueError("unknown-report")
            if report.baseline != _BaselineRef.from_staged(baseline):
                raise ValueError("report-baseline-mismatch")
            _require_intact_report(self.store, report)
            result = next(
                (item for item in report.results if item.id == review.result_id), None
            )
            if result is None:
                raise ValueError("unknown-result")
            if result.identity_withheld or not _matches_indexed_test(
                result,
                test,
                analysis,
                loan_parameters=report.origin_status == "matched"
                and is_approved_loan(baseline.snapshot),
            ):
                raise ValueError("test-identity-mismatch")
            review = replace(review, requirement=parent)
            span, digest = _assertion(baseline, test, review.line)
            link = case_links.get((review.case, test.id))
            reason = _observation_reason(review, result, case, source.expected, digest)
            if report.origin_status not in (None, "matched"):
                reason = (
                    "unproven-report-origin"
                    if report.origin is None
                    else "report-origin-baseline-mismatch"
                )
            body = _Assessment(
                "", review, analysis.analyzer_version, span, digest, link, reason
            )
            identifier = _id("assertion-assessment-v1", asdict(body))
            if identifier in state.assessments:
                return identifier, False
            claim = _assessment_claim(body)
            for previous in state.assessments.values():
                if (
                    previous.review.reviewer == review.reviewer
                    and _assessment_claim(previous) == claim
                ):
                    return previous.id, False
            assessment = replace(body, id=identifier)
            updated = replace(
                state, assessments={**state.assessments, identifier: assessment}
            )
            # Validate at both admission and publication. Supported store writes
            # share this lock, so verification and publication are serialized.
            _require_intact_report(self.store, report)
            self.store._state = updated
            return identifier, True

    def reopen(self, context: AuditContext, *, include_history=True) -> dict:
        with self.store._lock:
            return self._view(
                context, self.store._state, include_history=include_history
            )

    def runner_history(
        self, context: AuditContext, runner_store: "RunnerStore"
    ) -> "tuple[AuditEvent, ...]":
        """Read runner audit events for this verified context without feeding verdicts."""
        _check_context(context, self.audit_id)
        return runner_store.events(context.baseline)

    def export_json(self, context: AuditContext) -> bytes:
        return self.export_snapshot(context)[1]

    def export_snapshot(self, context: AuditContext) -> tuple[dict, bytes]:
        audit = self.reopen(context)
        return audit, _json(audit)

    def capture(self, context: AuditContext) -> str:
        """Keep a prior audit projection while reopening re-evaluates current integrity."""
        with self.store._lock:
            state = self.store._state
            view = self._view(context, state, include_history=False)
            view.pop("verdict_history")
            identifier = _id("audit-capture-v1", view)
            if identifier not in state.history:
                self.store._state = replace(
                    state,
                    history={
                        **state.history,
                        identifier: _json({"id": identifier, **view}),
                    },
                )
            return identifier

    def _view(self, context, state, *, include_history=True):
        _check_context(context, self.audit_id)
        baseline, analysis = context.baseline, context.analysis
        cases, case_links = _cases(context)
        criteria = _criterion_refs(baseline)
        tests = {
            item.id: item for item in analysis.artifacts if item.kind in TEST_KINDS
        }
        notices = {notice.id: notice for notice in analysis.notices}
        scopes, clarifications = _review_policy_inputs(context, criteria, notices)
        link_ids = Counter(link.id for link in context.links)
        if any(
            link_ids[link.id] != 1
            or link.target not in analysis._targets
            or link.artifact not in analysis.artifacts
            for link in context.links
        ):
            raise ValueError("invalid-trace-link")
        findings = analysis.findings if context.findings is None else context.findings
        original_findings = {item.id: item for item in analysis.findings}
        if len({item.id for item in findings}) != len(findings) or any(
            (original := original_findings.get(item.id)) is None
            or (original.rule, original.span) != (item.rule, item.span)
            for item in findings
        ):
            raise ValueError("invalid-finding")
        integrity = {
            identifier: _report_integrity(self.store, report)
            for identifier, report in state.reports.items()
        }
        assessments = defaultdict(list)
        case_assessments = defaultdict(list)
        assertions = {}
        # Pick support deterministically even when independent reviews arrive in
        # different orders. Equivalent review records stay addressable by ID.
        for review_id in sorted(state.assessments):
            assessment = state.assessments[review_id]
            review = assessment.review
            reason = _review_state(
                assessment, context, integrity, tests, case_links, assertions
            )
            assessments[review.criterion.object_id].append((assessment, reason))
        for key, items in assessments.items():
            conflicts = _contradictory_reviews(items)
            resolved = []
            supported = set()
            for assessment, reason in items:
                if assessment.id in conflicts:
                    reason = "conflicting-assertion-reviews"
                elif reason is None:
                    claim = _assessment_claim(assessment)
                    if claim in supported:
                        reason = "equivalent-assertion-review"
                    supported.add(claim)
                resolved.append((assessment, reason))
                if assessment.review.case in cases:
                    case_assessments[assessment.review.case].append(
                        (assessment, reason)
                    )
            assessments[key] = resolved
        verdicts = [
            _verdict(
                ref,
                requirement,
                source.expected,
                assessments[key],
                scopes.get(key, ()),
                clarifications.get(key),
            )
            for key, (requirement, ref, source) in sorted(criteria.items())
        ]
        by_requirement = defaultdict(list)
        for verdict in verdicts:
            by_requirement[verdict["requirement"]["object_id"]].append(verdict)
        requirements = [
            {
                "requirement": asdict(baseline.requirement_ref(requirement.id)),
                "criterion_ids": [
                    row["criterion"]["object_id"]
                    for row in by_requirement[requirement.id]
                ],
                "verified": bool(by_requirement[requirement.id])
                and all(
                    row["verdict"] == "verified"
                    for row in by_requirement[requirement.id]
                ),
            }
            for requirement in sorted(
                baseline.specification.requirements, key=lambda item: item.id
            )
        ]
        baseline_ref = asdict(_BaselineRef.from_staged(baseline))
        return _project(
            {
                "schema_version": 1,
                "baseline": baseline_ref,
                "assertion_inspector_version": ASSERTION_INSPECTOR_VERSION,
                "analyzer_version": analysis.analyzer_version,
                "coverage": {
                    "status": analysis.coverage,
                    "notices": [asdict(notices[key]) for key in sorted(notices)],
                },
                "criteria": verdicts,
                "requirements": requirements,
                "links": [
                    asdict(link)
                    for link in sorted(context.links, key=lambda item: item.id)
                ],
                "findings": [
                    asdict(finding)
                    for finding in sorted(findings, key=lambda item: item.id)
                ],
                "cases": [
                    _case_projection(cases[ref], case_assessments[ref], case_links)
                    for ref in sorted(
                        cases, key=lambda item: (item.object_id, item.revision)
                    )
                ],
                "reports": [
                    {
                        **asdict(report),
                        "integrity": integrity[key],
                        "freshness": "current"
                        if report.baseline.id == baseline.id
                        else "stale",
                    }
                    for key, report in sorted(state.reports.items())
                ],
                "assessments": [
                    {**asdict(assessment), "current_exclusion": reason}
                    for key in sorted(assessments)
                    for assessment, reason in assessments[key]
                ],
                "operations": [
                    asdict(operation)
                    for key in sorted(state.operations)
                    for operation in state.operations[key]
                ],
                "verdict_history": [
                    json.loads(record) for _, record in sorted(state.history.items())
                ]
                if include_history
                else [],
            }
        )


def _junit_identity(test):
    module = test.span.source.path.removesuffix(".py").replace("/", ".")
    owner, _, name = test.name.rpartition(".")
    return f"{module}.{owner}" if owner else module, name


def _matches_indexed_test(result, test, analysis, *, loan_parameters=False):
    # Unsupported assertion syntaxes may still have an inspectable test association.
    if test.kind == "python-test":
        name = result.name
        # The reviewed Loan suite uses pytest's function[param-id] JUnit names.
        # Retain the full invocation as the evidence identity and join its
        # assertion sites to the unambiguous function in the pinned module.
        if (
            loan_parameters
            and result.classname == "tests.test_applications"
            and test.span.source.path == "tests/test_applications.py"
            and name
            and name.endswith("]")
        ):
            name = name.partition("[")[0]
        identity = (result.classname, name)
        return (
            _junit_identity(test) == identity
            and sum(
                _junit_identity(artifact) == identity
                for artifact in analysis.artifacts
                if artifact.kind == "python-test"
            )
            == 1
        )
    return False


def _review_policy_inputs(context, criteria, notices):
    scopes = {}
    for key, identifiers in context.scope_dependencies:
        if (
            key in scopes
            or key not in criteria
            or not identifiers
            or not set(identifiers) <= notices.keys()
        ):
            raise ValueError("invalid-scope-dependency")
        scopes[key] = set(identifiers)
    clarifications = {}
    for item in context.clarifications:
        key = item.criterion.object_id
        validate_reviewer_details(item.reviewer, item.rationale)
        _safe_required(item.reviewer)
        _safe_required(item.rationale)
        if (
            key in clarifications
            or key not in criteria
            or item.criterion != criteria[key][1]
            or item.reason not in ("vague", "compound")
        ):
            raise ValueError("invalid-clarification")
        clarifications[key] = item
    return scopes, clarifications


def _case_projection(case, assessments, links):
    return {
        "case": asdict(case.revision),
        "draft_revision": asdict(case.draft.revision),
        "criterion": asdict(case.criterion),
        "requirement": asdict(case.draft.requirement),
        "expected": case.expected,
        "reviewer": case.reviewer,
        "rationale": case.rationale,
        "status": _case_status(assessments),
        "review_ids": sorted(item.id for item, _ in assessments),
        "test_links": [
            asdict(link)
            for _, link in sorted(links.items(), key=lambda item: item[0][1])
            if link.case == case.revision
        ],
    }
