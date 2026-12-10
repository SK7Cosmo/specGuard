# Phase 04 | BUILD | SG-05I-G9F4 | Targeted recovery lifecycle remediation

## Entry and pre-change observations

December 5, 2026. Execution `SG-05I-G9F4-20261205-01`, session `01a240e4-a7ca-7b01-99ca-c0dbaf20d28c`, P04 / build / remediation / default / contemporaneous. The developer identified Astra / High. The model strategy identifies GPT-6.2 Astra for critical cross-transaction assurance. Branch `feat/sg-05i-g9-offline-verification`, HEAD `530b94c224b36ca4055328a92e0896c86c7cc95b`, empty index. Ten modified tracked paths and thirteen untracked files accounted for G9 through G9F3. The downgraded G9F3 dispositions govern entry. [Independent review](../review/SG-05I-G9F3.md) · [G9](SG-05I-G9.md) · [G9F](SG-05I-G9F.md) · [G9F2](SG-05I-G9F2.md)

Both unchanged independent probes ran in a disposable working-file copy under `build/g9f4-01a240e4` before product edits. In G9F3-01 the process exited 79 at the pre-commit seam. The prior export survived. Browser retry with its generated key reported success, left two reports and one reviewed link, and left the original reference incomplete and ineligible. Replaying `review-api-key` returned 409 stale-view. In G9F3-02 the injected SQLite failure returned 503 audit-store-unavailable. A fresh service and session retained the earlier export and link but returned an empty recovery list, with zero operation rows for `pending-report`. Two exact submissions produced two total reports. Logs are `before-high-built.log` and `before-medium.log`. The first high probe hit stale prebuilt local assets. The first rebuild exposed a dependency directory omitted by the disposable copy filter. Copying the installed dependencies intact and rebuilding the local profile reproduced the finding.

## Lifecycle contract recorded before product edits

The canonical SG-R036-AC01 test interrupts a check after import and link review, then reopens the audit. Its expected result is “Earlier results and reviewed links remain accessible. The failed step has a reason and can be retried without duplicating earlier evidence.” [Canonical criterion and actions](../../docs/TEST_PLAN.md)

1. Authenticate the current local session, validate the request and check the selected mutable baseline and version. Commit an intent for the original caller key and audit-secret binding of the exact raw request. The public reference must distinguish two keys for identical requests. A browser retry must select a particular intent.
2. The report, sanitized artifact, updated audit revision and terminal receipt belong to one SQLite transaction. Its receipt carries the original key and original raw binding. An unacknowledged successful commit is replayable. A pre-commit exit rolls back all four changes and leaves the separately committed intent.
3. A handled storage rollback retains the intent. Persist a bounded storage diagnostic in a separate transaction once the database is writable. A hard exit leaves the generic missing-result reason. Reopening derives retry eligibility from the durable receipt, baseline and original version. Protected views omit caller keys, raw input and exceptions.
4. A same-file retry explicitly names the displayed operation. Verify the selected intent, all four request fields, current session, audit, mutable selection and original version before any new write. Browser JSON formatting may differ from the original API request. A different file, a different audit or a changed revision cannot complete the selected attempt. A new import remains a distinct command.
5. Publish browser success only after a committed matching receipt. Exact API replay looks up that receipt before checking the obsolete write version, as the existing idempotency contract requires. A changed body under the original key conflicts, and a fresh key at an obsolete revision remains stale. The earlier reports and reviewed links retain their identities.

The original defect had one underlying lifecycle mismatch. Admission durably identified a caller operation, but the advertised browser action initiated an ordinary upload, while the exception path discarded the admission record for a retryable rollback. Neither path could reliably project the state of the original operation on reopen.

## Implementation and observed results

The protected Local Engineering view now identifies an import by an opaque reference derived from its caller key and audit-scoped request binding. The form selects a particular interrupted operation, defaults to it when exactly one is eligible, and requires a choice when several are eligible. The operator can explicitly start a new import. That choice gets a fresh key. The client supplies the selected reference in a single bounded report-only header and verifies the committed reference and status in the response before reporting success.

Admission retains an additional keyed digest of the four report fields only when their normalized JSON differs from the submitted bytes. Raw content stays out of the diagnostic. Explicit recovery revalidates authority and request identity under a SQLite write lock, uses the existing report writer, evidence vault, graph persistence and pre-commit seam, and stores the terminal receipt under the original caller key and exact-byte binding. A matching receipt authorizes an idempotent read. New writes still run the existing version and mutable-baseline checks. Browser retry matches the original source label and encoded-content field. Exact API replay supports inputs the browser cannot reconstruct. The core workflow and G8 handoff pins retain their original bytes.

A handled SQLite failure rolls back the report write. A separate authorized update records the allowlisted storage failure on that intent, scoped by key and request binding. Reopening projects the reason and retry eligibility from durable data. A successful retry advances the audit once. A matching terminal receipt takes precedence if the process exits after committing evidence. A database that stays unwritable can retain only the already committed generic missing-result reason. Simulated pre-commit failure, process termination and process restart were exercised on Windows SQLite. Physical disk failure was outside the fixture.

| Independent finding | Corrected result |
|---|---|
| **G9F3-01 · High** | The protected browser resumed `review-api-key` at revision 3. Its transport key differed from that API key. After reload, the same reference was recorded at revision 4. Two subsequent exact API replays returned HTTP 200 and the same revision. SQLite held two report receipts total, including exactly one for the interrupted key, with the original binding. The earlier artifact and reviewed link survived and one new artifact appeared. |
| **G9F3-02 · Medium** | The injected failure returned 503 at revision 4. Reopen retained the original export, link and artifact. The one new row was an incomplete intent for `pending-report`, with its storage reason and retry eligibility. Two exact API submissions yielded revision 5, one new artifact and one matching terminal receipt. In a separate process test, Chrome displayed the reason after service exit and page reload, then displayed the terminal state after same-file recovery and a second reload. |

The [observation receipt](SG-05I-G9F4-observation.json) records the request bindings, protected references, artifact digests, linked evidence IDs, revisions and UI projections for these synthetic runs. Each before/after fixture had a separate audit identity. The corrected high receipt binding was `0dafbf9391aaee1452a69827865081c8cc051519252969368476781cd98e54d0`. The medium receipt binding was `2bea8b70bf3ac2b4fc7b2d47ba43d911636d497edc298578137aadb591d8b6b9`. Each matches its original intent. [Candidate regression cases](../../tests/test_g9f4_recovery.py)

Two interrupted callers submitting identical bytes at one revision received different recovery references. Selecting the second completed only its receipt. The first retained its own diagnostic and became ineligible after the revision advanced. Changing the selected file, source, baseline or version failed. A foreign audit, unknown reference, anonymous session, changed bytes under the original key and a genuinely stale request also failed. Exact and selected replays left the full SQLite state unchanged. A separate operation at the current revision received its own receipt and reused the content-addressed artifact.

A supplemental test simulated an intent written before the normalized field binding existed. The exact original API request still replayed. A reserialized attempt without a matching binding returned a safe conflict and pointed the operator to exact API replay. Expiry at the selected retry's commit boundary returned 403 and left the database unchanged. Two simultaneous writers using the exact API request and selected recovery agreed on one revision, one artifact and one original-key receipt.

### Preserved independent probes

Both original scripts remain in the G9F3 review copy. Byte-identical copies accompany this report. Their SHA-256 digests are in the observation receipt. The two archive paths preserve their original mixed line endings. [G9F3-01 driver](sg05i_g9f4_reproductions/review_api_reopen.py) · [G9F3-02 driver](sg05i_g9f4_reproductions/review_recovery.py)

From a disposable copy of the candidate root, with the two approved Chrome environment variables set, run the following with the project Python 3.12 interpreter.

```powershell
python -u -E -s -B codex-evidence/implement/sg05i_g9f4_reproductions/review_api_reopen.py
python -u -E -s -B codex-evidence/implement/sg05i_g9f4_reproductions/review_recovery.py
python -u -E -s -B -m unittest discover -s tests -p 'test_g9f*recovery.py' -v
```

Both original scripts exited 0 against the G9F3 candidate and 1 against the repair. Their assertions require the old failures. The high probe stopped at its expectation of an unavailable retry after seeing “Result recorded.” The medium probe stopped at its empty-list assertion after reading the operation-specific reason. The five recovery tests exercise the successful outcomes, including the later exact replays that the preserved scripts cannot reach on a corrected implementation. The supplemental read-only observer initially sampled a closing HTTP client during context teardown. A corrected high capture sampled each observation point once. Those instrumentation attempts are excluded from the regression totals.

## Evidence and readiness

**PARTIAL. The controlled component PR remains on hold.** Both reported defects have passing corrected-outcome tests. One preserved historical G4A check failed. Its rollback assertion compares all operations rows to their pre-request contents, including diagnostic intents. It subsequently attempts to reuse key `fault` for source `fail-retry` after submitting `failing.xml`. Retaining the failed operation and rejecting this changed-source replay are explicit G9F4 requirements. Changing the historical test would also alter a G8-pinned input. Its original result remains a reported failure.

A separate companion ran the same secret/XML inputs, fault and sink inspections. It checked exact equality of the graph, artifact rows and prior operations, one additional diagnostic intent, 409 for the changed source, and successful exact retry under the original key. It passed. The independent G9F5 reviewer can decide how to carry this historical assertion alongside the current contract. The implementation does not grant closure or PR readiness.

| P0 accounting basis | Observed | Partial | Externally blocked |
|---|---:|---:|---:|
| Retained independent bounded BUILD disposition | 39 | 1 | 13 |
| Retained independent supported-profile disposition | 37 | 3 | 13 |
| Bounded BUILD if G9F5 accepts the recovery observation | 40 | 0 | 13 |
| Supported profile under the same condition | 38 | 2 | 13 |

SG-R036-AC01 retains its partial disposition pending that review. SG-R032-AC01/02 retain bounded WSL/Linux observations under Python 3.14.4. Native Windows syscall evidence and a supported Linux Python 3.12 observation remain outstanding. All 68 mappings, three offline scenario rehearsals, two externally blocked scenarios and twelve OPEN gates are preserved. Formal P0 acceptance remains pending. Live Groq dispatch and real isolated runner execution stay disabled. G10 and G11 remain gated. [G9F4 disposition](SG-05I-G9F4-reconciliation.csv) · [G9F3 independent accounting](../review/SG-05I-G9F3.md)

## Regression and packaging

Windows used Python 3.12.7, Chrome 158.0.8127.107, Git 2.53.0.windows.2 and Node 26.3.0. The fixture used the existing dependency installs and a disposable copy of the candidate bytes. Scoped ordinary-user access enabled Git and browser IPC, localhost test traffic and WSL. Both browser executable variables were set. Production dependencies and deployment configuration required no changes. Whole-task duration, token use and cost were unavailable. The app reported GPT-6.2 Sol for final evidence verification after the continuation, with reasoning effort unavailable for that continuation. The task ledger retains the developer-confirmed implementation model and effort.

| Check | Executed results |
|---|---|
| Focused recovery | 5/5 on the final assets in 32.482 s. Earlier focused commands passed 1/1, 3/3 and 5/5. The two supplemental receipt captures replayed two of those checks. The legacy, commit-expiry and concurrent write control passed separately. |
| Full Python and Playwright discovery | 270/270 distinct checks passed on the final profiles in 417.615 s, including the 266 existing checks and 21 Playwright cases. Zero failures or skips. The preceding complete run passed the same 270 in 257.078 s. The interrupted final-profile invocation started 46 cases and was restarted. The two complete runs account for 540 case executions, with no increase in the distinct count. |
| Earlier independent reviews | 23/24 across G4A (10/11), G4C (3/3), G5C2 (6/6), G5C3 (1/1) and G6C (3/3), with zero skips. The one G4A failure and its passing 1/1 companion are described above. G8R passed 5/5. G8C passed 6/6 in two runs, with independently checked fresh browser and approved-case receipts from both complete runs. |
| G8 mutation and checkout | Closure 4/4, including 58 individual observation mutations and the coordinated and promotion controls. Three corrected checkout modes preserved all four original pins and rejected all 15 changes. The separate historical no-attributes checkout was refused. The unchanged G8C2 checkout test exited 1 at its obsolete byte-inequality assertion, as classified by G9F3. |
| G9F2 tracing and preservation | All five WSL modes passed, including direct, symlink and populated-submodule control reads, a known write, successful and refused loopback connects, and zero candidate network syscalls. The G9F3 inspector rechecked original and fresh per-PID traces and digest manifests. The 45-entry source inventory, three SQLite tables and prior export stayed equal across invalid pins. Original raw syscall files still reside under the ignored G9F2 build directory. |
| Frontend | 5/5 unit checks. Strict TypeScript passed for `workflow.mjs`, `local-client.mjs` and `controlled-client.mjs`. |
| Static profiles and protected-content scans | Local Engineering, Controlled and Hosted Demo built successfully. Each exported 15 files and nine resolved resources. Hosted Demo matched zero of 158 existing scan markers, zero of 125 historical identifiers and 11 named markers, and zero of 27 new fixture identifiers and nine recovery markers. The new recovery scan also passed in the Controlled export. The Local Engineering bundle contains the recovery control. |
| Canonical mappings and documents | 54 requirements, all 68 canonical mappings, 53 P0 criteria, five scenario identities and 12 open gates. All 58 fixture, historical and candidate identities reconcile with the preserved G9F3 accounting. The document validator checked the normative hashes and 369 local links. |
| Ledger and quality | Ledger generation and all 16 generator tests passed. Ruff and `git diff --check` passed, with Git's checkout warning for generated LF files. Both tracked metrics files and three exported copies share SHA-256 `f9a79cf98aaf498e799a73149e5cb6af1e1a95ef3532b451e52eb925def1e0d6`. |

Windows logs, the G4A companion invocation and both original/fresh trace comparisons are in `build/g9f4-01a240e4`. The completed final suite and independent fresh-receipt check are in `final-profile-suite-resumed.log` and `g8c-final.log`. The focused and historical replays overlap discovery where applicable. Live Vercel was outside the offline verification.

## Changed files

- Protected recovery and frontend integration in `specguard/local_report_recovery.py`, `specguard/app.py`, `frontend/components/local-client.mjs`, and `frontend/components/Workspace.jsx`.
- Focused verification in `tests/test_g9f4_recovery.py`. Exact reproduction archives in `codex-evidence/implement/sg05i_g9f4_reproductions/review_api_reopen.py` and `codex-evidence/implement/sg05i_g9f4_reproductions/review_recovery.py`. `.gitattributes` preserves their raw bytes.
- This report, `codex-evidence/implement/SG-05I-G9F4-reconciliation.csv`, and `codex-evidence/implement/SG-05I-G9F4-observation.json`.
- `PLANS.md`, `docs/design/SG-05I-G1-p0-gap-matrix.md`, `codex-evidence/EVIDENCE_INDEX.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml`, and `codex-evidence/models/MODEL_USAGE.csv`.
- Regenerated `codex-evidence/models/MODEL_REPORT.md`, `codex-evidence/models/MODEL_METRICS.json`, and `frontend/public/analytics/model-metrics.json`.

The project worktree remains on the entry branch and HEAD with an empty index. Historical evidence and the independent G9F3 report retain their entry hashes.
