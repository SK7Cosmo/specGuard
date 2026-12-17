"""Compose staged audit components for an in-process, synthetic workspace.

This module has no route, user-selected repository root, durable product store,
provider transport, or runner controller. Its caller supplies pinned snapshots.
"""

import json
import secrets
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from decimal import Decimal
from hmac import compare_digest, digest
from threading import RLock

from .adversarial_rules import (
    ConfirmedRule,
    DraftCase,
    Generation,
    approve_case,
    edit_draft,
    generate_cases,
    link_case_test,
)
from .ai import AIConfig, Approval, ControlledAI, Preview
from .ai_payload import Selection
from .baseline import stage_baseline
from .evidence import (
    AssertionReview,
    AuditContext,
    Clarification,
    ControlledEvidenceVault,
    EvidenceStore,
)
from .junit import safe_text
from .specification import (
    SpecFormat,
    SpecRejection,
    inspect_output_secrets,
    stage_specification,
)
from .static_analysis import (
    TEST_KINDS,
    AnalysisRejection,
    analyze_staged_snapshot,
    dismiss_finding,
    implementation_gaps,
    manual_link,
    review_candidate,
    reviewable_assertions,
)


class WorkspaceError(ValueError):
    def __init__(self, code, message, *, line=None, rule=None):
        super().__init__(code)
        self.details = {"code": code, "message": message, "line": line, "rule": rule}


SOURCE_PAGE_BYTES = 4096


def _source_allowed(content):
    try:
        return inspect_output_secrets(content) is True and all(
            byte >= 32 or byte in (9, 10, 13) for byte in content
        )
    except Exception:  # noqa: BLE001 - Scanner failures must not expose source.
        return False


def _source_page(specification, location, available, offset=0):
    if not available:
        return {"source": None, "source_next": None, "source_status": "withheld"}
    raw = specification.original
    start = location.start_byte + offset
    if (
        not 0 <= offset < location.end_byte - location.start_byte
        or raw[start] & 0xC0 == 0x80
    ):
        raise WorkspaceError("source-offset", "Select a valid source page.")
    end = min(start + SOURCE_PAGE_BYTES, location.end_byte)
    while end < location.end_byte and raw[end] & 0xC0 == 0x80:
        end -= 1
    return {
        "source": raw[start:end].decode("utf-8"),
        "source_next": end - location.start_byte if end < location.end_byte else None,
        "source_status": "available",
    }


def _safe_projection(value):
    if isinstance(value, str):
        return safe_text(value)
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {key: _safe_projection(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe_projection(item) for item in value]
    return value


def _picked(rows, key, identify):
    for row in rows:
        if identify(row) == key:
            return row
    raise WorkspaceError(
        "unknown-selection", "Refresh the workspace and select a current record."
    )


def _reviewer(reviewer, rationale):
    if not all(
        isinstance(value, str) and value.strip() and safe_text(value)
        for value in (reviewer, rationale)
    ):
        raise WorkspaceError(
            "review-metadata", "Provide a safe reviewer name and review rationale."
        )
    return {"reviewer": reviewer, "rationale": rationale}


@dataclass
class _Revision:
    context: AuditContext
    rules: tuple[ConfirmedRule, ...]
    generation: Generation
    drafts: tuple[DraftCase, ...]
    ai: ControlledAI
    source_allowed: bool
    preview: Preview | None = None
    approval: Approval | None = None
    consent: str = "preview-not-built"


class ControlledWorkspace:
    """One audit and one set of trusted fixture inputs for the caller's lifespan."""

    def __init__(
        self, audit_id, snapshots, *, rules=None, store=None, runner_history=None
    ):
        self.audit_id = audit_id
        self._snapshots = dict(snapshots)
        if any(
            revision != snapshot.commit
            for revision, snapshot in self._snapshots.items()
        ):
            raise ValueError("A fixture revision must equal its pinned commit")
        self._rules = rules
        self._node = None
        self._preview_enabled = True
        self._runner_history = runner_history
        self._vault = ControlledEvidenceVault(audit_id, store or EvidenceStore())
        self._revisions = {}
        self._current = None
        self._version = 0
        self._clarification_key = secrets.token_bytes(32)
        self._lock = RLock()

    def stage(self, version, revision, format_, content, *, parent=None):
        with self._lock:
            self._check_version(version)
            if parent != self._current:
                raise WorkspaceError(
                    "stale-parent", "Open the current baseline before staging."
                )
            baseline = self._parse_baseline(revision, format_, content)
            if baseline.id == self._current:
                return
            staged = self._revisions.get(baseline.id)
            self._activate(staged or self._build_revision(baseline))

    def _parse_baseline(self, revision, format_, content):
        if revision not in self._snapshots:
            raise WorkspaceError("unknown-snapshot", "Select a pinned fixture commit.")
        try:
            format_ = SpecFormat(format_)
        except ValueError:
            raise WorkspaceError("spec-format", "Choose Markdown or YAML v1.") from None
        specification = stage_specification(content, format_)
        if isinstance(specification, SpecRejection):
            raise WorkspaceError(
                specification.code,
                specification.safe_message,
                line=specification.line,
                rule=specification.rule,
            )
        return stage_baseline(self.audit_id, specification, self._snapshots[revision])

    def _build_revision(self, baseline):
        analysis = analyze_staged_snapshot(baseline, node=self._node)
        if isinstance(analysis, AnalysisRejection):
            raise WorkspaceError(
                analysis.code,
                "Static analysis could not complete. Retry with a supported fixture.",
            )
        rules = tuple(self._rules(baseline)) if self._rules else ()
        generation = generate_cases(baseline, rules, analysis=analysis)
        return _Revision(
            AuditContext(baseline, analysis, links=analysis.candidates),
            rules,
            generation,
            generation.drafts,
            ControlledAI(
                baseline,
                analysis,
                config=AIConfig(True, "https://provider.example.invalid/trace"),
            )
            if self._preview_enabled
            else None,
            _source_allowed(baseline.specification.original),
        )

    def _activate(self, staged):
        baseline = staged.context.baseline
        if self._current:
            prior = self._revisions[self._current]
            try:
                self._vault.capture(prior.context)
            except OSError:
                raise WorkspaceError(
                    "history-unavailable",
                    "Earlier evidence could not be read. Restore access and retry staging.",
                ) from None
            if prior.approval:
                prior.consent = prior.ai.revoke(prior.approval).code
            elif prior.consent == "preview-built":
                prior.consent = "preview-not-built"
            if prior.ai is not None:
                prior.ai.set_context(prior.context.baseline, prior.context.analysis)
            prior.preview = prior.approval = None
        self._revisions[baseline.id] = staged
        self._current = baseline.id
        self._version += 1

    def _check_version(self, version):
        if type(version) is not int or version != self._version:
            raise WorkspaceError(
                "stale-view", "Refresh the workspace before submitting this decision."
            )

    def _select(self, baseline_id, *, mutable=False):
        if baseline_id not in self._revisions or (
            mutable and baseline_id != self._current
        ):
            raise WorkspaceError(
                "unknown-baseline", "Select the current baseline to make changes."
            )
        return self._revisions[baseline_id]

    def _assertions(self, baseline, artifact):
        raw = baseline.snapshot.read(artifact.span.source.path)
        if not isinstance(raw, bytes):
            return []
        return [
            {
                "line": site.line,
                "statement": safe_text(
                    raw[site.start_byte : site.end_byte].decode("utf-8")
                ),
            }
            for site in reviewable_assertions(baseline.snapshot, artifact)
        ]

    def view(self, baseline_id=None):
        return self._view(baseline_id)

    def _view(self, baseline_id, audit=None):
        with self._lock:
            state = {
                "audit_id": self.audit_id,
                "version": self._version,
                "current": self._current,
                "snapshots": list(self._snapshots),
                "revisions": [
                    {
                        "id": key,
                        "commit": row.context.baseline.snapshot.commit,
                        "digest": row.context.baseline.specification.sha256,
                    }
                    for key, row in self._revisions.items()
                ],
            }
            if baseline_id is None and self._current is None:
                return state
            row = self._select(
                baseline_id if baseline_id is not None else self._current
            )
            baseline, analysis = row.context.baseline, row.context.analysis
            view = self._vault.reopen(row.context) if audit is None else audit
            state.update(
                audit=view,
                specification={
                    "id": baseline.specification.id,
                    "format": baseline.specification.format,
                },
                artifacts=[
                    {
                        **asdict(artifact),
                        "assertions": self._assertions(baseline, artifact),
                    }
                    for artifact in analysis.artifacts
                ],
                gaps=[
                    asdict(gap)
                    for gap in implementation_gaps(analysis, row.context.links)
                ],
                unmatched_references=[
                    asdict(item) for item in analysis.unmatched_references
                ],
                rules=[
                    {**asdict(rule), "kind": type(rule.definition).__name__}
                    for rule in row.rules
                ],
                diagnostics=[asdict(item) for item in row.generation.diagnostics],
                drafts=[
                    {
                        "revision": asdict(case.revision),
                        "criterion": asdict(case.criterion),
                        "condition": case.condition,
                        "inputs": case.inputs,
                        "expected": case.expected,
                        "state": case.state,
                    }
                    for case in row.drafts
                ],
                runner_history=(
                    [
                        asdict(event)
                        for event in self._vault.runner_history(
                            row.context, self._runner_history
                        )
                    ]
                    if self._runner_history is not None
                    else None
                ),
                ai={
                    "state": row.consent,
                    "preview": (
                        {
                            "id": row.preview.id,
                            "endpoint": row.preview.endpoint,
                            "payload": row.preview.payload.decode("ascii"),
                            "digest": row.preview.payload_digest,
                            "redacted_classes": row.preview.redacted_classes,
                        }
                        if row.preview
                        else None
                    ),
                }
                if row.ai is not None
                else None,
            )
            # The Vault has already applied its projection. In particular, an
            # already inspected, redacted AI preview must stay byte-exact.
            audit, ai = state.pop("audit"), state.pop("ai")
            return {
                **_safe_projection(state),
                "audit": audit,
                "ai": ai,
                "requirements": self._requirements(row),
            }

    def _requirements(self, row):
        baseline = row.context.baseline
        specification = baseline.specification
        requirements = []
        for requirement in specification.requirements:
            fields = asdict(requirement)
            criteria = fields.pop("criteria")
            requirements.append(
                {
                    **_safe_projection(fields),
                    **_source_page(
                        specification, requirement.location, row.source_allowed
                    ),
                    "criteria": [
                        {
                            **_safe_projection(criterion),
                            **_source_page(
                                specification, item.location, row.source_allowed
                            ),
                            "clarification_binding": (
                                self._clarification_binding(
                                    baseline, baseline.criterion_ref(item.id)
                                )
                                if baseline.id == self._current
                                else None
                            ),
                        }
                        for item, criterion in zip(
                            requirement.criteria, criteria, strict=True
                        )
                    ],
                }
            )
        return requirements

    def source_page(self, baseline_id, object_id, offset):
        with self._lock:
            row = self._select(baseline_id)
            if type(offset) is not int:
                raise WorkspaceError("source-offset", "Select a valid source page.")
            specification = row.context.baseline.specification
            item = _picked(
                (
                    item
                    for requirement in specification.requirements
                    for item in (requirement, *requirement.criteria)
                ),
                object_id,
                lambda item: item.id,
            )
            return _source_page(
                specification, item.location, row.source_allowed, offset
            )

    def export(self, baseline_id):
        with self._lock:
            return self._vault.export_json(self._select(baseline_id).context)

    def export_snapshot(self, baseline_id):
        with self._lock:
            audit, payload = self._vault.export_snapshot(
                self._select(baseline_id).context
            )
            return {
                "view": self._view(baseline_id, audit),
                "export": payload.decode("ascii"),
            }

    def apply(self, operation, baseline_id, version, arguments):
        """Invoke a named fixture operation, serialized with its baseline precondition."""
        with self._lock:
            self._check_version(version)
            row = self._select(baseline_id, mutable=True)
            handlers = {
                "review_trace": self._review_trace,
                "manual_trace": self._manual_trace,
                "dismiss_finding": self._dismiss,
                "case_decision": self._case_decision,
                "case_test": self._case_test,
                "import_report": self._import_report,
                "review_assertion": self._review_assertion,
                "clarify_criterion": self._clarify,
                "capture": self._capture,
                "preview_ai": self._preview_ai,
                "consent_ai": self._consent_ai,
            }
            if operation not in handlers:
                raise WorkspaceError("unavailable", "This operation is unavailable.")
            if handlers[operation](row, **arguments) is not False:
                self._version += 1

    def _artifact(self, row, artifact_id):
        return _picked(
            row.context.analysis.artifacts, artifact_id, lambda artifact: artifact.id
        )

    def _review_trace(self, row, link_id, decision, reviewer, rationale):
        previous = _picked(row.context.links, link_id, lambda link: link.id)
        if previous.state != "candidate":
            raise WorkspaceError(
                "reviewed-link", "This candidate has already been reviewed."
            )
        link = review_candidate(
            row.context.analysis, link_id, decision, **_reviewer(reviewer, rationale)
        )
        row.context = replace(
            row.context,
            links=tuple(
                link if item.id == link_id else item for item in row.context.links
            ),
        )

    def _manual_trace(self, row, target, artifact_id, reviewer, rationale):
        baseline = row.context.baseline
        ref = (
            baseline.criterion_ref(target)
            if "-AC" in target
            else baseline.requirement_ref(target)
        )
        link = manual_link(
            row.context.analysis,
            ref,
            self._artifact(row, artifact_id),
            **_reviewer(reviewer, rationale),
        )
        previous = next(
            (item for item in row.context.links if item.id == link.id), None
        )
        if previous is not None:
            if previous == link:
                return False
            raise WorkspaceError(
                "trace-link-conflict",
                "This link already has a different attributed decision.",
            )
        row.context = replace(row.context, links=(*row.context.links, link))

    def _dismiss(self, row, finding_id, reviewer, rationale):
        findings = (
            row.context.analysis.findings
            if row.context.findings is None
            else row.context.findings
        )
        prior = _picked(findings, finding_id, lambda finding: finding.id)
        if prior.state != "candidate":
            raise WorkspaceError(
                "reviewed-finding", "This finding has already been reviewed."
            )
        decision = dismiss_finding(
            row.context.analysis, finding_id, **_reviewer(reviewer, rationale)
        )
        row.context = replace(
            row.context,
            findings=tuple(
                decision if item.id == finding_id else item for item in findings
            ),
        )

    def _case_decision(self, row, case_id, action, reviewer, rationale, expected=None):
        draft = _picked(row.drafts, case_id, lambda case: case.revision.object_id)
        remaining = tuple(item for item in row.drafts if item != draft)
        details = _reviewer(reviewer, rationale)
        if action == "approve":
            approved = approve_case(row.context.baseline, draft, **details)
            row.context = replace(row.context, cases=(*row.context.cases, approved))
        elif action == "edit":
            if not isinstance(expected, str) or not safe_text(expected):
                raise WorkspaceError(
                    "expected-outcome", "Provide a safe, explicitly declared outcome."
                )
            edited = edit_draft(row.context.baseline, draft, expected, **details)
            remaining = (*remaining, edited)
        else:
            raise WorkspaceError("case-decision", "Choose Save edit or Approve draft.")
        row.drafts = remaining

    def _case_test(self, row, case_id, test_id, reviewer, rationale):
        case = _picked(row.context.cases, case_id, lambda item: item.revision.object_id)
        link = link_case_test(
            row.context.baseline,
            row.context.analysis,
            case,
            test_id,
            **_reviewer(reviewer, rationale),
        )
        previous = next(
            (
                item
                for item in row.context.case_links
                if item.case == link.case and item.test.id == link.test.id
            ),
            None,
        )
        if previous is not None:
            if previous == link:
                return False
            raise WorkspaceError(
                "case-test-conflict",
                "This test association already has a different attributed decision.",
            )
        row.context = replace(row.context, case_links=(*row.context.case_links, link))

    def _import_report(self, row, content, key, source):
        attempts = self._vault.import_attempts(key)
        try:
            self._vault.import_report(
                row.context.baseline,
                content,
                key=key,
                source=source,
                acquired_at=datetime.now(UTC),
            )
        finally:
            if self._vault.import_attempts(key) != attempts:
                self._version += 1
        return False  # The attempt history, including committed failures, owns this version.

    def _review_assertion(
        self,
        row,
        report_id,
        result_id,
        criterion_id,
        test_id,
        line,
        observed,
        observation,
        relevance,
        reviewer,
        rationale,
        case_id=None,
    ):
        baseline = row.context.baseline
        test = self._artifact(row, test_id)
        if test.kind not in TEST_KINDS:
            raise WorkspaceError("unknown-test", "Select an indexed test.")
        sites = [
            item["statement"]
            for item in self._assertions(baseline, test)
            if item["line"] == line
        ]
        statement = (
            sites[0] if len(sites) == 1 and sites[0] else "[assertion unavailable]"
        )
        criterion = baseline.criterion_ref(criterion_id)
        source = next(
            item
            for requirement in baseline.specification.requirements
            for item in requirement.criteria
            if item.id == criterion_id
        )
        case = (
            _picked(row.context.cases, case_id, lambda item: item.revision.object_id)
            if case_id
            else None
        )
        return self._vault.record_review_decision(
            row.context,
            AssertionReview(
                report_id,
                result_id,
                criterion,
                test_id,
                line,
                statement,
                source.expected,
                observed,
                observation,
                relevance,
                case=case.revision if case else None,
                case_expected=case.expected if case else None,
                **_reviewer(reviewer, rationale),
            ),
        )

    def _capture(self, row):
        self._vault.capture(row.context)

    def _clarification_binding(self, baseline, criterion):
        identity = json.dumps(
            [
                criterion.audit_id,
                criterion.baseline_id,
                baseline.specification.sha256,
                criterion.object_id,
                criterion.revision,
                self._version,
            ],
            ensure_ascii=True,
        ).encode("ascii")
        return digest(self._clarification_key, identity, "sha256").hex()

    def _clarify(self, row, criterion_id, binding, reason, reviewer, rationale):
        if reason not in ("vague", "compound"):
            raise WorkspaceError("clarification-reason", "Select vague or compound.")
        baseline = row.context.baseline
        ref = baseline.criterion_ref(criterion_id)
        if (
            type(binding) is not str
            or len(binding) != 64
            or not compare_digest(
                binding.encode("utf-8", errors="surrogatepass"),
                self._clarification_binding(baseline, ref).encode("ascii"),
            )
        ):
            raise WorkspaceError(
                "stale-clarification",
                "Open the current criterion and enter a fresh clarification.",
            )
        clarification = Clarification(ref, reason, **_reviewer(reviewer, rationale))
        previous = next(
            (item for item in row.context.clarifications if item.criterion == ref), None
        )
        if previous is not None:
            if previous == clarification:
                return False
            raise WorkspaceError(
                "clarification-conflict",
                "This criterion already has an attributed clarification.",
            )
        row.context = replace(
            row.context, clarifications=(*row.context.clarifications, clarification)
        )

    def _preview_ai(self, row, target_id, artifact_id):
        artifact = self._artifact(row, artifact_id)
        span = artifact.span
        if row.approval:
            row.ai.revoke(row.approval)
        result = row.ai.preview(
            target_id, (Selection(artifact_id, span.start_byte, span.end_byte),)
        )
        row.approval = None
        row.preview = result if isinstance(result, Preview) else None
        row.consent = "preview-built" if row.preview else result.code

    def _consent_ai(self, row, preview_id, action):
        if row.preview is None or row.preview.id != preview_id:
            raise WorkspaceError("stale-preview", "Build a new consent preview.")
        if action == "approve":
            result = row.ai.approve(row.preview, actor="fixture-reviewer")
            row.approval = result if isinstance(result, Approval) else None
            row.consent = "consent-approved" if row.approval else result.code
        elif action == "decline":
            row.consent = row.ai.decline(row.preview).code
            row.approval = None
        elif action == "revoke":
            row.consent = row.ai.revoke(row.approval).code
            row.approval = None
        else:
            raise WorkspaceError("consent-action", "Choose approve, decline or revoke.")
