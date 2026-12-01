# Phase 04 | BUILD | SG-05I | Remediation Round 2

## Baseline and scope

Started on `feat/sg-05i-integrated-workflow` at `d2f5c01d78a609f4ea8671aa77790f8de8bb3cef` with the existing SG-05I implementation, Round 1 fixes and independent review evidence in the working tree. This round addresses R1-01 (P2), the sole remaining finding. [Independent re-review](../review/SG-05I-re-review.md) · [Round 1 evidence](SG-05I-remediation.md)

On 2026-12-01 (Asia/Calcutta), execution `SG-05I-20261201-05` used session `01a22f4b-2534-73a2-851d-1201bca9a93a`. The owner confirmed **GPT-6.2 Sol / Medium**. Medium effort fits the bounded navigation and browser correction. The existing mapping is P04/build, remediation/default/contemporaneous. Model duration, usage and cost were unavailable.

## R1-01 reproduction and fix

Before changing production code, staged A and B with the same criterion ID and different expectations. A fresh Chrome 158.0.8127.37 tab opened the original Requirements bookmark with A's last baseline character removed. The header showed B, the fragment was rewritten to B and staging was enabled. The parser had collapsed an absent parameter and malformed explicit requests into the same null value. The current-view request and response publication then treated the bad link as normal unpinned navigation.

The parser now distinguishes a missing parameter, a malformed explicit query and a syntactically valid ID. It sends only valid IDs or the deliberate default to the existing view adapter. Revision-dependent views and actions require a matching resolved snapshot. Stage links preserve malformed query text, and scoped failures preserve the requested URL. The existing backend selection, current-parent and revision-bound mutation rules remain authoritative.

| Selection or transition | Expected behavior |
| --- | --- |
| Truncated, empty or duplicated explicit baseline | Selection error, original query retained, no scoped fetch or mutation controls. |
| Unknown 64-character ID | The backend rejects the selection, the browser identifies the requested ID, and the URL and unavailable controls remain in place. |
| Valid historical ID | The historical baseline stays pinned and staging is disabled. |
| Valid current ID or missing parameter | The current view opens when authorized by the existing controlled contract. |
| Deliberate recovery or valid bookmark | An explicit choice can resolve the selection. Back can return to the unresolved entry. |
| Refresh, Back/Forward and response from an earlier scope | The selected URL retains its semantics. A held response cannot replace an unresolved selection. |
| Direct mismatched mutation | The existing backend rejects a historical parent and a mutation against the historical baseline. |

Changed frontend files are `frontend/components/workflow.mjs`, `Elements.jsx` and `Workspace.jsx`. Regression coverage is in `frontend/checks/workflow.test.mjs` and `tests/test_workspace_browser.py`. The independent driver, review documents and original screenshots are preserved.

## Verification

| Check | Result |
| --- | --- |
| Original R1-01 Chrome reproduction | Replayed the same fresh tab and truncated A bookmark on Chrome 158.0.8127.37. The selection alert appeared, the exact requested URL stayed in place, and neither B's header nor staging controls appeared. |
| Complete Python discovery | `python -B -m unittest discover -s tests` passed **193/193, zero skips** with both browser variables set to the installed Chrome executable. The increase from 192 is one Playwright regression covering invalid, unknown, duplicate, historical, current and unpinned selection, deliberate recovery, refresh, Back/Forward, delayed responses and direct mismatched writes. Discovery includes all eight Playwright checks, the 18 protected-route denial combinations and all 16 report-generator tests. |
| Nine original findings | Existing regressions, including the P1 clarification and assertion-integrity sequences, passed. The preserved Chrome driver also replayed the original clarification, history, source, export and session actions. It observed an empty inherited rationale, disabled historical staging, Back returning A, verified verdict after export, and a passing local-session oracle. |
| Driver compatibility | The original driver file and review evidence stayed intact. The replay narrowed the literal-markup locator to exact text in memory and explicitly reopened current for the long-source continuation after asserting historical staging was disabled. Scratch screenshots were written under `.ruff_cache/sg05i-round2`. |
| Frontend | 5/5 Node checks passed. Strict TypeScript checks passed for `workflow.mjs` and `controlled-client.mjs`. Scoped Ruff passed for the changed Python test. |
| Exports and packaging | `npm run build`, `build:hosted` and `build:controlled` succeeded. Each export contained 15 files. Only Local Engineering included the session route and only the controlled export included the fixture transport. All three excluded the checked protected-route, provider, fixture and private metadata markers. |
| Requirements and model evidence | All 53 P0 mapping IDs matched the catalog and original test plan. The document validator passed. `python -B -m scripts.generate_model_report` validated 52 ledger records. Canonical, public and all three exported metrics matched byte for byte, SHA-256 `88260dad308a2d2f0213b40a28120eb21714db664983d86bddf447657452f80f`. |

Windows Chrome IPC and the existing synthetic loopback tests used scoped execution approval. Backend dependencies, store behavior and activation conditions are unchanged. The work verifies controlled navigation and local static packaging. Durable product reopen, protected product workflows, the original P0 acceptance run and Vercel deployment remain outside this round.

**Remediation COMPLETE. Targeted independent closure verification READY.** SG-05I product implementation remains **PARTIAL** and P0 acceptance **NOT READY**. Live AI dispatch and runner execution remain **BLOCKED**. D01–D12 remain open.

Evidence changed in this report, `EVIDENCE_INDEX.md`, `models/MODEL_USAGE.csv`, `models/MODEL_REPORT.md`, `models/MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json`. `PLANS.md` records the handoff.
