"""SG-05D component oracles derived from the original acceptance cases."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from unittest.mock import patch

from specguard import static_analysis
from specguard.baseline import stage_baseline
from specguard.git_snapshot import LocalGitRepository, Snapshot
from specguard.specification import SpecFormat, stage_specification
from specguard.static_analysis import (
    AnalysisRejection,
    analyze_staged_snapshot,
    dismiss_finding,
    implementation_gaps,
    manual_link,
    review_candidate,
)

GIT = shutil.which("git")
NODE = shutil.which("node")
TYPESCRIPT = (
    Path(__file__).resolve().parents[1]
    / "specguard/_static/node_modules/typescript/lib/typescript.js"
)
SPEC = b"""## SG-R008
Inventory
### SG-R008-AC01
Index fixture artifacts.
## SG-R009
Propose trace links
### SG-R009-AC01
Match whole identifiers.
## SG-R012
Show gaps
### SG-R012-AC01
Identify missing implementation links.
"""
PYTHON = b'''from fastapi import APIRouter as Router
from pathlib import Path
raise RuntimeError("Python fixture must never execute")
router = Router()
other = object()

@router.get("/raise")
def raise_route():
    """SG-R008"""
    raise NotImplementedError

@router.post("/call")
async def call_route():
    raise NotImplementedError()

@router.put("/pass")
def pass_route():
    pass

@router.delete("/ellipsis")
def ellipsis_route():
    ...

@router.get("/literal")
def literal_route():
    return {"ok": [1, True, None]}  # specguard:sample

@router.get("/comments")
def comments_route():
    # specguard:sample
    return "example"

@router.get("/working")
def working():
    do_work()
    return {"ok": True}

@router.get("/service")
def service_route():
    return service()  # specguard:sample

@router.get("/unmarked")
def unmarked():
    return {"ok": True}

@router.get("/string")
def marker_in_string():
    return "# specguard:sample"

@router.get("/wrong-indent")
def wrong_indent():
    if ready:
        # specguard:sample
        use_service()
    return {"ok": True}

@other.get("/lookalike")
def false_route():
    pass

def unbound():
    pass
'''
MATCHES = (
    "def implemented():\r\n"
    '    return "café SG-R008; SG-R008-AC01"\r\n'
    "    # SG-R008X XSG-R008 SG-R008-AC01-extra SG-R008-AC0 SG-R08 "
    "sg-r008 _SG-R008 SG-R008_ SG-R800 éSG-R008 SG-R008١\r\n"
    "    # (SG-R009), [SG-R009-AC01].\r\n"
    "    diff = SG-R008\r\n"
).encode()
TSX = b"""import React from "react";
import "./missing-module";
throw new Error("TypeScript fixture must never execute");
function handleEmpty() {}
function unbound() {}
function wired() { doWork(); }
export default function Home() {
  const localEmpty = () => {};
  return <main>
    <button onClick={() => { /* SG-R008 */ }}>Inline</button>
    <button onClick={handleEmpty}>Function</button>
    <button onClick={localEmpty}>Local</button>
    <button onClick={wired}>Working</button>
    <button onClick={() => send()}>Expression</button>
    <button onClick={() => { return; }}>Return</button>
    <button>Inactive</button>
    <Widget onClick={() => {}}>Custom</Widget>
    <div fakeEvent={() => {}}>Unrelated</div>
    <button onClick={getHandler()}>Dynamic</button>
  </main>;
}
function Shadow({ handleEmpty }: Props) {
  return <button onClick={handleEmpty}>External</button>;
}
"""


@unittest.skipUnless(GIT, "installed Git required")
class StaticAnalysisTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="specguard-static-test-")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.repo = self.root / "selected"
        self.repo.mkdir()
        self.git("init", "--template=", "--object-format=sha1")
        self.reader = LocalGitRepository(self.repo, Path(GIT), timeout=15)

    def git(self, *args):
        env = {
            name: os.environ[name]
            for name in ("SystemRoot", "PATH")
            if name in os.environ
        }
        env.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_PROTOCOL_FROM_USER="0",
            GIT_ALLOW_PROTOCOL="",
        )
        return (
            subprocess.run(
                [
                    GIT,
                    "-c",
                    "user.name=Fixture",
                    "-c",
                    "user.email=fixture@example.invalid",
                    "-c",
                    "core.autocrlf=false",
                    *args,
                ],
                cwd=self.repo,
                env=env,
                capture_output=True,
                check=True,
                timeout=10,
            )
            .stdout.strip()
            .decode()
        )

    def pin(self, files, *, audit="synthetic-sg05d", spec=SPEC):
        for name, source in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(source)
        self.git("add", "--all")
        self.git("commit", "--no-verify", "-m", "Synthetic static fixture")
        snapshot = self.reader.pin(self.git("rev-parse", "HEAD"))
        self.assertIsInstance(snapshot, Snapshot)
        return stage_baseline(
            audit, stage_specification(spec, SpecFormat.MARKDOWN), snapshot
        )

    def analyze(self, baseline, *, node=None):
        result = analyze_staged_snapshot(baseline, node=Path(node) if node else None)
        self.assertNotIsInstance(result, AnalysisRejection)
        return result

    def test_python_positive_negative_and_non_execution(self):
        sentinel = self.root / "source-executed"
        script = PYTHON.replace(
            b'raise RuntimeError("Python fixture must never execute")',
            f'Path({str(sentinel)!r}).touch(); raise RuntimeError("Executed")'.encode(),
        )
        baseline = self.pin(
            {
                "app.py": script,
                "tests/test_api.py": b'def test_endpoint():\n    """SG-R008-AC01"""\n    pass\n',
                "README.md": b"SG-R008",
            }
        )
        # Poison the worktree after pinning. The pinned fixture also raises at
        # module entry, so importing it would prevent a successful inventory.
        (self.repo / "app.py").write_bytes(b"invalid uncommitted Python!")
        marker = self.repo / "untracked.py"
        marker.write_bytes(b"def test_untracked(): pass\n")
        result = self.analyze(baseline)
        self.assertEqual(result.coverage, "supported")
        self.assertEqual(result.notices, ())
        routes = {
            (item.name, item.span.line)
            for item in result.artifacts
            if item.kind == "fastapi-route"
        }
        self.assertEqual(
            routes,
            {
                ("raise_route", 7),
                ("call_route", 12),
                ("pass_route", 16),
                ("ellipsis_route", 20),
                ("literal_route", 24),
                ("comments_route", 28),
                ("working", 33),
                ("service_route", 38),
                ("unmarked", 42),
                ("marker_in_string", 46),
                ("wrong_indent", 50),
            },
        )
        self.assertEqual(
            [(item.rule, item.span.line) for item in result.findings],
            [
                ("fastapi-not-implemented", 10),
                ("fastapi-not-implemented", 14),
                ("fastapi-pass", 18),
                ("fastapi-ellipsis", 22),
                ("sample-literal-response", 26),
                ("sample-literal-response", 31),
            ],
        )
        for finding in result.findings:
            self.assertEqual(finding.state, "candidate")
            self.assertEqual(finding.span.source.commit, baseline.snapshot.commit)
            self.assertIsNotNone(finding.span.source.object_id)
        self.assertIn(
            ("python-test", "test_endpoint"),
            {(a.kind, a.name) for a in result.artifacts},
        )
        self.assertNotIn("untracked.py", {a.span.source.path for a in result.artifacts})
        self.assertFalse(sentinel.exists())
        self.assertEqual(
            [
                (item.name, item.route_method, item.route_path)
                for item in result.artifacts
                if item.kind == "fastapi-route"
            ][:2],
            [("raise_route", "GET", "/raise"), ("call_route", "POST", "/call")],
        )

    def test_invalid_and_unsupported_scope_distinguish_missing_trace(self):
        invalid = self.pin(
            {"broken.py": b"def invalid(:\n  # SG-R008\n", "main.rs": b"fn main() {}"}
        )
        result = self.analyze(invalid)
        self.assertEqual(result.coverage, "unsupported")
        self.assertEqual(
            {(n.path, n.reason) for n in result.notices},
            {("broken.py", "malformed-syntax"), ("main.rs", "unsupported-source")},
        )
        self.assertEqual(
            (result.artifacts, result.candidates, result.findings), ((), (), ())
        )
        mixed = self.pin(
            {"app.py": b"def healthy(): return 1\n", "encoded.py": b"# \xff\n"}
        )
        result = self.analyze(mixed)
        self.assertEqual(result.coverage, "partial")
        self.assertIn(
            ("encoded.py", "invalid-utf8"), {(n.path, n.reason) for n in result.notices}
        )
        self.assertEqual(
            {gap.state for gap in implementation_gaps(result)}, {"scope-incomplete"}
        )

    def test_exact_tokens_and_no_implicit_approval(self):
        baseline = self.pin({"app.py": MATCHES})
        result = self.analyze(baseline)
        self.assertEqual(
            [
                (c.target.object_id, c.signal_span.line, c.signal_span.column)
                for c in result.candidates
            ],
            [
                ("SG-R008", 2, 19),
                ("SG-R008-AC01", 2, 28),
                ("SG-R009", 4, 8),
                ("SG-R009-AC01", 4, 19),
            ],
        )
        for candidate in result.candidates:
            self.assertEqual(candidate.state, "candidate")
            self.assertEqual(candidate.origin, "exact-id")
            self.assertEqual(candidate.provenance, "inferred")
            self.assertIsNone(candidate.reviewer)
            self.assertEqual(candidate.artifact.name, "implemented")
            span = candidate.signal_span
            self.assertEqual(
                MATCHES[span.start_byte : span.end_byte].decode(),
                candidate.target.object_id,
            )
        self.assertEqual(
            {gap.requirement.object_id for gap in implementation_gaps(result)},
            {"SG-R008", "SG-R009", "SG-R012"},
        )
        with self.assertRaises(FrozenInstanceError):
            result.candidates[0].state = "confirmed"

    def test_review_models_keep_attribution_and_require_implementation_artifact(self):
        baseline = self.pin(
            {
                "app.py": PYTHON,
                "tests/test_api.py": b'def test_endpoint():\n    """SG-R009"""\n    pass\n',
            }
        )
        result = self.analyze(baseline)
        source, test = result.candidates
        manual = manual_link(
            result,
            baseline.requirement_ref("SG-R009"),
            test.artifact,
            reviewer="operator",
            rationale="Relevant fixture",
        )
        approved = review_candidate(
            result,
            source.id,
            "confirmed",
            reviewer="operator",
            rationale="Inspected implementation link",
        )
        rejected = review_candidate(
            result, test.id, "rejected", reviewer="operator", rationale="Duplicate link"
        )
        self.assertEqual(
            (manual.origin, approved.reviewer, rejected.state),
            ("manual", "operator", "rejected"),
        )
        gaps = implementation_gaps(result, iter((manual, approved, rejected)))
        self.assertEqual(
            [(g.requirement.object_id, g.state) for g in gaps],
            [("SG-R009", "unlinked"), ("SG-R012", "unlinked")],
        )
        unrelated = baseline.requirement_ref("SG-R012")
        manual_source = manual_link(
            result,
            unrelated,
            source.artifact,
            reviewer="operator",
            rationale="Inspected source",
        )
        manual_test = manual_link(
            result,
            unrelated,
            test.artifact,
            reviewer="operator",
            rationale="Inspected test",
        )
        self.assertEqual(manual_source.target, manual_test.target)
        self.assertNotEqual(manual_source.id, manual_test.id)
        self.assertNotIn(
            unrelated,
            {
                gap.requirement
                for gap in implementation_gaps(result, (manual_source, manual_test))
            },
        )
        finding = result.findings[0]
        dismissed = dismiss_finding(
            result, finding.id, reviewer="operator", rationale="Intentional stub"
        )
        self.assertEqual(
            (dismissed.id, dismissed.state, dismissed.reviewer, dismissed.rationale),
            (finding.id, "dismissed", "operator", "Intentional stub"),
        )
        self.assertEqual(result.findings[0].state, "candidate")
        with self.assertRaises(ValueError):
            implementation_gaps(result, (replace(source, state="confirmed"),))
        with self.assertRaises(ValueError):
            review_candidate(
                result,
                source.id,
                "confirmed",
                reviewer="",
                rationale="Missing reviewer",
            )
        with self.assertRaises(ValueError):
            dismiss_finding(result, finding.id, reviewer="operator", rationale="")
        changed = self.pin({"app.py": b"\n" + PYTHON})
        with self.assertRaises(ValueError):
            implementation_gaps(self.analyze(changed), (approved,))

    def test_test_file_reference_does_not_satisfy_implementation_gap(self):
        baseline = self.pin({"test_api.py": b"# SG-R009\n\ndef test_api(): pass\n"})
        result = self.analyze(baseline)
        candidate = result.candidates[0]
        decision = review_candidate(
            result,
            candidate.id,
            "confirmed",
            reviewer="operator",
            rationale="Test reference",
        )
        self.assertEqual(candidate.artifact.kind, "test-file")
        self.assertEqual(
            {
                item.requirement.object_id
                for item in implementation_gaps(result, (decision,))
            },
            {"SG-R008", "SG-R009", "SG-R012"},
        )

    def test_explicit_unittest_class_links_leave_implementation_gaps_open(self):
        baseline = self.pin(
            {
                "checks.py": b'''from unittest import TestCase
import unittest as unit
from unittest import TestCase as BaseCase

class ApiChecks(TestCase):
    """SG-R008"""
    def test_health(self):
        """SG-R009"""

class AliasChecks(unit.TestCase):
    """SG-R012"""

class ImportedAliasChecks(BaseCase):
    """SG-R009-AC01"""

class Service:
    """SG-R008"""
''',
            }
        )
        report = self.analyze(baseline)
        by_owner = {
            candidate.artifact.name: candidate for candidate in report.candidates
        }
        self.assertEqual(
            {name: link.target.object_id for name, link in by_owner.items()},
            {
                "ApiChecks": "SG-R008",
                "ApiChecks.test_health": "SG-R009",
                "AliasChecks": "SG-R012",
                "ImportedAliasChecks": "SG-R009-AC01",
                "Service": "SG-R008",
            },
        )
        decisions = {
            name: review_candidate(
                report,
                candidate.id,
                "confirmed",
                reviewer="operator",
                rationale="Inspected",
            )
            for name, candidate in by_owner.items()
        }
        for name, decision in decisions.items():
            with self.subTest(owner=name):
                self.assertEqual(
                    (decision.state, decision.reviewer), ("confirmed", "operator")
                )
                gaps = {
                    gap.requirement.object_id
                    for gap in implementation_gaps(report, (decision,))
                }
                self.assertEqual(
                    gaps,
                    {"SG-R009", "SG-R012"}
                    if name == "Service"
                    else {"SG-R008", "SG-R009", "SG-R012"},
                )
                span = decision.signal_span
                self.assertEqual(span.source, baseline.snapshot.location("checks.py"))
                raw = baseline.snapshot.read("checks.py")
                self.assertEqual(
                    raw[span.start_byte : span.end_byte],
                    decision.target.object_id.encode(),
                )
                self.assertEqual(decision.artifact.test_only, name != "Service")
                self.assertEqual(
                    decision.artifact.kind,
                    "python-test"
                    if name == "ApiChecks.test_health"
                    else "python-class",
                )
        self.assertTrue(
            any(
                a.kind == "source-file" and a.name == "checks.py"
                for a in report.artifacts
            )
        )
        self.assertEqual(report, self.analyze(baseline))

    def test_test_class_manual_link_and_conventional_test_file(self):
        baseline = self.pin(
            {
                "checks.py": b"from unittest import TestCase\nclass ManualChecks(TestCase): pass\n",
                "test_api.py": b'''class TestApi:
    """SG-R008"""
    def test_health(self):
        """SG-R009"""
''',
            }
        )
        report = self.analyze(baseline)
        manual = manual_link(
            report,
            baseline.requirement_ref("SG-R012"),
            next(
                artifact
                for artifact in report.artifacts
                if artifact.name == "ManualChecks"
            ),
            reviewer="operator",
            rationale="Inspected test class",
        )
        self.assertEqual(
            {
                gap.requirement.object_id
                for gap in implementation_gaps(report, (manual,))
            },
            {"SG-R008", "SG-R009", "SG-R012"},
        )
        self.assertEqual(
            [link.artifact.name for link in report.candidates],
            ["TestApi", "TestApi.test_health"],
        )
        for link in report.candidates:
            confirmed = review_candidate(
                report,
                link.id,
                "confirmed",
                reviewer="operator",
                rationale="Inspected test",
            )
            self.assertEqual(len(implementation_gaps(report, (confirmed,))), 3)

    @unittest.skipUnless(
        NODE and TYPESCRIPT.is_file(), "locked local TypeScript compiler required"
    )
    def test_typescript_artifact_inside_recognized_test_preserves_test_provenance(self):
        baseline = self.pin(
            {
                "screen.tsx": b"""import { test } from "vitest";
test("SG-R008", () => {
  function TestPanel() { return <button>SG-R009</button>; }
  return <TestPanel />;
});
export function Panel() { return <button>SG-R009</button>; }
"""
            }
        )
        report = self.analyze(baseline, node=NODE)
        self.assertEqual(
            [(c.artifact.name, c.target.object_id) for c in report.candidates],
            [("SG-R008", "SG-R008"), ("TestPanel", "SG-R009"), ("Panel", "SG-R009")],
        )
        for link in report.candidates:
            with self.subTest(owner=link.artifact.name):
                confirmed = review_candidate(
                    report,
                    link.id,
                    "confirmed",
                    reviewer="operator",
                    rationale="Inspected",
                )
                gaps = {
                    gap.requirement.object_id
                    for gap in implementation_gaps(report, (confirmed,))
                }
                self.assertEqual(
                    gaps,
                    {"SG-R008", "SG-R012"}
                    if link.artifact.name == "Panel"
                    else {"SG-R008", "SG-R009", "SG-R012"},
                )
                self.assertEqual(link.artifact.test_only, link.artifact.name != "Panel")

    def test_snapshot_identity_locations_and_deterministic_repeat(self):
        first = self.pin({"app.py": PYTHON})
        result = self.analyze(first)
        self.assertEqual(result, self.analyze(first))
        other_audit = stage_baseline(
            "another-audit", first.specification, first.snapshot
        )
        self.assertEqual(
            [f.id for f in result.findings],
            [f.id for f in self.analyze(other_audit).findings],
        )
        moved = self.pin({"app.py": b"# shifted\r\n" + PYTHON})
        current = self.analyze(moved)
        old, new = result.findings[0], current.findings[0]
        self.assertNotEqual(old.id, new.id)
        self.assertEqual(new.span.line, old.span.line + 1)
        self.assertEqual(new.span.start_byte, old.span.start_byte + 11)
        self.assertEqual(
            new.span.source.object_id, self.git("rev-parse", "HEAD:app.py")
        )
        self.assertEqual(
            old.span.source.object_id,
            hashlib.sha1(
                b"blob " + str(len(PYTHON)).encode() + b"\0" + PYTHON
            ).hexdigest(),
        )
        self.assertEqual(old.span.source.commit, first.snapshot.commit)
        self.assertEqual(new.span.source.commit, moved.snapshot.commit)
        self.assertEqual(result, self.analyze(first))
        with self.assertRaises(TypeError):
            analyze_staged_snapshot(self.repo)

    def test_resource_limits_abort_without_publishing_partial_results(self):
        baseline = self.pin(
            {"a.py": b"def okay(): return 1\n", "z.py": b"#" + b"x" * 128}
        )
        for constant, value, code in (
            ("MAX_FILE_BYTES", 128, "source-file-byte-limit"),
            ("MAX_SOURCE_FILES", 1, "source-file-count-limit"),
            ("MAX_SOURCE_BYTES", 130, "source-aggregate-byte-limit"),
            ("MAX_AUDIT_SECONDS", 0, "analysis-time-limit"),
            ("MAX_AUDIT_RECORDS", 1, "analysis-record-limit"),
        ):
            with (
                self.subTest(constant=constant),
                patch(f"specguard.static_analysis.{constant}", value),
            ):
                result = analyze_staged_snapshot(baseline)
                self.assertIsInstance(result, AnalysisRejection)
                self.assertEqual(result.code, code)
        self.assertEqual(self.analyze(baseline).coverage, "supported")

    def test_missing_node_preserves_scope_diagnostic(self):
        baseline = self.pin({"app.tsx": TSX, "app.py": b"def app(): return 1\n"})
        result = self.analyze(baseline)
        self.assertEqual(result.coverage, "partial")
        self.assertEqual(
            [(n.path, n.reason) for n in result.notices],
            [("app.tsx", "typescript-parser-unavailable")],
        )

    def test_framework_and_blob_parser_limits(self):
        framework = self.pin(
            {
                "app.py": b"from flask import Flask\ndef view(): return 1\n",
                "vendor/library.py": b"def ignored(): pass\n",
            }
        )
        result = self.analyze(framework)
        self.assertEqual(result.coverage, "unsupported")
        self.assertEqual(
            [(n.path, n.reason) for n in result.notices],
            [
                ("app.py", "unsupported-framework"),
                ("vendor/library.py", "excluded-source"),
            ],
        )
        # A long chain is valid grammar and exceeds the AST depth bound.
        deep = self.pin({"deep.py": b"x = " + b"1+" * 500 + b"1\n"})
        result = analyze_staged_snapshot(deep)
        self.assertEqual(result, AnalysisRejection("parser-resource-limit", "deep.py"))
        with patch("specguard.static_analysis.MAX_PATH_BYTES", 7):
            self.assertEqual(
                analyze_staged_snapshot(framework),
                AnalysisRejection("source-path-byte-limit", "vendor/library.py"),
            )

    def test_pinned_unsupported_entry_is_reported_without_traversal(self):
        self.pin({"app.py": b"def healthy(): return 1\n", "target.txt": b"app.py"})
        object_id = self.git("hash-object", "-w", "target.txt")
        self.git(
            "update-index", "--add", "--cacheinfo", f"120000,{object_id},linked.py"
        )
        self.git("commit", "--no-verify", "-m", "Synthetic symlink")
        snapshot = self.reader.pin(self.git("rev-parse", "HEAD"))
        baseline = stage_baseline(
            "fixture", stage_specification(SPEC, SpecFormat.MARKDOWN), snapshot
        )
        result = self.analyze(baseline)
        self.assertEqual(result.coverage, "partial")
        self.assertEqual(
            [(notice.path, notice.reason) for notice in result.notices],
            [("linked.py", "unsupported-snapshot-entry")],
        )
        self.assertEqual(
            {artifact.span.source.path for artifact in result.artifacts}, {"app.py"}
        )

    def test_timed_out_parser_is_reaped(self):
        baseline = self.pin({"app.py": b"def healthy(): return 1\n"})
        workers = []
        parser = static_analysis._Parser

        def launch(*args):
            worker = parser(*args)
            workers.append(worker)
            return worker

        executable = sys._base_executable if os.name == "nt" else sys.executable
        command = [executable, "-I", "-S", "-B", "-c", "import time; time.sleep(10)"]
        with (
            patch.object(static_analysis, "_command", side_effect=(command, None)),
            patch.object(static_analysis, "_Parser", side_effect=launch),
            patch.object(static_analysis, "MAX_FILE_SECONDS", 0.1),
        ):
            result = analyze_staged_snapshot(baseline)
        self.assertEqual(result, AnalysisRejection("analysis-time-limit", "app.py"))
        self.assertEqual(len(workers), 1)
        self.assertIsNotNone(workers[0].process.poll())
        self.assertFalse(workers[0].thread.is_alive())

    @unittest.skipUnless(
        NODE and TYPESCRIPT.is_file(), "locked local TypeScript compiler required"
    )
    def test_typescript_react_next_and_named_js_test(self):
        sentinel = self.root / "javascript-executed"
        script = TSX.replace(
            b'throw new Error("TypeScript fixture must never execute");',
            f'import {{ writeFileSync }} from "node:fs"; writeFileSync({str(sentinel)!r}, "executed");'.encode(),
        )
        fixture = self.pin(
            {
                "app/page.tsx": script,
                "app/api/check/route.ts": b'export function GET() {\n // specguard:sample\n return {"ok": true};\n}\n',
                "pages/about.tsx": b"export default () => <main />;\n",
                "src/api.test.js": b'it("renders SG-R009-AC01", () => { throw Error("do not run"); });\n',
            }
        )
        result = self.analyze(fixture, node=NODE)
        self.assertEqual(result.coverage, "supported")
        self.assertEqual(result.notices, ())
        self.assertEqual(
            {
                (a.kind, a.span.source.path, a.span.line)
                for a in result.artifacts
                if a.kind
                in {
                    "react-component",
                    "next-app-page",
                    "next-pages-page",
                    "next-app-route",
                    "js-test",
                }
            },
            {
                ("react-component", "app/page.tsx", 7),
                ("react-component", "app/page.tsx", 22),
                ("next-app-page", "app/page.tsx", 7),
                ("next-pages-page", "pages/about.tsx", 1),
                ("react-component", "pages/about.tsx", 1),
                ("next-app-route", "app/api/check/route.ts", 1),
                ("js-test", "src/api.test.js", 1),
            },
        )
        self.assertEqual(
            [(f.rule, f.span.source.path, f.span.line) for f in result.findings],
            [
                ("sample-literal-response", "app/api/check/route.ts", 3),
                ("react-empty-handler", "app/page.tsx", 4),
                ("react-empty-handler", "app/page.tsx", 8),
                ("react-empty-handler", "app/page.tsx", 10),
            ],
        )
        self.assertEqual(
            {
                (c.target.object_id, c.artifact.span.source.path)
                for c in result.candidates
            },
            {("SG-R008", "app/page.tsx"), ("SG-R009-AC01", "src/api.test.js")},
        )
        handlers = [item for item in result.artifacts if item.kind == "react-handler"]
        self.assertEqual(
            {(item.name, item.span.line) for item in handlers},
            {
                ("onClick", 4),
                ("onClick", 6),
                ("onClick", 8),
                ("onClick", 10),
                ("onClick", 14),
                ("onClick", 15),
            },
        )
        self.assertFalse(sentinel.exists())
        self.assertEqual(result, self.analyze(fixture, node=NODE))

    @unittest.skipUnless(
        NODE and TYPESCRIPT.is_file(), "locked local TypeScript compiler required"
    )
    def test_typescript_malformed_negative_and_unicode_source_locations(self):
        fixture = self.pin(
            {
                "broken.tsx": b"export function Broken( { /* SG-R008 */",
                "controls.tsx": (
                    'import { readFileSync } from "node:fs";\r\n'
                    'const emoji = "🚀"; /* SG-R008-AC01 */\r\n'
                    "const regex = /SG-R008/; const diff = SG-R009;\r\n"
                    "function Real() { const done = () => {}; return <button onClick={done} />; }\r\n"
                    "function Fake() { return <button onClick={unknown} />; }\r\n"
                    "function Unrelated() { const done = () => {}; return <div />; }\r\n"
                    "function Overridden() { return <button onClick={() => {}} {...props} />; }\r\n"
                ).encode(),
                "app/invalid/page.tsx": b"export default 42;\n",
                "app/api/invalid/route.ts": (
                    b"export function GET() {\n const Response = service;\n"
                    b' // specguard:sample\n return Response.json({"ok": true});\n}\n'
                ),
            }
        )
        result = self.analyze(fixture, node=NODE)
        self.assertEqual(result.coverage, "partial")
        self.assertEqual(
            [(n.path, n.reason) for n in result.notices],
            [("broken.tsx", "malformed-syntax")],
        )
        self.assertEqual(len(result.candidates), 1)
        candidate = result.candidates[0]
        self.assertEqual(candidate.target.object_id, "SG-R008-AC01")
        self.assertEqual(
            (candidate.signal_span.line, candidate.signal_span.column), (2, 26)
        )
        self.assertEqual(
            [(f.rule, f.span.line) for f in result.findings],
            [("react-empty-handler", 4)],
        )
        self.assertFalse(any(a.kind == "next-app-page" for a in result.artifacts))

    @unittest.skipUnless(
        NODE and TYPESCRIPT.is_file(), "locked local TypeScript compiler required"
    )
    def test_typescript_ast_depth_limit(self):
        deep = self.pin({"deep.ts": b"const x = " + b"1+" * 500 + b"1;\n"})
        self.assertEqual(
            analyze_staged_snapshot(deep, node=Path(NODE)),
            AnalysisRejection("parser-resource-limit", "deep.ts"),
        )

    @unittest.skipUnless(
        NODE and TYPESCRIPT.is_file(), "locked local TypeScript compiler required"
    )
    def test_javascript_grammar_modes_keep_valid_pinned_artifacts(self):
        baseline = self.pin(
            {
                "babel.config.js": b'throw new Error("audited config must not run");',
                "bad.jsx": b"export function Screen(props: Props) { return <>SG-R008</>; }",
                "bad.mjs": b'return "SG-R008";',
                "bad.cjs": b'export const label = "SG-R008";',
                "bindings.js": b'const x = "SG-R008"; const x = 1;',
                "good.cjs": b'return "SG-R008";',
                "good.mjs": b'export const label = "SG-R008";',
                "pages/screen.jsx": b"export default function Screen() { return <>SG-R008</>; }",
                "typed.ts": b'export function greet(name: string) { return "SG-R008"; }',
            }
        )
        report = self.analyze(baseline, node=NODE)
        self.assertEqual(report.coverage, "partial")
        self.assertEqual(
            [(n.path, n.reason) for n in report.notices],
            [
                (path, "malformed-syntax")
                for path in ("bad.cjs", "bad.jsx", "bad.mjs", "bindings.js")
            ],
        )
        self.assertEqual(
            [c.signal_span.source.path for c in report.candidates],
            ["good.cjs", "good.mjs", "pages/screen.jsx", "typed.ts"],
        )
        self.assertIn(
            ("react-component", "Screen"), {(a.kind, a.name) for a in report.artifacts}
        )

    @unittest.skipUnless(
        NODE and TYPESCRIPT.is_file(), "locked local TypeScript compiler required"
    )
    def test_commonjs_framework_notice_requires_unshadowed_literal_call(self):
        baseline = self.pin(
            {
                "express.cjs": b'const express = require("express");',
                "shadowed.cjs": (
                    b'function read(require) { return require("express"); }\n'
                    b'{ const require = String; require("koa"); }'
                ),
                "mentioned.cjs": b"""const literal = 'require("express")'; // require("koa")""",
                "supported.cjs": b'const React = require("react");',
            }
        )
        report = self.analyze(baseline, node=NODE)
        self.assertEqual(report.coverage, "partial")
        self.assertEqual(
            [(n.path, n.reason) for n in report.notices],
            [("express.cjs", "unsupported-framework")],
        )
        self.assertEqual(
            {a.span.source.path for a in report.artifacts},
            {"shadowed.cjs", "mentioned.cjs", "supported.cjs"},
        )

    @unittest.skipUnless(
        NODE and TYPESCRIPT.is_file(), "locked local TypeScript compiler required"
    )
    def test_handler_binding_writes_and_shadowing(self):
        baseline = self.pin(
            {
                "handlers.tsx": b"""function readOnly() {}
const reference = { readOnly };
readOnly.label = "metadata";
function localScope(readOnly) { readOnly = replacement; }
function reassigned() {}
reassigned = replacement;
function destructured() {}
({ callback: destructured = readOnly } = data);
function iterated() {}
for (iterated of callbacks) {}
function updated() {}
updated++;
function lowerCase() { return <>ordinary helper</>; }
export function Panel() {
  return <><button onClick={(readOnly)} /><button onClick={reassigned} />
    <button onClick={destructured} /><button onClick={iterated} />
    <button onClick={updated} /></>;
}
""",
            }
        )
        report = self.analyze(baseline, node=NODE)
        self.assertEqual(
            [(f.rule, f.span.line) for f in report.findings],
            [("react-empty-handler", 1)],
        )
        self.assertEqual(
            [a.name for a in report.artifacts if a.kind == "react-component"], ["Panel"]
        )

    def test_explicit_testcase_aliases_ignore_unrelated_bases(self):
        baseline = self.pin(
            {
                "checks.py": b"""import unittest as ut
from unittest import TestCase as Base
from other import TestCase
class ModuleCase(ut.TestCase):
    def test_module(self): pass
class AliasCase(Base):
    def test_alias(self): pass
class ForeignCase(TestCase):
    def test_foreign(self): pass
""",
                "test_pytest.py": b"class TestNaming:\n    def test_legacy(self): pass\n",
            }
        )
        report = self.analyze(baseline)
        self.assertEqual(
            [a.name for a in report.artifacts if a.kind == "python-test"],
            [
                "ModuleCase.test_module",
                "AliasCase.test_alias",
                "TestNaming.test_legacy",
            ],
        )
