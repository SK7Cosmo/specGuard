# Phase 04 | BUILD | SG-05D | Native PR review remediation

Execution `SG-05D-20261129-04` ran on 2026-11-29 Asia/Calcutta in the existing session `01a22504-5f5e-79a0-a371-7dcc8d55e273`. The lifecycle is `P04/build`, activity `remediation`, mode `default`, origin `contemporaneous`. The developer confirmed GPT-6.2 Sol / High. The work changes the link eligibility rule shared by the Python and TypeScript inventories. Starting worktree was clean on `feat/sg-05d-static-traceability` at `cc348a4e8f7a6ea9a439ff11abc6bdf0d3bb9e04`. The GitHub PR head and native review thread head matched that commit. The review connector identifies the author as `chatgpt-codex-connector`. Its underlying model and reasoning effort are unavailable. [PR #3](https://github.com/SK7Cosmo/SpecGuard/pull/3) · [Native P2 finding](https://github.com/SK7Cosmo/SpecGuard/pull/3#discussion_r4729886575).

## Confirmed finding

The pinned fixture placed `SG-R008` in the docstring of `ApiChecks(TestCase)` in `checks.py`. Confirming that exact-ID association incorrectly removed SG-R008 from the implementation gaps. The F06 detector indexed named methods as `python-test`, while the class kept its `python-class` declaration kind and the file kept its `source-file` kind. The gap calculation tested only the artifact kind or a filename-based test-file classification. A manual link to the same kind of test class also closed a gap, including a class with no named methods. The primary affected case is SG-R012-AC01. Related component controls cover artifact recognition and exact-ID ownership in SG-R008-AC01 and SG-R009-AC01 and attributed confirmation under SG-R011-AC01. The manual fixture exercises the in-memory part of SG-R010-AC01. [Original acceptance cases](../../docs/TEST_PLAN.md) · [F06 remediation](SG-05D-remediation.md).

The adjacent TypeScript fixture confirmed a second instance of the same defect. A React component declared entirely inside a recognized `vitest` test in `screen.tsx` owned the token in its JSX. The old gap calculation accepted a confirmed link to that nested component as implementation. A separate production component in the same file provided the positive control.

## Fix

The Python worker reports the spans of test classes already recognized by F06. The analyzer records test provenance on the existing in-memory artifacts and propagates it to declarations wholly enclosed by a recognized test. It retains the artifact kind, exact signal owner and pinned source span. Gap calculation excludes artifacts with test provenance for both exact-ID and manual confirmations. Production declarations in mixed files retain implementation eligibility. Filename-based test-file classification still applies to its existing paths. This adds no artifact kind or persisted/export schema. Analyzer version `sg-05d-v3` reflects the classification change. [Python worker](../../specguard/_static/python_worker.py) · [Analyzer](../../specguard/static_analysis.py) · [Interface](../../docs/architecture/SG-05D-static-analysis.md).

## Verification

The three new tests initially failed at five assertions on the verified PR head. Three assertions covered direct and aliased Python class references, one covered a manual class link, and one covered TypeScript child ownership. After the fix all three passed. The oracles also cover named methods, conventional test files, an exact criterion reference, a confirmed production link in each mixed file, reviewer attribution, matching pinned bytes and deterministic reanalysis. [Regression fixtures](../../tests/test_static_analysis.py).

| Check | Result |
|---|---|
| `python -E -s -B -m unittest tests.test_static_analysis -v` | 21 passed, including the three new and four prior adjacent tests. |
| `python -E -s -B -m unittest discover -s codex-evidence/review -p sg05d_cases.py -v` | All nine original review cases passed with their existing assertions. |
| `python -E -s -B -m unittest discover -s tests -v` with loopback permitted | 77 discovered, 76 passed and 1 skipped. The non-execution and authenticated analysis-route denial controls passed. The pinned browser scenario requires Chrome 157.0.8103.79. The host has 158.0.8127.37. |
| Ruff lint and format, `node --check specguard/_static/typescript_worker.cjs`, `uv --no-cache --offline lock --check --no-python-downloads --python .venv/Scripts/python.exe`, and `npm.cmd ls --prefix specguard/_static --all` | Passed. The lock still uses TypeScript 5.9.3 and Babel parser 7.29.15. |
| `npm.cmd ci --prefix specguard/_static --ignore-scripts --offline --no-audit --no-fund` | Passed. The isolated parser tree reinstalled from the existing lock with scripts disabled. |
| `python -m unittest tests.test_generate_model_report -q`, `python -m scripts.generate_model_report`, `python experiments/sg04r/validate_documents.py`, and `git diff --check` | Passed. All 16 ledger tests passed. The validator retained 54 requirements, 68 criteria and all 12 open conditions. Repeated generation matched byte for byte, preserving the original ledger entries. Git emitted configured line-ending notices. |
| `npm.cmd run build --prefix frontend` | Passed. The Next.js 16.4.6 static export packaged the same sanitized analytics bytes as the canonical and public files, with SHA-256 `0ddaf7878f256fa17b07825a5ff34f05cfcc6f8b7bf90c9efc8604128d2e568b`. Inspection found no analyzer workers, analysis API directory or private ledger in the export. |

## Scope and status

SG-05D remains partial for integrated acceptance. **D02, D06, D07 and D12 remain OPEN.** Static analysis and its denial controls remain in the controlled Local Engineering profile. Hosted interaction, full POSIX verification, formal independent oracle approval and downstream persistence, reopen, export and verdict checks remain outstanding. File-level references outside recognized test declarations retain the existing file-level ownership rules. Runtime test discovery remains beyond the approved syntax detectors. The prior implementation, Astra review and remediation evidence and execution entries remain in place.

**Recommendation: READY FOR PR UPDATE.**
