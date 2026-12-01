# Phase 04 | BUILD | SG-05I | Complete Frontend and Integrated Workflow

**SG-05I PARTIAL. READY for independent review of the controlled component.** The synthetic workflow exercises the supported staged, deterministic, manual, and import operations. Product activation and the original P0 acceptance decision remain open.

## Session

The clean branch `feat/sg-05i-integrated-workflow` started at `d2f5c01d78a609f4ea8671aa77790f8de8bb3cef`. The merge commit contains the SG-05H component head `6d83b72`. The independent SG-05H closure records the disabled component decision and the outstanding execution conditions. [SG-05H independent closure](../review/SG-05H-closure.md)

On 2026-12-01 (Asia/Calcutta), execution `SG-05I-20261201-01` ran in Codex session `01a22f4b-2534-73a2-851d-1201bca9a93a`. The owner confirmed **GPT-6.2 Sol / High**. High effort fits the cross-component provenance, authorization and browser verification work. The existing registry maps SG-05I to `P04` / `build`. The record uses `implementation`, `default` and `contemporaneous`. Duration, token and resource measurements were unavailable.

## Implementation and boundaries

- `frontend/components` renders the audit overview, intake, requirements, traceability, cases, Evidence Vault, verdicts, history and capabilities within the same baseline context. Rendered source and input metadata use text nodes. Status badges label raw test outcomes separately from criterion verdicts.
- `specguard/workspace.py` composes the existing staged specification, snapshot, static analysis, typed rules, evidence, digital provenance and consent components. One in-process instance owns one audit. Scoped baseline IDs and optimistic versions guard decisions. Reopen and byte-exact JSON export use the Evidence Vault. The fixture path has no listener, durable product store, provider transport or runner invocation.
- Static analysis tracks complete, unmatched requirement tokens in syntax-selected source spans. These bounded diagnostics do not create trace links or enter verdict calculation. Approved case and assertion decisions use the original component boundaries.
- Local Engineering remains the loopback FastAPI app, static assets and the established session check. Hosted Demo is a separate frontend-only export with static stages and schema-v2 public model analytics. The browser fixture export is separate from both outputs. Its synthetic browser adapter is test-only and the real ASGI app rejects the adapter path.
- Runtime dependencies and lockfiles are stable. The test adapter depends on the existing Python/Playwright environment, a Chromium executable and the static exports. The static analyzer can start its existing bounded syntax workers on temporary synthetic files. The existing local HTTP test listener uses an ephemeral IPv4 loopback port. Workspace state expires with the fixture process.

## P0 workflow to acceptance mapping

The criterion IDs below refer to the existing fixture, methods and expected outcomes in the [test plan](../../docs/TEST_PLAN.md). Coverage describes the SG-05I observations and gaps.

| Workflow | P0 requirements and criteria | Integrated support | Pending acceptance or activation work |
| --- | --- | --- | --- |
| Overview and local authority | R030-AC01, R031-AC01, R037-AC01 | Stage navigation, full audit/baseline/commit/digest identity, backend verdict and evidence counts, session bootstrap and revoke. | Secure product route integration under D08 and D11, independent original end-to-end determinism check. |
| Requirement DNA and intake | R001-AC01, R002-AC01, R003-AC01/02, R004-AC01/02, R005-AC01, R006-AC01, R007-AC01/02, R032-AC01/02 | Bounded Markdown and YAML parsers, allowed pinned fixture commits, stable IDs, accepted source spans, safe errors, prior baseline preservation and reviewer clarification. | General Git selection and ingestion activation, full catalog UI and secret-sink corpus, classified semantic revision, supersession, split, retirement and lineage workflow. The controlled baseline selector represents staged revisions only. |
| Traceability and Ghost Detection | R008-AC01/02, R009-AC01, R010-AC01, R011-AC01, R012-AC01, R020-AC01, R021-AC01, R022-AC01, R023-AC01 | Scope and diagnostics, source and test locations, inferred exact matches, unmatched tokens, manual links, reviewer confirmation/rejection, and finding dismissal. | Independent original stack and negative fixtures, supported-scope activation, and durable review. |
| Adversarial cases | R024-AC01, R025-AC01, R026-AC01/02, R027-AC01, R028-AC01, R029-AC01/02 | Confirmed typed rules, deterministic drafts, backend diagnostics, separate attributed edit/approval, test association, and backend observation state. | Entry and review of typed rules beyond trusted fixture-supplied definitions, original discount, timeout and transition scenario assertions, and permission to perform checks. |
| Evidence Vault and verdicts | R014-AC01, R015-AC01/02, R016-AC01, R017-AC01, R018-AC01/02, R029-AC01/02, R036-AC01 | Bounded JUnit intake, safe failure feedback, reviewer assertion-to-criterion linking, immutable provenance, stale/altered/conflicting states, and exact backend verdict and requirement verification. | Original mixed/unsupported coverage-dependency oracles, full fault recovery, and independent D04/D05/D06/D11 review. |
| History and export | R005-AC01, R007-AC01/02, R017-AC01, R018-AC01/02, R019-AC01, R036-AC01 | In-process history captures, baseline-specific reopen, earlier reviewed evidence, current integrity evaluation and unchanged backend export bytes. | Durable restart/reopen, reviewed semantic lineage and recovery under D11. |
| Optional AI | R013-AC01/02, R038-AC01/02, R039-AC01/02 | Clearly unavailable transport, exact synthetic preview, explicit approve/decline/revoke, baseline-bound state and safe preview failure. | Provider-backed proposal inspection/review and authorized controlled transport scenarios. Live dispatch remains disabled. |
| Isolated runner | R033-AC01, R034-AC01/02, R035-AC01/02, R036-AC01 | Disabled state, approval binding and cleanup/recovery explanation, optional read-only scoped event projection. | Runner invocation, actual attempt/recovery observations and isolation evidence. Real execution remains disabled. |
| Model analytics | Development evidence protocol | Hosted schema and canonical ledger-derived counts. | Independent product acceptance is separate from these development statistics. |

| MVP scenario | SG-05I observation | Original oracle outstanding |
| --- | --- | --- |
| MVP-01 | Synthetic pinned UI intake, ghost review, failed mapped assertion, unresolved unrelated result and backend JSON were exercised across browser and Python checks. | Original combined fixture and independent live local product workflow with reviewed authority and persistence. |
| MVP-02 | Exact synthetic preview, decline, approval and revocation. | Authorized receiver traffic and inferred proposal review/failure fallback on the original acceptance fixture. |
| MVP-03 | Runner visibly unavailable and production routes gated. | Approved disposable VM, launch and limits, failure/timeout and verified cleanup or execution block. |
| MVP-04 | Synthetic stale/altered/conflicting evidence and partial/supported scope, with exact backend reopen and export checks. | Original supported/mixed/unsupported fixture matrix, mapped scope dependencies and durable reopen. |
| MVP-05 | Deterministic integer boundary fixture, separate draft edit/approval and test association at component scope. | Original discount, timeout and invalid-transition assertion joins. |

## Verification

| Check | Result |
| --- | --- |
| Offline Python regression discovery, excluding the dedicated local authority, ingress and Playwright modules and the in-process denial test | 157 passed. This run included all existing non-loopback component suites and the original five workspace integration tests. |
| Final workspace integration rerun, `python -B -m unittest discover -s tests -p test_workspace.py -k WorkspaceTests -v` | 6 passed. Includes the final transactional staging regression. Injected unavailable history initially raised a raw storage exception. The fix reports a sanitized error, keeps the original baseline and revision inventory, and permits a retry. |
| `python -B -m unittest discover -s tests -p 'test_local_*.py' -v` | 17 passed and one skipped. The original ingress browser case requires Chrome 157.0.8103.79. The installed Chrome was 158.0.8127.37. The new Chromium test exercises real loopback bootstrap, proof protection, direct denial and revocation on the installed version. |
| `python -B -m unittest discover -s tests -p test_workspace.py -k LocalWorkspaceBoundaryTests -v` | 1 passed, covering 18 method, route and session combinations for gated audit and fixture paths. |
| `npm test --prefix frontend` | 4 passed for navigation, backend verdict summaries, admissible report controls and accessible status presentation. |
| Playwright `test_workspace_browser.py`, Chromium 158.0.8127.37 | 4 passed on the final exports. Positive controls covered pinned Markdown intake, rejected YAML/JUnit, review and case approval, backend verdict-to-evidence links, byte-identical download, stale and altered evidence, conflicting observations, consent and runner restrictions, keyboard navigation, 390/768/1440 px widths, static hash navigation and the real loopback session. |
| TypeScript, syntax and lint | Strict `tsc --allowJs --checkJs --noEmit` passed for the workflow selectors and controlled client. Next compiled JSX in each export. `node --check frontend/build.mjs` and Ruff for production, scripts and SG-05I tests passed. The broad Ruff scan also found a pre-existing I001 import layout warning in `tests/test_generate_model_report.py`. The report tests passed. A standalone frontend lint configuration is unavailable. |
| Offline dependency inventory | `uv sync --check --locked --offline --no-python-downloads` checked 20 installed packages. `npm ls --offline --depth=0` verified both npm roots. No changes or installation. |
| Acceptance documentation | SG-04R validator passed for all 54 requirements, 68 criteria and five mapped MVP scenarios. The SG-05I mapping matches all 53 P0 criterion IDs. Approved requirements, test oracle and condition register match HEAD. |
| Static export and packaging | Local Engineering, Hosted Demo and controlled builds succeeded with Next.js 16.4.6. Scanned 15 files from each. Only Local Engineering contained the session path. Only the controlled export contained the fixture operation path. All three excluded protected audit paths, the provider key name, the fixture audit ID and private SG-05I model execution and session IDs. |
| Model evidence | `python -B -m scripts.generate_model_report` validated 48 records. 16 report-generator tests passed. Canonical, public and bundled JSON shared SHA-256 `039278b24b231abc15789ddf0d09d35c6fa1b69e86ed1ab5c72adfa5f109ca8b`. |

The first default sandbox attempts at Windows asyncio and Playwright stalled on the local self-pipe. Scoped approvals permitted the checks involving browser process communication and the synthetic loopback listener. They granted no product endpoint or external provider access.

Chromium screenshots capture synthetic intake and an unresolved criterion with conflicting evidence. [Requirements](SG-05I-requirements.png) · [Verdicts](SG-05I-verdicts.png)

## Gates and handoff

D01–D12 remain OPEN under their designated review and activation controls. Product acceptance still requires the 53 original P0 criteria, five original MVP scenarios, durable history and semantic revision, integrated authority, reviewed input and evidence policies, approved provider verification where applicable, and real isolation evidence. No Vercel environment or deployment was used.

Evidence paths changed include this report and its two screenshots, `EVIDENCE_INDEX.md`, `models/MODEL_USAGE.csv`, `models/MODEL_REPORT.md`, `models/MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json`. The roadmap status is in `PLANS.md`. Reproduction and profile instructions are in `README.md` and the Vercel compatibility register.
