# Phase 06 | DEBUG & IMPROVE | SG-P06-R04H | Independent Runner Admission Rule Closure Review

**READY FOR EXPLICIT FIXTURE-ONLY APPROVAL.** R04F-01 is independently closed at the contract level. The shared-session case has a determinate outcome at grant issuance, START and durable admission. No fixture-only contract blocker remains. Owner authorization and both designated reviewer dispositions are pending.

## Frozen subject and baseline

| Field | Verified value |
| --- | --- |
| Approval subject | [R04G.1](../../docs/adr/SG-P06-R04G-runner-contract.md), SHA-256 `8b6b0b32f3ada1d4e047c36c3a431e3000e2955432e8f26898b1d734ea522c5e`, exact UTF-8 LF bytes without BOM. |
| Predecessor | [R04E.1](../../docs/adr/SG-P06-R04E-runner-contract.md), SHA-256 `b77304d4e132efadd292dd6b64cdd4881023cd0241117ea6b773d9f1548c981e`. The incorporated R04C.1 bytes also match their recorded pin. |
| Git | `codex/sg-p06-r04a-runner-contract` at `ec93a2ed82d3057af36f34eb1b5e0b80ec62969f`, the local PR #23 merge and the value of both `main` and the local `origin/main` tracking ref. R04A–R04G artifacts were already present in the working tree. The freeze has working-tree provenance. |
| Custody | The successor, 13 historical pins from the R04E–R04G chain and the R04G evidence note's observed entry digest all matched at close. The historical paths are preserved. [Pin checks](sg_p06_r04h_checks.py) |
| Lifecycle | `P06 / debug_improve / review / default / contemporaneous`. Task `SG-P06-R04H`, execution `SG-P06-R04H-20261212-01`, desktop session `01a2690a-ba71-77d3-8cda-ef5cd34c4312`, December 12, 2026 in Asia/Calcutta. |
| Model | Desktop metadata reported `gpt-6.2-sol` / `high`. High effort fits the bounded review of authorization, durable event ordering and disclosure. Duration, tokens and resource use were unavailable. |

## Independent reproduction and closure

Use one principal A, one live session S owned by A, independent current approver and operator permissions, a live matching operator UID mapping and an explicit designation for the exact proof scope. Hold source, terminal, custody and evidence prerequisites true. R04E.1 D-RUN-04 permits the two role bindings to share S and allows START. Counting physical sessions under the D-RUN-05 phrase “two live protected sessions” gives one and denies admission. Counting the live bindings gives two and admits the same input. This reproduces the original inconsistency directly from the predecessor clauses. [R04F-01](SG-P06-R04F.md#r04f-01--shared-session-admission-predicate) · [R04E.1](../../docs/adr/SG-P06-R04E-runner-contract.md#d-run-04--proof-only-authority)

R04G.1 D-RUN-04 now defines one predicate and invokes it at confirmation/issuance, START intent and guarded acceptance. D-RUN-05 precondition 1 references that predicate through the actual durable transition. Both recorded principal/session bindings must resolve to their owners in the current policy and domain, and each role needs live, unrevoked authority for the exact scope. The operator must retain the recorded live UID mapping and epoch. Once reserved, the grant, attempt, lease and epoch must still match custody. Pair opening uses the operator checks. The other prerequisites and exclusive horizons at each boundary still apply. [D-RUN-04](../../docs/adr/SG-P06-R04G-runner-contract.md#canonical-records-and-identity) · [D-RUN-05](../../docs/adr/SG-P06-R04G-runner-contract.md#authoritative-order-and-publication)

## Independent expected outcomes

These are clause-derived traces with other prerequisites satisfied. For an invalid initial arrangement, the first affected boundary denies. For a loss injected after a valid START, the denial concerns new admission. A losing admission adds zero eligible records, seals, links and exports. The R04G author's vectors were outside this derivation.

| Control | Derived outcome |
| --- | --- |
| A/S1 as approver, B/S2 as operator, each correctly bound | Issue once, allow one guarded START, and admit once with the original seal and link set. |
| A/S1 in both roles with a current exact-scope designation | Same successful sequence, after both role checks and separately authenticated actions. A/S1 and A/S2 with the same current designation also qualify. |
| A/S1 in both roles without designation | Deny issuance and any later protected transition on those bindings. Holding both role permissions alone is insufficient. |
| A and B both claim S1, or assign each other's sessions | Deny. A session must resolve to its recorded owner, and distinct principals need distinct sessions. |
| Designation covers another scope, or is expired | Deny at the affected boundary. A designation valid for another baseline or proof packet supplies no authority. |
| Revoke or expire the approver permission, then repeat for the operator permission | Each loss independently denies the next guarded boundary and precludes admission after START. Keep the other permission and the session live to isolate the cause. |
| Expire or revoke the shared session | Both session checks fail. Loss of either required separate session also denies. |
| Remove a required designation after START | Deny admission. Restore it before the commit attempt as a control. Effective pre-admission loss is sticky for the attempt. |
| Change the mapped epoch, then independently change the reserved lease epoch | A stale mapping denies every affected authorization. A stale lease denies the applicable post-reservation boundary, including admission. |
| Lose authority between START intent and acceptance | Acceptance denies even after a valid intent or possible send. No resend. |
| Stage at tick 40, expire one role at 50, compare durable transition upper bounds 49, 50 and 51 | With all other predicates satisfied, 49 admits. Equality at 50 and the later transition deny. Checking before the wait or issuing COMMIT supplies no authority. An unsequenced pending invalidation withholds eligibility. |
| Sequence revocation before commit and reverse the order | Revocation first yields zero. A valid durable commit first preserves its one historical record, seal and link set. Current read authorization and baseline relevance govern further use. |
| Cross only the launch horizon after a guarded START | Admission can still succeed within the use and attempt horizons with live bindings. Crossing a live expiry or either applicable admission deadline denies. |
| Lose the reply after commit, then lose original proof authority | Reconcile the exact verified seal and graph. A currently scoped protected reader receives the original record, provenance and links, even if the original roles are revoked. |
| Unresolved commit or verified rollback | Unresolved withholds replay and further work. Verified rollback leaves zero new rows and links. Only the same exact still-live volatile stage can retry at a new authorized durable boundary. |
| Exact replay without current protected-read authority | Missing, expired, revoked or wrongly scoped read authorization denies before disclosure, even when the original execution roles remain current. |
| Changed scope or digest, bad seal, or incomplete graph | Deny disclosure or publication. Preserve prior evidence. Baseline change leaves the original authorized history under its original scope. |

For an authorized lost-reply replay, the before/after tuple **(admission, record, seal, link set, exportable history item)** is **(1, 1, 1, 1, 1) → (1, 1, 1, 1, 1)** for that attempt under the original scope, when export would otherwise be authorized. Replay returns existing data under current read authority. It adds **zero** admissions, records, seals, links and export projections.

## Preservation

- D-RUN-01–03 and D-RUN-06 are byte-identical to R04E.1. The incorporated host/media constraints, exact recursive source and blob identity before READY, graceful writer shutdown and drain, occurrence-anchored terminal deadlines, final counters and sealed producer/absence/recovery rules preserve F01–F04, F07–F08 and R04D-01–02.
- D-RUN-04 retains its schemas, single-use transitions, no-resend rule and START clock guard. D-RUN-05 retains its ordering, actual atomic publication point, validated normal outcome and absence conditions, authenticated inspection/receipt graph, uniqueness, rollback and uncertainty handling, E1 and separate JUnit policy. The revised predicate and read-only replay clauses settle the remaining F05/F06 composition issue.
- Q04 and Q09 join the two positive role/session arrangements and the affected denial, order and replay cases. The other Q rows, independent observation and authorization requirements preserve F09's plan closure. Frozen custody and separate fixture/native/physical entry preserve F10–F11. These are contract dispositions. D01–D12 remain OPEN and formal P0 acceptance remains pending. [Previous dispositions](SG-P06-R04F.md#dispositions) · [Qualification plan](../../docs/adr/SG-P06-R04G-runner-contract.md#d-run-07--physical-qualification-observation-plan)

## Owner approval package

**Approval subject is R04G.1 at SHA-256 `8b6b0b32f3ada1d4e047c36c3a431e3000e2955432e8f26898b1d734ea522c5e`.** Record an explicit disposition for each decision and specifically for the dual-role rule. Each fixture decision is new approval scope. Record explicit carry-forward for unaffected decisions against this digest. [Decision basis](SG-P06-R04E.md#d-run-0107-decision-matrix) · [Approval binding](../../docs/adr/SG-P06-R04C-runner-contract.md#scope-and-approval-binding)

| Decision | Previously approved basis | Fixture-only decision requiring approval |
| --- | --- | --- |
| D-RUN-01 | Disabled SG-05H controller and simulation, historical QEMU 10.2.1 pin. | Synthetic authority separation, single exclusive lease, exact scoped inventory and denial of unknown or stale custody. |
| D-RUN-02 | SG-05H signed acquisition and anti-substitution constraints. | Synthetic signed media pins and retained read-only identity, distinct fresh overlay/scratch identities, virtual length and physical charge checks. |
| D-RUN-03 | SG-05H bounded transfer, read-only source and non-root workload constraints. | In-process v2 codec, exact synthetic tree/blob/READY and invocation/confinement facts, writer shutdown and attested drain outcomes. |
| D-RUN-04 | SG-05A loopback/origin and 30-minute idle/8-hour absolute session policy, disabled SG-05H simulation and G6C route denials. | Synthetic Pair/Grant/Lease and current independent role bindings, explicit dual-role rule, single-use consume, exclusive cutoffs and no resend. |
| D-RUN-05 | SG-04A and verification policy, controlled disabled Vault history and separate JUnit controls. | Synthetic receipt trust and bounded inspection, fake-clock ordering with D-RUN-04's predicate at the simulated durable boundary, test-owned atomic SQLite storage and exact authorized read-only replay. |
| D-RUN-06 | SG-05H approved resource limits and disabled simulated recovery. | Fake-clock terminal and deadline checks, final counters, permanent producer fencing and resolution, sealed absence and durable block/guarded recovery model. Native limits are synthetic inputs. |

**Dual-role rule for explicit disposition.** Distinct principals use distinct protected sessions. One principal may hold both proof roles using one shared session or two owned sessions only while explicitly designated for the exact scope with both independent role permissions current, and with all session ownership, mapping, domain and applicable lease checks satisfied. Separately authenticated actions remain required. The designation grants no independent observer, owner or reviewer authority.

**Required dispositions.** The owner names the independent platform and security reviewers and records the exact fixture scope and the dual-role decision. The platform reviewer assesses the role/session rule, modeled authority/containment, media/source/finality, clock/limit provenance, ordered admission and producer/recovery semantics. The security reviewer assesses the role/session rule, confinement, receipt trust, inspection, admission ordering and replay/disclosure. Each record includes the named authority, date/reference, revision and digest, decision IDs, scope/action, disposition, conditions and applicable profile, fixture, oracle and other attachment digests.

**Acceptance.** Require independently authored positive and denial oracles for both Git formats, exact source/READY and finality, the role/session and authority-loss controls above, START uncertainty and no resend, commit ordering and expiry equality, rollback and replay, terminal timing/counters, and pending-producer/restart recovery. Use isolated test-owned SQLite to show atomic row/link visibility, rollback, uniqueness, reopen, exact replay with zero additional projections, and stable prior history. The increment is confined to an in-process v2 codec, synthetic source and receipt validation, fake-clock lifecycle and recovery, and isolated SQLite inspection, admission and replay fixtures. Native adapters, guest code, native identities/sockets, live repositories, platform/image changes, product routes/stores, dispatch, observed evidence and verdict effects are excluded.

**Deferred native and physical prerequisites.** Select a supported native x86-64 Linux/KVM host and pin the maintained QEMU/firmware, signed media/image and attachment graph, source/transport and containment, authority/clock/counter and limit mechanisms, producer/recovery and independently attestable authority at actual durable commit. Separately approve D-RUN-07 with exact Q01–Q11 packets, H/G/S/T assignments, collectors, tools, privileges, independent oracles, coverage sensitivity and receipt custody. Obtain the owner and designated security reviewer's SG-04R decisions on each proposed benign workload and obtain exact N/I/W/R/P authorizations as applicable. Native enforcement, physical observations and product activation each remain pending.

**Next session.** Propose `Phase 06 | DEBUG & IMPROVE | SG-P06-R04I | Digest-Bound Runner Fixture Approval` to record owner and reviewer dispositions. After favorable explicit dispositions, a separately authorized SG-05H fixture increment belongs in **Phase 04 BUILD**. This review stops at the approval boundary.

## Verification and files

Read-only Git checks covered branch, HEAD, local tracking refs, artifact status, LF attributes and the baseline-to-worktree name list. The independent frozen-byte and clause checks passed in a disposable artifact copy using `python -I -B codex-evidence/debug-improve/sg_p06_r04h_checks.py .`. The 17 trace outcomes are independent clause review results.

In disposable copies with Python 3.12.7 and PyYAML 6.0.3, `python -E -s -B -m unittest discover -s tests -p test_generate_model_report.py` passed all 16 tests. `python -E -s -B -m scripts.generate_model_report` validated 109 executions. The canonical and public metrics match at SHA-256 `b7ac7abc97bea81810e34cf7790a9caa46a01f31087eb9aac2477c071f5878bf`. `git diff --check` passed.

Local Engineering execution remains disabled. Hosted Demo received the generated static analytics mirror. Neither runtime profile nor Vercel was exercised. No runtime dependency change, human intervention, approval, physical probe, runner execution, commit, push or merge occurred.

Changed files are this [review](SG-P06-R04H.md), its [static verifier](sg_p06_r04h_checks.py), the [evidence index](../EVIDENCE_INDEX.md), [plans](../../PLANS.md), [model ledger](../models/MODEL_USAGE.csv), [model report](../models/MODEL_REPORT.md), [canonical metrics](../models/MODEL_METRICS.json) and [public metrics mirror](../../frontend/public/analytics/model-metrics.json). The pre-existing R04H registry mapping resolved the lifecycle phase.
