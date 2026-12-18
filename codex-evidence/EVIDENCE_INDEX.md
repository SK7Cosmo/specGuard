# Evidence index

[SG-P06-GIT-01 Windows snapshot timeout regression](debug-improve/SG-P06-GIT-01.md) records the reproduced coarse-clock failure, the bounded worker-join correction and focused Windows validation.

[SG-SUB-09B.10A public product showcase](deploy/SG-SUB-09B.10A.md) records local candidate validation, the separate static showcase export, media integrity pins and the pending revised-media and owner-publication boundary.

[SG-SUB-09B final showcase correction](deploy/SG-SUB-09B.md) records the reproduced GitHub Insights limitation, owner-authorized public SpecGuard metadata, selective media and caption changes, final local validation, and publication handoff.

This index maps lifecycle stages to their evidence locations. Add links to concrete artifacts as work occurs; keep planned evidence distinct from completed evidence.

| Stage | Evidence directory | Current state |
|---|---|---|
| Understand | [understand/](understand/) | Completed: [SG-01 desk research and discovery record](understand/SG-01.md); initial user and first target confirmed; technical decisions deferred to Specify/Design |
| Specify | [specify/](specify/) | Completed: [SG-02 requirements baseline and documentation validation](specify/SG-02.md); SG-03D secret-handling policy and criteria documented in the review closure |
| Plan | [plan/](plan/) | Framework initialized; milestone plan and [SG-00 initialization record](plan/SG-00.md) |
| Design | [design/](design/) | SG-04A through SG-04E evidence preserved. [SG-04R lifecycle restructuring](design/SG-04R.md), [lifecycle ADR](../docs/adr/SG-04R-lifecycle-restructuring.md), [implementation decisions](../docs/adr/SG-04R-implementation-decisions.md), and [consolidated roadmap](../docs/design/SG-04R-implementation-roadmap.md) define prospective component-level activation. D01–D12 remain OPEN. |
| Implement | [implement/](implement/) | [SG-05A Foundation and Local Authority](implement/SG-05A.md), [SG-05A-META lifecycle and Vercel readiness](implement/SG-05A-META.md), [Vercel deployment readiness ADR](../docs/adr/SG-05A-vercel-readiness.md), [SG-05C Requirement DNA and Safe Git Ingestion](implement/SG-05C.md), [SG-05C-R1 Markdown and secret-inspection remediation](implement/SG-05C-R1.md), and [SG-05D Static Traceability and Ghost Detection](implement/SG-05D.md). SG-05D records controlled snapshot analysis and the original acceptance-case mapping with activation gates open. |
| Verify | [verify/](verify/) | [SG-00B report generator tests](verify/SG-00B-tests.md): 10 tests passed |
| Test | [test/](test/) | [SG-P05-T01 integrated product test](test/SG-P05-T01.md), [73-row coverage matrix](test/SG-P05-T01-coverage.csv), [P06 findings](test/SG-P05-T01-findings.md) and [offline gate review packets](test/SG-P05-T01-gate-packets.md). |
| Test review | [test/](test/) | [SG-P05-T02 independent review and final bounded TEST disposition](test/SG-P05-T02.md), [browser observations](test/SG-P05-T02-browser.json), [gate packet dispositions and P06 backlog](test/SG-P05-T02-handoff.md). Formal SG-05J remains blocked. |
| Debug & Improve | [debug-improve/](debug-improve/) | [SG-P06-R01 integrated UX remediation](debug-improve/SG-P06-R01.md), [browser regression driver](debug-improve/sg_p06_r01_browser.py), [before](debug-improve/SG-P06-R01/before/browser.json) and [after](debug-improve/SG-P06-R01/after/browser.json) receipts. [SG-P06-R01R1 independent closure](debug-improve/SG-P06-R01R1.md), [independent driver](debug-improve/sg_p06_r01r1_browser.py), [sanitized baseline](debug-improve/SG-P06-R01R1/baseline-browser.json), [candidate](debug-improve/SG-P06-R01R1/candidate-browser.json) and [runtime digests](debug-improve/SG-P06-R01R1/runtime-sha256.json). R01R1 closed T01-01, recorded T01-02 as partially remediated and held the controlled component PR for R01R1-01. The current R01F2 disposition is below. |
| Review | [review/](review/) | [SG-03 independent requirements review](review/SG-03-requirements-review.md), [SG-03A development-constraint revision](review/SG-03A.md) and [ADR 0002](../docs/adr/0002-milestone-driven-development-baseline.md), [SG-03B requirements remediation](review/SG-03B.md) with the [M3 Design decision register](../docs/adr/SG-03B-design-decision-register.md), [SG-03C independent re-review](review/SG-03C.md), [SG-03D conditional closure](review/SG-03D.md), and [SG-04C independent architecture/security review](review/SG-04C.md): NOT READY FOR IMPLEMENTATION; 14 findings; all D01–D12 OPEN; product-owner approval pending |
| Automate | [automate/](automate/) | [SG-00B model tracking and report automation](automate/SG-00B.md) |

The December 12 SG-P06-R01R1 repeat verification confirmed the trace closure and the session-loss blocker on the R01 candidate. [Repeat review](debug-improve/SG-P06-R01R1.md#december-12-repeat-verification) · [Sanitized receipt](debug-improve/SG-P06-R01R1/replay-20261212.json)

[SG-P06-R01F1](debug-improve/SG-P06-R01F1.md) records the session lifecycle remediation and handoff to independent review. Both same-grant response orders and a prior-grant denial control passed on the corrected candidate. [Focused driver](debug-improve/sg_p06_r01f1_browser.py) · [Browser receipts](debug-improve/SG-P06-R01F1/)

[SG-SUB-01](debug-improve/SG-SUB-01.md) records the protected sample journey, audit summary and evaluator guidance. [Owner-approved static sample inventory](debug-improve/SG-SUB-01-public-sample-proposal.json)

[SG-SUB-02](test/SG-SUB-02.md) independently verified the frozen submission candidate and recorded bounded corrections. [Candidate and static exports](test/SG-SUB-02-candidate.json)

[SG-SUB-02A](debug-improve/SG-SUB-02A.md) records the bounded corrections, reproductions and independent closure handoff. [Corrected candidate and verification inventory](debug-improve/SG-SUB-02A-candidate.json)

[SG-SUB-02B](test/SG-SUB-02B.md) verifies the corrected candidate, closes both required findings and records the profile walkthrough for controlled PR readiness.

[SG-SUB-03A](debug-improve/SG-SUB-03A.md) records the owner walkthrough fixes, focused regressions and Local Engineering sample recovery.

[SG-SUB-03B](debug-improve/SG-SUB-03B.md) records final walkthrough dispositions and verification of both Local Engineering entry paths.

[SG-SUB-03-CLOSURE](debug-improve/SG-SUB-03-CLOSURE.md) records owner acceptance and the controlled Git publication scope.

[SG-SUB-03B-R1](debug-improve/SG-SUB-03B-R1.md) records the PR #26 correction for unchanged field-rule resubmission.

[SG-SUB-04A](test/SG-SUB-04A.md) qualifies the offline AI baseline and records the prerequisites holding live activation.

[SG-SUB-04B.1](implement/SG-SUB-04B.1.md) records the disabled Local Engineering AI integration candidate and the independent SG-SUB-04B.2 qualification prerequisites.

[SG-SUB-04B.2](test/SG-SUB-04B.2.md) independently reviews the frozen AI candidate and consolidates the applicable gate and controlled HTTPS authorization prerequisites.

[SG-SUB-04B.3](test/SG-SUB-04B.3.md) preserves the G5 preflight and revised assurance scope, reconciles the first live transport and `invalid-quote` rejection, and records the successful live deterministic span selection, attributed review and merge handoff.

[SG-SUB-04C](implement/SG-SUB-04C.md) records the standalone Loan API revision, specification, optional executed JUnit, focused compatibility checks and native runner handoff.

[SG-SUB-04C.1](implement/SG-SUB-04C.1.md) records the restricted native Loan API runner, observed executions, reviewed verdicts, profile checks and independent review status.

[SG-SUB-04C.2](test/SG-SUB-04C.2.md) records the independent native runner review and [replayed evidence](test/SG-SUB-04C.2/replay.json). The original review held merge and SG-SUB-04D pending a run-level process log download in Evidence Vault.

[SG-SUB-04C.3](debug-improve/SG-SUB-04C.3.md) records the run-level process log download remediation and the candidate for focused independent closure.

[SG-SUB-04C.4](test/SG-SUB-04C.4.md) closes the process log download finding. The candidate is approved for the existing PR and merge workflow, with SG-SUB-04D ready to begin after merge. [Focused replay receipt](test/SG-SUB-04C.4/replay.json)

[SG-SUB-04D](test/SG-SUB-04D.md) records the completed Local Engineering Loan API walkthrough, one live Groq trace, native evidence and the deterministic comparison. [Audit receipt](test/SG-SUB-04D/replay.json)

[SG-SUB-04D.R](test/SG-SUB-04D.R.md) independently approves the frozen SG-SUB-04D candidate for the commit, pull request and merge workflow. PR #30 merged the approved candidate.

[SG-SUB-05](automate/SG-SUB-05.md) records public Git pinning, the keyless engineering workflow and local verification. The [independent review](test/SG-SUB-05.R.md) approves commit, push and PR creation. Merge awaits successful GitHub-hosted CI and artifact verification.

[SG-SUB-05.CI-01](automate/SG-SUB-05.CI-01.md) records the PR #31 analytics line-ending fix and focused Windows replay. The [independent remediation review](test/SG-SUB-05.CI-01.R.md) approves staging, commit and push to PR #31. The owner subsequently confirmed GitHub Actions passed, and PR #31 merged.

[SG-SUB-06](implement/SG-SUB-06.md) records the dedicated Codex Development Analytics dashboard, the ledger and static-export reconciliation, and the local verification candidate for independent review. Vercel deployment is tracked in SG-SUB-07.

[SG-SUB-06.R](test/SG-SUB-06.R.md) independently approves the frozen dashboard candidate for the owner to apply the tracking patch and open a pull request. Merge requires owner visual acceptance and successful Engineering verification with its artifact. Live Vercel verification belongs to SG-SUB-07.

[SG-SUB-06.CI-01](automate/SG-SUB-06.CI-01.md) records the focused fix for the ambiguous generic Sol Playwright assertion in PR #32. The previous independent approval applies to the unchanged candidate. Merge awaits successful Engineering verification and artifact inspection for the corrected revision.

[SG-SUB-07](deploy/SG-SUB-07.md) records the initial Vercel qualification and independent review. The [final production closure](deploy/SG-SUB-07-production-closure.md) confirms the approved release, matching CI and deployment, and signed-out verification.

[SG-SUB-08](test/SG-SUB-08.md) passes the protected Local Engineering walkthrough with the approved Loan API pin, native execution, five reviewed assertions and byte-identical export after restart. [Audit receipt](test/SG-SUB-08/receipt.json) · [SG-SUB-08A runnable-release handoff](test/SG-SUB-08/SG-SUB-08A-handoff.md) · [SG-SUB-09 storyboard](test/SG-SUB-08/SG-SUB-09-storyboard.md)

[SG-SUB-08A](deploy/SG-SUB-08A.md) records the local Windows ZIP, extracted-package validation, clean-machine gate and consolidated deferred tracking. [Qualification receipt](deploy/SG-SUB-08A/receipt.json) · [Release notes](../release/windows/RELEASE-NOTES.md)

[SG-SUB-08A.R1](deploy/SG-SUB-08A.R1.md) independently verifies the exact Windows candidate, first-time online setup and focused runtime behavior. Publication is conditional on owner disposition of the clean-Windows acceptance item, distribution rights and authorization. [Independent receipt](deploy/SG-SUB-08A.R1/receipt.json)

[SG-SUB-08A owner acceptance and publication](deploy/SG-SUB-08A-publication.md) records the submission-specific Windows amendment, conditional authorization and redistribution blocker in the exact ZIP.

[SG-SUB-08A.P1](deploy/SG-SUB-08A.P1.md) records the rebuilt candidate, browser and parser notice inventory, exact archive delta, focused smoke and outstanding publication gates. [Candidate verifier](deploy/SG-SUB-08A.P1/verify_candidate.py)

[SG-SUB-08A.P1.R1](deploy/SG-SUB-08A.P1.R1.md) conditionally approves the corrected ZIP after separate archive and upstream license verification, favicon provenance reproduction and a remote tag check. Owner redistribution confirmation remains open.

[SG-SUB-08A final release](deploy/SG-SUB-08A-release.md) records the owner's rights confirmation, publication at the approved source SHA, and verified signed-out downloads for the ZIP and sidecar. [Public release](https://github.com/SK7Cosmo/specGuard/releases/tag/v0.1.0) · [Publication receipt](deploy/SG-SUB-08A-release/receipt.json)

[SG-SUB-09A](deploy/SG-SUB-09A.md) records the validated captioned Local Engineering master, 15 screenshots and the frozen analytics capture. [Validation receipt](deploy/SG-SUB-09A/validation.json)

[SG-SUB-09A.1](deploy/SG-SUB-09A.1.md) records the separate narrated showcase, voice generation, timeline alignment and media validation. [Validation receipt](deploy/SG-SUB-09A.1/validation.json)

SG-P06-R01F2 independently closed T01-02 and R01R1-01, retained T01-01 closure and cleared the combined R01 candidate for a controlled component PR. P06 remains in progress. [Closure report](debug-improve/SG-P06-R01F2.md) · [Independent browser driver](debug-improve/sg_p06_r01f2_browser.py) · [R01 receipt](debug-improve/SG-P06-R01F2/ordering-prior.json) · [F1 receipt](debug-improve/SG-P06-R01F2/ordering-candidate.json) · [Preservation receipt](debug-improve/SG-P06-R01F2/preservation.json)

SG-P06-R02 verified the merged R01 component and recorded the synthetic performance baseline. [Verification and performance report](debug-improve/SG-P06-R02.md) · [Protocol](../benchmarks/SG-P06-R02.md) · [Measurement driver](../benchmarks/sg_p06_r02.py) · [Regression method results](debug-improve/SG-P06-R02/regression.csv) · [Raw performance samples](debug-improve/SG-P06-R02/performance.json) · [Incomplete attempts](debug-improve/SG-P06-R02/measurement-attempts.json) · [Requirement mapping](debug-improve/SG-P06-R02-requirements.md) · [Remaining delivery work](debug-improve/SG-P06-R02-delivery.md)

SG-P06-R02F1 verifies the corrected replay setup for the PR #22 P2 finding. [Replay verification addendum](debug-improve/SG-P06-R02F1.md)

SG-P06-R03 reconciles and replays the D02, D05 and D07 packets on the merged PR #22 baseline. All three remain OPEN with partial evidence. [Review and focused results](debug-improve/SG-P06-R03.md) · [Gate-specific owner and reviewer decisions](debug-improve/SG-P06-R03-gate-decisions.md)

SG-P06-R04A records the runner approval search and submits the consolidated contract for owner and independent platform/security review. [Evidence and handoff](debug-improve/SG-P06-R04A.md) · [Proposed contract and qualification procedure](../docs/adr/SG-P06-R04A-runner-contract.md)

SG-P06-R04B independently reviewed the proposed contract and requires revision before an inert implementation approval. The review records the owner decision matrix and separate physical qualification obligations. [Review and approval boundary](debug-improve/SG-P06-R04B.md)

SG-P06-R04C proposes dispositions for all 11 findings and freezes R04C.1 for focused independent re-review. Owner and technical approvals and native qualification are pending. [Frozen contract](../docs/adr/SG-P06-R04C-runner-contract.md) · [Remediation, owner decisions and handoff](debug-improve/SG-P06-R04C.md)

SG-P06-R04D independently verified R04C.1 and requires revision before fixture-only approval. Four findings closed at the contract level. Six still affect fixture implementation and one still affects physical qualification. [Dispositions, counterexamples and owner decision matrix](debug-improve/SG-P06-R04D.md)

SG-P06-R04E freezes R04E.1 with proposed source, timing, authority, admission and recovery corrections and an expanded physical observation plan. Independent re-review and digest-bound fixture-only approval are pending. [Frozen successor](../docs/adr/SG-P06-R04E-runner-contract.md) · [Evidence and decision package](debug-improve/SG-P06-R04E.md)

SG-P06-R04F independently re-reviewed R04E.1. The historical counterexamples have determinate outcomes. R04F-01 requires a revision to settle the explicitly designated shared-session case through admission before fixture-only approval. Physical qualification remains outstanding. [Review and held decision package](debug-improve/SG-P06-R04F.md) · [Independent checks](debug-improve/sg_p06_r04f_checks.py)

SG-P06-R04G freezes R04G.1 with a single proposed role-binding predicate for grant issuance, START and durable admission and exact replay under protected-read authority. R04G handed the freeze to R04H for independent review before explicit digest-bound fixture approval. [Frozen successor](../docs/adr/SG-P06-R04G-runner-contract.md) · [Evidence and approval package](debug-improve/SG-P06-R04G.md) · [Focused checks](debug-improve/sg_p06_r04g_checks.py)

SG-P06-R04H independently closed R04F-01 at the contract level and found R04G.1 ready for explicit fixture-only approval. Owner and designated platform/security dispositions, native enforcement and physical qualification remain pending. [Review and digest-bound owner package](debug-improve/SG-P06-R04H.md) · [Static verification](debug-improve/sg_p06_r04h_checks.py)

SG-P06-R04I is complete with FIXTURE-ONLY IMPLEMENTATION AUTHORIZED against R04G.1. The checkpoint verifies the seven owner approvals, both independent technical receipts, and the applicable pins. It distinguishes satisfied SG-05H BUILD entry from the fixture evidence obligations. [Approval checkpoint](debug-improve/SG-P06-R04I.md) · [Bounded handoff](debug-improve/SG-P06-R04I.md#implementation-boundary-and-handoff)

SG-P06-R04J returned a favorable independent platform disposition on R04G.1 for D-RUN-01–06 and a separate favorable disposition on the dual-role rule, both at the frozen digest and within the inert fixture scope. Native enforcement and physical qualification remain pending. [Platform receipt](debug-improve/SG-P06-R04J.md)

SG-P06-R04K returned a favorable independent security disposition on R04G.1 for D-RUN-01–06 and separately for the dual-role rule at the frozen digest. BUILD must supply independent oracles and pin effective attachments before fixture evidence reliance. Native enforcement and physical qualification remain pending. [Security receipt](debug-improve/SG-P06-R04K.md) · [Entry conditions](debug-improve/SG-P06-R04K.md#entry-conditions-and-handoff)

SG-05H-B01 verified the merged baseline and fixture-only authorization. Codec implementation and candidate checks are blocked at the independent oracle boundary. [BUILD preflight and resumption conditions](implement/SG-05H-B01.md)

SG-05H-B01A froze 27 positive and 200 denial codec oracles against R04G.1 and the incorporated R04C.1 clauses. The frozen author handoff is preserved. [Author checkpoint and packet digests](implement/SG-05H-B01A.md) · [Reviewer instructions](implement/SG-05H-B01A/REVIEW.md#required-separate-approval)

SG-05H-B01B verified the frozen bindings and held approval on the guest Git OID and implicit-directory alias denials. B01 can resume after the two controls are corrected, refrozen and independently approved. [Independent hold receipt and consolidated BUILD handoff](implement/SG-05H-B01B.md)

SG-05H-B01A-R1 froze the two guest-boundary corrections and 175 supplemental synthetic inventory, authority, lifecycle, recovery, custody and test-owned SQLite cases. Author verification passed. The complete packet awaits a separate scoped oracle approval. [Checkpoint and digests](implement/SG-05H-B01A-R1.md) · [Reviewer handoff](implement/SG-05H-B01A-R1/REVIEW.md)

SG-05H-B01B-R1 independently verified the frozen packet bindings and both guest corrections. Supplemental input and coverage findings block approval and keep the B01 hold in effect. [Attributable disposition, exact pins and remaining Option C budget](implement/SG-05H-B01B-R1.md)

SG-05H-B01A-R2 froze the seven-finding correction with both original codec packets preserved, 185 supplemental cases and bound graph variants. Author validation passed, and the B01B hold remains pending independent disposition. [Checkpoint and exact pins](implement/SG-05H-B01A-R2.md) · [Reviewer handoff](implement/SG-05H-B01A-R2/REVIEW.md)

SG-05H-B01B-R2 verified the frozen pins, both corrected guest denials, both Git READY controls, 185 supplemental pairs and 30 joined graphs. The host receipt chronology and repeated producer custody in the fresh-attempt uniqueness pair keep B01 on hold for owner reassessment. [Consolidated disposition and BUILD obligations](implement/SG-05H-B01B-R2.md) · [Independent audit](implement/SG-05H-B01B-R2-audit.py)

SG-05H-B01A-R3 refroze the two targeted corrections as an overlay over R2 with zero new cases. Author verification and the SQLite boundary checks passed. The B01B hold remains pending independent approval. [Checkpoint and exact pins](implement/SG-05H-B01A-R3.md) · [Reviewer handoff](implement/SG-05H-B01A-R3/REVIEW.md)

SG-05H-B01B-R3 independently closed the R2 host chronology and fresh-attempt custody findings, approved the exact effective oracle packet, and lifted the B01B hold for inert BUILD. The next session starts consolidated implementation, followed by independent candidate-evidence review. [Approval and direct BUILD handoff](implement/SG-05H-B01B-R3.md) · [Independent audit](implement/SG-05H-B01B-R3-audit.py)

SG-05H-B01 implemented the in-process Runner V2 codec and consolidated D-RUN-01–06 fixtures. The bound candidate passed 412 approved cases, with independent candidate-evidence review pending. [BUILD record](implement/SG-05H-B01-build.md) · [Candidate pins](implement/SG-05H-B01-build/candidate-pins.json) · [Expected and actual observations](implement/SG-05H-B01-build/candidate-cases.jsonl) · [Review handoff](implement/SG-05H-B01-build/REVIEW.md)

For public release, 27 BUILD logs carry a neutral Windows profile placeholder. The original bytes are retained in local evidence custody. The historical inventory keeps the original digests. [Publication log manifest](implement/SG-05H-B01-build/publication-manifest.json)

SG-05H-B02 independently verified the candidate identity and reproduced 412 observations, 30 joined READY graphs and 41 existing runner tests. Four mandatory implementation and harness findings block fixture approval and controlled component PR readiness. Full product regression and browser verification remain incomplete. [Candidate disposition and native readiness handoff](implement/SG-05H-B02.md) · [Verification log](implement/SG-05H-B02/verification.txt)

SG-05H-B02F binds the four fixture corrections to a revised candidate and targeted independent closure handoff. Author verification covers all 412 frozen cases, 30 READY joins, 41 runner regressions and eight controls that detect omitted checks. The product and browser verification gap remains open. [Remediation record](implement/SG-05H-B02F.md) · [Independent handoff](implement/SG-05H-B02F/REVIEW.md) · [Attachment inventory](implement/SG-05H-B02F/SHA256SUMS)

SG-05H-B02F-R independently reproduced the pinned results and closed B02-01 through B02-03. B02-04 remains open because the frozen writer and link-count denials stop before the collection-specific guard. Fixture approval and controlled disabled-component PR readiness are blocked. Native execution stays disabled and the product and browser gap remains open. [Independent disposition](implement/SG-05H-B02F-R.md) · [Review attachments](implement/SG-05H-B02F-R/README.md)

SG-05H-B02F2 corrects the two B02-04 collection tests on a detached candidate. Both reach READY and execute before denial, preserve all durable evidence on reopen, and detect suppression of the applicable predicate. The 412 frozen observations and all other transition rows match B02F. Independent B02-04 closure is pending. [Task record](implement/SG-05H-B02F2.md) · [Review handoff](implement/SG-05H-B02F2/REVIEW.md) · [Attachment inventory](implement/SG-05H-B02F2/SHA256SUMS)

SG-05H-B02F2-R closes B02-04 on the exact harness-only candidate. Both collection denials and their negative controls reproduced independently. B02-01 through B02-03 retain closure. Fixture correctness and evidence are approved, and the controlled disabled-component PR is technically ready for an owner decision. Product regression, browser and Vercel verification and native entry remain open. [Consolidated receipt](implement/SG-05H-B02F2-R.md) · [Native readiness handoff](implement/SG-05H-B02F2-R/NATIVE_READINESS.md) · [Attachment inventory](implement/SG-05H-B02F2-R/SHA256SUMS)

SG-05H-B02F2-META normalizes the development reporting projection and dashboard filters while preserving historical ledger rows and the approved fixture candidate. [Metadata evidence and verification](implement/SG-05H-B02F2-META.md) · [Controlled PR handoff](implement/SG-05H-B02F2-META-pr-handoff.md)

SG-05H-PR-R1 rejects START ticks earlier than validated SYNC in both inert fixture paths. Focused replay bounds the correction and preserves the publication evidence. [PR review remediation](implement/SG-05H-PR-R1.md)

SG-05H-PR-R2 invalidates current source readiness at terminal protocol denial and rechecks it at modeled launch boundaries. Frozen READY observations and the PR-R1 chronology guard are preserved. [PR review remediation](implement/SG-05H-PR-R2.md)

## Model tracking

The [SG-05D static analysis review](review/SG-05D.md) records seven reproduced findings at `e038d2d`, the separate GPT-6.2 Astra review execution, and the decision to require remediation before merge. The [review oracles](review/sg05d_cases.py) use disposable pinned fixtures.

The [SG-05D remediation record](implement/SG-05D-remediation.md) records passing reproductions for all seven findings and both prior-state controls. A separate GPT-6.2 Sol / High execution records the remediation under the existing SG-05D session. The applicable capability gates remain open.

The [SG-05D native PR remediation record](implement/SG-05D-native-pr-remediation.md) records the PR #3 head, the confirmed Python and TypeScript test-provenance defects, and passing regressions. The existing SG-05D session contains a separate GPT-6.2 Sol / High execution for this change.

The [SG-05E BUILD evidence](implement/SG-05E.md) maps SG-R020–SG-R028 to the original cases and controlled rule-generation fixtures. D02 and D12 remain OPEN. The draft, approval and test-link records are in memory pending applicable persistence and integration evidence.

The [SG-05E native PR remediation](implement/SG-05E-native-pr-remediation.md) records PR #4's revision collision, the passing reproduction controls and the separate GPT-6.2 Sol / Medium execution in the existing SG-05E session.

The [SG-05E combined-case conflict remediation](implement/SG-05E-combined-case-conflicts.md) records PR #4's cross-group and adjacent field-setup conflicts, the generation boundary fix and the separate GPT-6.2 Sol / Medium execution.

The [SG-05F BUILD evidence](implement/SG-05F.md) records the controlled JUnit intake, independently specified assertion and integrity oracles, criterion verdicts, and reopen/export checks. It maps the original acceptance cases and records the GPT-6.2 Sol / High execution and open activation gates.

The [SG-05F native PR remediation](implement/SG-05F-native-pr-remediation.md) records PR #5's approved-case conflict finding, passing reproductions and the separate GPT-6.2 Sol / Medium execution in the existing session.

The [SG-05G BUILD evidence](implement/SG-05G.md) records the exact payload and endpoint oracles, consent and response race checks, inferred-only proposals, and static export privacy verification. The developer confirmed GPT-6.2 Sol / High. D01, D04, D08, D10 and D11 remain OPEN.

The [SG-05G Groq follow-up](implement/SG-05G-groq.md) records the earlier offline provider checkpoint, independently specified Groq wire bytes, HTTPX mock-boundary checks, and separate requirements for controlled receivers and a provider smoke test. It preserves the original implementation evidence and open gates.

The [SG-05H entry and controlled-build evidence](implement/SG-05H.md) records the implementation team's KVM observation, disabled controller and simulated acceptance checks. [Provisioning and verification](../docs/adr/SG-05H-runner-provisioning.md)

The [independent SG-05H security review](review/SG-05H.md) records four P1 and two P2 findings and recommended remediation before controlled component PR review. The [independent fixture](review/sg05h_sqlite.py) ran 15 cases with ten passes and five failures on the reviewed baseline.

The [SG-05H remediation](implement/SG-05H-remediation.md) cross-references all 15 historical cases and records the implementation team's passing revised regressions for all six findings.

The [independent SG-05H re-review](review/SG-05H-re-review.md) recorded five fixed findings, one partial closure, and four additional findings on v3. The [v3 replay](review/sg05h_replay_v3.py) retains the 15 original assertions. The [component fixture](review/sg05h_rereview.py) checks component behavior and durable writes.

The [Round 2 remediation and invariant matrix](implement/SG-05H-remediation-round2.md) records the v4 changes, original and current observations, migration rollback and remaining activation gates. The [v4 compatibility driver](implement/sg05h_replay_v4.py) can run the original cases through either historical SQL callers or current component boundaries. The [Round 2 independent re-review](review/SG-05H-re-review-round2.md) confirms closure of ten prior findings and classifies the three historical raw SQL discrepancies. The [independent fixture](review/sg05h_round2.py) demonstrates a migration recovery defect (R2-01) and isolates the AI test's scheduling assumption. Controlled component PR NOT READY. Real runner activation is BLOCKED.

The [Round 3 remediation](implement/SG-05H-remediation-round3.md) records the v5 fix for R2-01, paired recovery outcomes, the separate AI test correction and the regression results. [Targeted independent closure](review/SG-05H-closure.md) verified all eleven findings. Controlled component PR READY. Real runner activation is BLOCKED.

Codex development usage is recorded in [models/MODEL_USAGE.csv](models/MODEL_USAGE.csv). The generated aggregate is [models/MODEL_REPORT.md](models/MODEL_REPORT.md). SG-03B and SG-03C each have separate developer-confirmed planning and execution records. SG-03 is reconciled in a retrospective row; unrecovered fields remain unavailable. SG-03D records the developer-confirmed Luna / High / Default metadata. SG-04A has separate draft and documentation-closure execution records; session IDs and unobserved measurements remain unavailable. Runtime LLM usage is outside this tracking dataset.

SG-04C records developer-confirmed GPT-6.2 Sol / High, current input fingerprints, a 68-criterion independent assessment, reproduced synthetic results and concrete counterexamples. Its [review record](review/SG-04C.md) distinguishes observations from proposed verification and retains unavailable measurements as N/A. SG-04D records developer-confirmed GPT-6 Luna / High and its own execution/check evidence in the design closure report; session and usage measurements remain N/A when unobserved.

The product owner confirmed the canonical model names: `Sol` means `GPT-6.2 Sol`, and `Luna` means `GPT-6 Luna`. Use these full names in model metadata; unavailable historical models remain unavailable. The [SG-04C metadata correction](review/SG-04C-model-metadata.md) records the alias normalization and report regeneration.

The [lifecycle registry](models/LIFECYCLE_REGISTRY.yaml) is authoritative for phase IDs, machine-readable lifecycle values, task mappings, and structured-field vocabularies. The validated ledger generates [MODEL_REPORT.md](models/MODEL_REPORT.md) and [MODEL_METRICS.json](models/MODEL_METRICS.json). The SG-05A-META [BUILD evidence](implement/SG-05A-META.md) records the verified baseline, normalization and current execution metadata.

The SG-05A-META Vercel readiness addendum records the local/hosted deployment profiles and official platform documentation checked. Its 2026-11-28 closure section records the schema-v2 session-record reconciliation and verified static export. `python -m scripts.generate_model_report` also emits `frontend/public/analytics/model-metrics.json`, a schema-versioned sanitized static asset intended for a future frontend-only Vercel project. SG-SUB-06 uses that asset for the dedicated dashboard. [Analytics methodology](models/ANALYTICS.md)

SG-04E records developer-confirmed GPT-6.2 Sol / High and the observed Codex session ID. Its [Design evidence](design/SG-04E.md) records the documentation checks and unobserved usage measurements.

SG-04R records developer-confirmed GPT-6 Luna / High, the observed Codex session ID, and the starting Git commit. Its [Design evidence](design/SG-04R.md) and [model usage record](models/MODEL_USAGE.csv) record actual commands and validation scope; unavailable duration/token/resource measurements remain N/A.

## Evidence entry guidance

For each artifact, record its title, stage, date, source or command, scope, result, limitations, and links to requirement or milestone IDs where relevant. Preserve original inputs and outputs when appropriate, and never fabricate evidence.

SG-05A records developer-confirmed GPT-6.2 Astra / High and the observed session ID. Its [BUILD record](implement/SG-05A.md) links the controlled HTTP, UI, migration and regression evidence.

[SG-05H controlled PR handoff](implement/SG-05H-pr-handoff.md) records the verified candidate fingerprint and owner-authorized publication scope.

[SG-05I workspace integration](implement/SG-05I.md) records the controlled workflow, separate static profiles, acceptance mapping, verification results, and open activation conditions.

[SG-05I independent component review](review/SG-05I.md) records the two P1 findings, browser observations, regression reconciliation, three export checks and separate readiness decisions. The [independent browser driver](review/sg05i_browser_review.py) exercises normal review, revision, export and local-session workflows on Chrome 158.

[SG-05I Round 1 remediation](implement/SG-05I-remediation.md) maps all nine findings to their fixes, regressions and remaining review and activation decisions.

[SG-05I Round 2 remediation](implement/SG-05I-remediation-round2.md) records the explicit baseline selection correction and targeted closure checks for R1-01.

[SG-05I targeted independent re-review](review/SG-05I-re-review.md) closes all nine original findings and records R1-01, the remaining controlled PR blocker.

[SG-05I final independent closure](review/SG-05I-closure.md) verifies R1-01 on Chrome 158, closes all ten findings and records controlled component PR readiness and remaining activation limits.

[SG-05I-G3.1–G3.2 protected Local Engineering](implement/SG-05I-G3.md) records the opt-in synthetic product routes, restart and revision observations, replay against preserved G2 expectations and the remaining independent gate work.

[SG-05I-G1 mandatory gate reconciliation](implement/SG-05I-G1.md) records merged-source inspection, gate and P0 gap traceability, validation, owner-confirmed model use and the handoff for developer review. The [closure plan](../docs/design/SG-05I-G1-gate-closure.md) proposes the dependency order and activation evidence.

[SG-05I-G2 independent mandatory gate assessment](review/SG-05I-G2.md) records all twelve dispositions, original P0 traceability and readiness findings. The [pinned reference results](review/SG-05I-G2-check-results.json) and [reference driver](review/sg05i_g2_checks.py) cover D02, D06 and D07 without executing the audited application. The [recommended G3 scope](../docs/design/SG-05I-G3-recommended-scope.md) awaits developer approval.

[SG-05I-G4A independent protected workflow review](review/SG-05I-G4A.md) records six readiness decisions, three reproduced P1 findings, the D11 storage disposition and advancement for each open gate. The [independent driver](review/sg05i_g4a_checks.py) preserves the ASGI and Chrome checks and the failing expectations for remediation.

[SG-05I-G4B remediation](implement/SG-05I-G4B.md) records before/after replay of the three preserved G4A findings and the developer-approved artifact layout.

[SG-05I-G4C independent closure review](review/SG-05I-G4C.md) closes the three original findings for the controlled component, records the SQLite ADR disposition and remaining D11 obligations, and documents separate PR, product and acceptance decisions. The [independent G4C driver](review/sg05i_g4c_checks.py) extends the preserved G4A checks through service restart and Chrome.

[SG-05I-G5 protected AI integration](implement/SG-05I-G5.md) records exact Groq preview and single-use local consent, socket-free handoff, durable inferred suggestions and human review. The [HTTPS verification protocol](../docs/design/SG-05I-G5-https-verification.md) records the separate controlled wire proof and live-provider prerequisites.

[SG-05I-G5R independent AI integration and transport security review](review/SG-05I-G5R.md) records first-write, durable-reservation, diagnostic and compatibility findings and the separate HTTPS readiness decision. The [reproduction driver](review/sg05i_g5r_checks.py) covers socket-free transport, synthetic secret sinks, the original MVP-02 component flow and rollback/reopen behavior.

[SG-05I-G5F AI transport security remediation](implement/SG-05I-G5F.md) records the before/after replay, write boundary and graph migration. The [revised HTTPS protocol](../docs/design/SG-05I-G5-https-verification.md) is pending separate approval and independent wire observation.

[SG-05I-G5C independent AI security remediation closure](review/SG-05I-G5C.md) records the six dispositions, four new findings, verification results and the remaining component and wire prerequisites. The [independent G5C driver](review/sg05i_g5c_checks.py) exercises the send boundary, diagnostics and migration with socket-free provider fixtures.

[SG-05I-G5F2 targeted TLS authorization and diagnostic remediation](implement/SG-05I-G5F2.md) records the four before/after results, socket-free request-bearing boundary, unchanged oracle limitation and developer-approved schema contract.

[SG-05I-G5C2 targeted independent AI security closure](review/SG-05I-G5C2.md) records the original timeout, the passing [independent Proactor replacement](review/sg05i_g5c2_checks.py), the remaining server startup logging finding and the component and wire readiness decisions.

[SG-05I-G5F3 startup logging remediation](implement/SG-05I-G5F3.md) records the preserved reproductions, scoped ingress diagnostics and regression results.

[SG-05I-G5C3 independent startup logging closure](review/SG-05I-G5C3.md) records the dispositions, preserved regression results, and remaining HTTPS prerequisites. The [repeated-load driver](review/sg05i_g5c3_checks.py) checks library and root handlers, Uvicorn ingress warnings, stderr, and the logging fallback.

[SG-05I-G6 isolated runner integration and containment](implement/SG-05I-G6.md) records the verified G5 merge, gated Local Engineering runner view, controlled regressions and pending host, guest and reviewer decisions. It maps the runner criteria to controlled observations and the remaining original acceptance cases. D01–D12 remain OPEN.

[SG-05I-G6R independent review](review/SG-05I-G6R.md) records one P1 and two P2 findings, eight pending original cases, disabled-route checks and separate readiness verdicts. The [UI driver](review/sg05i_g6r_ui.mjs) and [SQLite driver](review/sg05i_g6r_store.py) retain the failing candidate expectations.

[SG-05I-G6F runner integration security remediation](implement/SG-05I-G6F.md) records the original failures and the hydrated browser and ingress checks submitted for independent closure. The eight original product cases and D01–D12 remain open.

[SG-05I-G6C independent runner integration closure](review/SG-05I-G6C.md) records the replay of the original findings, the hydrated browser and ingress dispositions, and the remaining acceptance and activation evidence. The [independent driver](review/sg05i_g6c_checks.py) covers revocation during discovery, history restoration and byte preservation at the store boundary.

[SG-05I-G7 remaining gate reconciliation](implement/SG-05I-G7.md) records the verified G6 merge, D01–D12 dispositions, local and external proof prerequisites, and the SG-05J entry decision. The [D12 fixture manifest](implement/SG-05I-G7-fixture-manifest.csv) inventories the original 53 P0 cases and five MVP scenarios. The [document preflight](implement/sg05i_g7_check_manifest.py) checks exact source mappings. All gates are OPEN and formal acceptance is unstarted.

[SG-05I-G8 offline product integration](implement/SG-05I-G8.md) records the protected authority fix, disposable loopback and storage checks, and separate readiness decisions. The [fixture and oracle pins](implement/SG-05I-G8-fixture-oracles.json), [58 original case and scenario observations](implement/SG-05I-G8-case-results.csv) and [evidence verifier](implement/sg05i_g8_verify.py) support independent review. D01–D12 remain OPEN and SG-05J entry is NOT READY.

[SG-05I-G8F offline remediation](implement/SG-05I-G8F.md) records the before-and-after evidence for G8R-01 through G8R-03. The [handoff contract](implement/SG-05I-G8F-handoff-contract.json) binds the reviewed dispositions and preserved scenario expectations to the [approved-case observation](implement/SG-05I-G8F-approved-case-observation.json) and [protected browser observation](implement/SG-05I-G8F-browser-observation.json). Independent closure is pending.

[SG-05I-G8F2 authoritative observation integrity](implement/SG-05I-G8F2.md) records the G8C-01 reproduction, the reviewed matrix and contract integrity checks, and independent closure requirements.

[SG-05I-G8C2 independent observation integrity closure](review/SG-05I-G8C2.md) records exact red/green replay, the reviewed verifier trust boundary, [independent mutation controls](review/sg05i_g8c2_checks.py) and the Windows Git checkout blocker.

[SG-05I-G8F3 checkout portability](implement/SG-05I-G8F3.md) records the raw-pinned artifact inventory, scoped LF policy and disposable Git round trips. G8C2-01 awaits independent closure.

[SG-05I-G8C3 independent checkout closure](review/SG-05I-G8C3.md) records the G8C2-01 closure, [fresh-clone controls](review/sg05i_g8c3_checkout.py) and controlled component PR readiness.

[SG-05I-G9 consolidated offline verification](implement/SG-05I-G9.md) records current BUILD results, prerequisite decisions and limitations. The [58-row reconciliation](implement/SG-05I-G9-reconciliation.csv) retains the G8 baseline and points to the [five targeted protected checks](../tests/test_g9_offline.py). Formal acceptance and D01–D12 remain pending and open respectively.

[SG-05I-G9F targeted offline remediation](implement/SG-05I-G9F.md) records the G9F recovery result, independent observation prerequisites and control outcomes. Apply the [three-criterion update](implement/SG-05I-G9F-reconciliation.csv) to the preserved G9 reconciliation for current BUILD status.

[SG-05I-G9F2 Git child-process observation](implement/SG-05I-G9F2.md) records the native WSL Git filesystem and network trace, observer controls and platform limits. Apply the [two Git dispositions](implement/SG-05I-G9F2-reconciliation.csv) after the G9F update. The [trace receipt](implement/SG-05I-G9F2-observation.json) and [driver](implement/sg05i_g9f2_trace.py) support independent review.

[SG-05I-G9F3 independent G9 review](review/SG-05I-G9F3.md) verifies both bounded WSL Git observations and records two protected recovery failures. The reviewed P0 totals are 39 observed offline, one partial and 13 externally blocked. The controlled component PR and G9 closure remain on hold.

[G9F4 recovery remediation](implement/SG-05I-G9F4.md) records both baseline failures, corrected operation and receipt observations, and the outstanding historical G4A assertion. The [recovery disposition](implement/SG-05I-G9F4-reconciliation.csv) retains the G9F3 totals pending independent review.

[SG-05I-G9F5 independent closure](review/SG-05I-G9F5.md) records both recovery dispositions, the preserved G4A failure and independent corrected oracle. The [driver](review/sg05i_g9f5_checks.py), [observation receipt](review/SG-05I-G9F5-observation.json) and [criterion delta](review/SG-05I-G9F5-reconciliation.csv) support the bounded BUILD result. The [consolidated remaining work](../PLANS.md#consolidated-remaining-work) includes a local launch recipe and the reviewed proof dependencies.

[SG-GH-01 GitHub Insights closure](implement/SG-GH-01.md) records supplementary BUILD implementation, controlled offline checks, Hosted Demo packaging and the live activation boundary.

[SG-05I-G10 implementation](implement/SG-05I-G10.md) and [verification](verify/SG-05I-G10.md) record the independent egress decisions, deferred two-receiver proof, bounded read-only [GitHub receipt](implement/SG-05I-G10-github-live.json), offline replay, profile isolation and open acceptance conditions.

[SG-05I-G11 qualification and proof handoff](implement/SG-05I-G11.md) and [verification](verify/SG-05I-G11.md) record the Windows and WSL2 observations, Linux/KVM decision request, replay results and remaining runner, Git and condition evidence. The task maps to P04 BUILD and has a contemporaneous partial execution record in the [model ledger](models/MODEL_USAGE.csv).

[SG-05I-G12 BUILD assessment](implement/SG-05I-G12.md), [73-row inventory](implement/SG-05I-G12-reconciliation.csv) and [verification and condition reconciliation](verify/SG-05I-G12.md) capture the production runner gap, separate external proof plans, P1/P2 sequencing, and pending P05 decisions. [P05–P08 handoff](../PLANS.md#g12-lifecycle-handoff)

[SG-05I-G8R independent offline verification](review/SG-05I-G8R.md) records 40 criterion dispositions, three scenario rehearsals, the nine partial observations and six readiness decisions. Its [independent controls](review/sg05i_g8r_checks.py) cover store-admission ordering, handoff integrity, real upload limits, both router fixtures and concurrent durable retries. The controlled component PR is on hold.

[SG-05I-G8C independent offline closure](review/SG-05I-G8C.md) records the two original closures, the remaining verifier finding, 35 observed and five partial offline criteria, three rehearsals and six readiness decisions. The [closure controls](review/sg05i_g8c_checks.py) exercise store admission, handoff changes and fresh protected observations. G8C-01 holds the controlled component PR.
