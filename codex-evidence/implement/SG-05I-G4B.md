# Phase 04 | BUILD | SG-05I-G4B | Bounded Local Workflow Remediation

Implementation submitted for independent closure review. D01–D12 remain OPEN. P0 acceptance and SG-05J entry remain NOT READY. The [G4A review](../review/SG-05I-G4A.md) and [driver](../review/sg05i_g4a_checks.py) retain their original findings, expectations and authorship.

Work started on 2026-12-01 (Asia/Calcutta) on `feat/sg-05i-gate-closure` at `29cbc0f06f34c1aecff65a02cd6a4aa72e2aa39d` with G1–G4A changes present. The developer confirmed GPT-6.2 Sol / Medium for bounded remediation with existing independent reproductions. Observed session `01a230d4-b48e-7be2-ae92-26bffcc2f9f3`, execution `SG-05I-G4B-20261201-01`, `P04 / build / remediation / default / contemporaneous`. Duration, tokens and cost were unavailable. Windows asyncio and browser IPC used scoped synthetic test approval.

| Finding | Original reproduction before remediation | Fix and added regression |
|---|---|---|
| P1-01 | Active A reopened with 422 `invalid-operation` when only B's pending commit was missing. | Decode an unavailable pin as its recorded commit/tree identity and validate the selected pin only. Show availability on proposals and revisions. Refuse approval or direct access to the unavailable pin with a safe error. Added restart with corrupt candidate, denied approval, unchanged view, decline, corrupt active pin and exact restoration. |
| P1-02 | Direct A correctly reported altered/unresolved. Nested A reported intact/failed. | Preserve the original capture under `as_recorded`. Revalidate integrity and eligibility for the nested baseline. A missing pin withholds its live criterion results. A reimport cannot make a previously recorded missing or altered artifact eligible again. Added missing artifact, exact replay and new-key reimport, direct/nested agreement and unchanged captured verdict checks. |
| P1-03 | Crossed criterion replacements returned 200 and activated the inconsistent lineage. | Validate each criterion successor's parent against the requirement successor graph. A continuing parent acts as its own successor. Reject before publication. Added crossed and lawful replacements under continuing parents after restart, including unchanged active state on rejection. Existing lawful replacement, split and retirement tests remain. |

The [approved ADR](../../docs/adr/SG-05I-G4B-sqlite-artifacts.md) records the superseded separate-file proposal, compatible obligations, atomic publication, verification, caps, backup/recovery, retention and private-store safeguards. Crash and stale-backup recovery, filesystem and peak resource proof, external provider and runner proof, and joined P0 evidence remain outstanding.

## Verification

The three original named cases were run against the pre-fix checkout with `python -E -s -B codex-evidence/review/sg05i_g4a_checks.py -v` and the selected `IndependentChecks.test_...` names. All three reproduced as above. The [preserved driver](../review/sg05i_g4a_checks.py) was rerun without changing expectations. Implementation-session results alone do not close the findings.

| Check | Observed result |
|---|---|
| `python -E -s -B codex-evidence/review/sg05i_g4a_checks.py -v` with Chrome 158.0.8127.37 | **11/11 passed**, including the unchanged three original expectations and the real browser restart case. Byte checks confirmed the G4A driver and review were unchanged. |
| `python -E -s -B -m unittest discover -s tests -p test_local_workflow.py -q` | **8/8 passed**. The final run includes an unavailable historical pin with preserved capture, current verdict suppression, and a missing-artifact reimport followed by exact replay. |
| `python -E -s -B -m unittest discover -s tests -q` with both browser selectors | **203 passed, zero skipped**, including the protected browser workflow and process restart, prior Chromium controls, the G2 product replay and new G4B regressions. |
| Frontend and lint | `npm.cmd test --prefix frontend` 5/5. Strict installed TypeScript passed on the three workspace client/helper modules with ES2022, NodeNext, DOM and DOM.Iterable. Scoped Ruff passed. |
| Builds and packaging | All three static builds passed. Scanned 15 files per profile. Protected and session paths appear only in Local Engineering and the intercepted operation path only in Controlled. No scanned provider, runner, fixture audit or private tracking marker appeared. No deployment was performed. |
| Documentation and traceability | The SG-04R validator passed for 54 requirements, 68 criteria and traceability rows, 53 P0 criteria, five scenarios and 12 OPEN conditions. G2 traceability matched its preserved result. Normative inputs and lockfiles match the starting Git commit. `git diff --check` passed. |
| Model reports | The generator validated 59 executions and all 16 generator tests passed. Deterministic Markdown and JSON read-back passed. Canonical, public and all three exported copies are byte-identical at SHA-256 `87116eacbb7f039287229a2f3b381d519b01225abb9104b97b04465b2da6b4ca`. |

## Changed files

The remediation changes [pin decoding](../../specguard/local_workflow_records.py), [artifact publication](../../specguard/local_workflow.py), [history and lineage](../../specguard/local_audit.py), [Vault projection](../../specguard/evidence.py), [workspace UI](../../frontend/components/Workspace.jsx) and [focused protected regressions](../../tests/test_local_workflow.py). It adds this evidence and the storage ADR, updates the SG-04R and SG-05A decisions and architecture data model, and updates PLANS, EVIDENCE_INDEX, lifecycle registry, usage ledger, generated model report, canonical metrics and public analytics copy.
