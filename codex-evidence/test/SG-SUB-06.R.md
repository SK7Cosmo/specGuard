# Phase 05 | TEST | SG-SUB-06.R-20261217-01 | Independent Dashboard Review and Closure

**Approved for pull request preparation.** No material findings remain for the frozen SG-SUB-06 dashboard candidate. The owner is authorized to apply the review-tracking patch, stage the reviewed changes and review record, commit, push, and open the pull request. Merge requires the owner's visual acceptance and successful GitHub Actions Engineering verification of the submitted revision. Verify the workflow checkout SHA, all three exact-byte analytics comparisons, and the corresponding `specguard-engineering-verification` artifact. Live Vercel verification remains assigned to SG-SUB-07.

## Candidate integrity

HEAD, local `main`, and the local `origin/main` ref resolved to `0112f4d61ad9bf2d8713d9d6b18c2e2685d13327`. The checked-out branch was `codex/sg-sub-06-model-analytics`, with an empty index. Independently recomputed manifest SHA-256 `2b523b53453eee5a4d06208824665043e0a92d6653a0a8b3521dfa1506431658` and matched all 23 raw file hashes. The manifest plus its 23 entries accounted for the entire original working-tree diff. The changes cover the dashboard, the two exact local routes, tests, analytics and evidence, with prerequisite PR #31 status updates in the documentation. The baseline commit records the PR #31 merge. No unrelated implementation changes were found. `git diff --check` passed. [Implementation checkpoint](../implement/SG-SUB-06.md) · [Candidate manifest](../implement/SG-SUB-06/candidate.sha256)

## Independent analytics reconciliation

| Measure | Verified |
| --- | ---: |
| Executions / distinct tasks / known platform sessions | 159 / 124 / 83 |
| Records with / without a session ID | 142 / 17 |
| Contemporaneous / retrospective | 157 / 2 |
| Lifecycle phases represented | 7 of 8 |
| P01 through P08 execution counts | 3, 8, 8, 94, 18, 26, 0, 2 |
| Sol / Astra / Luna / unavailable | 130 / 14 / 13 / 2 |
| Medium / high / extra high / unavailable | 53 / 101 / 2 / 3 |
| Complete / partial / blocked execution outcomes | 136 / 20 / 3 |

An independent CSV and YAML projection matched the complete JSON object, including all recorded model labels, activity and mode distributions, outcomes, escalation, coverage, measurements, both phase cross-tabs, and all 159 ordered public timeline records. The corresponding Markdown counts, matrices, escalation and resource tables matched. Every one of the 158 historical records and its metadata was preserved as an exact byte prefix. The sole new record, `SG-SUB-06-20261217-01`, has a new execution, task and session ID. Its P04 classification, baseline, model, effort, and scope agree with the implementation checkpoint and observed candidate. Generic model labels retain their recorded version uncertainty.

The canonical JSON and public asset matched byte for byte. Both JSON copies and the Markdown were LF and reproduced exactly with Python hash seeds 19 and 61. The generator, pinned LF attributes and GitHub Actions exact-byte gate matched the baseline. The public projection contains no raw execution IDs, session IDs, notes or private task request text. The three exports carry the identical analytics asset and exclude the source ledger. [Analytics methodology](../models/ANALYTICS.md)

## Dashboard and profile verification

Reviewed the four supplied screenshots and freshly built exports in Chromium. The heading, KPI cards, phase buttons and same-origin workspace navigation were readable at desktop and mobile widths. The tables retain headers and use focusable horizontal scroll regions at narrow widths. The phase buttons were keyboard-operable, and the timeline's day selector gives keyboard access to the values shown in bar tooltips. The chart legends and counts identify the series, and the separate daily and cumulative scales are disclosed. Direct entry, return navigation, skip link, fallbacks for unavailable/invalid responses and the Local Engineering route boundary passed focused browser checks.

The dashboard exposes all eight canonical phases, including Deploy at zero, and treats milestone progression as unavailable. Each phase description traces to the checkpoint cited in the implementation record. Outcomes concern historical executions. Metadata distinguishes missing measurements from zero and keeps known sessions at the full-ledger scope. The methodology and page scope identify Codex development activity separately from SpecGuard runtime inference.

Compared all daily and cumulative values from November 24 through December 17 against the raw ledger, including zero days and the deterministic within-day sequence. An independent combination of task search, Build, Sol, review and inclusive dates returned 13 executions, including 10 high-effort records (76.9%). Additional outcome filters matched the independently selected rows. Combining those filters with Deploy returned zero, and reset restored 159. Empty date-range results, inverted-date feedback, matching denominators and explorer order were exercised. [Phase sources and supplied screenshots](../implement/SG-SUB-06.md)

Fresh Local Engineering, Controlled and Hosted Demo builds passed in a disposable candidate export. The real static Hosted Demo served the dashboard at 1440, 390 and 320 pixels with ten same-origin GETs at each width, zero protected API requests and no page-wide horizontal overflow. Hosted analytics require the static export and its generated asset. README, plan, registry, index, methodology and checkpoint agree on the generation process and profile boundaries. No live Vercel deployment or verification occurred.

## Regression evidence

- Python 3.12.7, Node 26.3.0, Next.js 16.4.6, local Chromium, and the existing locked dependencies were used in a disposable Windows tree. The independent runs passed 17 model-report tests, 13 frontend tests, four dashboard browser cases, three profile builds, and the real static-server check.
- The retained Python log contains 293 passing cases, one executed TLS case error, one TLS class setup error and 32 skips. The two Chromium logs account for 26 and three passing cases. The original checkpoint records 13 frontend passes, independently reproduced by `npm.cmd test --prefix frontend`.
- Both TLS errors occurred during certificate generation with the fallback Git MSYS OpenSSL, before the transport assertions ran. With Git MinGW OpenSSL 3.5.5 selected as in CI, the two previously omitted standard-transport tests and the previously errored Local AI test all passed on independent replay. This reconciles 293 + 29 + 3 = 325 passing Python and Chromium cases. The three owner-provisioned Loan API cases retained their existing skip reasons on replay. Their fixtures and gate conditions match the baseline.

## Nonblocking observations and tracking

- The client accepts a hand-edited schema v2 snapshot with the zero-count Deploy row removed. The validated generator always emits all eight phases in canonical order, and the exact-byte gate covers the checked-in asset. The reviewed asset and all three exports showed all eight phases. Ordinary HTTP failure, invalid JSON and unsupported-schema fallbacks passed.
- The evidence index still carries an earlier SG-SUB-05 sentence describing PR #31's merge checks as pending. The next entry records the owner-confirmed success and merge, which the baseline commit corroborates.

Review execution used owner-confirmed `Sol` at `medium` effort for the focused cross-profile review. Codex reported session `01a2833b-84cf-7910-b7eb-9fd12c77ccfc` via `CODEX_THREAD_ID`. The record maps to P05 `test`, activity `review`, origin `contemporaneous`, and execution mode `unavailable`. Duration, tokens, resource consumption, and cost were unavailable.

The separate `build/sg-sub-06-r-review/review-tracking.patch` has SHA-256 `9ce4ec5c69751676b079b4875b31e59e74349628e397b647de9c4821b62de035`. It contains only the evidence index, registry, ledger, generated report, and two generated metrics copies. It passed `git apply --whitespace=error --check` on the worktree and applied byte-for-byte in scratch with the existing LF attributes and `core.autocrlf=true`. After application, two independent regeneration runs and all 17 report tests passed. The resulting snapshot includes 160 executions, 125 distinct tasks and 84 known platform sessions. This review checkpoint is the only new repository path outside the ignored review scratch directory. The frozen candidate remains unstaged. No commit, push, pull request, or merge was performed.
