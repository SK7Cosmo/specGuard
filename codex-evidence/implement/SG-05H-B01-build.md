# Phase 04 | BUILD | SG-05H-B01 | Runner V2 Codec and Consolidated Fixture Implementation

## BUILD entry

- December 12, 2026, Asia/Calcutta. `P04 / build / implementation / default / contemporaneous`. Execution `SG-05H-B01-20261212-02`, desktop and shell session `01a26abd-cfa5-7cc0-bedc-e590a5d77d0a`. Codex desktop reports `gpt-6.2-sol / high`. The effort fits byte-exact codec work and authority checks across protocol and durable event boundaries.
- Starting branch `codex/sg-05h-b01-fixture-codec`, commit `d34217c99489d3de6606865f98b79b8385c21107`, tree `288eb82d784daf4ef812e9bd186384a01c140021`. Both local main refs match. The index was empty. The checkout started with the previous sessions' plans, evidence and ledger edits and the untracked approval and frozen fixture files.
- The owner authorized the consolidated BUILD after favorable independent approval. Verified the 22 attachment pins in that receipt, all four exact packet inventories, five direct R3 parent pins and 16 transitive R2 attachments, including the incorporated contract, owner approval blob and both favorable technical dispositions for D-RUN-01–06 and the separate dual-role rule. Verified the opening Git tree and all 12 OPEN gates. [R3 receipt](SG-05H-B01B-R3.md) · [R04I authority](../debug-improve/SG-P06-R04I.md#implementation-boundary-and-handoff)
- Copied 53 authority and frozen evidence files into a disposable directory after SHA-256 verification. The frozen verifier ran there with `python -I -B`, holding read-only access to the baseline Git objects for the approval blob. It resolved 30 joined graphs and 185 supplemental case bindings and reproduced the two SQLite primitive observations. The R3 inventory, R3 manifest and R04G.1 contract matched the owner's SHA-256 pins exactly.

## Implemented fixture scope

| Authority | Implementation and verified behavior |
| --- | --- |
| D-RUN-03 codec and source | `runner_v2_wire.py`, `runner_v2_source.py` and `runner_v2.py` implement all 13 V2 frames, bounded incremental parsing, canonical manifest checks, per-direction sequences and caps, exact host snapshot membership, independent guest verification and read-only publication/READY. The Git object path covers SHA-1 and SHA-256, exact recursive directory closure, bounded chunks, both corrected guest denials and sanitized cleanup. START and RESULT require modeled corroboration and stay fail closed on uncertain transport or writer finality. |
| D-RUN-01–04 fixture control | `runner_v2_fixture.py` validates scoped inventory and caller, authenticated synthetic media, exact invocation and confinement facts, protected pair/grant/lease use, separate current role bindings and explicit dual-role designation, guarded START and one possible send. |
| D-RUN-05 fixture custody and admission | `runner_v2_fixture.py` and `runner_v2_fixture_store.py` join typed host, guest, absence, inspection and assertion receipts and verify admitted byte and transform pins. Test-owned SQLite projects simulated authorized events atomically. It preserves prior history, enforces attempt and receipt uniqueness, supports verified rollback and exact retry, fences unresolved state, and checks current protected-read permission before exact read-only replay. |
| D-RUN-06 lifecycle and recovery | Fake BOOTTIME drives exclusive setup, START, attempt, drain and teardown cutoffs, final counters, producer fencing and resource custody, scoped absence, persistent blocking and conditional fresh recovery. Authority is sampled after the simulated wait and tentative SQLite inserts at the modeled durable event. A retry samples the new event and retains its original exact staged bytes. |

All new controller entry points are in-process fixtures without product routes, product evidence writes, process launch, live Git repository reads, or native guest communication. Local Engineering execution stays disabled. Hosted Demo remains static and synthetic. No runtime dependencies or configuration changed. The store assumes a disposable SQLite path owned by the test, a single synthetic time and authority order, and explicit synthetic observations delivered in that order.

## Exact candidate and observations

| Binding | Value |
| --- | --- |
| Candidate commit | `28933b6a718b1edb206543772557e9ee0134da35` |
| Candidate tree | `184758f022756dab5df9b859cbd3e86356ecaa1b` |
| Git source archive SHA-256 | `0ed9100497a679a3029b5b97edb24ddc205745f37499ac478d2091269124546a` |
| Local Git bundle SHA-256 | `2abde3feef01623ee54b3ba5afdc7229108758173a2db285ea8be12a2e13405b` |
| Fixture profile SHA-256 | `60469c3e1f60173ff70cb2157e56d1a01162f3bd39cc6bd3c28d086b35ebc1db` |

The candidate commit was made in a disposable repository with read-only access to the original Git objects. The supplied bundle binds the commit without changing the working branch or index. The evidence commands reconstructed the archive from the verified bundle and checked every file pin before running the candidate. The [pin manifest](SG-05H-B01-build/candidate-pins.json) records the exact harness, detector, profile, fixtures, oracles and inherited attachments. The [review handoff](SG-05H-B01-build/REVIEW.md) supplies reproduction steps.

| Candidate check | Observed |
| --- | --- |
| Focused `python -E -s -B -m unittest discover -s tests -p 'test_runner_v2*.py' -v` | 13 unittest methods passed, covering 27 codec positives, 200 effective codec denials and 185 supplemental cases. All 30 resolved graphs also passed source transfer through READY with zero START. |
| Codec and guest corrections | Both Git formats matched ordered ENTRY digests and exact READY bytes. The corrected guest-only OID and implicit-directory alias inputs denied after the approved number of accepted events, with zero publication, READY and START. |
| Modeled authority and publication | Losing orders and deadline equality added zero projections. Winning admission retained exact candidate and seal bytes under the original baseline. SQLite exposed no tentative rows from a separate connection and rolled back the losing attempt and receipt-ID collisions. The matched fresh receipt-ID control committed. |
| Recovery and replay | The fixture exercised restart-persistent blocking, scoped producer fencing and absence, a fresh guarded clear, stale domain/fence denials, byte-exact reopen after a lost reply, and read/search/reopen/export denials with scoped permission revoked while the session remained live. Replays added zero projections. |
| Lint | `ruff check --no-cache --select E4,E7,E9,F` passed for the V2 implementation and harness. |
| Existing runner regression | `python -E -s -B -m unittest discover -s tests -p 'test_runner.py' -v` passed all 41 tests. |
| Local Engineering, Hosted Demo and controlled frontend | All three existing `npm` build scripts passed from the pinned candidate. The six frontend tests passed. The build logs and selected export hashes identify the outputs. No hosted deployment was exercised. |
| Oracle and historical document checks | The frozen R3 verifier reproduced the approved bindings and both SQLite primitive observations. The SG-04R document validator passed and checked 579 links after using the two exact historical Windows CRLF representations in a separate disposable document copy. Both representations normalize to unchanged starting Git blobs. |
| Full Python product regression | The standard run stalled. The bounded retry accounted for all 38 modules. Of 24 completed modules, 22 returned successfully and two reported three errors in loopback service startup or process readiness. Those 24 modules reported 167 passed tests, 27 skips and three errors. Fourteen additional modules reached the 45 s watchdog with a Proactor socket-pair stall. Browser checks remain unverified. |

[Case-by-case expected and actual output](SG-05H-B01-build/candidate-cases.jsonl) · [Observation verification](SG-05H-B01-build/candidate-observation-verification.txt) · [Focused output](SG-05H-B01-build/candidate-focused.txt) · [Existing runner output](SG-05H-B01-build/candidate-existing-runner.txt) · [Frontend export pins](SG-05H-B01-build/candidate-frontend-export-pins.json)

The TDD logs preserve the initial missing-code failures, source-boundary red run, first codec population failures and first fixture comparison failures. The harness and code were corrected while preserving the approved fixture inputs and outcomes. The first local clone attempt hit the sandbox's MSYS named-object denial. A disposable Git repository using read-only alternate objects produced the candidate bundle. The first comparison command could not reuse a prior command's sandbox temp directory. Rebuilding each disposable archive from the bound bundle resolved it. [Evidence directory](SG-05H-B01-build/)

The first three frontend builds failed because the assigned sandbox temp path contains `!`, which Webpack reserves for loader syntax. Rebuilding the same candidate in a verified disposable path inside the workspace passed. The first document validation run used raw archive LF bytes and failed the old Windows-byte check for two JSON records. The historical LF and CRLF comparison, initial failure and successful compatibility run are preserved. No repository code or approved oracle bytes changed to obtain those results. [First build output](SG-05H-B01-build/candidate-frontend-build.txt) · [Document byte comparison](SG-05H-B01-build/candidate-document-baseline.txt) · [Document retry](SG-05H-B01-build/candidate-document-retry.txt)

The standard Python product run did not complete in the Windows tool sandbox. A bounded probe using installed Python and Playwright reproduced a stall in CPython's fallback `socketpair()` `accept()` during Proactor loop construction, before the Playwright driver connected. Binding a loopback socket by itself succeeded. The stalled runs were stopped. The suite was retried with independent per-module timeouts and browser opt-in disabled so a stalled module could not hide the remaining results. The candidate and the existing product tests were preserved byte for byte. [Bounded environment probe](SG-05H-B01-build/regression-environment-bounded.txt) · [Streaming full-suite prefix](SG-05H-B01-build/candidate-product-standalone.txt) · [Per-module results and logs](SG-05H-B01-build/candidate-product-modules.json)

The pinned B01 fixture scope has no unresolved oracle mismatch. Full product regression is the remaining verification blocker. An owner decision is needed on rerunning the full suite in an existing verified disposable environment that supports loopback sockets and Playwright, or carrying the recorded full-product regression gap into the independent fixture review. [Independent candidate review](SG-05H-B01-build/REVIEW.md)

## Execution records

The lifecycle registry already maps SG-05H-B01 to P04. Appended one attributable BUILD record to `MODEL_USAGE.csv`, ran `python -s -B -m scripts.generate_model_report` in a disposable reporting copy, validated 122 records, and ran all 16 report-generator tests. Regenerated `MODEL_REPORT.md`, `MODEL_METRICS.json` and the public metrics mirror. Both metrics files match at SHA-256 `08022596bae16e16bed550eb16f715e0674c70cb2e0a8365a4375d3edfd2f82f`. The first copy-back check used a PowerShell JSON conversion that rejects the historical `High` and `high` keys. Retrying with a case-sensitive hash table passed. [Report tests](SG-05H-B01-build/model-report-final-tests.txt) · [Report hashes](SG-05H-B01-build/model-report-generation.txt)

Evidence updates include this BUILD record, the handoff, candidate bundle, exact pins, observations and command logs under `SG-05H-B01-build/`, the evidence index, the roadmap and `PLANS.md`. The previous B01 preflight, approved oracle packets and review receipts retain their recorded bytes. `GOALS.md` and the approved requirements are untouched. Native execution remains disabled, D01–D12 remain OPEN, and no deployment, merge, push or native qualification ran.

## Preliminary native adapter and guest-stack gaps

- Host and adapter. Select and separately approve the exact Linux/KVM/QEMU platform, immutable media and signed acquisition path. Implement supervisor/manager custody, containment at birth, actual handle/namespace/quota attribution, producer fencing and independent resource absence.
- Guest and transport. Build the pinned kernel/init/agent and observer stack. Implement actual V2 AF_VSOCK peer isolation and write-shutdown attestation, source staging and read-only mount, non-root execution confinement, tool and artifact custody, and independent final counter/correlation paths.
- Durability and qualification. Establish enforceable authority ordering at the real irreversible commit and recovery boundaries, then qualify the exact native builds with the separately designated physical observers and applicable Q01–Q11 actions. The fake clock and SQLite projection supply fixture observations only.
