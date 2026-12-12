"""Measure the SG-P06-R02 synthetic workflows without modifying the product."""

import argparse
import hashlib
import json
import os
import platform
import sqlite3
import ssl
import subprocess
import sys
import tempfile
from contextlib import closing, contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version
from pathlib import Path
from threading import Thread
from time import perf_counter_ns, process_time_ns

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from test_local_workflow import GIT, NODE, REPORT, fixture_git, fixture_git_command
from test_local_workflow_browser import _process

from specguard.baseline import stage_baseline
from specguard.git_snapshot import LocalGitRepository, Snapshot
from specguard.specification import AcceptedSpec, SpecFormat, stage_specification
from specguard.static_analysis import StaticAnalysis, analyze_staged_snapshot

BASELINE = "92bc4b44fa7b791538c1041ba9872a756ef61dee"
CATALOG = "docs/REQUIREMENTS.yaml"
VIEWPORT = {"width": 1280, "height": 800}
REPETITIONS = 7
EXPECTED_RESULT = {
    "classname": "test_example",
    "name": "test_field",
    "outcome": "failed",
    "identity_withheld": False,
}
SANITIZED_REPORT = json.dumps(
    {"schema_version": 1, "results": [EXPECTED_RESULT]},
    sort_keys=True,
    separators=(",", ":"),
).encode("ascii")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def elapsed(start):
    return round((perf_counter_ns() - start) / 1_000_000, 3)


def tool_version(*command):
    return subprocess.check_output(command, text=True, timeout=15).strip()


def toolchain():
    packages = {
        name: version(name)
        for name in ("playwright", "fastapi", "httpx", "uvicorn", "PyYAML")
    }
    for name, directory in (
        ("next", "frontend"),
        ("react", "frontend"),
        ("typescript", "specguard/_static"),
        ("@babel/parser", "specguard/_static"),
    ):
        package = ROOT / directory / "node_modules" / name / "package.json"
        packages[name] = json.loads(package.read_bytes())["version"]
    return {
        "os": platform.platform(),
        "logical_processors_visible": os.cpu_count(),
        "python": platform.python_version(),
        "openssl": ssl.OPENSSL_VERSION,
        "sqlite": sqlite3.sqlite_version,
        "git": tool_version(GIT, "--version"),
        "node": tool_version(NODE, "--version"),
        "packages": packages,
        "lock_sha256": {
            path: digest((ROOT / path).read_bytes())
            for path in (
                "uv.lock",
                "frontend/package-lock.json",
                "specguard/_static/package-lock.json",
            )
        },
    }


def action(page, name):
    return page.get_by_role("button", name=name, exact=True)


def go(page, name):
    page.get_by_role("link", name=name, exact=True).click()


def workflow_response(operation):
    def matches(response):
        return response.url.endswith(f"/api/v1/workflow/{operation}")

    return matches


def stage_components(repo, commit, catalog, receipt):
    spec = stage_specification(catalog, SpecFormat.YAML)
    assert isinstance(spec, AcceptedSpec)
    tree = fixture_git_command(repo.root, "rev-parse", f"{commit}^{{tree}}").decode()
    previous = None
    for trial in range(REPETITIONS):
        start = perf_counter_ns()
        snapshot = repo.pin(commit)
        pin_ms = elapsed(start)
        assert isinstance(snapshot, Snapshot), snapshot
        assert snapshot.tree == tree
        baseline = stage_baseline("r02-synthetic", spec, snapshot)
        start = perf_counter_ns()
        analysis = analyze_staged_snapshot(baseline, node=Path(NODE))
        analysis_ms = elapsed(start)
        assert isinstance(analysis, StaticAnalysis), analysis
        assert analysis.coverage == "supported"
        assert previous is None or previous == analysis
        previous = analysis
        receipt["git_and_analysis"].append(
            {
                "trial": trial + 1,
                "git_pin_ms": pin_ms,
                "syntax_analysis_ms": analysis_ms,
            }
        )

    assert previous is not None
    receipt["fixture"].update(
        {
            "git_tree": snapshot.tree,
            "git_tracked_files": {
                path: location.byte_length
                for path, location in snapshot.locations.items()
            },
            "git_blob_bytes": sum(
                location.byte_length for location in snapshot.locations.values()
            ),
            "artifacts": len(previous.artifacts),
            "trace_candidates": len(previous.candidates),
            "findings": len(previous.findings),
            "scope_notices": len(previous.notices),
            "unmatched_references": len(previous.unmatched_references),
            "analysis_coverage": previous.coverage,
            "analyzer_version": previous.analyzer_version,
        }
    )


def open_local(context, origin, code, external, errors):
    def restrict(route):
        if route.request.url.startswith(origin + "/"):
            route.continue_()
        else:
            external.append("blocked")
            route.abort()

    context.route("**/*", restrict)
    page = context.new_page()
    page.on("pageerror", lambda _: errors.append("pageerror"))
    page.goto(origin)
    page.get_by_label("Terminal code").fill(code)
    action(page, "Start session").click()
    expect(page.get_by_text("Session active.", exact=True)).to_be_visible()
    return page


def select_catalog(page, commit, catalog):
    page.get_by_label("Pinned Git commit").select_option(commit)
    page.get_by_label("Specification format").select_option("yaml-v1")
    page.get_by_label("Specification file").set_input_files(
        {
            "name": "catalog.yaml",
            "mimeType": "application/yaml",
            "buffer": catalog,
        }
    )


def prepare_history(page, commit, catalog):
    go(page, "Evidence Vault")
    page.get_by_label("JUnit report").set_input_files(
        {
            "name": "fixture.xml",
            "mimeType": "text/xml",
            "buffer": REPORT,
        }
    )
    action(page, "Import report").click()
    expect(page.get_by_text("JUnit report imported.", exact=True)).to_be_visible()

    go(page, "Requirements")
    revised = catalog.replace(
        b"Import explicitly structured requirements",
        b"Import supported explicitly structured requirements",
        1,
    )
    assert revised != catalog
    select_catalog(page, commit, revised)
    action(page, "Propose revision").click()
    expect(page.get_by_text("Revision proposal submitted.", exact=True)).to_be_visible()
    approve = action(page, "Approve revision")
    form = approve.locator("xpath=ancestor::form")
    form.get_by_label("Change classification").select_option("semantic")
    form.get_by_label("Rationale").fill(
        "Synthetic revision to exercise a persisted historical selection."
    )
    approve.click()
    expect(page.get_by_text("Workspace updated.", exact=True)).to_be_visible()
    return digest(revised)


def local_samples(browser, scratch, repo, commit, catalog, receipt):
    expected_digest = digest(catalog)
    external, errors = [], []
    for trial in range(REPETITIONS):
        profile = scratch / f"profile-{trial}.json"
        profile.write_text(
            json.dumps(
                {
                    "database": str(scratch / f"audit-{trial}.db"),
                    "repository": str(repo),
                    "git": GIT,
                    "node": NODE,
                    "commits": [commit],
                }
            ),
            encoding="utf-8",
        )
        start = perf_counter_ns()
        with _process(profile) as (origin, code):
            startup_ms = elapsed(start)
            with closing(
                browser.new_context(viewport=VIEWPORT, service_workers="block")
            ) as context:
                page = open_local(context, origin, code, external, errors)
                go(page, "Requirements")
                select_catalog(page, commit, catalog)
                start = perf_counter_ns()
                with page.expect_response(workflow_response("stage")) as pending:
                    action(page, "Stage baseline").click()
                expect(page.get_by_text("Baseline staged.", exact=True)).to_be_visible()
                records = page.locator("summary[data-record-target]")
                expect(records).to_have_count(54)
                intake_ms = elapsed(start)
                result = pending.value
                assert result.ok, result.status
                view = result.json()
                assert (
                    view["audit"]["baseline"]["specification_digest"] == expected_digest
                )
                requirements = view["requirements"]
                assert len(requirements) == 54
                assert sum(len(item["criteria"]) for item in requirements) == 68
                receipt["intake"].append(
                    {
                        "trial": trial + 1,
                        "listener_start_ms": startup_ms,
                        "elapsed_ms": intake_ms,
                    }
                )
                if trial == REPETITIONS - 1:
                    current_digest = prepare_history(page, commit, catalog)

    export_reference = None
    historical_reference = None
    for restart in range(3):
        start = perf_counter_ns()
        with _process(profile) as (origin, code):
            receipt["reopen_listener_start_ms"].append(elapsed(start))
            with closing(
                browser.new_context(viewport=VIEWPORT, service_workers="block")
            ) as context:
                page = open_local(context, origin, code, external, errors)
                go(page, "History & export")
                current, _ = reopen(page, current_digest, current=True)
                assert current["baseline"]["specification_digest"] == current_digest
                for trial in range(4):
                    historical, latency = reopen(page, expected_digest)
                    verify_audit(historical, commit, expected_digest)
                    assert (
                        historical_reference is None
                        or historical == historical_reference
                    )
                    historical_reference = historical
                    receipt["evidence_reopen"].append(
                        {
                            "restart": restart + 1,
                            "trial": trial + 1,
                            "condition": "first-historical"
                            if trial == 0
                            else "repeat-historical",
                            "elapsed_ms": latency,
                        }
                    )
                    if trial != 3:
                        current, _ = reopen(page, current_digest, current=True)
                        assert (
                            current["baseline"]["specification_digest"]
                            == current_digest
                        )
                if restart == 0:
                    for trial in range(REPETITIONS):
                        start = perf_counter_ns()
                        with (
                            page.expect_response(
                                workflow_response("export")
                            ) as pending,
                            page.expect_download() as download,
                        ):
                            action(page, "Download audit JSON").click()
                        path = download.value.path()
                        total_ms = elapsed(start)
                        pending.value.finished()
                        response_ms = round(
                            pending.value.request.timing["responseEnd"], 3
                        )
                        assert pending.value.ok and response_ms >= 0
                        exported = path.read_bytes()
                        audit = json.loads(exported)
                        verify_audit(audit, commit, expected_digest)
                        assert audit == historical
                        assert export_reference is None or exported == export_reference
                        export_reference = exported
                        receipt["report_export"].append(
                            {
                                "trial": trial + 1,
                                "elapsed_ms": total_ms,
                                "browser_http_ms": response_ms,
                                "bytes": len(exported),
                            }
                        )
                else:
                    with page.expect_download() as download:
                        action(page, "Download audit JSON").click()
                    assert download.value.path().read_bytes() == export_reference
    receipt["fixture"]["export_sha256"] = digest(export_reference)
    receipt["local_external_requests"] = len(external)
    receipt["local_page_errors"] = len(errors)
    assert not external and not errors


def reopen(page, specification_digest, *, current=False):
    row = page.locator("article.record").filter(
        has=page.get_by_text(specification_digest, exact=True)
    )
    button = row.get_by_role("button", name="Reopen baseline", exact=True)
    start = perf_counter_ns()
    with page.expect_response(workflow_response("view")) as pending:
        button.click()
    expect(
        page.locator(".page-header .baseline").get_by_text(
            specification_digest,
            exact=True,
        )
    ).to_be_visible()
    expect(action(page, "Download audit JSON")).to_be_enabled()
    latency = elapsed(start)
    assert pending.value.ok, pending.value.status
    view = pending.value.json()
    audit = view["audit"]
    assert audit["baseline"]["specification_digest"] == specification_digest
    baseline = audit["baseline"]["id"]
    requested = pending.value.request.post_data_json["baseline"]
    if current:
        assert baseline == view["current"] and requested in (None, baseline)
    else:
        assert requested == baseline and baseline != view["current"]
    expect(
        page.locator(".page-header .baseline").get_by_text(
            audit["baseline"]["id"],
            exact=True,
        )
    ).to_be_visible()
    return audit, latency


def verify_audit(audit, commit, specification_digest):
    assert audit["baseline"]["commit"] == commit
    assert audit["baseline"]["specification_digest"] == specification_digest
    assert len(audit["criteria"]) == 68
    assert len(audit["reports"]) == 1
    report = audit["reports"][0]
    assert report["origin_status"] == "unproven"
    assert report["origin"] is None
    assert report["artifact_format"] == "sanitized-junit-results-v1"
    assert report["artifact_digest"] == digest(SANITIZED_REPORT)
    assert len(report["results"]) == 1
    assert all(
        report["results"][0][key] == value for key, value in EXPECTED_RESULT.items()
    )
    assert any(
        item["state"] == "approved" and item["classification"] == "semantic"
        for item in audit["revision_history"]
    )


@contextmanager
def hosted_server():
    export = ROOT / "frontend" / "out-hosted"

    class StaticOnly(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(export), **kwargs)

        def log_message(self, *_args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), StaticOnly) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join(5)


def hosted_samples(browser, receipt):
    export = ROOT / "frontend" / "out-hosted"
    files = {
        path.relative_to(export).as_posix(): path
        for path in sorted(export.rglob("*"))
        if path.is_file()
    }
    receipt["hosted_export"] = {
        "file_count": len(files),
        "disk_bytes": sum(path.stat().st_size for path in files.values()),
        "manifest_sha256": digest(
            json.dumps(
                {name: digest(path.read_bytes()) for name, path in files.items()},
                sort_keys=True,
            ).encode()
        ),
        "public_metrics_sha256": digest(
            files["analytics/model-metrics.json"].read_bytes()
        ),
    }
    with hosted_server() as origin:
        for trial in range(REPETITIONS):
            with closing(
                browser.new_context(viewport=VIEWPORT, service_workers="block")
            ) as context:
                requests, errors = [], []
                page = context.new_page()
                page.on("request", lambda req, sink=requests: sink.append(req.url))
                page.on("pageerror", lambda _, sink=errors: sink.append("pageerror"))
                for condition in ("fresh-context", "reused-context"):
                    if condition == "reused-context":
                        page.goto("about:blank")
                    requests.clear()
                    start = perf_counter_ns()
                    response = page.goto(origin, wait_until="load")
                    expect(
                        page.get_by_role("heading", name="Codex development activity")
                    ).to_be_visible()
                    usable_ms = elapsed(start)
                    assert response.ok
                    page.wait_for_function(
                        "performance.getEntriesByName('first-contentful-paint').length > 0"
                    )
                    timing = page.evaluate("""() => {
                        const [nav] = performance.getEntriesByType('navigation');
                        const resources = performance.getEntriesByType('resource');
                        const sum = (key) => [nav, ...resources].reduce((n, r) => n + r[key], 0);
                        return {
                            ttfb_ms: nav.responseStart,
                            dom_content_loaded_ms: nav.domContentLoadedEventEnd,
                            load_ms: nav.loadEventEnd,
                            first_paint_ms: performance.getEntriesByName('first-paint')[0]?.startTime ?? null,
                            first_contentful_paint_ms: performance.getEntriesByName('first-contentful-paint')[0].startTime,
                            subresources: resources.length,
                            transfer_bytes: sum('transferSize'),
                            encoded_body_bytes: sum('encodedBodySize'),
                            decoded_body_bytes: sum('decodedBodySize'),
                            zero_transfer_subresources: resources.filter(r => r.transferSize === 0).length,
                        };
                    }""")
                    assert requests and all(
                        url.startswith(origin) and not url.startswith(origin + "api/")
                        for url in requests
                    )
                    assert not errors
                    receipt["hosted"].append(
                        {
                            "trial": trial + 1,
                            "condition": condition,
                            "visible_ms": usable_ms,
                            "page_requests": len(requests),
                            **timing,
                        }
                    )


def controller_peak_bytes():
    if sys.platform != "win32":
        return None
    try:
        return int(
            tool_version(
                "powershell.exe",
                "-NoProfile",
                "-Command",
                f"(Get-Process -Id {os.getpid()}).PeakWorkingSet64",
            )
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def run(receipt):
    receipt["environment"] = toolchain()
    catalog = (ROOT / CATALOG).read_bytes()
    assert (
        digest(catalog)
        == "9d399e0068278a02404707a3de040cc9f18d73479f3421ea7e52544efc21a877"
    )
    receipt["fixture"] = {
        "catalog_sha256": digest(catalog),
        "catalog_bytes": len(catalog),
        "requirements": 54,
        "criteria": 68,
        "report_bytes": len(REPORT),
        "report_sha256": digest(REPORT),
        "sanitized_report_bytes": len(SANITIZED_REPORT),
        "sanitized_report_sha256": digest(SANITIZED_REPORT),
        "languages": ["Python", "JavaScript/JSX"],
    }
    cpu_start, start = process_time_ns(), perf_counter_ns()
    with tempfile.TemporaryDirectory() as directory, sync_playwright() as pw:
        scratch = Path(directory).resolve()
        repo = scratch / "repo"
        commit = fixture_git(repo)
        receipt["fixture"]["git_commit"] = commit
        stage_components(
            LocalGitRepository(repo, Path(GIT), 15), commit, catalog, receipt
        )
        launch = perf_counter_ns()
        with closing(
            pw.chromium.launch(
                executable_path=os.environ["SPECGUARD_WORKSPACE_BROWSER"],
                args=[
                    "--disable-background-networking",
                    "--no-proxy-server",
                    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                ],
            )
        ) as browser:
            receipt["browser_launch_ms"] = elapsed(launch)
            receipt["environment"]["chromium"] = browser.version
            assert browser.version == os.environ["SPECGUARD_TEST_BROWSER_VERSION"]
            local_samples(browser, scratch, repo, commit, catalog, receipt)
            hosted_samples(browser, receipt)
    receipt["controller_resources"] = {
        "elapsed_ms": elapsed(start),
        "cpu_ms": round((process_time_ns() - cpu_start) / 1_000_000, 3),
        "peak_working_set_bytes": controller_peak_bytes(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    receipt = {
        "schema_version": 1,
        "benchmark_baseline": BASELINE,
        "git_and_analysis": [],
        "intake": [],
        "reopen_listener_start_ms": [],
        "evidence_reopen": [],
        "report_export": [],
        "hosted": [],
        "outcome": "incomplete",
    }
    with options.output.open("x", encoding="utf-8", newline="\n") as output:
        try:
            run(receipt)
            receipt["outcome"] = "complete"
        finally:
            output.write(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
