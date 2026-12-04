"""Independent BUILD controls using synthetic uploads and disposable audit stores."""

import ast
import json
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from test_local_workflow import GIT, NODE, LocalWorkflowHarness, encoded
from test_local_workflow_reference import REFERENCE, _g2_repository

from specguard.app import create_app
from specguard.git_snapshot import LocalGitRepository
from specguard.local_workflow import LocalWorkflow, WorkflowFailure


class ReviewContracts(unittest.TestCase):
    def test_store_admission_order(self):
        path = "specguard/local_workflow.py"
        base = subprocess.check_output(["git", "show", "00442dd:" + path], cwd=ROOT)

        def between_validation_and_open(source, method):
            tree = ast.parse(source)
            node = next(n for n in ast.walk(tree) if getattr(n, "name", None) == method)
            calls = [n for n in ast.walk(node) if isinstance(n, ast.Call)]
            validation = min(
                n.lineno for n in calls if ast.unparse(n.func) == "self._request"
            )
            opening = min(
                n.lineno for n in calls if ast.unparse(n.func) == "self._connect"
            )
            return [
                n.lineno
                for n in calls
                if ast.unparse(n.func) == "_require_authority"
                and validation < n.lineno < opening
            ]

        self.assertFalse(between_validation_and_open(base, "perform"))
        source = (ROOT / path).read_bytes()
        for method in ("perform", "dispatch_ai"):
            with self.subTest(method=method):
                self.assertTrue(
                    between_validation_and_open(source, method),
                    "No authority checkpoint between validation and first store open",
                )

    def test_handoff_verifier_rejects_changed_claims(self):
        directory = ROOT / "codex-evidence" / "implement"
        verify = runpy.run_path(str(directory / "sg05i_g8_verify.py"))[
            "verify_manifest"
        ]
        names = (
            "SG-05I-G7-fixture-manifest.csv",
            "SG-05I-G8-case-results.csv",
            "SG-05I-G8-fixture-oracles.json",
        )
        original = {name: (directory / name).read_bytes() for name in names}
        for name, before, after in [
            (names[1], b'"SG-R005-AC01","partial"', b'"SG-R005-AC01","observed"'),
            (names[2], b'"SG-R001-AC01": "failed"', b'"SG-R001-AC01": "verified"'),
        ]:
            with self.subTest(input=name), tempfile.TemporaryDirectory() as temp:
                copied = Path(temp)
                for filename, body in original.items():
                    (copied / filename).write_bytes(body)
                self.assertEqual(original[name].count(before), 1)
                (copied / name).write_bytes(original[name].replace(before, after))
                with (
                    patch.dict(verify.__globals__, IMPLEMENT=copied),
                    self.assertRaises(AssertionError, msg="Changed handoff accepted"),
                ):
                    verify()


def durable_rows(path):
    with closing(sqlite3.connect(path)) as db:
        return (
            db.execute("SELECT state, integrity FROM audit").fetchone(),
            db.execute("SELECT digest, body FROM artifacts ORDER BY digest").fetchall(),
            db.execute("SELECT * FROM operations ORDER BY operation, key").fetchall(),
        )


def sized_input(operation, count):
    if operation == "stage":
        start = b"<!--"
        end = b"-->\n## SG-R001\nOnly one item.\n### SG-R001-AC01\nRetain it.\n"
    else:
        start = b"<testsuite><!--"
        end = b"--><testcase name='one'/></testsuite>"
    return start + b"x" * (count - len(start) - len(end)) + end


class ReviewChecks(LocalWorkflowHarness):
    async def test_both_router_finding_locations(self):
        frozen = json.loads((REFERENCE / "SG-05I-G2-check-results.json").read_bytes())
        repo = self.root / "g2"
        fixtures, pins = _g2_repository(repo, frozen)
        commit = pins["a"]["commit"]
        workflow = LocalWorkflow(
            self.database,
            LocalGitRepository(repo, Path(GIT), 15),
            (commit,),
            Path(NODE),
        )
        codes = []
        app = create_app(self.addr, codes.append, workflow=workflow)
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            staged = await self.send(
                client,
                "stage",
                self.stage(fixtures["MARKDOWN"]) | {"revision": commit},
                "g2-review",
            )
            self.assertEqual(staged.status_code, 200)
            response = await self.send(
                client, "export", {"baseline": staged.json()["current"]}
            )
            audit = json.loads(response.json()["export"])
            self.assertEqual(
                audit["baseline"]["tree"], frozen["fixture_git_pins"]["a"]["tree"]
            )
            locations = [
                (r["span"]["source"]["path"], r["span"]["line"])
                for r in audit["findings"]
                if r["rule"] == "react-empty-handler"
            ]
            # The G2 literal declares the attached empty callback on line 2
            # and the inline empty callback on line 7 in each copy of the page.
            self.assertCountEqual(
                locations,
                [
                    (path, line)
                    for path in ("app/page.jsx", "pages/index.jsx")
                    for line in (2, 7)
                ],
            )

    async def test_actual_upload_bounds(self):
        for op, limit, refusal in [
            ("stage", 8 * 1024**2, "spec_byte_limit"),
            ("report", 16 * 1024**2, "report-byte-limit"),
        ]:
            for delta in (-1, 0, 1):
                with self.subTest(operation=op, delta=delta):
                    self.database = self.root / f"{op}-{delta}.db"
                    codes = []
                    workflow = self.workflow()
                    app = create_app(self.addr, codes.append, workflow=workflow)
                    async with app.router.lifespan_context(app):
                        client = await self.session(app)
                        await self.bootstrap(client, codes[-1])
                        raw = sized_input(op, limit + delta)
                        data = self.stage(raw)
                        if op == "report" or delta > 0:
                            staged = await self.send(
                                client, "stage", self.stage(), "prior"
                            )
                            self.assertEqual(staged.status_code, 200)
                            view = staged.json()
                            data.update(
                                baseline=view["current"], version=view["version"]
                            )
                            if op == "report":
                                data = {
                                    k: data[k]
                                    for k in ("baseline", "version", "content")
                                }
                                data["source"] = "bounded.xml"
                        before = durable_rows(self.database)
                        reply = await self.send(client, op, data, "sized")
                        if delta > 0:
                            self.assertEqual(reply.status_code, 422)
                            self.assertEqual(
                                reply.json(),
                                {
                                    "code": refusal,
                                    "message": "The upload exceeds the configured byte limit.",
                                },
                            )
                            self.assertEqual(durable_rows(self.database), before)
                        else:
                            self.assertEqual(reply.status_code, 200, reply.text[:200])
                            audit = reply.json()["audit"]
                            if op == "stage":
                                self.assertEqual(
                                    audit["baseline"]["specification_digest"],
                                    sha256(raw).hexdigest(),
                                )
                            else:
                                (report,) = audit["reports"]
                                (result,) = report["results"]
                                self.assertEqual(
                                    (result["name"], result["outcome"]),
                                    ("one", "passed"),
                                )
                                self.assertEqual(
                                    report["receiving_baseline"]["commit"], self.commit
                                )

    async def test_rollback_and_two_contending_report_retries(self):
        def perform(workflow, op, data, key=None):
            return workflow.perform(op, json.dumps(data).encode(), key, lambda: True)

        first, second = self.workflow(), self.workflow()
        staged = perform(first, "stage", self.stage(), "base")
        selection = {"baseline": staged["current"]}
        previous = perform(first, "export", selection)["export"]
        data = dict(
            selection,
            version=staged["version"],
            source="retry.xml",
            content=encoded(b"<testsuite><testcase name='review'/></testsuite>"),
        )
        before = durable_rows(self.database)
        with (
            patch.object(first, "_before_commit", side_effect=OSError("review fault")),
            self.assertRaises(WorkflowFailure) as failure,
        ):
            perform(first, "report", data, "same")
        self.assertEqual(failure.exception.details["code"], "audit-store-unavailable")
        self.assertEqual(durable_rows(self.database), before)
        self.assertEqual(perform(second, "export", selection)["export"], previous)
        start = Barrier(2, timeout=10)

        def retry(workflow):
            start.wait()
            return perform(workflow, "report", data, "same")

        with ThreadPoolExecutor(max_workers=2) as writers:
            results = list(writers.map(retry, (first, second)))
        self.assertEqual(results[0]["audit"]["reports"], results[1]["audit"]["reports"])
        self.assertEqual(len(results[0]["audit"]["reports"]), 1)
        after = durable_rows(self.database)
        self.assertEqual(
            (len(after[1]), len(after[2])), (len(before[1]) + 1, len(before[2]) + 1)
        )
        for digest, body in after[1]:
            self.assertEqual(sha256(body).hexdigest(), digest)
        with self.assertRaises(WorkflowFailure) as conflict:
            perform(second, "report", dict(data, source="different.xml"), "same")
        self.assertEqual(conflict.exception.status, 409)
        self.assertEqual(durable_rows(self.database), after)
        reopened = json.loads(perform(self.workflow(), "export", selection)["export"])
        self.assertEqual(reopened["reports"], results[0]["audit"]["reports"])
        self.assertEqual(reopened["criteria"], json.loads(previous)["criteria"])


if __name__ == "__main__":
    unittest.main()
