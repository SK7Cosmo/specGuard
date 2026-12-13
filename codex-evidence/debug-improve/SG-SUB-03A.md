# Phase 06 | DEBUG & IMPROVE | SG-SUB-03A — Owner Walkthrough Stabilization

December 13, 2026, Asia/Calcutta. Registry classification `P06 / debug_improve / remediation / unavailable / contemporaneous`. Codex Desktop reported `gpt-6.2-sol` at `medium`, proportionate to bounded frontend, transactional workflow and evidence changes. Session `01a26f7e-fb36-78c2-858e-4c25b981e652`, execution `01a26f7f-5d7e-71a0-9d26-0620960caabe`. Resource measurements were unavailable at write time.

## Starting candidate

`codex/sg-sub-01-sample-audit` at `181bd179cdd72482e7dcc4d86fe384b683d2a607`. The SG-SUB-02B closure verifier reconciled all 628 frozen inputs to SHA-256 `b77d3c1f7eb0e93ba0fe5e2ab27f28eb5d07e6d2806c76b0a2c1c8f0a1ca1f4e`. The only later changes were the seven recorded administrative updates and the closure checkpoint. The 631-path starting inventory SHA-256 was `8aa7021eb42e074d2c441a9cb538a7fa6748ba4b20b55bafbc909f0809675c05`. Existing owner changes, historical evidence and ledger rows were retained. [SG-SUB-02B](../test/SG-SUB-02B.md)

## Walkthrough findings

| Finding | Before | After and disposition |
| --- | --- | --- |
| W-04 | The criterion selector and uncontrolled editor were independent. Chrome reproduced the discount JSON remaining in the editor on `SG-R002-AC01`. The backend checked the submitted criterion revision and typed shape without checking the prepared sample's discount association. | **Fixed.** The editor loads rules scoped to the selected criterion revision or starts empty for manual authoring. Switching back restores intentional edits for that criterion and rule. An authenticated request attaching the prepared numeric discount rule to `SG-R002-AC01` returned `422 rule-criterion-mismatch`. Manual rules for other specifications retain the existing explicit reviewer and revision checks. |
| W-07 | The raw JSON hash already detected exact duplicates. Explicitly spelling out equivalent numeric defaults produced a second rule and raised the frozen two-rule test's draft count from six to nine. | **Fixed.** The protected mutation compares valid numeric rules by their exact typed domain and generated cases, returning the existing decision for equivalent submissions. The test held six drafts across same-key replay and new-key requests, including after an edit and approval. A rapid double click in the browser sent one request, and repeated confirmation kept the sample at three drafts. Existing case history is retained. Previously stored duplicate cases were left in place. |
| W-11 | Assessment IDs included narrative and rationale, so rewording the same observation produced another ID and another admissible record. | **Fixed.** A repeat from the same reviewer returns the original record. Independent equivalent assessments remain addressable with reviewer provenance and contribute one supporting observation, selected by stable ID. Different lines, criterion mappings and approved case associations retain their identities. Substantive changes follow the existing conflict rules. No assessment history is deleted. |
| W-21 | The owner suspected lost sample state. The Requirements file input remains visible because it submits a revision proposal. | **No persistence defect reproduced.** Explicit sign-out hid the protected audit and sample controls. A fresh process and terminal code reopened the same profile with equal audit JSON and view state for the confirmed rule, remaining drafts and sample controls. The staged baseline and digest, confirmed trace, approved case and test link, report and provenance, two assessments and verdict evidence IDs survived. The authored report import stayed unavailable after that exact report had been imported. The final sample showed `SG-R002-AC01` verified, `SG-R001-AC01` failed and `SG-R024-AC01` unresolved, with the discount case at `no-result`. |

Rule association and case generation follow the accepted criterion revision and exact rule/case source contracts. The current evidence view revalidates integrity and conflicts before accounting for equivalent reviews. [API contracts](../../docs/architecture/SG-04A-api-contracts.md) · [Evidence and case model](../../docs/architecture/SG-04A-data-model.md) · [Verification policy](../../docs/VERIFICATION_POLICY.md)

## Regression evidence

| Check | Observed result |
| --- | --- |
| `python -m unittest -v test_local_workflow test_evidence_vault test_adversarial_rules test_workspace` | **54 passed.** The first run detected two order-dependent subcase failures in the changed projection. Choosing the supporting assessment by stable ID restored byte-identical exports for reversed review order. The final suite passed, including the session expiry denial, rule retries, case revisions, evidence integrity and conflict tests. |
| `test_local_workflow_browser` and the Hosted Demo test in `test_workspace_browser` | **Six distinct methods passed across focused runs.** Four unchanged checks passed on the first browser run. The full Order export journey and the newly built Hosted Demo passed the final two-method run. The sample test checks a mobile-width viewport, rapid rule submission, review retries, a confirmed link, two assessments, and equality of the audit JSON and scoped state before and after sign-out and a fresh process. The sample Git pin is `40ba8c18d9167b4b1bec4656aa80cc0afb20cbff` and the specification SHA-256 is `e0ae57994b56cfe7e046dfbfc6104cd68573138573e88ebb0837ac1f3b2e7077`. |
| `npm test`, `npm run build`, `npm run build:hosted` | **Eight frontend tests passed.** Each build produced a 15-file static export. The Hosted Demo browser check used fixture routes and confirmed keyboard navigation and capability disclosures. |
| `python -m scripts.generate_model_report`, `python -m unittest -v test_generate_model_report` | Ledger validation succeeded, **17 report tests passed**, and all 134 prior ledger rows matched the SG-SUB-02B bytes. Both regenerated metrics copies have SHA-256 `eb8b22b9b9e4b57e90302679fa6fcc8969f95914fe073baedeaea3e0c9afe3d15`. The earlier browser and build receipts use the pre-append analytics bytes. |
| Ruff and `git diff --check` | Ruff lint and format passed on seven changed Python files. Git whitespace validation passed. |

Used Python 3.12.7, Node 26.3.0 and Chrome 158.0.8127.108 with the existing installed dependencies. Application checks ran from a disposable source copy. Windows subprocess, Chrome IPC and IPv4 loopback permissions were scoped to the existing synthetic harness. Browser requests were intercepted or restricted to loopback. Fixture Git data, SQLite state, downloads and subprocess sessions used private scratch directories. The nine changed product and test paths match the test copy, with sorted raw-byte inventory SHA-256 `851ee9bd8d9fbe1e0f83cac7ab1fa07b7672840412b5e94f6b4e90ae75a8467d`. Scratch results are under `build/sg-sub-03a-01a26f7e/`, including `before-rule-count.log`, `after-rule-count.log`, `backend-final.log`, `browser.log`, `browser-final.log`, `frontend.log`, `local-build.log`, `hosted-build.log` and `ledger-tests.log`.

## Changed files

- Editor, reviewer fields and repeat feedback in `frontend/components/Workspace.jsx` and `frontend/components/Elements.jsx`.
- Rule association and equivalence in `specguard/local_audit.py`, `specguard/adversarial_rules.py` and `specguard/sample_audit.py`. Review equivalence and current evidence projection in `specguard/evidence.py`.
- Regression changes in `tests/test_local_workflow.py`, `tests/test_evidence_vault.py` and `tests/test_local_workflow_browser.py`.
- Evidence updates in this checkpoint, `PLANS.md`, `EVIDENCE_INDEX.md`, `LIFECYCLE_REGISTRY.yaml`, `MODEL_USAGE.csv`, generated `MODEL_REPORT.md` and `MODEL_METRICS.json`, and the generated public analytics mirror.

## Git and next action

The stabilized work is uncommitted on `codex/sg-sub-01-sample-audit` at the starting commit. Focused regression coverage is complete for this checkpoint. Full discovery, Vercel runtime verification and formal SG-05J entry remain outside this result. Review the stabilized sample with a rebuilt Local Engineering export, then authorize a controlled PR if the walkthrough meets the owner's expectations. D01–D12 remain open.

**READY FOR OWNER REVIEW**
