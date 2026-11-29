"""SG-05D review oracles. Run via unittest discovery in this directory."""

import unittest
from unittest.mock import patch

from specguard import static_analysis
from tests import test_static_analysis as harness

requires_node = unittest.skipUnless(
    harness.NODE and harness.TYPESCRIPT.is_file(), "Locked TypeScript parser required"
)


@unittest.skipUnless(harness.GIT, "Installed Git required")
class ReviewCases(unittest.TestCase):
    def setUp(self):
        fixture = harness.StaticAnalysisTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.pin = fixture.pin
        self.analyze = fixture.analyze

    def test_requirement_bytes_across_encodings_and_revisions(self):
        original = b"\xef\xbb\xbf# caf\xc3\xa9: (SG-R008-AC01), SG-R009.\r# SG-R0080\r"
        first = self.pin({"a.py": original})
        before = self.analyze(first)
        moved = self.pin({"a.py": b"# shifted\r" + original[3:]})
        after = self.analyze(moved)
        for report, baseline in ((before, first), (after, moved)):
            self.assertEqual(
                [c.target.object_id for c in report.candidates],
                ["SG-R008-AC01", "SG-R009"],
            )
            for link in report.candidates:
                span = link.signal_span
                raw = baseline.snapshot.read(span.source.path)
                self.assertEqual(
                    raw[span.start_byte : span.end_byte].decode(), link.target.object_id
                )
                self.assertEqual(span.source.commit, baseline.snapshot.commit)
                self.assertEqual(link.state, "candidate")
        self.assertNotEqual(before.candidates[0].id, after.candidates[0].id)
        self.assertEqual(before, self.analyze(first))

    def test_unittest_case_with_descriptive_class_name(self):
        report = self.analyze(
            self.pin(
                {
                    "test_api.py": b"from unittest import TestCase\nclass ApiChecks(TestCase):\n    def test_health(self): pass\n"
                }
            )
        )
        self.assertEqual(
            [a.name for a in report.artifacts if a.kind == "python-test"],
            ["ApiChecks.test_health"],
        )

    def test_unmarked_return_below_inline_conditional_comment(self):
        source = (
            b"from fastapi import FastAPI\napp = FastAPI()\n@app.get('/p')\n"
            b"def page(x):\n    if x:   # specguard:sample\n            return 1\n"
        )
        report = self.analyze(self.pin({"app.py": source}))
        self.assertEqual([f.rule for f in report.findings], [])

    @requires_node
    def test_fragment_only_react_component(self):
        report = self.analyze(
            self.pin(
                {"Banner.tsx": b"export function Banner() { return <>Hello</>; }"}
            ),
            node=harness.NODE,
        )
        self.assertEqual(
            [a.name for a in report.artifacts if a.kind == "react-component"],
            ["Banner"],
        )

    @requires_node
    def test_read_only_reference_preserves_handler_binding(self):
        source = (
            b"function handleClick() {}\nconst alsoUsedHere = handleClick;\n"
            b"export function View() { return <button onClick={handleClick}>OK</button>; }"
        )
        report = self.analyze(self.pin({"View.tsx": source}), node=harness.NODE)
        self.assertEqual([f.rule for f in report.findings], ["react-empty-handler"])

    @requires_node
    def test_unsupported_commonjs_framework(self):
        report = self.analyze(
            self.pin(
                {
                    "server.cjs": b"const express = require('express');\nconst app = express();\napp.get('/', (req, res) => res.end('ok'));"
                }
            ),
            node=harness.NODE,
        )
        self.assertEqual(report.coverage, "unsupported")
        self.assertTrue(any(n.path == "server.cjs" for n in report.notices))

    @requires_node
    def test_javascript_with_typescript_only_annotation(self):
        report = self.analyze(
            self.pin(
                {"sample.js": b'function greet(name: string) { return "SG-R008"; }'}
            ),
            node=harness.NODE,
        )
        self.assertEqual((report.coverage, len(report.candidates)), ("unsupported", 0))
        self.assertEqual([n.reason for n in report.notices], ["malformed-syntax"])

    def test_stacked_route_reference_is_not_assigned_to_one_endpoint(self):
        source = (
            b"from fastapi import FastAPI\napp = FastAPI()\n@app.get('/first')\n"
            b"@app.get('/second')\ndef shared():\n    return 'SG-R008'\n"
        )
        report = self.analyze(self.pin({"app.py": source}))
        self.assertEqual(
            {a.route_path for a in report.artifacts if a.kind == "fastapi-route"},
            {"/first", "/second"},
        )
        self.assertEqual(len(report.candidates), 1)
        self.assertIsNone(report.candidates[0].artifact.route_path)

    def test_output_limit_keeps_prior_snapshot_result(self):
        first = self.pin({"app.py": b"# SG-R008\n"})
        saved = self.analyze(first)
        second = self.pin({"app.py": b"# SG-R009\n"})
        with patch.object(static_analysis, "MAX_RESPONSE_BYTES", 8):
            failure = static_analysis.analyze_staged_snapshot(second)
        self.assertEqual(
            failure, static_analysis.AnalysisRejection("parser-output-limit", "app.py")
        )
        self.assertEqual(saved, self.analyze(first))
