# Phase 04 | BUILD | SG-05H | Independent Review Remediation

**COMPLETE for the six disabled-component remediations. Ready for independent re-review. Real runner activation remains BLOCKED.** D03, D08, D09 and D11 remain OPEN.

## Execution record

On 2026-11-30 (Asia/Calcutta), execution `SG-05H-20261130-04` started on `feat/sg-05h-isolated-runner` at `9d75cb4d0ed68a7b4cbf1a3e03f22c1b8dcbc6bc`. The starting worktree included the uncommitted build and independent-review artifacts. The observed execution continued session `01a22a68-7c17-7b00-9c91-e4857f3266a9` and the developer-confirmed SG-05H assignment of GPT-6.2 Sol / High. The reasoning effort supports concurrency, cleanup scope and durability work. Tracking classification is P04 / build, remediation, default, contemporaneous. Session duration, token use, cost and resource measurements are unavailable. The exit branch and HEAD are the same. No commit, remote write, PR, activation or SG-05I work occurred.

## Findings and disposition

| Finding | Reproduction on the reviewed baseline | Remediation and passing component observation | Acceptance and gates |
| --- | --- | --- | --- |
| F1 / P1-1 | The original writer-lock case sampled time before `BEGIN IMMEDIATE` and accepted intent after the exact expiry boundary. | Issue, reserve and intent read the clock inside the write transaction. Dispatch checks the consumed grant after acquiring its own writer transaction and reads the clock again immediately before handoff. The revised contention test holds a real SQLite writer at each boundary and reaches exact expiry without entering the adapter. | SG-R033-AC01, D03. |
| F2 / P1-2 | The historical lost-response case found two approved rows for one human decision. | The audit-scoped decision key and canonical digest bind principal, manifest and expiry. The grant, decision and event commit together. Identical retries return the original grant and its effective state, including while another operation holds the lease. Changed payload conflicts. Concurrent retries and replies lost before reopen return one grant even after consumption. A distinct grant requires a fresh explicit decision identity from the trusted caller. | SG-R033-AC01 and SG-R036-AC01, D03/D11. |
| F3 / P1-3 | Two absence observations from disjoint domains projected to the same proof fields. | Intent atomically commits a canonical nonempty resource inventory, bound to attempt and manifest environment. The lease issues a fresh, deadline-bound cleanup challenge tied to phase and principal. The store requires exact inventory, scope, flags and evidence identity and rejects proof replay. The revised tests exercise wrong domains, empty resources, changed identity and phase, stale proof, duplicate evidence and exact deadline. Legacy intent with no known inventory remains blocked. | SG-R034-AC02 and SG-R035-AC02, D09/D11. |
| F4 / P1-4 | Source inspection found the post-start storage error exited before cleanup. The direct reproduction denied the running write and observed only `preflight`, with durable intent retained. | The adapter cleanup port is reached through `finally` with the already committed plan, even if SQLite cannot be read or updated. A missing verified conclusion leaves the durable active state or cleanup block. Tests inject SQLite faults before intent, during inert start, after start and during result publication. They observe immediate cleanup of a live inert allocation whenever start could allocate. | SG-R034-AC02 and SG-R035-AC02, D09/D11. |
| F5 / P2-1 | The original store predicate permitted a completion write immediately after reservation. | Persistence enforces legal predecessor/successor and result combinations under the process lease. Running requires persisted intent and inventory. Recovery requires a current, valid proof while the lease is held. Direct store tests reject skipped intent, invalid terminal writes and proofless recovery. | SG-R034-AC02 and SG-R036-AC01, D03/D09/D11. |
| F6 / P2-2 | The historical audit history published an ordinary digest for a damaged manifest. | History joins attempts to the same approval and verifies bounded manifest bytes, digest and staged scope. A damaged attempt produces one sanitized `attempt-altered` marker with no digest. Approval-only events and other valid history remain available. Tests corrupt completed and blocked attempts and verify unchanged Vault export and verdict behavior. | SG-R016-AC01, SG-R017-AC01 and SG-R036-AC01, D11. |

Schema v3 adds the decision and cleanup tables. Explicit upgrade revokes unused v2 grants that lack decision identity and retains attempt history. Old post-intent records without an authoritative inventory remain blocked. The default QEMU adapter still refuses allocation, launch and collection. Cleanup proof depends on an independently trustworthy observer that respects its deadline. The controlled port can reject a late response. It cannot enforce an OS-level deadline against an uncooperative backend. That enforcement, the authoritative current session and baseline at protected-route integration, Linux host behavior, power-loss and stale backup recovery, guest provisioning, and actual isolation remain pending.

## Original review cases and revised entry points

Ran all 15 cases in `codex-evidence/review/sg05h_sqlite.py` before editing. After remediation, ran all 15 again against the frozen, original SQL-bearing sources and cleanup contract in the ignored local `.venv/sg05h-review-baseline` scratch copy. Both historical runs produced 10 passes and the same five expected reproductions. The original fixture and its expected outcomes are unchanged. Its fixture SHA-256 is `1810846e1798872e6d36720251047b3747947c23f2622ef6cd552ded0743edb3`. Its source-hash guards intentionally prevent rerunning the historical SQL directly against the new implementation.

The original outcomes were then exercised against the revised component through the following regression cases in `tests/test_runner.py`. These tests were authored for remediation and await independent re-review.

| Original review case | Passing revised regression |
| --- | --- |
| `test_thread_race_and_committed_replay` | `test_live_attempt_cannot_race_restart_recovery_or_another_launch` and `test_consumes_once_and_history_survives_reopen` |
| `test_separate_process_contender` | `test_separate_process_lease_and_crash_boundaries` excludes a separate process before it can contend for launch authority |
| `test_sidecar_excludes_other_open_handles_and_process` | `test_live_attempt_cannot_race_restart_recovery_or_another_launch` and `test_separate_process_lease_and_crash_boundaries` |
| `test_closed_process_before_commit` | `test_separate_process_lease_and_crash_boundaries`, process exit in the uncommitted reservation |
| `test_closed_process_after_consume` | `test_separate_process_lease_and_crash_boundaries`, process exit before durable intent |
| `test_closed_process_after_intent_retains_slot` | `test_separate_process_lease_and_crash_boundaries`, process exit after intent |
| `test_failed_recovery_keeps_block_on_reopen` | `test_recovery_event_failure_rolls_back_verified_conclusion_and_preserves_block` |
| `test_failed_running_write_preserves_intent` | `test_failed_state_write_after_start_cannot_release_attempt` and `test_cleanup_stops_inert_allocation_on_post_start_database_errors` |
| `test_final_state_requires_prior_launch` | `test_store_rejects_lifecycle_bypasses_and_recovery_without_proof` |
| `test_write_failure_at_commit_rolls_back_all_three_writes` | `test_consumption_commit_error_rolls_back_authority_attempt_and_event` |
| `test_scope_digest_actor_expiry_and_pre_intent_revocation` | `test_invalid_approvals_and_changed_baseline_never_enter_adapter` and `test_approval_is_rechecked_after_preflight` |
| `test_expiry_at_write_lock_boundary` | `test_authority_clock_is_sampled_after_each_sqlite_writer_wait` |
| `test_retry_after_approval_commit_has_one_authorization` | `test_same_human_decision_retries_return_one_grant_across_restart` and `test_failed_approval_event_rolls_back_decision_and_grant` |
| `test_history_detects_damaged_manifest` | `test_vault_withholds_damaged_attempts_and_preserves_valid_history` |
| `test_observer_scope_survives_the_cleanup_proof_boundary` | `test_recovery_rejects_other_inventory_incomplete_scope_and_replayed_proof` and `test_cleanup_deadline_and_reused_evidence_keep_attempt_blocked` |

## Verification and recommendation

- All 32 focused runner tests passed with `python -E -s -B -m unittest discover -s tests -p test_runner.py -q`. The review fixture replay used `python -I -S -B <frozen-review-fixture> -v`. The F4 reproduction before the fix used the same runner command with `-k failed_state_write`.
- Backend discovery ran 143 tests outside the separately executed authority and ingress modules, with all passing. The 11 ASGI checks passed, including authenticated runner method and route denial. Six synthetic loopback ingress checks passed, with the approved-browser fixture skipped. The backend total was 160 passes and one skip. Nine prior SG-05D independent fixtures passed.
- Application Ruff and scoped test lint and formatting passed. The broad lint scan retains the existing I001 in the model-report test. Offline UV lock, Node worker syntax and parser dependency checks passed. No dependency was added.
- The SG-04R document validator passed for all 54 requirements and 68 acceptance mappings. All 15 historical cases resolve to the named revised tests. The model ledger validated with 41 records, including one remediation record. All 16 generator tests passed.
- The offline Hosted Demo build passed. The canonical, public and exported analytics were byte-identical. A scan of all 15 exported files found no concrete SG-05H session or execution IDs or protected runner markers. The Hosted Demo was not deployed.
- No guest, QEMU process or untrusted repository workload ran. Request independent re-review of the revised component and its regression crosswalk before controlled component PR review. Keep real dispatch disabled pending the designated D03, D08, D09 and D11 evidence.

Evidence updates are this report, `PLANS.md`, `EVIDENCE_INDEX.md`, the ledger, generated model report, canonical JSON metrics and public analytics. The provisioning ADR records the v3 contract. [Independent review](../review/SG-05H.md) · [Preserved fixture](../review/sg05h_sqlite.py) · [Provisioning ADR](../../docs/adr/SG-05H-runner-provisioning.md)
