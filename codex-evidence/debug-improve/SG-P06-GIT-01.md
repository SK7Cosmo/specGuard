# Phase 06 | DEBUG & IMPROVE | SG-P06-GIT-01-20261218-01 | Windows Snapshot Timeout Regression

- Task `SG-P06-GIT-01`, execution `SG-P06-GIT-01-20261218-01`, P06 / `debug_improve` / `remediation`. Desktop session `01a287ba-a598-7cb2-bf8f-bc94ddae3ed3`, December 18, 2026, Asia/Calcutta. Starting `main` commit `dec251229f67762f8e2a67e36b5a2db72492e80c`, clean worktree.
- Owner confirmed GPT-6.2 Sol, medium reasoning. This effort fits bounded diagnosis, deterministic reproduction and remediation. Model usage belongs to Codex development. Duration, tokens and resource usage are unavailable.
- Windows, Python 3.12.7 (matching the CI Python pin), Git 2.53.0.windows.2, existing `.venv`, network-restricted execution and disposable offline synthetic repositories. No external repository, dependency, workflow or activation change.

## Root cause and correction

Python 3.12.7 on this Windows host reports `GetTickCount64()` for `time.monotonic()`, with 0.015625-second resolution. At the observed 31072.453-second clock reading, adding the test's `1e-12` timeout rounded back to the same float and the original test passed. At a simulated 1000-second tick the addition instead yields a positive delta of `1.0231815394945443e-12`. The worker join can time out before the clock advances. `_git` then killed the outstanding process during cleanup and the worker classified the resulting child exit as `repository_metadata`. The subsequent deadline check still saw positive time.

The original test reproduced the exact reported assertion failure locally when the monotonic clock was patched to the simulated tick and the real Windows Git subprocesses were used. A deterministic regression in `tests/test_git_snapshot.py` keeps `git hash-object --stdin` blocked until cleanup while that tick remains constant. It failed before the fix with `repository_metadata` and passed afterward. The original assertion is intact.

`specguard/git_snapshot.py` now checks `worker.is_alive()` immediately after the timed join and raises `snapshot_timeout` when the worker is still running. The existing `finally` still kills and joins the child and worker. Successful completed workers, elapsed-deadline checks, invalid timeout and revision checks, and genuine repository metadata rejections follow their existing paths. No timeout budget, repository guard or bound changed.

## Verification

Run from the repository root with the existing virtual environment.

```powershell
.venv/Scripts/python.exe -B -m unittest tests.test_git_snapshot.SnapshotTests.test_git_worker_timeout_before_monotonic_clock_advances tests.test_git_snapshot.SnapshotTests.test_tree_entry_bounds_timeout_and_sha256_repositories -v
$env:PYTHONPATH = 'tests'
.venv/Scripts/python.exe -B -m unittest test_git_snapshot test_specification test_static_analysis test_local_workflow test_local_workflow_reference -q
.venv/Scripts/ruff.exe check specguard/git_snapshot.py tests/test_git_snapshot.py
.venv/Scripts/python.exe -B -m unittest tests.test_generate_model_report -v
.venv/Scripts/python.exe -B -m scripts.generate_model_report
git diff --check
```

The original regression and deterministic test passed together (2 tests). The original failure also passed under the same simulated monotonic tick used for the red reproduction. Ruff passed for the two changed Python files. The report-generator suite passed (17 tests).

The initial broader invocation used package-qualified test module names and ran 56 cases with two import errors because the workflow reference suite uses top-level test imports. All other cases passed, including all snapshot checks. The corrected command above uses the test directory on `PYTHONPATH`, consistent with the repository's discovery layout. All 60 cases passed in 124.685 seconds, including metadata validation, SHA-256 snapshots, static analysis, protected workflow and historical reference checks.

Ledger validation and report generation passed. Both generated metrics copies match byte-for-byte, the report-generator suite passed again, and `git diff --check` passed. Evidence changes comprise this record, `EVIDENCE_INDEX.md`, `models/LIFECYCLE_REGISTRY.yaml`, `models/MODEL_USAGE.csv`, `models/MODEL_REPORT.md`, `models/MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json`.

For the simulated replay of the original assertion:

```powershell
@'
import unittest
from unittest.mock import patch
from tests.test_git_snapshot import SnapshotTests
with patch('specguard.git_snapshot.time.monotonic', return_value=1000.0):
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([
        SnapshotTests('test_tree_entry_bounds_timeout_and_sha256_repositories')
    ]))
raise SystemExit(not result.wasSuccessful())
'@ | .venv/Scripts/python.exe -B -
```

The runtime change is confined to the local Git snapshot worker. Hosted Demo does not use that worker; hosted build, served behavior and the remote Actions run remain unverified in this task. No commit, push, PR, deployment or paid infrastructure operation was performed. The candidate is for bounded PR review subject to the normal CI checks.
