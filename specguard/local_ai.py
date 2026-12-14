"""Session-bound Groq consent and minimized Local Engineering evidence."""

import re
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from .ai import AIConfig, Approval, ControlledAI, Preview, Result
from .ai_payload import Selection, digest
from .groq import ENDPOINT, MODEL, _credential, _GroqWire, mock_groq_exchange
from .local_workflow_records import (
    FIXTURE_TRANSPORT,
    GATED_TRANSPORT,
    LIVE_TRANSPORT,
    MAX_AI_RECORDS,
)
from .workspace import WorkspaceError, _reviewer


def ai_error(code):
    message = {
        "ai-disabled": "Enable AI preview in the Local Engineering profile.",
        "consent-required": "Build and approve a fresh preview.",
        "consent-expired": "The local approval expired. Build and approve a fresh preview.",
        "stale-preview": "The audit context or preview changed. Build a new preview.",
        "in-progress": "This approval already has a dispatch in progress.",
        "ai-scope-required": "This audit or preview is outside the approved synthetic scope.",
        "ai-qualification-spent": "The qualification request has already been reserved.",
    }.get(code, "The AI operation could not complete.")
    return WorkspaceError(code, message)


@dataclass
class Pending:
    principal: str
    version: int
    controller: ControlledAI
    preview: Preview | None
    state: str
    approval: Approval | None = None
    reserved: bool = False

    def matches(self, workspace, principal, baseline):
        return (
            principal is not None
            and principal == self.principal
            and self.version == workspace._version
            and baseline == workspace._current
            and self.preview is not None
            and self.preview.audit_id == workspace.audit_id
            and self.preview.baseline_id == baseline
        )


class LocalAI:
    model = MODEL

    def __init__(self, enabled, environment, handler, *, live=False, scope=None):
        if (
            type(enabled) is not bool
            or type(live) is not bool
            or ((live or handler is not None) and not enabled)
            or (live and handler is not None)
        ):
            raise ValueError("Invalid local AI profile")
        self.qualification = None
        if live:
            from .groq_standard import StandardGroqExchange, approved_qualification

            self.qualification = approved_qualification()
        if scope is not None and (
            type(scope) is not dict
            or scope.keys() != {"source", "commit", "specification_sha256"}
            or scope["source"] not in ("public", "synthetic")
            or type(scope["commit"]) is not str
            or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", scope["commit"])
            or type(scope["specification_sha256"]) is not str
            or not re.fullmatch(r"[0-9a-f]{64}", scope["specification_sha256"])
        ):
            raise ValueError("Invalid local AI scope")
        self.scope = dict(scope) if scope is not None else None
        if live and self.scope != {
            "source": "synthetic",
            "commit": self.qualification[0],
            "specification_sha256": self.qualification[1],
        }:
            raise ValueError("Live Groq requires the authorized synthetic profile")
        self.enabled = enabled
        self.clock = time.monotonic
        self.pending = None
        self.in_flight = None
        self.wire = _GroqWire(
            _credential(environment) if enabled else None,
            allow_keyless_preview=not live,
        )
        if live:
            if self.wire.credential is None:
                raise ValueError("Live Groq credential is unavailable")
            self.transport = LIVE_TRANSPORT
            self.exchange = StandardGroqExchange(self.wire)
        elif handler is not None:
            self.transport = FIXTURE_TRANSPORT
            self.exchange = mock_groq_exchange(self.wire, handler)
        else:
            self.transport = GATED_TRANSPORT
            self.exchange = None

    def clear(self):
        self.pending = None

    def source_scope(self, baseline):
        if self.scope and (
            baseline.snapshot.commit == self.scope["commit"]
            and baseline.specification.sha256 == self.scope["specification_sha256"]
        ):
            return self.scope["source"]
        return None

    def require_dispatch_scope(self, workspace, baseline, preview):
        if self.qualification is None:
            return
        if self.source_scope(baseline) != "synthetic" or (
            preview.payload_digest != self.qualification[2]
        ):
            raise ai_error("ai-scope-required")
        if self.qualification_spent(workspace):
            raise ai_error("ai-qualification-spent")

    @staticmethod
    def qualification_spent(workspace):
        return any(
            record["transport"] == LIVE_TRANSPORT and "reserved_at" in record
            for record in workspace.ai_attempts
        )

    def project(self, workspace, baseline, principal):
        if not self.enabled and not workspace.ai_attempts:
            return None
        pending = self.pending
        attempts = []
        for record in workspace.ai_attempts:
            if record["baseline"] != baseline:
                continue
            active = (
                pending
                and pending.matches(workspace, principal, baseline)
                and record["id"] == pending.preview.id
            )
            attempt = dict(record)
            if not active and record["status"] == "consent-approved":
                attempt["status"] = "consent-inactive"
            elif not active and record["status"] == "dispatching":
                attempt["status"] = "interrupted"
            attempts.append(attempt)
        current = (
            self.enabled and baseline is not None and baseline == workspace._current
        )
        source_scope = (
            self.source_scope(workspace._select(baseline).context.baseline)
            if current
            else None
        )
        state, preview = ("ready" if current else "ai-disabled"), None
        if current and pending and pending.principal == principal:
            if pending.matches(workspace, principal, baseline):
                state, preview = pending.state, pending.preview
                if pending.approval and self.clock() >= pending.approval.expires_at:
                    state, preview = "consent-expired", None
            elif pending.preview is None and pending.version == workspace._version:
                state = pending.state
        return {
            "enabled": current,
            "mode": self.transport if current else "disabled",
            "dispatch_available": current
            and self.exchange is not None
            and (
                self.qualification is None
                or (
                    source_scope == "synthetic"
                    and preview is not None
                    and preview.payload_digest == self.qualification[2]
                    and not self.qualification_spent(workspace)
                )
            ),
            "source_scope": source_scope,
            "state": state,
            "attempts": attempts,
            "preview": {
                "id": preview.id,
                "endpoint": preview.endpoint,
                "model": MODEL,
                "payload": preview.payload.decode("utf-8"),
                "digest": preview.payload_digest,
                "redacted_classes": preview.redacted_classes,
            }
            if preview
            else None,
        }

    def apply(
        self, name, workspace, baseline, version, arguments, actor, principal, expiry
    ):
        workspace._check_version(version)
        row = workspace._select(baseline, mutable=True)
        if name == "review_ai":
            self._review(workspace, row, arguments, actor)
            return
        if not self.enabled or principal is None:
            raise ai_error("ai-disabled")
        if name == "preview_ai" and arguments.keys() == {"target_id", "artifact_id"}:
            self.clear()
            artifact = workspace._artifact(row, arguments["artifact_id"])
            controller = ControlledAI(
                row.context.baseline,
                row.context.analysis,
                config=AIConfig(True, ENDPOINT),
                wire=self.wire,
                clock=self.clock,
            )
            result = controller.preview(
                arguments["target_id"],
                (
                    Selection(
                        artifact.id, artifact.span.start_byte, artifact.span.end_byte
                    ),
                ),
            )
            self.pending = Pending(
                principal,
                version,
                controller,
                result if isinstance(result, Preview) else None,
                result.code if isinstance(result, Result) else "preview-built",
            )
            return
        if name != "consent_ai" or arguments.keys() != {"preview_id", "action"}:
            raise ai_error("invalid-request")
        pending = self.select(workspace, baseline, principal, arguments["preview_id"])
        action = arguments["action"]
        if action == "revoke" and pending.approval is not None:
            pending.controller.revoke(pending.approval)
            pending.approval = None
            record = self.record(workspace, pending.preview.id)
            record["status"] = pending.state = "consent-revoked"
            record["revoked_at"] = datetime.now(UTC).isoformat()
            return
        if pending.state != "preview-built" or action not in ("approve", "decline"):
            raise ai_error("consent-required")
        if len(workspace.ai_attempts) >= MAX_AI_RECORDS:
            raise ai_error("ai-history-limit")
        preview = pending.preview
        if action == "approve":
            approval = pending.controller.approve(
                preview, actor=actor, expires_at=expiry
            )
            if not isinstance(approval, Approval):
                raise ai_error(approval.code)
            pending.approval = approval
            status = "consent-approved"
        else:
            status = pending.controller.decline(preview).code
        decided_at = datetime.now(UTC)
        deadline = None
        if pending.approval:
            deadline = (
                decided_at + timedelta(seconds=max(0, expiry - self.clock()))
            ).isoformat()
        workspace.ai_attempts.append(
            {
                "id": preview.id,
                "audit_id": workspace.audit_id,
                "baseline": baseline,
                "version": version,
                "actor": actor,
                "decision": action,
                "status": status,
                "decided_at": decided_at.isoformat(),
                "expiry_policy": "local-session",
                "approval_deadline": deadline,
                "endpoint": ENDPOINT,
                "endpoint_digest": digest(ENDPOINT.encode("ascii")),
                "model": MODEL,
                "payload_digest": preview.payload_digest,
                "policy": preview.policy_version,
                "secret_policy": preview.secret_policy_version,
                "redacted_classes": preview.redacted_classes,
                "transport": self.transport,
                "send_outcome": "not-submitted",
                "suggestions": [],
            }
        )
        pending.state = status

    def select(self, workspace, baseline, principal, preview_id):
        pending = self.pending
        if not (
            pending
            and pending.matches(workspace, principal, baseline)
            and pending.preview.id == preview_id
        ):
            raise ai_error("stale-preview")
        return pending

    @staticmethod
    def record(workspace, preview_id):
        for attempt in workspace.ai_attempts:
            if attempt["id"] == preview_id:
                return attempt
        raise ai_error("consent-required")

    @staticmethod
    def complete(record, result):
        record["status"] = result.code
        record["completed_at"] = datetime.now(UTC).isoformat()
        record["rejections"] = [rejection.code for rejection in result.rejections]
        record["suggestions"] = [
            {
                "id": uuid4().hex,
                "target": asdict(proposal.target),
                "artifact_id": proposal.artifact_id,
                "path": proposal.path,
                "start_byte": proposal.start_byte,
                "end_byte": proposal.end_byte,
                "rationale": proposal.rationale,
                "uncertainty": proposal.uncertainty,
                "provenance": "inferred",
                "state": "awaiting-review",
            }
            for proposal in result.proposals
        ]

    def _review(self, workspace, row, arguments, actor):
        if arguments.keys() != {"suggestion_id", "decision", "rationale"}:
            raise ai_error("invalid-request")
        decision = arguments["decision"]
        if decision not in ("confirm", "reject"):
            raise ai_error("invalid-request")
        attributed = _reviewer(actor, arguments["rationale"])
        # A pasted credential must not become durable as a review rationale.
        if self.wire.credential and self.wire.credential in attributed["rationale"]:
            raise ai_error("unsafe-content")
        baseline = row.context.baseline
        for attempt in workspace.ai_attempts:
            if attempt["baseline"] != baseline.id:
                continue
            for suggestion in attempt["suggestions"]:
                if suggestion["id"] != arguments["suggestion_id"]:
                    continue
                if suggestion["state"] != "awaiting-review":
                    raise ai_error("suggestion-reviewed")
                target = suggestion["target"]
                target_id = target["object_id"]
                ref = (
                    baseline.criterion_ref(target_id)
                    if "-AC" in target_id
                    else baseline.requirement_ref(target_id)
                )
                if asdict(ref) != target:
                    raise ai_error("stale-preview")
                if decision == "confirm":
                    workspace._manual_trace(
                        row, target_id, suggestion["artifact_id"], **attributed
                    )
                suggestion["state"] = (
                    "confirmed" if decision == "confirm" else "rejected"
                )
                suggestion["review"] = {
                    **attributed,
                    "at": datetime.now(UTC).isoformat(),
                }
                workspace._version += 1
                return
        raise ai_error("stale-preview")


def ai_export(attempts, baseline):
    return [
        {
            **{key: value for key, value in attempt.items() if key != "suggestions"},
            "authorization": "historical",
            "status": "outcome-unavailable"
            if attempt["status"] == "dispatching"
            else attempt["status"],
            "reviews": [
                {
                    key: suggestion[key]
                    for key in (
                        "id",
                        "target",
                        "artifact_id",
                        "path",
                        "start_byte",
                        "end_byte",
                        "provenance",
                        "state",
                        "review",
                    )
                }
                for suggestion in attempt["suggestions"]
                if "review" in suggestion
            ],
        }
        for attempt in attempts
        if attempt["baseline"] == baseline
    ]
