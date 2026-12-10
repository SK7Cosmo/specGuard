# SpecGuard

SpecGuard compares an original specification with implementation evidence. Local Engineering provides an opt-in synthetic audit workflow for verification. General protected access, provider dispatch and runner execution remain gated.

## Run the local session check

Use Python 3.12, uv, Node.js and npm. From the repository root in PowerShell:

```powershell
uv sync --locked --no-python-downloads
npm.cmd ci --prefix frontend --ignore-scripts
npm.cmd run build --prefix frontend
.\.venv\Scripts\python -m specguard --local-check
```

Open the exact IPv4 loopback URL printed in the interactive terminal and enter its one-time code. The service selects a free port. To select a port explicitly, append `--port 8765`. Use a non-default HTTP port so the browser includes it in Host and Origin. The static UI can establish a session, display its status and revoke it. After expiry or revocation, stop with Ctrl+C and restart for a fresh code. Request access logs and framework build telemetry are disabled.

The launcher uses process memory only. Migration tests create temporary databases, enable foreign keys and WAL, and write application and schema version metadata. Audit inputs and records have no storage or request path.

## Build Hosted Demo

```powershell
npm.cmd run build:hosted --prefix frontend
```

The static site is emitted to `frontend/out-hosted`. It includes stage navigation, capability conditions and development ledger analytics. Hosting requires only these static files. Vercel deployment and approval of interactive hosted capabilities are outstanding.

## Exercise the protected Local Engineering workflow

Build the Local Engineering export with `npm run build --prefix frontend`. From an interactive terminal, run `python -m specguard --synthetic-workflow <profile.json>`. Open the displayed loopback URL and enter the one-time code. The existing `--local-check` profile serves session operations alone.

Use an operator-owned JSON file outside public assets. Provide `database` as an absolute canonical path in an existing private scratch directory, `repository` as the absolute path of a disposable synthetic Git repository, `git` and `node` as absolute paths to trusted installed tools, and `commits` as a list of full pinned commit IDs. Do not change the object store while it is being pinned. Keep the pinned objects available and the same SQLite file for reopen. The setup needs the locked local syntax tooling under `specguard/_static`.

The optional `report_origins` object maps exact raw report SHA-256 strings to operator-reviewed records with `commit`, `specification_digest` and `acquisition_reference` fields. Add an entry only after independently establishing the report's acquisition and originating baseline. Uploading a report without a matching record keeps it available for inspection with an unproven origin. Export distinguishes the receiving baseline from the origin.

Stage the first specification in Requirements. A later upload proposes a revision and leaves the current baseline active until approval. Select the classification and give a rationale. For replacements and splits, enter a JSON object mapping predecessor IDs to arrays of new IDs. A standalone retirement uses an empty mapping. In Adversarial cases, submit a structured rule tied to the selected criterion revision. A numeric rule definition can use `{"field":"discount","kind":"integer","upper":{"value":100,"inclusive":true},"valid_outcome":"accept","violation_outcome":"reject"}` when those values are explicitly specified. Review the generated drafts before linking them to pinned tests. Use History & export to reopen an earlier baseline or download its evaluation. A restarted app requires a new terminal session.

Set `"ai_preview": true` in the synthetic profile to enable the authenticated AI trace panel. Select a requirement or criterion and a pinned source excerpt to inspect the exact Groq body and destination before approving or declining. This preview works without a credential. Approval applies to one dispatch attempt within the current session and audit version. Restart requires a new preview and approval. Real provider dispatch remains disabled. The test harness uses an in-process HTTPX transport to exercise inferred suggestions and human trace review. [Controlled HTTPS verification protocol](docs/design/SG-05I-G5-https-verification.md)

## GitHub Insights

Open **GitHub Insights** from the workspace navigation. Hosted Demo shows a labelled synthetic snapshot for `SK7Cosmo/SpecGuard` with example activity and language shares. The snapshot is built into the static export.

In Local Engineering, start a session with the synthetic workflow as described above. The view defaults to `SK7Cosmo/SpecGuard`. Set a different public repository at startup by appending `--github-repository OWNER/REPO`. Live access is disabled, and the local view reports that state. The controlled tests exercise manual refresh, stale data and GitHub links through deterministic responses. GitHub metadata is separate from the audit record and verdicts. [Integration boundary](docs/adr/SG-GH-01-github-insights.md)

## Exercise the intercepted component fixture

```powershell
npm.cmd run build:controlled --prefix frontend
$env:SPECGUARD_WORKSPACE_BROWSER = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
.\.venv\Scripts\python -B -m unittest discover -s tests -p test_workspace_browser.py -v
```

Build both the normal Local Engineering and Hosted Demo outputs before running the full browser module. It uses an installed, approved Chromium executable and synthetic data only. Playwright serves the dedicated `frontend/out-controlled` bundle to an intercepted origin and invokes real component code in process. Audit state is kept in memory for that fixture process. The local session browser check uses the existing disposable loopback listener.

Within the fixture, stage a Markdown or YAML specification against an available pinned commit. Inspect criteria and source spans, review trace candidates and ghost findings, and edit or approve cases derived from confirmed fixture rules. Import JUnit XML, inspect and review an assertion against its criterion, and follow the backend verdict back to its evidence. History reopens a selected baseline and downloads the Evidence Vault JSON for that baseline. The capability view displays the real dispatch restrictions and can exercise consent against an inert synthetic preview.

## Verify

Set the browser variable to an approved Chromium executable. The browser scenario is skipped when the variable is absent. To reproduce an exact historical version, also set `SPECGUARD_TEST_BROWSER_VERSION`. The original run used Chrome 157.0.8103.79. [SG-05A evidence](codex-evidence/implement/SG-05A.md)

```powershell
$env:SPECGUARD_TEST_BROWSER = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
.\.venv\Scripts\python -B -m unittest discover -s tests -v
.\.venv\Scripts\python -B experiments/sg04r/validate_documents.py
npm.cmd test --prefix frontend
```

## Project records

- [Milestones and eight development phases](PLANS.md)
- [Implementation roadmap](docs/design/SG-04R-implementation-roadmap.md)
- [Requirements](docs/REQUIREMENTS.yaml) and [verification policy](docs/VERIFICATION_POLICY.md)
- [Local authority decision](docs/adr/SG-05A-local-foundation.md)
- [Evidence index](codex-evidence/EVIDENCE_INDEX.md) and [model usage](codex-evidence/models/MODEL_REPORT.md)
