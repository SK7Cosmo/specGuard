# Phase 06 | DEBUG & IMPROVE | SG-SUB-03B-R1 — Field-Rule Resubmission

December 13, 2026, Asia/Calcutta. Starting branch `codex/sg-sub-01-sample-audit` at `74633874546e1926bf3b0ade70bf85a727c9fd91`, with a clean working tree. Registry classification `P06 / debug_improve / remediation / unavailable / contemporaneous`. Session `01a26fac-7cfe-7800-8b7a-94326fceee8d`, execution `01a26ff1-0a19-71f1-9a6b-ffe0109aaeb0`. Codex Desktop reported `gpt-6.2-sol` at `medium` for the bounded change and protected workflow regression. [PR #26 P2](https://github.com/SK7Cosmo/specGuard/pull/26#discussion_r4904704689)

`specguard/local_audit.py` compares the parsed field definition against existing rules for the same criterion revision using the existing typed record serializer. An unchanged rule with expanded optional defaults retains its original identity and review metadata. The comparison distinguishes booleans from integers. Changed rules still reach the existing approved-case guard. Numeric deduplication and persisted record formats retain their existing behavior.

`tests/test_local_workflow.py` confirms an original field rule with omitted defaults and resubmits the expanded definition returned by the workflow. The regression reproduced a duplicate rule at the first resubmission on the starting commit. It checks rule, draft, version and approved-case identity across resubmission before and after case approval, and checks that modified submissions return `rules-reviewed`. Test inputs and transcripts use a disposable source archive and private synthetic Git and SQLite state under `build/sg-sub-03b-r1-7463387/`.

The new regression and the existing numeric-rule workflow both passed after the fix. The ledger validated and all 17 report-generator tests passed. Ruff lint and formatting and Git whitespace validation passed.

Evidence updates include this checkpoint, `EVIDENCE_INDEX.md`, `LIFECYCLE_REGISTRY.yaml`, an appended `MODEL_USAGE.csv` row, the generated model report and both metrics copies. The correction is carried on the existing PR with a fresh Codex request for its updated head.
