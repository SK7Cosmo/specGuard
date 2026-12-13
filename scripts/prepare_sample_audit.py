"""Prepare the bundled audit in a new operator-owned scratch directory."""

import argparse
import json
import os
import shutil
import subprocess
from dataclasses import asdict
from pathlib import Path

from specguard import sample_audit as sample


def prepare(root, git, node):
    root = root.resolve()
    root.mkdir(mode=0o700)
    repository = root / "sample.git"
    env = {
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ALLOW_PROTOCOL": "",
        "GIT_PROTOCOL_FROM_USER": "0",
        "GIT_AUTHOR_NAME": "SpecGuard synthetic fixture",
        "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_AUTHOR_DATE": "2026-12-13T00:00:00Z",
        "GIT_COMMITTER_NAME": "SpecGuard synthetic fixture",
        "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_DATE": "2026-12-13T00:00:00Z",
    }
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]

    def run(*args, data=None):
        return subprocess.run(
            [str(git), *args],
            cwd=root,
            env=env,
            input=data,
            capture_output=True,
            timeout=15,
            check=True,
        ).stdout.strip()

    run(
        "init",
        "--bare",
        "--quiet",
        "--template=",
        "--object-format=sha1",
        str(repository),
    )
    entries = []
    for name, source in sample.FILES.items():
        oid = run(
            "--git-dir",
            str(repository),
            "hash-object",
            "-w",
            "--stdin",
            data=source.encode(),
        )
        entries.append(b"100644 blob " + oid + b"\t" + name.encode() + b"\n")
    tree = run("--git-dir", str(repository), "mktree", data=b"".join(entries)).decode()
    commit = run(
        "--git-dir", str(repository), "commit-tree", tree, "-m", sample.TITLE
    ).decode()
    if commit != sample.COMMIT:
        raise ValueError(f"Prepared sample pin did not match: {commit}.")
    run("--git-dir", str(repository), "update-ref", "HEAD", commit)
    (root / "order-export.md").write_bytes(sample.SPECIFICATION.encode())
    (root / sample.REPORT_NAME).write_bytes(sample.REPORT.encode())
    profile = root / "profile.json"
    profile.write_text(
        json.dumps(
            {
                "database": str(root / "audit.db"),
                "repository": str(repository),
                "git": str(git),
                "node": str(node),
                "commits": [commit],
                "report_origins": {
                    sample.REPORT_DIGEST: asdict(sample.report_origin(commit))
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return profile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "directory", type=Path, help="new directory in a private local scratch location"
    )
    args = parser.parse_args()
    git, node = shutil.which("git"), shutil.which("node")
    if not git or not node:
        parser.error("Trusted Git and Node executables must be available on PATH.")
    try:
        profile = prepare(args.directory, Path(git).absolute(), Path(node).absolute())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Could not prepare the synthetic sample. {exc}\n")
    print(f'Open with: python -m specguard --synthetic-workflow "{profile}"')


if __name__ == "__main__":
    main()
