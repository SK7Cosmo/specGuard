# Phase 06 | DEBUG & IMPROVE | SG-SUB-02A — Bounded Submission Candidate Corrections

December 13, 2026, Asia/Calcutta. Desktop reported `gpt-6.2-sol` at `medium` for the bounded cross-profile and frozen-input corrections. Session `01a26eac-349f-7d13-8c22-5eaf3ae18728`, execution `01a26eac-36ab-7270-956f-2613f5b48e56`. Registry classification `P06 / debug_improve / remediation / unavailable / contemporaneous`. The owner authorized the two required corrections and a presentation-only Hosted Demo change. Scoped ordinary-user Windows IPC and loopback allowed the synthetic browser replay after the default sandbox run stalled.

## Candidate and corrections

- Branch `codex/sg-sub-01-sample-audit`, starting commit `181bd179cdd72482e7dcc4d86fe384b683d2a607`. SG-SUB-02 reviewed source SHA-256 `c5351a6668262bae1ee87a836274bf0d1df404bc67b02037629ef58920acc32d`. Before remediation, all 15 product and test changes matched the prior receipt byte-for-byte. The working copy with the independent review layer had SHA-256 `363a73a94f15f24779cadd8faa165d72dc421f9b669fb5288e7c9bc23887a94e`. [Prior findings](../test/SG-SUB-02.md) · [Corrected candidate and export identities](SG-SUB-02A-candidate.json)
- **SUB02-01.** The historical tests obtained verifier inputs from the live source tree. The candidate's normalized `local_workflow.py` digest differed from the original pin. Before correction, the isolated candidate reproduced 12 failures across four of the seven historical methods. The original seven methods also passed on a clean archive of the starting Git commit. The corrected tests archive that commit and use it as the verifier input root. All seven methods then passed, including the checks for forged claims, missing and altered receipts, scenario oracle mutations, and checkout behavior under three Git newline configurations. The reviewed contract, verifier, matrix, oracles, digests, expected outcomes and original SG-SUB-02 failure evidence remain byte-identical. Current product tests still run against the corrected source copy.
- **SUB02-02.** The import button and review suggestions used matched acquisition reference alone. The isolated browser reproduced both defects using `distinct-report.xml`, whose raw SHA-256 is `10946450dc1f4f4916c40d665d2a6ab93f917601d1b9eba5cf451947b98459bc`. The UI now matches current report freshness, exact source name, canonical stored artifact digest, and matched origin commit, specification and acquisition reference. The expected digest uses the same sanitized JUnit encoding as the vault. The control still imports with matched origin. The correction affects the sample affordances and preserves report admission and verdict evaluation.
- **SUB02-03.** Hosted Overview shows **Saved sample**. The other audit stages link directly to the saved sample and move keyboard focus to it. The sample retains its disclosure that test execution, report import and live verification are unavailable. The approved public projection remains SHA-256 `9b7a70c3555af9a0c7989dbfa52bceefefeb530bffb6da23dca1ed9c3c33e21b`. The emitted Hosted Demo contained one projection with all approved values.

## Reproduction and verification

Run from a disposable copy with the locked `.venv` Python, installed Node dependencies and a dedicated scratch filesystem for Git, SQLite, terminal grants and Chrome. The browser runs used loopback and local assets. Builds were offline with Next telemetry disabled and ambient provider credentials and proxies cleared. No runtime dependencies changed. A source copy without `.git` uses `SPECGUARD_HISTORY_REPO` to locate an existing history containing the pinned commit. The historical group requires Git and the pinned object and fails openly when the object is unavailable. The checkout test creates and mutates only its own temporary repositories.

```powershell
$env:SPECGUARD_HISTORY_REPO = '<checkout with 181bd179cdd72482e7dcc4d86fe384b683d2a607>'
$env:SPECGUARD_WORKSPACE_BROWSER = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$env:SPECGUARD_TEST_BROWSER = $env:SPECGUARD_WORKSPACE_BROWSER
$env:SPECGUARD_TEST_BROWSER_VERSION = '158.0.8127.108'
$run = 'import sys, unittest; sys.path.insert(0, "tests"); unittest.main(module=None)'
python -u -E -s -B -c $run -v test_g8f2_observations test_g8f3_checkout test_g8f_handoff
python -u -E -s -B -m unittest discover -s tests -p test_local_workflow_browser.py -k test_distinct_report -v
python -m scripts.generate_model_report
python -u -E -s -B -m unittest discover -s tests -p test_generate_model_report.py -v
npm.cmd test --prefix frontend
node specguard/_static/node_modules/typescript/lib/tsc.js --noEmit --allowJs --checkJs --strict --target ES2022 --module NodeNext --moduleResolution NodeNext --lib ES2022,DOM,DOM.Iterable frontend/components/workflow.mjs frontend/components/controlled-client.mjs frontend/components/local-client.mjs frontend/components/github-client.mjs
npm.cmd run build --prefix frontend
npm.cmd run build:controlled --prefix frontend
npm.cmd run build:hosted --prefix frontend
python -u -E -s -B -m unittest discover -s tests -v
python -I -B -c "from runpy import run_path; run_path('codex-evidence/implement/sg05i_g8_verify.py')['verify_exports']()"
python -u -E -s -B codex-evidence/review/sg05i_g4a_checks.py -v IndependentChecks.test_independent_mvp04_origin_conflict_and_scope_export IndependentChecks.test_independent_mvp05_case_links_to_three_mapped_failures
```

Full discovery passed all 312 methods, including all seven historical methods, the distinct-report control, and the prepared audit through an authenticated restart and JSON export. The distinct report retained matched origin, offered empty review fields, left the authored import button available and kept all three criteria unresolved. The authored report showed suggestions and hid its duplicate import control. After explicit reviews the export retained one failed, one verified and one unresolved criterion. The approved discount case retained `no-result`.

The served export exercised all seven return links and all three recorded states at 1440 and 390 CSS pixels. Each viewport made nine first-party GETs for the document and its assets. The static scan found zero matches for 246 protected markers. Local, controlled and hosted exports each emitted 15 files and carried identical generated metrics. Eight frontend checks, strict type checking, 17 generator tests and the two independent G4A tests passed. The ledger and public mirror record 133 executions and 103 distinct tasks. The governing-document validator confirmed 54 requirements, 68 criteria, 53 P0 criteria, five scenarios and all twelve mandatory conditions open.

The corrected source and evidence input SHA-256 is `b77d3c1f7eb0e93ba0fe5e2ab27f28eb5d07e6d2806c76b0a2c1c8f0a1ca1f4e` across 628 files. The receipt excludes the two checkpoint files to identify the tested inputs and lists the 17-file remediation delta, the full static export inventories and transcript hashes. The two checkpoint files bring the remediation inventory to 19 files.

## Independent closure and owner walkthrough

1. Recompute the corrected candidate digest using the receipt and replay the historical group and the distinct report control. Confirm the reviewed fixture pins and approved public sample digest. Review the candidate delta against the SG-SUB-02 findings.
2. Follow [the README's Local Engineering setup](../../README.md#open-the-prepared-sample-audit). Start a session with the terminal code, stage the sample, confirm the inclusive discount 100 rule, approve the discount case and link `test_discount`. Import the authored JUnit in Evidence Vault and record the two suggested reviews after checking the pinned assertions. The records field should be failed, export readiness verified and the discount criterion unresolved. Stop the process, restart with the same profile, obtain a fresh code and download the JSON from Overview. Inspect the pinned baseline, report origin and linked evidence references.
3. Build Hosted Demo and serve `frontend/out-hosted` on IPv4 loopback, for example `python -m http.server 8765 --bind 127.0.0.1 --directory frontend/out-hosted`. Switch among the three saved states. Open Evidence Vault, return via **Open saved sample audit** using the keyboard, and follow a verdict to its saved observation. Check the live-operation disclosure at desktop and mobile widths.

The corrected work is an unpublished working tree. Native execution and live AI dispatch remain disabled. D01–D12 remain open. Formal P0 acceptance, independent closure, served Vercel verification and SG-05J entry remain pending.

**CORRECTIONS COMPLETE — READY FOR INDEPENDENT CLOSURE**
