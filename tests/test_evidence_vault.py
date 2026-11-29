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


if __name__ == "__main__":
    unittest.main()
