# Phase 05 | TEST | SG-SUB-08 | SG-SUB-09 recording storyboard

**Maximum 4:45.** Use actual application footage with concise captions, cursor highlights and readable zooms. Use no voiceover. Check the official submission rules before final export. SG-SUB-09 owns capture and editing after SG-SUB-08A release review.

Open the validated Local Engineering release sourced at `020595845de1eedf382e44678ba479716a1fe119` in a desktop browser near 1280 × 1000. From the extracted folder, run `.\Launch.ps1 -Sample Loan -Fresh` for the main take. Retain the printed workspace ID and use `-Workspace <id>` for the completed pickup audit. Reuse the setup state directory throughout. Keep downloads paired with their audit database. Cut past terminal code entry and show the workspace immediately after sign-in. Label footage from the prior AI audit and Hosted Demo when the source changes. [Release quickstart](../../../release/windows/QUICKSTART.md) · [Package qualification](../../deploy/SG-SUB-08A.md)

| Time | Page and action | Expected result | Caption and visual emphasis | Screenshot candidate |
| --- | --- | --- | --- | --- |
| 0:00–0:17 | Local session → Overview. Sign in using the printed loopback URL and code. | The protected workspace opens. | “Start a protected Local Engineering session.” Show profile and navigation. | 00 session |
| 0:17–0:44 | Requirements. Select the full Loan pin and stage the approved Markdown. Expand the credit criterion. | Six requirements and 13 criteria. SG-R902-AC01 identifies the 679/680 boundary. | “Bind the specification to an exact Git revision.” Hold on the pin and criterion text. | 01 baseline |
| 0:44–1:07 | Traceability. Expand indexed artifacts and show the manually confirmed credit link. | Partial scope, six potential requirement gaps, 23 artifacts, zero exact-ID candidates initially. | “Static indexing locates source and surfaces gaps.” Highlight the badge and pinned source location. | 02 scope |
| 1:07–1:32 | Capabilities. Build the scoped Groq preview and decline. Show the separately labeled SG-SUB-04D proposal and attributed human review. | Exact request preview in the fresh audit. Historical quote and human rationale in the prior record. | “Preview the exact request.” Label the insert “Recorded SG-SUB-04D · authorized Groq call.” Highlight inferred provenance and review. | 03 preview and historical 03b/03c |
| 1:32–1:57 | Adversarial cases. Confirm the credit failure rule below, generate and approve the draft, then link the pinned test. | One approved case with the declared outcomes and test linkage. | “Turn the 679 boundary into a reviewed case.” Show expected reason and test name. | 04 rule and 05 approved case |
| 1:57–2:27 | Evidence Vault. Run Loan API tests and cut over idle wait. Expand the run, show JUnit and process log downloads, then open the native report. | Completed run with 31 passes and three failures. Matched report origin with the same execution ID. | “Run the pinned Windows suite and retain its evidence.” Hold on run ID, commit and match status. | 06 run and 07 report |
| 2:27–2:57 | Evidence Vault. Review the credit result against the approved case and line 118. Cut to the completed reviews. | Evidence links result, pinned assertion, case, criterion and rationale. | “Review the assertion before it can support a verdict.” Highlight the actual empty reason list and the admissible review. | 07b form and 07c review |
| 2:57–3:27 | Verdicts. Expand SG-R902-AC01, SG-R905-AC02 and a remaining unresolved criterion. Follow one supporting observation. | One Verified, three Failed and nine Unresolved across 13 criteria. | “Reviewed evidence determines verdicts. Evidence gaps stay unresolved.” Hold on the two supported 36-month rate observations. | 08 verdicts |
| 3:27–3:45 | History & export. Restart from the same profile, re-authenticate, recheck integrity and download JSON. | Same baseline, reviews and native run survive restart. | “Reopen the saved audit and export its evidence.” Highlight baseline and download. | 09 reopened |
| 3:45–4:00 | GitHub Insights → Order export. Show the Local gated status. Cut to the Order authored report and its three verdicts, or the labeled Hosted Demo snapshot. | GitHub live access is gated. Order's authored report has a matched origin and one verdict of each kind after review. | “Public GitHub context.” Then “Order export · authored fixture” or “Hosted Demo · recorded preview.” | 10 GitHub and 12 Order |
| 4:00–4:07 | Development Analytics. Open the unfiltered snapshot and frame the whole-ledger KPIs and all eight phase tiles from Understand through Automate. | The released snapshot contains 164 recorded executions with records in all eight phases. | “Codex development ledger · eight lifecycle phases.” | 11a whole ledger |
| 4:07–4:16 | Choose **Test** on the phase grid. Open **Models & effort**, change **Model view** to **Recorded model labels**, and click the `gpt-6.2-sol` bar. | Capture the same chart area before and after the click. The matching count falls and the model and reasoning-effort distributions update. | “Filter by lifecycle phase and recorded model.” | 11b filter response |
| 4:16–4:24 | Reset the filters. Jump to **Engineering activity** and **Recorded execution outcomes**. Hold a readable crop on Review and Remediation and the Complete, Partial and Blocked bars. | The whole-ledger views return. Actual counts include 60 reviews, 38 remediation executions and outcomes of 139 complete, 22 partial and three blocked. | “The ledger records review, remediation and execution outcomes.” | 11c activity and outcomes |
| 4:24–4:35 | Open **Timeline**, use **Inspect a day** to select an earlier date, then select the December 17 point. Use **Task ID search** for `SG-SUB-06` and show the filtered **Execution explorer**. | The daily and cumulative counts change with the chosen date. The search returns the Build implementation, Test review and Automate CI remediation rows. | “Follow a build through review and CI remediation.” | 11d timeline and milestone search |
| 4:35–4:45 | Cut to GitHub Engineering verification at the approved SHA, then a readable milestone evidence crop and the release end card. | The verification and evidence show the underlying records for the dashboard narrative. The runnable release is the primary link and the existing Vercel preview is supplementary if the owner approves its inclusion. | “Verified at the release source revision.” Hold the primary release link. | 11e workflow, evidence and end card |

The analytics rehearsal uses the approved snapshot at commit `020595845de1eedf382e44678ba479716a1fe119`, SHA-256 `4cc83fb6a675bf6347f2b7066456e0064c1a387595a9b49859561255b51a8f8c`. Confirm the final approved recording snapshot before capture and read all counts from it. The ledger predates the deferred tracking rows for the closed walkthrough and release. Keep those outcomes in the evidence insert. The end-card URLs and final video are deferred.

For the verification cut, show the exact-SHA successful run linked by the production closure. Use the SG-SUB-06 Build checkpoint and independent Test review, the SG-SUB-06.CI-01 Automate remediation, the SG-P06-R01R1 Debug & Improve repeat verification, and the SG-SUB-07 Deploy closure as representative evidence. Prepare crops in advance and prioritize the workflow's source SHA and one or two readable evidence highlights. Phase activity can overlap. The historical Deploy executions in the dashboard precede production closure, so label the later closure evidence with its own record. [Engineering verification run](https://github.com/SK7Cosmo/SpecGuard/actions/runs/50060149882) · [Build](../../implement/SG-SUB-06.md) · [Independent review](../SG-SUB-06.R.md) · [CI remediation](../../automate/SG-SUB-06.CI-01.md) · [Repeat verification](../../debug-improve/SG-P06-R01R1.md) · [Production closure](../../deploy/SG-SUB-07-production-closure.md)

Use the [retained historical proposal](../SG-SUB-04D/screenshots/03b-live-result.png) and [attributed review](../SG-SUB-04D/screenshots/03c-ai-review.png) as references for the historical insert. The fresh scene needs only the keyless preview. Any pickup using Order's authored import uses its own Local Engineering profile and footage label.

## Loan operator cue sheet

Use `SG-R902-AC01` and `rejection_reasons` for the manual source link and exact AI preview. For the adversarial case select `SG-R902-AC01:1`, choose **Failure**, and confirm this rule with a rationale from the specification. Approve the generated case and link `test_underwriting_boundaries`.

```json
{"condition":"Otherwise eligible loan","trigger":"Credit score of 679","expected":"Reject with credit_score_below_minimum."}
```

The report is paginated in groups of 20. Select **Relevant**, the shown **Observed assertion outcome**, the criterion below, and the indexed test without the parameter suffix. Enter an observation and rationale.

| Criterion | JUnit result | Line | Observed |
| --- | --- | ---: | --- |
| SG-R902-AC01 | `test_underwriting_boundaries[credit_score-679-reasons1]` | 118 | Failed. No reason at 679. Select the approved credit case for this review. |
| SG-R903-AC01 | `test_underwriting_boundaries[monthly_debt_usd-2000-reasons6]` | 118 | Failed. Exactly 40% DTI triggered the above-maximum reason. |
| SG-R905-AC03 | `test_approved_rate_by_credit_band_and_term[740-37-7.75]` | 159 | Failed. 37-month rate was 6.50% against 7.75%. |
| SG-R905-AC02 | `test_approved_rate_by_credit_band_and_term[739-36-8.00]` | 159 | Passed. 36-month rate was 8.00% at score 739. |
| SG-R905-AC02 | `test_approved_rate_by_credit_band_and_term[740-36-6.50]` | 159 | Passed. 36-month rate was 6.50% at score 740. |

[SG-SUB-08 walkthrough](../SG-SUB-08.md)
