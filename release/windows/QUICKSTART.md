# SpecGuard 0.1.0 for Windows

## Install and sign in

Use Windows 11 x64, PowerShell 7, CPython **3.12.7 x64**, Git for Windows, Node.js **26.3.0 x64**, uv and a current desktop browser. The release uses the prebuilt frontend and includes the locked syntax parser. Setup installs the two locked Python environments from PyPI. uv 0.11.21 and Git 2.53.0.windows.2 are the reference tools. The browser only needs access to the printed IPv4 loopback URL. The sample workflow needs no credentials or AI API key.

1. With the ZIP and its checksum side by side, run `Get-FileHash .\SpecGuard-0.1.0-windows-x64.zip -Algorithm SHA256`. Compare with the published `.zip.sha256` before extracting. Extract all files to a normal local folder. Paths with spaces work.
2. Open PowerShell 7 in the extracted folder. If Windows marks trusted downloads as blocked, verify the checksum, unblock the ZIP in its file properties, then extract again to a fresh folder. Follow your organization's execution policy.
3. Run the following commands.

```powershell
.\Setup.ps1
.\Launch.ps1 -Sample Loan
```

Copy the printed `http://127.0.0.1:<port>/` URL into your browser and enter the one-time terminal code. Keep the terminal open. Stop the app with Ctrl+C. Reopen using the same launch command and the next terminal code.

Setup can be repeated. If the Python launcher resolves a different patch version, pass `-PythonPath 'C:\path to\python.exe'`. If you already have both locks' wheels in an approved uv cache, pass `-Offline -CacheDirectory 'C:\path to\uv cache'`. The ZIP does not include Python wheels. Use a private local directory for state. The default is `%LOCALAPPDATA%\SpecGuard\0.1.0`. If you pass `-StateRoot` during setup, reuse it on every launch. Keep the state directory and base Python installation in place. If you move the extracted app, use the same state and launch from the new location.

## Try the two samples

- **Loan API.** In Overview select **Open specification intake**. Select the pinned commit, upload `samples\loan-api-specification.md` as Markdown, and select **Stage baseline**. Inspect the traceability results. In **Evidence Vault → Native test execution**, select **Run Loan API tests**. The restricted runner executes the fixed Windows suite at the approved pin. The sample is intentionally mismatched and should report 31 passes and three failures. Expand the run for JUnit and the process log, open its report, and review relevant assertions against the pinned test and criterion. Criteria stay unresolved until the relevant review is recorded.
- **Order export.** Stop Loan, run `.\Launch.ps1 -Sample Order`, and sign in at the new URL. In Overview select **Stage sample audit**. In Evidence Vault select **Import authored sample JUnit**. Expand the report and record the two suggested assertion reviews for `test_missing_records` and `test_export_ready`. The expected verdicts are one Verified, one Failed and one Unresolved. The report is an authored fixture.
- **Save or reopen.** Use **History & export** to inspect baselines, recheck integrity and download the audit JSON. Reopen the audit by launching the same sample and workspace. The SQLite database is the reopen source. Retain the downloaded JSON as a separate record, and back up the state after shutdown or with a SQLite-aware backup.
- **Start fresh.** Run `.\Launch.ps1 -Sample Loan -Fresh` or use `-Sample Order -Fresh`. The command prints a new workspace ID. The previous audit stays in its own directory. To reopen the new audit, use the printed command with `-Workspace <id>`. The default workspace ID is `first`. Workspaces are under `workspaces\loan` or `workspaces\order` in the state directory. Each state directory supports one setup or launch at a time.

## Audit a public repository

Obtain the Git objects over public HTTPS with Git. Choose a full published commit and use a synthetic specification and synthetic reports. Keep the pinned objects available. Use a private local folder for the audit profile and database. Run these commands from the extracted package after editing the first three values.

```powershell
$repo = (Resolve-Path -LiteralPath 'C:\public source\repo').Path
$pin = '<complete published Git commit ID>'
$audit = 'C:\private local audit\public-repo'
New-Item -ItemType Directory -Force -Path $audit | Out-Null
$profile = Join-Path $audit 'profile.json'
@{
  database = Join-Path $audit 'audit.db'
  repository = $repo
  git = (Get-Command git.exe -CommandType Application).Source
  node = (Get-Command node.exe -CommandType Application).Source
  commits = @($pin)
} | ConvertTo-Json | Set-Content -LiteralPath $profile -Encoding utf8NoBOM
.\Launch.ps1 -Profile $profile
```

After sign-in, open specification intake, select the pinned commit, upload Markdown or YAML, and stage the baseline. Custom repository audits use static indexing and operator-supplied JUnit. Native execution is limited to the shipped Loan pin and approved suite. GitHub Insights can name the public repository with `-GitHubRepository OWNER/REPO`. Live API transport remains gated. The Loan profile enables a scoped, keyless exact-request preview with live AI dispatch disabled. Release profiles require no provider configuration.

## If setup or launch fails

- **Missing tools or unexpected version.** Install the prerequisite named in the terminal, reopen PowerShell, then rerun setup.
- **Wheel installation failed.** Check PyPI access or supply a fully populated uv cache. Setup installs wheels and its source-build path is disabled.
- **Missing frontend or parser files.** Verify the ZIP hash and extract all contents again.
- **Missing application or Loan dependencies.** Rerun setup with the original state directory. If the base Python was relocated, pass the new `-PythonPath`.
- **Session unavailable.** Keep the terminal running, use the full printed IPv4 loopback URL and enter the code shown for this launch. Run from an interactive PowerShell window.

Source identity, input checksums and the complete file inventory are in `release-manifest.json`. Dependency attribution is in THIRD-PARTY-NOTICES.md.
