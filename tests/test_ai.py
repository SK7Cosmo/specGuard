"""Independent byte, destination and authority oracles for SG-R013/R038/R039."""

import hashlib
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from threading import Event
from types import MappingProxyType
from unittest.mock import patch

from specguard import ai as ai_module
from specguard.ai import AIConfig, ControlledAI, ProviderReply
from specguard.ai_payload import Rejected, Selection, inspect_output_secrets
from specguard.baseline import stage_baseline
from specguard.evidence import AuditContext, ControlledEvidenceVault, EvidenceStore
from specguard.git_snapshot import Snapshot, SnapshotLocation
from specguard.specification import SpecFormat, stage_specification
from specguard.static_analysis import (
    Artifact,
    SourceSpan,
    StaticAnalysis,
    TraceLink,
    manual_link,
    review_candidate,
)

AUDIT = "private-fixture-audit"
TARGET = "SG-R013-AC01"
PATH = "app/trace.py"
ENDPOINT = "https://trace.example.invalid:8443/v1/proposals?mode=fixture"
SECOND = "https://redirect.example.invalid/v1/proposals"
EXCERPT = b"def selected():\n    return 1"
EXCERPT_END = len(EXCERPT)
SOURCE = EXCERPT + b"\n\ndef never_send_this():\n    return 2\n"
EXPECTED_BYTES = (
    b'{"schema":"specguard-trace-v1","target":{"id":"SG-R013-AC01",'
    b'"text":"Link only the selected artifact."},"excerpts":[{"artifact_id":"selected",'
    b'"path":"app/trace.py","start_byte":0,"end_byte":28,'
    b'"text":"def selected():\\n    return 1"}]}'
)


def staged(*, source=SOURCE, audit=AUDIT, commit="a"):
    specification = stage_specification(
        b"## SG-R013\nLink artifacts.\n### SG-R013-AC01\n"
        b"Link only the selected artifact.\n### SG-R013-AC02\nKeep fallback available.\n",
        SpecFormat.MARKDOWN,
    )
    oid = hashlib.sha1(f"blob {len(source)}\0".encode() + source).hexdigest()
    tree = hashlib.sha1(source).hexdigest()
    location = SnapshotLocation(commit * 40, tree, PATH, oid, "100644", len(source))
    snapshot = Snapshot(
        commit * 40,
        tree,
        MappingProxyType({PATH: location}),
        MappingProxyType({oid: source}),
        frozenset(),
    )
    baseline = stage_baseline(audit, specification, snapshot)
    span = SourceSpan(location, 0, min(len(EXCERPT), len(source)), 1, 1)
    artifact = Artifact("selected", "python-function", "selected", span)
    signal = TraceLink(
        "exact-fixture",
        baseline.criterion_ref(TARGET),
        artifact,
        "exact-id",
        "inferred",
        "candidate",
    )
    analysis = StaticAnalysis(
        snapshot.id,
        snapshot.commit,
        specification.id,
        baseline.id,
        "fixture-v1",
        "supported",
        (),
        (artifact,),
        (signal,),
        (),
        (
            baseline.requirement_ref("SG-R013"),
            baseline.criterion_ref(TARGET),
            baseline.criterion_ref("SG-R013-AC02"),
        ),
    )
    return AuditContext(baseline, analysis)


def proposal(**changes):
    return {
        "target_id": TARGET,
        "artifact_id": "selected",
        "path": PATH,
        "start_byte": 0,
        "end_byte": len(EXCERPT),
        "quote": EXCERPT.decode(),
        "rationale": "The selected function is related.",
        "uncertainty": "medium",
    } | changes


def reply(*rows):
    return ProviderReply(
        200,
        (
            json.dumps(
                {
                    "schema": "specguard-trace-v1",
                    "proposals": rows,
                }
            ).encode(),
        ),
    )


class Capture:
    def __init__(self, response=None):
        self.requests = []
        self.response = response if response is not None else reply(proposal())

    def start(self, request, authorize):
        authorize()
        self.requests.append(request)
        return self.receive

    def receive(self):
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class ControlledAITests(unittest.TestCase):
    def setUp(self):
        self.context = staged()
        self.transport = Capture()
        self.now = 10
        self.ai = ControlledAI(
            self.context.baseline,
            self.context.analysis,
            config=AIConfig(True, ENDPOINT),
            transport=self.transport,
            clock=lambda: self.now,
        )

    def preview(self, ai=None, *, end=EXCERPT_END):
        return (ai or self.ai).preview(TARGET, (Selection("selected", 0, end),))

    def approve(self, preview, ai=None, *, expires_at=None):
        return (ai or self.ai).approve(
            preview, actor="fixture-developer", expires_at=expires_at
        )

    def test_original_exact_bytes_and_destination_oracle_and_default_denial(self):
        disabled = ControlledAI(
            self.context.baseline, self.context.analysis, transport=self.transport
        )
        self.assertEqual(self.preview(disabled).code, "ai-disabled")
        self.assertEqual(disabled.dispatch(None, None, "disabled").code, "ai-disabled")
        self.assertEqual(self.transport.requests, [])
        preview = self.preview()
        self.assertEqual(preview.payload, EXPECTED_BYTES)
        self.assertEqual(
            preview.payload_digest, hashlib.sha256(EXPECTED_BYTES).hexdigest()
        )
        self.assertEqual(preview.endpoint, ENDPOINT)
        self.assertEqual(preview, self.preview())
        self.assertEqual(
            self.ai.dispatch(preview, None, "missing").code, "consent-required"
        )
        self.ai.decline(preview)
        self.assertEqual(
            self.ai.dispatch(preview, None, "declined").code, "consent-required"
        )
        self.assertEqual(self.transport.requests, [])
        approval = self.approve(preview)
        result = self.ai.dispatch(preview, approval, "exact")
        self.assertEqual(result.code, "complete")
        (sent,) = self.transport.requests
        self.assertEqual((sent.endpoint, sent.payload), (ENDPOINT, EXPECTED_BYTES))
        self.assertEqual(sent.method, "POST")
        self.assertFalse(sent.policy.follow_redirects or sent.policy.trust_env)
        self.assertTrue(sent.policy.verify_tls)
        self.assertEqual(sent.policy.allowed_endpoint, ENDPOINT)
        self.assertEqual(
            (
                sent.policy.connect_timeout,
                sent.policy.read_timeout,
                sent.policy.write_timeout,
                sent.policy.pool_timeout,
                sent.policy.max_response_bytes,
            ),
            (3, 20, 5, 2, 1_048_576),
        )
        self.assertNotIn(b"never_send_this", sent.payload)
        self.assertNotIn(AUDIT.encode(), sent.payload)
        self.assertEqual(self.ai.dispatch(preview, approval, "exact"), result)
        self.assertEqual(len(self.transport.requests), 1)
        self.assertEqual(
            self.ai.dispatch(preview, approval, "explicit-new").code, "complete"
        )
        self.assertEqual(len(self.transport.requests), 2)

    def test_mutations_expiry_revocation_and_explicit_reapproval(self):
        preview = self.preview()
        approval = self.approve(preview, expires_at=11)
        for changed in (
            preview._replace(payload=EXPECTED_BYTES + b" "),
            preview._replace(endpoint=SECOND),
            preview._replace(endpoint=ENDPOINT.replace(":8443", ":443")),
            preview._replace(endpoint=ENDPOINT.replace("/proposals", "/different")),
            preview._replace(endpoint=ENDPOINT.replace("mode=fixture", "mode=other")),
            preview._replace(baseline_id="other-baseline"),
            preview._replace(audit_id="other-audit"),
            preview._replace(payload_digest="wrong-digest"),
        ):
            self.assertEqual(
                self.ai.dispatch(changed, approval, "changed").code, "stale-preview"
            )
            self.assertEqual(self.approve(changed).code, "stale-preview")
        self.now = 11
        self.assertEqual(
            self.ai.dispatch(preview, approval, "expired").code, "consent-expired"
        )
        approval = self.approve(preview)
        self.ai.revoke(approval)
        self.assertEqual(
            self.ai.dispatch(preview, approval, "revoked").code, "consent-required"
        )
        approval = self.approve(preview)
        shorter = self.preview(end=len(EXCERPT) - 1)
        self.assertEqual(
            self.ai.dispatch(preview, approval, "old-body").code, "stale-preview"
        )
        self.assertEqual(self.approve(preview).code, "stale-preview")
        approval = self.approve(shorter)
        self.ai.configure(AIConfig(True, SECOND))
        self.assertEqual(
            self.ai.dispatch(shorter, approval, "old-endpoint").code, "stale-preview"
        )
        moved = self.preview()
        approval = self.approve(moved)
        for changed in (staged(commit="b"), staged(audit="another")):
            self.ai.set_context(changed.baseline, changed.analysis)
            self.assertEqual(
                self.ai.dispatch(moved, approval, "old-context").code, "stale-preview"
            )
            moved = self.preview()
            approval = self.approve(moved)
        self.assertEqual(self.transport.requests, [])
        self.assertEqual(self.ai.dispatch(moved, approval, "fresh").code, "complete")
        self.assertEqual(
            [(r.endpoint, r.payload) for r in self.transport.requests],
            [(SECOND, EXPECTED_BYTES)],
        )

    def test_pre_and_post_start_revocation_and_concurrent_replay(self):
        preview = self.preview()
        approval = self.approve(preview)
        waiting, permit_dispatch = Event(), Event()

        def delayed_dispatch():
            waiting.set()
            if not permit_dispatch.wait(5):
                raise AssertionError("test did not release dispatch")
            return self.ai.dispatch(preview, approval, "pre-start")

        with ThreadPoolExecutor(2) as pool:
            pending = pool.submit(delayed_dispatch)
            self.assertTrue(waiting.wait(5))
            self.ai.revoke(approval)
            permit_dispatch.set()
            self.assertEqual(pending.result(5).code, "consent-required")
        self.assertEqual(self.transport.requests, [])

        approval = self.approve(preview)
        receiving, permit_response = Event(), Event()

        def held_response():
            receiving.set()
            if not permit_response.wait(5):
                raise AssertionError("test did not release response")
            return reply(proposal())

        with (
            patch.object(self.transport, "receive", held_response),
            ThreadPoolExecutor(2) as pool,
        ):
            pending = pool.submit(self.ai.dispatch, preview, approval, "concurrent")
            try:
                self.assertTrue(receiving.wait(5))
                self.assertEqual(
                    self.ai.dispatch(preview, approval, "concurrent").code,
                    "in-progress",
                )
                self.ai.revoke(approval)
            finally:
                permit_response.set()
            self.assertEqual(pending.result(5).code, "authorization-changed")
        self.assertEqual(len(self.transport.requests), 1)
        self.assertEqual(self.ai.history()[-1].code, "authorization-changed")

    def test_concurrent_approvals_only_latest_and_context_bound_result(self):
        preview = self.preview()
        start = Event()

        def approve():
            if not start.wait(5):
                raise AssertionError("test did not release approval")
            return self.approve(preview)

        with ThreadPoolExecutor(2) as pool:
            pending = [pool.submit(approve) for _ in range(2)]
            start.set()
            approvals = [future.result(5) for future in pending]
        outcomes = [
            self.ai.dispatch(preview, approval, "same-key").code
            for approval in approvals
        ]
        self.assertCountEqual(outcomes, ["complete", "consent-required"])
        self.assertEqual(len(self.transport.requests), 1)

        different_index = replace(self.context.analysis, analyzer_version="fixture-v2")
        self.ai.set_context(self.context.baseline, different_index)
        preview = self.preview()
        approval = self.approve(preview)
        self.assertEqual(
            self.ai.dispatch(preview, approval, "same-key").code, "operation-conflict"
        )
        self.assertEqual(len(self.transport.requests), 1)

    def test_new_approval_after_dispatch_reuses_committed_operation(self):
        preview = self.preview()
        first = self.ai.dispatch(preview, self.approve(preview), "same-key")
        later = self.ai.dispatch(preview, self.approve(preview), "same-key")
        self.assertEqual(first.code, "complete")
        self.assertIs(later, first)
        self.assertEqual(len(self.transport.requests), 1)

    def test_final_expiry_and_inspection_fail_closed_before_capture(self):
        preview = self.preview()
        approval = self.approve(preview, expires_at=11)

        def expiry_during_scan(content):
            if content == EXPECTED_BYTES:
                self.now = 11
            return inspect_output_secrets(content)

        with patch(
            "specguard.ai_payload.inspect_output_secrets",
            side_effect=expiry_during_scan,
        ):
            self.assertEqual(
                self.ai.dispatch(preview, approval, "expiry").code, "consent-expired"
            )
        approval = self.approve(preview)

        def fail_during_scan(content):
            if content == EXPECTED_BYTES:
                raise RuntimeError("sk-synth-DetectorLeak0001")
            return inspect_output_secrets(content)

        with patch(
            "specguard.ai_payload.inspect_output_secrets", side_effect=fail_during_scan
        ):
            self.assertEqual(
                self.ai.dispatch(preview, approval, "failed-scan").code,
                "inspection-incomplete",
            )
        self.assertEqual(
            self.ai.dispatch(preview, approval, "next").code, "stale-preview"
        )
        self.assertEqual(self.transport.requests, [])
        self.assertNotIn("DetectorLeak", repr(self.ai.history()))

    def test_response_validation_cannot_publish_to_a_replaced_audit(self):
        preview = self.preview()
        approval = self.approve(preview)
        validating, permit_validation = Event(), Event()
        validate = ai_module.normalize_response

        def held_validation(*args):
            validating.set()
            if not permit_validation.wait(5):
                raise AssertionError("test did not release validation")
            return validate(*args)

        with (
            patch.object(ai_module, "normalize_response", held_validation),
            ThreadPoolExecutor(1) as pool,
        ):
            pending = pool.submit(self.ai.dispatch, preview, approval, "old-audit")
            try:
                self.assertTrue(validating.wait(5))
                moved = staged(audit="different-audit")
                self.ai.set_context(moved.baseline, moved.analysis)
                current = self.preview()
                self.approve(current)
            finally:
                permit_validation.set()
            result = pending.result(5)
        self.assertEqual((result.code, result.proposals), ("authorization-changed", ()))
        self.assertEqual(len(self.transport.requests), 1)

    def test_endpoint_policy_and_live_path_denial(self):
        for endpoint in (
            "http://trace.example.invalid/v1/proposals",
            ENDPOINT + "#fragment",
            "https://user:pass@trace.example.invalid/v1/proposals",
            "https://trace.example.invalid:08443/v1/proposals",
            "https://trace.example.invalid:65536/v1/proposals",
            "https://trace.example.invalid./v1/proposals",
            "https://trace.example.invalid\\@different.invalid/v1/proposals",
            "https://trace.example.invalid/%2e%2e/alternate",
            "https://trace.example.invalid/a/../alternate",
            "https://127.0.0.1/v1/proposals",
            "https://2130706433/trace",
            "https://0x7f.0.0.1/trace",
            "https://[::1]/trace",
            "https://trace.example.invalid\t/v1/proposals",
            "https://trace.example.invalid/v1/proposals?password=fixture",
        ):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(
                    self.ai.configure(AIConfig(True, endpoint)).code,
                    "endpoint-not-approved",
                )
                self.assertEqual(self.preview().code, "endpoint-not-approved")
        self.assertEqual(self.transport.requests, [])
        no_transport = ControlledAI(
            self.context.baseline,
            self.context.analysis,
            config=AIConfig(True, ENDPOINT),
        )
        preview = self.preview(no_transport)
        self.assertEqual(
            no_transport.dispatch(
                preview, self.approve(preview, no_transport), "gates-open"
            ).code,
            "transport-gated",
        )

    def test_original_redaction_and_failure_oracles_across_sinks(self):
        for sentinel in (
            b"sk-synth-SentinelValue0001",
            b'password = "SyntheticSecret"',
            b"-----BEGIN RSA PRIVATE KEY-----",
        ):
            with self.subTest(sentinel=sentinel):
                # Deliberately select adjacent clean bytes. A boundary-cut token
                # must not defeat the complete pinned-source inspection.
                source = EXCERPT + b"\n" + sentinel
                context = staged(source=source)
                self.ai.set_context(context.baseline, context.analysis)
                preview = self.preview()
                self.assertEqual(len(preview.redacted_classes), 1)
                self.assertIn(b"[REDACTED]", preview.payload)
                self.assertNotIn(sentinel, preview.payload)
                self.assertNotIn(EXCERPT, preview.payload)
                self.transport.response = reply()
                self.ai.dispatch(
                    preview, self.approve(preview), "redact-" + preview.baseline_id
                )
                self.assertNotIn(sentinel, self.transport.requests[-1].payload)
                self.assertNotIn(sentinel, repr(self.ai.history()).encode())
        vault = ControlledEvidenceVault(AUDIT, EvidenceStore())
        store = vault.store
        log_secret = "sk-synth-LogSecretValue0001"
        report = vault.import_report(
            self.context.baseline,
            (
                f"<testsuite><testcase name='previous'><system-out>{log_secret}"
                "</system-out></testcase></testsuite>"
            ).encode(),
            key="previous-log",
            source="synthetic report",
            acquired_at=datetime(2026, 11, 29, tzinfo=UTC),
        )
        prior = vault.export_json(self.context)
        self.assertNotIn(log_secret.encode(), prior)
        self.assertNotIn(
            log_secret.encode(), store.read_artifact(report.artifact_digest)
        )
        self.ai.set_context(self.context.baseline, self.context.analysis)
        with patch(
            "specguard.ai_payload.inspect_output_secrets",
            side_effect=RuntimeError("sk-synth-DetectorLeak0001"),
        ):
            self.assertEqual(self.preview().code, "inspection-incomplete")
        self.assertEqual(vault.export_json(self.context), prior)
        self.assertNotIn("DetectorLeak", repr(self.ai.history()))
        self.assertEqual(
            self.ai.dispatch(None, None, "inspection").code, "stale-preview"
        )
        self.assertEqual(len(self.transport.requests), 3)

    def test_request_input_and_resource_validation(self):
        for target, selections in (
            ("SG-R999", (Selection("selected", 0, 5),)),
            (TARGET, (Selection("invented", 0, 5),)),
            (TARGET, (Selection("selected", True, 5),)),
            (TARGET, (Selection("selected", 0, 29),)),
            (TARGET, (Selection("selected", 4, 4),)),
            (TARGET, (Selection("selected", 0, 5),) * 2),
            (TARGET, (Selection("selected", 0, 5),) * 9),
            (TARGET, []),
            (TARGET, ()),
        ):
            self.assertEqual(
                self.ai.preview(target, selections).code, "invalid-selection"
            )
        big = staged(source=EXCERPT + b"x" * 1_048_576)
        self.ai.set_context(big.baseline, big.analysis)
        self.assertEqual(self.preview().code, "request-limit")
        source = b'\\"\n\t' * 1024
        staged_large = staged(source=source)
        location = staged_large.analysis.artifacts[0].span.source
        artifacts = tuple(
            Artifact(
                f"span-{i}",
                "python-function",
                "fixture",
                SourceSpan(location, 0, len(source), 1, 1),
            )
            for i in range(5)
        )
        self.ai.set_context(
            staged_large.baseline, replace(staged_large.analysis, artifacts=artifacts)
        )
        selections = tuple(Selection(item.id, 0, len(source)) for item in artifacts)
        self.assertEqual(self.ai.preview(TARGET, selections).code, "request-limit")
        self.assertEqual(self.transport.requests, [])

    def test_original_mixed_reference_validation_and_reviewer_boundary(self):
        vault = ControlledEvidenceVault(AUDIT, EvidenceStore())
        prior = vault.export_json(self.context)
        preview = self.preview()
        approval = self.approve(preview)
        self.transport.response = reply(
            proposal(rationale="<script>do not execute</script>"),
            proposal(target_id="SG-R999"),
            proposal(path="invented.py"),
            proposal(end_byte=200),
            proposal(quote="invented text"),
            proposal(target_id="SG-R013-AC02"),
        )
        result = self.ai.dispatch(preview, approval, "mixed")
        (candidate,) = result.proposals
        self.assertEqual(
            (candidate.provenance, candidate.state), ("inferred", "awaiting-review")
        )
        self.assertEqual(candidate.target, self.context.baseline.criterion_ref(TARGET))
        self.assertEqual((candidate.artifact_id, candidate.path), ("selected", PATH))
        self.assertEqual((candidate.start_byte, candidate.end_byte), (0, len(EXCERPT)))
        self.assertEqual(candidate.rationale, "<script>do not execute</script>")
        self.assertEqual(
            [reason.code for reason in result.rejections],
            [
                "unknown-target",
                "unknown-artifact",
                "invalid-span",
                "invalid-quote",
                "unrequested-target",
            ],
        )
        self.assertEqual(vault.export_json(self.context), prior)
        link = manual_link(
            self.context.analysis,
            candidate.target,
            self.context.analysis.artifacts[0],
            reviewer="human",
            rationale="Independent review",
        )
        self.assertEqual(
            (link.origin, link.provenance), ("manual", "reviewer-confirmed")
        )
        reviewed = review_candidate(
            self.context.analysis,
            "exact-fixture",
            "confirmed",
            reviewer="human",
            rationale="Independent deterministic review",
        )
        self.assertEqual((reviewed.origin, reviewed.state), ("exact-id", "confirmed"))
        self.assertEqual(candidate.state, "awaiting-review")
        object.__setattr__(candidate.target, "object_id", "SG-R999")
        replay = self.ai.dispatch(preview, approval, "mixed")
        self.assertEqual(replay.proposals[0].target.object_id, TARGET)

    def test_duplicate_and_conflicting_rows(self):
        preview = self.preview()
        approval = self.approve(preview)
        self.transport.response = reply(proposal(), proposal())
        result = self.ai.dispatch(preview, approval, "duplicate")
        self.assertEqual(len(result.proposals), 1)
        self.assertEqual(result.rejections[0].code, "duplicate-proposal")
        self.transport.response = reply(
            proposal(), proposal(rationale="Different account.")
        )
        result = self.ai.dispatch(preview, approval, "conflict")
        self.assertEqual(result.code, "no-valid-proposals")
        self.assertEqual(result.proposals, ())
        self.assertEqual({r.code for r in result.rejections}, {"conflicting-proposal"})

    def test_original_provider_failures_redirect_and_prior_audit_state(self):
        vault = ControlledEvidenceVault(AUDIT, EvidenceStore())
        capture = vault.capture(self.context)
        prior = vault.export_json(self.context)
        preview = self.preview()
        approval = self.approve(preview)
        for index, (response, code) in enumerate(
            (
                (TimeoutError("sk-synth-TransportLeak0001"), "provider-timeout"),
                (RuntimeError("sk-synth-TransportLeak0001"), "transport-failed"),
                (
                    ProviderReply(502, (b"sk-synth-TransportLeak0001",)),
                    "provider-status",
                ),
                (ProviderReply(302, (SECOND.encode(),)), "provider-redirect"),
                (ProviderReply(200, (b"{malformed",)), "invalid-response"),
                (ProviderReply(200, (b" " * 1_048_576, b" ")), "response-limit"),
                (ProviderReply(200, (b'{"schema":1,"schema":2}',)), "invalid-response"),
                (reply(proposal(target_id="SG-R999")), "no-valid-proposals"),
                (reply(proposal(verdict="verified")), "invalid-response"),
                (reply(proposal(evidence_ids=["invented"])), "invalid-response"),
                (reply(proposal(audit_id="other-audit")), "invalid-response"),
                (reply(proposal(baseline_id="other-baseline")), "invalid-response"),
                (reply(proposal(expected="manufactured outcome")), "invalid-response"),
                (reply(proposal(tool_calls=["run"])), "invalid-response"),
                (
                    reply(proposal(rationale="password = SyntheticSecret")),
                    "no-valid-proposals",
                ),
            )
        ):
            self.transport.response = response
            result = self.ai.dispatch(preview, approval, f"provider-error-{index}")
            self.assertEqual((result.code, result.proposals), (code, ()))
            self.assertNotIn("TransportLeak", repr(result) + repr(self.ai.history()))
            self.assertEqual(vault.export_json(self.context), prior)
            self.assertIn(capture.encode(), prior)
        self.assertEqual(len(self.transport.requests), 15)
        self.assertTrue(
            all(sent.endpoint == ENDPOINT for sent in self.transport.requests)
        )

    def test_status_and_stream_errors_cannot_echo_or_trigger_a_second_request(self):
        preview = self.preview()
        approval = self.approve(preview)
        touched = []

        def rejected_stream():
            touched.append(True)
            yield b"\x00"
            raise Rejected("sk-synth-StreamLeak0001")

        self.transport.response = ProviderReply(307, rejected_stream())
        self.assertEqual(
            self.ai.dispatch(preview, approval, "redirect").code, "provider-redirect"
        )
        self.assertEqual(touched, [])
        self.transport.response = ProviderReply(200, rejected_stream())
        self.assertEqual(
            self.ai.dispatch(preview, approval, "stream").code, "transport-failed"
        )
        self.assertEqual(touched, [True])
        self.assertEqual(len(self.transport.requests), 2)
        self.assertNotIn("StreamLeak", repr(self.ai.history()))


if __name__ == "__main__":
    unittest.main()
