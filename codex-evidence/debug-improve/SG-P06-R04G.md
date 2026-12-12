# Phase 06 | DEBUG & IMPROVE | SG-P06-R04G | Runner Admission Rule Correction

**Ready for focused independent review.** R04G.1 proposes a single current role-binding predicate through durable admission. The shared-session rule awaits explicit owner and designated reviewer decisions bound to the frozen digest.

## Frozen revision and execution record

| Field | Value |
| --- | --- |
| Successor | [R04G.1](../../docs/adr/SG-P06-R04G-runner-contract.md), exact UTF-8 LF without BOM. SHA-256 `8b6b0b32f3ada1d4e047c36c3a431e3000e2955432e8f26898b1d734ea522c5e`. |
| Predecessor | [R04E.1](../../docs/adr/SG-P06-R04E-runner-contract.md), SHA-256 `b77304d4e132efadd292dd6b64cdd4881023cd0241117ea6b773d9f1548c981e`. |
| Git | `codex/sg-p06-r04a-runner-contract` at entry commit `ec93a2ed82d3057af36f34eb1b5e0b80ec62969f`. R04A–R04F working-tree artifacts were present at entry. The R04G freeze has working-tree provenance. |
| Lifecycle | `P06` / `debug_improve` / `remediation` / `default` / `contemporaneous`. Task `SG-P06-R04G`, execution `SG-P06-R04G-20261212-01`, desktop session `01a26902-e3f1-7ed2-ba78-82e07811223c`. |
| Model | Desktop metadata reported `gpt-6.2-sol` / `high`. High effort fits the narrow but security-sensitive authorization, durable ordering and replay review. Duration, token and resource measurements were unavailable. This records Codex development usage. |

## Correction and affected clauses

R04F-01 is reproduced with Alice as approver and operator, one live protected session owned by Alice, matching live operator UID mapping and separate current authorizations for both roles under an explicit exact-scope designation. Hold the remaining admission preconditions true. R04E.1 allows START under D-RUN-04 and yields opposite admission answers depending on whether D-RUN-05 counts two valid role bindings or literally requires two session IDs. [Independent finding](SG-P06-R04F.md#r04f-01--shared-session-admission-predicate)

The proposed rule validates both recorded role bindings independently in the effective authority order at grant issuance, the intervening gates, START and actual durable admission. Each binding must resolve its own role, principal, live session, policy and domain. The operator must still match the UID mapping and map epoch. A reserved lease must match its original grant, attempt and current custody epoch. Distinct principals use distinct sessions. One principal can use one session or separate sessions only with a still-current exact-scope dual-role designation and both role authorizations. Sharing a session still requires separately authenticated actions where D-RUN-04 requires them. Pair opening uses operator-only checks. [Current role-binding predicate](../../docs/adr/SG-P06-R04G-runner-contract.md#canonical-records-and-identity)

| Affected section | Change |
| --- | --- |
| Scope and normative incorporation | Pin R04E.1 as the predecessor and carry forward the R04C.1 incorporation and approval requirements. |
| D-RUN-04 identity, grant and START | Define the predicate, apply it to confirmation/issuance, consume, paused creation, unpause, START intent/acceptance and durable admission. Keep the launch and use horizons and guarded single-use transitions. |
| D-RUN-05 publication and replay | Apply the predicate through the actual durable transition. An earlier successful check cannot carry authority past a wait. A valid existing seal establishes authorization at its original admission. Exact replay verifies the full immutable graph under current protected-read authority for that original scope. |
| D-RUN-07 qualification | Bind future packets to R04G.1. Q04 covers valid and denied role/session arrangements and Q09 joins these controls through admission and protected replay. |

The approved SG-05A session policy, SG-05H disabled boundary, G6C route denials and SG-04R activation and independent-observation rules contain no conflicting two-session requirement for these proposed proof roles. The dual-role designation covers the proof approver and operator only. Independent H/G/S/T custody and owner and reviewer approvals retain their separate authority. [SG-05A](../../docs/adr/SG-05A-local-foundation.md) · [SG-05H](../../docs/adr/SG-05H-runner-provisioning.md) · [G6C](../review/SG-05I-G6C.md) · [SG-04R policy](../../docs/adr/SG-03D-m3-mandatory-conditions.md#sg-04r-prospective-progression-and-activation-policy)

## Focused expected outcomes

The [inert checker](sg_p06_r04g_checks.py) compares contract clauses, exact historical bytes and fixed authorization, order and replay vectors. The outcomes below describe contract expectations with other prerequisites satisfied.

| Case | Required outcome |
| --- | --- |
| 1. Distinct actors with correct separate sessions | Issue grant, permit one guarded START and allow one authorized durable admission. |
| 2. Explicitly designated dual-role actor with correct shared session | Independently validate both roles. The same grant, START and admission outcome applies. Explicitly designated same-principal use of two correctly owned sessions also qualifies. |
| 3. Unauthorized shared session | Missing designation, distinct principals with one session ID, wrong owner or crossed actor/session bindings deny grant issuance and any later protected action using those bindings. |
| 4. Approver or operator binding expires or is revoked | After an otherwise valid START, effective loss of either binding before admission denies. The other role's validity supplies no authority for the lost role. |
| 5. Shared session expires or is revoked | Both bindings fail their session check. Deny admission. A required separate session failing also denies. |
| 6. Dual-role designation removed after START | Deny at durable admission. An effective pre-admission loss remains disqualifying for that attempt even if designation is restored. |
| 7. Stale mapping or lease epoch | Deny at the applicable boundary, including admission after an otherwise valid START. |
| 8. Authority loss during admission wait | A check at 98 before expiry at 100 grants no authority at the actual durable transition at 100 or 101. An unsequenced competing invalidation withholds eligibility. Losing orders yield zero newly eligible rows, seals, links and exports. |
| 9. Valid durable admission before authority loss | Preserve exactly one immutable record, seal and link set under the original scope and baseline. Apply current read authorization and baseline relevance to subsequent access and use. |
| 10. Lost reply after verified commit | Exact protected read returns the original verified record and links, including after original proof authority expires or is revoked. The lookup adds zero admission or export projections. Withhold while the commit is unresolved. A known rollback follows the existing exact, still-live retry rule. |
| 11. Unauthorized or inexact replay | Deny before disclosure when protected-read authority is missing, expired, revoked or out of scope. Deny changed pins/digest, invalid seal and incomplete graph. Preserve existing evidence. |

D-RUN-01–03 and D-RUN-06 match the predecessor text exactly, including source validation, graceful drain, occurrence-anchored terminal accounting, final counters and sealed producer/recovery order. D-RUN-04's schema, START clock and single-use invariant are preserved. D-RUN-05 keeps the same admission point, exact candidate/receipt/seal rules, atomic row/link publication, withholding, retry and uniqueness rules, bounded inspection and separate JUnit policy. D-RUN-07 retains the other Q rows and all physical scope and observer requirements. These comparisons preserve prior contract-level dispositions recorded in R04F. The independent review will assess the composition of the revised F05/F06 clauses. [R04F dispositions](SG-P06-R04F.md#dispositions)

## Approval package and independent handoff

**Decision subject:** R04G.1, SHA-256 `8b6b0b32f3ada1d4e047c36c3a431e3000e2955432e8f26898b1d734ea522c5e`. Owner and designated reviewer dispositions are pending for this digest. Approve or deny the specific fixture-only authorities below after a favorable independent review. Record reviewer designation, revision and digest, decision ID, exact scope and action, named authority/date/reference, disposition and conditions, and all applicable profile, fixture, oracle and other attachment digests. Explicitly carry forward unaffected decisions to this digest. [Prior decision basis](SG-P06-R04E.md#d-run-0107-decision-matrix) · [R04F held package](SG-P06-R04F.md#fixture-approval-package-held-for-revision)

| Decision | Fixture-only disposition to record |
| --- | --- |
| D-RUN-01 | Synthetic role/lease separation, exclusive lease, scoped inventory and unknown/stale denial. |
| D-RUN-02 | Synthetic signed media pins, retained read-only identity, independent overlay/scratch identities, virtual size and charge. |
| D-RUN-03 | Test-local v2 framing, synthetic exact tree/blob/READY, confinement, writer shutdown and drain. |
| D-RUN-04 | Synthetic Pair/Grant/Lease and current independent role bindings, including explicit exact-scope dual-role designation, single use, timing and no resend. Obtain explicit owner and designated platform and security reviewer dispositions on the shared-session rule. |
| D-RUN-05 | Synthetic receipt trust and bounded inspection, fake-clock ordered admission with D-RUN-04's predicate, isolated test-owned atomic storage and exact authorized read-only replay. |
| D-RUN-06 | Fake-clock deadlines and counters, producer fencing and sealed absence, durable block and guarded recovery model. |

The owner must designate the independent platform and security reviewers and approve the exact fixture-only scope. The platform reviewer assesses containment, media/source/finality, event provenance, ordering, limits and recovery. The security reviewer assesses actor binding and designation, confinement, receipt trust, inspection, admission and replay. The fixture acceptance obligations in the R04F package remain due with the revised Q04/Q09 expectations. A future increment is limited to the test-local codec, synthetic source and receipts, fake-clock authority and lifecycle, and isolated test-owned storage. Product routes/stores, native adapters, guest code, native identities/sockets, host and image operations, live repositories, dispatch, observed evidence and verdict effects remain outside that approval scope.

D-RUN-07 remains a separate approval. Select and pin the supported host/build/media, authority/clock/store and recovery mechanisms, tools, collectors, privileges, and independent H/G/S/T observers. Obtain the designated platform and security dispositions and exact N/I/W/R/P authorizations as applicable. The owner and designated security reviewer must decide permitted benign activity under SG-04R. Physical results, runtime qualification and activation approvals remain outstanding. [Qualification plan](../../docs/adr/SG-P06-R04G-runner-contract.md#d-run-07--physical-qualification-observation-plan)

Recommend **SG-P06-R04H** as an independent review of the pinned R04G.1 bytes, R04F-01 vectors and the affected authority, admission, replay and Q04/Q09 invariants. Review whether earlier closures carry forward. Hold fixture implementation at that boundary.

## Verification and changed files

- In a disposable artifact copy, `python -I -B codex-evidence/debug-improve/sg_p06_r04g_checks.py .` reproduced the ambiguity and passed eight role/session arrangements, 44 authority loss/order vectors and eight replay vectors. It verified 12 historical byte identities, the frozen successor, the preserved clauses, all 11 qualification rows and 12 OPEN gates. Checker SHA-256 is `e15de74bc83558bf4a7383e1eaccd46eed0ac0ec031496fa58126e66d592d3fb`. [Focused checker](sg_p06_r04g_checks.py)
- In disposable copies with Python 3.12.7 and PyYAML 6.0.3, `python -E -s -B -m unittest discover -s tests -p test_generate_model_report.py` passed all 16 tests and `python -E -s -B -m scripts.generate_model_report` validated all 108 executions. The canonical and public JSON matched at SHA-256 `611c4d0a84129a0f41289b72b7fb3ea6391b5abe8177ec0dc13a89f1c28cb8ce`. `git diff --check` passed.
- The environment was a local Windows working tree with temporary-file access. Checks used inert values and file comparisons. Native durability, local runner behavior, hosted deployment and Vercel compatibility were outside this run. Local Engineering remains execution-disabled. The Hosted Demo update consists of its static analytics mirror. Runtime dependencies and gate statuses retain their previous values. No human intervention, approval, physical action, commit, push or merge took place.

Changed evidence includes this record, the [focused checker](sg_p06_r04g_checks.py), [evidence index](../EVIDENCE_INDEX.md), [lifecycle registry](../models/LIFECYCLE_REGISTRY.yaml), [model ledger](../models/MODEL_USAGE.csv), [model report](../models/MODEL_REPORT.md), [canonical metrics](../models/MODEL_METRICS.json) and [static analytics mirror](../../frontend/public/analytics/model-metrics.json). The [successor ADR](../../docs/adr/SG-P06-R04G-runner-contract.md), [ADR index](../../docs/adr/README.md), [plans](../../PLANS.md) and [LF freeze attribute](../../.gitattributes) complete the handoff.
