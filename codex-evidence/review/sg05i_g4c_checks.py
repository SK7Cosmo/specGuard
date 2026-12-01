"""Independent adversarial closure checks on disposable local fixtures."""

import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import sg05i_g4a_checks as original
from test_local_workflow_browser import _process

GIT, NODE, SPEC, REPORT = original.GIT, original.NODE, original.SPEC, original.REPORT


class Api:
    def __init__(self, client, origin):
        self.client = client
        self.origin = origin

    def send(self, name, data, key=None, expect_status=200):
        headers = {"origin": self.origin}
        if key:
            headers["idempotency-key"] = key
        reply = self.client.post(
            self.origin + "/api/v1/workflow/" + name, data=data, headers=headers
        )
        if reply.status != expect_status:
            raise AssertionError((name, reply.status, reply.text()))
        return reply.json()

    def stage(self, view, pin, source, key):
        return self.send(
            "stage",
            {
                "baseline": view["current"],
                "version": view["version"],
                "revision": pin,
                "format": "markdown",
                "content": original.encoded(source),
            },
            key,
        )

    def command(self, view, name, args, key, expect_status=200):
        return self.send(
            "apply",
            {
                "baseline": view["current"],
                "version": view["version"],
                "operation_name": name,
                "arguments": args,
            },
            key,
            expect_status,
        )

    def revision(
        self, view, decision, classification, key, lineage=None, expect_status=200
    ):
        return self.command(
            view,
            "decide_revision",
            {
                "proposal": view["revision_proposals"][-1]["id"],
                "decision": decision,
                "classification": classification,
                "lineage": lineage or {},
                "rationale": "Independent closure control on pinned synthetic data.",
            },
            key,
            expect_status,
        )

    def export(self, baseline):
        return json.loads(self.send("export", {"baseline": baseline})["export"])


def fingerprint(raw):
    return hashlib.sha256(raw).hexdigest()


def db_rows(path):
    with closing(sqlite3.connect(path)) as db:
        return tuple(
            db.execute(query).fetchall()
            for query in (
                "SELECT state,integrity FROM audit",
                "SELECT digest,body FROM artifacts ORDER BY digest",
                "SELECT operation,key,binding,selection FROM operations ORDER BY operation,key",
            )
        )


def loose_commit(repo, pin):
    objects = (repo / ".git" / "objects").resolve()
    path = (objects / pin[:2] / pin[2:]).resolve()
    assert path.is_relative_to(objects) and path.is_file()
    return path


def fixture(root, source_a=SPEC):
    repo, db, path = root / "repo", root / "audit.db", root / "profile.json"
    first = original.fixture_git(repo)
    (repo / "review-note.md").write_bytes(b"Second approved Git pin.\n")
    original.fixture_git_command(repo, "add", "review-note.md")
    original.fixture_git_command(
        repo, "commit", "--no-verify", "--no-gpg-sign", "-qm", "Independent second pin"
    )
    second = original.fixture_git_command(repo, "rev-parse", "HEAD").decode()
    newer_source = source_a + b"\n"
    same_results = REPORT.replace(b"<testsuite>", b'<testsuite name="second-origin">')
    path.write_text(
        json.dumps(
            {
                "database": str(db),
                "repository": str(repo),
                "git": GIT,
                "node": NODE,
                "commits": [first, second],
                "report_origins": {
                    fingerprint(raw): {
                        "commit": pin,
                        "specification_digest": fingerprint(source),
                        "acquisition_reference": reference,
                    }
                    for raw, pin, source, reference in (
                        (REPORT, first, source_a, "original-acquisition"),
                        (same_results, second, newer_source, "second-acquisition"),
                    )
                },
            }
        ),
        encoding="utf-8",
    )
    return repo, db, path, first, second, newer_source, same_results


def import_args(view, raw, source):
    return {
        "baseline": view["current"],
        "version": view["version"],
        "source": source,
        "content": original.encoded(raw),
    }


def record_failure(api, view, criterion="SG-R001-AC01"):
    view = api.send(
        "report", import_args(view, REPORT, "failure.xml"), "original-report"
    )
    (report,) = view["audit"]["reports"]
    test = next(item for item in view["artifacts"] if item["name"] == "test_field")
    return api.command(
        view,
        "review_assertion",
        {
            "report_id": report["id"],
            "result_id": report["results"][0]["id"],
            "criterion_id": criterion,
            "test_id": test["id"],
            "line": 2,
            "observed": "failed",
            "observation": "Independent pinned field assertion failed.",
            "relevance": "relevant",
            "rationale": "Compared the fixture report and source.",
        },
        "original-review",
    )


def acquire_api(pw, origin, code):
    client = pw.request.new_context()
    reply = client.post(
        origin + "/api/v1/session",
        headers={
            "origin": origin,
            "x-specguard-bootstrap": code,
        },
    )
    if reply.status != 204:
        client.dispose()
        raise AssertionError(reply.status)
    return Api(client, origin)


@unittest.skipUnless(GIT and NODE, "trusted Git and Node required")
class ClosureChecks(unittest.TestCase):
    def test_pending_and_active_pin_across_separate_service_processes(self):
        from playwright.sync_api import sync_playwright

        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as pw:
            repo, db, profile, first, second, newer, _ = fixture(
                Path(scratch).resolve()
            )
            with _process(profile) as (origin, code):
                api = acquire_api(pw, origin, code)
                active = api.stage({"current": None, "version": 0}, first, SPEC, "base")
                active = record_failure(api, active)
                proposal = api.stage(active, second, newer, "proposal")
                identifier = active["current"]
                saved_export = api.export(identifier)
                self.assertEqual(saved_export["criteria"][0]["verdict"], "failed")
                api.client.dispose()
            unchanged = db_rows(db)
            pending_object = loose_commit(repo, second)
            hold = repo.parent / "held-pending"
            pending_object.rename(hold)
            with _process(profile) as (origin, code):
                api = acquire_api(pw, origin, code)
                view = api.send("view", {"baseline": identifier})
                prior = view["revision_proposals"][-1]
                self.assertEqual(
                    (prior["state"], prior["availability"]), ("pending", "unavailable")
                )
                self.assertEqual(
                    (view["current"], view["version"]),
                    (identifier, proposal["version"]),
                )
                self.assertEqual(
                    api.export(identifier)["criteria"], saved_export["criteria"]
                )
                failure = api.revision(
                    view, "approve", "semantic", "approve", expect_status=422
                )
                self.assertEqual(failure["code"], "snapshot-unavailable")
                self.assertEqual(db_rows(db), unchanged)
                api.client.dispose()
            hold.rename(pending_object)
            with _process(profile) as (origin, code):
                api = acquire_api(pw, origin, code)
                view = api.send("view", {"baseline": identifier})
                self.assertEqual(
                    view["revision_proposals"][-1]["availability"], "available"
                )
                approved = api.revision(view, "approve", "semantic", "approve")
                successor = approved["current"]
                self.assertNotEqual(successor, identifier)
                api.client.dispose()
            commit_object = loose_commit(repo, second)
            hold = repo.parent / "held-active"
            commit_object.rename(hold)
            prior_rows = db_rows(db)
            with _process(profile) as (origin, code):
                api = acquire_api(pw, origin, code)
                for requested in (None, successor):
                    for name in ("view", "export"):
                        problem = api.send(
                            name, {"baseline": requested}, expect_status=422
                        )
                        self.assertEqual(problem["code"], "snapshot-unavailable")
                        self.assertTrue({"audit", "export", "view"}.isdisjoint(problem))
                reopened = api.send("view", {"baseline": identifier})
                self.assertEqual(reopened["current"], successor)
                self.assertEqual(reopened["audit"]["baseline"]["id"], identifier)
                self.assertEqual(
                    api.export(identifier)["criteria"], saved_export["criteria"]
                )
                self.assertEqual(db_rows(db), prior_rows)
                api.client.dispose()
            hold.rename(commit_object)
            with _process(profile) as (origin, code):
                api = acquire_api(pw, origin, code)
                recovered = api.export(successor)
                self.assertEqual(recovered["baseline"]["commit"], second)
                self.assertEqual(
                    recovered["baseline"]["specification_digest"], fingerprint(newer)
                )
                self.assertEqual(db_rows(db), prior_rows)
                api.client.dispose()

    def test_crossed_split_preserves_previous_evidence_and_transaction(self):
        from playwright.sync_api import sync_playwright

        start = SPEC + original.requirement(2, "Continuing obligation")
        new = b"".join(
            original.requirement(i, f"New obligation {i}") for i in (2, 3, 4)
        )
        new = new.replace(b"SG-R002-AC01", b"SG-R002-AC02", 1)
        wrong = {
            "SG-R001": ["SG-R003", "SG-R004"],
            "SG-R001-AC01": ["SG-R003-AC01", "SG-R002-AC02"],
            "SG-R002-AC01": ["SG-R004-AC01"],
        }
        right = {
            "SG-R001": ["SG-R003", "SG-R004"],
            "SG-R001-AC01": ["SG-R003-AC01", "SG-R004-AC01"],
            "SG-R002-AC01": ["SG-R002-AC02"],
        }
        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as pw:
            _, db, profile, first, _, _, _ = fixture(Path(scratch).resolve(), start)
            with _process(profile) as (origin, code):
                api = acquire_api(pw, origin, code)
                view = api.stage({"current": None, "version": 0}, first, start, "base")
                view = record_failure(api, view)
                baseline = view["current"]
                before = api.export(baseline)
                staged = api.stage(view, first, new, "split")
                saved = db_rows(db)
                api.client.dispose()
            with _process(profile) as (origin, code):
                api = acquire_api(pw, origin, code)
                problem = api.revision(
                    staged, "approve", "split", "decision", wrong, 422
                )
                self.assertEqual(problem["code"], "criterion-lineage")
                self.assertEqual(db_rows(db), saved)
                after = api.export(baseline)
                for key in (
                    "baseline",
                    "criteria",
                    "assessments",
                    "reports",
                    "verdict_history",
                ):
                    self.assertEqual(after[key], before[key])
                self.assertEqual(after["revision_history"][-1]["state"], "pending")
                approved = api.revision(staged, "approve", "split", "decision", right)
                self.assertEqual(approved["revision_proposals"][-1]["lineage"], right)
                self.assertNotEqual(approved["current"], baseline)
                self.assertEqual(api.export(baseline)["criteria"], before["criteria"])
                api.client.dispose()


@unittest.skipUnless(
    os.environ.get("SPECGUARD_WORKSPACE_BROWSER") and GIT and NODE,
    "approved Chrome, Git and Node required",
)
class BrowserClosureChecks(unittest.TestCase):
    def test_captured_history_browser_and_dual_origin_reimport(self):
        from playwright.sync_api import expect, sync_playwright

        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as pw:
            repo, db, profile, first, second, newer, same_results = fixture(
                Path(scratch).resolve()
            )
            with _process(profile) as (origin, code):
                api = acquire_api(pw, origin, code)
                view = api.stage({"current": None, "version": 0}, first, SPEC, "base")
                view = record_failure(api, view)
                baseline = view["current"]
                (report,) = view["audit"]["reports"]
                digest = report["artifact_digest"]
                staged = api.stage(view, second, newer, "proposal")
                active = api.revision(staged, "approve", "semantic", "activate")
                successor = active["current"]
                (pristine,) = api.export(successor)["verdict_history"]
                capture = pristine["as_recorded"]
                self.assertEqual(pristine["evaluation"], "revalidated")
                self.assertEqual(capture["criteria"][0]["verdict"], "failed")
                self.assertEqual(capture["reports"][0]["integrity"], "intact")
                api.client.dispose()

            with closing(sqlite3.connect(db)) as store, store:
                store.execute("DELETE FROM artifacts WHERE digest=?", (digest,))
            with _process(profile) as (origin, code):
                api = acquire_api(pw, origin, code)
                pending = api.send("view", {"baseline": successor})
                submission = import_args(pending, same_results, "second-origin.xml")
                api.send("report", submission, "new-origin")
                replay = api.send("report", submission, "new-origin")
                second_report = next(
                    item
                    for item in replay["audit"]["reports"]
                    if item["source"] == "second-origin.xml"
                )
                self.assertEqual(second_report["origin_status"], "matched")
                self.assertEqual(second_report["artifact_digest"], digest)
                self.assertEqual(second_report["integrity"], "missing-artifact")
                self.assertEqual(db_rows(db)[1], [])
                reopened = api.export(baseline)
                self.assertEqual(reopened["criteria"][0]["verdict"], "unresolved")
                self.assertIn(
                    "missing-artifact", reopened["criteria"][0]["reason_codes"]
                )
                self.assertEqual(reopened["criteria"][0]["evidence_ids"], [])
                self.assertEqual(
                    api.export(successor)["verdict_history"][0]["as_recorded"], capture
                )
                browser = pw.chromium.launch(
                    executable_path=os.environ["SPECGUARD_WORKSPACE_BROWSER"],
                    args=["--disable-background-networking"],
                )
                with browser:
                    context = browser.new_context(
                        accept_downloads=True, service_workers="block"
                    )
                    context.add_cookies(api.client.storage_state()["cookies"])
                    unexpected = []

                    def restrict(route):
                        if route.request.url.startswith(origin + "/"):
                            route.continue_()
                        else:
                            unexpected.append(route.request.url)
                            route.abort()

                    context.route("**/*", restrict)
                    page = context.new_page()
                    page.goto(origin)
                    page.get_by_role("link", name="History & export").click()
                    page.get_by_text("Historical capture", exact=False).click()
                    expect(
                        page.get_by_text("captured as failed", exact=False)
                    ).to_be_visible()
                    expect(
                        page.get_by_text(
                            "current evaluation for this baseline: unresolved",
                            exact=False,
                        )
                    ).to_be_visible()
                    with page.expect_download() as ready:
                        page.get_by_role("button", name="Download audit JSON").click()
                    exported = json.loads(
                        ready.value.path().read_text(encoding="utf-8")
                    )
                    (current,) = exported["verdict_history"]
                    self.assertEqual(current["as_recorded"], capture)
                    self.assertEqual(current["criteria"][0]["verdict"], "unresolved")
                    self.assertEqual(
                        current["reports"][0]["integrity"], "missing-artifact"
                    )
                    self.assertEqual(unexpected, [])
                api.client.dispose()

            removed = loose_commit(repo, first)
            removed.rename(repo.parent / "held-historical")
            before = db_rows(db)
            with _process(profile) as (origin, code):
                api = acquire_api(pw, origin, code)
                (history,) = api.export(successor)["verdict_history"]
                self.assertEqual(history["evaluation"], "snapshot-unavailable")
                self.assertEqual(history["criteria"], [])
                self.assertEqual(history["as_recorded"], capture)
                self.assertEqual(history["reports"][0]["integrity"], "missing-artifact")
                self.assertEqual(db_rows(db), before)
                api.client.dispose()


if __name__ == "__main__":
    unittest.main()
