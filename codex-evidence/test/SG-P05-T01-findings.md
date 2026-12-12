# SG-P05-T01 findings and proposed P06 backlog

Both findings were reproduced in an authenticated, loopback-only Local Engineering session in Chromium at 1280 × 800. The audit used the approved SpecGuard YAML catalog as a synthetic input and a disposable pinned Git fixture. The [browser driver](sg_p05_t01_browser.py) and [browser receipt](SG-P05-T01-browser.json) identify the toolchain and input. Criterion mappings indicate affected journeys, and the [coverage matrix](SG-P05-T01-coverage.csv) records the original case outcomes separately from these usability deviations.

| Finding | Severity and category | Requirement, criterion and scenario | Reproduction and expectation | Observed behavior and impact | Suggested P06 task and exit check | Blocks |
| --- | --- | --- | --- | --- | --- | --- |
| T01-01 | Medium · accessibility and traceability | SG-R010 / SG-R010-AC01 and SG-R030 / SG-R030-AC01. MVP-01 verdict investigation. | Stage the YAML catalog. Open Verdicts, expand SG-R039-AC02, then follow its criterion link. The selected criterion should be immediately locatable, including when activating the link by keyboard. | Correct Requirements record opens, but the heading is 3,757 CSS pixels below the top of the 800-pixel viewport, scroll stays at 0 and the heading lacks focus. The screen shows the unrelated intake form. Back, forward and reload retain the target. Users can scroll to the record. [Screenshot](SG-P05-T01-trace-link.png) | **P06-01.** Bring the resolved record into view after protected hydration and place accessible focus at the target for explicit record navigation. Check keyboard activation, mobile and desktop, refresh, Back/Forward, and current versus historical baseline. Preserve authorized read behavior. | Controlled use can continue. T02 should review the workflow impact. Formal SG-05J entry stays separately blocked. |
| T01-02 | Low · misleading status | SG-R030 / SG-R030-AC01. MVP-01/04 navigation. | Stage a valid baseline, open Verdicts with a delayed authorized view response and wait for it to complete. Pending state should communicate loading until the request succeeds or fails. | “Loading workspace…” appears with “Audit Unavailable” and “Audit records are unavailable in this profile.” When the same-origin response continues, the verdict list appears. A slow fetch can look like profile denial. [Screenshot](SG-P05-T01-loading.png) | **P06-02.** Show distinct pending, no-baseline, authorization failure, load error and profile-disabled states. Verify copy and status announcements with delayed success, scoped failure, expiry and Hosted Demo. | Controlled use can continue. Review usability separately from the existing formal-entry prerequisites. |

The seeded omitted field, ghost stub, unrelated green report, and three negative rule assertions are expected fixture outcomes. The open HTTPS, real runner, and native Git tracks are existing dependencies. P1 and P2 remain on their approved later milestones. [Scenario results](SG-P05-T01-scenarios.md) · [Gate packets](SG-P05-T01-gate-packets.md) · [G12 dispositions](../verify/SG-05I-G12.md)

Prioritize P06-01, then P06-02, and run focused browser checks for both after review of the pinned baseline. T02 should independently reproduce both findings and confirm the P05 dispositions and scope. A reviewer independent of critical oracle authorship remains necessary for formal SG-05J.

## SG-P06-R01 disposition

| Finding | Disposition | Implementation evidence |
| --- | --- | --- |
| T01-01 | Remediated pending independent review. | Explicit record links moved focus and the viewport to the authorized target for keyboard, pointer and mobile activation. [Trace navigation](../debug-improve/SG-P06-R01.md#t01-01-trace-navigation) |
| T01-02 | Remediated pending independent review. | A held authorized read reported loading alone. Success, failure, refresh and actual 403 produced distinct outcomes. [Workspace loading](../debug-improve/SG-P06-R01.md#t01-02-workspace-loading) |

SG-P06-R01R1 is the proposed independent replay. P05 bounded TEST remains complete. Formal SG-05J entry remains blocked.

## SG-P06-R01R1 independent disposition

| Finding | Disposition | Independent result |
| --- | --- | --- |
| T01-01 | **Independently closed** at the controlled component boundary. | Exact authorized targets received focus and were unobscured for keyboard, pointer and mobile activation. Repeated links, Tab continuation, history, reload, bookmarks and delayed historical reads passed. Deliberate user focus took precedence. [Navigation evidence](../debug-improve/SG-P06-R01R1.md#t01-01--independently-closed) |
| T01-02 | **Partially remediated.** | Pending, recovery and active-request denial passed. A real 403 from a superseded read under the displayed audit's session grant left that audit visible. [Load and authority evidence](../debug-improve/SG-P06-R01R1.md#t01-02--partially-remediated) |
| R01R1-01 | **Open · Medium · Controlled component PR blocker.** | A delayed same-grant 403 is dropped with stale view results after another selection succeeds. Refresh clears the audit, and ingress continues to deny the revoked session. Preserve response freshness and invalidate the affected grant when handling a 403. [Reproduction and follow-up](../debug-improve/SG-P06-R01R1.md#r01r1-01--superseded-403-leaves-revoked-audit-visible) |

The December 12 independent replay confirmed all three dispositions on the unchanged R01 candidate and reproduced R01R1-01 on the baseline as well. [Repeat verification](../debug-improve/SG-P06-R01R1.md#december-12-repeat-verification)

## SG-P06-R01F1 implementation disposition

| Finding | Current disposition | Verification |
| --- | --- | --- |
| T01-01 | **Independently closed** at component scope. | The preserved independent navigation replay passed on the F1 candidate. |
| T01-02 | **Remediated pending independent review.** | Pending, ordinary error and recovery behavior passed. A current-grant denial withdraws the workspace in either delivery order. |
| R01R1-01 | **Remediated pending independent review · Medium.** | A superseded 403 clears its current grant. A buffered success cannot restore the audit after denial. A prior-grant 403 leaves the reauthorized grant and selected audit active. |

The controlled component PR remains on hold for SG-P06-R01F2. [F1 implementation evidence](../debug-improve/SG-P06-R01F1.md)

## SG-P06-R01F2 independent closure

| Finding | Current disposition | Independent result |
| --- | --- | --- |
| T01-01 | **Independently closed.** | The focused navigation replay matched the original corrected receipt byte for byte. Keyboard, pointer, mobile, history and delayed historical focus passed. |
| T01-02 | **Independently closed.** | Pending, success, scoped failures and Refresh recovery passed. Recovery retained the selected audit and its identical 68-criterion export. Same-grant revocation withdrew protected records in both response orders. |
| R01R1-01 | **Independently closed · Medium.** | The preserved R01 export reproduced both same-grant failures. F1 withdrew or withheld the audit, rejected restoration by a buffered 200 and preserved a reauthorized audit after a prior-grant 403. |

The combined R01 candidate is ready for a controlled component PR. No new material defect was confirmed in this review. [Closure report](../debug-improve/SG-P06-R01F2.md)
