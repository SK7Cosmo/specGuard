"""Materialize the reviewed G8 handoff inputs for the historical tests."""

import os
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path
from zipfile import ZipFile

HANDOFF_COMMIT = "181bd179cdd72482e7dcc4d86fe384b683d2a607"


@contextmanager
def frozen_g8_checkout():
    # A disposable source copy can point to its read-only Git history source.
    repository = Path(
        os.environ.get("SPECGUARD_HISTORY_REPO", Path(__file__).resolve().parents[1])
    ).resolve()
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        archive = root / "handoff.zip"
        result = subprocess.run(
            [
                "git",
                "-C",
                str(repository),
                "archive",
                "--format=zip",
                f"--output={archive}",
                HANDOFF_COMMIT,
            ],
            capture_output=True,
            timeout=30,
            check=False,
        )
        if result.returncode:
            raise RuntimeError(
                f"Cannot archive the G8 handoff at {HANDOFF_COMMIT}. "
                "Use a checkout containing that commit or set SPECGUARD_HISTORY_REPO "
                f"to its Git repository. Git reported: {result.stderr.decode(errors='replace')}"
            )
        checkout = root / "checkout"
        with ZipFile(archive) as snapshot:
            snapshot.extractall(checkout)
        yield checkout
