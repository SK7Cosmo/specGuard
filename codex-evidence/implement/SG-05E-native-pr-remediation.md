# Phase 04 | BUILD | SG-05E | Native PR Remediation

2026-11-29 in Asia/Calcutta. Execution `SG-05E-20261129-02` in observed session `01a22612-52de-7771-9fbc-c66d9eeb6f62`. The registered task maps to `P04` / `build`. Activity `remediation`, mode `default`, origin `contemporaneous`. The developer confirmed GPT-6.2 Sol / Medium for the scoped identity correction. Usage and timing measurements were unavailable. The clean branch, upstream tracking ref and native review head matched `a33195678a4008b4d199af4ab91d309ed94888c3`. [PR #4 P2 review](https://github.com/SK7Cosmo/specGuard/pull/4#discussion_r4730442367)

## Reproduction and correction

On the PR head the new fixture failed five subtests before the production change. Two edits from one draft retained its object ID and both used revision 2. Their approvals used the same object ID and revision 3, yielding identical links for different outcomes. An edit and a direct approval of the same draft also collided, and an identical second edit on both branches still shared a reference. Code inspection found the same counter-only allocation for separate approval decisions on a single draft.

Edited and approved object IDs now derive from a versioned digest of the operation, predecessor's full scoped reference, expected outcome, reviewer and rationale. The reference retains the audit and baseline, and its counter advances one step. The immutable predecessor still records lineage. Identical inputs replay to equal records and associations without durable state. Different reviewed decisions get distinct references, so the existing test association resolves to its specific approval without duplicating the outcome. The global revision schema and generated draft IDs are preserved. [Revision identity contract](../../docs/architecture/SG-04A-data-model.md) · [Operation identity contract](../../docs/architecture/SG-04A-system-architecture.md#persistence-and-idempotency-contract) · [Rule engine](../../specguard/adversarial_rules.py) · [Regression fixture](../../tests/test_adversarial_rules.py)

SG-R027-AC01 covers reviewed outcomes, attribution, sequential lineage and distinct draft and approved state. SG-R028-AC01 covers two distinguishable approval-to-test links, deterministic replay and the existing draft, unknown and non-test rejections. The original acceptance criteria still require an integrated manual review and durable browsable test associations. [Original test plan](../../docs/TEST_PLAN.md)

## Verification

| Check | Result |
|---|---|
| `.venv/Scripts/python.exe -E -s -B -m unittest tests.test_adversarial_rules -v` | 9 passed after the fix, including the five reproduced collision cases. |
| `.venv/Scripts/python.exe -E -s -B -m unittest discover -s tests -v` | 86 discovered, 85 passed, 1 skipped because the approved browser was unconfigured. The 16 report-generator tests, authenticated route denials and static non-execution controls passed. Escalation was permitted for disposable loopback listeners. |
| `.venv/Scripts/python.exe -E -s -B -m unittest discover -s codex-evidence/review -p sg05d_cases.py -q` | 9 passed. |
| Scoped Ruff lint and format, Node syntax, offline Python lock and installed parser tree checks | Passed. |
| `.venv/Scripts/python.exe -E -s -B experiments/sg04r/validate_documents.py` | Passed. The validator retained 54 requirements, 68 criteria and all 12 OPEN conditions. |
| `.venv/Scripts/python.exe -E -s -B -m scripts.generate_model_report` | Validated the new execution. Repeated generation produced identical report, metrics and sanitized frontend analytics files. |
| `npm.cmd run build --prefix frontend` | Next.js static export passed. The canonical, public and packaged analytics matched at SHA-256 `52496b1b6a41a0ae5606561e698e474153308b747b5df03307eafaa5fc230417`. Inspection excluded private identifiers and review fixture text and confirmed that the export has no case API or engine. |
| `git diff --check` | Passed. The original SG-05E implementation record remains intact. |

**D02 and D12 remain OPEN.** The remediation is confined to in-memory Local Engineering records and adds no runtime dependency, process-state requirement, storage or API path. The static Hosted Demo contains sanitized development analytics. Durable operation-key conflict enforcement, approval and link persistence, independent oracle review and integrated acceptance remain outstanding. The existing local authority, non-execution and capability-denial controls still apply. [Original SG-05E evidence](SG-05E.md)
