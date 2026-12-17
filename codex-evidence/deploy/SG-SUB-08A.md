# Phase 07 | DEPLOY | SG-SUB-08A | Runnable GitHub Release

**PARTIAL.** The Windows x64 release was prepared locally and passed the focused extracted-package checks on the development machine. Independent clean Windows qualification and first-time online setup remain open. Publication requires owner authorization and focused review. [Qualification receipt](SG-SUB-08A/receipt.json) · [Release notes and publication steps](../../release/windows/RELEASE-NOTES.md) · [Quickstart](../../release/windows/QUICKSTART.md)

## Candidate and scope

Use tag `v0.1.0` at the approved application and frontend source commit `020595845de1eedf382e44678ba479716a1fe119`. The local candidate is `dist/sg-sub-08a/SpecGuard-0.1.0-windows-x64.zip`, 5,369,819 bytes, SHA-256 `a4912f7a6165cedc2fff3c286c28b70b974820328dc43155be4ce0be1200fcf3`. The ZIP adds packaging scripts, instructions, attribution, the prebuilt Local export, the locked parser and the two sample inputs. The pinned application code, application lock, Loan bundle and synthetic Markdown came from Git archive.

The shipped parser uses Babel parser 7.29.15 and TypeScript 5.9.3 with locked dependencies. Setup uses existing app and Loan locks with uv, package wheels and Windows CPython 3.12.7. The build uses Node 26.3.0 and npm 11.16.0. Launch also requires trusted Git and Node on PATH and an interactive terminal. Browsers connect only to the printed IPv4 loopback listener. The judge needs no GitHub or AI credential. The profile enables Loan's scoped preview and restricted native suite. GitHub API transport and live AI remain gated. Custom profiles consume pinned public Git objects and synthetic specifications and reports.

Setup provisions per-user state separately from the package and separates prepared source inputs and audit databases. Both sample profiles can be reopened by workspace ID. `-Fresh` creates a new ID with its own database. A per-state lease prevents setup or another packaged launch from modifying that state concurrently. The standalone custom profile option uses the existing explicit profile format. No product feature, capability activation, runtime lock, hosted site or hosted asset changed.

## Extracted-package verification

Source and npm installs lived in an isolated staging directory. The frontend build initially encountered Webpack's path restriction in the sandbox temporary directory, so the clean archive was rebuilt in a workspace path with spaces. `npm ci --offline --ignore-scripts --no-audit --no-fund` passed for both lockfiles, then `npm.cmd run build --prefix <stage>/frontend` produced the Local export. Assembly used `python -B -m scripts.build_windows_release <stage> dist/sg-sub-08a`. The archive scan validated the external checksum and every manifest entry and checked for scoped credential patterns, known host paths, caches, databases, and unexpected executable content.

Setup and repeat setup ran from the ZIP in a fresh directory on Windows x64 build 26300. Both the extraction and state paths contained spaces. The initial machine's `py.exe` could not discover its installed interpreter. The final setup checks the PATH interpreter and tries the launcher when necessary. The application and Loan environments were newly installed from the lockfiles. The test used a scoped offline uv cache populated from the previously approved caches, with no dependency on the original checkout or its virtual environment at runtime. Chrome 158.0.8127.108 ran with separate browser tooling and loopback-only routing. The browser driver launched the shipped PowerShell script in a Windows pseudo console, authenticated with the code it printed and stopped each server before reopening. The original working tree remained present on the host.

| Check | Observed result |
| --- | --- |
| Loan specification and static analysis | 6 requirements, 13 criteria, 23 indexed artifacts, partial scope and 6 potential requirement gaps. The approved source and assertion spans matched. The scoped preview was exercised and there were zero provider dispatches. |
| Loan restricted native execution and evidence | 31 passed and 3 expected failures. Zero skips and errors. JUnit, the process log, the report origin, pinned source and execution ID were checked. Five reviews yielded 1 Verified, 3 Failed and 9 Unresolved. |
| Order sample | Authored JUnit imported with a matched origin. Two reviews yielded 1 Verified, 1 Failed and 1 Unresolved. |
| Persistence, reset and relocation | Loan and Order exports matched byte for byte after reopening. Loan SQLite integrity was OK. For both samples fresh launches opened empty audit workspaces and preserved the previous database hashes. A second extraction reopened the same saved Order workspace and reproduced its export. |
| Custom public-source audit | Local Git-object copy of the published SpecGuard SHA, with no alternates. A synthetic YAML specification staged and static analysis returned partial scope. GitHub Insights remained gated. This test used the published commit's objects from a local bundle. |
| Browser and development analytics | Desktop Loan and 390-pixel Order views worked. The approved 164-entry snapshot had eight phase cards. Test selected 19 records, then the recorded GPT-6.2 Sol model filter narrowed it to 15 and updated the effort bars. Reset, timeline date selection and the three SG-SUB-06 milestone matches worked. |
| Prerequisite checks | Missing Python, Git, Node, app setup, parser or Loan dependencies produced specific recovery messages. |

## Review and recording handoff

Use the exact candidate and checksum on a clean Windows x64 machine or VM. Exercise first-time online setup with the documented tools, both sign-ins, the fixed Loan run, one reviewed evidence path, one reopen and one fresh workspace. Review the ZIP notices and owner distribution rights before publishing. Use the public Engineering verification run recorded for the approved source SHA. The static Hosted Demo remains the supplementary preview. Publication, tag creation, upload and the final video are pending.

For SG-SUB-09, use `.\Launch.ps1 -Sample Loan -Fresh` for a blank main take, then retain the printed workspace ID for pickups. Use `.\Launch.ps1 -Sample Order -Fresh` for the authored import shot. Use the approved 164-record analytics snapshot served by the candidate. The storyboard adds an interactive engineering segment and keeps the full product sequence within 4:45. Use the validated release as the primary end-card link once it is published. [Storyboard](../test/SG-SUB-08/SG-SUB-09-storyboard.md) · [Prior product walkthrough](../test/SG-SUB-08.md) · [Production closure](SG-SUB-07-production-closure.md)

## Development tracking

Session `01a2845a-69df-7a53-a680-0683652e2785`, execution `SG-SUB-08A-20261217-01`, P07 `deploy`, activity `deployment`, execution mode `unavailable` and origin `contemporaneous`. The owner confirmed the `Sol` display label and `medium` effort. The exact model version and measurements are unavailable. Medium fit the bounded packaging and cross-layer verification.

The consolidated deferred patch in `build/sg-sub-08a/consolidated tracking` adds the existing SG-SUB-07 closure and SG-SUB-08 walkthrough rows alongside SG-SUB-08A. Registry mappings were prepared before the new rows. The 167-record projection regenerated twice with identical outputs and the patch passed `git apply --check`. All 17 model report tests passed. The tracked release ledger, report, both analytics JSON copies and the historical deferred patches retain their bytes so the current release snapshot and CI parity stay aligned. Apply the consolidated patch in a separately authorized tracking update.
