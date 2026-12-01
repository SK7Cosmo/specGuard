# Phase 04 | BUILD | SG-05I | Final targeted independent closure

**R1-01 (P2) is FIXED. All 10 unique findings are independently closed. The controlled component PR is READY.** SG-05I product implementation is PARTIAL. P0 product acceptance is NOT READY. Real AI dispatch and runner execution remain BLOCKED. D01–D12 remain OPEN. The targeted review found no new material defect.

## Historical bookmark replay

On Chrome 158.0.8127.37, I used the original independent fixture and staged A and B with the same criterion identifier and different expectations. In a fresh tab I opened A's Requirements detail bookmark with the final character removed. Before Round 2 this opened writable B and replaced the URL. This time the main selection alert appeared, the URL matched the requested bookmark exactly, and both the baseline header and Stage baseline control were absent. Reload produced the same result. No locator adjustment was needed for R1-01. [Original reproduction](SG-05I-re-review.md)

| Independent control | Observation |
| --- | --- |
| Empty value, non-hex value, unknown 64-character ID, two explicit IDs | Each displayed an alert and preserved its full URL, including after reload. None displayed a selected baseline or staging control. |
| Valid historical A, valid current B, absent parameter | A displayed its own baseline with staging disabled. B and the default opened current B with staging enabled. |
| Deliberate recovery | Open current baseline resolved the error. Back restored the exact invalid URL and alert. Forward returned to B. |
| Delayed response and direct requests | Re-executed the new browser regression. A held current-view response delivered after navigation to the invalid bookmark left the URL and unavailable controls intact. Switching stages preserved the invalid selection and withheld import. Direct staging with a historical parent returned `stale-parent`; applying a mutation to the historical revision returned `unknown-baseline`. The fixture compared the full current view before and after rejection. |

Inspected the Round 2 changes to the selection parser, stage links, workspace and corresponding JS and browser checks. The parser represents absent, malformed and syntactically valid selections separately. Stage links carry the invalid query. A revision view requires a matching resolved snapshot, and response publication checks request order and the live selection. The backend independently enforces expected parent, current mutable baseline and optimistic version in `specguard/workspace.py`. The scoped reopen/export contract and SG-R014-AC01 remain applicable.

## Consolidated findings

| Finding | Closed behavior |
| --- | --- |
| I-01 · P1 | Replayed the original Chrome A-to-B clarification actions. The unfinished rationale on A was empty after staging B. The earlier exact-text locator adjustment distinguishes the visible description from the accepted-source disclosure. The original driver and screenshots were preserved. |
| I-02 · P1 | Independently changed report artifact bytes after opening an intact report. Submission returned `altered-artifact`. After restoration the full view equalled its pre-attempt state and the criterion remained unresolved. A fresh valid review then verified it. |
| I-03 · P2 | Historical staging stays read-only at the UI and backend. |
| I-04 · P2 | Accepted long requirement and criterion source is available through screened byte-range pages. |
| I-05 · P2 | The export download and refreshed verdict share the backend snapshot. |
| I-06 · P2 | Identical attribution retries retain the decision; changed attribution conflicts. |
| I-07 · P2 | Back restores the baseline associated with the valid history entry. |
| I-08 · P2 | Committed failed imports advance the version and appear in attempt history. |
| I-09 · P3 | Invalidating an unapproved preview clears its built status. |
| R1-01 · P2 | Invalid explicit bookmarks remain unresolved until deliberate valid selection. |

I-01 through I-09 retain their [prior independent dispositions](SG-05I-re-review.md). This round targeted R1-01 and repeated the two original P1 sequences and associated regressions.

## Verification and limits

- Python 3.12 unittest discovery with both browser variables set to installed Chrome passed **193/193 with zero skips**. This includes **8 Playwright tests**, the original P1 regressions, **18 protected-route denials** within one test, and **16 report-generator tests**. The one additional discovery identity versus the independent 192-test run is the explicit-bookmark browser regression. No count discrepancy with Round 2.
- `npm.cmd test --prefix frontend` passed **5/5**. Strict TypeScript checks passed on `workflow.mjs` and `controlled-client.mjs` with allowJs, checkJs, noEmit, ES2022 and DOM/DOM.Iterable.
- Independently expanded the compact P0 IDs from the implementation report and matched the set to the parsed requirements catalog and original test-plan rows. **53/53** mapped. Original product acceptance oracles and the five integrated MVP scenarios still require designated evidence.
- The original checkout was `feat/sg-05i-integrated-workflow` at `d2f5c01d78a609f4ea8671aa77790f8de8bb3cef`, with the uncommitted implementation and prior reviews present. Checks used installed dependencies, an intercepted synthetic origin and the existing disposable loopback session fixture. Scoped Windows IPC/loopback execution was permitted. No provider call, VM launch, audited-repository execution or deployment was needed.

## Suggested PR handoff

All three static builds passed after ledger regeneration. Each contained 15 files. Byte scans found the session route only in Local Engineering and the synthetic transport path only in the controlled package. The checked protected audit route, provider key name, fixture audit ID and private session/execution markers were absent from all three. The generated Markdown matched the 53-record ledger. Canonical, public and all three exported metrics files were byte-identical, SHA-256 `c384b7732c7d09b52f11c5fb45927165c8a1d606b6dea2c497ff46d8d03fcfd0`. All 16 generator tests passed again on the updated ledger.

**Commit** · `feat(workspace): integrate the controlled audit review workflow`

**PR title** · Integrate the controlled SG-05I audit workflow with revision-safe navigation

**Description** · Add a synthetic workspace for pinned specification intake, trace and case review, JUnit assertion review, backend verdicts, in-process history and exact JSON export. Preserve historical selection and reject unresolved explicit bookmarks. Keep Local Engineering, static Hosted Demo and controlled fixture outputs separate. Independent review closed ten findings. Protected product workflows, durable audit reopening, semantic revision approval, live AI, real isolated execution and original P0 acceptance remain outstanding. Hosted verification covers local static packaging only. Vercel deployment and gate closure require separate evidence.

**Tracking** · 2026-12-01 (Asia/Calcutta), SG-05I, P04/build, review/default/contemporaneous. Execution `SG-05I-20261201-06` continued independent session `01a22fb2-5a57-7600-af94-1fba55e1bc06`. Turn metadata confirmed owner-selected **GPT-6.2 Astra / Medium** for bounded independent closure. Duration, tokens, resource use and cost were unavailable. Review edits comprise this report, PLANS.md, EVIDENCE_INDEX.md, MODEL_USAGE.csv, MODEL_REPORT.md, MODEL_METRICS.json and the public model-metrics.json copy.
