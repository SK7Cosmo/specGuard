# Phase 04 | BUILD | SG-05I-G6F | Runner Integration Security Remediation

## Entry and preserved evidence

Started on `feat/sg-05i-g6-runner-integration` at `59b0be152a4a55e78f14ec461379d695f3fd525d`, the G5 PR #11 merge. Local `main` and `origin/main` matched the baseline. The merge's second parent was `0eaacc6ec72c6fa909f843bdc905665e2843ac50`. The worktree contained the unstaged G6 implementation and G6R review evidence and tracking changes, with an empty index. [G6 implementation](SG-05I-G6.md) · [Independent review](../review/SG-05I-G6R.md)

Both independent drivers retain their original expected outcomes and byte fingerprints. They pin the reviewed source, so the original commands document pre-fix results. The post-fix oracles exercise the same outcomes on the hydrated product and protected API.

| Preserved file | SHA-256 of exact worktree bytes |
| --- | --- |
| `codex-evidence/review/SG-05I-G6R.md` | `3211aef1f7e3147e7e0cc3a6b96a488618fe13b0183e6c281e07802e4f8c29dc` |
| `codex-evidence/review/sg05i_g6r_ui.mjs` | `b84bdae0521fd94197208008f1c5086f0f0dc0d2b462f40e2df7b296c5c1571b` |
| `codex-evidence/review/sg05i_g6r_store.py` | `c929e9f8e3b50c2c9a7dc80258ef2eb30122a7c9d3aca67cf653752ae10798ea` |

## Before remediation

| Finding | Original reproduction and result |
| --- | --- |
| **G6R-01 · P1** | `node codex-evidence/review/sg05i_g6r_ui.mjs`. The session-status fetch rejection and the workflow-discovery fetch rejection each retained `true` where the original oracle expected `false`. The explicit HTTP denial correctly cleared access. |
| **G6R-02 · P2** | The same driver reproduced `current` where the original oracle expected `historical` for a pinned selection superseded by another baseline on the same commit. The driver finished 5 passing, 3 failing. |
| **G6R-03 · P2** | `python -I -B codex-evidence/review/sg05i_g6r_store.py`. Both malformed cases denied early. Four unsupported names, each submitted twice with the same key, reached graph restore on all eight authenticated attempts. The zero-restore oracle failed. The 12,288-byte fixture database remained identical, SHA-256 `faa2b85de78b305e0158c9e87d6bc064262e66d434b07b4ca9595ab99da1067c`. |

## Finding remediation

**G6R-01.** A new discovery suspends audit display and operations immediately. Session status and workflow discovery must both succeed to grant access for that check. The latest check owns the result, and a rejected fetch or HTTP denial leaves the local audit unavailable. Workspace snapshots and in-flight actions are tied to the exact discovery generation and baseline selection. Failure or logout clears cached data, and superseded replies cannot publish content or change the URL. The local session still supports the session-only profile. [Session UI](../../frontend/components/LocalSession.jsx) · [Workspace](../../frontend/components/Workspace.jsx) · [Profile composition](../../frontend/pages/index.jsx)

**G6R-02.** Local navigation between audit stages, selection changes on Capabilities, explicit refresh, visible-tab return and restoration from browser history revalidate through the existing session and workflow routes. The fresh view keeps an explicit historical selection. Runner currency comes from the authoritative current baseline ID and is checked against the selected tuple for that view. A pending or failed read withholds currency. The event-driven checks have no polling or new service dependencies. [Workspace](../../frontend/components/Workspace.jsx)

**G6R-03.** Bounded, authenticated apply bodies go through shape, key and operation admission before opening SQLite. Supported names come from the same reviewed operation groups used for dispatch. Unsupported names and malformed envelopes return the existing 422 response. The existing per-write and commit authority checks still protect supported operations. The dedicated runner routes continue to fail in the HTTP boundary before application body receipt. [Workflow admission](../../specguard/local_workflow.py) · [HTTP boundary](../../specguard/app.py)

## After remediation

The hydrated Chrome driver exercises both discovery failures, recovery after successful rediscovery, idle expiry, late discovery, full reload, a same-commit approval in a second tab, a delayed prior-revision view, and a failed view refresh. It uses the Local Engineering build and real synthetic loopback workflow. The test interception releases already successful responses out of order and aborts selected requests to exercise uncertainty. [Chrome tests](../../tests/test_g6f_browser.py)

The protected API driver exercises the original eight authenticated apply denials, eight additional concurrent calls and three malformed envelopes. It observes zero store connections, preserves the audit database and applicable sidecar bytes and compares the existing report export byte-for-byte. A supported revision approval still succeeds. A separate ASGI matrix checks 16 dedicated requests across four paths and four session states with a receive sentinel and workflow spy. An ephemeral real IPv4 loopback listener supplies eight HTTP observations, including valid discovery, four disabled runner mutations, logout and the subsequent denied read. [Ingress tests](../../tests/test_g6f_ingress.py)

| Check | Command and observed outcome |
| --- | --- |
| Final full regression | `python -E -s -B -m unittest discover -s tests -q` passed all 238 tests with zero skips in 214.133 seconds, against the final rebuilt exports. Both `SPECGUARD_TEST_BROWSER` and `SPECGUARD_WORKSPACE_BROWSER` used installed Chrome 158.0.8127.107. |
| Hydrated Chrome | `python -E -s -B -m unittest discover -s tests -p test_g6f_browser.py -v` passed 3/3 with Chrome 158.0.8127.107 via `SPECGUARD_WORKSPACE_BROWSER`. During development, duplicate text locators and asynchronous interception were corrected in the fixture. The final fixture uses an ordinary DOM synchronization signal because page CSP disallows the polling expression. Product CSP was preserved. |
| Admission and disabled ingress | `python -E -s -B -m unittest discover -s tests -p test_g6f_ingress.py -v` passed 3/3, including the eight repeated and eight concurrent unsupported applies, 16 untouched dedicated request bodies, and eight HTTP responses. |
| Preserved runner controls | `python -E -s -B -m unittest discover -s codex-evidence/review -p sg05h_rereview.py -q` passed 10/10, and discovery for `sg05h_round2.py -k UpgradeAndEvidence` passed 5/5. |
| Preserved G5 controls | `python -s -B` ran `sg05i_g5r_checks.py` (11/11), `sg05i_g5c2_checks.py` (6/6) and `sg05i_g5c3_checks.py` (1/1) from the review directory paths. The independent socket-free Proactor replacement and confidentiality checks passed. |
| Frontend and packaging tools | `npm.cmd test --prefix frontend` passed 5/5. The installed TypeScript 5.9.3 passed strict JS checking for `workflow.mjs`, `controlled-client.mjs` and `local-client.mjs` with ES2022, NodeNext and DOM libraries. Offline UV lock and npm dependency checks, Node parser syntax and scoped Ruff passed. |
| Catalog, requirements and evidence integrity | `python -E -s -B experiments/sg04r/validate_documents.py` passed for 54 requirements, 68 criteria and mappings, five MVP scenarios and all 12 OPEN conditions. The eight G6 case joins, local evidence links, preserved driver fingerprints and unaffected G6 Python fingerprints matched. |
| Model tracking | `python -E -s -B -m scripts.generate_model_report` validated 71 ledger records. Discovery for `test_generate_model_report.py` passed 16/16. Scratch regeneration reproduced the report and both tracked metrics copies byte-for-byte. |
| Final exports | `npm.cmd run build --prefix frontend`, `build:controlled` and `build:hosted` all passed after report generation. Each export had eight resolved index script references and metrics identical to the tracked copies, SHA-256 `8e19440706663565fd02895935769e409ed9edada33007a395d0bfd0ec1b6a9c`. The 15-file Hosted Demo scan found zero protected endpoint, private ID, provider-key or QEMU markers and zero runtime or database files. |

The first complete regression run completed 238 cases with one error in the pre-correction Chrome fixture. The product's CSP rejected the fixture polling expression. The focused correction passed with the same product build and CSP.

## Acceptance-case reconciliation

| Criterion | G6F observation | Original product status |
| --- | --- | --- |
| SG-R016-AC01 | Unsupported requests produce no new artifact and leave the existing imported artifact and export intact. | Pending real result provenance, exact command, environment, times and sanitized output reference. |
| SG-R031-AC01 | Actual hydrated UI withholds prior data and controls after either discovery failure, expiry or a superseded reply. Protected route denials precede body receipt. | Pending designated independent D08 product authority review. |
| SG-R033-AC01 | Same-commit revision currency is re-read. Unsupported operations cannot reach storage or the runner. Preserved SG-05H tests cover exact single-use authorization with inert doubles. | Pending one observed real invocation and final intent/start authority. |
| SG-R034-AC01 | Runner mutations remain disabled. SG-05H preflight checks retain refusal and no fallback. | Pending authorized platform, non-root guest, mount, credential, network, setup-failure and teardown observations. |
| SG-R034-AC02 | Preserved crash and migration controls retain the simulated cleanup block. Recovery stays disabled at the product boundary. | Pending actual teardown, Linux restart block and independently verified recovery. |
| SG-R035-AC01 | Preserved component tests retain incomplete outcomes under simulated resource or output limits. | Pending measured effective limits on the approved runner platform. |
| SG-R035-AC02 | Preserved controller timeout and cleanup-proof tests retain incomplete or cleanup-blocked outcomes. | Pending physical termination of the guest process tree within the deadline, or the durable execution block. |
| SG-R036-AC01 | Repeated and concurrent denied operations preserve stored evidence, retry state and exact export bytes. Supported approval and historical navigation still work. | Pending original audit interruption, reopen and retry across an actual runner attempt. |

The eight original cases and MVP-03 remain pending. D01–D12 stay **OPEN**. [Catalog](../../docs/REQUIREMENTS.yaml) · [Original test cases](../../docs/TEST_PLAN.md) · [Gap matrix](../../docs/design/SG-05I-G1-p0-gap-matrix.md) · [Mandatory conditions](../../docs/adr/SG-03D-m3-mandatory-conditions.md)

## Readiness and limits

| Decision | Verdict |
| --- | --- |
| Controlled component PR | **Ready for independent closure review.** G6R-01, G6R-02 and G6R-03 all require independent disposition before a closure claim. |
| Real runner activation | **BLOCKED.** D03, D08, D09 and D11 remain open. Authorization of the Linux/KVM host, reviewed digest-pinned guest and benign fixtures, operator and observer, production adapter and independent containment, cleanup and artifact provenance proof are outstanding. |
| Product P0 acceptance | **NOT READY.** The original runner oracles and MVP-03 are pending. D12 and applicable capability gates remain open. |

Local Engineering still uses a single-host private SQLite store and pinned local Git inputs. The fixture uses synthetic temporary databases and Git snapshots, the installed Windows browser and scoped IPC and IPv4 loopback access. The UI rechecks authority and currency at explicit boundaries. This is a point-in-time view and cannot observe a remote change between triggers. The Hosted Demo checks cover static exports only. G5 controlled HTTPS and provider activation require their own approvals and wire evidence. The G6F scope includes no guest execution, deployment, new runtime dependency, G7 or SG-05J. [Runner provisioning](../../docs/adr/SG-05H-runner-provisioning.md) · [Controlled HTTPS protocol](../../docs/design/SG-05I-G5-https-verification.md)

## Codex tracking

Execution `SG-05I-G6F-20261203-01`, observed session `01a23717-b5df-7223-8be2-d6524fbe50ac`, December 3, 2026, Asia/Calcutta. Classification `P04 / build / remediation / default / contemporaneous`. Developer confirmed GPT-6.2 Sol / High. High fits reproduction and remediation across browser authority, revision freshness and datastore admission. Duration, tokens and cost remain unavailable. Scoped permissions were used for the synthetic Windows IPC and loopback tests. Git refs and index retained their entry state.

Remediation files are `frontend/components/LocalSession.jsx`, `frontend/components/Workspace.jsx`, `frontend/pages/index.jsx`, `specguard/local_workflow.py`, and the two G6F test files. Evidence and tracking changes include this record, `PLANS.md`, the gap matrix, evidence index, lifecycle registry, model ledger, generated report and both tracked metrics copies.

| Remediation file | SHA-256 after CRLF-to-LF normalization |
| --- | --- |
| `frontend/components/LocalSession.jsx` | `1ad5b585c2c57da16c8aad33381ef1a5b83701f2748052b73b76def98fd6fd5b` |
| `frontend/components/Workspace.jsx` | `a77ce10cd011c0bcc369b11ad8d5c74ac690f921196dc1d5b2a6b3415f655073` |
| `frontend/pages/index.jsx` | `58278cb21e7a32e0eccaa5cc1f36fc04b73b04bdf2a762516322ba1dee9d6b59` |
| `specguard/local_workflow.py` | `72b87dfb038c11a7a6d1891a72a9d62035a83e54323d5bc1557a2c9b9acd76b7` |
| `tests/test_g6f_browser.py` | `023988c753f960863338afc828d14a3081d2efe74f7e7360a2fe59a9dd71348c` |
| `tests/test_g6f_ingress.py` | `f22b1e87f153ceee61b849c72e796be94f7b5768775087241d3213b05917a774` |
