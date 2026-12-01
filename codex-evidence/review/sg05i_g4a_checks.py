"""Independent protected-workflow checks. Fixture applications are data only."""

import asyncio
import hashlib
import json
import os
import sqlite3
import stat
import sys
import tempfile
import unittest
from contextlib import asynccontextmanager, closing
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from test_local_workflow import (
    GIT,
    NODE,
    REPORT,
    SPEC,
    LocalWorkflowHarness,
    encoded,
    fixture_git,
    fixture_git_command,
)
from test_local_workflow_browser import _process

from specguard.app import create_app
from specguard.evidence import ReportOrigin
from specguard.local_workflow import BODY_LIMITS, LocalWorkflow


def requirement(number, meaning):
    identity = f"SG-R{number:03d}"
    return f"## {identity}\n{meaning}\n### {identity}-AC01\n{meaning}\n".encode()


class IndependentChecks(LocalWorkflowHarness):
    @asynccontextmanager
    async def client(self, workflow, **options):
        codes = []
        app = create_app(self.addr, codes.append, workflow=workflow, **options)
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            yield client

    async def ok(self, client, operation, payload, key=None):
        response = await self.send(client, operation, payload, key)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    async def act(self, client, view, name, arguments, key):
        return await self.ok(
            client,
            "apply",
            {
                "baseline": view["current"],
                "version": view["version"],
                "operation_name": name,
                "arguments": arguments,
            },
            key,
        )

    async def proposal(self, client, view, source, commit=None):
        return await self.ok(
            client,
            "stage",
            {
                **self.stage(source),
                "baseline": view["current"],
                "version": view["version"],
                "revision": commit or self.commit,
            },
            "propose",
        )

    def decision(self, view, classification, lineage=None):
        return {
            "proposal": view["revision_proposals"][-1]["id"],
            "decision": "approve",
            "classification": classification,
            "lineage": lineage or {},
            "rationale": "Independent fixture comparison recorded.",
        }

    def successor(self, files=None):
        path = self.root / "repo"
        files = files or {"note.md": b"Independent successor-only blob\n"}
        for name, raw in files.items():
            (path / name).write_bytes(raw)
        fixture_git_command(path, "add", *files)
        fixture_git_command(
            path, "commit", "--no-verify", "--no-gpg-sign", "-qm", "successor"
        )
        return fixture_git_command(path, "rev-parse", "HEAD").decode()

    def object_file(self, object_id):
        objects = (self.root / "repo" / ".git" / "objects").resolve()
        path = (objects / object_id[:2] / object_id[2:]).resolve()
        self.assertTrue(path.is_relative_to(objects) and path.is_file())
        return path

    def multi_pin(self, successor, **options):
        return LocalWorkflow(
            self.database,
            self.repository,
            (self.commit, successor),
            Path(NODE),
            **options,
        )

    def rows(self):
        with closing(sqlite3.connect(self.database)) as db:
            return tuple(
                db.execute(statement).fetchall()
                for statement in (
                    "SELECT state,integrity FROM audit",
                    "SELECT digest,body FROM artifacts ORDER BY digest",
                    "SELECT operation,key,binding,selection FROM operations ORDER BY operation,key",
                )
            )

    async def review_report(self, client, view, match, observed, line=2, **extra):
        audit = view["audit"]
        report = next(item for item in audit["reports"] if item["source"] == match)
        test = next(item for item in view["artifacts"] if item["name"] == "test_field")
        args = {
            "report_id": report["id"],
            "result_id": report["results"][0]["id"],
            "criterion_id": "SG-R001-AC01",
            "test_id": test["id"],
            "line": line,
            "observed": observed,
            "observation": "Fixture observation independently seeded.",
            "relevance": "relevant",
            "rationale": "Reviewed the exact pinned assertion.",
            **extra,
        }
        return await self.act(client, view, "review_assertion", args, "review-" + match)

    async def import_report(self, client, view, raw, source, *, key=None):
        return await self.ok(
            client,
            "report",
            {
                "baseline": view["current"],
                "version": view["version"],
                "source": source,
                "content": encoded(raw),
            },
            key or "report-" + source,
        )

    async def test_authority_and_bounded_receive_inventory(self):
        workflow = self.workflow()
        codes = []
        app = create_app(self.addr, codes.append, workflow=workflow)
        original = self.rows()
        origin = self.addr.origin.encode()
        authority = self.addr.authority.encode()

        async def probe(route, method, headers, expected):
            received, responses = [], []

            async def receive():
                received.append(True)
                return {"type": "http.request", "body": b"{}", "more_body": False}

            async def send(message):
                responses.append(message)

            await app(
                {
                    "type": "http",
                    "method": method,
                    "path": route,
                    "query_string": b"",
                    "scheme": "http",
                    "client": ("127.0.0.1", 1777),
                    "server": ("127.0.0.1", self.addr.port),
                    "headers": headers,
                },
                receive,
                send,
            )
            self.assertEqual((responses[0]["status"], received), (expected, []), route)
            self.assertNotIn(
                b"specification_digest",
                b"".join(event.get("body", b"") for event in responses),
            )

        async with app.router.lifespan_context(app):
            valid = await self.session(app)
            await self.bootstrap(valid, codes[-1])
            cookie = (
                "sg_session_8765=" + valid.cookies.get("sg_session_8765")
            ).encode()
            routes = ("stage", "report", "apply", "view", "source", "export")
            for op in routes:
                path = "/api/v1/workflow/" + op
                body_headers = [
                    (b"content-type", b"application/json"),
                    (b"content-length", b"2"),
                    (b"idempotency-key", b"fixture"),
                ]
                for headers in (
                    [(b"host", authority), (b"origin", origin)],
                    [
                        (b"host", authority),
                        (b"origin", origin),
                        (b"cookie", b"invalid=bad"),
                    ],
                    [
                        (b"host", authority),
                        (b"origin", b"http://127.0.0.1:1"),
                        (b"cookie", cookie),
                    ],
                    [(b"host", authority), (b"cookie", cookie)],
                    [
                        (b"host", b"127.0.0.1:1"),
                        (b"origin", origin),
                        (b"cookie", cookie),
                    ],
                    [
                        (b"host", authority),
                        (b"origin", origin),
                        (b"origin", origin),
                        (b"cookie", cookie),
                    ],
                ):
                    await probe(path, "POST", headers + body_headers, 403)
                oversized = str(BODY_LIMITS[op] + 1).encode()
                await probe(
                    path,
                    "POST",
                    [
                        (b"host", authority),
                        (b"origin", origin),
                        (b"cookie", cookie),
                        body_headers[0],
                        (b"content-length", oversized),
                        body_headers[2],
                    ],
                    413,
                )
            await probe("/api/v1/workflow", "GET", [(b"host", authority)], 403)
            await probe(
                "/api/v1/workflow",
                "GET",
                [(b"host", authority), (b"cookie", cookie)],
                200,
            )
            self.assertEqual(
                (
                    await valid.delete(
                        "/api/v1/session", headers={"origin": self.addr.origin}
                    )
                ).status_code,
                204,
            )
            for op in routes:
                await probe(
                    "/api/v1/workflow/" + op,
                    "POST",
                    [(b"host", authority), (b"origin", origin), (b"cookie", cookie)],
                    403,
                )
        self.assertEqual(self.rows(), original)
        async with self.client(None) as shell:
            self.assertEqual((await shell.get("/api/v1/workflow")).status_code, 403)

    async def test_local_secrets_and_report_fault_are_absent_from_inspected_sinks(self):
        workflow = self.workflow()
        yaml_source = b"""schema_version: 1
requirements:
  - id: SG-R001
    feature: Fixture
    type: functional
    description: Synthetic requirement.
    priority: P0
    acceptance_criteria:
      - id: SG-R001-AC01
        expected: Retain original bytes.
    verification_method: automated_test
    sources: []
    depends_on: []
"""
        markers = (
            b"sk-synth-G4A_Synthetic_Only_12345",
            b"g4a-fixture-password-12345",
            b"-----BEGIN PRIVATE KEY-----",
        )
        inserts = (b"# " + markers[0], b'password: "' + markers[1] + b'"', markers[2])
        async with self.client(workflow) as client:
            tested = await self.ok(client, "stage", self.stage(), "base")
            self.assertEqual(tested["requirements"][0]["source"].encode(), SPEC)
            saved = self.rows()
            for format_, original in (("markdown", SPEC), ("yaml-v1", yaml_source)):
                for index, text in enumerate(inserts):
                    response = await self.send(
                        client,
                        "stage",
                        {
                            **self.stage(text + b"\n" + original),
                            "baseline": tested["current"],
                            "version": tested["version"],
                            "format": format_,
                        },
                        f"{format_}-{index}",
                    )
                    self.assertEqual(response.status_code, 422, response.text)
                    self.assertIn("secret", response.json()["code"])
                    self.assertTrue(
                        all(marker not in response.content for marker in markers)
                    )
            file_path = self.root / "no-external-read.txt"
            file_path.write_bytes(b"Independent retrieval sentinel")
            rejected = (
                b"<testsuite><testcase",
                b'<!DOCTYPE testsuite SYSTEM "'
                + file_path.as_uri().encode()
                + b'"><testsuite/>',
                b'<!DOCTYPE testsuite SYSTEM "https://fixture.invalid/"><testsuite/>',
                b'<!DOCTYPE testsuite [<!ENTITY mark "fixture">]><testsuite>&mark;</testsuite>',
                b"<testsuites>"
                + b"<testsuite>" * 65
                + b"</testsuite>" * 65
                + b"</testsuites>",
            )
            for index, raw in enumerate(rejected):
                response = await self.send(
                    client,
                    "report",
                    {
                        "baseline": tested["current"],
                        "version": tested["version"],
                        "source": "negative.xml",
                        "content": encoded(raw),
                    },
                    f"rejected-{index}",
                )
                self.assertEqual(response.status_code, 422, response.text)
                self.assertNotIn(b"Independent retrieval sentinel", response.content)
            with patch.object(
                workflow, "_before_commit", side_effect=sqlite3.OperationalError
            ):
                response = await self.send(
                    client,
                    "report",
                    {
                        "baseline": tested["current"],
                        "version": tested["version"],
                        "source": "failing.xml",
                        "content": encoded(REPORT),
                    },
                    "fault",
                )
            self.assertEqual(response.status_code, 503)
            self.assertEqual(self.rows(), saved)
            export = (await self.ok(client, "export", {"baseline": tested["current"]}))[
                "export"
            ]
            for marker in markers:
                self.assertNotIn(marker.decode(), export)
                self.assertNotIn(encoded(marker), export)
            for path in self.root.glob("audit.db*"):
                raw = path.read_bytes()
                self.assertTrue(
                    all(
                        marker not in raw and encoded(marker).encode() not in raw
                        for marker in markers
                    ),
                    path.name,
                )
            final = await self.import_report(
                client, tested, REPORT, "fail-retry", key="fault"
            )
            self.assertEqual(len(final["audit"]["reports"]), 1)

    async def test_concurrent_same_key_and_stale_write(self):
        workflow = self.workflow()
        async with self.client(workflow) as client:
            response = await asyncio.gather(
                self.send(client, "stage", self.stage(), "same"),
                self.send(client, "stage", self.stage(), "same"),
            )
            self.assertEqual([item.status_code for item in response], [200, 200])
            view = response[0].json()
            self.assertEqual(view["current"], response[1].json()["current"])
            self.assertEqual(len(self.rows()[2]), 1)
            ready = {
                "baseline": view["current"],
                "version": view["version"],
                "source": "same.xml",
                "content": encoded(REPORT),
            }
            outcomes = await asyncio.gather(
                self.send(client, "report", ready, "a"),
                self.send(client, "report", ready, "b"),
            )
            self.assertEqual(sorted(item.status_code for item in outcomes), [200, 409])
            self.assertEqual(len(self.rows()[1]), 1)
            self.assertEqual(len(self.rows()[2]), 2)
            changed = await self.send(client, "stage", self.stage(SPEC + b"\n"), "same")
            self.assertEqual(
                (changed.status_code, changed.json()["code"]),
                (409, "idempotency-conflict"),
            )

    async def test_missing_pending_pin_leaves_intact_active_audit_reopenable(self):
        other = self.successor()
        async with self.client(self.multi_pin(other)) as client:
            active = await self.ok(client, "stage", self.stage(), "first")
            pending = await self.proposal(client, active, SPEC + b"\n", other)
            self.assertEqual(pending["current"], active["current"])
        original = self.rows()
        lost = self.object_file(other)
        lost.rename(self.root / "held-candidate-object")
        async with self.client(self.multi_pin(other)) as client:
            response = await self.send(client, "view", {"baseline": active["current"]})
            self.assertEqual(self.rows(), original)
            self.assertEqual(response.status_code, 200, response.text)

    async def test_corrupt_active_pin_withholds_view_and_preserves_durable_rows(self):
        async with self.client(self.workflow()) as client:
            view = await self.ok(client, "stage", self.stage(), "first")
        original = self.rows()
        obj = fixture_git_command(self.root / "repo", "rev-parse", "HEAD:service.py")
        blob = self.object_file(obj.decode())
        safe = blob.read_bytes()
        blob.chmod(stat.S_IREAD | stat.S_IWRITE)
        blob.write_bytes(b"not a Git blob")
        async with self.client(self.workflow()) as client:
            result = await self.send(client, "export", {"baseline": view["current"]})
            self.assertEqual(result.status_code, 422, result.text)
            self.assertNotIn("verdict", result.text)
            self.assertNotIn("export", result.json())
            self.assertEqual(self.rows(), original)
        blob.write_bytes(safe)
        async with self.client(self.workflow()) as client:
            recovered = await self.ok(client, "view", {"baseline": view["current"]})
            self.assertEqual(recovered["audit"]["baseline"]["commit"], self.commit)

    async def test_requirement_and_criterion_predecessors_cannot_disagree(self):
        async with self.client(self.workflow()) as client:
            a = requirement(1, "First obligation") + requirement(2, "Second obligation")
            b = requirement(3, "First successor") + requirement(4, "Second successor")
            active = await self.ok(client, "stage", self.stage(a), "first")
            pending = await self.proposal(client, active, b)
            lineage = {
                "SG-R001": ["SG-R003"],
                "SG-R002": ["SG-R004"],
                "SG-R001-AC01": ["SG-R004-AC01"],
                "SG-R002-AC01": ["SG-R003-AC01"],
            }
            response = await self.send(
                client,
                "apply",
                {
                    "baseline": active["current"],
                    "version": pending["version"],
                    "operation_name": "decide_revision",
                    "arguments": self.decision(pending, "replacement", lineage),
                },
                "crossed",
            )
            self.assertEqual(
                response.status_code,
                422,
                {
                    "status": response.status_code,
                    "current_changed": response.json().get("current")
                    != active["current"],
                    "lineage": response.json()
                    .get("revision_proposals", [{}])[-1]
                    .get("lineage"),
                },
            )

    async def test_nested_history_does_not_present_tampered_evidence_as_intact(self):
        origins = {
            hashlib.sha256(REPORT).hexdigest(): ReportOrigin(
                self.commit,
                hashlib.sha256(SPEC).hexdigest(),
                "independent-omitted-field",
            )
        }
        workflow = self.workflow(report_origins=origins)
        async with self.client(workflow) as client:
            original = await self.ok(client, "stage", self.stage(), "first")
            imported = await self.import_report(client, original, REPORT, "failure")
            reviewed = await self.review_report(client, imported, "failure", "failed")
            self.assertEqual(reviewed["audit"]["criteria"][0]["verdict"], "failed")
            pending = await self.proposal(client, reviewed, SPEC + b"\n")
            current = await self.act(
                client,
                pending,
                "decide_revision",
                self.decision(pending, "wording"),
                "approve",
            )
            report = reviewed["audit"]["reports"][0]
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute(
                "UPDATE artifacts SET body=? WHERE digest=?",
                (b"{}", report["artifact_digest"]),
            )
        async with self.client(self.workflow(report_origins=origins)) as client:
            direct = json.loads(
                (await self.ok(client, "export", {"baseline": original["current"]}))[
                    "export"
                ]
            )
            exported = json.loads(
                (await self.ok(client, "export", {"baseline": current["current"]}))[
                    "export"
                ]
            )
            self.assertEqual(direct["reports"][0]["integrity"], "altered-artifact")
            self.assertEqual(direct["criteria"][0]["verdict"], "unresolved")
            self.assertEqual(exported["reports"][0]["integrity"], "altered-artifact")
            archived = next(
                item
                for item in exported["verdict_history"]
                if item["baseline"]["id"] == original["current"]
            )
            self.assertEqual(
                (
                    archived["reports"][0]["integrity"],
                    archived["criteria"][0]["verdict"],
                ),
                ("altered-artifact", "unresolved"),
            )

    async def test_combined_rules_and_inapplicable_diagnostics_through_product(self):
        source = (
            requirement(1, "The item count is at least two and below four.")
            + requirement(2, "The flag accepts either Boolean value.")
            + requirement(3, "An undeclared failure must have no predicted outcome.")
        )
        reference = json.loads(
            Path(__file__)
            .with_name("SG-05I-G2-check-results.json")
            .read_text(encoding="utf-8")
        )
        async with self.client(self.workflow()) as client:
            view = await self.ok(client, "stage", self.stage(source), "base")

            async def confirm(number, kind, definition, key):
                nonlocal view
                view = await self.act(
                    client,
                    view,
                    "confirm_rule",
                    {
                        "kind": kind,
                        "criterion": f"SG-R{number:03d}-AC01",
                        "criterion_revision": 1,
                        "definition": definition,
                        "rationale": "Confirmed against the independent fixture.",
                    },
                    key,
                )

            bounds = {
                "field": "items",
                "kind": "integer",
                "valid_outcome": "accept",
                "violation_outcome": "reject",
                "lower": {"value": 2, "inclusive": True},
                "upper": {"value": 4, "inclusive": False},
            }
            await confirm(1, "numeric", bounds, "bounds")
            self.assertCountEqual(
                [
                    [dict(item["inputs"])["items"], item["expected"]]
                    for item in view["drafts"]
                ],
                reference["D02"]["numeric_rows"][6:],
            )
            await confirm(
                1,
                "numeric",
                {**bounds, "violation_outcome": "conflict"},
                "contradiction",
            )
            self.assertEqual(view["drafts"], [])
            self.assertEqual(
                {item["code"] for item in view["diagnostics"]}, {"conflicting-rule"}
            )
            await confirm(
                2,
                "field",
                {
                    "field": "flag",
                    "kind": "boolean",
                    "required": False,
                    "allowed_values": [False, True],
                    "valid_example": False,
                    "valid_outcome": "accept",
                    "wrong_type_example": "false",
                    "wrong_type_outcome": "reject wrong type",
                },
                "boolean",
            )
            self.assertEqual(
                {item["condition"] for item in view["drafts"]}, {"valid", "wrong-type"}
            )
            self.assertEqual(
                {
                    item["condition"]
                    for item in view["diagnostics"]
                    if item["code"] == "inapplicable"
                },
                {"missing", "out-of-domain"},
            )
            await confirm(
                3,
                "failure",
                {
                    "condition": "timeout",
                    "trigger": "gateway-timeout",
                    "expected": None,
                },
                "missing-outcome",
            )
            self.assertIn(
                "missing-outcome", {item["code"] for item in view["diagnostics"]}
            )
            self.assertFalse(
                any(
                    item["criterion"]["object_id"] == "SG-R003-AC01"
                    for item in view["drafts"]
                )
            )
            self.assertEqual(view["audit"]["cases"], [])

    async def test_independent_mvp04_origin_conflict_and_scope_export(self):
        test_code = (
            b"def test_missing():\n    assert 'records' in payload\n"
            b"def test_supported():\n    assert 'record-value-verified' in output\n"
            b"def test_unrelated():\n    unrelated = True\n"
        )
        other = self.successor(
            {"test_review.py": test_code, "outside.go": b"package synthetic\n"}
        )
        source = b"".join(
            requirement(i, purpose)
            for i, purpose in enumerate(
                (
                    "The exported records field is required.",
                    "The unrelated passing report must prove this separate behavior.",
                    "A conflicting report must remain unresolved.",
                    "The outside component has an obligation.",
                    "The supported test directly checks the records value.",
                    "The unaffected obligation has no evidence.",
                    "The report from another commit is stale.",
                ),
                1,
            )
        )
        result_specs = {
            "omitted": ("test_missing", "failed", other, 1, 2),
            "unrelated": ("test_unrelated", "passed", other, 2, 6),
            "conflict-pass": ("test_missing", "passed", other, 3, 2),
            "conflict-fail": ("test_missing", "failed", other, 3, 2),
            "supported-pass": ("test_supported", "passed", other, 5, 4),
            "other-origin": ("test_supported", "passed", self.commit, 7, 4),
        }
        reports, origins = {}, {}
        spec_digest = hashlib.sha256(source).hexdigest()
        for key, (name, outcome, commit, _, _) in result_specs.items():
            node = "<failure />" if outcome == "failed" else ""
            raw = (
                f'<testsuite name="{key}"><testcase classname="test_review" '
                f'name="{name}">{node}</testcase></testsuite>'
            ).encode()
            reports[key] = raw
            origins[hashlib.sha256(raw).hexdigest()] = ReportOrigin(
                commit, spec_digest, key
            )
        async with self.client(self.multi_pin(other, report_origins=origins)) as client:
            view = await self.ok(
                client, "stage", {**self.stage(source), "revision": other}, "base"
            )
            notices = view["audit"]["coverage"]["notices"]
            (notice,) = [item for item in notices if item["path"] == "outside.go"]
            for number in (1, 4, 5):
                view = await self.act(
                    client,
                    view,
                    "review_scope",
                    {
                        "criterion": f"SG-R{number:03d}-AC01",
                        "notice": notice["id"],
                        "rationale": "The independent mixed fixture binds this scope.",
                    },
                    f"scope-{number}",
                )
            for key, (name, outcome, _, number, line) in result_specs.items():
                view = await self.import_report(client, view, reports[key], key)
                view = await self.review_report(
                    client,
                    view,
                    key,
                    outcome,
                    line,
                    criterion_id=f"SG-R{number:03d}-AC01",
                    test_id=next(
                        row["id"] for row in view["artifacts"] if row["name"] == name
                    ),
                )
            self.assertTrue(
                any(item["state"] == "candidate" for item in view["audit"]["findings"])
            )
            baseline = view["current"]
        async with self.client(self.multi_pin(other, report_origins=origins)) as client:
            payload = json.loads(
                (await self.ok(client, "export", {"baseline": baseline}))["export"]
            )
        self.assertEqual(payload["baseline"]["commit"], other)
        self.assertEqual(payload["baseline"]["specification_digest"], spec_digest)
        self.assertEqual(payload["coverage"]["status"], "partial")
        expected = {
            1: ("failed", "assertion-mismatch"),
            2: ("unresolved", "unsupported-assertion"),
            3: ("unresolved", "conflicting-evidence"),
            4: ("unresolved", "unsupported-scope"),
            5: ("verified", "assertion-supports-expectation"),
            6: ("unresolved", "no-admissible-assertion"),
            7: ("unresolved", "report-origin-baseline-mismatch"),
        }
        self.assertEqual(len(payload["criteria"]), len(expected))
        for criterion in payload["criteria"]:
            key = int(criterion["criterion"]["object_id"][4:7])
            verdict, reason = expected[key]
            self.assertEqual(criterion["verdict"], verdict, criterion)
            self.assertIn(reason, criterion["reason_codes"], criterion)
            if key == 4:
                self.assertEqual(criterion["scope_notice_ids"], [notice["id"]])
            if key in (1, 5):
                self.assertTrue(criterion["evidence_ids"])
        foreign = next(
            report
            for report in payload["reports"]
            if report["source"] == "other-origin"
        )
        self.assertEqual(foreign["origin"]["commit"], self.commit)
        self.assertEqual(foreign["receiving_baseline"]["commit"], other)
        self.assertEqual(foreign["origin_status"], "different-baseline")

    async def test_independent_mvp05_case_links_to_three_mapped_failures(self):
        test_code = (
            b"def test_discount():\n    output = accept(100)\n    assert 'discount_accepted' in output\n"
            b"def test_transition():\n    output = pay('draft')\n    assert 'transition_rejected' in output\n"
            b"def test_timeout():\n    output = on_timeout('gateway-timeout')\n    assert 'retry_available' in output\n"
        )
        commit = self.successor({"test_rules.py": test_code})
        source = (
            b"## SG-R024\nDiscount edge.\n### SG-R024-AC01\nAccept discount 100.\n"
            b"## SG-R026\nPayments.\n### SG-R026-AC01\nReject skipping review.\n"
            b"### SG-R026-AC02\nAllow retry after gateway timeout.\n"
        )
        specs = [
            (
                "SG-R024-AC01",
                "numeric",
                {
                    "field": "discount",
                    "kind": "integer",
                    "valid_outcome": "accept",
                    "violation_outcome": "reject",
                    "upper": {"value": 100, "inclusive": True},
                },
                {"discount": 100},
                "accept",
                "test_discount",
                3,
            ),
            (
                "SG-R026-AC01",
                "workflow",
                {
                    "states": ["draft", "review", "paid"],
                    "transitions": [
                        {
                            "action": "pay",
                            "source": "draft",
                            "destination": "paid",
                            "allowed": False,
                            "expected": "rejected",
                        },
                    ],
                },
                {"action": "pay", "from": "draft", "to": "paid"},
                "rejected",
                "test_transition",
                6,
            ),
            (
                "SG-R026-AC02",
                "failure",
                {
                    "condition": "timeout",
                    "trigger": "gateway-timeout",
                    "expected": "retry available",
                },
                {"trigger": "gateway-timeout"},
                "retry available",
                "test_timeout",
                9,
            ),
        ]
        reports = {
            name: (
                f'<testsuite><testcase classname="test_rules" name="{name}"><failure/>'
                "</testcase></testsuite>"
            ).encode()
            for _, _, _, _, _, name, _ in specs
        }
        origins = {
            hashlib.sha256(raw).hexdigest(): ReportOrigin(
                commit, hashlib.sha256(source).hexdigest(), name
            )
            for name, raw in reports.items()
        }
        async with self.client(
            self.multi_pin(commit, report_origins=origins)
        ) as client:
            view = await self.ok(
                client, "stage", {**self.stage(source), "revision": commit}, "base"
            )
            for criterion, kind, rule, inputs, expected, name, line in specs:
                view = await self.act(
                    client,
                    view,
                    "confirm_rule",
                    {
                        "criterion": criterion,
                        "criterion_revision": 1,
                        "kind": kind,
                        "definition": rule,
                        "rationale": "Reviewed the fixture specification.",
                    },
                    "rule-" + name,
                )
                (draft,) = [
                    item
                    for item in view["drafts"]
                    if item["criterion"]["object_id"] == criterion
                    and inputs.items() <= dict(item["inputs"]).items()
                ]
                self.assertEqual(draft["expected"], expected)
                view = await self.act(
                    client,
                    view,
                    "case_decision",
                    {
                        "case_id": draft["revision"]["object_id"],
                        "action": "approve",
                        "rationale": "Reviewed the literal expected outcome.",
                    },
                    "case-" + name,
                )
                case = next(
                    item
                    for item in view["audit"]["cases"]
                    if item["criterion"]["object_id"] == criterion
                )
                test = next(item for item in view["artifacts"] if item["name"] == name)
                view = await self.act(
                    client,
                    view,
                    "case_test",
                    {
                        "case_id": case["case"]["object_id"],
                        "test_id": test["id"],
                        "rationale": "Reviewed the pinned test mapping.",
                    },
                    "link-" + name,
                )
                view = await self.import_report(client, view, reports[name], name)
                view = await self.review_report(
                    client,
                    view,
                    name,
                    "failed",
                    line,
                    criterion_id=criterion,
                    test_id=test["id"],
                    case_id=case["case"]["object_id"],
                )
            baseline = view["current"]
        async with self.client(
            self.multi_pin(commit, report_origins=origins)
        ) as client:
            payload = json.loads(
                (await self.ok(client, "export", {"baseline": baseline}))["export"]
            )
        self.assertEqual(len(payload["cases"]), 3)
        expected_cases = {
            criterion: (outcome, name) for criterion, _, _, _, outcome, name, _ in specs
        }
        for case in payload["cases"]:
            expected, name = expected_cases[case["criterion"]["object_id"]]
            self.assertEqual((case["expected"], case["status"]), (expected, "failed"))
            self.assertEqual(
                [link["test"]["name"] for link in case["test_links"]], [name]
            )
            self.assertTrue(case["reviewer"].startswith("operator-"))
        self.assertEqual(
            {
                row["criterion"]["object_id"]: row["verdict"]
                for row in payload["criteria"]
            },
            dict.fromkeys(expected_cases, "failed"),
        )


@unittest.skipUnless(
    os.environ.get("SPECGUARD_WORKSPACE_BROWSER") and GIT and NODE,
    "approved browser, Git and Node are required",
)
class IndependentBrowserChecks(unittest.TestCase):
    def test_original_local_ui_export_shape_and_inert_content(self):
        from playwright.sync_api import expect, sync_playwright

        canary = '<img id="review-image" src="/g4a-inert-marker">'
        spec = requirement(
            1, "The required field must appear. " + canary
        ) + requirement(2, "The unrelated report cannot establish this obligation.")
        report = REPORT
        other = b'<testsuite><testcase classname="test_empty" name="test_unrelated"/></testsuite>'
        display = b'<testsuite><testcase name="&lt;b id=&quot;review-report&quot;&gt;label&lt;/b&gt;"/></testsuite>'
        with (
            tempfile.TemporaryDirectory(prefix="g4a-browser-") as temp,
            sync_playwright() as pw,
        ):
            root = Path(temp).resolve()
            repo = root / "repo"
            fixture_git(repo)
            (repo / "test_empty.py").write_bytes(
                b"def test_unrelated():\n    value = True\n"
            )
            fixture_git_command(repo, "add", "test_empty.py")
            fixture_git_command(
                repo, "commit", "--no-verify", "--no-gpg-sign", "-qm", "browser review"
            )
            commit = fixture_git_command(repo, "rev-parse", "HEAD").decode()
            digest = hashlib.sha256(spec).hexdigest()
            profile = root / "profile.json"
            profile.write_text(
                json.dumps(
                    {
                        "database": str(root / "audit.db"),
                        "repository": str(repo),
                        "git": GIT,
                        "node": NODE,
                        "commits": [commit],
                        "report_origins": {
                            hashlib.sha256(raw).hexdigest(): {
                                "commit": commit,
                                "specification_digest": digest,
                                "acquisition_reference": name,
                            }
                            for raw, name in (
                                (report, "omitted-field"),
                                (other, "unrelated-pass"),
                            )
                        },
                    }
                ),
                encoding="utf-8",
            )
            browser = pw.chromium.launch(
                executable_path=os.environ["SPECGUARD_WORKSPACE_BROWSER"],
                args=["--disable-background-networking"],
            )

            def fill_upload(page, label, name, raw):
                page.get_by_label(label).set_input_files(
                    {
                        "name": name,
                        "mimeType": "application/octet-stream",
                        "buffer": raw,
                    }
                )

            try:
                for restart in (False, True):
                    with _process(profile) as (origin, code):
                        context = browser.new_context(
                            service_workers="block", accept_downloads=True
                        )
                        unexpected, navigations, errors = [], [], []

                        def intercept(route, unexpected=unexpected, origin=origin):
                            request = route.request
                            if request.url.startswith(
                                origin + "/"
                            ) and not request.url.endswith("/g4a-inert-marker"):
                                route.continue_()
                            else:
                                unexpected.append(request.url)
                                route.abort()

                        context.route("**/*", intercept)
                        page = context.new_page()
                        page.on(
                            "framenavigated",
                            lambda frame, navigations=navigations, page=page: (
                                navigations.append(frame.url)
                                if frame == page.main_frame
                                else None
                            ),
                        )
                        page.on(
                            "pageerror",
                            lambda error, errors=errors: errors.append(str(error)),
                        )
                        page.goto(origin)
                        page.get_by_label("Terminal code").fill(code)
                        page.get_by_role("button", name="Start session").click()
                        expect(
                            page.get_by_text("Session active.", exact=True)
                        ).to_be_visible()
                        if not restart:
                            page.get_by_role(
                                "link", name="Requirements", exact=True
                            ).click()
                            page.get_by_label("Pinned Git commit").select_option(commit)
                            page.get_by_label("Specification format").select_option(
                                "markdown"
                            )
                            fill_upload(page, "Specification file", "review.md", spec)
                            page.get_by_role("button", name="Stage baseline").click()
                            expect(
                                page.get_by_text("Baseline staged.", exact=True)
                            ).to_be_visible()
                            page.locator("details.record > summary").filter(
                                has_text="SG-R001"
                            ).click()
                            expect(
                                page.get_by_text(canary, exact=False).first
                            ).to_be_visible()
                            expect(page.locator("#review-image")).to_have_count(0)
                            page.get_by_role(
                                "link", name="Traceability", exact=True
                            ).click()
                            expect(
                                page.get_by_role("heading", name="Ghost findings")
                            ).to_be_visible()
                            page.get_by_text("Add a manual link", exact=True).click()
                            page.get_by_label("Requirement or criterion").select_option(
                                "SG-R001"
                            )
                            artifact = page.get_by_label("Indexed artifact")
                            artifact.select_option(
                                label=next(
                                    line
                                    for line in artifact.locator(
                                        "option"
                                    ).all_text_contents()
                                    if "example" in line
                                )
                            )
                            page.get_by_role(
                                "button", name="Save confirmed link"
                            ).locator("xpath=ancestor::form").get_by_label(
                                "Rationale"
                            ).fill("This link was inspected. " + canary)
                            page.get_by_role(
                                "button", name="Save confirmed link"
                            ).click()
                            expect(
                                page.get_by_text("Workspace updated.", exact=True)
                            ).to_be_visible()
                            page.get_by_role(
                                "link", name="Evidence Vault", exact=True
                            ).click()
                            for name, raw in (
                                ("failure.xml", report),
                                ("unrelated.xml", other),
                                ("display.xml", display),
                            ):
                                fill_upload(page, "JUnit report", name, raw)
                                page.get_by_role("button", name="Import report").click()
                                expect(
                                    page.get_by_text(
                                        "JUnit report imported.", exact=True
                                    )
                                ).to_be_visible()
                                expect(
                                    page.locator("summary").filter(has_text=name)
                                ).to_be_visible()
                            for name, test, criterion, line, outcome in (
                                (
                                    "failure.xml",
                                    "test_field",
                                    "SG-R001-AC01",
                                    "2",
                                    "failed",
                                ),
                                (
                                    "unrelated.xml",
                                    "test_unrelated",
                                    "SG-R002-AC01",
                                    "2",
                                    "passed",
                                ),
                            ):
                                record = page.locator("details.record").filter(
                                    has_text=name
                                )
                                record.locator("summary").first.click()
                                record.locator("details summary").filter(
                                    has_text=test
                                ).click()
                                form = record.locator("form")
                                selector = form.get_by_label("Indexed test")
                                selector.select_option(
                                    label=next(
                                        label
                                        for label in selector.locator(
                                            "option"
                                        ).all_text_contents()
                                        if test in label
                                    )
                                )
                                form.get_by_label("Assertion line").fill(line)
                                form.get_by_label(
                                    "Criterion", exact=True
                                ).select_option(criterion)
                                form.get_by_label("Assertion relevance").select_option(
                                    "relevant"
                                )
                                form.get_by_label(
                                    "Observed assertion outcome"
                                ).select_option(outcome)
                                form.get_by_label("Observation").fill(
                                    "Inspected the fixture observation. " + canary
                                )
                                form.get_by_label("Rationale").fill(
                                    "The pinned test lines were inspected."
                                )
                                form.get_by_role(
                                    "button", name="Record assertion review"
                                ).click()
                                expect(
                                    page.get_by_text("Workspace updated.", exact=True)
                                ).to_be_visible()
                            page.locator("summary").filter(
                                has_text="display.xml"
                            ).click()
                            expect(
                                page.get_by_text(
                                    '<b id="review-report">label</b>', exact=False
                                )
                            ).to_be_visible()
                            expect(page.locator("#review-report")).to_have_count(0)
                        else:
                            page.get_by_role(
                                "link", name="History & export", exact=True
                            ).click()
                            with page.expect_download() as ready:
                                page.get_by_role(
                                    "button", name="Download audit JSON"
                                ).click()
                            self.assertEqual(
                                ready.value.suggested_filename, "specguard-audit.json"
                            )
                            payload = json.loads(
                                ready.value.path().read_text(encoding="utf-8")
                            )
                            self.assertEqual(payload["schema_version"], 2)
                            self.assertEqual(payload["baseline"]["commit"], commit)
                            self.assertEqual(
                                payload["baseline"]["specification_digest"], digest
                            )
                            self.assertEqual(payload["coverage"]["status"], "supported")
                            self.assertEqual(
                                {
                                    item["criterion"]["object_id"]: item["verdict"]
                                    for item in payload["criteria"]
                                },
                                {
                                    "SG-R001-AC01": "failed",
                                    "SG-R002-AC01": "unresolved",
                                },
                            )
                            self.assertIn(
                                "unsupported-assertion",
                                payload["criteria"][1]["reason_codes"],
                            )
                            self.assertTrue(payload["criteria"][0]["evidence_ids"])
                            matched = [
                                item
                                for item in payload["reports"]
                                if item["origin_status"] == "matched"
                            ]
                            self.assertEqual(
                                {
                                    item["origin"]["acquisition_reference"]
                                    for item in matched
                                },
                                {"omitted-field", "unrelated-pass"},
                            )
                            self.assertTrue(
                                any(
                                    link["target"]["object_id"] == "SG-R001"
                                    and link["state"] == "confirmed"
                                    and link["origin"] == "manual"
                                    and link["reviewer"].startswith("operator-")
                                    for link in payload["links"]
                                )
                            )
                            self.assertTrue(
                                any(
                                    finding["rule"] == "fastapi-pass"
                                    and finding["state"] == "candidate"
                                    for finding in payload["findings"]
                                )
                            )
                            self.assertEqual(len(payload["operations"]), 3)
                        self.assertEqual(unexpected, [])
                        self.assertTrue(
                            all(url.startswith(origin + "/") for url in navigations)
                        )
                        self.assertEqual(errors, [])
                        context.close()
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
