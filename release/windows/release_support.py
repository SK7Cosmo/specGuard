"""Provision pinned sample inputs and select a release-local audit profile."""

import argparse
import json
import os
import subprocess
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.prepare_sample_audit import prepare
from specguard import native_loan, sample_audit

ROOT = Path(__file__).resolve().parent
SAMPLES = ROOT / "samples"
LOAN_BUNDLE = "acddd9e4ecea7035ba3f35a8b30cf709dbd4018f8874483ec2691c180b89e891"
LOAN_SPEC = "b7466bc2f406e1ba82585b42de3f13146816f3f01532acaa57b4c66dbf0942ee"


def checked_digest(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"{path.name} does not match the approved SHA-256.")


def git_read(git, cwd, *args, allow_bundle=False):
    env = {
        "SystemRoot": os.environ["SystemRoot"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ALLOW_PROTOCOL": "file" if allow_bundle else "",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_TERMINAL_PROMPT": "0",
    }
    return subprocess.run(
        [str(git), *map(str, args)],
        cwd=cwd,
        env=env,
        check=True,
        timeout=30,
        stdout=subprocess.PIPE,
    ).stdout


def check_loan_pin(inputs, git):
    loan = inputs / "loan.git"
    identity = git_read(
        git, inputs, "--git-dir", loan, "rev-parse", "HEAD", "HEAD^{tree}"
    ).decode().splitlines()
    if identity != [native_loan.COMMIT, native_loan.TREE]:
        raise ValueError("The prepared Loan repository does not match its approved pin and tree.")


def prepare_inputs(state, git, node):
    bundle = SAMPLES / "loan-api.bundle"
    checked_digest(bundle, LOAN_BUNDLE)
    checked_digest(SAMPLES / "loan-api-specification.md", LOAN_SPEC)
    inputs = state / "inputs"
    if not inputs.exists():
        with TemporaryDirectory(prefix="sample-stage-", dir=state) as directory:
            stage = Path(directory) / "inputs"
            stage.mkdir()
            loan = stage / "loan.git"
            git_read(
                git, stage, "clone", "--quiet", "--bare", "--template=", "--",
                bundle, loan, allow_bundle=True,
            )
            check_loan_pin(stage, git)
            project = stage / "loan-lock"
            project.mkdir()
            for name in ("pyproject.toml", "uv.lock"):
                (project / name).write_bytes(
                    git_read(git, stage, "--git-dir", loan, "show", f"{native_loan.COMMIT}:{name}")
                )
            checked_digest(project / "uv.lock", native_loan.LOCK)
            order = stage / "order"
            profile = prepare(order, git, node)
            profile.unlink()  # Profiles are generated per workspace from final paths.
            stage.rename(inputs)
    check_loan_pin(inputs, git)
    lock_root = inputs / "loan-lock"
    checked_digest(lock_root / "uv.lock", native_loan.LOCK)
    pinned_project = git_read(git, inputs, "--git-dir", inputs / "loan.git",
                              "show", f"{native_loan.COMMIT}:pyproject.toml")
    if (lock_root / "pyproject.toml").read_bytes() != pinned_project:
        raise ValueError("The prepared Loan project differs from the approved pinned source.")
    check_order_pin(inputs, git)


def check_order_pin(inputs, git):
    order = inputs / "order"
    commit = git_read(git, inputs, "--git-dir", order / "sample.git",
                      "rev-parse", "HEAD").decode().strip()
    if commit != sample_audit.COMMIT:
        raise ValueError("The prepared Order repository does not match its approved pin.")


def open_workspace(state, git, node, sample, name):
    inputs = state / "inputs"
    if not inputs.is_dir():
        raise ValueError("Sample inputs are missing. Rerun Setup.ps1.")
    profile = {"git": str(git), "node": str(node)}
    if sample == "Loan":
        check_loan_pin(inputs, git)
        checked_digest(SAMPLES / "loan-api-specification.md", LOAN_SPEC)
        profile.update(
            repository=str(inputs / "loan.git"),
            commits=[native_loan.COMMIT],
            ai_preview=True,
            ai_scope={"source": "synthetic", "commit": native_loan.COMMIT,
                      "specification_sha256": LOAN_SPEC},
            native_loan={"site_packages": str(state / "loan-venv" / "Lib" / "site-packages")},
        )
    else:
        check_order_pin(inputs, git)
        profile.update(
            repository=str(inputs / "order" / "sample.git"),
            commits=[sample_audit.COMMIT],
            report_origins={sample_audit.REPORT_DIGEST: asdict(sample_audit.report_origin(sample_audit.COMMIT))},
        )
    workspace = state / "workspaces" / sample.lower() / name
    workspace.mkdir(parents=True, exist_ok=True)
    profile["database"] = str(workspace / "audit.db")
    path = workspace / "profile.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
    print(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "workspace"))
    parser.add_argument("state", type=Path)
    parser.add_argument("git", type=Path)
    parser.add_argument("node", type=Path)
    parser.add_argument("sample", nargs="?", choices=("Order", "Loan"))
    parser.add_argument("name", nargs="?")
    args = parser.parse_args()
    try:
        if args.operation == "prepare":
            prepare_inputs(args.state, args.git, args.node)
        else:
            import re
            if not args.sample or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", args.name or ""):
                parser.error("Supply an approved sample name and a workspace ID.")
            open_workspace(args.state, args.git, args.node, args.sample, args.name)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Release state error: {exc}\n")


if __name__ == "__main__":
    main()
