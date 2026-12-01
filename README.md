# SpecGuard

SpecGuard compares an original specification with implementation evidence. The workspace provides navigation across the audit stages, with a controlled synthetic workflow for engineering verification. Protected product audit operations remain gated.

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

## Exercise the synthetic audit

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
