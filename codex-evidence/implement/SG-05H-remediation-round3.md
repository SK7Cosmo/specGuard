# Phase 04 | BUILD | SG-05H | Targeted Remediation Round 3

**Disabled component remediation COMPLETE. Real runner activation BLOCKED.** Request targeted independent closure verification of R2-01 on the v5 candidate. D03, D08, D09 and D11 remain OPEN. [Independent Round 2 review](../review/SG-05H-re-review-round2.md)

## R2-01 · Recovery of migrated over-limit history

The v4 transition trigger required recovery to retain the recorded output count and also required that count to meet the manifest cap. For v3 history accepted above that cap, SQLite rejected the transition and rolled back newly verified cleanup evidence. The ordinary attempt reader would also reject the result after a successful commit.

| Unchanged independent fixture with a one-byte manifest limit | Before | After |
| --- | --- | --- |
| One recorded byte | Verified cleanup committed and the count stayed at one. | Verified cleanup committed and the count stayed at one. |
| Two recorded bytes | The observer removed the inert allocation. Recovery returned `storage-unavailable`. Reopen showed `cleanup-blocked`, count two and a null evidence reference. New approval was denied. | Verified cleanup committed and reconciliation found no active block. The record retained count two. The over-limit result remained inadmissible. |

The v5 trigger exempts only `cleanup-blocked → recovered` from the per-manifest output cap. That edge still requires cleanup evidence and the same count, reason, finish time and truncation metadata. A recovered attempt still cannot carry an exit status. The store returns a cleanup acknowledgment after the transaction commits. Ordinary attempt lookup still rejects the historical result, and Vault history still emits `attempt-altered / result-policy-invalid` with no manifest digest. A fresh approval remains required. New result writes continue to enforce the manifest cap in the store and SQLite.

Explicit initialization of a recognized v4 file replaces only the affected trigger and advances the version in one transaction. The file stays closed to normal runner operations until that initialization succeeds. Supported older files receive the v5 trigger through the existing migration. Tests compare the old trigger definitions and row contents after an injected late migration failure. Repeated initialization preserves the original events and recovery provenance.

The new v4-to-v5 file-backed regression verifies a rejected proof, a recovery-event insertion failure, restart after each denial, exact preservation of the attempt row except its state, retention of scope identity, and one appended recovery event with its actor. It also confirms that both a consumed grant and a pre-recovery pending grant are unusable, a new over-limit run ends `incomplete / output-limit` with the bounded byte count, and the Vault export is byte-identical. Existing tests cover writer-lock expiry, prior approval and recovery write failures, process exits, and direct SQL output limits. [Approved acceptance cases](../../docs/TEST_PLAN.md) · [Mandatory conditions](../../docs/adr/SG-03D-m3-mandatory-conditions.md)

## Separate AI test correction

The approval workers still race. The test now collects both approval results before dispatch, so it can consistently assert that the superseded grant is refused and the current grant succeeds. It retains the one-request and changed-context conflict assertions. A separate test verifies the other schedule, where the first operation completes before the next approval and the retry returns the same result object with one captured request. The production AI implementation is unchanged.

The original independent fixture was kept intact. All five runner assertions ran directly on the candidate with `-k UpgradeAndEvidence`. All seven checks also passed with the historical `tests/test_ai.py` loaded in memory from `git show 9d75cb4:tests/test_ai.py` for the two AI schedule controls. The forced first-dispatch-before-second-approval control deliberately expects the historical concurrency assertion to fail, so it targets that historical test. The two current AI schedules passed 40 repetitions each.

## Verification

| Check | Observation |
| --- | --- |
| Baseline reproduction | `python -E -s -B -m unittest discover -s codex-evidence/review -p sg05h_round2.py -v` ran seven checks. Six passed and the historical two-byte case reproduced R2-01. |
| Current independent fixture | All five unmodified runner cases passed directly. The complete seven-case fixture passed with the two historical AI schedule controls replayed as described above. |
| Prior 25 independent assertions | All 15 original cases passed via the established component replay and all ten cases in `sg05h_rereview.py` passed unchanged. The replay loaded the v4 adapter in memory, changed its temporary schema version to 5 and substituted the two inspected source hashes below. No fixture or adapter file was edited. The three out-of-scope historical raw SQL discrepancies were excluded as requested. |
| File-backed SQLite and runner | All 40 cases in `test_runner.py` passed. A focused repeat selected ten recovery, migration, commit and output checks. |
| Backend and local boundary | 170 discovered, 169 passed and one skipped. The default partition passed 152. The 11 authority tests passed, including all 21 protected method/path pairs. The ingress suite passed six and skipped its browser fixture because an approved browser path was unavailable. Authority and ingress used approved Windows loopback. |
| Dependencies and lint | Offline UV verified the 21-package lock. The installed TypeScript and Babel parser tree and Node worker syntax passed. Scoped Ruff lint and formatting passed. Broad Ruff reports the pre-existing I001 in `tests/test_generate_model_report.py`. |
| Evidence and model tracking | Document validation verified 54 requirements, 68 acceptance-case mappings and 234 local links. The model generator validated 45 ledger records. All 16 generator tests and `git diff --check` passed. The nine prior SG-05D review cases passed. |
| Hosted Demo | `npm.cmd run build --prefix frontend` passed with offline npm and Next telemetry disabled. The scan of 15 static export files found no protected runner routes, private SG-05H identifiers, provider key name or synthetic secret prefix. Canonical, public and exported metrics matched SHA-256 `c0223526165ca82f1e951da4ff981e9539b2ad7e41e2004b411588a6fdb723fb`. |

Replay used the immutable `sg05h_replay_v4.py` with `main(False)`, its own original assertion check, and LF-normalized SHA-256 pins `789734e89db6f723d99003a505778510e281d7c5b9f371403d1e28903fed8920` for `storage.py` and `ff9933f9a8a5f2812291161f2febfa59d6f97b03f76ef3e820841fdf553e0bb3` for `runner_store.py`. Its other pin was unchanged. The latest independent fixture's LF-normalized SHA-256 is `d8ddd26bc61f6cdac9d655fc57e18c383aa18b5976cc75eeff144a1acfe97ff9`. [Replay adapter](sg05h_replay_v4.py) · [Original fixture](../review/sg05h_sqlite.py) · [Additional independent cases](../review/sg05h_rereview.py) · [Round 2 independent fixture](../review/sg05h_round2.py)

These checks validate SG-R034-AC02, SG-R035-AC01 and SG-R036-AC01 at the disabled component boundary and repeat the local SG-R031-AC01 denial checks. Real host inventory trust, isolation, resource enforcement, teardown, Linux durability and stale backups remain unverified. No guest image, QEMU process or repository workload was used. Hosted Demo verification is limited to a local static export.

## Execution and handoff

On 2026-11-30, task SG-05H was registered to P04 / build. Execution `SG-05H-20261130-08` continued session `01a22a68-7c17-7b00-9c91-e4857f3266a9` on `feat/sg-05h-isolated-runner` at `9d75cb4d0ed68a7b4cbf1a3e03f22c1b8dcbc6bc`. Session turn metadata reports GPT-6.2 Sol / High. High effort was used for SQLite upgrade atomicity and the boundary between recovery evidence and historical result validity. Activity was remediation, mode default, origin contemporaneous. Duration, token usage, resource usage and cost were unavailable.

Evidence changes comprise this report, the provisioning ADR, `PLANS.md`, the evidence index, the model ledger, the generated model report, and the canonical and public metrics. Targeted independent closure should rerun the paired fixtures, fail the recovery-event write after a fresh proof, compare the preserved records, and check the final Vault and fresh-approval behavior. [Provisioning ADR](../../docs/adr/SG-05H-runner-provisioning.md) · [Model ledger](../models/MODEL_USAGE.csv)
