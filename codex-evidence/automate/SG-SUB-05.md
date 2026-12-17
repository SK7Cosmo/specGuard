# Phase 08 | AUTOMATE | SG-SUB-05 | GitHub integration and engineering verification

## Candidate and baseline

December 17, 2026. The working tree started clean on `main`. Local `main`, local `origin/main` and the live GitHub ref resolved to `123759e5f9211a54682a916d712e4d77d9cf00da` (PR #30). SG-SUB-04D and its independent approval are in that history. The feature branch is `codex/sg-sub-05-github-ci`. GitHub reported zero registered Actions workflows at baseline. [SG-SUB-04D independent review](../test/SG-SUB-04D.R.md)

## GitHub integration

- Local Engineering accepts an operator-selected local Git checkout of a published public repository or a prepared synthetic repository. Audit references are full 40- or 64-hexadecimal commit IDs for the repository's object format. A URL, branch name, tag or abbreviation is outside the audit selector contract. The operator obtains the Git objects first.
- Unauthenticated GitHub reads confirmed the SpecGuard repository, public commit `123759e5f9211a54682a916d712e4d77d9cf00da` and tree `466a65585454111a87591651ff60739ce132ca7b`. A separate credential-free, no-checkout clone of `octocat/Hello-World` verified actual public Git pinning. Its commit `7fd1a60b01f91b314f59955a4e4d4e80d8edf11d`, tree `b4eecafa9be2f2006ce1b709d6857b07069b4608` and `README` blob `980a0d5f19a64b4b30a87d4206aade58726b60e3` matched the pinned snapshot. A comparison against Git object bytes also checked the blob digest and byte length. HEAD, a short ID and an unavailable full ID were rejected.
- The approved Loan API bundle matched SHA-256 `acddd9e4ecea7035ba3f35a8b30cf709dbd4018f8874483ec2691c180b89e891`. Read-only pinning reproduced the approved `3c04a45b9afe098b45c3ca04a758270be8013997` commit, `fc20624f3555aeccc17b4f3d395618b9ecf89709` tree and `loan_api/underwriting.py` blob `1d10ef72cf445cadb490c1f829b3c76d8caebc4f`. The unchanged specification staged against that snapshot. SG-SUB-04D provides prior independent evidence linking source spans, reviewed native assertions and verdicts for the same pin. [Approved Loan API package](../implement/SG-SUB-04C.md) · [Independent trace and native evidence](../test/SG-SUB-04D.R.md)
- GitHub Insights uses a separate `OWNER/REPO` identifier and the authenticated loopback view. The existing adapter reads public metadata, commits, pull requests, workflow runs and languages with credential-free requests. Deterministic tests exercise missing or private repositories, rate limits, stale snapshots, disabled transport and cache/refresh behavior. Hosted Demo uses a labelled synthetic snapshot. The operator launcher still supplies no live transport. The separately approved G10 live check supplies prior evidence. CI uses the deterministic adapter tests. [GitHub Insights ADR](../../docs/adr/SG-GH-01-github-insights.md) · [Prior G10 proof](../verify/SG-05I-G10.md#github-live-proof)

## Engineering workflow

One `windows-2025` job runs on pushes to `main`, pull requests targeting `main` and manual dispatch. It installs lockfile dependencies with Python 3.12.7, uv 0.11.21 and Node.js 26.3.0. The workflow uses read-only repository contents, disables checkout credential persistence, pins the actions to commit SHAs and retains Git history and LF fixture bytes. Existing loopback HTTPS fixtures use native OpenSSL. Chrome comes from the runner image. [Workflow](../../.github/workflows/engineering-verification.yml) · [Windows image inventory](https://github.com/actions/runner-images/blob/main/images/windows/Windows2025-Readme.md)

| Coverage | Command or check |
| --- | --- |
| Frontend | `npm test --prefix frontend` |
| Model analytics | `python -B -m scripts.generate_model_report` to temporary paths and exact byte comparison of the tracked Markdown report and both JSON outputs. Generator regressions run in unittest discovery. |
| Local Engineering, Controlled and Hosted Demo | `npm run build`, `npm run build:controlled` and `npm run build:hosted` under `frontend`. Check each static entry point and the exact exported Hosted Demo analytics asset. |
| Backend and browser | One `python -B -m unittest discover -s tests -v` invocation with both browser variables. Covers pinned source, protected loopback, GitHub Insights, keyless offline or loopback AI transport fixtures, intercepted browser flows and Hosted Demo's static-only behavior. |
| Restricted native Loan API execution | Requires approved, owner-provisioned Windows CPython 3.12.7 and sample dependencies. The hosted job provisions neither the native sample repository nor its runtime environment. Existing tests report skips. Prior independent native replay remains the evidence. |

The `specguard-engineering-verification` artifact is retained for 14 days. It includes the run summary, verbose unittest results with Playwright assertion diagnostics, frontend test results, static build logs, Hosted Demo analytics digest, generated model report and sanitized metrics, and byte-comparison results. The upload list contains only those evidence paths. It excludes environment files, browser state, audit databases and exports. CI uses synthetic inputs and requires no live AI request, personal API key, deployment or arbitrary external repository execution.

## Local verification

- The locked dependencies installed in a disposable Windows checkout with Python 3.12.7, uv 0.11.21, Node 26.3.0, npm 11.16.0, Git 2.53.0.windows.2 and Chrome 158.0.8127.108. CPython used OpenSSL 3.0.15 and the loopback certificate fixtures used the native OpenSSL 3.5.5 CLI.
- Unittest discovery reported **324 tests, 321 passed and three skipped** in 706.733 seconds. All three skips came from the owner-provisioned Loan API native suite. Local and Hosted GitHub Insights browser checks and the pinned Windows TLS regression paths ran. The local unittest report SHA-256 is `c61c4a31d0f5ededb2341bff2a7227c4cf6595f2952244c8ac0ae825d01477de`.
- All **8 frontend tests** passed. All **17 model-report tests** also passed in a focused replay. The generator reproduced the three tracked analytics outputs byte for byte.
- Local Engineering, Controlled and Hosted Demo built from the candidate analytics asset. The served Hosted Demo asset matched SHA-256 `e6e71b79b45553d5ef627176424a060c51ff1ba3f27e90aa2f43617c981a5d68`, the static server returned 404 for the protected session path, and the two focused Hosted Demo browser checks passed against the final export.
- Actionlint 1.7.12 passed. The local check exercised the extracted PowerShell blocks, verified the narrow artifact list and reproduced the run-summary file. The README link and anchor checks passed, along with sample preparation and CLI option checks. The first actual artifact upload remains part of GitHub-hosted verification.

The historical `experiments/sg04r/validate_documents.py` compares the current PRD with a pre-SG-SUB baseline and fails that comparison at the merged starting point. The current README uses the CI-equivalent regression commands. Markdown links are checked directly.

## Review and hosted status

The candidate is unstaged. The raw SHA-256 inventory covers the ten candidate files and excludes its own entry. [Candidate inventory](SG-SUB-05/candidate.sha256)

Independent review is pending and must precede the established manual commit, push and pull request workflow. The final read-only GitHub check found zero candidate branch refs and zero registered workflows. The first GitHub-hosted execution is pending. The first PR check must confirm the Windows runner setup, results and retained artifact before merge. Vercel verification remains a delivery step. SG-SUB-06 owns the final model analytics dashboard and presentation.

The lifecycle registry maps SG-SUB-05 to P08 `automate`, activity `implementation`, record origin `contemporaneous`. The owner confirmed GPT-6.2 Sol at Medium. Ledger execution `SG-SUB-05-20261217-01` records Desktop session `01a2829c-bda8-74b0-9533-9e739521c5d5`. Execution mode and Codex usage measurements are unavailable. [Model usage ledger](../models/MODEL_USAGE.csv) · [Generated report](../models/MODEL_REPORT.md)
