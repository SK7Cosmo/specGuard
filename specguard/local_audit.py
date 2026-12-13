"""Local Engineering revision decisions using the staged audit components."""

import json
from dataclasses import asdict, replace
from decimal import Decimal, InvalidOperation
from hashlib import sha256

from . import sample_audit
from .adversarial_rules import (
    Bound,
    CombinedFieldViolation,
    ConfirmedRule,
    DocumentedFailure,
    FieldRule,
    NumericRule,
    Transition,
    WorkflowRule,
    generate_cases,
    numeric_rule_key,
)
from .domain import RevisionRef
from .junit import safe_text
from .local_ai import ai_export
from .local_workflow_records import UnavailablePin, serialize
from .workspace import ControlledWorkspace, WorkspaceError, _reviewer, _safe_projection


def _records(baseline):
    requirements = {}
    criteria = {}
    for item in baseline.specification.requirements:
        structure = (
            item.priority,
            item.feature,
            item.type,
            item.verification_method,
            item.sources,
            item.depends_on,
            tuple(sorted(criterion.id for criterion in item.criteria)),
        )
        requirements[item.id] = (structure, item.description)
        for criterion in item.criteria:
            criteria[criterion.id] = criterion.expected
    return requirements, criteria


def _lineage_error():
    return WorkspaceError(
        "revision-classification",
        "Classify the change and supply its exact predecessor relationships.",
    )


def _revise(previous, candidate, classification, lineage, retired):
    old_requirements, old_criteria = _records(previous)
    new_requirements, new_criteria = _records(candidate)
    old = old_requirements | old_criteria
    new = new_requirements | new_criteria
    removed, added = old.keys() - new.keys(), new.keys() - old.keys()
    if retired & new.keys():
        raise WorkspaceError(
            "retired-id", "A retired requirement or criterion ID cannot be reused."
        )
    if type(lineage) is not dict:
        raise _lineage_error()
    if classification == "wording":
        if (
            removed
            or added
            or lineage
            or previous.snapshot.id != candidate.snapshot.id
            or any(
                old_requirements[key][0] != new_requirements[key][0]
                for key in old_requirements
            )
        ):
            raise _lineage_error()
    elif classification == "semantic":
        if removed or lineage:
            raise _lineage_error()
    elif classification == "retirement":
        if not removed or added or lineage:
            raise _lineage_error()
    elif classification in {"replacement", "split"}:
        if not removed or set(lineage) != removed:
            raise _lineage_error()
        successors = []
        for predecessor, targets in lineage.items():
            if (
                type(targets) is not list
                or not targets
                or (classification == "replacement" and len(targets) != 1)
                or any(
                    type(target) is not str
                    or target not in added
                    or (predecessor in old_requirements) != (target in new_requirements)
                    for target in targets
                )
            ):
                raise _lineage_error()
            successors.extend(targets)
        if set(successors) != added or len(successors) != len(added):
            raise _lineage_error()
        for predecessor in removed & old_criteria.keys():
            parent = predecessor.split("-AC", 1)[0]
            parent_successors = lineage.get(parent, [parent])
            if any(
                target.split("-AC", 1)[0] not in parent_successors
                for target in lineage[predecessor]
            ):
                raise WorkspaceError(
                    "criterion-lineage",
                    "Criterion successors must belong to a successor of their original requirement.",
                )
        if classification == "split" and all(
            len(targets) < 2 for targets in lineage.values()
        ):
            raise _lineage_error()
    else:
        raise _lineage_error()

    affected = set()
    if classification != "wording":
        changed = {key for key in old.keys() & new.keys() if old[key] != new[key]}
        affected = changed | {
            key.split("-AC", 1)[0] for key in changed if key in new_criteria
        }
    revisions = {
        key: previous._semantic_revisions.get(key, 1) + (key in affected)
        for key in sorted(old.keys() & new.keys())
    }
    return (
        replace(candidate, _semantic_revisions=revisions),
        sorted(removed),
        sorted(affected),
    )


def _typed_rule(kind, values):
    if type(values) is not dict:
        raise TypeError("rule")
    fields = dict(values)

    def items(name):
        value = fields[name]
        if type(value) is not list:
            raise TypeError("rule list")
        return value

    if kind == "numeric":
        for side in ("upper", "lower"):
            if fields.get(side) is not None:
                fields[side] = Bound(**fields[side])
        return NumericRule(**fields)
    if kind == "field":
        if fields.get("allowed_values") is not None:
            fields["allowed_values"] = tuple(items("allowed_values"))
        if fields.get("kind") == "decimal":
            for label in ("valid_example", "out_of_domain_example"):
                if isinstance(fields.get(label), str):
                    fields[label] = Decimal(fields[label])
            if fields.get("allowed_values") is not None:
                fields["allowed_values"] = tuple(
                    Decimal(value) for value in fields["allowed_values"]
                )
        return FieldRule(**fields)
    if kind == "combined-field":
        violations = items("violations")
        if any(type(item) is not list for item in violations):
            raise TypeError("rule violations")
        fields["violations"] = tuple(tuple(item) for item in violations)
        return CombinedFieldViolation(**fields)
    if kind == "workflow":
        fields["states"] = tuple(items("states"))
        fields["transitions"] = tuple(
            Transition(**item) for item in items("transitions")
        )
        return WorkflowRule(**fields)
    if kind == "failure":
        return DocumentedFailure(**fields)
    raise ValueError("Unknown rule kind")


def _safe_analysis(value):
    if type(value) is str:
        return safe_text(value) is not None
    if isinstance(value, dict):
        return all(_safe_analysis(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return all(map(_safe_analysis, value))
    return True


class LocalAuditWorkspace(ControlledWorkspace):
    def __init__(self, audit_id, snapshots, *, node, store):
        super().__init__(audit_id, snapshots, store=store)
        self._node = node
        self._preview_enabled = False
        self.proposals = []
        self.scope_reviews = []
        self.ai_attempts = []

    @staticmethod
    def _require_pin(snapshot):
        if isinstance(snapshot, UnavailablePin):
            raise WorkspaceError(
                "snapshot-unavailable",
                "The recorded Git pin is unavailable. Restore its exact objects and retry.",
            )

    def _select(self, baseline_id, *, mutable=False):
        row = super()._select(baseline_id, mutable=mutable)
        self._require_pin(row.context.baseline.snapshot)
        return row

    def _build_revision(self, baseline):
        row = super()._build_revision(baseline)
        if not _safe_analysis(asdict(row.context.analysis)):
            raise WorkspaceError(
                "analysis-content-withheld",
                "Static metadata could not pass output inspection.",
            )
        return row

    def stage(self, version, revision, format_, content, *, parent=None, reviewer=None):
        self._check_version(version)
        if parent != self._current:
            raise WorkspaceError(
                "stale-parent", "Open the current baseline before staging."
            )
        candidate = self._parse_baseline(revision, format_, content)
        if parent is None:
            self._activate(self._build_revision(candidate))
            return
        active = self._select(parent, mutable=True).context.baseline
        if (candidate.specification.id, candidate.snapshot.id) == (
            active.specification.id,
            active.snapshot.id,
        ):
            return
        if any(item["state"] == "pending" for item in self.proposals):
            raise WorkspaceError(
                "pending-revision",
                "Decide the current proposal before uploading another.",
            )
        identity = sha256(
            f"local-revision-v1:{parent}:{candidate.id}:{version}".encode()
        ).hexdigest()
        self.proposals.append(
            {
                "id": identity,
                "parent": parent,
                "candidate": replace(candidate, id=identity),
                "submitted_by": reviewer,
                "state": "pending",
            }
        )
        self._version += 1

    def decide_revision(
        self,
        baseline,
        version,
        *,
        proposal,
        decision,
        classification,
        rationale,
        lineage,
        reviewer,
    ):
        self._check_version(version)
        self._select(baseline, mutable=True)
        pending = next(
            (item for item in self.proposals if item["id"] == proposal), None
        )
        if (
            pending is None
            or pending["state"] != "pending"
            or pending["parent"] != baseline
        ):
            raise WorkspaceError(
                "stale-proposal",
                "Select the pending proposal for the current baseline.",
            )
        review = _reviewer(reviewer, rationale)
        if decision == "decline":
            pending.update(state="declined", **review)
            self._version += 1
            return
        if decision != "approve":
            raise _lineage_error()
        self._require_pin(pending["candidate"].snapshot)
        retired = {
            identifier
            for item in self.proposals
            for identifier in item.get("retired_ids", [])
        }
        candidate, removed, affected = _revise(
            self._revisions[baseline].context.baseline,
            pending["candidate"],
            classification,
            lineage,
            retired,
        )
        self._activate(self._build_revision(candidate))
        pending.update(
            state="approved",
            classification=classification,
            lineage=lineage,
            retired_ids=removed,
            changed_ids=affected,
            **review,
        )

    def confirm_rule(
        self,
        baseline,
        version,
        *,
        criterion,
        criterion_revision,
        kind,
        definition,
        rationale,
        reviewer,
    ):
        self._check_version(version)
        row = self._select(baseline, mutable=True)
        scoped = row.context.baseline.criterion_ref(criterion)
        if type(criterion_revision) is not int or criterion_revision != scoped.revision:
            raise WorkspaceError("stale-rule", "Select the current criterion revision.")
        review = _reviewer(reviewer, rationale)
        canonical = json.dumps(
            [baseline, criterion, kind, definition], ensure_ascii=True, sort_keys=True
        )
        identifier = sha256(canonical.encode("ascii")).hexdigest()
        try:
            parsed = _typed_rule(kind, definition)
        except (TypeError, ValueError, KeyError, InvalidOperation):
            raise WorkspaceError(
                "rule-definition", "Supply a structured definition for this rule type."
            ) from None
        accepted = row.context.baseline
        if (
            accepted.snapshot.commit == sample_audit.COMMIT
            and accepted.specification.sha256 == sample_audit.SPECIFICATION_DIGEST
            and isinstance(parsed, NumericRule)
            and parsed.field == sample_audit.DISCOUNT_FIELD
            and criterion != sample_audit.DISCOUNT_CRITERION
        ):
            raise WorkspaceError(
                "rule-criterion-mismatch",
                f"The sample discount rule belongs to {sample_audit.DISCOUNT_CRITERION}.",
            )
        rule = ConfirmedRule(
            RevisionRef(scoped.audit_id, baseline, identifier, 1),
            scoped,
            parsed,
            **review,
        )
        numeric_key = numeric_rule_key(rule)
        # Compare parsed field definitions, including their optional defaults,
        # without conflating values of different types (such as true and 1).
        field_key = serialize(parsed) if isinstance(parsed, FieldRule) else None
        if any(
            item.criterion == scoped
            and (
                item.revision.object_id == identifier
                or (numeric_key is not None and numeric_rule_key(item) == numeric_key)
                or (
                    field_key is not None
                    and isinstance(item.definition, FieldRule)
                    and serialize(item.definition) == field_key
                )
            )
            for item in row.rules
        ):
            return
        if any(case.criterion == scoped for case in row.context.cases):
            raise WorkspaceError(
                "rules-reviewed",
                "Use a new revision to change rules for an approved case.",
            )
        rules = (*row.rules, rule)
        generated = generate_cases(
            row.context.baseline, rules, analysis=row.context.analysis
        )
        previous = {case.revision: case for case in row.generation.drafts}
        retained = {case.revision: case for case in row.drafts}
        row.drafts = tuple(
            retained.get(case.revision, case)
            for case in generated.drafts
            if case.revision not in previous or case.revision in retained
        )
        # Edits have their own revision and must only survive while the source
        # draft remains valid under the full confirmed-rule set.
        current = {case.revision for case in generated.drafts}
        row.drafts += tuple(
            case
            for case in retained.values()
            if case.previous
            and _root_draft(case).revision in current
            and case not in row.drafts
        )
        row.generation, row.rules = generated, rules
        self._version += 1

    def review_scope(
        self, baseline, version, *, criterion, notice, rationale, reviewer
    ):
        self._check_version(version)
        row = self._select(baseline, mutable=True)
        ref = row.context.baseline.criterion_ref(criterion)
        if notice not in {item.id for item in row.context.analysis.notices}:
            raise WorkspaceError(
                "unknown-notice", "Select a scope notice from the current baseline."
            )
        details = _reviewer(reviewer, rationale)
        scopes = dict(row.context.scope_dependencies)
        selected = scopes.get(criterion, ())
        if notice in selected:
            raise WorkspaceError(
                "reviewed-scope",
                "This scope dependency already has an attributed review.",
            )
        scopes[criterion] = (*selected, notice)
        row.context = replace(row.context, scope_dependencies=tuple(scopes.items()))
        self.scope_reviews.append(
            {"criterion": asdict(ref), "notice": notice, **details}
        )
        self._version += 1

    def _revision_history(self):
        return [
            {
                **{key: value for key, value in item.items() if key != "candidate"},
                "commit": item["candidate"].snapshot.commit,
                "digest": item["candidate"].specification.sha256,
                "availability": "unavailable"
                if isinstance(item["candidate"].snapshot, UnavailablePin)
                else "available",
            }
            for item in self.proposals
        ]

    def _view(self, baseline_id, audit=None):
        result = super()._view(baseline_id, audit)
        selected = None
        selection = "unstaged"
        if "audit" in result:
            result["audit"] = self._product_export(result["audit"])
            selected = result["audit"]["baseline"]
            selection = (
                "current" if selected["id"] == result["current"] else "historical"
            )
        for revision in result["revisions"]:
            snapshot = self._revisions[revision["id"]].context.baseline.snapshot
            revision["availability"] = (
                "unavailable" if isinstance(snapshot, UnavailablePin) else "available"
            )
        return {
            **result,
            "revision_proposals": _safe_projection(self._revision_history()),
            "local_workflow": True,
            "runner": {
                "state": "unavailable",
                "open_gates": ["D03", "D08", "D09", "D11"],
                "selection": selection,
                "baseline": selected["id"] if selected else None,
                "commit": selected["commit"] if selected else None,
            },
        }

    def _product_export(self, audit):
        def receiving_reports(view):
            reports = []
            for original in view["reports"]:
                report = dict(original)
                report["receiving_baseline"] = report.pop("baseline")
                reports.append(report)
            return {**view, "reports": reports}

        current_reports = {report["id"]: report for report in audit["reports"]}
        selected = receiving_reports(audit)
        revalidated = {audit["baseline"]["id"]: selected}
        histories = []
        for capture in audit["verdict_history"]:
            identifier = capture["baseline"]["id"]
            if identifier not in revalidated:
                row = self._revisions[identifier]
                revalidated[identifier] = (
                    None
                    if isinstance(row.context.baseline.snapshot, UnavailablePin)
                    else receiving_reports(
                        self._vault.reopen(row.context, include_history=False)
                    )
                )
            live = revalidated[identifier]
            # Keep the capture unchanged under its original content-addressed ID.
            # A revoked or unavailable input cannot publish current evidence support.
            if live is None:
                projection = {
                    "baseline": capture["baseline"],
                    "reports": receiving_reports(
                        {
                            "reports": [
                                {
                                    **report,
                                    "integrity": current_reports[report["id"]][
                                        "integrity"
                                    ],
                                }
                                for report in capture["reports"]
                            ]
                        }
                    )["reports"],
                    "criteria": [],
                }
            else:
                projection = {
                    key: live[key] for key in ("baseline", "reports", "criteria")
                }
            histories.append(
                {
                    **projection,
                    "id": capture["id"],
                    "evaluation": "snapshot-unavailable"
                    if live is None
                    else "revalidated",
                    "as_recorded": capture,
                }
            )
        activity = ai_export(self.ai_attempts, audit["baseline"]["id"])
        return {
            **selected,
            "schema_version": 3 if activity else 2,
            "verdict_history": histories,
            "revision_history": _safe_projection(self._revision_history()),
            "scope_reviews": _safe_projection(self.scope_reviews),
            **({"ai_activity": activity} if activity else {}),
        }

    def export_snapshot(self, baseline_id):
        row = self._select(baseline_id if baseline_id is not None else self._current)
        audit = self._vault.reopen(row.context)
        view = self._view(row.context.baseline.id, audit)
        payload = _safe_projection(view["audit"])
        return {
            "view": view,
            "export": json.dumps(
                payload, ensure_ascii=True, sort_keys=True, separators=(",", ":")
            ),
        }


def _root_draft(case):
    while case.previous is not None:
        case = case.previous
    return case
