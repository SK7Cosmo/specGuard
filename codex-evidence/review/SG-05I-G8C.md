# Phase 04 | BUILD | SG-05I-G8C | Independent Offline Product Closure

**Controlled component PR on hold.** G8R-01 and G8R-03 are **CLOSED** at the reviewed component boundary. G8R-02 is **PARTIAL**. G8F rejects both original verifier mutations, but still accepts a scenario observation that contradicts its reviewed outcome. The authentic matrix supports 35 BUILD observations and five partials. D01–D12 remain OPEN and formal acceptance is pending.

## Entry and provenance

On December 4, 2026 (Asia/Calcutta), `feat/sg-05i-g8-offline-product`, `HEAD`, local `main`, its `origin/main` tracking ref and the local merge base were all at `00442ddd86206d3aaf0c397144e14922c7a037f2`. This verifies the local merged baseline. The current GitHub ref was outside the offline review. The index was empty. The candidate is the unstaged G8/G8F worktree.

Task `SG-05I-G8C`, execution `SG-05I-G8C-20261204-01`, session `01a23c70-5e66-78c2-81fa-105a8cfec2f8`. Registry classification `P04 / build / review / default / contemporaneous`. Current turn metadata records `gpt-6.2-sol` and `high`. High effort fits independent review of session ordering, fixtures and durable observation joins. Whole-turn duration, tokens and cost were unavailable.

Read the approved acceptance plan, G7 manifest, three G8 records, updated matrix, fixture oracles, handoff contract, both G8F receipts and the candidate diff. Both G8R artifacts match the completed bytes in the G8F entry copy and contract. The earlier G8R scratch report differs only by the four lines containing the final export and document-verification addendum. The driver also matches that earlier copy. The raw report SHA-256 is `55fe2a0fa0d6f93e98f34889cc80a6ba91bf4a663344923473b842b3404e9ab7`. The raw driver SHA-256 is `09b5505a164549fbfa604cd6728f2fdc0bc0c4a77da103ef8a4e318912e094b6`. [G8](../implement/SG-05I-G8.md) · [G8R](SG-05I-G8R.md) · [G8F](../implement/SG-05I-G8F.md) · [Original plan](../../docs/TEST_PLAN.md)

## Finding closures

### G8R-01 · CLOSED for controlled store admission

Compared the completed G8R scratch adapter with the candidate. The historical adapter parsed and validated dispatch metadata, opened SQLite and entered the writer before checking authority. The preserved runtime log recorded **one connection and one write transaction** before denial, and the preserved G8R source check failed at that boundary. The current adapter adds checks before validation, after bounded dispatch shape validation and before the completion transaction. The historical ordering was independently corroborated by source and recorded output. Current runtime checks used the corrected candidate.

| Protected dispatch control | Observed result |
|---|---|
| Valid-body request with synthetic authority expiring after bounded metadata validation | 403 with sanitized denial. Zero connections, writer transactions and mock sends. No protected disclosure. Durable rows unchanged. |
| Authority cleared after validation by the independent session observer | 403 with the exact sanitized denial object. Zero connections, writer transactions and mock sends. Durable rows unchanged. |
| Delayed body, competing receipt and real session revocation | Competing receipt returned 429. Still-pending request returned 403 when its receipt finished after revoke. Zero connections, writer transactions and mock sends. The separate revocation-during-validation check injects the authority transition at the checkpoint because metadata validation itself is synchronous. |
| Malformed dispatch shape and oversized dispatch envelope | Sanitized 422 and 413 respectively. Neither reached SQLite, the writer or the mock. An independent 32 KiB plus one byte request hit the envelope bound before metadata parsing. |
| Seven protected operation names without proof | Exact sanitized 403 responses, zero operation metadata parsing, SQLite connections, writer transactions or mock sends. Existing real HTTP and ASGI tests separately establish pre-body rejection. |
| Authorized and consented synthetic dispatch, followed by exact retry | Both responses were 200 with a completed mock-backed proposal. The in-process mock was called once. |

The web layer checks authority before bounded body receipt and again after receipt. The candidate preserves the six adjacent `perform` admissions, session and workflow discovery authority without SQLite, the under-transaction checks, revision and durable consent bindings, exact retry and final transport handoff. The suite replayed changed revision, changed durable retry binding, late handoff denial, current consent and interrupted-attempt projection. The zero-store observations apply at admission. A permitted request can already have durable state when authority changes later at handoff. [Protected routes](../../specguard/app.py) · [Adapter](../../specguard/local_workflow.py) · [Admission tests](../../tests/test_g8f_dispatch.py) · [Independent controls](sg05i_g8c_checks.py)

### G8R-02 · PARTIAL for complete handoff integrity

The preserved pre-remediation verifier accepted both independent mutations again. The same two original mutation subtests passed on G8F. The updated verifier also rejects disposition swaps with unchanged counts, missing and duplicate criterion or scenario IDs, changed structured outcomes for MVP-01/04/05, a valid but inapplicable evidence reference, changed fixture identity and missing or altered receipts. The independently checked authentic handoff passes. The contract uses the ten G8R partial dispositions, the unchanged original fixture pins and G4A scenario oracles, then joins the five promotions to specific test and receipt hashes. The independently replayed manual and case observations corroborate that join. The contract is a reviewed candidate artifact with its own SHA-256 `45ecaa3c7100c9c89b8955baf4ecbf8b6cea9290c0aae0a077ad15108141b7e`.

**New P2 · G8C-01 · Actual-result text is outside the reviewed comparison.** In a disposable CSV copy, change only MVP-01's `actual_or_remaining` to claim the hydrated export verified the omitted-field criterion. Leave its ID, status, replay and structured expectation intact. The authentic oracle and replay still report a failure. The verifier returned success with the original 35/5/3 counts for the contradictory copy. `python -E -s -B codex-evidence/review/sg05i_g8c_checks.py HandoffChecks.test_scenario_actual_claim_matches_reviewed_outcome -v` reproduces the failed rejection expectation. The verifier currently requires the field to be nonempty. A reader sees that field as the result of the replay. Bind the authoritative observed outcome to reviewed evidence, or bind the exact reviewed claim if it remains the authoritative result. Rerun this control together with the two original mutations. This is an evidence integrity blocker for the proposed component handoff. No new P0 or P1 finding was established. [Verifier](../implement/sg05i_g8_verify.py) · [Contract](../implement/SG-05I-G8F-handoff-contract.json)

### G8R-03 · CLOSED for the approved-case observation

The preserved G4A scenarios replayed. Their report reviews select the criterion, indexed test and result, but omit both approved case selections required by SG-R029-AC02. The G8F historical observation recorded six assertion reviews and zero case associations in the mixed export. An independent observer of the preserved mixed-scenario driver reproduced zero approved cases, six assertion reviews and zero associations. The first observer was attached to the base workspace method and captured nothing. The rerun attached to the protected export override and captured the intended audit. The fresh protected replay staged the original synthetic inputs, created and approved cases, selected their exact revisions in the review requests, restarted the service and reauthenticated. The durable protected view agreed with the protected export, whose bytes matched before and after restart.

- Commit `d31b8a0281aac7e8635c7ec70b63baf1c1baf054`, baseline `ef64d07d095118444d3fbd0ac05092e8f559f126d9795e2052918eddc1f85df4`, spec SHA-256 `8e1d564dfaf27ddaa6d1c2c4f485f43e219ee7c5ca4b2b6d124b717e2ecf1222`. The fresh run retained the pinned test-source and JUnit content digests. Its timestamped Git commit and generated audit/case IDs belong to this run. The operator ID `operator-f6c231663f896e9a8b85eb75ada12625` agreed across approval, test link and assertion review. The reopened export SHA-256 was `5826eb4d053bb1a915654109cfcc2fb7f3dbb7c6ab00f0ab34545e484928b319`.
- Omitted records, fixture SG-R001-AC01. Approved case `239fe5563e6476916d214de8fa010726a74e9bf104a94c79e7fafdc5a6ff04f5`, revision 2. `test_omitted` line 2 checks for records. The matched synthetic JUnit report and its result retained their origin, and the case and criterion both showed `failed` with `assertion-mismatch`.
- Unrelated green, fixture SG-R002-AC01. Approved case `27de01242f4847b6ede9239fdc14d2fdb5c323e7a26e125244bb68bf09d89765`, revision 2. `test_unrelated` line 5 has no owner assertion. The matched JUnit result retained `passed` and its acquisition identity. The case had no admissible result and the criterion stayed `unresolved` with `unsupported-assertion`.

The independent receipt check computed JUnit hashes from literal XML expectations and checked case scope, distinct revision IDs, reviewer, reason and retained report acquisition. The raw fresh receipts are in ignored review scratch. The historical committed-test fixture labels are inputs to the parser. No fixture test ran. [Membership and reopen driver](../../tests/test_g8f_case_evidence.py) · [Preserved G8F receipt](../implement/SG-05I-G8F-approved-case-observation.json)

## Final offline criterion dispositions

The 30 G8R observations carry forward, including the existing crash diagnostic qualification and the closed admission qualification. The five promotions below all satisfy the original action at the stated BUILD boundary. The 35/5 counts are supported by the actual observations. G8C-01 concerns what the automated verifier can certify if the handoff is edited. [G7 original action and expected outcome manifest](../implement/SG-05I-G7-fixture-manifest.csv) · [Updated replay matrix](../implement/SG-05I-G8-case-results.csv)

| Original criterion | BUILD disposition | Independent basis |
|---|---|---|
| SG-R001-AC01 | Observed | Two Markdown sections and criteria in source order, with fenced and commented headings ignored. |
| SG-R002-AC01 | Observed | Protected catalog reopen retained all 54/68 requirement and criterion IDs and the pinned digest. |
| SG-R003-AC01 | Observed | Four distinct malformed specification cases gave sanitized diagnostics and retained the prior baseline. |
| SG-R003-AC02 | Observed | Duplicate YAML key, unsafe tag and limit exceeded produced separate rule denials. |
| SG-R004-AC01 | Observed | Reopened exact Markdown and CRLF UTF-8 YAML bytes and source spans matched inputs. |
| SG-R005-AC01 | Partial | The wording/reorder and earlier evidence still need a single protected join. |
| SG-R006-AC01 | Promoted | Hydrated browser showed empty-rationale rejection and saved the vague and compound reasons with distinct rationale. Both stayed unresolved after reopen. The numeric item remained eligible and generated cases. |
| SG-R007-AC01 | Partial | Distinct numerical threshold and failure-outcome changes still need one joined history with evidence. |
| SG-R007-AC02 | Observed | Replacement, split, retirement and denied ID reuse preserved lineage and previous records. |
| SG-R008-AC01 | Observed | G2 tree pins and parser controls matched FastAPI, React, both Next.js routers and named tests. |
| SG-R008-AC02 | Observed | Actual Chrome reopened and exported supported, partial and unsupported scope with the expected notices. |
| SG-R009-AC01 | Observed | Exact token spans matched original and moved pins. Near-match controls yielded no extra candidate. |
| SG-R010-AC01 | Promoted | Selected both manual links for R003 without an exact-ID match in one hydrated session. Fresh browser export retained operator attribution and the exact committed path, line and byte spans. |
| SG-R011-AC01 | Observed | Separate confirmation and rejection decisions and manual origin remained attributable after protected reopen. |
| SG-R012-AC01 | Observed | Component gap projection distinguished absent/candidate/test-only links from confirmed implementation links. |
| SG-R014-AC01 | Observed | Pinned snapshot ignored working-tree changes and changed specification bytes produced a distinct digest. |
| SG-R015-AC01 | Observed | Four JUnit outcomes survived import. Malformed, deep and oversized inputs had distinct reasons and preserved prior evidence. |
| SG-R015-AC02 | Observed | Three prohibited declaration families refused before parser construction, with previous evidence intact. |
| SG-R017-AC01 | Observed | Changed or missing report bytes lost eligibility while historical capture remained available. |
| SG-R018-AC01 | Partial | A single export combining all original required fields and exclusion controls remains due. |
| SG-R018-AC02 | Observed | Three UI/export scope profiles and the separately joined mixed-audit verdict and notice controls agreed. |
| SG-R019-AC01 | Observed | Fresh protected service and Chrome recovered the same baseline, criteria, review and evidence. |
| SG-R020-AC01 | Observed | Four FastAPI stub locations matched. Implemented and undecorated controls were excluded. |
| SG-R021-AC01 | Observed | Both routed files matched independently selected inline and bound empty-handler positions. |
| SG-R022-AC01 | Observed | Marked literal produced a finding at the expected line. Unmarked and service-derived controls were excluded. |
| SG-R023-AC01 | Observed | Dismissal, rationale and reviewer survived reauthentication without changing criteria. |
| SG-R024-AC01 | Observed | Independently expected integer and exact-decimal boundaries matched draft outcomes and revision sources. |
| SG-R025-AC01 | Observed | Both named domains produced the expected valid, missing, wrong-type and out-of-domain drafts. |
| SG-R026-AC01 | Observed | Two workflows preserved explicit allowed/rejected transitions without inventing undeclared outcomes. |
| SG-R026-AC02 | Observed | Explicit timeout generated a draft. Prose and missing outcomes produced exclusions. |
| SG-R027-AC01 | Promoted | Browser edited and approved the 100-record draft, preserving revised outcome and attribution. The 101-record draft remained unapproved after restart. |
| SG-R028-AC01 | Observed | Valid case/test links persisted and an unknown indexed test was rejected. |
| SG-R029-AC01 | Promoted | Three distinct approved cases in one reopened protected audit retained mapped pass, skip and missing result. Only pass carried passing evidence. Reasons distinguished `test-skipped` and `no-admissible-assertion`. |
| SG-R029-AC02 | Promoted | Both approved revisions, report and assertion joins, differing verdicts and byte-identical reopen verified under G8R-03. |
| SG-R030-AC01 | Observed | Hydrated AI-disabled local audit selected pinned input, reviewed traces/findings and exported the audit. |
| SG-R031-AC01 | Observed | Loopback authorization and denied-before-store coverage now include the dispatch admission boundary. |
| SG-R032-AC01 | Partial | Protected external-read observation needs the combined pinned escape, symlink and submodule control. |
| SG-R032-AC02 | Partial | Protected missing and malformed pin controls need joined no-fetch/no-write observation. |
| SG-R036-AC01 | Observed within rollback scope | Prior import/link survived actual writer exit and concurrent retry. Recoverable fault had a sanitized reason. A durable product-visible reason for abrupt exit remains unverified. |
| SG-R037-AC01 | Observed | AI-disabled repeat matched ordered normalized IDs, links, findings and verdict projections. |

The fresh Chrome receipt used commit `bc20738b1c943bb6f36769df435ab4511f1489af`, tree `b27cc93be9fc5053715cdf00d4af022401a0bfe6` and spec SHA-256 `0e657c8f30b789efcbacbf2c442ea4f58110c52baa70dc1e0b0e3344351e414e`. The tree and exact source digest agree with the G8F receipt. The independent receipt check rebuilt the expected spec bytes, compared both paths and byte spans, and matched rationale, attribution, approved revision and unchanged draft outcome. [G8F browser test](../../tests/test_g8f_browser.py) · [Browser observation](../implement/SG-05I-G8F-browser-observation.json)

### Remaining five partials

| Criterion | Missing observation and minimum work | Classification | Component PR blocker by itself? |
|---|---|---|---|
| SG-R005-AC01 | Record reviewed evidence on baseline A. Apply the already tested reorder and wording correction, then reopen both and verify stable IDs/revisions, distinct digests and the original attribution in the same run. | Offline verification limitation | No |
| SG-R007-AC01 | Exercise separate threshold and failure-outcome revisions in one protected history. Observe pending and declined state, approved identity/increments, rationale/actor, stale successor evidence and retained history. | Offline verification limitation | No |
| SG-R018-AC01 | Produce one protected export with the blocked criterion and reason, confirmed link, finding, notice and sanitized results. Validate required structure, references and sensitive-value exclusions together. | Offline verification limitation | No |
| SG-R032-AC01 | Stage one approved combined pinned path fixture, observe external-read absence and compare the unchanged source inventory and protected export. | Offline verification limitation | No |
| SG-R032-AC02 | Exercise missing commit, malformed tree and malformed required blob separately. Observe no fetch and no writes, retain per-object diagnostics and reopen prior evidence after each. | Offline verification limitation | No |

## Offline MVP rehearsals and external dependencies

| Original scenario | Independent disposition |
|---|---|
| MVP-01 | Observed in hydrated Chrome with AI disabled. Pinned baseline, manual link, stub candidate, omitted-field failure and unrelated passing report with unresolved criterion survived restart and exported as expected. This result is the authentic observation contradicted by the G8C-01 verifier control. |
| MVP-04 | Observed composite rehearsal. The preserved mixed protected audit distinguished a foreign pass, conflicting current evidence, unsupported dependence, independent supported pass/fail and an unaffected criterion. Chrome reopened and exported all three scope profiles in separate pinned runs. |
| MVP-05 | Observed through protected review and export. The reviewed discount, invalid-transition and timeout expectations retained their three indexed test associations and imported assertion failures after reauthentication. |

The joined G7 mapping retains seven HTTPS-dependent criteria (SG-R004-AC02, SG-R013-AC01/02, SG-R038-AC01/02 and SG-R039-AC01/02) and MVP-02. Six criteria (SG-R016-AC01, SG-R033-AC01, SG-R034-AC01/02 and SG-R035-AC01/02) and MVP-03 retain the runner dependency. Local mock and inert controls are precursor evidence.

## Verification and environments

Executed in `build/g8c-01a23c70` with the installed locked libraries and scoped Windows IPC approval for offline synthetic fixtures and loopback Chrome. Observed Python 3.12.7, SQLite 3.45.3, Git 2.53.0.windows.2, Node 26.3.0, Playwright 1.65.2, Chrome 158.0.8127.107 and TypeScript 5.9.3. Both browser selectors used the pinned Chrome. A separate static build profile supplied Hosted Demo. The regression used synthetic Git objects, private SQLite/WAL, disabled production transport, an in-process mock for consented dispatch and inert runner fixtures. There were no dependency, runtime-config or deployment changes.

| Command or check | Result |
|---|---|
| `python -E -s -B -m unittest discover -s tests -v` | **256/256 passed**, zero skips, 278.488 s. Includes hydrated revision navigation and restart, restored export, synthetic writer interruption, replay conflict, post-validation dispatch, retained consent checks and all eight G8F additions. |
| `python -E -s -B codex-evidence/review/sg05i_<group>_checks.py -v` | **24/24 passed**. G4A 11 (30.365 s), G4C 3 (34.551 s), G5C2 6 (37.088 s), G5C3 1 (0.090 s), G6C 3 (12.062 s). |
| `python -E -s -B codex-evidence/review/sg05i_g8r_checks.py -v` | **5/5 passed** in 23.021 s. Actual 8 MiB specification and 16 MiB JUnit were checked at below, exact and above. Above-limit results were sanitized and left graph, artifact and retry rows identical. Precommit fault rolled back. Concurrent exact retries produced one additional durable report and alternate retry content was rejected. |
| Original G8R historical source and handoff controls | Both mutation-rejection subtests failed against the preserved old verifier as expected. The old dispatch source-order subtest failed as expected. The archived G8F pre-fix runtime recorded the one-connection/one-writer admission failure. |
| `python -E -s -B codex-evidence/review/sg05i_g8c_checks.py AdmissionChecks HandoffChecks -v` | Three methods passed in a four-method run (10.437 s). The remaining method reproduced G8C-01. |
| `python -E -s -B codex-evidence/review/sg05i_g8c_checks.py ReceiptChecks -v` | **2/2 passed**. Set the two `SPECGUARD_G8F_*_RECEIPT` paths before the regression run to capture fresh receipts, then supply those paths when running the independent comparator. |
| `npm.cmd test --prefix frontend` and TypeScript `--noEmit --allowJs --checkJs --strict --target ES2022 --module NodeNext --moduleResolution NodeNext --lib ES2022,DOM,DOM.Iterable` | **5/5 frontend checks passed**. Strict check passed for `workflow.mjs`, `controlled-client.mjs` and `local-client.mjs` using the installed parser TypeScript CLI. |
| `npm.cmd run build`, `npm.cmd run build:controlled`, `npm.cmd run build:hosted` from scratch `frontend` | All three profiles built offline against the final ledger. |
| `python -I -B codex-evidence/implement/sg05i_g7_check_manifest.py` and `python -I -B experiments/sg04r/validate_documents.py` | 54 requirements, 68 criterion pairs, 53 original P0 IDs, five scenarios and all 12 open conditions verified. |
| `python -E -s -B -m unittest discover -s tests -p test_generate_model_report.py -v` and `python -E -s -B -m scripts.generate_model_report` | **16/16 report-generator tests passed**. Registry and final ledger validated and regenerated both tracked metrics paths and the model report. |
| `python -I -B codex-evidence/implement/sg05i_g8_verify.py --exports` against scratch and installed workspace exports | Each profile had 15 files and nine resolved index resources. Hosted Demo contained zero matches for 147 protected markers. An additional scan over all hosted files found zero matches for 43 identifiers and digests from the fresh independent receipts. |
| Final hydrated Hosted Demo test | **1/1 passed** in 4.032 s over loopback. Protected requests and controls were absent. Live Vercel behavior remains unverified. |

All three installed exports matched the complete fresh builds by file SHA-256. All five public metrics copies had SHA-256 `44b86b84c5b192d7adf5743712f61ce1f9330c4b965af55fe82ce3ef814bb4aa`. Hosted HTML displayed 49 distinct tasks, 75 contemporaneous records and 23 known sessions, matching the validated 77-row ledger. The document validator also checked 68 traceability rows and 339 local links. The new driver passed scoped Ruff lint and format checks. `git diff --check` passed.

## Readiness decisions

| Decision | Verdict | Remaining requirement |
|---|---|---|
| 1. G8 controlled component PR | **HOLD** | Correct G8C-01 and independently rerun the handoff controls against the proposed candidate. Keep the five remaining partials and crash-diagnostic qualification explicit. |
| 2. Offline capability activation | **WITHHELD** | Obtain the applicable designated intake, UI, authority, provenance and persistence evidence and developer dispositions. The observations here cover the authorized controlled profile. |
| 3. Controlled HTTPS verification | **BLOCKED** | Approve the receiver pair, trust and fixture setting and independent observer. Offline mocks do not establish the required wire observations. |
| 4. Real runner activation | **BLOCKED** | Approved host, guest, invocation, limits, containment and verified teardown/recovery remain due under D03/D09 and related gates. |
| 5. SG-05J entry | **NOT READY** | Complete the independent D12 fixture and evidence join and obtain separate developer authorization after the applicable gates. |
| 6. Product P0 acceptance | **PENDING** | The designated 53 P0 cases, five scenarios and applicable gates require formal evidence and disposition. |

## Changed-file inventory

- Added `codex-evidence/review/SG-05I-G8C.md` and `codex-evidence/review/sg05i_g8c_checks.py`.
- Updated `PLANS.md`, `codex-evidence/EVIDENCE_INDEX.md`, `docs/design/SG-05I-G1-p0-gap-matrix.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml` and `codex-evidence/models/MODEL_USAGE.csv`.
- Regenerated `codex-evidence/models/MODEL_REPORT.md`, `codex-evidence/models/MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json`.
- Rebuilt ignored exports `frontend/out`, `frontend/out-controlled` and `frontend/out-hosted`. Scratch retains the two fresh receipt JSON files, run logs and prior workspace exports.

The G8 and G8F product, test and review candidate bytes match entry. The user-authorized independent closure ended with the original branch and empty index. All D01–D12 remain OPEN.
