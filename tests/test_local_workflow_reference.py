"""Exercise the protected route against the preserved G2 expectation records."""

import json
import runpy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import test_local_workflow as local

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
