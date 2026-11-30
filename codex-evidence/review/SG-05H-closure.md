# Phase 04 | BUILD | SG-05H | Targeted Independent Closure Verification

**Controlled component PR READY. Real runner activation BLOCKED.** R2-01 is FIXED. All eleven known findings are closed for the disabled component. The targeted review found no material regression introduced by v5. D03, D08, D09 and D11 remain OPEN.

## Migration and recovery

I ran the original independent one-byte and two-byte migration cases against v5 with their assertions intact. The independent fixture retained SHA-256 `d8ddd26bc61f6cdac9d655fc57e18c383aa18b5976cc75eeff144a1acfe97ff9`. Both reopened databases cleared their durable block after a fresh verified cleanup, retaining the original count under the one-byte policy. The two-byte result remained inadmissible. This closes the availability defect reported against SG-R034-AC02, SG-R035-AC01 and SG-R036-AC01. [Original finding and control](SG-05H-re-review-round2.md) · [Preserved regression](sg05h_round2.py) · [Round 3 remediation](../implement/SG-05H-remediation-round3.md)

I inspected the SQLite trigger and migration directly. The sole v4 trigger change exempts the recovered state from the per-manifest count comparison. Its allowed predecessor is cleanup-blocked, evidence is required, and recovery must preserve count, reason, finish time and truncation. New attempt writes retain the cap. Recognized v4 initialization replaces the trigger inside the same immediate transaction as the schema version change. The store verifies proof, invalidates pending grants, updates state and appends an attributed event in one transaction. It acknowledges cleanup after commit. Ordinary result lookup still enforces the original manifest cap. [SQLite schema and migration](../../specguard/storage.py) · [Recovery and result reader](../../specguard/runner_store.py)

I also inspected and executed the v4 upgrade regression within the backend suite. It compared actual SQLite rows across reopen. Invalid proof and an injected recovery-event insertion denial each left the block intact. After rollback the complete attempt, scope and event rows matched their original values. Successful recovery changed only the attempt state, filled the scope evidence reference and appended one attributed event. The Vault returned an altered marker without a digest and retained byte-identical export. Both consumed and previously pending grants were refused. A fresh approval admitted a new attempt whose two-byte response yielded incomplete/output-limit, one recorded byte and no exit status. Fresh approval is required for the next invocation. [File-backed upgrade test](../../tests/test_runner.py)

## Consolidated finding status

| Finding | Status | Current verification |
| --- | --- | --- |
| F1 approval expiry under contention | FIXED | Real intent sampled expiry after the SQLite writer wait. |
| F2 lost response and duplicate approval | FIXED | Concurrent decision retries converged, changed payload conflicted, consumed authority survived reopen. |
| F3 cleanup proof for different inventory | FIXED | Disjoint observer and stale challenge could not release the block. |
| F4 storage fault after start | FIXED | Inert allocation was cleaned immediately, before the error returned. |
| F5 completion without launch intent | FIXED | Store and SQLite predecessor assertions passed. |
| F6 damaged manifest in Vault | FIXED | Verified history withheld ordinary evidence and preserved the earlier verdict. |
| N1 covered secret in metadata | FIXED | Covered inventory label withheld. Independent overrun and cleanup diagnostic checks passed. |
| N2 migration audit loss | FIXED | Grant invalidation retained attribution, migration rollback and reopen tests passed. |
| N3 committed output cap | FIXED | Store and SQLite terminal limits held. Over-limit output remained inadmissible after recovery. |
| N4 recovery challenge expiry | FIXED | Deadline remained bound to committed policy, including writer contention. |
| R2-01 migrated over-limit cleanup | FIXED | Both original boundaries passed, including successful cleanup of the two-byte historical record. |

## Regression evidence

| Verification | Independent run |
| --- | --- |
| Original fifteen component assertions | 15/15 passed with the preserved v4 replay driver in component mode. In memory only, I changed the fixture schema version to 5 and substituted the two normalized candidate source pins recorded in Round 3. The driver's assertion comparison remained active. |
| Ten further independent cases | 10/10 passed using unittest discovery of `sg05h_rereview.py`. |
| Round 2 runner controls | 5/5 passed using discovery of `sg05h_round2.py -k UpgradeAndEvidence`. This includes both original migration boundary assertions. |
| Corrected AI orderings | 50 runs of each current test, 100/100 passed with in-memory transport. Concurrent approval workers now both finish before supersession is asserted. The stale grant is denied, the current grant completes, and changed context conflicts, with one request. The separate dispatch-first case returns the identical cached object on reapproval with one request. The diff against the starting baseline shows only test edits for this correction and no change to production AI. |
| Backend discovery | 152/152 passed outside the two local HTTP modules, including all 40 runner cases. Local authority 11/11 passed. Ingress six passed, one skipped for missing approved browser executable. Total 170 discovered, 169 passed, one skipped. |
| Protected dispatch | All seven methods on each of approval, run and recovery returned 403 with a valid local session (21/21). Inspection and the disabled-adapter test confirmed that QEMU allocation, start and collect refuse dispatch. |
| Hosted Demo | Offline `npm.cmd run build --prefix frontend` with telemetry disabled exited zero. All three pages exported. Scanned 15 export files for the two protected runner path markers, private execution ID prefix and provider key name, with zero hits. |
| Model evidence | `python -m scripts.generate_model_report` validated 46 executions. All 16 generator tests passed on the refreshed ledger. Canonical, public and freshly exported metrics shared SHA-256 `bdc5c5020ea53a03e60f32817ad4dc936086499940123ea8a8e5696f76e9e3c8`. |

The three historical raw SQL classifications stand. V5 changes the recovery edge and its acknowledgment. The stale timestamp in a private query, the unkeyed row counted as approval, and the raw integrity-verifier read retain their earlier classifications. The 15/15 figure applies to component replay. Historical raw mode was not rerun this round. [Classification and compatibility details](SG-05H-re-review-round2.md)

## Handoff and model tracking

The PR can present the disabled runner with single-use approvals, durable intent and cleanup, verified history and protected route denials. Disclose the browser skip and the local-only Hosted Demo build. Real guest isolation, Linux durability, stale backup recovery, host inventory trust, physical teardown and real resource enforcement await separate activation evidence.

Suggested commit message · `feat(runner): add disabled runner with durable approval and verified cleanup`

2026-11-30, P04/build, SG-05H, review/default/contemporaneous. Execution `SG-05H-20261130-09`, session `01a22acb-49d6-7cd2-b30b-58aca4ec834f`. Verified branch `feat/sg-05h-isolated-runner` at `9d75cb4d0ed68a7b4cbf1a3e03f22c1b8dcbc6bc`. Turn metadata confirmed **GPT-6.2 Astra / Medium** for this bounded follow-up. Usage, duration and cost measurements were unavailable. The two Windows local HTTP suites used narrowly scoped execution approval. Review changes comprise this report, PLANS.md, the evidence index, model ledger, generated report and both metrics copies. Production implementation and prior review fixtures were preserved.
