# Phase 06 | DEBUG & IMPROVE | SG-SUB-03B — Final UI/UX and Onboarding Stabilization

December 13, 2026, Asia/Calcutta. Registry classification `P06 / debug_improve / remediation / unavailable / contemporaneous`. Codex Desktop reported `gpt-6.2-sol` at `medium` for bounded UI, protected workflow verification and evidence. Session `01a26fac-7cfe-7800-8b7a-94326fceee8d`, execution `01a26fac-7f9c-7781-ac05-3da2d837d831`. Starting branch `codex/sg-sub-01-sample-audit` at `181bd179cdd72482e7dcc4d86fe384b683d2a607` contained the accepted, uncommitted SG-SUB-03A work and earlier submission evidence. [Accepted walkthrough checkpoint](SG-SUB-03A.md) · [Independent closure](../test/SG-SUB-02B.md)

## Finding dispositions

| Finding | Disposition |
| --- | --- |
| W-05 | The responsive, vertically resizable JSON editor shows the criterion and rule source, preserves indentation and scoped edits, and documents the five supported rule types. Order export supplies a predefined rule for SG-R024-AC01 only. |
| W-12, W-13 | Feedback appears beside trace decisions, the rule editor, case review, JUnit import, assertion reviews and History. Returned state distinguishes new drafts, equivalent rules and reviews, retained reports, successful actions and rejected submissions. Backend error details remain visible. |
| W-08, W-20 | Requirements identifies the staged specification and its revision. The page header identifies the viewed baseline, pinned Git commit and specification digest. The file picker is labelled as first intake or a proposal for a later revision. The prepared sample stages its bundled specification through the existing intake route. |
| W-14, W-15 | History marks the current and viewed baselines. An earlier baseline opens read-only, with return to current and an explicit integrity recheck. Approving a revision already captures the outgoing baseline’s verdicts. Local Engineering has no manual snapshot command. The UI shows captured verdicts and the current evaluation for the pinned baseline. |
| W-16, W-17 | Capabilities distinguish availability, profile configuration, pending qualification and mode restrictions. Existing gate IDs and enforcement remain in place. |
| W-01 | The workspace explains that confirmed links are read-only. The existing review operation rejects already reviewed candidates. Adding another manual link creates a separate confirmed mapping. Trace reversal requires new lifecycle semantics and is deferred. |
| W-22 | Overview presents both paths, the sidebar shows the active profile and workspace, and Sign out ends the session and returns to Overview. Switching profiles uses a distinct terminal launch, fresh code and separate SQLite state. |
| W-04, W-07, W-11, W-21 | SG-SUB-03A regression coverage for criterion association, rule and review retries, and persisted sample state stays in the focused run. |
| W-09 | Withdrawn by the owner. |

Deferred scope includes automatic sample cloning or reset, preliminary static verdicts, a visual rule builder, broader Evidence Vault changes, a new historical snapshot system, and an in-app workspace switch. No additional numbered walkthrough findings were supplied with the brief or the accepted SG-SUB-03A checkpoint.

## Onboarding and submission feasibility

1. **Explore sample audit.** Run `npm.cmd run build --prefix frontend`, prepare an unused private folder with `python -m scripts.prepare_sample_audit <sample-folder>`, and launch `python -m specguard --synthetic-workflow <sample-folder>/profile.json` from an interactive terminal. Open the printed loopback URL and enter the terminal code. In Overview, select **Stage sample audit** on Order export. The bundled Markdown and Git pin are submitted through ordinary protected staging.
2. **Audit your repository.** Create an operator profile with the absolute paths to a disposable local synthetic Git repository, an unused SQLite database in an existing private directory, trusted Git and Node, and a list of full commit IDs. Launch `python -m specguard --synthetic-workflow <custom-profile.json>`, open its printed URL and enter its terminal code. Choose **Open specification intake** under **Audit your repository**, select the pinned commit and Markdown or YAML, upload the specification, and select **Stage baseline**.
3. **Switch or reopen.** Select **Sign out** in the sidebar, stop the terminal process and launch the desired profile. Use the new terminal code. For a saved audit, reuse its profile and SQLite path. For two independent audits of the same repository and commit, use separate databases. [PowerShell setup](../../README.md#audit-your-repository)

The planned Loan API custom intake is feasible with the current synthetic profile architecture. The rehearsal submits the same Order export commit and Markdown through a separate custom process and fresh database. Loan API creation, unannotated semantic trace qualification, actual independent JUnit acquisition and origin registration, verdict outcomes and Playwright recording are future work. Live Groq dispatch and the native runner stay gated. D01–D12 and formal SG-05J entry remain open. SG-SUB-04A is the AI assessment, with qualification and activation subject to the existing authorization.

## Verification and changed paths

Verification logs are under `build/sg-sub-03b-01a26fac/`. Application checks use a disposable source copy, Python 3.12.7, Node 26.3.0, Chrome 158.0.8127.108, the installed locked dependencies, and private temporary SQLite and fixture Git directories. The default-sandbox backend run stalled and was canceled after the scoped Windows subprocess run succeeded. Browser checks used scoped Chrome IPC and IPv4 loopback or intercepted requests. Hosted Demo is checked as a local static export. Vercel runtime is outside this session. No runtime dependency or activation changes.

| Check | Observed result |
| --- | --- |
| `python -m unittest -v test_local_workflow test_evidence_vault test_adversarial_rules test_workspace` | **54 passed.** Includes rule equivalence, criterion binding, assertion retries, revisions, authorization, runner denials and evidence integrity. |
| Local Engineering browser rehearsal | **Four passed.** The Order export walkthrough ended with one verified, one failed and one unresolved criterion and an identical audit on same-profile restart. With the same commit and specification, a fresh custom profile staged a distinct baseline ID with no reports, cases or reviews. The custom revision test exercised a duplicate report, malformed XML rejection, automatic historical capture and integrity recheck. The other methods exercised inert runner controls and session bootstrap and sign-out. |
| Hosted Demo browser rehearsal | **One passed.** Keyboard navigation and static isolation at supported viewports. |
| Browser checks on the final exports | **Four passed**, including the two repeated capability checks, local bootstrap and revocation, and GitHub Insights audit isolation after sign-out. **Seven distinct browser methods passed** across the rehearsals and final checks. |
| `npm test --prefix frontend` | **Eight passed.** |
| `npm run build --prefix frontend` and `npm run build:hosted --prefix frontend` | Both succeeded. Each produced a 15-file static export with the SG-SUB-03B analytics payload. |
| `python -m scripts.generate_model_report` and `test_generate_model_report` | Ledger validation succeeded and **17 passed**. Historical ledger bytes were preserved and the two generated metrics copies match. |
| Ruff and `git diff --check` | Lint, Python formatting and whitespace checks passed. |

The nine changed product and test inputs match the checked copy (sorted path and raw SHA-256 inventory digest `dff63edb405989c15f3aca3fb009dd53568f98e48534cd87c8ceb9e799a65d1f`). Both final exports and the two generated workspace metrics files carry SHA-256 `b5b7da8ebe401f226ae34ddaf4c1efb021fa65e8d7351cdbb4023e295bd99568`. The approved Hosted Demo sample projection retains SHA-256 `9b7a70c3555af9a0c7989dbfa52bceefefeb530bffb6da23dca1ed9c3c33e21b`.

- User interface and session navigation in `frontend/components/Workspace.jsx`, `LocalSession.jsx`, `AuditGuidance.jsx` and `frontend/styles.css`. Authenticated workspace-kind projection in `specguard/local_workflow.py`.
- Browser coverage in `tests/test_local_workflow_browser.py` and `tests/test_workspace_browser.py`. Sign-out selectors in `tests/test_github_insights_browser.py` and `tests/test_local_ingress.py`. Setup in `README.md`.
- Evidence in this checkpoint, `PLANS.md`, `EVIDENCE_INDEX.md`, `LIFECYCLE_REGISTRY.yaml`, `MODEL_USAGE.csv`, generated `MODEL_REPORT.md` and `MODEL_METRICS.json`, and `frontend/public/analytics/model-metrics.json`.

## Git and controlled PR closure

The accepted SG-SUB-03A and this SG-SUB-03B work are uncommitted on the starting branch, with 28 modified tracked paths, 15 untracked paths and an empty index. After owner review and publication authorization, include both checkpoints in one controlled PR to `main`, review the uncommitted inventory for unrelated work, and bind CI and proof to the submitted commit. Merge and deployment each require owner authorization.

**READY FOR OWNER REVIEW**
