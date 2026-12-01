"""Integrated synthetic workspace oracles. No listener, product database or runner."""

import json
import unittest
from hashlib import sha256
from unittest.mock import patch

import httpx
from test_evidence_vault import EXPECTED, FIELD, NOTICE, SOURCE, fixture, report

from specguard.adversarial_rules import Bound, ConfirmedRule, NumericRule
from specguard.app import create_app
from specguard.domain import RevisionRef
from specguard.evidence import EvidenceStore
from specguard.junit import ReportRejected
from specguard.local import LocalAddress
from specguard.workspace import ControlledWorkspace, WorkspaceError

COMMIT = "a" * 40
NEXT_COMMIT = "b" * 40
DISCOUNT = "SG-R024-AC01"
DISCOUNT_EXPECTED = (
    "Accept an integer discount up to 100 inclusive. Reject any discount above 100."
)
MARKUP = '<b data-fixture="marker">literal specification text</b>'
SPECIFICATION = f"""## SG-R018
{MARKUP}
### {FIELD}
{EXPECTED}
### {NOTICE}
Expose coverage diagnostics.

## SG-R024
Check discount bounds.
### {DISCOUNT}
{DISCOUNT_EXPECTED}
""".encode()
YAML = b"""schema_version: 1
requirements:
  - id: SG-R018
    feature: Audit export
    type: functional
    description: Export the audit.
    priority: P0
    acceptance_criteria:
      - id: SG-R018-AC01
        expected: The exported audit contains evidence_ids.
    verification_method: automated_test
    sources: []
    depends_on: []
"""
REVIEW = {"reviewer": "Fixture reviewer", "rationale": "Checked pinned fixture source"}


class AlterableStore(EvidenceStore):
    def __init__(self):
        super().__init__()
        self.altered = set()
        self.read_blocked = False

    def read_artifact(self, digest):
        if self.read_blocked:
            raise OSError("Private fixture storage diagnostic")
        return b"altered" if digest in self.altered else super().read_artifact(digest)


def rules(baseline):
    if not any(
        item.id == DISCOUNT and item.expected == DISCOUNT_EXPECTED
        for requirement in baseline.specification.requirements
        for item in requirement.criteria
    ):
        return ()
    return (
        ConfirmedRule(
            RevisionRef(baseline.audit_id, baseline.id, "fixture-discount-rule", 1),
            baseline.criterion_ref(DISCOUNT),
            NumericRule(
                "discount", "integer", "Accept", "Reject", upper=Bound(100, True)
            ),
            **REVIEW,
        ),
    )


def workspace(*, audit="synthetic-export-audit", store=None):
    source = SOURCE.replace(
        b'assert "evidence_ids" in export_record',
        b'assert "evidence_ids" in export_record  # SG-R018-AC01 SG-R999-AC02 prefix-SG-R777',
        1,
    )
    snapshots = {
        COMMIT: fixture(commit="a", source=source).baseline.snapshot,
        NEXT_COMMIT: fixture(
            commit="b", coverage="supported", source=source
        ).baseline.snapshot,
    }
    return ControlledWorkspace(audit, snapshots, store=store, rules=rules)


def apply(workbench, operation, **arguments):
    state = workbench.view()
    workbench.apply(operation, state["current"], state["version"], arguments)
    return workbench.view()


def verdict(state, id_=FIELD):
    return next(
        row
        for row in state["audit"]["criteria"]
        if row["criterion"]["object_id"] == id_
    )


def review_export(
    workbench, outcome, key, *, test_name="test_export", line=4, criterion=FIELD
):
    state = apply(
        workbench,
        "import_report",
        content=report((test_name, outcome)),
        key=key,
        source=f"{key}.xml",
    )
    document = next(
        row for row in state["audit"]["reports"] if row["source"] == f"{key}.xml"
    )
    test = next(row for row in state["artifacts"] if row["name"] == test_name)
    return apply(
        workbench,
        "review_assertion",
        report_id=document["id"],
        result_id=document["results"][0]["id"],
        criterion_id=criterion,
        test_id=test["id"],
        line=line,
        observed=outcome,
        observation="Reviewed the observed fixture outcome",
        relevance="relevant",
        **REVIEW,
    )


class WorkspaceTests(unittest.TestCase):
    def test_clarification_scope_rejects_stale_and_rebound_decisions(self):
        work = workspace()
        work.stage(0, COMMIT, "markdown", SPECIFICATION)
        first = work.view()
        command = {
            "criterion_id": FIELD,
            "binding": first["requirements"][0]["criteria"][0]["clarification_binding"],
            "reason": "vague",
            **REVIEW,
        }
        saved = apply(work, "clarify_criterion", **command)
        delayed = {**command, "rationale": "This draft belongs to the first revision."}
        work.stage(
            saved["version"],
            NEXT_COMMIT,
            "markdown",
            SPECIFICATION.replace(
                EXPECTED.encode(), b"The successor uses another export format."
            ),
            parent=first["current"],
        )
        second = work.view()
        for baseline, version, code in (
            (first["current"], first["version"], "stale-view"),
            (first["current"], second["version"], "unknown-baseline"),
            (second["current"], second["version"], "stale-clarification"),
        ):
            with self.subTest(code=code), self.assertRaisesRegex(WorkspaceError, code):
                work.apply("clarify_criterion", baseline, version, delayed)
            self.assertEqual(work.view(), second)
        self.assertIsNone(verdict(second)["clarification"])
        self.assertEqual(
            verdict(work.view(first["current"]))["clarification"],
            verdict(saved)["clarification"],
        )
        delayed.update(
            binding=second["requirements"][0]["criteria"][0]["clarification_binding"],
            rationale="I inspected the successor.",
        )
        updated = apply(work, "clarify_criterion", **delayed)
        self.assertEqual(
            verdict(updated)["clarification"]["rationale"], delayed["rationale"]
        )
        self.assertEqual(
            verdict(updated)["clarification"]["criterion"]["baseline_id"],
            second["current"],
        )

    def test_historical_parent_cannot_activate_another_revision(self):
        work = workspace()
        work.stage(0, COMMIT, "markdown", SPECIFICATION)
        first = work.view()
        work.stage(
            first["version"],
            NEXT_COMMIT,
            "markdown",
            SPECIFICATION,
            parent=first["current"],
        )
        second = work.view()
        historical = work.view(first["current"])
        self.assertEqual(historical["version"], second["version"])
        for parent in (historical["audit"]["baseline"]["id"], None):
            with self.assertRaisesRegex(WorkspaceError, "stale-parent"):
                work.stage(
                    historical["version"],
                    COMMIT,
                    "markdown",
                    SPECIFICATION,
                    parent=parent,
                )
            self.assertEqual(work.view(), second)

    def test_long_source_pages_reassemble_exact_utf8_and_fail_closed(self):
        work = workspace()
        raw = (
            "## SG-R018\r\nInspect literal <b>markup</b>.\r\n"
            f"### {FIELD}\r\n" + "é☃" * 1300 + "\r\n"
        ).encode()
        work.stage(0, COMMIT, "markdown", raw)
        state = work.view()
        requirement = state["requirements"][0]
        for item in (requirement, requirement["criteria"][0]):
            pages, page = [], item
            while True:
                pages.append(page["source"].encode())
                self.assertLessEqual(len(pages[-1]), 4096)
                if page["source_next"] is None:
                    break
                self.assertEqual(page["source_next"], sum(map(len, pages)))
                page = work.source_page(
                    state["current"], item["id"], page["source_next"]
                )
            location = item["location"]
            self.assertEqual(
                b"".join(pages), raw[location["start_byte"] : location["end_byte"]]
            )
            self.assertGreater(len(pages), 1)
        with self.assertRaisesRegex(WorkspaceError, "source-offset"):
            work.source_page(state["current"], FIELD, len(f"### {FIELD}\r\n") + 1)
        with patch(
            "specguard.workspace.inspect_output_secrets", side_effect=OSError("private")
        ):
            work.stage(
                state["version"], NEXT_COMMIT, "markdown", raw, parent=state["current"]
            )
        withheld = work.view()
        self.assertEqual(withheld["requirements"][0]["source_status"], "withheld")
        self.assertIsNone(work.source_page(withheld["current"], FIELD, 0)["source"])

    def test_export_snapshot_projects_and_downloads_one_integrity_read(self):
        store = AlterableStore()
        work = workspace(store=store)
        work.stage(0, COMMIT, "markdown", SPECIFICATION)
        state = review_export(work, "passed", "export")
        stored = store.read_artifact(state["audit"]["reports"][0]["artifact_digest"])
        with patch.object(
            store, "read_artifact", side_effect=[stored, b"altered"]
        ) as reader:
            exported = work.export_snapshot(state["current"])
        self.assertEqual(reader.call_count, 1)
        self.assertEqual(json.loads(exported["export"]), exported["view"]["audit"])
        self.assertEqual(verdict(exported["view"])["verdict"], "verified")
        self.assertEqual(
            exported["export"].encode("ascii"), work.export(state["current"])
        )

    def test_duplicate_links_return_existing_or_explicit_attribution_conflict(self):
        work = workspace()
        work.stage(0, COMMIT, "markdown", SPECIFICATION)
        state = work.view()
        test_id = next(
            row["id"] for row in state["artifacts"] if row["name"] == "test_export"
        )
        draft = state["drafts"][0]["revision"]["object_id"]
        state = apply(work, "case_decision", case_id=draft, action="approve", **REVIEW)
        for operation, code, args in (
            (
                "manual_trace",
                "trace-link-conflict",
                {"target": FIELD, "artifact_id": test_id},
            ),
            (
                "case_test",
                "case-test-conflict",
                {
                    "case_id": state["audit"]["cases"][0]["case"]["object_id"],
                    "test_id": test_id,
                },
            ),
        ):
            first = apply(work, operation, **args, **REVIEW)
            self.assertEqual(apply(work, operation, **args, **REVIEW), first)
            with self.assertRaisesRegex(WorkspaceError, code):
                apply(
                    work,
                    operation,
                    **args,
                    reviewer="Different reviewer",
                    rationale="A distinct decision",
                )
            self.assertEqual(work.view(), first)

    def test_failed_import_versions_the_operation_history_and_clean_retry_does_not(
        self,
    ):
        work = workspace()
        work.stage(0, COMMIT, "markdown", SPECIFICATION)
        initial = work.view()
        for attempt in (1, 2):
            with self.assertRaises(ReportRejected):
                apply(
                    work,
                    "import_report",
                    content=b"<bad",
                    key="malformed",
                    source="bad.xml",
                )
            state = work.view()
            self.assertEqual(state["version"], initial["version"] + attempt)
            self.assertEqual(state["audit"]["operations"][-1]["attempt"], attempt)
            self.assertEqual(state["audit"]["reports"], [])
            self.assertEqual(json.loads(work.export(state["current"])), state["audit"])
        submission = {
            "content": report(("test_export", "passed")),
            "key": "clean",
            "source": "clean.xml",
        }
        first = apply(work, "import_report", **submission)
        self.assertEqual(apply(work, "import_report", **submission), first)

    def test_revision_change_invalidates_unapproved_consent_preview(self):
        work = workspace()
        work.stage(0, COMMIT, "markdown", SPECIFICATION)
        state = work.view()
        artifact = next(
            row for row in state["artifacts"] if row["name"] == "test_export"
        )
        preview = apply(work, "preview_ai", target_id=FIELD, artifact_id=artifact["id"])
        self.assertEqual(preview["ai"]["state"], "preview-built")
        work.stage(
            preview["version"],
            NEXT_COMMIT,
            "markdown",
            SPECIFICATION,
            parent=state["current"],
        )
        self.assertEqual(
            work.view(state["current"])["ai"],
            {"state": "preview-not-built", "preview": None},
        )

    def test_unavailable_history_leaves_no_partially_staged_revision(self):
        store = AlterableStore()
        workbench = workspace(store=store)
        workbench.stage(0, COMMIT, "markdown", SPECIFICATION)
        first = review_export(workbench, "failed", "failure")
        store.read_blocked = True
        with self.assertRaisesRegex(WorkspaceError, "^history-unavailable$") as error:
            workbench.stage(
                first["version"],
                NEXT_COMMIT,
                "markdown",
                SPECIFICATION,
                parent=first["current"],
            )
        self.assertNotIn("Private fixture", str(error.exception.details))
        store.read_blocked = False
        self.assertEqual(workbench.view(), first)
        workbench.stage(
            first["version"],
            NEXT_COMMIT,
            "markdown",
            SPECIFICATION,
            parent=first["current"],
        )
        self.assertEqual(workbench.view()["audit"]["baseline"]["commit"], NEXT_COMMIT)

    def test_stage_reject_and_reopen_preserve_pinned_identity(self):
        workbench = workspace()
        self.assertIsNone(workbench.view()["current"])
        workbench.stage(0, COMMIT, "markdown", SPECIFICATION)
        first = workbench.view()
        ref = first["audit"]["baseline"]
        self.assertEqual(ref["commit"], COMMIT)
        self.assertEqual(ref["specification_digest"], sha256(SPECIFICATION).hexdigest())
        self.assertEqual(first["requirements"][0]["description"], MARKUP)
        self.assertEqual(first["audit"]["coverage"]["status"], "partial")
        for revision, format_, content, code in [
            ("missing", "markdown", SPECIFICATION, "unknown-snapshot"),
            (
                COMMIT,
                "yaml-v1",
                b"schema_version: 1\nschema_version: 1",
                "duplicate_key",
            ),
            (
                COMMIT,
                "markdown",
                b"## SG-R018\npassword=fixture-secret\n",
                "secret_detected",
            ),
        ]:
            with self.subTest(code=code), self.assertRaises(WorkspaceError) as error:
                workbench.stage(
                    first["version"],
                    revision,
                    format_,
                    content,
                    parent=first["current"],
                )
            self.assertEqual(error.exception.details["code"], code)
            self.assertEqual(workbench.view()["audit"]["baseline"], ref)
            self.assertNotIn("fixture-secret", str(error.exception.details))
        workbench.stage(
            first["version"], NEXT_COMMIT, "yaml-v1", YAML, parent=first["current"]
        )
        self.assertEqual(workbench.view()["audit"]["baseline"]["commit"], NEXT_COMMIT)
        self.assertEqual(workbench.view(ref["id"])["audit"]["baseline"], ref)

    def test_attributed_reviews_and_approved_case_are_separate_from_verdict(self):
        workbench = workspace()
        workbench.stage(0, COMMIT, "markdown", SPECIFICATION)
        state = workbench.view()
        exact = state["audit"]["links"][0]
        self.assertEqual(exact["target"]["object_id"], FIELD)
        self.assertEqual(exact["state"], "candidate")
        self.assertEqual(exact["provenance"], "inferred")
        self.assertEqual(
            [row["reference"] for row in state["unmatched_references"]],
            ["SG-R999-AC02"],
        )
        state = apply(
            workbench,
            "review_trace",
            link_id=exact["id"],
            decision="rejected",
            **REVIEW,
        )
        self.assertEqual(state["audit"]["links"][0]["state"], "rejected")
        test = next(row for row in state["artifacts"] if row["name"] == "test_export")
        state = apply(
            workbench, "manual_trace", target=FIELD, artifact_id=test["id"], **REVIEW
        )
        self.assertTrue(
            any(
                row["provenance"] == "reviewer-confirmed"
                for row in state["audit"]["links"]
            )
        )
        stub = next(
            item
            for item in state["audit"]["findings"]
            if item["span"]["source"]["path"] == "api/preview.py"
        )
        state = apply(workbench, "dismiss_finding", finding_id=stub["id"], **REVIEW)
        self.assertEqual(
            next(
                item for item in state["audit"]["findings"] if item["id"] == stub["id"]
            )["state"],
            "dismissed",
        )
        self.assertEqual(
            [(row["inputs"][0][1], row["expected"]) for row in state["drafts"]],
            [(99, "Accept"), (100, "Accept"), (101, "Reject")],
        )
        draft = state["drafts"][0]
        state = apply(
            workbench,
            "case_decision",
            case_id=draft["revision"]["object_id"],
            action="edit",
            expected="Accept order",
            **REVIEW,
        )
        self.assertEqual(state["audit"]["cases"], [])
        edited = next(
            row for row in state["drafts"] if row["expected"] == "Accept order"
        )
        with self.assertRaisesRegex(WorkspaceError, "unknown-selection"):
            apply(
                workbench,
                "case_decision",
                case_id=draft["revision"]["object_id"],
                action="approve",
                **REVIEW,
            )
        state = apply(
            workbench,
            "case_decision",
            case_id=edited["revision"]["object_id"],
            action="approve",
            **REVIEW,
        )
        self.assertEqual(state["audit"]["cases"][0]["expected"], "Accept order")
        self.assertEqual(len(state["drafts"]), 2)
        state = apply(
            workbench,
            "case_test",
            case_id=state["audit"]["cases"][0]["case"]["object_id"],
            test_id=test["id"],
            **REVIEW,
        )
        self.assertEqual(
            state["audit"]["cases"][0]["test_links"][0]["test"]["id"], test["id"]
        )
        self.assertEqual(verdict(state, DISCOUNT)["verdict"], "unresolved")
        state = apply(
            workbench,
            "clarify_criterion",
            criterion_id=NOTICE,
            binding=next(
                item["clarification_binding"]
                for item in state["requirements"][0]["criteria"]
                if item["id"] == NOTICE
            ),
            reason="vague",
            **REVIEW,
        )
        self.assertIn("clarification-required", verdict(state, NOTICE)["reason_codes"])

    def test_import_admissibility_conflict_staleness_history_and_exact_export(self):
        store = AlterableStore()
        workbench = workspace(store=store)
        workbench.stage(0, COMMIT, "markdown", SPECIFICATION)
        with self.assertRaises(ReportRejected):
            apply(
                workbench,
                "import_report",
                content=b"<bad",
                key="malformed",
                source="broken.xml",
            )
        state = review_export(workbench, "failed", "failure")
        old = state["current"]
        self.assertEqual(verdict(state)["verdict"], "failed")
        state = review_export(
            workbench,
            "passed",
            "unrelated",
            test_name="test_unrelated",
            line=7,
            criterion=NOTICE,
        )
        self.assertEqual(verdict(state, NOTICE)["verdict"], "unresolved")
        self.assertIn("unsupported-assertion", verdict(state, NOTICE)["reason_codes"])
        state = review_export(workbench, "passed", "other")
        self.assertEqual(verdict(state)["verdict"], "unresolved")
        self.assertIn("conflicting-evidence", verdict(state)["reason_codes"])
        store.altered.add(
            next(
                item["artifact_digest"]
                for item in state["audit"]["reports"]
                if item["source"] == "other.xml"
            )
        )
        state = workbench.view()
        self.assertEqual(verdict(state)["verdict"], "failed")
        self.assertIn("altered-artifact", verdict(state)["reason_codes"])
        workbench.stage(
            state["version"],
            NEXT_COMMIT,
            "markdown",
            SPECIFICATION,
            parent=state["current"],
        )
        current = workbench.view()
        self.assertEqual(verdict(current)["verdict"], "unresolved")
        self.assertTrue(
            all(item["freshness"] == "stale" for item in current["audit"]["reports"])
        )
        self.assertEqual(verdict(workbench.view(old))["verdict"], "failed")
        export = workbench.export(old)
        self.assertEqual(json.loads(export), workbench.view(old)["audit"])
        self.assertEqual(export, workbench.export(old))
        self.assertEqual(json.loads(export)["baseline"]["commit"], COMMIT)
        self.assertNotIn(b"safe fixture", export)

    def test_stale_and_foreign_requests_fail_before_mutation(self):
        workbench, other = workspace(), workspace(audit="other-synthetic-audit")
        workbench.stage(0, COMMIT, "markdown", SPECIFICATION)
        other.stage(0, COMMIT, "markdown", SPECIFICATION)
        first, second = workbench.view(), other.view()
        for operation in ("capture", "import_report"):
            with self.assertRaisesRegex(WorkspaceError, "unknown-baseline"):
                workbench.apply(operation, second["current"], first["version"], {})
            with self.assertRaisesRegex(WorkspaceError, "stale-view"):
                workbench.apply(operation, first["current"], 0, {})
        with self.assertRaisesRegex(WorkspaceError, "unknown-baseline"):
            workbench.export(second["current"])
        self.assertEqual(workbench.view(), first)
        self.assertEqual(other.view(), second)

    def test_consent_preview_is_exact_and_cannot_dispatch(self):
        workbench = workspace()
        workbench.stage(0, COMMIT, "markdown", SPECIFICATION)
        state = workbench.view()
        artifact = next(
            row for row in state["artifacts"] if row["name"] == "test_export"
        )
        state = apply(
            workbench, "preview_ai", target_id=FIELD, artifact_id=artifact["id"]
        )
        preview = state["ai"]["preview"]
        self.assertEqual(
            sha256(preview["payload"].encode()).hexdigest(), preview["digest"]
        )
        self.assertEqual(preview["endpoint"], "https://provider.example.invalid/trace")
        for action, expected in [
            ("decline", "declined"),
            ("approve", "approved"),
            ("revoke", "revoked"),
        ]:
            state = apply(
                workbench, "consent_ai", preview_id=preview["id"], action=action
            )
            self.assertEqual(state["ai"]["state"], f"consent-{expected}")
        for operation in ("dispatch_ai", "run", "approve_runner", "recover_runner"):
            with self.assertRaisesRegex(WorkspaceError, "unavailable"):
                apply(workbench, operation)
        self.assertEqual(workbench.view()["audit"], state["audit"])
        self.assertNotIn(preview["digest"].encode(), workbench.export(state["current"]))


class LocalWorkspaceBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_local_app_denies_direct_workspace_access_even_with_session(
        self,
    ):
        address = LocalAddress(8765)
        codes = []
        app = create_app(address, codes.append)
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                base_url=address.origin,
                transport=httpx.ASGITransport(app=app),
                trust_env=False,
            ) as client,
        ):
            for authorized in (False, True):
                if authorized:
                    response = await client.post(
                        "/api/v1/session",
                        headers={
                            "Origin": address.origin,
                            "X-SpecGuard-Bootstrap": codes[0],
                        },
                    )
                    self.assertEqual(response.status_code, 204)
                for path in (
                    "/api/v1/audits",
                    "/api/v1/audits/synthetic/export",
                    "/__sg_test__/operation",
                ):
                    for method in ("GET", "POST", "DELETE"):
                        response = await client.request(
                            method, path, headers={"Origin": address.origin}
                        )
                        self.assertEqual(response.status_code, 403)
                        self.assertEqual(response.json(), {"error": "access_denied"})
