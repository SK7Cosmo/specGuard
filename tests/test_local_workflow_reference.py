"""Exercise the protected route against the preserved G2 expectation records."""

import hashlib
import json
import re
import runpy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import test_local_workflow as local
from test_specification import MARKDOWN, YAML

from specguard.app import create_app
from specguard.git_snapshot import LocalGitRepository
from specguard.local_workflow import LocalWorkflow

REFERENCE = Path(__file__).resolve().parents[1] / "codex-evidence" / "review"


def _g2_repository(path, expectation):
    path.mkdir()
    local.fixture_git_command(path, "init", "-q", "--template=", "--object-format=sha1")
    ref = runpy.run_path(str(REFERENCE / "sg05i_g2_checks.py"))
    files = {
        "api.py": ref["PYTHON"],
        "app/page.jsx": ref["REACT"],
        "pages/index.jsx": ref["REACT"],
        "test_api.py": b"def test_export():\n    assert 'records' in result\n",
        "tests/page.test.js": b"test('export', () => { expect(result).toHaveProperty('records'); });\n",
        "spec.md": ref["MARKDOWN"],
        "spec.yaml": ref["YAML"],
        "rule-expectations.json": json.dumps(
            ref["check_d02"](), sort_keys=True
        ).encode(),
    }

    def write_object(command, *, input, cwd):
        assert command[:2] == ["git", "hash-object"] and cwd == path
        return local.fixture_git_command(
            path, "hash-object", "-w", *command[2:], input=input
        )

    pin = ref["git_pin"]
    with patch.dict(
        pin.__globals__, subprocess=SimpleNamespace(check_output=write_object)
    ):
        a = pin(files, path)
        b = pin(
            files
            | {
                "app/page.jsx": b"\n" + ref["REACT"],
                "spec.md": ref["MARKDOWN"].replace(b"Retain", b"Preserve"),
            },
            path,
            a["commit"],
        )
        mixed = pin(files | {"outside.go": b"package fixture\n"}, path, a["commit"])
        unsupported = pin({"outside.go": b"package fixture\n"}, path)
    pins = {"a": a, "b": b, "mixed": mixed, "unsupported": unsupported}
    if pins != expectation["fixture_git_pins"]:
        raise AssertionError(
            "materialized Git objects differ from the independent fixture identities"
        )
    return ref, pins


class LocalWorkflowReferenceTests(local.LocalWorkflowHarness):
    async def test_authenticated_trace_and_dismissal_survive_reopen(self):
        expected = json.loads(
            (REFERENCE / "SG-05I-G2-check-results.json").read_text(encoding="utf-8")
        )
        repo = self.root / "reviews"
        fixtures, pins = _g2_repository(repo, expected)
        commit = pins["a"]["commit"]
        repository = LocalGitRepository(repo, Path(local.GIT), 15)
        source = (
            fixtures["MARKDOWN"]
            + b"## SG-R010\nManual links.\n### SG-R010-AC01\nRecords are retained.\n"
        )
        codes = []
        workflow = LocalWorkflow(self.database, repository, (commit,), Path(local.NODE))
        app = create_app(self.addr, codes.append, workflow=workflow)
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            result = await self.send(
                client,
                "stage",
                self.stage(source) | {"revision": commit},
                "review-baseline",
            )
            self.assertEqual(result.status_code, 200, result.text)
            view = result.json()
            baseline = view["current"]
            self.assertFalse(
                any(
                    link["target"]["object_id"] == "SG-R010"
                    for link in view["audit"]["links"]
                )
            )
            rationale = "Inspected the exact location in the pinned fixture."

            async def review(operation, arguments, key):
                nonlocal view
                updated = await self.send(
                    client,
                    "apply",
                    {
                        "baseline": baseline,
                        "version": view["version"],
                        "operation_name": operation,
                        "arguments": arguments | {"rationale": rationale},
                    },
                    key,
                )
                self.assertEqual(updated.status_code, 200, updated.text)
                view = updated.json()

            candidates = [
                row
                for row in view["audit"]["links"]
                if row["target"]["object_id"] == "SG-R009"
            ]
            for candidate, decision in zip(
                candidates[:2], ("confirmed", "rejected"), strict=True
            ):
                await review(
                    "review_trace",
                    {"link_id": candidate["id"], "decision": decision},
                    decision,
                )
            selected = []
            for kind in ("fastapi-route", "python-test"):
                artifact = next(row for row in view["artifacts"] if row["kind"] == kind)
                selected.append(artifact)
                await review(
                    "manual_trace",
                    {"target": "SG-R010", "artifact_id": artifact["id"]},
                    kind,
                )
            finding = next(
                row
                for row in view["audit"]["findings"]
                if row["rule"].startswith("fastapi-")
            )
            verdicts = view["audit"]["criteria"]
            await review("dismiss_finding", {"finding_id": finding["id"]}, "dismiss")
            self.assertEqual(view["audit"]["criteria"], verdicts)

        reopened = LocalWorkflow(self.database, repository, (commit,), Path(local.NODE))
        app = create_app(self.addr, codes.append, workflow=reopened)
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            response = await self.send(client, "export", {"baseline": baseline})
            self.assertEqual(response.status_code, 200, response.text)
            audit = json.loads(response.json()["export"])
            self.assertEqual(audit["baseline"]["commit"], commit)
            self.assertEqual(audit["criteria"], verdicts)
            by_id = {row["id"]: row for row in audit["links"]}
            for candidate, decision in zip(
                candidates[:2], ("confirmed", "rejected"), strict=True
            ):
                restored = by_id[candidate["id"]]
                self.assertEqual(
                    (restored["origin"], restored["state"]), ("exact-id", decision)
                )
                self.assertTrue(restored["reviewer"].startswith("operator-"))
            manual = [
                row for row in audit["links"] if row["target"]["object_id"] == "SG-R010"
            ]
            self.assertCountEqual(
                [(row["artifact"]["id"], row["artifact"]["span"]) for row in manual],
                [(row["id"], row["span"]) for row in selected],
            )
            self.assertTrue(
                all(
                    row["origin"] == "manual"
                    and row["reviewer"].startswith("operator-")
                    for row in manual
                )
            )
            dismissed = next(
                row for row in audit["findings"] if row["id"] == finding["id"]
            )
            self.assertEqual(
                (dismissed["state"], dismissed["rationale"]), ("dismissed", rationale)
            )
            self.assertTrue(dismissed["reviewer"].startswith("operator-"))

    async def test_repeat_pinned_product_export_without_ai(self):
        expected = json.loads(
            (REFERENCE / "SG-05I-G2-check-results.json").read_text(encoding="utf-8")
        )
        repo = self.root / "repeat"
        fixtures, pins = _g2_repository(repo, expected)
        commit = pins["a"]["commit"]
        repository = LocalGitRepository(repo, Path(local.GIT), 15)
        projections = []
        for run in (1, 2):
            workflow = LocalWorkflow(
                self.root / f"repeat-{run}.db", repository, (commit,), Path(local.NODE)
            )
            codes = []
            app = create_app(self.addr, codes.append, workflow=workflow)
            async with app.router.lifespan_context(app):
                client = await self.session(app)
                await self.bootstrap(client, codes[-1])
                stage = await self.send(
                    client,
                    "stage",
                    self.stage(fixtures["YAML"])
                    | {
                        "revision": commit,
                        "format": "yaml-v1",
                    },
                    "same-fixture",
                )
                self.assertEqual(stage.status_code, 200, stage.text)
                baseline = stage.json()["current"]
                exported = await self.send(client, "export", {"baseline": baseline})
                self.assertEqual(exported.status_code, 200, exported.text)
                payload = json.loads(exported.json()["export"])
                self.assertEqual(payload["baseline"]["commit"], commit)
                self.assertNotIn("ai_activity", payload)
                self.assertTrue(payload["findings"])
                self.assertTrue(payload["links"])
                self.assertTrue(payload["criteria"])
                projections.append(
                    (
                        [finding["id"] for finding in payload["findings"]],
                        [
                            (
                                link["id"],
                                link["target"]["object_id"],
                                link["state"],
                                link["signal_span"],
                            )
                            for link in payload["links"]
                        ],
                        [
                            (
                                row["criterion"]["object_id"],
                                row["verdict"],
                                row["reason_codes"],
                            )
                            for row in payload["criteria"]
                        ],
                    )
                )
        self.assertEqual(*projections)

    async def test_structured_sources_and_rejections_preserve_accepted_bytes(self):
        cases = (
            ("markdown", b"\xff", "invalid_utf8"),
            (
                "markdown",
                MARKDOWN.replace(b"## SG-R002", b"## SG-R001"),
                "duplicate_id",
            ),
            (
                "yaml-v1",
                YAML.replace(b"    feature: Synthetic\n", b""),
                "invalid_field",
            ),
            (
                "yaml-v1",
                YAML.replace(b"version: 1", b"version: 2"),
                "unsupported_version",
            ),
            ("yaml-v1", YAML + b"schema_version: 1\n", "duplicate_key"),
            ("yaml-v1", YAML.replace(b"Synthetic", b"!fixture sample"), "yaml_tag"),
            ("yaml-v1", YAML.replace(b"[]", b"[" * 33 + b"]" * 33), "yaml_depth_limit"),
        )
        original = MARKDOWN[
            MARKDOWN.index(b"## SG-R001") : MARKDOWN.index(b"## SG-R002")
        ]
        spaced_yaml = YAML.replace(b"Synthetic", "Synthétique".encode()).replace(
            b"\n", b"\r\n"
        )
        for format_, source, requirement, exact in (
            ("markdown", MARKDOWN, "SG-R001", original),
            (
                "yaml-v1",
                spaced_yaml,
                "SG-R101",
                spaced_yaml[spaced_yaml.index(b"id: SG-R101") :].rstrip(b"\r\n"),
            ),
        ):
            workflow = LocalWorkflow(
                self.root / f"{format_}.db",
                self.repository,
                (self.commit,),
                Path(local.NODE),
            )
            codes = []
            app = create_app(self.addr, codes.append, workflow=workflow)
            async with app.router.lifespan_context(app):
                client = await self.session(app)
                await self.bootstrap(client, codes[-1])
                accepted = await self.send(
                    client,
                    "stage",
                    self.stage(source) | {"format": format_},
                    "accepted",
                )
                self.assertEqual(accepted.status_code, 200, accepted.text)
                view = accepted.json()
                if format_ == "markdown":
                    self.assertEqual(
                        [
                            (
                                row["id"],
                                [criterion["id"] for criterion in row["criteria"]],
                            )
                            for row in view["requirements"]
                        ],
                        [("SG-R001", ["SG-R001-AC01"]), ("SG-R002", ["SG-R002-AC01"])],
                    )
                baseline = view["current"]
                for index, (bad_format, raw, code) in enumerate(
                    cases if format_ == "markdown" else ()
                ):
                    with self.subTest(code=code):
                        rejected = await self.send(
                            client,
                            "stage",
                            self.stage(raw)
                            | {
                                "format": bad_format,
                                "baseline": baseline,
                                "version": view["version"],
                            },
                            f"reject-{index}",
                        )
                        self.assertEqual(rejected.status_code, 422)
                        details = rejected.json()
                        self.assertEqual(details["code"], code)
                        self.assertTrue(
                            details.get("line") or details.get("rule"), details
                        )

            reopened = LocalWorkflow(
                workflow.database, self.repository, (self.commit,), Path(local.NODE)
            )
            restart = create_app(self.addr, codes.append, workflow=reopened)
            async with restart.router.lifespan_context(restart):
                client = await self.session(restart)
                await self.bootstrap(client, codes[-1])
                retained = await self.send(client, "view", {"baseline": baseline})
                self.assertEqual(retained.status_code, 200, retained.text)
                self.assertEqual(retained.json()["version"], view["version"])
                self.assertEqual(
                    retained.json()["audit"]["baseline"]["specification_digest"],
                    hashlib.sha256(source).hexdigest(),
                )
                stored = await self.send(
                    client,
                    "source",
                    {"baseline": baseline, "object": requirement, "offset": 0},
                )
                self.assertEqual(stored.status_code, 200, stored.text)
                self.assertEqual(stored.json()["source"].encode("utf-8"), exact)

    async def test_canonical_catalog_round_trip_through_protected_intake(self):
        source = (REFERENCE.parents[1] / "docs" / "REQUIREMENTS.yaml").read_bytes()
        source = source.replace(b"\r\n", b"\n")
        # Owner-approved SG-SUB-04B.3 handoff wording, recorded in 6691694.
        expected_digest = (
            "149d3fe48b4d497a6716ba6b0a2de406441d1accab0903207632baad42fbb358"
        )
        self.assertEqual(hashlib.sha256(source).hexdigest(), expected_digest)
        expected = re.findall(rb"(?m)^  - id: (SG-R[0-9]{3})\b", source)
        expected_criteria = re.findall(
            rb"(?m)^      - id: (SG-R[0-9]{3}-AC[0-9]{2})\b", source
        )
        self.assertEqual((len(expected), len(expected_criteria)), (54, 68))

        baseline = None
        for restart in (False, True):
            codes = []
            app = create_app(self.addr, codes.append, workflow=self.workflow())
            async with app.router.lifespan_context(app):
                client = await self.session(app)
                await self.bootstrap(client, codes[-1])
                if restart:
                    result = await self.send(client, "view", {"baseline": baseline})
                else:
                    request = self.stage(source) | {"format": "yaml-v1"}
                    result = await self.send(
                        client, "stage", request, "canonical-catalog"
                    )
                self.assertEqual(result.status_code, 200, result.text[:400])
                view = result.json()
                baseline = view["current"]
                self.assertEqual(
                    view["audit"]["baseline"]["specification_digest"], expected_digest
                )
                self.assertEqual(
                    [row["id"].encode() for row in view["requirements"]], expected
                )
                self.assertEqual(
                    [
                        criterion["id"].encode()
                        for requirement in view["requirements"]
                        for criterion in requirement["criteria"]
                    ],
                    expected_criteria,
                )

    async def test_original_g2_pins_and_scope_through_product(self):
        expected = json.loads(
            (REFERENCE / "SG-05I-G2-check-results.json").read_text(encoding="utf-8")
        )
        repo = self.root / "reference"
        ref, pins = _g2_repository(repo, expected)
        repository = LocalGitRepository(repo, Path(local.GIT), 15)
        workflow = LocalWorkflow(
            self.database,
            repository,
            tuple(row["commit"] for row in pins.values()),
            Path(local.NODE),
        )
        codes = []
        app = create_app(self.addr, codes.append, workflow=workflow)
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            view = {"current": None, "version": 0}
            for label, format_, content, scope in (
                ("a", "yaml-v1", ref["YAML"], "supported"),
                (
                    "b",
                    "markdown",
                    ref["MARKDOWN"].replace(b"Retain", b"Preserve"),
                    "supported",
                ),
                ("mixed", "yaml-v1", ref["YAML"], "partial"),
                ("unsupported", "yaml-v1", ref["YAML"], "unsupported"),
            ):
                prior = view["current"]
                response = await self.send(
                    client,
                    "stage",
                    {
                        "baseline": prior,
                        "version": view["version"],
                        "revision": pins[label]["commit"],
                        "format": format_,
                        "content": local.encoded(content),
                    },
                    "stage-" + label,
                )
                self.assertEqual(response.status_code, 200, response.text)
                view = response.json()
                if prior:
                    self.assertEqual(view["current"], prior)
                    response = await self.send(
                        client,
                        "apply",
                        {
                            "baseline": prior,
                            "version": view["version"],
                            "operation_name": "decide_revision",
                            "arguments": {
                                "proposal": view["revision_proposals"][-1]["id"],
                                "decision": "approve",
                                "classification": "semantic",
                                "rationale": "Review this pinned Git change.",
                                "lineage": {},
                            },
                        },
                        "activate-" + label,
                    )
                    self.assertEqual(response.status_code, 200, response.text)
                    view = response.json()
                audit = view["audit"]
                self.assertEqual(audit["baseline"]["commit"], pins[label]["commit"])
                self.assertEqual(audit["baseline"]["tree"], pins[label]["tree"])
                self.assertEqual(audit["coverage"]["status"], scope)
                if scope != "supported":
                    self.assertIn(
                        "outside.go",
                        {row["path"] for row in audit["coverage"]["notices"]},
                    )
                if scope == "unsupported":
                    self.assertEqual(view["artifacts"], [])
                    continue
                if label == "a":
                    self.assertEqual(
                        audit["baseline"]["specification_digest"],
                        expected["D06"]["fixture_sha256"]["yaml"],
                    )
                    for i, invalid in enumerate(ref["FORBIDDEN_XML"]):
                        failure = await self.send(
                            client,
                            "report",
                            {
                                "baseline": view["current"],
                                "version": view["version"],
                                "source": "negative.xml",
                                "content": local.encoded(invalid),
                            },
                            f"forbidden-{i}",
                        )
                        self.assertEqual(failure.status_code, 422, failure.text)
                    imported = await self.send(
                        client,
                        "report",
                        {
                            "baseline": view["current"],
                            "version": view["version"],
                            "source": "reference-outcomes.xml",
                            "content": local.encoded(ref["JUNIT"]),
                        },
                        "reference-outcomes",
                    )
                    self.assertEqual(imported.status_code, 200, imported.text)
                    view = imported.json()
                    (report,) = view["audit"]["reports"]
                    self.assertEqual(
                        {row["name"]: row["outcome"] for row in report["results"]},
                        expected["D06"]["junit_outcomes"],
                    )
                    self.assertIsNone(report["origin"])
                    self.assertEqual(
                        report["receiving_baseline"]["commit"], pins["a"]["commit"]
                    )
                kinds = {item["kind"] for item in view["artifacts"]}
                self.assertTrue(
                    {
                        "fastapi-route",
                        "next-app-page",
                        "next-pages-page",
                        "python-test",
                        "js-test",
                    }
                    <= kinds
                )
                d07 = expected["D07"]
                stub_rows = [
                    finding
                    for finding in audit["findings"]
                    if finding["rule"].startswith("fastapi-")
                ]
                self.assertEqual(
                    {item["span"]["line"] for item in stub_rows},
                    {
                        d07["source_function_lines"][name] + 1
                        for name in d07["backend_candidates"]
                    },
                )
                self.assertEqual(
                    [
                        item["span"]["line"]
                        for item in audit["findings"]
                        if item["rule"] == "sample-literal-response"
                    ],
                    [22],
                )
                frontend = [
                    item
                    for item in audit["findings"]
                    if item["rule"] == "react-empty-handler"
                    and item["span"]["source"]["path"] == "app/page.jsx"
                ]
                self.assertEqual(len(frontend), len(d07["frontend_candidates"]))
                spans = sorted(
                    [row["signal_span"]["start_byte"], row["signal_span"]["end_byte"]]
                    for row in audit["links"]
                    if row["signal_span"]["source"]["path"] == "app/page.jsx"
                )
                self.assertEqual(
                    spans,
                    d07[
                        "token_byte_slices_b" if label == "b" else "token_byte_slices_a"
                    ],
                )
