# Phase 05 | TEST | SG-SUB-04D | Loan API Audit

**The Local Engineering audit completed. Independent candidate review remains pending.** The pinned synthetic Loan API produced one live, reviewed Groq trace. Five reviewed native assertions established three failed, one verified and nine unresolved criteria. The deterministic-only audit reached the same verdicts.

## Candidate and environment

- Entry was clean on local `main`, `origin/main` and the GitHub-advertised `main` at `4b8f58fb3cf28337795a383c369bce8969795cef`. PR #29 supplied the restricted native runner. Verification continued on the local branch `codex/sg-sub-04d-loan-api-audit`.
- The existing bundle and provisioned checkout resolved to commit `3c04a45b9afe098b45c3ca04a758270be8013997` and tree `fc20624f3555aeccc17b4f3d395618b9ecf89709`. The accepted Markdown digest was `b7466bc2f406e1ba82585b42de3f13146816f3f01532acaa57b4c66dbf0942ee`. The receipt records the bundle, native snapshot and lock digests.
- Windows Python 3.12.7, Git 2.53.0.windows.2, Node 26.3.0, Playwright 1.65.2 and Chrome 158.0.8127.108 ran from a disposable source and frontend build under `build/sg-sub-04d`. The two audits used separate private SQLite databases and loopback browser sessions. The fixed sample suite used the owner-provisioned locked packages, a private per-run directory and the existing Windows Job and worker guards.
- P05 `test`, activity `testing`, origin `contemporaneous`, execution `SG-SUB-04D-20261217-01`, Desktop session `01a2819b-4825-7bf0-943a-9b1736921aeb`. Desktop reported `gpt-6.2-sol` at `medium`, appropriate to the joined browser, provider and evidence verification. Execution mode and Codex resource measurements were unavailable. [Replay identity](SG-SUB-04D/replay.json) · [Model ledger](../models/MODEL_USAGE.csv)

## Workflow and evidence

| Step | Observed result | Browser evidence |
| --- | --- | --- |
| Initialize | Uploaded the existing Markdown specification, selected the pinned sample and staged an audit with six requirements and 13 criteria. | [Staged baseline](SG-SUB-04D/screenshots/01-staged.png) |
| Analyze | Syntax-only indexing produced 23 artifacts across five Git blobs, including eight Python tests. The replay independently checked each blob ID, byte range and starting line against Git. | [Static scope](SG-SUB-04D/screenshots/02-static.png) |
| Consent and AI | Declined the first preview, then built and approved the same payload. The standard Groq HTTPS integration returned one inferred trace. The verification operator confirmed its relevance with an attributed review action. | [Consent](SG-SUB-04D/screenshots/03-consent.png) · [Live suggestion](SG-SUB-04D/screenshots/03b-live-result.png) · [Reviewed trace](SG-SUB-04D/screenshots/03c-ai-review.png) |
| Rules and cases | Confirmed the manual failure rule for an otherwise eligible application with score 679. The generated draft expected rejection with `credit_score_below_minimum`. Reconfirming the same rule preserved the rule and draft records. Approved the saved draft and linked it to the pinned `test_underwriting_boundaries` test. | [Rule](SG-SUB-04D/screenshots/04-rule.png) · [Approved case](SG-SUB-04D/screenshots/05-approved.png) |
| Execute | Started the restricted native suite through Evidence Vault. The real pytest process completed in 4,625 ms with exit code 1, 31 passed, three failed, zero skipped and zero errors. The selected browser downloads matched the run's SQLite receipt and retained JUnit bytes. | [Native result](SG-SUB-04D/screenshots/06-native.png) · [JUnit](SG-SUB-04D/native-junit.xml) · [Process log](SG-SUB-04D/native-process.txt) |
| Review and verdict | Opened the run-linked report in Evidence Vault and recorded five assertion reviews through the protected workflow API. All criteria remained unresolved until admissible reviews were recorded. The approved credit case inherited the reviewed failed result through its linked test. | [Evidence Vault](SG-SUB-04D/screenshots/07-vault.png) · [Verdict view](SG-SUB-04D/screenshots/08-verdict.png) |
| Export and reopen | Downloaded the audit JSON, stopped the listener and started a fresh listener and authenticated browser session on the same database. Rechecked the baseline. Rule, case, AI consent and reviewed trace, native run, report, verdicts and export bytes matched. SQLite integrity checks returned `ok` for both audits. | [Reopened audit](SG-SUB-04D/screenshots/09-reopened.png) |

The live audit was `audit-6bfe6ab1d395940f1e0cdd46c143a01b`, baseline `068a84e374fd70520478c2f8eda93c0ca5dedc0497c7ae618569667d51734556` and native run `native-99216e6393b8377c5258f8820cc48983`. The JUnit SHA-256 was `bd04b0d114c2bffd0f21467ac796acb29301119649170554011c4591aad85f25`. The native replay also covers a matched imported fallback report as a distinct acquisition and failure/cancellation withholding. Fixture execution was exercised separately by regression tests. [Replay receipt](SG-SUB-04D/replay.json)

## Live AI and comparison

The owner approved one request for criterion SG-R902-AC01 and the `rejection_reasons` excerpt, with Groq account retention and USD 0.00 eligibility confirmed. The owner supplied the key through the masked local terminal prompt. The disposable activation copy bound the commit, specification and exact preview SHA-256 `c409afe83407c28679f952cb2c2e5f49ec90940d059265e43e3f36e66e582f1f`. After reopen the activation copy was restored to its original bytes. The read-only database check found one durable `ai-dispatch` operation and the decline record showed zero submissions. The configured model `openai/gpt-oss-120b` returned one reviewable suggestion with zero rejections and zero retries. Browser request-to-response time was **2,391 ms**, including local processing. Numeric provider HTTP status, request ID, token counts and actual billing were unavailable. The request capped completion at 4,096 tokens. [Prior qualification](SG-SUB-04B.3.md#live-span-selection-and-attributed-review) · [Runtime usage and consent receipt](SG-SUB-04D/replay.json)

The deterministic run indexed `rejection_reasons`, its pinned source and the tests. The operator supplied the same rule, expected outcome and reviews in both audits. The Groq suggestion explicitly linked the criterion to `loan_api/underwriting.py` bytes `[353, 1282)` and explained the relationship between the credit comparison and reason code. Independent Git bytes matched the excerpt and its supplied subspans. The model observed that the numeric threshold was absent from the selected excerpt. Reviewing the wider pinned blob found the actual constant, **660**, versus the specification's **680**. The suggestion helped locate and interpret the implementation. The confirmed typed rule produced the case draft. Reviewed assertion evidence determined the verdict. This AI interface proposes trace links, and the product has no AI-generated typed-rule workflow. No rule, draft or verdict changed when the suggestion arrived or when the trace was confirmed. Both audits ran the same suite and used the same five test identities and outcomes.

The live response contained no rejected row. A separate, zero-provider-traffic control on the Loan API sent a schema-valid fixture response with one unknown span and one pinned annual-interest-rate trace unrelated to the credit criterion. SpecGuard withheld the unknown span, retained the reviewable row as inferred and persisted the operator's rejection across reopen and export. Links, rules, drafts and criterion verdicts were unaffected. [Rejection control](SG-SUB-04D/rejection-control.json)

## Deterministic verdicts

| Criterion | Result | Admissible evidence |
| --- | --- | --- |
| SG-R902-AC01 | Failed | Score 679 returned no rejection reason. The approved case expected `credit_score_below_minimum`. |
| SG-R903-AC01 | Failed | At the exact 40% debt-to-income cap, the application returned `debt_to_income_above_maximum`. |
| SG-R905-AC02 | Verified | At 36 months, both reviewed credit bands matched the expected rates, 8.00% at score 739 and 6.50% at score 740. |
| SG-R905-AC03 | Failed | At 37 months and score 740, the response rate was 6.50% versus the expected 7.75%. |
| Nine other criteria | Unresolved | The audit retained insufficient reviewed evidence to establish a verdict for these criteria. The engine requires reviewed evidence even when an unreviewed test passed. |

## Regression and handoff

The clean candidate passed 298 nonbrowser checks. The 26 browser-gated checks skipped by backend discovery all passed in two Chromium runs, covering all 324 discovered checks. All 17 model-report tests passed. [Regression receipt](SG-SUB-04D/regression.json)

The Local Engineering, Controlled and Hosted Demo exports were built with `node build.mjs <profile>`. The eight existing frontend checks passed. The browser walkthrough drove the protected Local Engineering UI, with assertion review and independent evidence checks performed through the protected API and read-only database. Local and Hosted Demo browser checks ran separately. Hosted Demo remained static and keyless. A fresh Hosted Demo rebuild served the exact regenerated analytics bytes and passed the browser check for zero protected API requests. Actual Vercel behavior was outside this run.

Two inherited regression assertions needed correction. The canonical-catalog test expected the digest before the owner-approved SG-SUB-04B.3 change in `6691694`. The browser test expected a generic status after the UI began identifying the exact successful action. The fixes update the pinned oracle and action-specific assertions while retaining existing checks for catalog intake/reopen, attribution, manual trace persistence and case review. The corrections were limited to regression expectations.

Run the existing backend suite with `python -B -m unittest discover -s tests -v`, the browser modules `test_workspace_browser test_local_workflow_browser test_g8f_browser test_g6f_browser test_native_loan.NativeLoanBrowserTests`, and `npm test` in the frontend. For a disposable source copy point `SPECGUARD_HISTORY_REPO` to the read-only repository history, provision the existing static parser dependencies, and use Windows-native OpenSSL for the loopback certificate fixtures. Set `SPECGUARD_LOAN_REPOSITORY`, `SPECGUARD_LOAN_SITE_PACKAGES` and `SPECGUARD_WORKSPACE_BROWSER` as described in the prior [native replay](../implement/SG-SUB-04C.1.md#replay-and-independent-review). The local driver, audit DBs, full exports and raw regression logs are retained privately under `build/sg-sub-04d`. Replaying the provider dispatch requires a fresh owner grant.

The private review profile opens the retained live audit with provider and native dispatch disabled. From the repository root:

```powershell
Set-Location build/sg-sub-04d
..\..\.venv\Scripts\python.exe -B -m specguard --synthetic-workflow review-profile.json
```

The supported reopen path rechecks persisted evidence. The product provides read-only historical baselines through revision history. This walkthrough reopened the current baseline after restart, which remains an editable Local Engineering audit. The product has no separate audit finalization operation. Native execution stays limited to the pinned suite. Rule confirmation and case approval establish traceability, and the runner executes the existing sample test suite. Execution of arbitrary generated cases is outside the runner's approved scope.

The working-tree candidate comprises the two regression corrections, exact-byte evidence attributes, this checkpoint and its receipts/screenshots, the milestone and evidence index, and the updated lifecycle registry, model ledger, report and both metrics copies. Review the exact candidate and retained evidence independently before authorizing commit, push, PR and merge. SG-SUB-05 is the next milestone.

[Candidate file inventory](SG-SUB-04D/candidate.sha256) pins the local working-tree bytes.
