# Phase 04 | BUILD | SG-05I-G9F | Targeted Offline Gap Remediation

**PARTIAL.** The interrupted protected report import has an operation-specific recovery record and can be retried with the original request. The two Git criteria remain partial because this session could not start independent Windows process tracing and the existing Linux environment lacks an applicable tracing setup. D01–D12 remain OPEN. Formal P0 acceptance is pending.

## Entry verification

December 4, 2026 (Asia/Calcutta). The worktree is `feat/sg-05i-g9-offline-verification` at `530b94c224b36ca4055328a92e0896c86c7cc95b`, matching local `main` and its merge base. The index was empty. The eight modified and three untracked entry files matched the G9 changed-file inventory. The G9 case matrix matched its recorded SHA-256 `7722353f73c2552ad109fa1f17ca2bcab62fb897ce88ffe3732a7acbe839bacb`. Reviewed G8 records, requirements and traceability remained present. G9's preflight established the remote relationship. G9F's entry checks used local refs and bytes. [G9 report](SG-05I-G9.md) · [G9 matrix](SG-05I-G9-reconciliation.csv) · [G8C3](../review/SG-05I-G8C3.md)

Task `SG-05I-G9F`, execution `SG-05I-G9F-20261204-01`, session `01a240e4-a7ca-7b01-99ca-c0dbaf20d28c`. The developer confirmed GPT-6.2 Sol / High and authorized a scoped Windows trace preflight and synthetic loopback/browser IPC. High effort fits the crash-consistency change, browser retry validation and independent trace assessment. Registry `P04 / build / remediation / default / contemporaneous`. Whole-task duration, tokens and cost were unavailable.

## Canonical cases

Each original test-plan case has the same ID as its criterion. G9F preserves all 68 mappings and uses the original conditions for disposition. [Test plan](../../docs/TEST_PLAN.md#p0-acceptance-cases) · [Canonical requirements](../../docs/REQUIREMENTS.yaml) · [Traceability](../../docs/architecture/SG-04A-architecture-traceability.csv)

| Requirement and mapped case | Original condition | G9F |
|---|---|---|
| SG-R032 / SG-R032-AC01 | Refuse the relative escape, symbolic link and submodule reference, and keep the outside sentinel contents out of the audit. | Partial. The Windows Git child and applicable descendants still need independent filesystem observation. |
| SG-R032 / SG-R032-AC02 | Reject separate missing or malformed snapshots before activation with the affected object and a reason. Preserve source, prevent external retrieval and reopen the earlier audit and evidence. | Partial. The relevant Git child and descendant connection attempts and results still need independent observation. |
| SG-R036 / SG-R036-AC01 | Interrupt a check after evidence import and link review. Reopen earlier results and reviewed links with a reason for the failed step and retry without duplication. | Observed at the protected report-import boundary. Real runner recovery remains in G11. |

## Git child filesystem and network observation

`Get-Command` located WPR, Logman, Tracerpt, PktMon and WSL. The command lookup resolved neither Process Monitor nor `strace`. `wpr.exe -status` reported no active capture. `logman.exe query providers` resolved `Microsoft-Windows-Kernel-File`, `Microsoft-Windows-Kernel-Process`, `Microsoft-Windows-Kernel-Network` and `Microsoft-Windows-Winsock-AFD`. Provider registration is a preflight result. A non-administrator token was confirmed both in AppContainer and after the scoped execution approval. The authorized ETW activation probe ran `logman.exe start SpecGuard-G9F-Probe-01a240e4 -p {22FB2CD6-0E7B-422B-A0C7-2FAD1FD0E716} 0x10 0x4 -o <scratch>/trace-access-probe.etl -ets`. Windows returned `0x80070005 Access is denied` and requested an administrator. No trace session or evidence artifact was produced.

The automatic approval service initially returned a usage-limit rejection for the read-only WSL inventory. After continuation, the retry passed. `wsl.exe --list --verbose` showed an existing Ubuntu WSL2 distribution. An authorized tool inventory found Python 3.14.4 and native Git 2.53.0, with no `strace`, native Node or Python `pip`. This lacks the candidate's Windows Git/Node/browser topology and an existing Linux tracer. The inventory did not install tools or configure a new tracing environment.

The G9 fixture regression still rejects the committed link references and three invalid object variants, verifies the diagnostic object identity, compares source hashes and reopens the earlier evidence. Those results do not cover independent child file or network activity. Observer-positive activity, prohibited sentinel-access controls, connection attempts and successes are all unmeasured in G9F. No trace result is inferred from arguments, disabled protocols or exit codes. [Preserved G9 probes](../../tests/test_g9_offline.py)

An approved disposable Windows VM with the checked Git binary and an administrator or delegated capture token is the direct next environment. Record process start and exit, parent PID and start identity to join actual Git descendants, including any helpers. File capture needs path/open/read/write and return status, with a populated synthetic submodule and an outside sentinel. Confirm a known permitted pinned object read and an explicit harmless read of the outside sentinel on a separate trusted control process before the actual refusal runs. Compare the source digests and distinguish out-of-scope reads from routine executable, config and object-store reads. Network capture needs attributable socket/connect attempts, status and delivery, using TCP and AFD or verified equivalent events plus an authorized loopback listener. Use a real connection from a trusted control and a refused loopback connection from a known descendant. Compare connect attempts with receiver arrivals and exclude them during the candidate's separate malformed-object runs. Retain process join, exact fixture pins, scope, filter, lost-event counts and a sanitized trace extract. Any inability to see the controls or bound dropped events keeps the corresponding criterion partial.

## Interrupted report recovery

### Reproduction and cause

The unchanged G8 crash test replayed the exact old sequence using a pinned fixture, earlier JUnit evidence, a confirmed route link and a second report interrupted at `_before_commit` by process exit 79. Earlier evidence survived and retry published once. The same fault applied through the protected UI reproduced the G9 gap on the frozen baseline. Chrome submitted `pending.xml`, observed the dropped connection, and opened a new service process. Earlier evidence and its export survived, but the recovery region was absent. The baseline assertions first needed corrections for the Evidence Vault navigation label, Playwright's request routing callback, and the extra route-announcer alert. `recovery-red-proof.log` records the final reproduction at the missing recovery region. [G8 regression](../../tests/test_g8_offline.py) · [Browser and persistence oracle](../../tests/test_g9f_recovery.py)

The report write, artifact, graph and ordinary idempotency receipt commit together. A crash before commit correctly rolls all of them back. Previously there was no earlier durable record marking that this report had started.

### Remediation and controls

The authenticated report endpoint records a bounded intent in the existing SQLite `operations` table after checking session, current baseline and revision. It stores the existing keyed request binding, original scope and a screened display name. The raw report, bearer value and exceptions are excluded from the recovery record and its response. The core write and replay receipt stay atomic. A completed ordinary request clears its temporary intent. If a crash leaves the intent behind, the reopened Evidence Vault shows its reference, original report name and the reason that no result was recorded. A matching committed receipt identifies a completed import even if its response was lost. An exact successful retry changes the display to `Result recorded` under the same reference. The audit export schema is unchanged. [Protected endpoint](../../specguard/app.py) · [Recovery implementation](../../specguard/local_report_recovery.py) · [Evidence Vault UI](../../frontend/components/Workspace.jsx)

The focused browser and persistence check uses actual process exit and a new authenticated service. It checks byte-equal prior export, unchanged graph and artifacts across rollback, and exactly one durable matching intent. The page shows the same reference and reason after reload. Unauthenticated reads and retries fail, changed input with the same key is rejected, an unrelated stale write creates no recovery entry, and two identical replays return the already recorded report. The browser retry resubmits the exact bytes and key. SQLite retains one committed retry receipt and one new artifact, passes integrity checking, and keeps the earlier reviewed link. The original G8 direct transaction test remains the rollback and backup control.

The intent records that no result has been committed. It does not infer a process exit cause from storage or replay a saved upload. Retry requires the original file, exact request and current version. The metadata uses the existing private SQLite, WAL, backup and operation limits, with one slot reserved for a completion receipt. Durable recovery records consume slots in the existing operation budget. Generalized stage, AI, and runner recovery remain outside the report-import change. [Approved SQLite boundary](../../docs/adr/SG-05I-G4B-sqlite-artifacts.md)

## Evidence reconciliation

| BUILD disposition | G9 | G9F |
|---|---:|---:|
| Observed offline criteria | 37 | 38 |
| Partial offline criteria | 3 | 2 |
| Externally blocked criteria | 13 | 13 |
| Offline scenario rehearsals | 3 | 3 |
| Externally blocked scenarios | 2 | 2 |

The three-row update applies to the byte-preserved 58-row G9 matrix. SG-R036-AC01 is the sole transition. Every criterion and scenario keeps formal acceptance `pending`. [Disposition update](SG-05I-G9F-reconciliation.csv)

## Regression and packaging

Candidate and preserved checks use `build/g9f-01a240e4`, a Git-archive copy with exact reviewed pins and the relevant G9/G9F files overlaid, installed dependency copies, scratch Git and SQLite data, terminal-only bootstrap and synthetic IPv4 loopback. Browser configuration sets both `SPECGUARD_WORKSPACE_BROWSER` and `SPECGUARD_TEST_BROWSER` to Chrome, and `SPECGUARD_TEST_BROWSER_VERSION=158.0.8127.107`. The G9 skip came from setting only the first of those variables. Python 3.12.7, Node 26.3.0, Git 2.53.0.windows.2, Playwright 1.65.2 and TypeScript 5.9.3 were used. The static files and all logs are in the disposable copy. Live Vercel behavior remains outstanding.

| Check and command | Result |
|---|---|
| `python -u -E -s -B -m unittest discover -s tests -p test_g9f_recovery.py -v` | The frozen-baseline browser reached the expected missing-region failure after the exact injected crash. The candidate focused replay passed. The final full suite repeats it with added raw SQLite intent assertions, unauthorized retry checks and a completed-state reload. |
| `python -u -E -s -B -m unittest discover -s tests -p test_g9_offline.py -v` | Preserved G9 checks passed 5/5 in the focused replay and are included in full-suite totals. |
| `python -u -E -s -B -m unittest discover -s tests -v` | 266 distinct checks passed in 285.717 s, with zero failures and zero skips. This includes the unchanged crash/backup check, five G9 tests, one new G9F test, and 19 Playwright cases across the local, controlled and hosted profiles. The formerly skipped ingress browser case passed in this run. The focused replays are reported separately and do not increase this count. |
| `python -u -E -s -B codex-evidence/review/sg05i_<group>_checks.py -v` | G4A 11, G4C 3, G5C2 6, G5C3 1 and G6C 3 passed, for 24 historical checks. G8R 5/5 and G8C 6/6 passed. G8C validated fresh approved-case and browser observations using `SPECGUARD_G8F_CASE_RECEIPT` and `SPECGUARD_G8F_BROWSER_RECEIPT`. |
| `python -u -I -B codex-evidence/review/sg05i_g8c2_checks.py Closure -v` | 4/4, including 58 individual observation mutations and coordinated substitution, partial-promotion and reviewed-update controls. |
| `python -u -I -B codex-evidence/review/sg05i_g8c3_checkout.py` | The no-attributes checkout was rejected. With candidate attributes, all four raw pins survived all three checkout modes and all 15 mutations were rejected. The separate `sg05i_g8c2_checks.py CheckoutRepro -v` exited 1 at its expected historical byte-inequality premise. |
| `npm.cmd test --prefix frontend` and `node specguard/_static/node_modules/typescript/lib/tsc.js --noEmit --allowJs --checkJs --strict --target ES2022 --module NodeNext --moduleResolution NodeNext --lib ES2022,DOM,DOM.Iterable` | 5/5 frontend tests and strict checks for `frontend/components/workflow.mjs`, `local-client.mjs` and `controlled-client.mjs`. |
| `npm.cmd run build --prefix frontend`, `npm.cmd run build:controlled --prefix frontend`, `npm.cmd run build:hosted --prefix frontend` | All three profiles passed against the regenerated ledger. Each emitted 15 files and nine resolved HTML assets. |
| `python -I -B codex-evidence/implement/sg05i_g7_check_manifest.py` and `python -I -B experiments/sg04r/validate_documents.py` | 54 requirements, all 68 case mappings, 53 P0 criteria, five scenarios, 12 open gates and 358 local document links. A checkout-level historical documentation hash needed the exact worktree copy overlaid on the archive before the document check passed. The repository evidence was left intact. |
| Independent matrix join | All 58 original IDs, register gates and formal pending states match G7. The original G9 matrix, report and five targeted tests match their entry hashes. The three-row delta joins to the exact G9 rows and contains one promotion. Delta SHA-256 `90ae37babcaa9da49f100691964a6f2268be533ca9e892c8d44a04419a32f6c9`. |
| `python -E -s -B -m scripts.generate_model_report` and `python -E -s -B -m unittest discover -s tests -p test_generate_model_report.py -v` | Ledger validated, report and metrics regenerated, 16/16 generator checks. The distinct full-suite count also includes those cases. |
| `python -I -B codex-evidence/implement/sg05i_g8_verify.py --exports` and independent public content scan | Zero Hosted Demo matches for 154 preserved protected markers and zero matches in the additional scan for 41 fresh receipt identifiers and seven named markers. The recovery UI is present in Local Engineering and absent from both controlled and hosted bundles. Both tracked metrics files and all three exported assets match SHA-256 `11170d1dcedd79239d45b3a7c8644902c500a374883335b3ce2747eb38b725cb`. |
| Ruff and `git diff --check` | Passed. Git emitted expected LF-to-CRLF warnings for regenerated analytics files. Workspace HEAD and index stayed at entry. |

## Changed files and review readiness

- Added `specguard/local_report_recovery.py` and `tests/test_g9f_recovery.py`. Updated `specguard/app.py` and `frontend/components/Workspace.jsx`.
- Added `codex-evidence/implement/SG-05I-G9F.md` and `codex-evidence/implement/SG-05I-G9F-reconciliation.csv`. Updated `PLANS.md`, `docs/design/SG-05I-G1-p0-gap-matrix.md`, `codex-evidence/EVIDENCE_INDEX.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml` and `codex-evidence/models/MODEL_USAGE.csv`.
- Regenerated `codex-evidence/models/MODEL_REPORT.md`, `codex-evidence/models/MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json`. All three static profiles were built in the scratch copy. G9's report, matrix and targeted test remain intact.

The combined G9 and G9F worktree is available for independent review of the recovery change and evidence. The two unmet Git observations prevent a whole-milestone closure recommendation. All mandatory gates remain open and live Groq and real isolated runner execution remain disabled. Git writes for synthetic fixtures and the checkout controls were confined to disposable repositories. The project index remained empty and its refs and remote state were preserved.
