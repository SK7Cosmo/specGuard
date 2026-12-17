# Phase 05 | TEST | SG-SUB-08 | Runnable release handoff

SG-SUB-08A owns packaging and validation of the primary runnable GitHub Release. Package the Local Engineering behavior verified at `020595845de1eedf382e44678ba479716a1fe119`. The existing Vercel Hosted Demo is the supplementary zero-install preview. [Hosted Demo](https://spec-guard-audit.vercel.app/) · [Production closure](../../deploy/SG-SUB-07-production-closure.md)

## Runtime and approved inputs

| Component | Requirements |
| --- | --- |
| SpecGuard service | Windows x64 and CPython **3.12.7** for the complete walkthrough. Runtime dependencies are the root `uv.lock` default group, including AnyIO, certifi, FastAPI, h11, httpcore, HTTPX, PyYAML and Uvicorn. SQLite and Windows process controls use Python's standard library. Playwright and Ruff are development dependencies. |
| Source and parser | Trusted Git and Node executables at absolute paths. Verified Git 2.53.0.windows.2 and Node 26.3.0. Include the installed runtime parser deps under `specguard/_static/node_modules`, locked to Babel parser 7.29.15 and TypeScript 5.9.3. |
| Browser UI | Verified Chrome 158.0.8127.108. Build `frontend/out` with npm 11.16.0 and the frontend lockfile (Next.js 16.4.6, React and React DOM 19.3.1). A verified prebuilt Local Engineering export can eliminate that build on the user's machine. Node is still required for indexing. |
| Native Loan execution | The sample's own `uv.lock` and installed `.venv/Lib/site-packages`, including pytest 8.4.2, HTTPX 0.28.1, FastAPI 0.139.0, Pydantic 2.14.4 and Uvicorn 0.49.0. The existing Windows runner applies its worker and Job controls using private scratch and the pinned tree. |
| Order export | `scripts/prepare_sample_audit.py` and `specguard/sample_audit.py` generate a pinned bare repository at `40ba8c18d9167b4b1bec4656aa80cc0afb20cbff`, Markdown, authored XML and the profile. Hosted Order snapshots separately use `frontend/components/hosted-sample.json`. |
| Loan API | Ship the exact bundle and Markdown. The bundle supplies the pinned source, lock and pytest fixtures. `synthetic-requests.json` is optional manual input. `loan-api-junit.xml` is pre-existing execution evidence for optional import. [Approved sample assets](../../implement/SG-SUB-04C/) |

Use an interactive terminal and allow the browser to reach the printed non-default IPv4 loopback port. Keep profiles, SQLite/WAL, downloaded evidence and native scratch on a private local writable filesystem. Resolve paths for each target machine, including exact Git and Node executable paths and Loan site-packages. Leave host-specific environments, operator databases, keys and browser state out of the archive.

The core audit, import, native fixed suite, export, AI request preview and static analytics are keyless. Live Groq requires separate activation, scope, process-scoped credentials and exact-request consent. GitHub Insights in the normal launcher shows the configured public repository with live transport gated. The runnable workflow needs no GitHub credential.

## Reproduce on Windows

Use PowerShell 7 at the verified source root. Install CPython 3.12.7, uv, Git, Node/npm and an installed browser. The initial dependency installs need registry access or fully populated caches. Verify each command succeeds before continuing.

```powershell
uv sync --locked --no-dev --no-python-downloads --python 3.12.7
npm.cmd ci --prefix frontend --ignore-scripts
npm.cmd ci --prefix specguard/_static --ignore-scripts
npm.cmd run build --prefix frontend

$inputs = Join-Path (Get-Location).Path 'codex-evidence/implement/SG-SUB-04C'
$workspace = Join-Path $env:LOCALAPPDATA ('SpecGuard-demo-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $workspace | Out-Null
$loan = Join-Path $workspace 'loan'
$pin = '3c04a45b9afe098b45c3ca04a758270be8013997'
$spec = Join-Path $inputs 'loan-api-specification.md'
git clone --no-checkout -- (Join-Path $inputs 'loan-api.bundle') $loan
git -C $loan checkout --detach $pin
git -C $loan rev-parse HEAD 'HEAD^{tree}'
uv sync --directory $loan --locked --no-python-downloads --python 3.12.7

$scratch = Join-Path $workspace ('audit-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $scratch | Out-Null
$profile = Join-Path $scratch 'profile.json'
@{
  database = Join-Path $scratch 'audit.db'
  repository = $loan
  git = (Get-Command git.exe).Source
  node = (Get-Command node.exe).Source
  commits = @($pin)
  ai_preview = $true
  ai_scope = @{
    source = 'synthetic'
    commit = $pin
    specification_sha256 = (Get-FileHash -Algorithm SHA256 $spec).Hash.ToLowerInvariant()
  }
  native_loan = @{site_packages = Join-Path $loan '.venv/Lib/site-packages'}
} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $profile -Encoding utf8NoBOM
.\.venv\Scripts\python.exe -B -m specguard --synthetic-workflow $profile
```

Check that the tree is `fc20624f3555aeccc17b4f3d395618b9ecf89709` and the specification SHA-256 is `b7466bc2f406e1ba82585b42de3f13146816f3f01532acaa57b4c66dbf0942ee`. Open the printed URL and authenticate with its terminal code. Follow the native run and five assertion reviews in the [storyboard](SG-SUB-09-storyboard.md).

- **Reset or start fresh.** Repeat from the `$scratch` assignment. The new profile creates a new SQLite database and reuses the pinned Loan checkout, leaving prior databases and evidence available.
- **Reopen.** Stop the running server with Ctrl+C, relaunch with the same profile and repository, sign in using the new code, and recheck the baseline in History & export. The persisted database is the reopen source. Export the JSON separately and retain the SQLite data via clean shutdown or SQLite-aware backup.
- **Fresh Order audit.** With Git and Node on PATH run `.\.venv\Scripts\python.exe -B -m scripts.prepare_sample_audit <new-private-directory>`, then launch its generated `profile.json`. Select **Stage sample audit**, import the authored fixture in Evidence Vault and review its two suggested assertions. A separate newly prepared directory resets the sample while preserving the old profile. Relaunch with the existing profile to reopen.

## SG-SUB-08A acceptance

1. Publish the runnable artifact only after the owner authorizes publication. Include the approved assets, lockfiles and evaluator instructions. Keep the shipped revision and hashes explicit.
2. Validate on another Windows machine or clean Windows user environment. Exercise setup, interactive launch, spaces in paths, fresh and reopened audits, a non-destructive reset, Loan's 31 passes and three failures, the five reviews and verdict distribution, and Order's keyless authored import.
3. Check prerequisites and failures for missing interpreter, Git, Node, parser and Loan site-packages. Validate any prebuilt UI and any claimed offline setup using the distributed bytes and documented dependencies.
4. Give SG-SUB-09 the exact packaged revision, verified commands and any observed differences from this walkthrough.
