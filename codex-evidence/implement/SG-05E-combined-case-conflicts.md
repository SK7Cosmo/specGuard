# Phase 04 | BUILD | SG-05E | Combined-Case Conflict Remediation

2026-11-29 in Asia/Calcutta. Execution `SG-05E-20261129-03` in observed session `01a22612-52de-7771-9fbc-c66d9eeb6f62`. The existing task maps to `P04` / `build`. Activity `remediation`, mode `default`, origin `contemporaneous`. GPT-6.2 Sol / Medium was developer-confirmed for the scoped generation and review-boundary change. Usage and timing measurements were unavailable. The clean branch, upstream tracking ref and native review head matched `bd721cba2260d9871a654c1c9231f25d242291d6`. [PR #4 combined-case finding](https://github.com/SK7Cosmo/specGuard/pull/4#discussion_r4730536833)

## Finding dispositions

- **Combined-case conflict confirmed.** The test-first reproduction showed three approvable empty records with incompatible outcomes for missing `(a, b)`, `(a, b, c)` and `(b, c)`. The old conflict key included the contributing rule references. Adjacent tests reproduced contradictory empty records for combined versus isolated cases and for two isolated cases. The compatible-outcome and distinct-input controls established which cases must survive. [Regression fixture](../../tests/test_adversarial_rules.py)
- **Earlier revision-identity finding already fixed in the reviewed head.** Its reproduction passed before this change and remains covered by the targeted suite. The GitHub thread is outdated and still marked unresolved. No additional identity code was needed. [Earlier finding](https://github.com/SK7Cosmo/specGuard/pull/4#discussion_r4730442367) · [Prior remediation](SG-05E-native-pr-remediation.md)

## Correction and scope

Before assigning draft IDs, generation compares field-setup claims by criterion revision and the emitted typed record. Field order and contributor sets do not affect setup equality. If outcomes disagree, every claim for that setup receives a `conflicting-rule` diagnostic and no approvable draft. Compatible claims keep their original contributors and identities. Distinct records and other valid samples from affected rules remain eligible for controlled review. No values or outcomes are inferred. The approved primitive contract excludes null, so an explicit null counterexample is rejected and never becomes an omitted field. Numeric domain and workflow and documented-failure checks retain their existing semantics. [Rule engine](../../specguard/adversarial_rules.py) · [Rule contract](../../docs/PRD.md#adversarial-case-proposal-rules)

SG-R025-AC01 is directly affected. SG-R027-AC01 and SG-R028-AC01 verify the approval exclusion and existing reference behavior at the component boundary. SG-R024-AC01 and SG-R026-AC01–AC02 remain regression controls. Tests cover overlapping and nested groups, same-group conflicts, compatible outcomes, genuinely different inputs, reordering, null rejection and preservation of inapplicable and contradictory-domain diagnostics. [Original acceptance cases](../../docs/TEST_PLAN.md)

## Verification

| Check | Result |
|---|---|
| `.venv/Scripts/python.exe -E -s -B -m unittest tests.test_adversarial_rules -v` | The new fixture reproduced three failing subtests before the production change. All 10 SG-05E tests passed after the fix. The original exact fixture tables and prior identity regression passed. |
| `.venv/Scripts/python.exe -E -s -B -m unittest discover -s tests -v` | 87 discovered, 86 passed and 1 skipped because the approved browser was unconfigured. This includes all 16 model-report tests and the authenticated route-denial and static non-execution controls. Escalation was permitted for disposable loopback listeners. |
| `.venv/Scripts/python.exe -E -s -B -m unittest discover -s codex-evidence/review -p sg05d_cases.py -q` | All 9 SG-05D review fixtures passed. |
| Scoped Ruff lint and format, Node syntax, offline Python lock, installed parser tree and `experiments/sg04r/validate_documents.py` | Passed. The validator retained 54 requirements, 68 criteria and 12 OPEN conditions. |
| `.venv/Scripts/python.exe -E -s -B -m scripts.generate_model_report` | Validated the new execution. Repeated generation produced byte-identical model report, metrics and public analytics. |
| `npm.cmd run build --prefix frontend` | Static export passed. Canonical, public and exported analytics matched at SHA-256 `0cec70cc96fa1ba58e54589998ac7a5bca6cdf4e8fca2c76a2edf0d9d78b38d3`. Inspection excluded private identifiers, case fixtures, the rule engine and API routes. |
| `git diff --check` | Passed. Prior SG-05E implementation and remediation evidence is preserved. |

**D02 and D12 remain OPEN.** The comparison covers generated field records within one criterion revision and one supplied batch. The in-memory component has no authority to reconcile separately generated batches or supersede prior persisted records. Durable approval and test-link persistence, independent oracle review and integrated acceptance remain outstanding. The change adds no runtime dependencies, filesystem or process-state requirements, or product activation. Local Engineering exercises the controlled fixtures. Hosted Demo remains a static analytics export with no case API or engine.
