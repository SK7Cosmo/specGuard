"""Protected Local Engineering checks for gaps left by the G8 review."""

import json
import sqlite3
import subprocess
import zlib
from contextlib import asynccontextmanager, closing
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from test_local_ai import KEY, provider_reply
from test_local_workflow import (
    NODE,
    REPORT,
    SPEC,
    LocalWorkflowHarness,
    encoded,
    fixture_git_command,
)

from specguard.app import create_app
from specguard.evidence import ReportOrigin
from specguard.local_workflow import LocalWorkflow

THRESHOLD = (
    b"## SG-R001\nRecord capacity.\n### SG-R001-AC01\nAccept at most 100 records.\n"
)
FAILURE = (
    b"## SG-R002\nTimeout behavior.\n### SG-R002-AC01\n"
    b"Return status 408 when processing times out.\n"
)
OUTSIDE = b"## SG-R002\nOther stack.\n### SG-R002-AC01\nVerify the other stack.\n"
SEMANTIC_REPORT = (
    b'<testsuite><testcase classname="test_revision" name="test_capacity"><failure/>'
    b'</testcase><testcase classname="test_revision" name="test_timeout"><failure/>'
    b"</testcase></testsuite>"
)
FIELD_REVIEW = ("SG-R001-AC01", "test_field", 2, "The required field is absent.")
REPORT_MARKER = "g9-private-report-probe"
UNREVIEWED = "G9 unreviewed response probe"


class G9OfflineTests(LocalWorkflowHarness):
    @asynccontextmanager
    async def authenticated(
        self, *, commits=None, report_source=None, report=REPORT, **options
    ):
        origins = {}
        if report_source is not None:
            origins[sha256(report).hexdigest()] = ReportOrigin(
                (commits or (self.commit,))[0],
                sha256(report_source).hexdigest(),
                "g9-fixture-record",
            )
        codes = []
        workflow = LocalWorkflow(
            self.database,
            self.repository,
            commits or (self.commit,),
            Path(NODE),
            report_origins=origins,
            **options,
        )
        app = create_app(self.addr, codes.append, workflow=workflow)
        async with app.router.lifespan_context(app):
            client = await self.session(app)
            await self.bootstrap(client, codes[-1])
            yield client

    async def ok(self, client, operation, data, key=None):
        response = await self.send(client, operation, data, key)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    async def write(self, client, view, operation, data, key):
        return await self.ok(
            client,
            operation,
            data | {"baseline": view["current"], "version": view["version"]},
            key,
        )

    async def review(self, client, view, name, arguments, key, rationale):
        return await self.write(
            client,
            view,
            "apply",
            {"operation_name": name, "arguments": arguments | {"rationale": rationale}},
            key,
        )

    async def collect_evidence(self, client, view, targets, raw=REPORT):
        view = await self.write(
            client,
            view,
            "report",
            {"source": "g9-report", "content": encoded(raw)},
            "report",
        )
        (report,) = view["audit"]["reports"]
        for target, name, line, observed in targets:
            (test,) = [row for row in view["artifacts"] if row["name"] == name]
            (result,) = [row for row in report["results"] if row["name"] == name]
            view = await self.review(
                client,
                view,
                "review_assertion",
                {
                    "report_id": report["id"],
                    "result_id": result["id"],
                    "criterion_id": target,
                    "test_id": test["id"],
                    "line": line,
                    "observed": "failed",
                    "observation": observed,
                    "relevance": "relevant",
                },
                "assertion-" + target,
                "Manually assessed the fixture assertion against the reviewed expectation.",
            )
        self.assertEqual(report["origin"]["acquisition_reference"], "g9-fixture-record")
        return view

    def add_fixture_file(self, name, body):
        repo = self.root / "repo"
        (repo / name).write_bytes(body)
        fixture_git_command(repo, "add", name)
        fixture_git_command(repo, "commit", "--no-verify", "--no-gpg-sign", "-qm", name)
        return fixture_git_command(repo, "rev-parse", "HEAD").decode("ascii")

    async def propose(self, client, view, source, key):
        proposed = await self.write(
            client, view, "stage", self.stage(source), "proposal-" + key
        )
        self.assertEqual(proposed["current"], view["current"])
        return proposed

    async def decide(
        self, client, view, key, classification, rationale, decision="approve"
    ):
        return await self.review(
            client,
            view,
            "decide_revision",
            {
                "proposal": view["revision_proposals"][-1]["id"],
                "decision": decision,
                "classification": classification,
                "lineage": {},
            },
            "decision-" + key,
            rationale,
        )

    async def export(self, client, baseline):
        return (await self.ok(client, "export", {"baseline": baseline}))["export"]

    def assert_revisions(self, audit, expected, specification):
        self.assertEqual(audit["baseline"]["commit"], self.commit)
        self.assertEqual(
            audit["baseline"]["specification_digest"], sha256(specification).hexdigest()
        )
        for key, group in (("requirement", "requirements"), ("criterion", "criteria")):
            reference = [row[key] for row in audit[group]]
            suffix = "-AC01" if key == "criterion" else ""
            self.assertEqual(
                {ref["object_id"]: ref["revision"] for ref in reference},
                {
                    identifier + suffix: revision
                    for identifier, revision in expected.items()
                },
            )

    async def test_wording_and_reorder_keep_revisions_and_original_evidence(self):
        source = SPEC + OUTSIDE
        changed = OUTSIDE + SPEC.replace(
            b"Synthetic requirement.", b"Synthetic obligation."
        )
        async with self.authenticated(report_source=source) as client:
            view = await self.ok(client, "stage", self.stage(source), "original")
            view = await self.collect_evidence(client, view, [FIELD_REVIEW])
            previous = view["current"]
            recorded = json.loads(await self.export(client, previous))
            self.assertEqual(recorded["criteria"][0]["verdict"], "failed")
            self.assertTrue(recorded["criteria"][0]["evidence_ids"])
            view = await self.propose(client, view, changed, "wording")
            view = await self.decide(
                client,
                view,
                "wording",
                "wording",
                "Only the prose and display order changed.",
            )
            current = view["current"]
            self.assertNotEqual(current, previous)
        async with self.authenticated(report_source=source) as client:
            prior = json.loads(await self.export(client, previous))
            latest = json.loads(await self.export(client, current))
            active = await self.ok(client, "view", {"baseline": current})
        for audit, original in ((prior, source), (latest, changed)):
            self.assert_revisions(audit, {"SG-R001": 1, "SG-R002": 1}, original)
        self.assertEqual(
            [row["id"] for row in active["requirements"]],
            ["SG-R002", "SG-R001"],
        )
        for field in ("reports", "assessments", "criteria"):
            self.assertEqual(prior[field], recorded[field], field)
        self.assertEqual(prior["reports"][0]["receiving_baseline"]["id"], previous)

    async def test_separate_semantic_changes_keep_old_evidence_and_increment_revisions(
        self,
    ):
        self.commit = self.add_fixture_file(
            "test_revision.py",
            b"def test_capacity():\n    result = submit_records(100)\n"
            b"    assert 'accepted' in result\n\n"
            b"def test_timeout():\n    result = simulate_timeout()\n"
            b"    assert 'status_408' in result\n",
        )
        source = THRESHOLD + FAILURE
        threshold_change = THRESHOLD.replace(b"100 records", b"90 records") + FAILURE
        failure_change = threshold_change.replace(b"status 408", b"status 504")
        async with self.authenticated(
            report_source=source, report=SEMANTIC_REPORT
        ) as client:
            original = await self.ok(client, "stage", self.stage(source), "original")
            original = await self.collect_evidence(
                client,
                original,
                [
                    (
                        "SG-R001-AC01",
                        "test_capacity",
                        3,
                        "The 100-record input was refused.",
                    ),
                    (
                        "SG-R002-AC01",
                        "test_timeout",
                        7,
                        "The response did not have status 408.",
                    ),
                ],
                SEMANTIC_REPORT,
            )
            baseline = original["current"]
            captured = json.loads(await self.export(client, baseline))
            proposed = await self.propose(
                client, original, threshold_change, "declined"
            )
            declined = await self.decide(
                client,
                proposed,
                "declined",
                "semantic",
                "Keep the original capacity for now.",
                "decline",
            )
            self.assertEqual(declined["current"], baseline)
            proposed = await self.propose(
                client, declined, threshold_change, "threshold"
            )
            threshold = await self.decide(
                client,
                proposed,
                "threshold",
                "semantic",
                "The reviewed capacity is now 90 records.",
            )
            proposed = await self.propose(client, threshold, failure_change, "failure")
            failure = await self.decide(
                client,
                proposed,
                "failure",
                "semantic",
                "Review approved status 504 on timeout.",
            )
        async with self.authenticated(
            report_source=source, report=SEMANTIC_REPORT
        ) as client:
            old = json.loads(await self.export(client, baseline))
            updated = json.loads(await self.export(client, threshold["current"]))
            final = json.loads(await self.export(client, failure["current"]))
            reopened = await self.ok(client, "view", {"baseline": failure["current"]})
        self.assertEqual(old["assessments"], captured["assessments"])
        self.assertEqual(
            [row["verdict"] for row in old["criteria"]], ["failed", "failed"]
        )
        self.assert_revisions(old, {"SG-R001": 1, "SG-R002": 1}, source)
        self.assert_revisions(updated, {"SG-R001": 2, "SG-R002": 1}, threshold_change)
        self.assert_revisions(final, {"SG-R001": 2, "SG-R002": 2}, failure_change)
        self.assertIn("stale-baseline", updated["criteria"][0]["reason_codes"])
        self.assertIn("stale-baseline", final["criteria"][1]["reason_codes"])
        decisions = reopened["revision_proposals"]
        self.assertEqual(
            [row["state"] for row in decisions], ["declined", "approved", "approved"]
        )
        self.assertEqual(
            [row["classification"] for row in decisions[1:]], ["semantic"] * 2
        )
        self.assertEqual(
            [row["rationale"] for row in decisions],
            [
                "Keep the original capacity for now.",
                "The reviewed capacity is now 90 records.",
                "Review approved status 504 on timeout.",
            ],
        )
        self.assertTrue(
            all(row["reviewer"].startswith("operator-") for row in decisions)
        )

    async def test_joined_mixed_export_contains_blocked_criterion_and_reviewed_evidence(
        self,
    ):
        commit = self.add_fixture_file("other.go", b"package fixture\n")
        source = SPEC + OUTSIDE
        input_report = REPORT.replace(
            b"<failure/>",
            f'<failure message="password={REPORT_MARKER}"/>'.encode("ascii"),
        )
        captures = []

        def mock_receiver(request):
            captures.append(request.content)
            return provider_reply(request, UNREVIEWED)

        async with self.authenticated(
            commits=(commit,),
            report_source=source,
            report=input_report,
            ai_preview=True,
            ai_environment={"GROQ_API_KEY": KEY},
            groq_test_handler=mock_receiver,
        ) as client:
            view = await self.ok(
                client, "stage", self.stage(source) | {"revision": commit}, "mixed"
            )
            view = await self.collect_evidence(
                client, view, [FIELD_REVIEW], input_report
            )
            (route,) = [
                row for row in view["artifacts"] if row["kind"] == "fastapi-route"
            ]
            view = await self.review(
                client,
                view,
                "manual_trace",
                {"target": "SG-R001", "artifact_id": route["id"]},
                "route",
                "Reviewed the fixture route at its pinned location.",
            )
            (notice,) = [
                row
                for row in view["audit"]["coverage"]["notices"]
                if row["path"] == "other.go"
            ]
            view = await self.review(
                client,
                view,
                "review_scope",
                {"criterion": "SG-R002-AC01", "notice": notice["id"]},
                "scope",
                "The remaining criterion depends on the unsupported fixture file.",
            )
            baseline = view["current"]
            before = view["audit"]["criteria"]
            previewed = await self.write(
                client,
                view,
                "apply",
                {
                    "operation_name": "preview_ai",
                    "arguments": {
                        "target_id": "SG-R001-AC01",
                        "artifact_id": route["id"],
                    },
                },
                "preview",
            )
            preview = previewed["ai"]["preview"]
            approved = await self.write(
                client,
                previewed,
                "apply",
                {
                    "operation_name": "consent_ai",
                    "arguments": {"preview_id": preview["id"], "action": "approve"},
                },
                "consent",
            )
            response = await self.write(
                client,
                approved,
                "ai-dispatch",
                {"preview_id": preview["id"]},
                "mock-reply",
            )
            (attempt,) = response["ai"]["attempts"]
            (suggestion,) = attempt["suggestions"]
            self.assertEqual(
                (suggestion["rationale"], suggestion["state"]),
                (UNREVIEWED, "awaiting-review"),
            )
            self.assertEqual(response["audit"]["criteria"], before)
            self.assertEqual(captures, [preview["payload"].encode("ascii")])
            self.assertNotIn(REPORT_MARKER, preview["payload"])
        async with self.authenticated(
            commits=(commit,),
            report_source=source,
            report=input_report,
        ) as client:
            raw = await self.export(client, baseline)
        audit = json.loads(raw)
        self.assertEqual(audit["schema_version"], 3)
        for excluded in (REPORT_MARKER, UNREVIEWED, KEY):
            self.assertNotIn(excluded, raw)
        self.assertEqual(audit["baseline"]["commit"], commit)
        self.assertEqual(
            audit["baseline"]["specification_digest"], sha256(source).hexdigest()
        )
        (link,) = audit["links"]
        self.assertEqual(
            (link["origin"], link["state"], link["target"]["object_id"]),
            ("manual", "confirmed", "SG-R001"),
        )
        self.assertTrue(link["reviewer"].startswith("operator-"))
        self.assertIn("service.py", json.dumps(link))
        self.assertTrue(
            any(
                row["rule"].startswith("fastapi-") and row["state"] == "candidate"
                for row in audit["findings"]
            )
        )
        failure, blocked = audit["criteria"]
        self.assertEqual(
            (failure["criterion"]["object_id"], failure["verdict"]),
            ("SG-R001-AC01", "failed"),
        )
        self.assertIn("assertion-mismatch", failure["reason_codes"])
        self.assertEqual(
            (blocked["criterion"]["object_id"], blocked["verdict"]),
            ("SG-R002-AC01", "unresolved"),
        )
        self.assertIn("unsupported-scope", blocked["reason_codes"])
        self.assertEqual(blocked["scope_notice_ids"], [notice["id"]])
        self.assertEqual(blocked["evidence_ids"], [])
        self.assertEqual(audit["coverage"]["status"], "partial")
        self.assertIn(notice, audit["coverage"]["notices"])
        (assessment,) = audit["assessments"]
        self.assertEqual(failure["evidence_ids"], [assessment["id"]])
        (report,) = audit["reports"]
        with closing(sqlite3.connect(self.database)) as database:
            (body,) = database.execute(
                "SELECT body FROM artifacts WHERE digest = ?",
                (report["artifact_digest"],),
            ).fetchone()
        self.assertEqual(report["artifact_digest"], sha256(body).hexdigest())
        self.assertNotIn(REPORT_MARKER.encode("ascii"), body)
        self.assertEqual(
            json.loads(body),
            {
                "schema_version": 1,
                "results": [
                    {
                        "classname": "test_example",
                        "name": "test_field",
                        "outcome": "failed",
                        "identity_withheld": False,
                    }
                ],
            },
        )
        self.assertEqual(
            report["origin"]["specification_digest"], sha256(source).hexdigest()
        )

    async def test_snapshot_scope_refuses_non_source_entries_at_protected_boundary(
        self,
    ):
        repo = self.root / "repo"
        sentinel = self.root / "marker.txt"
        marker = b"outside_snapshot_g9_control"
        sentinel.write_bytes(marker)
        link = fixture_git_command(
            repo, "hash-object", "-w", "--stdin", input=b"../marker.txt"
        ).decode()
        fixture_git_command(
            repo, "update-index", "--add", "--cacheinfo", f"120000,{link},outside-link"
        )
        fixture_git_command(
            repo,
            "update-index",
            "--add",
            "--cacheinfo",
            f"160000,{self.commit},outside-module",
        )
        fixture_git_command(
            repo, "commit", "--no-verify", "--no-gpg-sign", "-qm", "inert entries"
        )
        commit = fixture_git_command(repo, "rev-parse", "HEAD").decode()
        async with self.authenticated(commits=(commit,)) as client:
            view = await self.ok(
                client, "stage", self.stage() | {"revision": commit}, "scoped"
            )
            self.assertEqual(view["audit"]["baseline"]["commit"], commit)
            paths = {row["path"] for row in view["audit"]["coverage"]["notices"]}
            self.assertTrue({"outside-link", "outside-module"} <= paths)
            for name in ("../marker.txt", "outside-link", "outside-module/marker.txt"):
                with self.subTest(name=name):
                    rejected = await self.send(
                        client,
                        "source",
                        {"baseline": view["current"], "object": name, "offset": 0},
                    )
                    self.assertEqual(rejected.status_code, 422)
                    self.assertNotIn(marker, rejected.content)
            raw = await self.export(client, view["current"])
        self.assertNotIn(marker.decode(), raw)
        self.assertEqual(sentinel.read_bytes(), marker)

    async def test_invalid_pins_preserve_reviewed_audit_and_do_not_modify_source(self):
        repo = self.root / "repo"

        def git(*args, **options):
            return fixture_git_command(repo, *args, **options).decode("ascii")

        def commit_with_tree(tree):
            return git(
                "hash-object",
                "--literally",
                "-t",
                "commit",
                "-w",
                "--stdin",
                input=(
                    f"tree {tree}\nauthor Fixture <fixture@example.invalid> 1 +0000\n"
                    "committer Fixture <fixture@example.invalid> 1 +0000\n\nSynthetic commit\n"
                ).encode("ascii"),
            )

        bad_tree = git(
            "hash-object",
            "--literally",
            "-t",
            "tree",
            "-w",
            "--stdin",
            input=b"bad tree",
        )
        tree_pin = commit_with_tree(bad_tree)
        blob = git("hash-object", "-w", "--stdin", input=b"reference data")
        good_tree = git(
            "mktree", input=f"100644 blob {blob}\tdata.txt\n".encode("ascii")
        )
        blob_pin = commit_with_tree(good_tree)
        loose = repo / ".git" / "objects" / blob[:2] / blob[2:]
        loose.chmod(0o600)
        loose.write_bytes(zlib.compress(b"blob 14\0incorrect data"))
        missing = "1" * 40
        pins = (self.commit, missing, tree_pin, blob_pin)
        async with self.authenticated(report_source=SPEC) as client:
            view = await self.ok(client, "stage", self.stage(), "retained")
            view = await self.collect_evidence(client, view, [FIELD_REVIEW])
            baseline = view["current"]
            before_export = await self.export(client, baseline)

        def source_hashes():
            return {
                path.relative_to(repo): sha256(path.read_bytes()).hexdigest()
                for path in repo.rglob("*")
                if path.is_file()
            }

        source_before = source_hashes()
        with patch(
            "specguard.git_snapshot.subprocess.Popen", wraps=subprocess.Popen
        ) as processes:
            async with self.authenticated(commits=pins, report_source=SPEC) as client:
                for pin, code, identity in (
                    (missing, "object_missing", missing),
                    (tree_pin, "malformed_tree", bad_tree),
                    (blob_pin, "object_digest_mismatch", blob),
                ):
                    with self.subTest(code=code):
                        rejected = await self.send(
                            client,
                            "stage",
                            self.stage()
                            | {
                                "baseline": baseline,
                                "version": view["version"],
                                "revision": pin,
                            },
                            "invalid-" + code,
                        )
                        self.assertEqual(
                            (rejected.status_code, rejected.json()["code"]), (422, code)
                        )
                        self.assertIn(identity, rejected.json()["message"])
                self.assertEqual(await self.export(client, baseline), before_export)
        self.assertEqual(source_hashes(), source_before)
        git_calls = [
            call
            for call in processes.call_args_list
            if Path(call.args[0][0]).stem.lower() == "git"
        ]
        self.assertTrue(git_calls)
        for call in git_calls:
            argv, environment = call.args[0], call.kwargs["env"]
            self.assertTrue(
                "cat-file" in argv or ("config" in argv and "--no-includes" in argv),
                argv,
            )
            self.assertEqual(environment["GIT_ALLOW_PROTOCOL"], "")
            self.assertEqual(environment["GIT_NO_LAZY_FETCH"], "1")

        async with self.authenticated(report_source=SPEC) as client:
            self.assertEqual(await self.export(client, baseline), before_export)
