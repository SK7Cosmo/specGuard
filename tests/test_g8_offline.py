"""Synthetic checks against real loopback and recoverable SQLite state."""

import json
import multiprocessing
import os
import socket
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import httpx
from test_g6f_browser import navigate
from test_g6f_browser import stage as stage_browser
from test_local_ingress import running_server
from test_local_workflow import GIT, NODE, REPORT, SPEC, encoded, fixture_git
from test_local_workflow_browser import BROWSER, _process
from test_local_workflow_reference import REFERENCE, _g2_repository

from specguard.git_snapshot import LocalGitRepository
from specguard.local_workflow import LocalWorkflow
from specguard.session import MAX_SECONDS

SESSION = "/api/v1/session"
WORKFLOW = "/api/v1/workflow"
CRASHED_AT_COMMIT = 79
HOSTED = Path(__file__).resolve().parents[1] / "frontend" / "out-hosted"


def workflow_at(database, commit):
    repository = LocalGitRepository(database.parent / "repo", Path(GIT), 15)
    return LocalWorkflow(database, repository, (commit,), Path(NODE))


def bootstrap(client, origin, code):
    return client.post(
        SESSION, headers={"origin": origin, "x-specguard-bootstrap": code}
    )


def post(client, origin, operation, data, key=None):
    headers = {"origin": origin}
    if key:
        headers["idempotency-key"] = key
    return client.post(f"{WORKFLOW}/{operation}", json=data, headers=headers)


def stage(client, origin, commit):
    return post(
        client,
        origin,
        "stage",
        {
            "baseline": None,
            "version": 0,
            "revision": commit,
            "format": "markdown",
            "content": encoded(SPEC),
        },
        "stage",
    )


def state(database):
    with closing(sqlite3.connect(database)) as connection:
        return (
            connection.execute("SELECT state, integrity FROM audit").fetchone(),
            connection.execute("SELECT * FROM artifacts ORDER BY digest").fetchall(),
            connection.execute(
                "SELECT * FROM operations ORDER BY operation, key"
            ).fetchall(),
        )


def abort_pending_write(database, commit, body_file):
    workflow = workflow_at(database, commit)
    workflow._before_commit = lambda: os._exit(CRASHED_AT_COMMIT)
    workflow.perform("report", body_file.read_bytes(), "pending-report", lambda: True)


@unittest.skipUnless(GIT and NODE, "trusted installed Git and Node are required")
class G8OfflineTests(unittest.TestCase):
    def test_real_loopback_denies_before_continue_or_store_open(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch).resolve()
            commit = fixture_git(root / "repo")
            workflow = workflow_at(root / "audit.db", commit)
            now = 0
            with (
                running_server(lambda: now, workflow=workflow) as (origin, code),
                httpx.Client(base_url=origin, trust_env=False) as client,
            ):
                self.assertEqual(bootstrap(client, origin, code).status_code, 204)
                self.assertEqual(bootstrap(client, origin, code).status_code, 403)
                staged = stage(client, origin, commit)
                self.assertEqual(staged.status_code, 200, staged.text)
                baseline = staged.json()["current"]
                self.assertEqual(
                    post(client, origin, "view", {"baseline": baseline}).status_code,
                    200,
                )
                endpoint = urlsplit(origin)
                cookie = f"sg_session_{endpoint.port}"
                proof = client.cookies.get(cookie)

                def deny(host, origins, cookies):
                    lines = [
                        f"POST {WORKFLOW}/stage HTTP/1.1",
                        f"Host: {host}",
                        "Content-Type: application/json",
                        "Content-Length: 24",
                        "Idempotency-Key: denied",
                        "Expect: 100-continue",
                        "Connection: close",
                        *(f"Origin: {value}" for value in origins),
                        *(f"Cookie: {value}" for value in cookies),
                    ]
                    with (
                        socket.create_connection(
                            (endpoint.hostname, endpoint.port), timeout=3
                        ) as channel,
                        channel.makefile("rb") as response,
                    ):
                        channel.sendall(
                            ("\r\n".join(lines) + "\r\n\r\n").encode("ascii")
                        )
                        self.assertEqual(
                            response.readline().split()[:2], [b"HTTP/1.1", b"403"]
                        )
                        self.assertIn(b'{"error":"access_denied"}', response.read())

                valid_cookie = [f"{cookie}={proof}"]
                with patch.object(
                    workflow, "_connect", wraps=workflow._connect
                ) as connect:
                    for label, host, origins, cookies in (
                        ("host", "localhost", [origin], valid_cookie),
                        (
                            "foreign-origin",
                            endpoint.netloc,
                            ["http://external.invalid"],
                            valid_cookie,
                        ),
                        ("originless", endpoint.netloc, [], valid_cookie),
                        (
                            "duplicate-origin",
                            endpoint.netloc,
                            [origin, origin],
                            valid_cookie,
                        ),
                        ("missing-proof", endpoint.netloc, [origin], []),
                        (
                            "invalid-proof",
                            endpoint.netloc,
                            [origin],
                            [f"{cookie}=invalid"],
                        ),
                        (
                            "duplicate-proof",
                            endpoint.netloc,
                            [origin],
                            valid_cookie * 2,
                        ),
                    ):
                        with self.subTest(label=label):
                            deny(host, origins, cookies)
                    now = MAX_SECONDS
                    deny(endpoint.netloc, [origin], valid_cookie)
                    self.assertEqual(
                        post(
                            client, origin, "view", {"baseline": baseline}
                        ).status_code,
                        403,
                    )
                    connect.assert_not_called()

    def test_interrupted_write_restart_retry_and_consistent_backup(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch).resolve()
            database = root / "audit.db"
            commit = fixture_git(root / "repo")
            workflow = workflow_at(database, commit)
            with (
                running_server(workflow=workflow) as (origin, code),
                httpx.Client(base_url=origin, trust_env=False) as client,
            ):
                self.assertEqual(bootstrap(client, origin, code).status_code, 204)
                staged = stage(client, origin, commit)
                self.assertEqual(staged.status_code, 200, staged.text)
                view = staged.json()
                baseline = view["current"]
                report = {
                    "baseline": baseline,
                    "version": view["version"],
                    "source": "prior.xml",
                    "content": encoded(REPORT),
                }
                imported = post(client, origin, "report", report, "prior-report")
                self.assertEqual(imported.status_code, 200, imported.text)
                view = imported.json()
                (implementation,) = [
                    row["id"]
                    for row in view["artifacts"]
                    if row["kind"] == "fastapi-route"
                ]
                reviewed = post(
                    client,
                    origin,
                    "apply",
                    {
                        "baseline": baseline,
                        "version": view["version"],
                        "operation_name": "manual_trace",
                        "arguments": {
                            "target": "SG-R001-AC01",
                            "artifact_id": implementation,
                            "rationale": "Review the pinned export route.",
                        },
                    },
                    "prior-link",
                )
                self.assertEqual(reviewed.status_code, 200, reviewed.text)
                before_export = post(
                    client, origin, "export", {"baseline": baseline}
                ).json()["export"]
                before = state(database)
                pending = report | {
                    "version": reviewed.json()["version"],
                    "source": "pending.xml",
                    "content": encoded(REPORT.replace(b"test_field", b"test_retry")),
                }

            with (
                closing(sqlite3.connect(database)) as source,
                closing(sqlite3.connect(root / "backup.db")) as backup,
            ):
                self.assertEqual(
                    source.execute("PRAGMA journal_mode").fetchone(), ("wal",)
                )
                source.backup(backup)
                self.assertEqual(
                    backup.execute("PRAGMA integrity_check").fetchone(), ("ok",)
                )
            self.assertEqual(state(root / "backup.db"), before)
            body = root / "pending.json"
            body.write_bytes(json.dumps(pending).encode("utf-8"))
            crash = multiprocessing.get_context("spawn").Process(
                target=abort_pending_write, args=(database, commit, body)
            )
            crash.start()
            try:
                crash.join(20)
                self.assertEqual(crash.exitcode, CRASHED_AT_COMMIT)
            finally:
                if crash.is_alive():
                    crash.terminate()
                    crash.join(5)
                crash.close()
            self.assertEqual(state(database), before)

            with (
                running_server(workflow=workflow_at(database, commit)) as (
                    origin,
                    code,
                ),
                httpx.Client(base_url=origin, trust_env=False) as client,
            ):
                self.assertEqual(bootstrap(client, origin, code).status_code, 204)
                reopened = post(client, origin, "export", {"baseline": baseline})
                self.assertEqual(reopened.json()["export"], before_export)
                for _ in range(2):
                    retry = post(client, origin, "report", pending, "pending-report")
                    self.assertEqual(retry.status_code, 200, retry.text)
                    self.assertEqual(len(retry.json()["audit"]["reports"]), 2)
                self.assertEqual(
                    post(
                        client,
                        origin,
                        "report",
                        pending | {"source": "changed.xml"},
                        "pending-report",
                    ).status_code,
                    409,
                )
            after = state(database)
            self.assertEqual(len(after[2]), len(before[2]) + 1)
            self.assertEqual(len(after[1]), len(before[1]) + 1)
            for digest, artifact in after[1]:
                self.assertEqual(sha256(artifact).hexdigest(), digest)
            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(
                    connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0],
                    0,
                )
            self.assertEqual(state(root / "backup.db"), before)
            self.assertNotEqual(after, before)


@unittest.skipUnless(
    BROWSER and GIT and NODE, "approved browser, Git and Node required"
)
class ProtectedScopeBrowserTests(unittest.TestCase):
    def test_ui_reopen_and_export_for_all_pinned_scopes(self):
        from playwright.sync_api import expect, sync_playwright

        def restrict_to(origin, unexpected):
            def same_origin(route):
                if route.request.url.startswith(origin + "/"):
                    route.continue_()
                else:
                    unexpected.append(route.request.url)
                    route.abort()

            return same_origin

        with tempfile.TemporaryDirectory() as scratch, sync_playwright() as playwright:
            root = Path(scratch).resolve()
            repo = root / "repo"
            expected = json.loads(
                (REFERENCE / "SG-05I-G2-check-results.json").read_bytes()
            )
            fixtures, pins = _g2_repository(repo, expected)
            content = fixtures["MARKDOWN"]
            with playwright.chromium.launch(
                executable_path=BROWSER, args=["--disable-background-networking"]
            ) as browser:
                for label, scope in (
                    ("a", "supported"),
                    ("mixed", "partial"),
                    ("unsupported", "unsupported"),
                ):
                    with self.subTest(scope=scope):
                        commit = pins[label]["commit"]
                        profile = root / f"{label}.json"
                        profile.write_text(
                            json.dumps(
                                {
                                    "database": str(root / f"{label}.db"),
                                    "repository": str(repo),
                                    "git": GIT,
                                    "node": NODE,
                                    "commits": [commit],
                                }
                            ),
                            encoding="utf-8",
                        )
                        for reopen in (False, True):
                            with _process(profile) as (origin, code):
                                context = browser.new_context(service_workers="block")
                                unexpected = []
                                context.route("**/*", restrict_to(origin, unexpected))
                                page = context.new_page()
                                page.goto(origin)
                                page.get_by_label("Terminal code").fill(code)
                                page.get_by_role("button", name="Start session").click()
                                expect(
                                    page.get_by_text("Session active.", exact=True)
                                ).to_be_visible()
                                if not reopen:
                                    navigate(page, "Requirements")
                                    stage_browser(
                                        page, commit, content, "Stage baseline"
                                    )
                                    expect(
                                        page.get_by_text("Baseline staged.", exact=True)
                                    ).to_be_visible()
                                    self.assertEqual(unexpected, [])
                                    context.close()
                                    continue
                                navigate(page, "Traceability")
                                scope_panel = page.locator("section").filter(
                                    has=page.get_by_role(
                                        "heading", name="Static scope", exact=True
                                    )
                                )
                                expect(
                                    scope_panel.get_by_text(scope, exact=True)
                                ).to_be_visible()
                                expect(
                                    scope_panel.get_by_text("outside.go", exact=True)
                                ).to_have_count(0 if scope == "supported" else 1)
                                navigate(page, "History & export")
                                with page.expect_download() as ready:
                                    page.get_by_role(
                                        "button", name="Download audit JSON"
                                    ).click()
                                audit = json.loads(ready.value.path().read_bytes())
                                self.assertEqual(audit["baseline"]["commit"], commit)
                                self.assertEqual(
                                    audit["baseline"]["specification_digest"],
                                    expected["D06"]["fixture_sha256"]["markdown"],
                                )
                                self.assertEqual(audit["coverage"]["status"], scope)
                                notices = audit["coverage"]["notices"]
                                if scope == "supported":
                                    self.assertEqual(notices, [])
                                else:
                                    self.assertIn(
                                        "outside.go",
                                        {notice["path"] for notice in notices},
                                    )
                                self.assertEqual(unexpected, [])
                                context.close()


@unittest.skipUnless(
    BROWSER and (HOSTED / "index.html").is_file(),
    "build Hosted Demo and set the Chrome path",
)
class HostedExportTests(unittest.TestCase):
    def test_hosted_navigation_has_no_protected_requests_or_controls(self):
        from playwright.sync_api import expect, sync_playwright

        class StaticOnly(SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(HOSTED), **kwargs)

            def log_message(self, *_args):
                pass

        with (
            ThreadingHTTPServer(("127.0.0.1", 0), StaticOnly) as server,
            sync_playwright() as playwright,
        ):
            origin = f"http://127.0.0.1:{server.server_port}"
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                browser = playwright.chromium.launch(
                    executable_path=BROWSER, args=["--disable-background-networking"]
                )
                try:
                    context = browser.new_context(service_workers="block")
                    unexpected = []

                    def local_assets(route):
                        url = route.request.url
                        if url.startswith(origin + "/") and not urlsplit(
                            url
                        ).path.startswith("/api/"):
                            route.continue_()
                        else:
                            unexpected.append(url)
                            route.abort()

                    context.route("**/*", local_assets)
                    page = context.new_page()
                    errors = []
                    page.on("pageerror", lambda error: errors.append(error))
                    page.goto(origin)
                    expect(
                        page.get_by_role("heading", name="Codex development activity")
                    ).to_be_visible()
                    for name in ("Requirements", "History & export", "Capabilities"):
                        page.get_by_role("link", name=name, exact=True).click()
                        expect(
                            page.get_by_role("heading", name=name, exact=True, level=1)
                        ).to_be_visible()
                        expect(page.get_by_label("Terminal code")).to_have_count(0)
                        expect(
                            page.get_by_role("button", name="Download audit JSON")
                        ).to_have_count(0)
                        expect(page.locator("input[type=file]")).to_have_count(0)
                    self.assertEqual(unexpected, [])
                    self.assertEqual(errors, [])
                    context.close()
                finally:
                    browser.close()
            finally:
                server.shutdown()
                thread.join(5)
