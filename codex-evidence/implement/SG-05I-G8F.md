# Phase 04 | BUILD | SG-05I-G8F | Offline Product Remediation

**G8R-01, G8R-02 and G8R-03 are ready for independent closure review. D01–D12 remain OPEN. Protected capability activation is withheld. SG-05J entry is NOT READY and formal P0 acceptance remains pending.**

## Entry and candidate

Remained on `feat/sg-05i-g8-offline-product`. HEAD, local main, the remote-tracking main and the merge base resolved to `00442ddd86206d3aaf0c397144e14922c7a037f2`, the merged G7 baseline. The index was empty at entry. The candidate was the unstaged worktree. Read the G8 and G8R reports, original acceptance actions and outcomes, 58-row mapping, frozen G8 oracles and independent driver. The approved requirements, original test plan, G8 fixture oracle manifest and both independent G8R artifacts were preserved. [G8](SG-05I-G8.md) · [G8R](../review/SG-05I-G8R.md) · [Original test plan](../../docs/TEST_PLAN.md)

Task `SG-05I-G8F`, execution `SG-05I-G8F-20261204-01`, platform session `01a23c4e-b55a-78d3-ae32-ba655033e4e6`, December 4, 2026 in Asia/Calcutta. Registry values are `P04 / build / remediation / default / contemporaneous`. The developer confirmed Sol / High. High effort fits session authority ordering, evidence provenance and cross-profile replay. The exact model version, token use, cost and whole-session duration were unavailable.

## G8R-01 · Protected store admission

- **Before.** The preserved source-order subtest failed for `dispatch_ai`. In the new independent-boundary regression, real IPv4 loopback accepted an authenticated and approved synthetic request. The synthetic clock advanced to absolute expiry immediately after metadata validation. The endpoint returned 403 after opening one SQLite connection and entering one write transaction. The mock provider had zero calls and the denial contained neither the synthetic credential nor the audit baseline.
- **Change.** The dispatch adapter checks authority before validation and after accepting the bounded operation shape, before opening SQLite. It also checks before opening the completion transaction after transport returns. Existing gates for under-transaction authority, current revision, durable consent, replay binding, synchronous transport handoff, commit and publication remain in place. The adjacent six `perform` operations already had post-validation admission checks. The session and discovery endpoints authorize without opening the audit store.
- **After.** The late-expiry replay returned 403 with zero connections, write transactions, protected identifiers or mock sends and retained the original durable rows. Malformed input returned a sanitized 422 with zero store or mock access. A held body and competing dispatch returned 429 to the competitor. A concurrent session revoke caused the held dispatch to return 403 after the body was completed, with zero connections, transactions or provider calls. A valid approved control yielded a proposal from one in-process mock call. An exact retry did not call the mock again. [Adapter](../../specguard/local_workflow.py) · [Loopback checks](../../tests/test_g8f_dispatch.py)

## G8R-02 · Handoff verifier integrity

- **Before.** The preserved driver changed only the SG-R005-AC01 disposition and then, separately, changed only MVP-01's omitted-field expected verdict. The verifier accepted both mutations and both rejection subtests failed.
- **Change.** The verifier compares candidate outcomes with a separate contract anchored in the G8R dispositions and preserved G4A scenario oracles. It checks source pins, exact ID order, per-criterion disposition, scenario values, scoped evidence references and the byte digest and applicable case IDs of required receipts. It rejects execution with assertions disabled. Evidence-backed updates bind the affected rows to the particular protected test and captured observation. The G8 historical fixture manifest remains unchanged.
- **After.** Both original mutations were rejected. Additional controls cover swapped dispositions with unchanged totals, duplicate and missing IDs, reversed MVP-01 verdicts, changed MVP-04 and MVP-05 outcomes, replacement with a valid but inapplicable replay, and a missing or altered receipt. The authentic updated rows passed with their original receipts restored. [Verifier](sg05i_g8_verify.py) · [Contract](SG-05I-G8F-handoff-contract.json) · [Negative controls](../../tests/test_g8f_handoff.py)

## G8R-03 · SG-R029-AC02 approved-case evidence

The original action requires two approved cases. The pre-remediation G4A Chrome and mixed-audit product tests reproduced their stated verdict observations. The mixed-audit export contained six assertion reviews, zero approved cases and zero review-to-case associations. The G8F run used independent literal expected outcomes for the missing export field and the unrelated passing report, and submitted source and JUnit as synthetic data through protected routes. Each condition was approved, mapped to its test and explicitly selected by its case revision during assertion review.

| Fixture criterion | Approved case revision object and revision | Independently expected and observed |
|---|---|---|
| SG-R001-AC01 | `5f9234bb49b8ee1dafab8df6f1b08f49a95af1572590ea43cac700df6d0922aa`, revision 2 | `failed`, `assertion-mismatch`. The `test_omitted` failure checks the specified exported records field. |
| SG-R002-AC01 | `2ea1daa881d9d57ccde11a0d5143b099051529b0d399942fc7b14f0d09a7db90`, revision 2 | `unresolved`, `unsupported-assertion`. The `test_unrelated` report remains passing and has no assertion for the owner field. |

Both revisions were scoped to baseline `a9845098ef0425019194863d5c64c46f5be901a187360babfea55f81f75d340f`, fixture commit `3287e9279dfc301a7e8b9bbeeb9f5292242660f7` and specification digest `8e1d564dfaf27ddaa6d1c2c4f485f43e219ee7c5ca4b2b6d124b717e2ecf1222`. Approval, links and observations carry `operator-816a519f8190c1ccbb5a7742d3a46dec`. Synthetic report acquisition references, JUnit and artifact digests, report/result IDs and case status are recorded in the linked receipt. Fresh process and session recovered byte-identical export and the same protected audit view. No audited test was executed. [Runtime check](../../tests/test_g8f_case_evidence.py) · [Observed case receipt](SG-05I-G8F-approved-case-observation.json)

## Offline dispositions

The [updated matrix](SG-05I-G8-case-results.csv) contains 35 observed and five partial offline P0 rows, all three offline rehearsals, and 15 external obligations. SG-R006-AC01, SG-R010-AC01 and SG-R027-AC01 now have hydrated protected manual review observations. SG-R029-AC01 now binds mapped pass, skip and missing outcomes to three approved cases in the same protected audit before and after reopening. SG-R029-AC02 now has both original case-level joins. SG-R031-AC01 includes the dispatch-specific admission evidence. SG-R036-AC01 retains the qualification that abrupt exit was observed by the harness and a product-visible durable reason for that abrupt exit was not observed. [Browser receipt](SG-05I-G8F-browser-observation.json)

| Partial criterion | Remaining action, evidence and dependency |
|---|---|
| SG-R005-AC01 | Attach reviewed evidence to the initial baseline before the already tested reorder and wording-only correction. Reopen both baselines and record matching continuing requirement/criterion IDs and revisions, distinct specification digests and original evidence attribution in a single protected trace. Requires only a joined synthetic fixture. |
| SG-R007-AC01 | In one protected history, exercise a changed numeric threshold and a separate changed expected failure outcome. Capture pending and declined state, explicit approvals, identities and exact revision increments, named reviewer/rationale and stale evidence with the historical baseline after each change. Requires a joined revision and evidence fixture. |
| SG-R018-AC01 | Produce one protected export containing the required blocked-criterion state and reason, confirmed link, finding, sanitized result and notice. Check the complete structure and exclusion of synthetic sensitive values in that export. Current checks cover those joins across separate fixtures. Requires an original-oracle-aligned export fixture. |
| SG-R032-AC01 | Stage the combined pinned escape, symlink and submodule fixture through the actual protected boundary. Observe the external-read sentinel and compare a before/after source inventory, protected view and export to the independent expected diagnostic and absence values. Requires a scoped file-access observer. |
| SG-R032-AC02 | Separately select missing-commit, malformed required tree and malformed required blob pins. Observe Git invocation and source state, retain exact object diagnostics and reopen the earlier audit after each refusal. Requires a joined protected fixture with no-fetch and no-write observations. |

## Regression and profile verification

Used a fresh disposable copy at `build/g8f-01a23c4e`, the inspected installed dependencies and scoped Windows IPC/loopback approval. Python 3.12.7, SQLite 3.45.3, Git 2.53.0.windows.2, Node 26.3.0, Chrome 158.0.8127.107, Playwright 1.65.2 and TypeScript 5.9.3 match the G8 profile. Synthetic repositories served as data to the indexer. The approved dispatch control used an in-process mock. Hosted Demo was served from its separate static export.

| Check | Command and observation |
|---|---|
| Full Python regression | `python -E -s -B -m unittest discover -s tests -v` passed 256 tests in 340.072 seconds with zero skips. It used both pinned Chrome selectors and the synchronized static builds. The eight new dispatch, handoff, approved-case and protected browser checks all passed. |
| Preserved G8R driver | `python -E -s -B codex-evidence/review/sg05i_g8r_checks.py -v` ran five tests. Three subtests failed on the pre-remediation candidate as expected. All five tests passed against the final candidate. The actual 8 MiB specification and 16 MiB JUnit checks covered limit minus one, exact limit and limit plus one. Above-bound refusals preserved rows. The rollback and two contending retry checks passed. |
| Original approved-case gap and dispatch runtime reproduction | Replayed `IndependentChecks.test_independent_mvp04_origin_conflict_and_scope_export` and `IndependentBrowserChecks.test_original_local_ui_export_shape_and_inert_content` with the preserved `sg05i_g4a_checks.py` driver. Both passed in pre-remediation scratch. The separate export observer counted `(0 approved cases, 6 reviews, 0 case associations)`. `python -E -s -B -m unittest discover -s tests -p test_g8f_dispatch.py -k expiry -v` failed against pre-remediation source with the measured `(1, 1)` store admission counts. |
| Preserved historical review checks | `python -E -s -B codex-evidence/review/sg05i_<review>_checks.py -v` passed all 24 replays against the final candidate. G4A 11, G4C 3, G5C2 6, G5C3 1 and G6C 3. |
| Frontend regression and strict client types | `npm.cmd test` passed five tests. `node specguard/_static/node_modules/typescript/bin/tsc --noEmit --allowJs --checkJs --strict --target ES2022 --module NodeNext --moduleResolution NodeNext --lib ES2022,DOM,DOM.Iterable frontend/components/workflow.mjs frontend/components/controlled-client.mjs frontend/components/local-client.mjs` passed for the three JavaScript modules. |
| Static profiles | `npm.cmd run build`, `npm.cmd run build:controlled` and `npm.cmd run build:hosted` passed using the final ledger snapshot. Each built 15 files with nine resolved index resources. Installed workspace exports match the disposable outputs by complete file digest. |
| Hosted isolation and evidence joins | `python -I -B codex-evidence/implement/sg05i_g8_verify.py --exports` matched the original 58 IDs and 40 plus three offline dispositions. Hosted Demo had zero matches for 146 protected route, credential, private ledger and synthetic fixture markers. Public metrics across both tracked paths and all three build profiles have SHA-256 `05e43081c418374ddfcea6e845a46be9bfca91b84bb53843bc6e85edcc8649d4`. |
| Original documents and gates | `python -I -B codex-evidence/implement/sg05i_g7_check_manifest.py` and `python -I -B experiments/sg04r/validate_documents.py` confirmed all 54 requirements, 68 criteria, 53 original P0 IDs, five scenarios and 12 OPEN gates. |
| Model tracking | `python -E -s -B -m scripts.generate_model_report` validated 76 executions. `python -E -s -B -m unittest discover -s tests -p test_generate_model_report.py -v` passed 16 tests. |

The disposable copy holds the raw `g8f-red-review.log`, `g8f-red-dispatch.log`, `g8f-red-case-context.log` and final `g8f-final-*.log` runs. The review document and driver remained byte-identical to entry. Ruff lint and format checks passed for the six edited Python files. `git diff --check` passed with the index empty and the starting branch and commit intact.

## Independent closure and readiness

- **G8R-01.** Reproduce the preserved driver and run the actual dispatch route against the exact source pins. Independently count connections, writer transactions and mock calls during expiry, malformed input, concurrent receipt and revocation. Replay the allowed control and exact retry, plus the six existing workflow paths and consent/handoff regressions.
- **G8R-02.** Start from the preserved independent driver and verify the authentic candidate. Run the original two mutations and the new mutation matrix. Confirm the reviewed source of each disposition and scenario expectation. Check that an evidence-backed update loses eligibility when its case-specific reference or receipt is removed or modified.
- **G8R-03.** Recreate the literal fixtures, approve and select both revision-scoped cases and compare the expected and actual verdicts with attributed report origins after a fresh process. Review the three additional case-status controls and the browser receipts at their tested boundaries. Record discrepancies and developer disposition separately from formal acceptance.

The controlled component candidate is ready for independent closure review. General Local Engineering activation, controlled HTTPS proof, actual runner activation and Vercel deployment verification are outstanding. SG-05J and formal product acceptance require separate gate evidence, independent disposition and developer authorization under D12. [G8R readiness decisions](../review/SG-05I-G8R.md#readiness-decisions)

## Changed-file inventory

- Runtime fix in `specguard/local_workflow.py`.
- Regression additions in `tests/test_g8f_dispatch.py`, `tests/test_g8f_handoff.py`, `tests/test_g8f_case_evidence.py` and `tests/test_g8f_browser.py`.
- Updated `codex-evidence/implement/sg05i_g8_verify.py` and `codex-evidence/implement/SG-05I-G8-case-results.csv`. Added `codex-evidence/implement/SG-05I-G8F.md`, `codex-evidence/implement/SG-05I-G8F-handoff-contract.json`, `codex-evidence/implement/SG-05I-G8F-approved-case-observation.json` and `codex-evidence/implement/SG-05I-G8F-browser-observation.json`.
- Updated `PLANS.md`, `codex-evidence/EVIDENCE_INDEX.md`, `docs/design/SG-05I-G1-p0-gap-matrix.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml` and `codex-evidence/models/MODEL_USAGE.csv`.
- Regenerated `codex-evidence/models/MODEL_REPORT.md`, `codex-evidence/models/MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json`. Refreshed ignored static outputs `frontend/out`, `frontend/out-controlled` and `frontend/out-hosted`. The prior ignored exports are in the disposable copy.
