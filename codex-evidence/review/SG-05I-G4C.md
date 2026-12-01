# Phase 04 | BUILD | SG-05I-G4C | Independent Remediation Closure Review

**P1-01, P1-02 and P1-03 are CLOSED. The opt-in Local Engineering component is READY for a separately authorized PR.** The SQLite layout is accepted for the synthetic profile. SG-05I product implementation remains **PARTIAL**. All D01–D12 remain formally **OPEN**. SG-05J entry and P0 acceptance are **NOT READY**.

## Scope and preserved oracles

Reviewed the approved requirements, test plan, verification policy and mandatory register against the G4A findings, G4B evidence, selected ADR and actual production changes. Inspected the tracked diff from the merge baseline plus the current untracked Local Engineering adapter, record codec and data store. Followed each runtime path from protected ingress through state restore and publication or a current and historical projection. [Approved catalog](../../docs/REQUIREMENTS.yaml) · [Original tests](../../docs/TEST_PLAN.md) · [Verification policy](../../docs/VERIFICATION_POLICY.md) · [Mandatory register](../../docs/adr/SG-03D-m3-mandatory-conditions.md) · [G4A review](SG-05I-G4A.md) · [G4B BUILD evidence](../implement/SG-05I-G4B.md)

The original G4A driver SHA-256 is `3243ed618d566121593487565fb0934bff8ed06ef99de223addb4f4439236439`. The G4A review SHA-256 is `200888c6c553946027d3c3ab5c67c69835127bb37f7dc73dc1acba2406dde16e`. Both match the preservation record from G4B and G4C preflight. The original driver, its expectations and the G4A review were retained byte-for-byte. New process/browser controls live in a separate file. [G4A driver](sg05i_g4a_checks.py) · [G4C controls](sg05i_g4c_checks.py)

## Original findings

### P1-01 · Pin availability · CLOSED

The preserved missing-pending-pin and corrupt-active-blob checks passed. The new control used independent child service processes and an unchanged trusted acquisition manifest covering both pins. After moving only B's loose commit object out of the scratch Git store, A still exported the original failed criterion and the pending B proposal was explicitly unavailable. B approval returned HTTP 422 `snapshot-unavailable`. Audit, artifact and operation rows were unchanged. Restoring the exact object allowed that still-pending proposal to be approved with the same operation key.

After B became active, moving its commit object out caused both default and explicitly selected B view/export to return 422 without audit data. Explicit selection of intact historical A stayed readable. The returned current pointer remained B and the selected baseline remained A. Restoring the same B object recovered the exact commit and specification digest without changing durable rows. The full regression also exercised a corrupt candidate, refusal, decline and later active recovery. The codec preserves unavailable references by commit and tree, and selection/approval validate the actual pin. [Record codec](../../specguard/local_workflow_records.py#L99) · [Approval](../../specguard/local_audit.py#L256) · [Process control](sg05i_g4c_checks.py#L191)

### P1-02 · Historical integrity · CLOSED

The original altered-byte case passed. A direct reopen and B's nested live assessment both excluded the damaged artifact. The extended control captured A while its admitted assertion was failed and intact, deleted its sanitized artifact row, then reopened through a new service process. A's live criterion became unresolved, its reason included `missing-artifact`, and it had zero supporting evidence IDs.

A separately attested B upload used different raw XML with the same sanitized digest. The B origin matched, but neither the new-key import nor its exact replay restored the missing row or its eligibility. The persisted capture in `as_recorded` stayed equal to the pristine capture. A later restart without A's Git commit retained the capture, labeled the evaluation `snapshot-unavailable` and withheld live criteria. The database was unchanged by the read.

Chrome showed **captured as failed** and **current evaluation for this baseline: unresolved** in the same capture. Its requested JSON download preserved the old intact observation inside `as_recorded` and reported missing integrity and an unresolved verdict outside that capture. The request monitor observed no unexpected external request. The current projection and durable evidence read are separate from the original captured record. [Capture](../../specguard/evidence.py#L706) · [Projection](../../specguard/local_audit.py#L432) · [Artifact persistence](../../specguard/local_workflow.py#L263) · [History UI](../../frontend/components/Workspace.jsx#L435) · [Browser and reimport control](sg05i_g4c_checks.py#L332)

### P1-03 · Criterion lineage · CLOSED

The exact crossed replacement in G4A returned rejection and the reviewed G4B regressions exercised continuing-parent replacement, valid split, retirement and retired-ID refusal. A new cross-split control mixed a split parent with a continuing parent. Crossing their criterion successors returned HTTP 422 `criterion-lineage` after a distinct process restart. The proposal stayed pending; audit, artifact and operation rows and the prior baseline, verdict, reports and assessments were unchanged. The corrected mapping successfully activated using the same request key, and the original evidence remained available on its original baseline. The implementation enforces the criterion-parent relation before publication. [Lineage validation](../../specguard/local_audit.py#L51) · [Cross-split control](sg05i_g4c_checks.py#L274)

No new material finding was established within the controlled review scope.

## SQLite artifact storage ADR

**Accepted for the opt-in synthetic Local Engineering profile.** The ADR explicitly supersedes the separate-file staging and rename layout. SQLite publishes digest-addressed sanitized report bytes, the graph and the retry binding in one durable transaction. Candidate bytes are verified before insert. Read and export recalculate actual durable artifact integrity. The preserved injected pre-commit failure rolled back graph, artifact and retry rows, and the subsequent retry succeeded. The tamper and missing-artifact controls verified live exclusion. The decision preserves the approved intake, provenance, exact accepted specification, artifact integrity, export, reopen and safe retry obligations.

D11 still owns crash and checkpoint/recovery verification, stale-backup reconciliation against newer evidence and retry bindings, retention and pruning policy verification, and measured peak memory, WAL, backup and disk headroom. The ADR records logical caps separately from their physical resource overhead. G4C did not test abrupt process loss at a storage commit, stale-backup recovery or a peak-cap audit. [SQLite artifacts ADR](../../docs/adr/SG-05I-G4B-sqlite-artifacts.md) · [SG-04R disposition](../../docs/adr/SG-04R-implementation-decisions.md#subsequent-disposition) · [Data model](../../docs/architecture/SG-04A-data-model.md)

## Verification

| Command or check | Observation |
|---|---|
| `python -E -s -B codex-evidence/review/sg05i_g4a_checks.py -v`, installed Chrome selected | **11/11 passed**. Includes the three preserved original expectations and the protected Chrome workflow. |
| `python -E -s -B codex-evidence/review/sg05i_g4c_checks.py -v`, installed Chrome selected | **3/3 passed**. Real disposable loopback service processes exercised pending/active pin loss and restoration, crossed-split rollback, and Chrome/JSON history with cross-origin reimport and replay. |
| `python -E -s -B -m unittest discover -s tests -q`, both browser selectors set | **203/203 passed with zero skips**, including protected Chrome restart, inert controller tests and G2 product replay. |
| `npm.cmd test --prefix frontend`, installed strict `tsc`, scoped `ruff check` and new-driver formatting check | Five frontend checks passed. Strict ES2022/NodeNext with DOM and DOM.Iterable passed on `workflow.mjs`, `controlled-client.mjs` and `local-client.mjs`. Lint and the new-driver formatting check passed. |
| `npm.cmd run build --prefix frontend` and its `build:hosted` and `build:controlled` variants, offline with telemetry disabled | All three passed after ledger regeneration. Each export contained 15 files. Session and workflow routes appeared only in Local Engineering. The intercepted fixture marker appeared only in Controlled. None contained the scanned provider/runner, private tracking or fixture audit markers. Hosted deployment was outside the review. |
| `python -E -s -B -m scripts.generate_model_report` and scoped report-generator unittest discovery | Validated 60 executions. **16/16 tests passed**. All three generated files matched separate scratch regeneration. Canonical, public and all three exported metrics files matched SHA-256 `fcc9c9c5086e2c61210bdf2cd1116d668a22aac3ad396e4ced3be19e4bc4627f`. The old ledger is an exact byte prefix. |
| `python -I -B experiments/sg04r/validate_documents.py`, focused traceability and SHA-256 checks, `git diff --check` | Passed. 54 requirements, 68 criteria and traceability rows, exact 53 P0 IDs, five scenarios, all twelve OPEN conditions, 277 baseline document links and 21 review links. All 37 preflight-hashed implementation/evidence paths outside the shared tracking files stayed byte-identical. The requirements, test plan, policy, mandatory register and dependency locks have no Git diff. |

## Readiness and approval

| Decision | Disposition |
|---|---|
| Original findings | P1-01, P1-02 and P1-03 **CLOSED**. |
| SQLite ADR | **ACCEPTED** for the developer-approved opt-in synthetic profile. |
| Controlled component PR | **READY** for developer-approved submission of the reviewed branch changes. |
| SG-05I product implementation | **PARTIAL**. Synthetic protected local evidence advanced. Provider transport, actual runner containment and the full joined product evidence remain outstanding. |
| Formal mandatory gate closure | D01–D12 **OPEN**. |
| SG-05J entry | **NOT READY**. Applicable gate evidence and independent acceptance prerequisites are outstanding. |
| P0 product acceptance | **NOT READY**. The original acceptance program has not run. |

**Next approval:** Authorize committing the reviewed G1–G4C changes on `feat/sg-05i-gate-closure`, pushing that branch and opening the controlled Local Engineering component PR. Activation, formal gate closure, deployment and SG-05J require separate decisions.

## Tracking

2026-12-01, Asia/Calcutta. Execution `SG-05I-G4C-20261201-01`, observed session `01a230df-0e3b-71c1-bb4f-d0ee69ebc3ad`. The developer confirmed **GPT-6.2 Sol / High** for the independent review. Lifecycle `P04 / build / review / default / contemporaneous`. Starting branch `feat/sg-05i-gate-closure`, HEAD `29cbc0f06f34c1aecff65a02cd6a4aa72e2aa39d`. Whole-session duration, token, resource and cost measurements were unavailable. The workspace used Python 3.12.7, SQLite 3.45.3, Git 2.53.0.windows.2, Node 26.3.0, Next.js 16.4.6 and Chrome 158.0.8127.37. Scoped approval allowed Windows IPC and disposable loopback tests. Fixture applications were analyzed as data. The review ran no external provider, receiver, runner or deployment.

Added this review and the separate independent driver. Updated `PLANS.md`, the evidence index, lifecycle registry and usage ledger, then regenerated the model report and both metrics copies. Existing G1–G4B implementation and evidence were preserved outside the shared tracking extensions and regeneration.
