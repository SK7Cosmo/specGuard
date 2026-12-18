# SpecGuard

[![Engineering verification](https://github.com/SK7Cosmo/SpecGuard/actions/workflows/engineering-verification.yml/badge.svg?branch=main)](https://github.com/SK7Cosmo/SpecGuard/actions/workflows/engineering-verification.yml)

SpecGuard is a research-grade audit workbench for developers and reviewers who need to tell whether an implementation satisfies its original specification. It brings the requirement, exact source revision, test evidence and review decision into one record so a reported pass can be traced back to the assertion that supports it.

[Public showcase](https://spec-guard-audit.vercel.app/) · [Download Windows x64](https://github.com/SK7Cosmo/specGuard/releases/download/v0.1.0/SpecGuard-0.1.0-windows-x64.zip) · [Codex development analytics](https://spec-guard-audit.vercel.app/development-analytics)

![Loan API audit overview](frontend/showcase-assets/01-audit-workspace.png)

The application pairs a Next.js/React interface with a Python FastAPI loopback service, pinned Git snapshots, a SQLite audit store and a restricted native test runner. See the [architecture overview](docs/architecture/README.md) for the evidence and execution boundaries.

## How an audit works

1. Stage a Markdown or YAML specification against a full pinned Git commit.
2. Inspect parsed criteria, source spans and potential trace gaps. Link the relevant source and review candidate boundary or adversarial cases.
3. Import JUnit XML, or run the fixed Loan API suite in its approved local Windows environment. Review each relevant assertion against the criterion and its evidence origin.
4. Inspect verified, failed and unresolved verdicts. Reopen earlier baselines and export the audit record from History & export.

Verdicts use admissible, reviewed evidence and keep unsupported criteria unresolved. Optional AI assistance can suggest a source trace after an operator previews and authorizes the exact request. The audit works with AI disabled. Inferred suggestions require human review and cannot set a verdict.

## Application profiles

| Profile | Use |
| --- | --- |
| Local Engineering | Protected IPv4 loopback workspace for pinned source, review, evidence import and export. The session check is a smaller launcher for exercising local authentication. |
| Hosted Demo | Static Order export walkthrough with saved synthetic evidence, illustrative GitHub Insights and development analytics. It serves no audit APIs. |
| Controlled | Static build for the intercepted browser integration fixture. It uses synthetic data and is intended for development checks. |

The [Loan API walkthrough](#run-the-pinned-loan-api-suite) shows how a deliberately mismatched synthetic implementation and native test evidence surface failed and unresolved requirements. The [reviewed walkthrough record](codex-evidence/test/SG-SUB-04D.md) also shows how one authorized AI trace was reviewed alongside the same deterministic audit.

## Set up the local toolchain

Run these commands from the repository root in Windows PowerShell. The engineering workflow uses Python 3.12.7 and Node.js 26.3.0. Install uv, npm and Git as well.

```powershell
uv sync --locked --no-python-downloads
npm.cmd ci --prefix frontend --ignore-scripts
npm.cmd ci --prefix specguard/_static --ignore-scripts
```

## Run the local session check

```powershell
npm.cmd run build --prefix frontend
.\.venv\Scripts\python.exe -m specguard --local-check
```

Open the exact IPv4 loopback URL printed in the interactive terminal and enter its one-time code. The service selects a free port. To select a port explicitly, append `--port 8765`. Use a non-default HTTP port so the browser includes it in Host and Origin. The static UI can establish a session, display its status and revoke it. After expiry or revocation, stop with Ctrl+C and restart for a fresh code. Request access logs and framework build telemetry are disabled.

The session-check launcher uses process memory only. Migration tests create temporary databases, enable foreign keys and WAL, and write application and schema version metadata. Audit inputs and records have no storage or request path.

## Build Hosted Demo

```powershell
npm.cmd run build:hosted --prefix frontend
.\.venv\Scripts\python.exe -m http.server 8080 --bind 127.0.0.1 --directory frontend/out-hosted
```

Open [the local static demo](http://127.0.0.1:8080/) after starting the file server.

The static site is emitted to `frontend/out-hosted`. Overview includes the approved Order export sample. Switch between three recorded snapshots and follow links to the specification, source excerpts, case, evidence and verdicts. The site also includes capability information and Codex development analytics. It serves recorded synthetic data. Audit JSON export, repository access, new audits, uploads, report import, live AI and test execution require an authorized Local Engineering workflow where supported.

The [public SpecGuard site](https://spec-guard-audit.vercel.app/) is available without signing in. The showcase deployment candidate places the narrated walkthrough and Windows download at the root, with the saved Hosted Demo at `/hosted-demo`. See the [submission links and publication status](docs/submission-packet.md) and [Vercel deployment record](docs/hosted-demo-deployment.md).

## Explore Codex Development Analytics

Choose **Codex Development Analytics** in the workspace navigation for Local Engineering, Controlled or Hosted Demo. For the Hosted Demo server above, open [the dashboard directly](http://127.0.0.1:8080/development-analytics.html). In Local Engineering, append `/development-analytics.html` to the loopback origin printed by SpecGuard. The dashboard opens before starting a local session.

Inspect all eight phases, compare models and effort, review activity and historical outcomes, and filter the daily timeline and sanitized execution explorer. The whole-ledger cards and metadata stay fixed while filters change the distributions and explorer.

Regenerate the static snapshot after a ledger update, then rebuild the desired profile. [Analytics methodology and maintenance](codex-evidence/models/ANALYTICS.md)

## Exercise the protected Local Engineering workflow

### Open the prepared sample audit

Build the Local Engineering export, prepare a new private scratch directory, and launch its synthetic profile. The preparation command needs trusted Git and Node executables on PATH.

```powershell
npm.cmd run build --prefix frontend
$sampleDir = Join-Path ([System.IO.Path]::GetTempPath()) ("specguard-sample-" + [guid]::NewGuid())
.\.venv\Scripts\python -m scripts.prepare_sample_audit $sampleDir
.\.venv\Scripts\python -m specguard --synthetic-workflow (Join-Path $sampleDir "profile.json")
```

Enter the terminal code and select **Stage sample audit** in Overview. The sample supplies its own Markdown, pinned source and authored JUnit XML. Follow the on-screen links to review the discount boundary case, import the report, and record the two assertion reviews. The discount criterion stays unresolved because the report has no result for its test. Overview offers the JSON export. Restart with the same profile to reopen the saved audit, or prepare a new directory to start from the beginning.

### Audit your repository

For a public GitHub repository, obtain its Git objects with Git from the public HTTPS clone URL and identify the full published commit ID. Give SpecGuard the local checkout path and that full commit ID. The audit selector does not fetch a URL or resolve a branch, tag or abbreviated hash. The snapshot binds source paths and byte ranges to the selected commit, tree and blob. GitHub Insights uses its own optional `OWNER/REPO` identifier for supplementary metadata.

Build the Local Engineering export with `npm run build --prefix frontend`. From an interactive terminal, run `python -m specguard --synthetic-workflow <profile.json>`. Open the displayed loopback URL and enter the one-time code. The existing `--local-check` profile serves session operations alone.

Use published commits from public repositories or prepared synthetic repositories, with synthetic specifications and reports. Use an operator-owned JSON file outside public assets. Provide `database` as an absolute canonical path in an existing private scratch directory, `repository` as the absolute path of the local Git repository, `git` and `node` as absolute paths to trusted installed tools, and `commits` as a list of full pinned commit IDs. Keep the object store stable while it is being pinned. Keep the pinned objects available and the same SQLite file for reopen. The setup needs the locked local syntax tooling under `specguard/_static`.

For a fresh audit, use an unused database path. This PowerShell example assumes the synthetic repository is already checked out and the specification is ready for upload.

```powershell
$repository = (Resolve-Path 'C:\path\to\your-synthetic-repo').Path
$commit = git -C $repository rev-parse HEAD
$customDir = Join-Path ([System.IO.Path]::GetTempPath()) ("specguard-custom-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $customDir | Out-Null
$customProfile = Join-Path $customDir "profile.json"
$customConfig = @{
    database = (Join-Path $customDir "audit.db")
    repository = $repository
    git = (Get-Command git.exe).Source
    node = (Get-Command node.exe).Source
    commits = @($commit)
} | ConvertTo-Json
[System.IO.File]::WriteAllText($customProfile, $customConfig)
.\.venv\Scripts\python -m specguard --synthetic-workflow $customProfile
```

Open the printed loopback URL, enter the terminal code, and select **Open specification intake** under **Audit your repository**. Choose the pinned commit and file format, upload the specification, and select **Stage baseline**. The workspace analyzes that Git snapshot and starts with fresh audit state.

Use **Sign out** in the sidebar to end the browser session and return to Overview. To switch workspace, stop the terminal process with Ctrl+C and launch the other profile. Open its printed URL and enter its new code. The profiles can point to the same repository and commit while using separate databases. Hosted Demo offers its saved sample as a static walkthrough.

The optional `report_origins` object maps exact raw report SHA-256 strings to operator-reviewed records with `commit`, `specification_digest` and `acquisition_reference` fields. Add an entry only after independently establishing the report's acquisition and originating baseline. Uploading a report without a matching record keeps it available for inspection with an unproven origin. Export distinguishes the receiving baseline from the origin.

Stage the first specification in Requirements. A later upload proposes a revision and leaves the current baseline active until approval. Select the classification and give a rationale. For replacements and splits, enter a JSON object mapping predecessor IDs to arrays of new IDs. A standalone retirement uses an empty mapping. In Adversarial cases, submit a structured rule tied to the selected criterion revision. A numeric rule definition can use `{"field":"discount","kind":"integer","upper":{"value":100,"inclusive":true},"valid_outcome":"accept","violation_outcome":"reject"}` when those values are explicitly specified. Review the generated drafts before linking them to pinned tests. Use History & export to reopen an earlier baseline or download its evaluation. A restarted app requires a new terminal session.

Set `"ai_preview": true` in the profile to enable the authenticated AI trace panel. Declare scope with an `ai_scope` object containing `source` (`public` or `synthetic`), `commit` (the complete pinned Git ID), and `specification_sha256` (the digest of the exact specification bytes). Select a requirement or criterion and a pinned source excerpt to inspect the exact Groq body and destination before approving or declining. This preview is keyless. Approval applies to one dispatch attempt within the current session and audit version. Restart requires a new preview and approval. Live dispatch remains gated by default. Synthetic verification exercises the standard authenticated HTTPS path against a loopback receiver. [AI assurance and activation](docs/adr/SG-SUB-04B.3-public-synthetic-ai-assurance.md)

### Run the pinned Loan API suite

Use the owner-controlled bundle at commit `3c04a45b9afe098b45c3ca04a758270be8013997`. On Windows, run `uv sync --locked --python 3.12.7` from the sample checkout to provision its dedicated dependencies before starting SpecGuard. Use an already provisioned environment or add `--offline` when the approved dependencies are cached. Start SpecGuard with Windows CPython 3.12.7 and add `"native_loan": {"site_packages": "<absolute path to the sample .venv/Lib/site-packages>"}` to the local synthetic profile. Pin the Loan commit in `commits` and use a private database directory. [Loan API bundle](codex-evidence/implement/SG-SUB-04C/loan-api.bundle)

Stage the Loan API specification, then open **Evidence Vault → Native test execution** and select **Run Loan API tests**. A complete run can contain failing tests. Expand the run to view its log, duration and pinned revision, download its JUnit, or open its report. Approve and link cases and review individual test assertions as applicable. The verdict engine uses admissible reviewed assertions. The run ID links the report and its assertion reviews to the execution. [Loan API specification](codex-evidence/implement/SG-SUB-04C/loan-api-specification.md)

**Import JUnit XML** continues to accept previously acquired evidence. The Order export walkthrough shows authored fixture outcomes. Hosted Demo serves saved evidence and cannot start tests. [Native runner checkpoint](codex-evidence/implement/SG-SUB-04C.1.md)

## GitHub Insights

Open **GitHub Insights** from the workspace navigation. Hosted Demo shows illustrative activity and language shares from a synthetic snapshot built into the static export. The public repository contains the Local Engineering GitHub API implementation, documentation and verification evidence. [SpecGuard on GitHub](https://github.com/SK7Cosmo/SpecGuard)

Local Engineering implements a read-only GitHub API adapter for public repository metadata. Start a session with the synthetic workflow as described above. The view defaults to `SK7Cosmo/SpecGuard`. Set a different public repository at startup by appending `--github-repository OWNER/REPO`. The ordinary launcher keeps live transport disabled and displays the unavailable state. The controlled adapter uses credential-free requests and distinguishes fresh, stale and unavailable metadata, including missing repositories and rate limits. The controlled tests exercise manual refresh and GitHub links through deterministic responses. GitHub metadata is separate from the audit record and verdicts. [Integration boundary](docs/adr/SG-GH-01-github-insights.md) · [Controlled live evidence](codex-evidence/verify/SG-05I-G10.md#github-live-proof)

The approved Loan API is a standalone Git bundle with no public GitHub remote. GitHub Insights therefore do not apply to that audit. The revised showcase separately demonstrates authorized public metadata for the SpecGuard repository, including commits, pull requests, workflow runs and languages. The Windows release retains its default offline GitHub transport.

## Exercise the intercepted component fixture

```powershell
npm.cmd run build:controlled --prefix frontend
$env:SPECGUARD_WORKSPACE_BROWSER = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
.\.venv\Scripts\python -B -m unittest discover -s tests -p test_workspace_browser.py -v
```

Build both the normal Local Engineering and Hosted Demo outputs before running the full browser module. It uses an installed, approved Chromium executable and synthetic data only. Playwright serves the dedicated `frontend/out-controlled` bundle to an intercepted origin and invokes real component code in process. Audit state is kept in memory for that fixture process. The local session browser check uses the existing disposable loopback listener.

Within the fixture, stage a Markdown or YAML specification against an available pinned commit. Inspect criteria and source spans, review trace candidates and ghost findings, and edit or approve cases derived from confirmed fixture rules. Import JUnit XML, inspect and review an assertion against its criterion, and follow the backend verdict back to its evidence. History reopens a selected baseline and downloads the Evidence Vault JSON for that baseline. The capability view displays the real dispatch restrictions and can exercise consent against an inert synthetic preview.

## Verify

Build all three outputs before running the full suite. Set both browser variables to an approved Chromium executable to enable the session check and workspace browser scenarios. Each suite reports explicit skips when its prerequisites are absent. To reproduce an exact historical version, also set `SPECGUARD_TEST_BROWSER_VERSION`. The original run used Chrome 157.0.8103.79. [SG-05A evidence](codex-evidence/implement/SG-05A.md)

```powershell
npm.cmd run build --prefix frontend
npm.cmd run build:controlled --prefix frontend
npm.cmd run build:hosted --prefix frontend
$env:SPECGUARD_TEST_BROWSER = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$env:SPECGUARD_WORKSPACE_BROWSER = $env:SPECGUARD_TEST_BROWSER
.\.venv\Scripts\python -B -m unittest discover -s tests -v
npm.cmd test --prefix frontend
```

The [engineering workflow](.github/workflows/engineering-verification.yml) runs the locked Windows regression and profile builds without personal API credentials. It also regenerates model analytics to temporary files and checks all three committed outputs. To refresh the tracked outputs after a ledger update, run `.\.venv\Scripts\python.exe -B -m scripts.generate_model_report`.

## Scope and limitations

The submission scope covers published public Git commits and prepared synthetic repositories, with synthetic specifications and reports. Private repositories, confidential or unpublished material, GitHub OAuth and write-back are outside scope. The local runner executes the one pinned Loan API suite on owner-provisioned Windows CPython 3.12.7. Other audit inputs use imported evidence. Live AI dispatch and live GitHub Insights require separate approval. [Goals and boundaries](GOALS.md) · [Audit operating decision](docs/adr/0001-audit-operating-boundary.md)

## Project records

- [Milestones and eight development phases](PLANS.md)
- [Engineering verification and GitHub integration checkpoint](codex-evidence/automate/SG-SUB-05.md)
- [Implementation roadmap](docs/design/SG-04R-implementation-roadmap.md)
- [Requirements](docs/REQUIREMENTS.yaml) and [verification policy](docs/VERIFICATION_POLICY.md)
- [Local authority decision](docs/adr/SG-05A-local-foundation.md)
- [Evidence index](codex-evidence/EVIDENCE_INDEX.md) and [model usage](codex-evidence/models/MODEL_REPORT.md)
