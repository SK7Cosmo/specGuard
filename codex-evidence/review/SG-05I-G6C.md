# Phase 04 | BUILD | SG-05I-G6C | Independent Runner Integration Closure

## Candidate and preserved evidence

Reviewed `feat/sg-05i-g6-runner-integration` at `59b0be152a4a55e78f14ec461379d695f3fd525d`. HEAD and merge base matched the requested G5 merge and the index was empty. Inspected the unstaged implementation and remediation, including the session and workspace state transitions, Local Engineering profile composition, apply admission and test fixtures. Verified all six normalized G6F code and test fingerprints and the four unaffected G6 fingerprints. The three modified G6 frontend files were reviewed as part of the remediation. [G6 implementation](../implement/SG-05I-G6.md) · [G6R review](SG-05I-G6R.md) · [G6F remediation](../implement/SG-05I-G6F.md)

| Preserved file | Exact SHA-256 |
| --- | --- |
| `SG-05I-G6R.md` | `3211aef1f7e3147e7e0cc3a6b96a488618fe13b0183e6c281e07802e4f8c29dc` |
| `sg05i_g6r_ui.mjs` | `b84bdae0521fd94197208008f1c5086f0f0dc0d2b462f40e2df7b296c5c1571b` |
| `sg05i_g6r_store.py` | `c929e9f8e3b50c2c9a7dc80258ef2eb30122a7c9d3aca67cf653752ae10798ea` |

The original drivers deliberately pin pre-fix code. Ran both preserved files in a disposable reconstruction of that candidate. For `local_workflow.py`, used the G5 Git blob. Reconstructed the two G6 JSX files from the baseline and original diff. All three normalized source hashes matched the original driver pins before execution. The UI driver reproduced both discovery failures and stale currency with 5 passes and 3 expected failures. The store driver reproduced ten denials, eight restores and a byte-identical 12,288-byte database before failing its zero-restore assertion. The original drivers and evidence stayed byte-identical.

## Finding dispositions

### G6R-01 · P1 · CLOSED at controlled component scope

The hydrated Local Engineering page with an authenticated staged audit withheld its specification digest, runner controls and mutation controls after each discovery fetch was interrupted separately. Healthy deliberate refresh recovered the protected view. An idle-expired session yielded 403 on navigation and reload. An earlier held successful workflow response could not restore data after that denial. In a separate review case, revoked the authorized session over genuine loopback HTTP after holding a successful status response, navigated to Evidence Vault, waited for the newer check to settle and released the old success. The prior digest and import control stayed absent and no new protected view request occurred. Reopening the pinned Capabilities route remained denied. A synthetic persisted `pageshow` event also triggered rediscovery, withheld on failure and recovered deliberately on a fresh authorized read.

Source inspection confirms each new check clears the grant, and only the latest response can publish it. The nested view is tied to that grant and baseline. The history-restoration test exercises the registered event handler using a synthetic event. Session and currency reflect the last explicit check between triggers. [Session handling](../../frontend/components/LocalSession.jsx) · [Workspace](../../frontend/components/Workspace.jsx) · [Hydrated regression](../../tests/test_g6f_browser.py) · [Independent checks](sg05i_g6c_checks.py)

### G6R-02 · P2 · CLOSED at controlled component scope

Replayed the original pinned A-to-B currency oracle against the pre-fix code. On the actual hydrated page, a second authorized tab used the same Git commit to propose and approve modified specification bytes. Navigation re-read A as historical, preserved A in the URL and kept A’s original specification digest and commit. Releasing an earlier successful view that labeled A current did not replace the historical result. Failing an explicit view refresh withheld currency, the audit digest and the runner controls. The next successful refresh recovered historical A with the same pin. The runner projection checks currency against the authoritative current ID and matches the selected baseline and commit from the same fresh view. This verifies navigation and refresh boundaries for the controlled workflow. [Cross-view regression](../../tests/test_g6f_browser.py) · [Projection and refresh](../../frontend/components/Workspace.jsx)

### G6R-03 · P2 · CLOSED at controlled component scope

Submitted all eight original authenticated unsupported apply requests and eight gathered variants sharing a retry key. All returned `422 invalid-request`. Independent spies recorded zero workflow store connections and zero graph restorations. The staged audit contained a real imported synthetic artifact. Database and any sidecar file bytes matched before and after, and both exports were byte-identical. Additional malformed-envelope checks also denied before store access. A supported non-runner revision approval succeeded in the focused regression. The ASGI receive sentinel recorded no reads on 16 dedicated requests spanning four paths and missing, valid, repeated and expired requests. An additional four direct-path checks passed with zero body reads; eight real loopback observations covered bootstrap, discovery, all four runner mutation denials, logout and the subsequent denied view.

Source inspection confirms typed name and envelope admission precede the connection, and the same operation sets govern dispatch. The application necessarily parses a bounded authenticated apply body to identify the requested operation. The dedicated runner paths reject before application body receipt. The gathered tests establish repeatability for simultaneous submissions to a single process. [Admission](../../specguard/local_workflow.py) · [HTTP boundary](../../specguard/app.py) · [Ingress regression](../../tests/test_g6f_ingress.py) · [Independent checks](sg05i_g6c_checks.py)

No new material defect was observed in the targeted closure.

## Original acceptance cases

| Criterion | Verified controlled behavior and pending original product outcome |
| --- | --- |
| SG-R016-AC01 | Existing imported artifact and export survived denied requests byte-for-byte. Actual runner provenance, timestamps, argv, environment, exit status and sanitized output remain pending. |
| SG-R031-AC01 | Hydrated authority, expiry and denial controls and pre-body ingress checks passed. The full designated D08 product authority matrix remains pending. |
| SG-R033-AC01 | The same-commit revision changed the authoritative baseline and disabled mutations remained denied. A real once-only invocation and authority at intent and launch remain pending. |
| SG-R034-AC01 | Disabled adapter and component preflight checks retain the fail-closed boundary. Real guest isolation, setup failure, teardown and absence of host fallback require platform evidence. |
| SG-R034-AC02 | Controller regressions cover simulated cleanup blocking and recovery. Actual teardown uncertainty, Linux restart block and independently verified recovery remain pending. |
| SG-R035-AC01 | Controller reports simulated limits as incomplete. Independently measured host and guest resource limits remain pending. |
| SG-R035-AC02 | Controller timeout and cleanup-proof checks remain applicable. Physical process-tree termination within its deadline, or a durable block, remains pending. |
| SG-R036-AC01 | Repeated and gathered unsupported requests retained exact evidence and export bytes. The original interrupted-run, reopen and retry sequence remains pending. |

Joined all eight IDs across the catalog, original test plan, gap matrix and G6F evidence. MVP-03 and all eight original product cases remain pending. D01–D12 remain **OPEN**. [Requirements](../../docs/REQUIREMENTS.yaml) · [Original cases](../../docs/TEST_PLAN.md) · [Gap matrix](../../docs/design/SG-05I-G1-p0-gap-matrix.md) · [Mandatory conditions](../../docs/adr/SG-03D-m3-mandatory-conditions.md)

## Commands and results

| Command or check | Observed result |
| --- | --- |
| `git --no-optional-locks status --short --branch --untracked-files=all`, `git rev-parse HEAD`, `git merge-base HEAD 59b0be152a4a55e78f14ec461379d695f3fd525d`, `git diff --cached --name-only`, `git diff --no-ext-diff`, `Get-FileHash` | Verified branch, starting baseline, empty index, actual remediation and preserved evidence. |
| `node codex-evidence/review/sg05i_g6r_ui.mjs` and `python -I -B codex-evidence/review/sg05i_g6r_store.py` in the original scratch candidate | Original UI 5 pass and 3 expected failures. Original store oracle expected zero restores and observed eight. Both exited 1 as expected. |
| `python -E -s -B codex-evidence/review/sg05i_g6c_checks.py -v` | 3/3 independent checks including 2 hydrated Chrome cases and 1 store and ingress case. |
| `python -E -s -B -m unittest discover -s tests -p test_g6f_browser.py -v` and the same command with `test_g6f_ingress.py` | Hydrated Chrome 3/3 against the final synchronized bytes, and ingress 3/3 in the isolated candidate copy. |
| `python -E -s -B -m unittest discover -s tests -q` | 238/238 passed in 151.338 seconds, zero skips, with both Chrome selectors enabled. Focused Chrome and packaging checks cover the final metrics snapshot. The first attempt began while pinned dependencies were still copying. It reported one missing JavaScript analyzer failure and seven skips. The rerun used the complete dependency copy. |
| `npm.cmd test --prefix frontend` and the installed `tsc --noEmit --allowJs --checkJs --strict --target ES2022 --module NodeNext --lib ES2022,DOM` on `workflow.mjs`, `controlled-client.mjs` and `local-client.mjs` | 5/5 frontend checks and strict client typing passed. |
| `python -E -s -B experiments/sg04r/validate_documents.py` and `git diff --check` | Catalog, traceability, five MVP cases, all 12 open gates and whitespace passed. |
| `python -E -s -B -m scripts.generate_model_report` and `python -E -s -B -m unittest discover -s tests -p test_generate_model_report.py -q` | 72 ledger records, 16/16 generator tests. Scratch regeneration matched both metrics files and the Markdown report byte-for-byte. |
| `npm.cmd run build`, `npm.cmd run build:controlled`, `npm.cmd run build:hosted` from the scratch frontend with telemetry disabled and npm offline | All three builds passed. The synchronized exports each had 15 files and eight resolved index script references. All carried the 72-record JSON with SHA-256 `8404554c8105d181fda7465b168b4fddc727d790635d823d53e5e0f1da702c36`. The final Hosted Demo scan found zero protected endpoint, bootstrap, cookie, provider-key, QEMU or private ID marker matches and no Python, source map or database files. |

Review used Python 3.12.7, Node v26.3.0 and installed Chrome 158.0.8127.107 with both browser selectors set. Product and tests were examined and run in a disposable workspace copy with synthetic pinned Git fixtures, temporary SQLite, inert runner doubles and scoped Windows IPC and loopback. All Git checks on the candidate were read-only. Guest execution and hosted runtime were outside the observed scope. A synthetic browser fixture shares its setup with the existing remediation fixture and supplies separate assertions.

## Readiness

| Decision | Verdict |
| --- | --- |
| G6 controlled component PR | **READY** for developer-controlled publication of the disabled component. |
| Real runner activation | **BLOCKED.** The production adapter, approved host and pinned guest, authority at intent and start, real containment and independent teardown and artifact provenance remain outstanding. |
| Product P0 acceptance | **NOT READY.** The eight original cases and MVP-03 remain pending, with D01–D12 OPEN. |

G5 controlled HTTPS remains separately gated. The frozen Windows Proactor sender and harness, two fixed synthetic receivers, CA, enforced egress, exact-wire oracle, independent observation and evidence handling still require approval and wire evidence. Live provider activation requires its own decision. Static exports establish packaging behavior only. [G5 component closure](SG-05I-G5C3.md) · [Controlled HTTPS protocol](../../docs/design/SG-05I-G5-https-verification.md)

## Proposed manual publication commands

Run from the verified feature branch after reviewing the staged diff. The commands below are for the developer.

```powershell
git status --short --branch
git diff --check
git add -- PLANS.md codex-evidence/EVIDENCE_INDEX.md codex-evidence/models/LIFECYCLE_REGISTRY.yaml codex-evidence/models/MODEL_USAGE.csv codex-evidence/models/MODEL_REPORT.md codex-evidence/models/MODEL_METRICS.json docs/design/SG-05I-G1-p0-gap-matrix.md frontend/public/analytics/model-metrics.json
git add -- frontend/components/LocalSession.jsx frontend/components/Workspace.jsx frontend/pages/index.jsx specguard/local_audit.py specguard/local_workflow.py tests/test_local_workflow.py tests/test_local_workflow_browser.py tests/test_runner.py tests/test_g6f_browser.py tests/test_g6f_ingress.py
git add -- codex-evidence/implement/SG-05I-G6.md codex-evidence/implement/SG-05I-G6F.md codex-evidence/review/SG-05I-G6R.md codex-evidence/review/sg05i_g6r_ui.mjs codex-evidence/review/sg05i_g6r_store.py codex-evidence/review/SG-05I-G6C.md codex-evidence/review/sg05i_g6c_checks.py
git diff --cached --check
git diff --cached
git commit -m "feat: integrate disabled runner availability"
git push -u origin feat/sg-05i-g6-runner-integration
gh pr create --base main --head feat/sg-05i-g6-runner-integration --fill
```

## Tracking

Execution `SG-05I-G6C-20261203-01`, observed session `01a2372f-8590-7762-8205-130eb08c568b`, December 3, 2026 in Asia/Calcutta. Classification `P04 / build / review / default / contemporaneous`. The developer confirmed GPT-6.2 Sol / High for the targeted review across browser authority, revision freshness and store admission. Duration, tokens and cost are unavailable.

Tracking updates include this closure record and independent driver, the plan, evidence index, gap matrix, lifecycle registry, ledger, generated report and both tracked metrics files. Product source and existing evidence bytes were preserved.
