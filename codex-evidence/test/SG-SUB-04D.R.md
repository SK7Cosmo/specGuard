# Phase 05 | TEST | SG-SUB-04D.R | Independent Review and Closure

**APPROVED for the established commit, pull request and merge workflow. No material findings remain.** Approval applies to the frozen SG-SUB-04D candidate identified below. SG-SUB-05 may begin after SG-SUB-04D merges.

## Candidate identity and scope

`codex/sg-sub-04d-loan-api-audit`, local `main` and local `origin/main` resolve to `4b8f58fb3cf28337795a383c369bce8969795cef`, the PR #29 merge. The index is empty. All 27 raw file hashes matched, and the inventory itself accounted for the one additional changed path. Its SHA-256 is `3d191e31876b97aa860c57c44a7c22f2521ad73c58b0342eb13d16f24cd75030`. The candidate adds the audit packet and raw-download byte preservation attributes, updates milestone and usage records and their generated reports, and corrects two regression tests. The approved requirements and application code match the baseline. The text credential scan, screenshot metadata check and visual inspection of the consent and live-result captures found no credentials or sensitive configuration. Run, audit and operator identifiers in the evidence are synthetic-session provenance. The activation profile, audit databases and full exports are private build files outside the candidate. [Candidate checkpoint](SG-SUB-04D.md) · [Frozen inventory](SG-SUB-04D/candidate.sha256)

The checkpoint, plan, evidence index, P05 registry and unique audit ledger row agree. In a disposable copy, `python -B -m scripts.generate_model_report` regenerated the Markdown report and both JSON copies byte for byte. All 17 report tests passed. `git diff --check` passed.

## Audit and selected native evidence

- Both retained audits contain six requirements and 13 criteria. The independently recomputed bundle, specification, commit, tree, 11-file snapshot and lock identities match. SQLite integrity returned `ok` for both. Each audit retained 23 unique artifacts across five pinned Git blobs. Every artifact’s blob ID, byte bounds and starting line matched the pinned source, including eight Python test definitions.
- The gated Chromium replay independently exercised intake, indexing, consent decline and revoke, rule confirmation, draft identity on reconfirmation, case approval, the pinned test link, native execution, selected-run JUnit and process-log downloads, five protected assertion reviews, reopen and byte-identical export. The reopened approved credit case retained the expected `credit_score_below_minimum` outcome and the reviewed failed status.
- The Windows runner used the approved Loan API commit and tree, fixed pytest suite, owner-provisioned locked dependencies and private scratch with the existing worker and Job controls. The replay returned exit code **1**, **31 passed**, **3 failed**, zero skipped and zero errors. The retained live and deterministic runs have the same outcomes. The live evidence binds raw JUnit and log bytes to the exact SQLite run receipt `native-99216e6393b8377c5258f8820cc48983`, its baseline and its linked report. The raw JUnit digest and sanitized Vault artifact digest each matched their corresponding stored bytes. [JUnit](SG-SUB-04D/native-junit.xml) · [Process log](SG-SUB-04D/native-process.txt) · [Run and review receipt](SG-SUB-04D/replay.json)

Each of the five reviewed assertions matched the report result ID, observed outcome and assertion span digest from pinned source. The 31 sample passes include unreviewed results that do not promote a criterion.

| Criterion | Disposition | Reviewed assertion |
| --- | --- | --- |
| SG-R902-AC01 | Failed | At score 679, `rejection_reasons` was empty instead of containing `credit_score_below_minimum`. The approved case links to this test. |
| SG-R903-AC01 | Failed | Exactly 40% debt-to-income triggered `debt_to_income_above_maximum` despite the inclusive cap. |
| SG-R905-AC02 | Verified | Two reviewed 36-month pricing cases returned 8.00% for score 739 and 6.50% for score 740. |
| SG-R905-AC03 | Failed | At score 740 and 37 months, the rate was 6.50% against the expected 7.75%. |
| Remaining nine | Unresolved | The exports contain no qualifying reviewed assertion for these rows and claim zero fully verified requirements. |

## AI assistance and consent

The originating Desktop session contains explicit owner approval of the exact Loan API preview digest for SG-R902-AC01, one Groq request and the stated account conditions. The stored decline shows `not-submitted`. The same preview digest appears in the later approved attempt. SQLite shows one durable `ai-dispatch` for the live audit and zero for the deterministic audit. The retained transport, configuration and receipt reconcile with Groq, `openai/gpt-oss-120b`, **2,391 ms browser round-trip**, one completed response and zero retries. The completion cap was 4,096 tokens. Provider request ID, numeric HTTP status, token usage and billed amount were unavailable. The owner’s USD 0.00 eligibility confirmation was an approval condition. This review made zero provider requests. [Consent and provider receipt](SG-SUB-04D/replay.json) · [Approved assurance decision](../../docs/adr/SG-SUB-04B.3-public-synthetic-ai-assurance.md)

The AI trace points to the credit comparison and reason code in `loan_api/underwriting.py` bytes `[353, 1282)`. The constant resides elsewhere in the pinned file and is 660 against the specification’s 680. The reviewer explicitly confirmed the span as relevant context. The recorded checks immediately after response and trace confirmation found zero rules or drafts and no verdict change. A human confirmed the typed rule and approved the case, and reviewed native assertions determined verdicts. The offline HTTPX mock separately withheld an unknown span and persisted the operator’s rejection of an irrelevant rate trace with zero provider traffic. The identical 3 failed, 1 verified and 9 unresolved verdicts show that the same five reviewed test outcomes governed both audits in this walkthrough. A single trace does not establish general AI performance or broader criterion coverage. [Inferred suggestion](SG-SUB-04D/screenshots/03b-live-result.png) · [Attributed review](SG-SUB-04D/screenshots/03c-ai-review.png) · [Offline rejection control](SG-SUB-04D/rejection-control.json)

## Focused regressions, lifecycle and builds

| Check | Independent result |
| --- | --- |
| Canonical catalog round-trip | Passed. Both old and new normalized SHA-256 values were reproduced from history. `6691694` introduced the approved SG-R039-AC01 handoff wording, and its digest equals HEAD and the new fixed oracle. The intake and reopen checks remain in place. |
| Manual-review Chromium regression | Passed. Exact success messages match the baseline workspace for manual links, rule confirmation, draft edits and case approval. The saved state, attribution and reopen assertions remain in place. |
| Current and historical lifecycle | Both focused workflow/revision Chromium scenarios passed. In two independently spawned application processes, two downloads from a copy of the retained live audit matched the original export byte for byte (`b8a689707b3c340271bc875ffb29c858c59d60bc62e7c50147d1c6fdf1961a7b`). The current rule form remained editable after restart, with provider and native dispatch disabled in that review profile. Historical baseline selection remained read-only. |
| Profile builds | Fresh Local Engineering, Controlled and Hosted Demo exports built with `node build.mjs <profile>` in the disposable copy. All eight frontend checks and the Controlled browser smoke passed. |
| Hosted Demo | Chromium observed zero protected API requests or controls during navigation. The served analytics asset, generated canonical metrics and candidate public asset all match `3f089890af1e9a4508136baabd10d8f16bf862377042d0c0fc3cb07bb4f0c883`. |
| Full-suite evidence reused | Independently checked all three raw log hashes and matched the exact 26 backend skip identities to the two Chromium groups. The logs account for 298 backend passes and 26 browser passes. [Regression receipt](SG-SUB-04D/regression.json) |

## Accepted limitations and review record

The audit covers the approved synthetic fixture and existing native suite. Arbitrary generated-case execution, additional criterion coverage, broader security or provider qualification and Vercel deployment are outside this closure. The current audit remains editable under the Local Engineering lifecycle. Historical revisions provide the read-only view. The nine unresolved criteria remain open evidence gaps and the three failures are findings in the synthetic Loan API.

`SG-SUB-04D.R-20261217-01` was recorded as P05 `test`, activity `review`, origin `contemporaneous`, on December 17, 2026. Desktop session `01a281b1-7d6a-7023-ac5e-67d20d3303b9` reported `gpt-6.2-sol` at `medium`, proportionate to the cross-layer evidence reconciliation and focused replay. Execution mode and Codex usage measurements were unavailable.

The ignored `build/sg-sub-04d-r-review` directory contains the retained-evidence verifier, gated replay, two-process reopen probe and profile build logs. Focused `python -B -m unittest` runs used the catalog round-trip in `test_local_workflow_reference`, the manual workflow in `test_g8f_browser`, historical selection and Controlled intake in `test_workspace_browser`, protected restart in `test_local_workflow_browser`, and Hosted Demo navigation in `test_g8_offline`. `npm test` covered the eight frontend checks.

This checkpoint is the only new repository evidence file. The disposable copy contains the milestone and index updates, registry mapping, ledger entry and three regenerated reports. `git apply --check` verified the separate `build/sg-sub-04d-r-review/review-tracking.patch` against the frozen candidate. The integrated copy also passed the ledger generator and all 17 report tests. No candidate bytes, Git refs or deployment state changed.
