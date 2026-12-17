# Phase 04 | BUILD | SG-SUB-06 | Codex Development Analytics Dashboard

## Baseline and scope

Started from clean `main` at `0112f4d61ad9bf2d8713d9d6b18c2e2685d13327` (tree `2bfe54bec107a48dee87dee429c486875000a500`). Local `origin/main` and live GitHub `main` matched. The owner confirmed that the SG-SUB-05 GitHub Actions checks passed and PR #31 merged. Created and switched to `codex/sg-sub-06-model-analytics`. The GitHub connector verified the live ref because direct Git transport could not resolve GitHub in the sandbox. The Git metadata write needed scoped escalation.

Execution `SG-SUB-06-20261217-01` used Codex Desktop session `01a28313-30c7-7152-b379-5a59ea129205`, model `gpt-6.2-sol`, effort `medium`. The Desktop-reported selection fits the bounded frontend, canonical analytics and cross-profile verification work. Registry classification is P04 `build`, `implementation`, execution mode `unavailable`, origin `contemporaneous`. Duration, token and resource usage and cost were unavailable.

## Dashboard

All profiles link to `/development-analytics.html`. The standalone Next.js static page consumes the existing generated same-origin JSON. The Local Engineering server allows GET and HEAD on the exact page and JSON paths under its existing loopback boundary. The Hosted Demo and Controlled exports serve ordinary static files. The dashboard uses no new runtime dependencies, data stores, provider requests, credentials or protected audit calls.

The dashboard covers snapshot KPIs, the eight-phase journey, recorded model labels and model families, effort, activity and outcomes. The full-ledger heatmap supports phase-by-model and phase-by-effort selection. Global filters coordinate distributions, daily and cumulative activity, and the paginated explorer. Section-local controls switch the comparison dimension, model label view and day inspection. Coverage shows unavailable measurements explicitly. The snapshot, phase counts, heatmap and methodology cover the full ledger. The timeline uses UTC calendar arithmetic with inclusive date bounds and uses the generator's sequence within each day.

Phase descriptions use [SG-01](../understand/SG-01.md), [SG-02](../specify/SG-02.md), [SG-04R](../design/SG-04R.md), [SG-SUB-04C](SG-SUB-04C.md), [SG-SUB-04D.R](../test/SG-SUB-04D.R.md), [SG-P06-R01F2](../debug-improve/SG-P06-R01F2.md), the [SG-SUB-07 plan](../../PLANS.md), and [SG-SUB-05](../automate/SG-SUB-05.md). A timeline annotation appears at the recorded date for a matching checkpoint task. Milestone progression remains unavailable from the ledger.

## Data reconciliation

| Measure | Entry | Candidate |
| --- | ---: | ---: |
| Recorded executions | 158 | 159 |
| Distinct tasks | 123 | 124 |
| Distinct known platform sessions | 82 | 83 |
| Records with session IDs | 141 | 142 |
| Records missing session IDs | 17 | 17 |
| Contemporaneous records | 156 | 157 |
| Retrospective records | 2 | 2 |
| Represented lifecycle phases | 7 of 8 | 7 of 8 |

The entry snapshot matched the owner-provided reference, with dates from November 24 to December 17, 2026. The one-row increase reflects this implementation. Independent CSV and registry projections matched all timeline rows, unique execution identities, distributions, phase cross-tabs and metadata coverage. The candidate phase counts are 3, 8, 8, 94, 18, 26, 0 and 2. Model family counts are Sol 130, Astra 14, Luna 13 and unavailable 2. Reasoning counts are medium 53, high 101, extra high 2 and unavailable 3. Review and remediation account for 95 of 159 executions (58 and 37). Historical outcomes are 136 complete, 20 partial and 3 blocked. Historical ledger bytes compare exactly to the base prefix. The public timeline's fields were checked against the sanitized projection, and the asset was checked for raw session and execution identifiers, notes and request text.

| Identity | SHA-256 |
| --- | --- |
| Source ledger at entry | `128a85c7141cef85476ff95279df5ea9a635ad154703d0bc23f31273425e483e` |
| Source ledger in candidate | `45813c3e6b72bc77eab8824636f95c16f0c86c24f58d238b8684042cf0c9a90c` |
| Candidate lifecycle registry | `d495272d4a2009ffd28e4833cb3904669562aa627f5dcb82c9dd1cdc333f328c` |
| Generated model report at entry | `01abba7477966ce6c2f1172a0889af97a02ba73601c9bfa2a46d7a0ac17d423e` |
| Generated model report in candidate | `e372d43ab35dbee2561f3b7419761b04d02c1c60d2ca6208921706b47a929976` |
| Canonical and public JSON at entry | `f698c75c6da6d387e694fb482d6b70f4febbc76dc8842362212b7acd6f53c127` |
| Canonical and public JSON in candidate | `3a80b5c548b3f1fc65474f116fabe25042c0b22ff373d733b733b46ab670a105` |

## Verification

Windows PowerShell, Python 3.12.7, Node 26.3.0, Next.js 16.4.6 and Chromium 158.0.8127.108. Used the existing locked local toolchain, network-restricted execution, disposable test fixtures and loopback-only services for manual HTTP checks. Frontend builds ran serially because Next locks the project during a build. All screenshots use a local HTTP server serving the Hosted Demo export. The local API admission and CSP checks use the real loopback application.

```powershell
.\.venv\Scripts\python.exe -B -m scripts.generate_model_report
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_generate_model_report.py -v
npm.cmd test --prefix frontend
npm.cmd run build --prefix frontend
npm.cmd run build:controlled --prefix frontend
npm.cmd run build:hosted --prefix frontend
$env:SPECGUARD_TEST_BROWSER = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$env:SPECGUARD_WORKSPACE_BROWSER = $env:SPECGUARD_TEST_BROWSER
$gitRoot = Split-Path (Split-Path (Get-Command git.exe).Source)
$opensslDir = Join-Path $gitRoot 'mingw64/bin'
$env:Path = "$opensslDir;$env:Path"
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
git diff --check
```

- Model generator validated the candidate. All 17 report-generator tests and 13 frontend tests passed. Ruff passed for the changed Python files.
- Fresh analytics generation with Python hash seeds 17 and 53 matched all three tracked outputs byte for byte. The three existing LF attributes, workflow and generator were preserved. Local Engineering, Controlled and Hosted Demo exports all built with the candidate JSON SHA-256 shown above. All three exports omit the raw ledger.
- The real static Hosted Demo smoke observed 10 same-origin GET requests and zero protected API requests at both desktop and mobile sizes. The refreshed task was found through the explorer on both. Four representative screenshots were captured from this export.
- Backend discovery ran 326 cases with 32 skips and two OpenSSL fixture errors. The fallback Git MSYS OpenSSL failed to initialize. With the engineering workflow's Git MinGW OpenSSL first on PATH, the two tests omitted by fixture setup and the errored test all passed in a targeted replay (3 passed). Chromium cases were replayed separately. Three restricted native Loan API checks require the owner-provisioned environment.
- All 29 Chromium cases passed across the 26-case browser suite and the three-case recovery replay. The four dashboard cases covered direct entry, workspace navigation, the exact static file boundary, keyboard access, responsive widths from 320 to 1440 px, chart and filter coordination, empty phases, timeline dates and fallback for HTTP errors, invalid JSON and unsupported schema. The split regression runs covered 325 passing Python and Chromium cases, with three environment-gated native Loan API checks skipped.
- `git diff --check` passed. The working tree is the independently reviewable candidate.

## Screenshots

[Desktop overview](SG-SUB-06/desktop-overview.png) · [Model and phase comparison](SG-SUB-06/desktop-comparison.png) · [Timeline and explorer](SG-SUB-06/desktop-timeline-explorer.png) · [Mobile overview](SG-SUB-06/mobile-overview.png)

## Review handoff

The [SHA-256 manifest](SG-SUB-06/candidate.sha256) inventories the candidate files. From the stated base and branch, recompute each listed working-tree file's raw SHA-256 with `Get-FileHash -Algorithm SHA256`, regenerate the analytics, verify the three outputs and run the commands above. Inspect direct dashboard loading and navigation in each profile. For a static review, start `python -m http.server 8080 --bind 127.0.0.1 --directory frontend/out-hosted` at the repository root and open [the dashboard](http://127.0.0.1:8080/development-analytics.html).

The working-tree candidate is unstaged. Independent review and owner approval precede publication. Vercel deployment and live-platform verification belong to SG-SUB-07. Final submission media are later work.
