"""Operator entry point for disposable Local Engineering on loopback."""

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

from .app import EXPORT
from .evidence import ReportOrigin
from .git_snapshot import LocalGitRepository
from .github_insights import GitHubInsights
from .local import LocalAddress
from .local_workflow import LocalWorkflow
from .server import bind_listener, make_server


def load_synthetic_profile(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(64 * 1024 + 1)
    if len(raw) > 64 * 1024:
        raise ValueError("Local workflow configuration exceeds its bound")
    profile = json.loads(raw)
    if type(profile) is not dict or profile.keys() - {
        "database",
        "repository",
        "git",
        "node",
        "commits",
        "report_origins",
        "ai_preview",
        "ai_live",
        "ai_scope",
        "native_loan",
    }:
        raise ValueError("Invalid local workflow configuration")
    repository = LocalGitRepository(
        Path(profile["repository"]), Path(profile["git"]), 15
    )
    origins = {
        checksum: ReportOrigin(**record)
        for checksum, record in profile.get("report_origins", {}).items()
    }
    return LocalWorkflow(
        Path(profile["database"]),
        repository,
        profile["commits"],
        Path(profile["node"]),
        report_origins=origins,
        ai_preview=profile.get("ai_preview", False),
        ai_live=profile.get("ai_live", False),
        ai_scope=profile.get("ai_scope"),
        ai_environment=os.environ,
        native_loan=profile.get("native_loan"),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    profile = parser.add_mutually_exclusive_group(required=True)
    profile.add_argument(
        "--local-check",
        action="store_true",
        help="start the controlled session-only fixture",
    )
    profile.add_argument(
        "--synthetic-workflow",
        help="opt in using an operator-owned synthetic profile JSON",
    )
    parser.add_argument(
        "--port", type=int, default=0, help="loopback port (0 selects a free port)"
    )
    parser.add_argument(
        "--github-repository",
        metavar="OWNER/REPO",
        help="configure GitHub Insights in the synthetic workflow (live access disabled)",
    )
    args = parser.parse_args()
    if args.github_repository is not None and not args.synthetic_workflow:
        parser.error("--github-repository requires --synthetic-workflow")
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        parser.exit(2, "An interactive local terminal is required.\n")
    if not (EXPORT / "index.html").is_file() or not (EXPORT / "_next/static").is_dir():
        parser.exit(2, "Build the local frontend before starting.\n")
    try:
        github_insights = (
            GitHubInsights(
                "SK7Cosmo/SpecGuard"
                if args.github_repository is None
                else args.github_repository
            )
            if args.synthetic_workflow
            else None
        )
        workflow = (
            load_synthetic_profile(args.synthetic_workflow)
            if args.synthetic_workflow
            else None
        )
        with bind_listener(args.port) as listener:
            origin = LocalAddress(listener.getsockname()[1]).origin

            def display(code: str):
                print(f"Open {origin}/\nOne-time terminal code: {code}", flush=True)

            server = make_server(
                listener, display, workflow=workflow, github_insights=github_insights
            )
            server.run(sockets=[listener])
            return 0 if server.started else 1
    except (ValueError, KeyError, TypeError, AttributeError, OSError, sqlite3.Error):
        parser.exit(2, "Local listener or synthetic profile unavailable.\n")


if __name__ == "__main__":
    raise SystemExit(main())
