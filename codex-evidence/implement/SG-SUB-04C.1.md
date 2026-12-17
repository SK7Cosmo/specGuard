# Phase 04 | BUILD | SG-SUB-04C.1-20261214-01 | Restricted Native Runner POC

## Candidate and authority

SpecGuard candidate `feat/sg-sub-04c1-native-runner` with local working-tree changes over `c38d5d69ef46bd0cb0f6a92796143a0811ceb976` (PR #28 merge). At entry, `main` was clean and matched `origin/main`. A read-only GitHub query confirmed the same revision. The owner directed the feature branch after the initial runner files and task mapping had been created on `main`. The branch switch carried those edits with it. The submission candidate is uncommitted. The implementation and test inventory has SHA-256 `9fcb761669b3e4b7a920ffd0abd800a7652760085a53ce520cc3ab4a68d218a1`. [Changed product and test files](SG-SUB-04C.1/implementation.sha256)

Task `SG-SUB-04C.1` is P04 / `build` / `implementation`. Codex session `01a272db-a80a-7802-9e93-25b6e0201344` started December 14 and resumed December 17, 2026 (Asia/Calcutta). Desktop reported `gpt-6.2-sol` at medium reasoning. The selection fits a bounded change spanning Windows process control, evidence admission, and authenticated browser workflow. [Model usage ledger](../models/MODEL_USAGE.csv)

## Product behavior and boundaries

The owner-supplied Loan API is pinned to commit `3c04a45b9afe098b45c3ca04a758270be8013997`, tree `fc20624f3555aeccc17b4f3d395618b9ecf89709`, a SHA-256 manifest of the pinned Git bytes, and the reviewed `uv.lock`. The runner materializes those bytes in a private scratch directory per run. The application starts the fixed pytest worker after an authenticated operator opts in through the profile and selects **Run Loan API tests** in Evidence Vault. The worker launches without a shell with a minimal environment. It compares the dedicated environment's installed versions to the lock before importing pytest.

The Windows Job allows one process and caps process memory at 512 MiB. The supervisor sets a 30-second wall deadline, a 16 KiB log limit and a 256 KiB JUnit intake limit. It stops the worker on timeout, cancellation, or loss of session authority. The worker permits local asyncio socketpair activity for the in-process TestClient and denies other network operations covered by the Python audit hook. The trusted host account, CPython 3.12.7, owner-provisioned locked packages, Git, Node and a private writable directory beside the audit database remain environmental dependencies. The same-user process and Python audit guard provide research-grade controls. Kernel-enforced filesystem and egress isolation remain deferred.

Native reservations and receipts persist by audit and baseline, with up to 32 runs per audit. Each completed run records the repository and specification identity, process timestamps, exit code, log, counts, JUnit digest and evidence report ID. The evidence transaction admits a valid report and its receipt together. A stale baseline or cancelled run cannot admit a report. An orphaned reservation becomes interrupted when its lease expires. The JUnit download checks the stored bytes against the receipt digest. The stored JUnit removes the pytest hostname attribute and retains test identities, outcomes, times and assertion details.

The existing report importer and deterministic evaluator handle the normalized native results. A parameterized test preserves its full JUnit identity, and the reviewer selects the corresponding pinned function and assertion. Equality assertion review is limited to the digest-pinned Loan test file. Case approval, test linkage and assertion relevance use the existing workflow. Native execution runs the repository's existing suite. General generated-case execution, arbitrary repositories, confidential repositories, and hosted execution remain outside this POC.

The historical isolated runner requirements for least-privilege confinement, bounded resource enforcement, independently authorized launch, verified descendant teardown, recovery and physical evidence admission remain subject to SG-R034, SG-R035, SG-R036, the six G11 criteria and the applicable D03, D08, D09, D11 and D12 gates. Formal qualification and SG-05J entry remain pending. [Historical qualification contract](../../docs/adr/SG-P06-R04G-runner-contract.md) · [Capability matrix](../../docs/adr/SG-05A-vercel-readiness.md#sg-sub-04c1-execution-capability-matrix)

## Observed execution and verdicts

Two native runs each returned pytest exit 1 with **31 passed, 3 failed, 0 skipped and 0 errors**. Their measured durations were 11.984 and 11.703 seconds. The expected failures were established for the pinned sample before this implementation. Score 679 returned an approval, a loan exactly at the 40% debt-to-income cap returned a rejection, and the 37-month rate at score 740 was 6.50% where 7.75% was specified. Both runs produced distinct run, report and test-result IDs. Replaying the start request key reused its reservation, overlapping starts were rejected, and report reviews remained bound to the first run. Reopening the database with native execution disabled preserved the exported results. [First native JUnit](SG-SUB-04C.1/native-junit.xml) · [Run and verdict receipts](SG-SUB-04C.1/replay.json) · [Original sample checkpoint](SG-SUB-04C.md)

| Requirement | Deterministic criterion verdicts in the verification audit |
| --- | --- |
| SG-R901 · Submit and validate | AC01, AC02 and AC03 unresolved |
| SG-R902 · Credit and income | AC01 failed with an approved case and reviewed assertion. AC02 unresolved. |
| SG-R903 · Debt burden | AC01 failed |
| SG-R904 · Amount and duration | AC01 and AC02 unresolved |
| SG-R905 · Explain and price | AC01 unresolved. AC02 verified after reviewing both 36-month base tier results. AC03 failed. |
| SG-R906 · Retrieval | AC01 and AC02 unresolved |

All 13 criteria started unresolved before assertion review. The replay reviewed five concrete assertions. Nine criteria had insufficient admitted evidence after review. The matched imported fallback report coexisted with both native reports. Timeout with a shortened supervisor deadline, an explicit cancellation after process start, and a missing-dependency run ended as timed-out, cancelled and execution-failed respectively. Each withheld the JUnit report and left no runner scratch directory.

All three final native replay checks passed. Local Chrome at 390 px staged the sample specification, started a run by keyboard, displayed progress and completion, downloaded genuine JUnit and followed the report link to native provenance. Twelve existing browser regressions passed in the parallel run. The revision-approval check exceeded its five-second assertion window in that run and passed on isolated replay. The controlled, local and hosted frontend build targets and eight frontend checks passed. The hosted browser check confirmed that the capability was unavailable and that the static UI sent no audit API requests. The rebuilt Hosted Demo contained the exact generated metrics asset.

The focused backend run passed 75 tests covering protected ingress, Local Engineering, the evidence vault, the static analyzer, the Runner V2 fixture, approved case evidence and offline audit behavior. The broader early run discovered 323 tests, skipped 27, and reported one error from a runner shutdown test double and one catalog hash assertion failure. The corrected test double passed in the focused rerun. The catalog assertion expects the digest from before commit `6691694`. The catalog on this branch is byte-identical to the starting commit after Git line-ending normalization and therefore has the newer digest. The approved catalog was preserved.

## Replay and independent review

Use the approved Loan checkout and provisioned Windows environment from the [setup guide](../../README.md#run-the-pinned-loan-api-suite). The optional receipt output must point to a private directory.

```powershell
$env:SPECGUARD_LOAN_REPOSITORY = (Resolve-Path build/sg-sub-04c/loan-api).Path
$env:SPECGUARD_LOAN_SITE_PACKAGES = (Resolve-Path build/sg-sub-04c/loan-api/.venv/Lib/site-packages).Path
$env:SPECGUARD_WORKSPACE_BROWSER = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$env:SPECGUARD_LOAN_RECEIPTS = Join-Path (Resolve-Path build).Path 'sg-sub-04c1-receipts'
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_native_loan.py -v
```

The initial managed-shell native run timed out. Subsequent scoped verification ran the fixed sample under the Windows Job and private scratch controls. The replay reproduced the owner reference, and the same run records support the verdict and restart assertions. The working-tree candidate is available for independent review before SG-SUB-04D uses this execution mode. A live AI audit has its separate authorization conditions. No commits, merges, deployments or live provider requests were made during this task.

The evidence index, lifecycle registry and model ledger include the new task. The ledger validator regenerated the Markdown report, canonical JSON metrics and hosted JSON copy. All 17 report-generator tests passed. Durations in the run receipts measure the Loan API test process and its workspace lifecycle. Codex execution duration, tokens and costs remained unavailable. [Evidence index](../EVIDENCE_INDEX.md) · [Model report](../models/MODEL_REPORT.md) · [Model metrics](../models/MODEL_METRICS.json)
