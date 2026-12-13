"""Independent fixture outcomes transcribed from TEST_PLAN.md and verification policy."""

import hashlib
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from types import MappingProxyType
from unittest.mock import patch

from specguard.adversarial_rules import (
    ConfirmedRule,
    DocumentedFailure,
    approve_case,
    generate_cases,
    link_case_test,
)
from specguard.baseline import stage_baseline
from specguard.domain import RevisionRef
from specguard.evidence import (
    AssertionReview,
    AuditContext,
    Clarification,
    ControlledEvidenceVault,
    EvidenceStore,
)
from specguard.git_snapshot import Snapshot, SnapshotLocation
from specguard.junit import (
    MAX_REPORT_BYTES,
    MAX_TEST_CASES,
    MAX_XML_DEPTH,
    ReportRejected,
    parse_junit,
)
from specguard.specification import SpecFormat, stage_specification
from specguard.static_analysis import analyze_staged_snapshot, manual_link

FIELD = "SG-R018-AC01"
NOTICE = "SG-R018-AC02"
EXPECTED = "The exported audit contains evidence_ids."
SOURCE = b"""raise RuntimeError("Pinned fixture source must not execute")
def test_export():
    export_record = build_audit_export()
    assert "evidence_ids" in export_record

def test_unrelated():
    export_record = {"other": True}
    assert "other" in export_record

def test_unsupported():
    export_record = {}
    assert any(export_record)

def test_conditional():
    if False:
        assert "evidence_ids" in export_record
"""
PATH = "tests/test_export.py"
CLASS = "tests.test_export"
STUB_PATH = "api/preview.py"
STUB_SOURCE = b"""from fastapi import FastAPI
app = FastAPI()

@app.get("/preview")
def preview():
    pass
"""
WHEN = datetime(2026, 11, 29, 8, tzinfo=UTC)
SPEC = f"""## SG-R018
Export the audit.
### {FIELD}
{EXPECTED}
### {NOTICE}
Expose coverage diagnostics.
""".encode()


def fixture(*, coverage="partial", commit="a", spec=SPEC, source=SOURCE):
    files = {PATH: source, STUB_PATH: STUB_SOURCE} if coverage != "unsupported" else {}
    if coverage != "supported":
        files["legacy/service.rb"] = b"class Sample; end\n"
    locations, blobs = {}, {}
    tree = hashlib.sha1(
        b"".join(path.encode() + b"\0" + raw for path, raw in sorted(files.items()))
    ).hexdigest()
    for path, raw in files.items():
        oid = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        locations[path] = SnapshotLocation(
            commit * 40, tree, path, oid, "100644", len(raw)
        )
        blobs[oid] = raw
    snapshot = Snapshot(
        commit * 40,
        tree,
        MappingProxyType(locations),
        MappingProxyType(blobs),
        frozenset(),
    )
    baseline = stage_baseline(
        "fixture-audit", stage_specification(spec, SpecFormat.MARKDOWN), snapshot
    )
    return AuditContext(baseline, analyze_staged_snapshot(baseline))


def report(*cases):
    rows = []
    for name, result in cases:
        child = {
            "passed": "",
            "failed": "<failure>safe fixture</failure>",
            "skipped": "<skipped/>",
            "error": "<error/>",
        }[result]
        rows.append(f'<testcase classname="{CLASS}" name="{name}">{child}</testcase>')
    return (
        "<testsuites><testsuite>" + "".join(rows) + "</testsuite></testsuites>"
    ).encode()


class JUnitTests(unittest.TestCase):
    def test_original_four_outcomes_and_invalid_structures(self):
        cases = (
            ("passed", "passed"),
            ("failed", "failed"),
            ("error", "error"),
            ("skip", "skipped"),
        )
        self.assertEqual(
            {case.name: case.outcome for case in parse_junit(report(*cases))},
            dict(cases),
        )
        invalid = (
            (b"<testsuite><testcase", "malformed-xml"),
            (b"<testcase name='x'/>", "unsupported-structure"),
            (b"<testsuite><testcase/></testsuite>", "invalid-test-identity"),
            (
                b"<testsuite><testcase name='x'><failure/><error/></testcase></testsuite>",
                "multiple-test-outcomes",
            ),
            (
                b"<testsuite><system-out><testcase name='x'/></system-out></testsuite>",
                "unsupported-structure",
            ),
            (
                b"<testsuite><testcase name='x'><ns:failure xmlns:ns='urn:example'/></testcase></testsuite>",
                "unsupported-structure",
            ),
            (
                b"<testsuite><testcase name='x'>unexpected</testcase></testsuite>",
                "unsupported-structure",
            ),
            (
                b"<testsuite><testcase name='x'/><testcase name='x'/></testsuite>",
                "duplicate-test-identity",
            ),
            (b"<testsuite/>", "no-test-results"),
            (
                b"<testsuite failures='0'><testcase name='x'><failure/></testcase></testsuite>",
                "inconsistent-suite-counter",
            ),
            (b"<testsuite>\xff</testsuite>", "invalid-utf8"),
        )
        for data, code in invalid:
            with self.subTest(code=code), self.assertRaises(ReportRejected) as err:
                parse_junit(data)
            self.assertEqual(err.exception.code, code)

    def test_junit_byte_depth_and_result_boundaries(self):
        prefix = b"<testsuite><testcase name='ok'/><system-out>"
        suffix = b"</system-out></testsuite>"
        accepted = (
            prefix + b"x" * (MAX_REPORT_BYTES - len(prefix) - len(suffix)) + suffix
        )
        self.assertEqual(parse_junit(accepted)[0].name, "ok")
        with self.assertRaisesRegex(ReportRejected, "report-byte-limit"):
            parse_junit(accepted + b" ")
        for depth in (MAX_XML_DEPTH - 1, MAX_XML_DEPTH):
            nested = (
                b"<testsuite>" * (depth - 1)
                + b"<testcase name='ok'/>"
                + b"</testsuite>" * (depth - 1)
            )
            self.assertEqual(parse_junit(nested)[0].name, "ok")
        with self.assertRaisesRegex(ReportRejected, "xml-depth-limit"):
            parse_junit(b"<testsuite>" + nested + b"</testsuite>")
        rows = b"".join(
            f"<testcase name='test_{number}'/>".encode()
            for number in range(MAX_TEST_CASES)
        )
        self.assertEqual(
            len(parse_junit(b"<testsuite>" + rows + b"</testsuite>")), MAX_TEST_CASES
        )
        with self.assertRaisesRegex(ReportRejected, "testcase-count-limit"):
            parse_junit(b"<testsuite>" + rows + b"<testcase name='extra'/></testsuite>")

    def test_forbidden_xml_before_parser_and_no_external_resolution(self):
        for declaration in (
            b"<!DOCTYPE testsuite SYSTEM 'file:///synthetic-sentinel'>",
            b"<!DOCTYPE testsuite SYSTEM 'http://127.0.0.1:9/synthetic-sentinel'>",
            b"<!DOCTYPE testsuite [<!ENTITY demo 'expansion-sentinel'>]>",
        ):
            with (
                self.subTest(declaration=declaration),
                patch("specguard.junit.XMLParser") as parser,
            ):
                with self.assertRaisesRegex(
                    ReportRejected, "forbidden-xml-declaration"
                ):
                    parse_junit(declaration + report(("safe", "passed")))
                parser.assert_not_called()
        with self.assertRaisesRegex(ReportRejected, "unsupported-structure"):
            parse_junit(
                b"<testsuite xmlns:x='http://www.w3.org/2001/XInclude'><x:include href='file:///sentinel'/></testsuite>"
            )
        with self.assertRaisesRegex(ReportRejected, "invalid-utf8"):
            parse_junit("<testsuite/>".encode("utf-16"))
        with self.assertRaisesRegex(ReportRejected, "unsupported-xml-encoding"):
            parse_junit(
                b"<?xml version='1.0' encoding='latin1'?>" + report(("safe", "passed"))
            )
        with self.assertRaisesRegex(ReportRejected, "forbidden-processing-instruction"):
            parse_junit(
                b"<?xml-stylesheet href='file:///sentinel'?>"
                + report(("safe", "passed"))
            )

    def test_scan_failure_is_closed_and_decoded_names_are_checked(self):
        with (
            patch(
                "specguard.junit.inspect_covered_secrets",
                side_effect=OSError("private scanner detail"),
            ),
            self.assertRaisesRegex(ReportRejected, "^report-inspection-incomplete$"),
        ):
            parse_junit(report(("safe", "passed")))
        case = parse_junit(
            b"<testsuite><testcase name='sk&#45;synth&#45;0123456789abcd'/></testsuite>"
        )[0]
        self.assertTrue(case.identity_withheld)
        self.assertIsNone(case.name)


class FaultStore(EvidenceStore):
    def __init__(self):
        super().__init__()
        self.interrupt = False
        self.tamper = set()

    def before_import_publish(self):
        if self.interrupt:
            raise InterruptedError("fixture only")

    def read_artifact(self, digest):
        data = super().read_artifact(digest)
        if digest in self.tamper:
            return data[:-1] + bytes([data[-1] ^ 1])
        return data


class VaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = fixture()

    def setUp(self):
        self.store = FaultStore()
        self.vault = ControlledEvidenceVault("fixture-audit", self.store)
        self.baseline = self.context.baseline
        self.test = self.indexed("test_export")

    def indexed(self, name):
        return next(
            a
            for a in self.context.analysis.artifacts
            if a.kind == "python-test" and a.name == name
        )

    def import_(self, key, data, *, baseline=None, source=None):
        return self.vault.import_report(
            baseline or self.baseline,
            data,
            key=key,
            source=source or key,
            acquired_at=WHEN,
        )

    def reviewed(
        self,
        item,
        *,
        test=None,
        ref=None,
        case=None,
        statement='assert "evidence_ids" in export_record',
        line=4,
        observed="failed",
        relevance="relevant",
        **kwargs,
    ):
        test = test or self.test
        return AssertionReview(
            report_id=item.id,
            result_id=item.results[0].id,
            criterion=ref or self.baseline.criterion_ref(FIELD),
            test_id=test.id,
            line=line,
            statement=statement,
            expected=EXPECTED,
            observed=observed,
            observation="controlled assertion trace",
            relevance=relevance,
            reviewer="Fixture reviewer",
            rationale="The independent oracle checks the required export field.",
            case=case,
            **kwargs,
        )

    def criterion(self, context=None, key=FIELD):
        view = self.vault.reopen(context or self.context)
        return next(
            row for row in view["criteria"] if row["criterion"]["object_id"] == key
        )

    def test_import_atomic_retry_interruption_redaction_and_idempotency(self):
        clean = report(("test_export", "passed"))
        original = self.import_("normal", clean)
        self.assertEqual(original.provenance, "imported")
        self.assertEqual(self.import_("normal", clean), original)
        self.assertEqual(self.import_("retry-key", clean, source="normal"), original)
        review = self.reviewed(original, observed="passed")
        link = manual_link(
            self.context.analysis,
            review.criterion,
            self.test,
            reviewer="Link reviewer",
            rationale="The pinned test is associated",
        )
        context = replace(self.context, links=(link,))
        self.vault.record_review(context, review)
        captured = self.vault.capture(context)
        with self.assertRaisesRegex(ValueError, "idempotency-conflict"):
            self.import_("normal", report(("test_export", "failed")))
        with self.assertRaisesRegex(ReportRejected, "malformed-xml"):
            self.import_("invalid", b"<testsuite>")
        hostile = b"<!DOCTYPE testsuite SYSTEM 'file:///ignored'>" + clean
        with self.assertRaisesRegex(ReportRejected, "forbidden-xml-declaration"):
            self.import_("forbidden", hostile)
        self.store.interrupt = True
        retry = report(("test_unrelated", "passed"))
        with self.assertRaisesRegex(ValueError, "interrupted"):
            self.import_("interrupt", retry)
        view = self.vault.reopen(context)
        self.assertEqual([r["id"] for r in view["reports"]], [original.id])
        self.assertEqual(view["links"][0]["id"], link.id)
        self.assertEqual(view["links"][0]["provenance"], "reviewer-confirmed")
        self.assertEqual(view["findings"][0]["span"]["source"]["path"], STUB_PATH)
        self.assertEqual(view["coverage"]["status"], "partial")
        self.assertEqual(view["verdict_history"][0]["id"], captured)
        self.assertEqual(view, json.loads(self.vault.export_json(context)))
        self.assertIn("interrupted", {o["reason"] for o in view["operations"]})
        self.store.interrupt = False
        recovered = self.import_("interrupt", retry)
        self.assertEqual(recovered, self.import_("interrupt", retry))
        sensitive = b"""<testsuite><testcase name='sk-synth-Abcd0123456789'><failure message='password=secret-probe'>-----BEGIN PRIVATE KEY-----</failure></testcase></testsuite>"""
        redacted = self.import_("safe-source", sensitive)
        self.assertIsNone(redacted.results[0].name)
        exported = self.vault.export_json(self.context)
        for secret in (b"Abcd0123456789", b"secret-probe", b"PRIVATE KEY"):
            self.assertNotIn(secret, exported)
            self.assertNotIn(secret, self.store.read_artifact(redacted.artifact_digest))

    def test_simultaneous_retries_and_report_order_independence(self):
        first, second = ("test_export", "passed"), ("test_unrelated", "error")
        original = report(first, second)
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(
                pool.map(lambda _: self.import_("concurrent", original), range(8))
            )
        self.assertTrue(all(item == results[0] for item in results))
        self.assertEqual(len(self.vault.reopen(self.context)["operations"]), 1)
        reordered = self.import_(
            "reordered", report(second, first), source="concurrent"
        )
        self.assertEqual(results[0], reordered)

    def test_relevant_failure_unrelated_pass_unsupported_and_unverified(self):
        failed = self.import_("omitted-field", report(("test_export", "failed")))
        unrelated = self.import_("other-field", report(("test_unrelated", "passed")))
        unsupported = self.import_(
            "unsupported", report(("test_unsupported", "passed"))
        )
        unverified = self.import_("unverified", report(("test_export", "passed")))
        conditional = self.import_(
            "conditional", report(("test_conditional", "passed"))
        )
        for review in (
            self.reviewed(
                unrelated,
                test=self.indexed("test_unrelated"),
                statement='assert "other" in export_record',
                line=8,
                observed="passed",
                relevance="irrelevant",
            ),
            self.reviewed(
                unsupported,
                test=self.indexed("test_unsupported"),
                statement="assert any(export_record)",
                line=12,
                observed="passed",
            ),
            self.reviewed(unverified, observed=None),
            self.reviewed(
                conditional,
                test=self.indexed("test_conditional"),
                line=16,
                observed="passed",
            ),
        ):
            self.vault.record_review(self.context, review)
        row = self.criterion()
        self.assertEqual(row["verdict"], "unresolved")
        self.assertTrue(
            {
                "irrelevant-assertion",
                "unsupported-assertion",
                "unverified-assertion-outcome",
            }
            <= set(row["reason_codes"])
        )
        self.vault.record_review(self.context, self.reviewed(failed))
        row = self.criterion()
        self.assertEqual(row["verdict"], "failed")
        self.assertEqual(len(row["evidence_ids"]), 1)
        self.assertIn("assertion-mismatch", row["reason_codes"])
        missing = self.import_("setup-error", report(("test_export", "error")))
        self.vault.record_review(self.context, self.reviewed(missing, observed=None))
        self.assertEqual(self.criterion()["verdict"], "failed")
        self.assertIn("test-error", self.criterion()["reason_codes"])

    def test_unknown_and_mismatched_associations_and_test_only_trace(self):
        item = self.import_("report", report(("test_export", "passed")))
        review = self.reviewed(item, observed="passed")
        for invalid, code in (
            (replace(review, report_id="absent"), "unknown-report"),
            (replace(review, result_id="absent"), "unknown-result"),
            (replace(review, test_id="absent"), "unknown-test"),
            (
                replace(
                    review,
                    criterion=replace(review.criterion, object_id="SG-R018-AC98"),
                ),
                "unknown-criterion",
            ),
            (
                replace(
                    review,
                    requirement=self.baseline.requirement_ref("SG-R018"),
                    criterion=replace(review.criterion, revision=2),
                ),
                "stale-criterion",
            ),
            (
                replace(
                    review,
                    requirement=replace(
                        self.baseline.requirement_ref("SG-R018"), object_id="SG-R999"
                    ),
                ),
                "unknown-requirement",
            ),
            (
                replace(review, test_id=self.indexed("test_unrelated").id),
                "test-identity-mismatch",
            ),
            (
                replace(
                    review,
                    case=RevisionRef("fixture-audit", self.baseline.id, "absent", 1),
                ),
                "unknown-approved-case",
            ),
        ):
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, code):
                self.vault.record_review(self.context, invalid)
        link = manual_link(
            self.context.analysis,
            review.criterion,
            self.test,
            reviewer="Fixture reviewer",
            rationale="A test is indexed",
        )
        view = self.vault.reopen(replace(self.context, links=(link,)))
        self.assertTrue(view["links"][0]["artifact"]["test_only"])
        self.assertEqual(self.criterion()["verdict"], "unresolved")

    def test_exact_approved_case_revision_and_pass_skipped_missing(self):
        criterion = self.baseline.criterion_ref(FIELD)
        rule = ConfirmedRule(
            RevisionRef("fixture-audit", self.baseline.id, "rule", 1),
            criterion,
            DocumentedFailure("missing field", "empty export", EXPECTED),
            "Rule reviewer",
            "Confirmed independent case expectation",
        )
        draft = generate_cases(self.baseline, (rule,)).drafts[0]
        cases = tuple(
            approve_case(
                self.baseline, draft, reviewer="Case reviewer", rationale=reason
            )
            for reason in ("First review", "Second review", "Third review")
        )
        self.assertEqual(len({c.revision for c in cases}), 3)
        links = tuple(
            link_case_test(
                self.baseline,
                self.context.analysis,
                case,
                self.test.id,
                reviewer="Link reviewer",
                rationale="Exact indexed test",
            )
            for case in cases
        )
        context = replace(self.context, cases=cases, case_links=links)
        passed = self.import_("pass", report(("test_export", "passed")))
        skipped = self.import_("skip", report(("test_export", "skipped")))
        with self.assertRaisesRegex(ValueError, "unknown-approved-case"):
            self.vault.record_review(
                context, self.reviewed(passed, observed="passed", case=draft.revision)
            )
        self.vault.record_review(
            context, self.reviewed(passed, observed="passed", case=cases[0].revision)
        )
        self.vault.record_review(
            context, self.reviewed(skipped, observed=None, case=cases[1].revision)
        )
        statuses = {
            row["case"]["object_id"]: row["status"]
            for row in self.vault.reopen(context)["cases"]
        }
        self.assertEqual(
            statuses,
            {
                cases[0].revision.object_id: "passed",
                cases[1].revision.object_id: "skipped",
                cases[2].revision.object_id: "no-result",
            },
        )
        dropped = replace(context, cases=cases[1:], case_links=links[1:])
        self.assertEqual(self.criterion(dropped)["verdict"], "unresolved")
        self.assertIn("stale-case-association", self.criterion(dropped)["reason_codes"])

    def test_integrity_freshness_and_preserved_historical_rationale(self):
        item = self.import_("prior", report(("test_export", "passed")))
        artifact = self.store.read_artifact(item.artifact_digest)
        self.assertEqual(hashlib.sha256(artifact).hexdigest(), item.artifact_digest)
        self.vault.record_review(self.context, self.reviewed(item, observed="passed"))
        self.assertEqual(self.criterion()["verdict"], "verified")
        history_id = self.vault.capture(self.context)
        self.assertEqual(history_id, self.vault.capture(self.context))
        for changed in (
            fixture(commit="c"),
            fixture(spec=SPEC.replace(b"contains", b"always contains")),
            fixture(source=SOURCE.replace(b"build_audit_export", b"build_new_export")),
        ):
            with self.subTest(baseline=changed.baseline.id):
                row = self.criterion(changed)
                self.assertEqual(row["verdict"], "unresolved")
                self.assertIn("stale-baseline", row["reason_codes"])
                with self.assertRaisesRegex(ValueError, "report-baseline-mismatch"):
                    test = next(
                        a
                        for a in changed.analysis.artifacts
                        if a.kind == "python-test" and a.name == "test_export"
                    )
                    self.vault.record_review(
                        changed,
                        self.reviewed(
                            item,
                            test=test,
                            ref=changed.baseline.criterion_ref(FIELD),
                            observed="passed",
                        ),
                    )
        self.store.tamper.add(item.artifact_digest)
        self.assertEqual(self.criterion()["verdict"], "unresolved")
        self.assertIn("altered-artifact", self.criterion()["reason_codes"])
        reopened = ControlledEvidenceVault("fixture-audit", self.store)
        view = reopened.reopen(self.context)
        self.assertEqual(view["verdict_history"][0]["id"], history_id)
        self.assertEqual(
            view["verdict_history"][0]["criteria"][0]["verdict"], "verified"
        )
        self.assertEqual(view["reports"][0]["results"][0]["outcome"], "passed")
        self.assertEqual(view, json.loads(reopened.export_json(self.context)))
        self.assertFalse(view["requirements"][0]["verified"])

    def test_integrity_required_at_review_admission_and_publication(self):
        item = self.import_("review", report(("test_export", "passed")))
        decision = self.reviewed(item, observed="passed")
        intact = self.store.read_artifact(item.artifact_digest)
        before = self.vault.capture(self.context)
        for code, reads in (
            ("altered-artifact", [b"altered"]),
            ("missing-artifact", [None]),
            ("unreadable-artifact", [OSError("fixture private storage detail")]),
            ("altered-artifact", [intact, b"altered before publication"]),
        ):
            with (
                self.subTest(code=code, final_check=len(reads) == 2),
                patch.object(self.store, "read_artifact", side_effect=reads),
                self.assertRaisesRegex(ValueError, f"^{code}$"),
            ):
                self.vault.record_review(self.context, decision)
            restored = self.vault.reopen(self.context)
            self.assertEqual(restored["assessments"], [])
            self.assertEqual(restored["criteria"][0]["verdict"], "unresolved")
            self.assertEqual(restored["verdict_history"][0]["id"], before)

        approved = self.vault.record_review(self.context, decision)
        self.assertEqual(self.vault.record_review(self.context, decision), approved)
        verified = self.vault.reopen(self.context)
        self.assertEqual([item["id"] for item in verified["assessments"]], [approved])
        self.assertEqual(verified["criteria"][0]["verdict"], "verified")
        self.assertEqual(json.loads(self.vault.export_json(self.context)), verified)

    def test_mixed_scope_requires_notice_only_without_sufficient_evidence(self):
        notice = self.context.analysis.notices[0].id
        context = replace(
            self.context, scope_dependencies=((FIELD, (notice,)), (NOTICE, (notice,)))
        )
        self.assertEqual(self.criterion(context)["scope_notice_ids"], [notice])
        for outcome, expected in (("passed", "verified"), ("failed", "failed")):
            with self.subTest(outcome=outcome):
                vault = ControlledEvidenceVault("fixture-audit", EvidenceStore())
                item = vault.import_report(
                    self.baseline,
                    report(("test_export", outcome)),
                    key=outcome,
                    source=outcome,
                    acquired_at=WHEN,
                )
                vault.record_review(context, self.reviewed(item, observed=outcome))
                view = vault.reopen(context)
                self.assertEqual(view["criteria"][0]["verdict"], expected)
                self.assertEqual(view["criteria"][0]["scope_notice_ids"], [])
                self.assertEqual(view["criteria"][1]["scope_notice_ids"], [notice])
                self.assertEqual(view, json.loads(vault.export_json(context)))

    def test_stable_conflict_and_coverage_agreement(self):
        def populate(vault, order):
            for status in order:
                result = vault.import_report(
                    self.baseline,
                    report(("test_export", status)),
                    key=status,
                    source=status,
                    acquired_at=WHEN,
                )
                vault.record_review(
                    self.context, self.reviewed(result, observed=status)
                )

        other = ControlledEvidenceVault("fixture-audit", EvidenceStore())
        populate(self.vault, ("passed", "failed"))
        populate(other, ("failed", "passed"))
        context = replace(
            self.context,
            scope_dependencies=((NOTICE, (self.context.analysis.notices[0].id,)),),
        )
        row = self.criterion(context)
        self.assertEqual(row["verdict"], "unresolved")
        self.assertIn("conflicting-evidence", row["reason_codes"])
        self.assertEqual(len(row["evidence_ids"]), 2)
        self.assertEqual(self.vault.export_json(context), other.export_json(context))
        for coverage in ("supported", "partial", "unsupported"):
            current = fixture(coverage=coverage)
            notice_ids = tuple(n.id for n in current.analysis.notices)
            current = replace(
                current,
                scope_dependencies=((NOTICE, notice_ids),) if notice_ids else (),
            )
            view = self.vault.reopen(current)
            self.assertEqual(view, json.loads(self.vault.export_json(current)))
            self.assertEqual(view["coverage"]["status"], coverage)
            row = self.criterion(current, NOTICE)
            self.assertEqual(row["scope_notice_ids"], list(notice_ids))
            self.assertEqual(
                "unsupported-scope" in row["reason_codes"], bool(notice_ids)
            )

    def test_clarification_and_tainted_or_mismatched_claims_cannot_override(self):
        item = self.import_("test", report(("test_export", "passed")))
        review = self.reviewed(item, observed="passed")
        for bad, reason in (
            (
                replace(review, expected="inferred expected"),
                "expected-outcome-mismatch",
            ),
            (replace(review, observed="failed"), "assertion-outcome-disagrees"),
        ):
            vault = ControlledEvidenceVault("fixture-audit", EvidenceStore())
            vault.import_report(
                self.baseline,
                report(("test_export", "passed")),
                key="test",
                source="test",
                acquired_at=WHEN,
            )
            vault.record_review(self.context, bad)
            row = vault.reopen(self.context)["criteria"][0]
            self.assertEqual(row["verdict"], "unresolved")
            self.assertIn(reason, row["reason_codes"])
        with self.assertRaisesRegex(ValueError, "ineligible-provenance"):
            self.vault.record_review(
                self.context,
                replace(
                    review,
                    provenance="inferred",
                    observation="unreviewed-model-payload",
                ),
            )
        self.assertNotIn(
            b"unreviewed-model-payload", self.vault.export_json(self.context)
        )
        self.vault.record_review(self.context, review)
        marked = replace(
            self.context,
            clarifications=(
                Clarification(
                    review.criterion, "vague", "Reviewer", "Define the field list"
                ),
            ),
        )
        row = self.criterion(marked)
        self.assertEqual(row["verdict"], "unresolved")
        self.assertEqual(row["clarification"]["rationale"], "Define the field list")
        with self.assertRaisesRegex(ValueError, "rationale"):
            self.vault.reopen(
                replace(
                    marked,
                    clarifications=(replace(marked.clarifications[0], rationale=" "),),
                )
            )

    def test_equivalent_reviews_do_not_multiply_support(self):
        context = fixture(
            source=SOURCE.replace(
                b'    assert "evidence_ids" in export_record\n\n',
                b'    assert "evidence_ids" in export_record\n    assert "evidence_ids" in export_record\n\n',
            )
        )
        item = self.import_(
            "report", report(("test_export", "passed")), baseline=context.baseline
        )
        test = next(a for a in context.analysis.artifacts if a.name == "test_export")
        original = self.reviewed(
            item,
            test=test,
            ref=context.baseline.criterion_ref(FIELD),
            observed="passed",
        )
        first_id = self.vault.record_review(context, original)
        repeated = replace(
            original,
            rationale="Rechecked the assertion.",
            observation="The field is present.",
        )
        self.assertEqual(self.vault.record_review(context, repeated), first_id)
        self.assertEqual(self.criterion(context)["evidence_ids"], [first_id])
        independent = self.vault.record_review(
            context, replace(repeated, reviewer="Second reviewer")
        )
        self.assertNotEqual(independent, first_id)
        supporting, equivalent = sorted((first_id, independent))
        self.assertEqual(self.criterion(context)["evidence_ids"], [supporting])
        view = self.vault.reopen(context)
        by_id = {row["id"]: row for row in view["assessments"]}
        self.assertEqual(by_id[independent]["review"]["reviewer"], "Second reviewer")
        self.assertEqual(by_id[first_id]["review"]["rationale"], original.rationale)
        self.assertEqual(
            by_id[equivalent]["current_exclusion"], "equivalent-assertion-review"
        )
        distinct = self.vault.record_review(context, replace(original, line=5))
        mapped = self.vault.record_review(
            context,
            replace(
                original,
                criterion=context.baseline.criterion_ref(NOTICE),
                expected="Expose coverage diagnostics.",
            ),
        )
        self.assertCountEqual(
            self.criterion(context)["evidence_ids"], [supporting, distinct]
        )
        self.assertEqual(self.criterion(context, NOTICE)["evidence_ids"], [mapped])

    def test_contradictory_review_of_the_same_assertion_does_not_promote(self):
        item = self.import_("report", report(("test_export", "passed")))
        original = self.reviewed(item, observed="passed")
        self.vault.record_review(self.context, original)
        self.assertEqual(self.criterion()["verdict"], "verified")
        self.vault.record_review(
            self.context,
            replace(
                original,
                relevance="irrelevant",
                rationale="Reviewer disputes relevance",
            ),
        )
        row = self.criterion()
        self.assertEqual(row["verdict"], "unresolved")
        self.assertIn("conflicting-assertion-reviews", row["reason_codes"])

    def approved_review_context(self):
        cases, links = [], []
        for key, criterion_id, expected in (
            ("first", FIELD, EXPECTED),
            ("sibling", FIELD, EXPECTED),
            ("other", NOTICE, "Expose coverage diagnostics."),
        ):
            criterion = self.baseline.criterion_ref(criterion_id)
            rule = ConfirmedRule(
                RevisionRef("fixture-audit", self.baseline.id, key, 1),
                criterion,
                DocumentedFailure("missing field", "empty export", expected),
                "Rule reviewer",
                "Confirmed case expectation",
            )
            draft = generate_cases(self.baseline, (rule,)).drafts[0]
            case = approve_case(
                self.baseline, draft, reviewer="Case reviewer", rationale=key
            )
            cases.append(case)
            links.append(
                link_case_test(
                    self.baseline,
                    self.context.analysis,
                    case,
                    self.test.id,
                    reviewer="Link reviewer",
                    rationale="Exact indexed test",
                )
            )
        return replace(self.context, cases=tuple(cases), case_links=tuple(links))

    def test_approved_case_assertion_review_conflict_precedes_outcome(self):
        context = self.approved_review_context()
        case = context.cases[0].revision
        conflict = "conflicting-assertion-reviews"
        for outcome, contradictory, expected in (
            ("passed", True, "conflicting-evidence"),
            ("failed", True, "conflicting-evidence"),
            (None, True, "conflicting-evidence"),
            ("passed", False, "passed"),
            ("failed", False, "failed"),
        ):
            forward = None
            for reverse in (False, True):
                with self.subTest(
                    outcome=outcome, contradictory=contradictory, reverse=reverse
                ):
                    store = EvidenceStore()
                    vault = ControlledEvidenceVault("fixture-audit", store)
                    inputs = [("reviewed", "passed" if contradictory else outcome)]
                    if outcome and contradictory:
                        inputs.append(("independent", outcome))
                    imports = {
                        key: vault.import_report(
                            self.baseline,
                            report(("test_export", status)),
                            key=key,
                            source=key,
                            acquired_at=WHEN,
                        )
                        for key, status in (reversed(inputs) if reverse else inputs)
                    }
                    review = self.reviewed(
                        imports["reviewed"], case=case, observed=inputs[0][1]
                    )
                    second = replace(
                        review,
                        reviewer="Second reviewer",
                        relevance="irrelevant" if contradictory else "relevant",
                        rationale="Second review of the exact assertion",
                    )
                    reviews = [review, second]
                    if "independent" in imports:
                        reviews.append(
                            self.reviewed(
                                imports["independent"], case=case, observed=outcome
                            )
                        )
                    ids = {
                        vault.record_review(context, row)
                        for row in (reversed(reviews) if reverse else reviews)
                    }
                    reopened = ControlledEvidenceVault("fixture-audit", store)
                    view = reopened.reopen(context)
                    row = next(
                        row
                        for row in view["cases"]
                        if row["case"]["object_id"] == case.object_id
                    )
                    self.assertEqual(row["status"], expected)
                    self.assertEqual(set(row["review_ids"]), ids)
                    self.assertEqual(
                        view["criteria"][0]["verdict"],
                        (
                            "unresolved"
                            if contradictory
                            else "verified"
                            if outcome == "passed"
                            else "failed"
                        ),
                    )
                    self.assertEqual(
                        conflict in view["criteria"][0]["reason_codes"], contradictory
                    )
                    flagged = [
                        a
                        for a in view["assessments"]
                        if a["current_exclusion"] == conflict
                    ]
                    self.assertEqual(len(flagged), 2 if contradictory else 0)
                    for assessment in flagged:
                        self.assertEqual(
                            assessment["review"]["report_id"], imports["reviewed"].id
                        )
                        self.assertEqual(assessment["case_link"]["case"], row["case"])
                    if contradictory:
                        self.assertIn(
                            second.rationale,
                            {a["review"]["rationale"] for a in flagged},
                        )
                    exported = reopened.export_json(context)
                    self.assertEqual(json.loads(exported), view)
                    if reverse:
                        self.assertEqual(exported, forward)
                    else:
                        forward = exported

    def test_approved_case_conflict_is_scoped_and_rechecks_applicability(self):
        context = self.approved_review_context()
        first, sibling, other = context.cases
        disputed = self.import_(
            "disputed", report(("test_export", "passed"), ("test_unrelated", "skipped"))
        )
        clean = self.import_("clean", report(("test_export", "passed")))
        review = self.reviewed(disputed, case=first.revision, observed="passed")
        self.vault.record_review(context, review)
        self.vault.record_review(
            context,
            replace(review, relevance="irrelevant", rationale="Disputed mapping"),
        )
        for case in context.cases:
            self.vault.record_review(
                context,
                replace(
                    self.reviewed(clean, case=case.revision, observed="passed"),
                    criterion=case.criterion,
                    expected=case.expected,
                ),
            )

        def statuses(ctx):
            return {
                row["case"]["object_id"]: row["status"]
                for row in self.vault.reopen(ctx)["cases"]
            }

        self.assertEqual(
            statuses(context),
            {
                first.revision.object_id: "conflicting-evidence",
                sibling.revision.object_id: "passed",
                other.revision.object_id: "passed",
            },
        )
        stale = replace(context, case_links=context.case_links[1:])
        self.assertEqual(
            statuses(stale)[first.revision.object_id], "no-admissible-result"
        )
        self.assertIn("stale-case-association", self.criterion(stale)["reason_codes"])
        self.store.tamper.add(disputed.artifact_digest)
        self.assertEqual(statuses(context)[first.revision.object_id], "passed")
        self.assertIn("altered-artifact", self.criterion(context)["reason_codes"])
        self.assertEqual(self.criterion(context)["verdict"], "verified")


if __name__ == "__main__":
    unittest.main()
