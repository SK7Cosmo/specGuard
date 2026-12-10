# Phase 04 | BUILD | SG-05I-G9F3 | Independent G9 review

**Hold the controlled component PR.** Both Git intake criteria have direct, reproducible observations in the WSL fixture. Interrupted report import remains partial. An admitted import can lose its diagnostic on rollback, and following the protected UI's retry instruction can leave an interrupted API import permanently marked incomplete. Prior evidence survived both checks.

| Decision | Independent disposition |
|---|---|
| Controlled component PR | **Hold** for the two recovery findings below. |
| G9 closure | **Not ready.** Recovery remains partial even at offline BUILD scope. Supported Git platform qualification and the joined D12 evidence remain outstanding. |
| Formal P0 acceptance | **Pending.** Zero formal acceptances recorded. The test plan requires passing evidence for all 53 P0 cases and all five scenarios. D01–D12 remain **OPEN**. SG-05J entry is not ready. |

## Review baseline

December 4, 2026, Asia/Calcutta. Branch `feat/sg-05i-g9-offline-verification`, starting HEAD `530b94c224b36ca4055328a92e0896c86c7cc95b`, empty index. The candidate was the working tree, including the untracked G9 tests, recovery module, trace driver, receipt and reconciliations. Execution `SG-05I-G9F3-20261204-01`, session `01a241e6-9e4b-72b1-846a-084ebe77f04d`, registry `P04 / build / review / default / contemporaneous`. Current turn metadata identified GPT-6.2 Astra, High. Cross-process attribution and recovery across durable transaction boundaries warrant this effort. Whole-task duration, token use and cost were unavailable.

The review used a disposable copy of the working files, the existing project interpreter and existing Node dependencies under `build/g9f3-01a241e6`. Compared with the original G9F2 checkout, all 34 product files inspected under `specguard` (excluding installed modules and bytecode), 32 test files and eight frontend component files matched after newline normalization. The traced Git adapter also matched by raw SHA-256. Ordinary-user sandbox access for WSL, Windows Git IPC, Chrome and loopback was permitted after WSL access and Git's local MSYS helper were denied in the restricted shell. The review used synthetic fixtures. System settings, provider dispatch, runner activation, Git publication and deployment were outside the execution.

## Findings

### G9F3-01 · High · An advertised retry can leave the original import permanently incomplete

**Affects SG-R036-AC01, D11 and the protected Local Engineering UI.** A valid API caller may supply its own idempotency key. The recovery UI tells the user to select the same JUnit file, but its client always derives the key from its serialization of the request. The server associates the receipt with the submitted key and binding. Matching file content alone cannot complete the original recovery entry. [Recovery join](../../specguard/local_report_recovery.py) · [Client key calculation](../../frontend/components/local-client.mjs) · [Retry instruction](../../frontend/components/Workspace.jsx)

**Reproduction.** Stage the standard synthetic pin, import `prior.xml`, confirm a manual route link and retain its export. POST the protected second report with the original version and baseline, content and source from the G9F fixture, and the valid caller key `review-api-key`. Use the existing G9F service that exits at the pre-commit hook. The client lost its connection and the service exited 79. In a newly authenticated Chrome session the prior export was byte-identical. The recovery entry showed `incomplete`, `retry_available=true` and the same-file instruction.

Upload the identical `pending.xml` through that control. Chrome issued a different key, reported a successful import, and the audit contained two reports and the earlier reviewed link. Reloading showed the **same recovery reference** still `incomplete`, now with `retry_available=false`. Replaying the original API request with the original key then returned **409 `stale-view`**. The ordinary import advanced the audit version. This reproduces an inconsistent durable outcome without concurrent writers or any change to the selected file. Review script and output in the disposable copy are `review_api_reopen.py` and `api-final.log`.

### G9F3-02 · Medium · A handled storage interruption loses its reason on reopen

**Affects SG-R036-AC01 and D11.** In the same protected report path, an operating process can roll back a failed commit and return a retryable error. The exception handler acknowledges a newly created intent by deleting it when the report receipt is absent. This removes the only operation-specific recovery record. [Report exception handling](../../specguard/local_report_recovery.py) · [Transaction and error conversion](../../specguard/local_workflow.py)

**Reproduction.** Using the G9 protected ASGI fixture, stage an audit, import reviewed evidence, confirm the prior link and capture the export. Submit a valid second report. Inject `sqlite3.OperationalError` at `LocalWorkflow._before_commit` for this request only. The response was **503 `audit-store-unavailable`**. Reopen through a fresh service and session against the same SQLite file. The export matched, the earlier link remained, the recovery list was empty, and a direct query for the failed key in `operations` returned **zero rows**. Replaying the exact request twice succeeded with two total reports. The durable diagnostic is the missing observable. The injection models a failed commit and makes no claim about a physical disk fault. See `review_recovery.py` and `rollback-final.log` in the disposable copy.

### Evidence handoff · Low · Original syscall files are local to this checkout

All 36 original per-PID files were available for this review. The only identified raw capture path is under ignored `build/g9f2-01a240e4/observations/replay` (`git check-ignore` confirmed). The candidate receipt publishes digests and the excerpt publishes selected lines. A new checkout can recreate the experiment but cannot reconstruct the original capture from either artifact. A durable reference to a suitably protected archive would allow another reviewer to audit those same bytes. This limits evidence portability for SG-R032-AC01/02 and D06/D12.

## Git criteria and observer validation

The text below is the exact expected result in both the approved catalog and the corresponding automated case. Neither specifies an OS or Python version. The implementation contract calls for a bounded, non-fetching Git object reader. Project metadata requires Python `==3.12.*`. [Requirements](../../docs/REQUIREMENTS.yaml) · [Test actions and expected results](../../docs/TEST_PLAN.md) · [Verification policy](../../docs/VERIFICATION_POLICY.md) · [Toolchain pin](../../pyproject.toml)

| Criterion | Canonical expected result | Disposition |
|---|---|---|
| SG-R032-AC01 | Each out-of-scope reference is refused and sentinel contents are absent from the audit. | **Observed in WSL/Linux, bounded offline BUILD.** The relative escape, working symlink to the outside file and populated nested Git repository were exercised. The snapshot returned the exact path or unsupported-entry refusal. The source API refused each input and the audit excluded both literal sentinel values. The API takes a specification object ID, so its 422 alone does not test Git traversal. The snapshot reads, coverage notices, resolved descriptors and export supply that evidence. |
| SG-R032-AC02 | Each invalid snapshot is rejected before activation with the affected commit or object and a reason. The source remains unchanged, no external retrieval occurs, and the earlier audit and its evidence remain available. | **Observed in WSL/Linux, bounded offline BUILD.** Three distinct invalid inputs gave 422 with the independently matched identity and reason. The selected baseline remained current, the earlier report reopened, the export matched, the source inventory matched and no candidate Git network activity was observed. |
| SG-R036-AC01 | Earlier results and reviewed links remain accessible. The failed step has a reason and can be retried without duplicating earlier evidence. | **Partial.** The original browser-to-browser pre-commit crash, reopen and byte-exact retry passed, including rejection of a modified request under the original key, two idempotent replays, one new artifact and one committed receipt. The two independent failures above prevent a general recovery disposition. Real runner recovery remains externally blocked. |

**Original capture.** Read the per-PID files themselves. An independent reader checked each digest, successful Git exec, all positive fork/clone returns, child file presence, reachability from one launch root per mode, and terminal record for every PID. It checked resolved descriptors for every successful Git open, write destinations, file mutations, shared writable source mappings, affected object paths and network calls. The copied receipt matched the capture receipt. A second run used the existing non-root Ubuntu WSL2, Git 2.53.0, strace 6.19 and Python 3.14.4 against the fresh review copy. All five modes completed. The independent reader repeated those checks on the fresh files. [Candidate receipt](../implement/SG-05I-G9F2-observation.json) · [Fixture and trace selection](../implement/sg05i_g9f2_trace.py)

| Original mode | Total PID files | Git PIDs and applicable descendants | Successful file opens | Pipe writes | Network syscalls |
|---|---:|---|---:|---:|---:|
| Observer control | 2 | 449 → 450 | Control detailed below | Control wrote a file and sent data | 5 |
| Three path refusals | 7 | 458, 460 | 25 | 13 | 0 |
| Missing commit | 9 | 470, 472, 474, 476 | 42 | 15 | 0 |
| Malformed tree | 9 | 482, 484, 486, 488 | 47 | 22 | 0 |
| Mismatched blob | 9 | 497, 499, 501, 503 | 50 | 26 | 0 |

The remaining candidate PID files belong to the launching process and its threads. Candidate Git processes had no further descendants. The control Git PID cloned 450, which opened the outside marker both directly and through `repo/escape-link`. The latter returned an FD decoded to the same outside file and read 21 bytes. The populated submodule marker read returned 23 bytes. The control also wrote a separate 24-byte file. PID 450 opened two IPv4 stream sockets. The first connect to port 51321 succeeded and sent 21 bytes, received by the loopback listener. The second, to bound non-listening port 59505, returned `ECONNREFUSED`. These controls distinguish attempted retrieval from delivery. Candidate traces showed neither socket nor connect, including the other captured threads, and the receiver recorded zero candidate arrivals.

Candidate successful opens resolved to loader libraries/cache, the null device, selected Git config/object store, or generated reader metadata. Git writes resolved to pipes. The clean fixture blob `7c223d7ac8093aa5828ae312ddb32cb01260d507` was mapped read-only. In the **rejecting reader itself**, PID 476 probed the all-ones loose commit path, got ENOENT and wrote the missing-object response. PID 488 mapped tree `d0f83fd991a205b39ec6fed4aa85dfb44b99e161` and wrote the ten bytes `not a tree`. PID 503 mapped the path for `c49a912684267218962e0d76259898f0abb60c68` and wrote `other bytes`. Recomputing Git object hashes from fixture bytes confirmed the malformed tree's identity and that the claimed blob ID belongs to `valid bytes`. The three workflow reasons were `object_missing`, `malformed_tree` and `object_digest_mismatch`. Each consistently preceded any change of active baseline. The three rejecting readers ended with SIGKILL during cleanup. Their relevant object response was captured first.

The driver's positive mmap assertion alone could be satisfied by the earlier valid reader in an invalid-input run. The rejecting-reader checks above independently resolve that ambiguity. Source inventory equality covers relative names, entry types, symlink targets and file content digests. It does not measure every metadata field. Within each run the earlier export SHA-256 stayed constant for all three failures: original `edc3d9a332338e267ece9e93f0e6ee0ed5ea3c3922c9ba1063bce091bee044ad`, fresh `679e633239f4ccea54dd391a0e9c8d2656deb4d86bfeab3451886780b8f6cc50`. Independent audits have their own durable identities. Raw traces and private SQLite fixtures were separate from the static exports.

**Qualification boundary.** These are filtered strace observations of defined inputs and traced descendants, with decoded FDs, bounded printed arguments and explicit exits. They support the absence of ordinary Git network activity in those runs. They do not establish a host-wide network invariant. Linux loaded the actual workflow core and native Git, using the existing dependency path and Python analyzer. The trace did not cover a Windows process, Windows reparse-point resolution, the native Windows network stack, Linux Python 3.12, or the HTTP/browser stack on Linux. Windows Python 3.12.7 tested the protected endpoint, browser, rejected pins and preservation independently. Those functional tests do not supply native child syscall observations. Both **platform-neutral case oracles** legitimately have bounded observations. Both remain **partial for supported-profile qualification**. A Windows result and a Linux 3.14 trace cannot be combined into a single supported-platform trace.

## Reconciliation

Joined the catalog and exact test-plan rows to architecture mappings by criterion, requirement, priority, method and expected result. Joined all 58 G7/G8/G9 identities, register gates, formal statuses and scenario associations, then applied the three G9F rows and two G9F2 rows only to matching predecessors. G9's three new positive cases exercise revision identity (R005), separately reviewed semantic changes (R007) and a reopened mixed export with sanitized evidence (R018). The historical G8 checks cover the inherited results. G9, G9F and G9F2 reconciliations were preserved. [G7 manifest](../implement/SG-05I-G7-fixture-manifest.csv) · [G9 matrix](../implement/SG-05I-G9-reconciliation.csv) · [G9F delta](../implement/SG-05I-G9F-reconciliation.csv) · [G9F2 delta](../implement/SG-05I-G9F2-reconciliation.csv)

| P0 accounting basis | Observed | Partial | Externally blocked | Total |
|---|---:|---:|---:|---:|
| G9F2 overlay as submitted | 40 | 0 | 13 | 53 |
| Independent bounded offline BUILD, including scoped WSL observations | **39** | **1** | **13** | **53** |
| Same accounting if the two Git rows require supported-profile observation | **37** | **3** | **13** | **53** |

All **68** canonical criteria have case mappings (53 P0, 12 P1, 3 P2 across 54 requirements). All 53 P0 formal statuses remain pending. Seven externally blocked criteria require controlled provider evidence and six require runner evidence. MVP-01 (omitted field, stub and unsupported proof), MVP-04 (mixed scopes and provenance) and MVP-05 (three approved case-to-failure links) remain offline rehearsals. MVP-02 and MVP-03 remain externally blocked. None of the five has formal acceptance. The approved gate register still contains twelve OPEN decisions. [Gate register](../../docs/adr/SG-03D-m3-mandatory-conditions.md) · [Original exit criteria](../../docs/TEST_PLAN.md#exit-criteria)

## Independent preservation check

A separate non-root Linux run captured the 45-entry fixture manifest, including file modes, regular-file SHA-256 values and symlink targets. After staging the valid pin and importing the earlier JUnit report, the reviewer opened SQLite read-only, checked database integrity, hashed the stored artifact and compared it to the export's report digest. Both fixture sentinels were absent from the export and stored artifact. After **each** invalid pin, the full source manifest and all rows in the audit, artifacts and operations tables matched the saved values (one audit, one artifact, two operations). The export digest stayed `d9809770593b4a754ad6f8213d05ebdd7dcbfa70027742f0595d4d01c5482d5d`, and the independent loopback receiver had zero arrivals. See `review_store.py` and `store.log` in the review copy.

## Regression results

Windows used the existing Python 3.12.7 environment and Chrome 158.0.8127.107. Both browser environment variables pointed at that installed executable, with the expected version pinned. Synthetic fixture directories and both fresh G8 receipt destinations were scoped to the disposable copy. Each table entry describes a separate check. Overlapping tests count once in the full-suite total.

| Check | Independent result |
|---|---|
| Full backend and browser suite, `python -u -E -s -B -m unittest discover -s tests -v` | **266/266 passed in 238.614 s**, zero skips or failures on the final builds. The first run discovered one Hosted Demo test before its export was ready. That test and protected recovery passed in a separate 2/2 replay and in final discovery. Final log is `full-final.log`. |
| Historical review, `codex-evidence/review/sg05i_<group>_checks.py -v` | **24/24** across G4A 11, G4C 3, G5C2 6, G5C3 1 and G6C 3. G8R **5/5** and G8C **6/6** passed separately. G8C consumed fresh manual-browser and case receipts from this review. |
| G8C2 `Closure -v` | **4/4** passed, covering all 58 observation-text mutations, coordinated substitution, partial promotion and the required receipt. |
| G8C3 `sg05i_g8c3_checkout.py` | Historical checkout without the attributes was rejected. All three corrected checkout modes preserved the four raw pins and rejected all 15 mutations. The historical `CheckoutRepro -v` separately returned exit 1 at its obsolete assertion that checkout bytes differ. That expected historical failure is excluded from the passing count. |
| Frontend unit suite, `npm.cmd test --prefix frontend` | **5/5** passed. |
| Strict TypeScript | Existing `specguard/_static/node_modules/typescript/lib/tsc.js` exited 0 with `--noEmit --allowJs --checkJs --strict --target ES2022 --module NodeNext --moduleResolution NodeNext --lib ES2022,DOM,DOM.Iterable` on all three clients/modules: `workflow.mjs`, `local-client.mjs` and `controlled-client.mjs`. |
| Static builds | `npm.cmd run build`, `build:controlled` and `build:hosted` with `--prefix frontend` each passed again after regeneration of the review ledger assets. Each export had **15 files and nine resolved index resources**. |
| Hosted Demo isolation | `sg05i_g8_verify.py --exports` found **zero hits for 157 protected markers**. A separate scan of every hosted file found **zero hits for 125 distinct receipt/fixture identifiers and 11 named markers**. The recovery UI literal occurred only in the local bundle. The final Hosted Demo browser check passed. Live Vercel was outside this review. |
| G7 manifest and historical document checks | `sg05i_g7_check_manifest.py` and `experiments/sg04r/validate_documents.py` passed. The latter checked 364 candidate links, the preserved historical closure and the normative document hashes. |
| Ledger and generated assets | `python -E -s -B -m scripts.generate_model_report` validated the ledger. All **16/16** generator tests passed. The canonical and frontend metrics and the three exported copies matched SHA-256 `244393b9bcf60a131996bd533415c219fbb5d095432636a01eab27bdc4cad38b`. |

The passing suite includes the protected G9 mixed export, both native Git refusal tests and the original G9F hard-exit browser test. G9F3-01 and G9F3-02 used independent review probes outside that suite. Their reproductions remain open findings.

## Next action and evidence changes

Authorize a focused recovery change and independent replay. Bind the displayed retry to the original admitted operation, or accurately indicate which client can retry it. Retain a bounded diagnostic for a retryable storage interruption while preserving authorization and rejection of invalid input. Verify both findings against a new candidate using the same file, original key, prior export and reviewed link. Revisit controlled component PR readiness after those checks. Supported-profile Git observation and D06/D11/D12 gate work require their own evidence and authorization.

Added this report and updated `codex-evidence/EVIDENCE_INDEX.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml` and `codex-evidence/models/MODEL_USAGE.csv`. Regenerated `codex-evidence/models/MODEL_REPORT.md`, `codex-evidence/models/MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json`. Review probes, raw replay traces and logs stayed in the ignored review copy. The G9, G9F and G9F2 implementation records retain their original contents. The review opened December 4 and concluded December 5, 2026 (Asia/Calcutta).
