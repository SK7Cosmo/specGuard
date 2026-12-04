# Phase 04 | BUILD | SG-05I-G8C2 | Independent Observation Integrity Closure

**Controlled component PR on hold for G8C2-01. G8C-01 and G8R-02 are CLOSED at component scope.** G8R-01 and G8R-03 retain their independent component closures. The authenticated evidence supports 35 observed and five partial offline criteria and three offline rehearsals. D01–D12 remain OPEN. Capability activation is withheld, controlled HTTPS and runner execution are blocked, SG-05J entry is not ready and formal P0 acceptance remains pending.

## Entry and scope

On December 4, 2026 (Asia/Calcutta), `feat/sg-05i-g8-offline-product`, HEAD, local main, the origin/main tracking ref and the local merge base all resolved to `00442ddd86206d3aaf0c397144e14922c7a037f2`. The index was empty. This review concerns the unstaged candidate and the local baseline. Read the G8R, G8C, G8F2 and original acceptance records and reviewed the actual verifier diff against the completed G8C scratch copy. All 52 existing review files matched that copy byte-for-byte, including both G8R and G8C reports and both reproduction drivers. [G8R](SG-05I-G8R.md) · [G8C](SG-05I-G8C.md) · [G8F2](../implement/SG-05I-G8F2.md)

Task `SG-05I-G8C2`, execution `SG-05I-G8C2-20261204-01`, session `01a23c70-5e66-78c2-81fa-105a8cfec2f8`. Current turn metadata records `gpt-6.2-sol` / `medium`. Medium effort fits focused deterministic integrity verification and regression replay. Registry classification is `P04 / build / review / default / contemporaneous`. Whole-turn duration, token use and cost were unavailable.

## Dispositions and mutation results

| Finding or control | Independent result |
|---|---|
| G8C-01 exact original mutation | **CLOSED.** The preserved G8C method failed as expected on the pre-fix verifier, which accepted the contradictory MVP-01 observation and printed the authentic counts. The same method passed against G8F2 because the verifier rejected the identical change. Both runs used the unchanged driver from their respective scratch roots. |
| G8R-02 original mutations | **CLOSED.** The five-test G8R run includes the original isolated partial-promotion and reversed MVP-01 expected-verdict mutations. Both were rejected. The broader actual-result obligation is addressed by the matrix anchor. |
| All 58 actual-result claims | Independently replaced one claim per run and required the reviewed-matrix rejection. All 58 were rejected. These include offline criteria, all three offline rehearsal summaries, five partial obligations and the 15 externally dependent criteria/scenarios. |
| Structured scenario and status changes | The preserved handoff tests rejected changed MVP-01/04/05 expectations, a count-preserving status swap, missing or duplicated IDs and a substituted evidence reference. A separate promotion of SG-R032-AC02 was refused. |
| Coordinated edits and reference substitution | A changed browser receipt, matching candidate-declared receipt digest and contradictory observed result failed the reviewed contract comparison. A separately supplied contract declaring a partial criterion observed failed the same comparison. Appending a byte to the authentic contract also failed. |
| Authentic and reviewed updates | Authentic handoff accepted. Equivalent CSV quoting and record terminators accepted. A new, evidence-equivalent clarification of SG-R027-AC01 was accepted only when the check simulated a separate reviewer adopting the new matrix digest. Removing the bound browser receipt still failed. The simulation operated on disposable data and verifier globals. |

The unchanged exact-reproduction method is `HandoffChecks.test_scenario_actual_claim_matches_reviewed_outcome` in `sg05i_g8c_checks.py`. The independent controls are in `sg05i_g8c2_checks.py`. [Independent controls](sg05i_g8c2_checks.py) · [Preserved reproduction](sg05i_g8c_checks.py) · [Candidate verifier](../implement/sg05i_g8_verify.py)

## Evidence trust boundary

The contract separates expected outcomes and evidence identity from the candidate matrix. The independently verified raw contract digest is `45ecaa3c7100c9c89b8955baf4ecbf8b6cea9290c0aaae0a077ad15108141b7e). It agrees with the value recorded in the completed G8C report. Ordered rows parsed from the candidate CSV agree cell-for-cell with the prior G8C scratch matrix. Canonicalizing those prior rows independently produced `13c63b1718104349f173cb500193264667a0626771cbdc3b740738553d98f7aa`. The verifier checks both anchors, exact CSV columns, case order, retained replay identities, scoped receipt hashes, fixture pins and structured scenario outputs. It requires enabled assertions.

The independent status check reconciled all 40 offline criteria against the prior G8C review and all 58 IDs against the original G7 map. The three offline scenario oracles remain tied to the preserved G4A controls and original plan. The five partials remain SG-R005-AC01, SG-R007-AC01, SG-R018-AC01, SG-R032-AC01 and SG-R032-AC02. The other 13 criteria and two scenarios retain the external dependency. G8C's SG-R036-AC01 abrupt-exit diagnostic qualification still applies. The G8F2 verification binds the reviewed text exactly and has no semantic assessment of new text.

The reviewed verifier source is the trust root. Its raw SHA-256 at review was `f78f6203af2f8a160a6949290925421ce1f55edcc432dde40de578f50a2e743e`. The source may ship in the same PR as the data, so reviewers must confirm the code and its anchors against this independent record before adopting changes to the trust root. The historical contract's old verifier pin is deliberately superseded for that one path. The other pins remain checked. This boundary protects against coordinated changes to candidate data under the reviewed verifier. It relies on source review to adopt a changed verifier or legitimate evidence revision. [Reviewed matrix](../implement/SG-05I-G8-case-results.csv) · [Reviewed contract](../implement/SG-05I-G8F-handoff-contract.json) · [G7 original mapping](../implement/SG-05I-G7-fixture-manifest.csv)

## New P2 · G8C2-01 · Authentic Windows Git checkout is refused

**Controlled PR blocker.** The installed system Git configuration sets `core.autocrlf=true`. Git reports `text` and `eol` unspecified on the exact-byte-pinned files. With those rules, the authentic contract's LF blob survives Git's clean filter byte-for-byte, but the checkout filter emits CRLF. Git's checkout-form SHA-256 is `f73d48d3f8ae9df9a374bfd3dd54c679f4103dfcad3cc3c7c697ffd7eeba34b4`. The candidate rejects it with “Handoff contract differs from the independently reviewed contract.” This is a false rejection of authentic reviewed content in the repository's observed Windows environment. The failure precedes other raw digest checks, including the historical G8R review and driver pins. Those pins also need to be considered when correcting publication.

Reproduce with `python -I -B codex-evidence/review/sg05i_g8c2_checks.py CheckoutRepro -v`. The control writes the authentic blob to a disposable object store and uses Git's checkout filter for the real contract path. It asserts that CRLF accounts for the entire byte difference and runs the verifier with those checkout bytes. This reproduced one failing acceptance expectation. No files were staged and Git's index and refs stayed untouched.

Bind the intended checkout representation for the raw-pinned inputs, or define a reviewed canonical byte representation that accounts for declared line-ending conversion. Replay a Git checkout round trip with Windows conversion enabled and repeat the integrity mutations against the corrected candidate. The two integrity findings remain closed on the reviewed byte-preserving input. This portability defect keeps the component PR on hold. [Checkout reproduction](sg05i_g8c2_checks.py) · [Raw anchor check](../implement/sg05i_g8_verify.py#L59)

## Regression results and inventory

The regression used a disposable copy under `build/g8c2`, Python 3.12.7, SQLite 3.45.3, Git 2.53.0.windows.2, Node 26.3.0, Chrome 158.0.8127.107, Playwright 1.65.2 and TypeScript 5.9.3. Scoped Windows IPC enabled local synthetic fixtures and browser checks. Browser profiles used loopback, and provider and runner coverage used in-process mocks or inert controls. No live proof or formal acceptance ran.

| Command | Result |
|---|---|
| `python -E -s -B -m unittest discover -s tests -v` | 259/259 passed in 266.459 seconds, zero skips. |
| `python -E -s -B codex-evidence/review/sg05i_<group>_checks.py -v` | 24/24 historical checks passed. G4A 11, G4C 3, G5C2 6, G5C3 1 and G6C 3. G8R 5/5 passed. G8C passed 4/4 in `AdmissionChecks HandoffChecks` and 2/2 in `ReceiptChecks` using fresh receipts. |
| `python -I -B codex-evidence/review/sg05i_g8c2_checks.py Closure -v` | 4/4 passed, including 58 separate authoritative text mutations. `CheckoutRepro` separately failed 1/1 and reproduced G8C2-01. |
| `npm.cmd test --prefix frontend` and TypeScript strict check | 5/5 frontend checks passed. TypeScript 5.9.3 with `--noEmit --allowJs --checkJs --strict --target ES2022 --module NodeNext --moduleResolution NodeNext --lib ES2022,DOM,DOM.Iterable` passed for `workflow.mjs`, `local-client.mjs` and `controlled-client.mjs`. |
| `npm.cmd run build`, `npm.cmd run build:controlled`, `npm.cmd run build:hosted` | All three offline builds passed from scratch against the final ledger. |
| `python -I -B codex-evidence/implement/sg05i_g7_check_manifest.py` | 54 requirements, 68 criterion pairs, all 53 original P0 IDs, five scenario IDs and 12 open gates match. |
| `python -E -s -B -m unittest discover -s tests -p test_generate_model_report.py -v` and `python -E -s -B -m scripts.generate_model_report` | 16/16 tests passed. Regenerated the report and public metrics from the validated ledger. |
| `python -I -B experiments/sg04r/validate_documents.py` | Passed with 68 traceability rows and 344 local links. |
| `python -I -B codex-evidence/implement/sg05i_g8_verify.py --exports` | Scratch and installed workspace profiles passed. Each had 15 files and nine resolved index resources. Hosted Demo contained zero of 149 protected markers and zero of 43 identifiers and digests from the fresh receipts. |
| Final Chrome replay on rebuilt outputs | Eight workspace browser tests and one Hosted Demo isolation test passed over loopback. Live Vercel behavior remains unverified. |

All three installed export file sets matched their fresh builds by SHA-256. The tracked canonical and public JSON files and all three exported metrics assets share SHA-256 `da872274373ea721f1d3e2e39639cadba7cc6ffeb78ff0d9175f44631464536b`. The hosted HTML displays 51 distinct tasks, 77 contemporaneous records and 23 known sessions from the validated 79-row ledger. The new driver passed Ruff and format checks. Git diff validation passed, the index is empty and the reviewed candidate bytes match entry.

Added `codex-evidence/review/SG-05I-G8C2.md` and `codex-evidence/review/sg05i_g8c2_checks.py`. Updated `PLANS.md`, `codex-evidence/EVIDENCE_INDEX.md`, `docs/design/SG-05I-G1-p0-gap-matrix.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml` and `codex-evidence/models/MODEL_USAGE.csv`. Regenerated `codex-evidence/models/MODEL_REPORT.md`, `codex-evidence/models/MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json`. Rebuilt the ignored `frontend/out`, `frontend/out-controlled` and `frontend/out-hosted` profiles. Prior exports and raw receipts remain in ignored scratch.

