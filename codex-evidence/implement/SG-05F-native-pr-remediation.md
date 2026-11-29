# Phase 04 | BUILD | SG-05F | Native PR Remediation

2026-11-29 in Asia/Calcutta. Execution `SG-05F-20261129-02` in the existing observed session `01a22658-da17-7f71-8616-571a79cbd803`. Registry phase `P04`, lifecycle `build`, activity `remediation`, mode `default`, origin `contemporaneous`. Developer-confirmed GPT-6.2 Sol / Medium fits the scoped aggregation correction. The clean branch, local tracking ref and native review head matched `b22ba35d848e9c2c7660e4f04559e9a864483a2c`. Usage measurements were unavailable. [Native PR #5 P2 finding](https://github.com/SK7Cosmo/specGuard/pull/5#discussion_r4730645665)

## Finding and correction

Two passing imports mapped to the same approved case reproduced the finding. The first import had contradictory relevant and irrelevant reviews of its exact assertion. The second had an admissible passing review. The criterion was unresolved while the approved case showed passing evidence. The same case aggregation surfaced an admissible failure when the independent import failed and a generic inadmissible status when the conflict was the only evidence. Seven assertions failed before the production change.

`_view` already revalidates freshness and integrity, identifies contradictions within a criterion and exact report/result/test/assertion/case group, and passes the scoped exclusion reasons into both projections. `_case_status` now checks that existing conflict reason before returning a single pass or fail and uses the existing `conflicting-evidence` case status. Reopen and export retain the case review references and their attributed assessments, including exclusion reason and rationale. The criterion engine, requirement rollup and capture/export path were inspected for equivalent conflict loss. No separate defect was confirmed. [Verification policy](../../docs/VERIFICATION_POLICY.md) · [Implementation](../../specguard/evidence.py)

## Original acceptance cases

SG-R029-AC01–AC02 cover mapped case evidence and the distinction between relevant failure and unsupported proof. SG-R018-AC01–AC02 and SG-R019-AC01 cover the controlled reopen and JSON projection, including conflict status, rationale and provenance. SG-R017-AC01 covers the altered-artifact control. Tests specify the expected status for conflicts alongside pass, fail or no independent result and for consistent passing and failing reviews. They exercise sibling cases, unrelated criteria, stale case-to-test associations, altered artifacts, reversed inputs, byte-identical JSON, and unchanged criterion-level conflict behavior. [Original test plan](../../docs/TEST_PLAN.md) · [Regression fixtures](../../tests/test_evidence_vault.py) · [Original SG-05F evidence](SG-05F.md)

## Verification

Run Python commands from the repository root with `.venv/Scripts/python.exe -E -s -B`.

| Check | Result |
|---|---|
| `-m unittest discover -s tests -p test_evidence_vault.py -v` | Seven failures on the reviewed code. All 16 Vault tests passed after the correction. The final test-only lint cleanup was checked in the targeted suite. |
| `-m unittest discover -s tests -q` | 104 collected, 103 passed and one skipped because the approved browser was unconfigured. Disposable loopback escalation was permitted. The suite includes authenticated report, criterion, export and reopen route denials and SG-05C through SG-05F regressions. |
| `-m unittest discover -s codex-evidence/review -p sg05d_cases.py -q` | All nine original SG-05D review fixtures passed. |
| `-m scripts.generate_model_report` and `-m unittest discover -s tests -p test_generate_model_report.py -q` | The ledger validated, repeated generation was byte-identical, and all 16 report-generator tests passed. |
| Scoped Ruff lint and format, `uv --no-cache lock --check --offline --python .venv/Scripts/python.exe`, `experiments/sg04r/validate_documents.py` and `git diff --check` | Passed. The document check retained 54 requirements, 68 criteria and all 12 open conditions. |
| `npm.cmd run build --prefix frontend` and static output inspection | Passed. The exported analytics matched the canonical SHA-256 `a516d4fb32e2ec031177d47c23e84fc17d5c8e3a2bf051625677ac3836b1c46a`. The inspected output contained no API directory or tested private execution and Vault markers. |

**D04, D05, D06, D11 and D12 remain OPEN.** The change applies to the synthetic in-process projection. Durable reopen, browser observations, independent gate approval and integrated product acceptance remain outstanding. No protected routes, persistence, runner or provider operations were enabled.
