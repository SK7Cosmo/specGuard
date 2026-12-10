# Phase 04 | BUILD | SG-GH-01 | Lightweight GitHub Integration

## Session and baseline

December 10, 2026, Asia/Calcutta. Execution `SG-GH-01-20261210-01`, Codex session `01a25ff8-295a-7090-b7ed-7492e465e766`. Classification `P04 / build / implementation / default / contemporaneous`. The chat metadata reported GPT-6.2 Sol / High. The effort fits a protected outbound boundary, separate frontend profiles and the existing regression surface. Whole-session duration, token usage and cost were unavailable.

Started on a clean `feat/sg-github-integration` at `de6713e5cb30d659fb9eb4e9b643ccb5db260b3c`. The commit matches the local `main` and `origin/main` refs and merges PR #15 with G9 head `3db7e61435dab1632d671daa0da445a02dbf9eea`. Verified G9 ancestry locally. The baseline had no tracked GitHub Actions workflows. Reviewed repository instructions, the PRD, architecture and operating boundaries, milestone handoff, implementation roadmap, mandatory conditions and latest independent G9 closure. [G9 closure](../review/SG-05I-G9F5.md)

## Implementation and review

- Local Engineering uses an operator-configured public repository, initially `SK7Cosmo/SpecGuard`. The authorized view presents description, branch, stars, forks, recent commits and PRs with links, workflow runs and conclusions, and language shares. It reports loading, empty lists, unavailable results, stale snapshots and sanitized errors.
- The five fixed HTTPS GETs use the existing HTTPX dependency. The adapter validates repository identity and public status, rejects redirects, drops upstream URLs and diagnostic bodies, caps body size and request time, and sends only fixed headers and public identifiers. Links use validated IDs. The protected route accepts parameterless GET and same-origin POST and rechecks session authorization after asynchronous work.
- The cache retains one projected snapshot, serializes refresh into one in-flight batch and backs off on recognized rate limits. Completed batches replace the snapshot atomically. A failed batch preserves the prior snapshot up to its stale limit. The launcher supplies no transport. Hosted Demo packages an illustrative snapshot without the local route client.
- Bounded self-review traced the configuration, session, request, error, rendering and export boundaries. The checks cover response-set cookie exclusion across requests, authority expiry during a batch, concurrent refresh, canonical links and inert text. The browser test stages a synthetic baseline and compares the full audit view before and after GitHub operations. [Integration decision](../../docs/adr/SG-GH-01-github-insights.md)

## Verification record

Executed from disposable copies under ignored `build/sg-gh-01-01a25ff8`. Windows used Python 3.12.7, Git 2.53.0.windows.2, Node 26.3.0, TypeScript 5.9.3, and Chromium 158.0.8127.108. Reused locked installed dependencies. Test profiles used synthetic repositories, temporary SQLite state, mock GitHub responses and an unset ambient Groq key. Ordinary-user Windows IPC, loopback and Chromium ran through scoped execution. The CLI does not offer live activation. Runtime dependency and lock files retain their baseline versions.

| Check | Observation |
|---|---|
| Full regression and Playwright | `python -u -E -s -B -m unittest discover -s tests -v` passed 286/286 in 295.469 seconds with zero skips. Both browser variables pointed to the installed Chromium. The run exercised all 270 baseline tests and 16 new checks. |
| Final focused GitHub adapter, ingress and Chromium | `python -u -E -s -B -m unittest discover -s tests -p "test_github_insights*.py" -v` passed 16/16 in 4.514 seconds. This final run included the long-description narrow-screen fixture, final navigation and status markup, and profile-specific package assertions. |
| Frontend unit tests | `npm.cmd test --prefix frontend` passed 6/6. |
| Strict frontend type check | The locked TypeScript CLI passed with `--noEmit --allowJs --checkJs --strict --target ES2022 --module NodeNext --moduleResolution NodeNext --lib ES2022,DOM,DOM.Iterable` on `workflow.mjs`, `controlled-client.mjs`, `local-client.mjs` and `github-client.mjs`. |
| Static builds and packaging | `node build.mjs local`, `node build.mjs hosted` and `node build.mjs controlled` passed from `frontend`. `python -B codex-evidence/implement/sg05i_g8_verify.py --exports` verified 15 files and nine resolved resources per export, zero matches for 162 protected markers in Hosted Demo and the synchronized metrics SHA-256 `ac61848571baeadbdb0086f02cac413cf8b9722075bef8f069de3f6dc0e7382f`. The final browser tests checked both non-local exports for the private GitHub route, GitHub API origin and mock repository marker, and verified the synthetic label appears only in Hosted Demo. |
| Supplemental isolation scan | For each of the Hosted and Controlled exports, scanned all 15 files for 150 typed identifiers from the seven G8/G9 JSON receipts using the existing `fixture_identifiers` extractor, plus nine recovery or GitHub boundary markers. Zero matches. Chromium observed same-origin static GETs only in Hosted Demo. |
| Model, document and quality checks | `python -B -m scripts.generate_model_report` validated the ledger and regenerated both reports and the public mirror. The focused generator suite passed 16/16. `python -B experiments/sg04r/validate_documents.py` checked 404 links, all 68 requirement mappings, normative hashes and 12 open conditions. The existing G8 verification script matched all 58 original criterion and scenario identities. Scoped Ruff lint and format and `git diff --check` passed. |

The first focused TDD run failed on the expected missing adapter. Restricted Windows async test attempts did not complete and were stopped. Scoped execution allowed IPC. The first scoped pass caught a fixture encoding issue for an escaped surrogate. Using a JSON wire fixture with an escaped surrogate exercised projection and passed. Test and build output stays in the ignored scratch directory.

## Files and handoff

| Area | Files |
|---|---|
| Backend | `specguard/github_insights.py`, `specguard/app.py`, `specguard/server.py`, `specguard/__main__.py` |
| Frontend | `frontend/components/GitHubInsights.jsx`, `LocalGitHubInsights.jsx`, `HostedGitHubInsights.jsx`, `github-client.mjs`, `Workspace.jsx`, `workflow.mjs`, `frontend/pages/index.jsx`, `frontend/styles.css` |
| Tests | `tests/test_github_insights.py`, `test_github_insights_browser.py`, `test_local_ingress.py`, `frontend/checks/workflow.test.mjs` |
| Documentation | `README.md`, `PLANS.md`, `docs/architecture/README.md`, `docs/adr/README.md`, `docs/adr/SG-GH-01-github-insights.md` |
| Evidence | This closure, `codex-evidence/EVIDENCE_INDEX.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml`, `MODEL_USAGE.csv`, `MODEL_REPORT.md`, `MODEL_METRICS.json`, and the regenerated `frontend/public/analytics/model-metrics.json` mirror |

| Completion item | Disposition |
|---|---|
| GitHub Insights component | Implemented for controlled Local Engineering and static Hosted Demo. |
| Offline verification | Passed, including both browser profiles and the audit regression. |
| Live GitHub connectivity | **Blocked.** Requires separate authorization for egress and verification of the intended live profile. No integration request reached GitHub. |
| Hosted Demo isolation | Passed static packaging and Chromium checks. Live Vercel hosting was outside this verification. |
| Controlled component PR | Ready for developer review and manual publication on `feat/sg-github-integration`. The candidate remains uncommitted. |
| P0 acceptance | Pending all original formal criteria and scenarios under SG-05J. The G9 classifications, including the two supported-profile Git observations still needed, remain in force. |
| D01–D12 | All **OPEN**. |

The unauthenticated REST contract can be rate limited. PR status is limited to open, draft and closed, and recent lists are limited to ten entries each. The original verification evidence, G9 closure artifacts and acceptance definitions were preserved. [Remaining proof and handoff](../../PLANS.md#consolidated-remaining-work)
