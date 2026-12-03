# Phase 04 | BUILD | SG-05I-G6 | Isolated Runner Integration and Containment

## Entry verification

- The developer manually synchronized `main` and created `feat/sg-05i-g6-runner-integration`. The feature branch began clean at `59b0be152a4a55e78f14ec461379d695f3fd525d`. `HEAD`, local `main`, `origin/main`, and the live `refs/heads/main` reported by `git ls-remote` matched. First-parent main identifies PR #11 at that commit. Its second parent is G5's `0eaacc6ec72c6fa909f843bdc905665e2843ac50`, also confirmed by the ancestry check. Git's first network lookup failed inside the standard sandbox. The permitted read-only retry verified the ref. [Merged PR #11](https://github.com/SK7Cosmo/SpecGuard/pull/11)
- G5's component review closed the startup, diagnostic and request-bearing authorization findings at component scope. Controlled real HTTPS remains pending separate approval of the pinned Windows Proactor sender and harness, two synthetic receivers, fixture CA, enforced egress, exact-wire oracle, independent observer and restricted evidence handling. Real TLS and receiver observations remain outstanding. Live Groq requires a separate decision. D01/D04/D08/D10/D11 remain open on that track and HTTPS is independent of the disabled runner integration. [G5 closure](../review/SG-05I-G5C3.md) · [HTTPS protocol](../../docs/design/SG-05I-G5-https-verification.md)
- The standard sandbox returned `Wsl/E_ACCESSDENIED`. A scoped read-only capability check found Ubuntu on WSL2, QEMU 10.2.1 (`1:10.2.1+ds-1ubuntu3.3`), a readable and writable KVM character device for that identity, and cgroup v2 (`cgroup2fs`). The historical bounded QMP probe found KVM present and active in paused prelaunch, with an unavailable requested SVM CPUID feature. An earlier probe exited 124. Neither current capability inventory nor historical paused QMP establishes guest boot, effective delegation or containment. [SG-05H probe](SG-05H.md#qemu-and-kvm-capability) · [Provisioning contract](../../docs/adr/SG-05H-runner-provisioning.md)

The prospective gate policy allows inert runner development. The G6 scope proceeds at the protected disabled product boundary and inert controller verification. D01–D12 remain **OPEN**. D03, D08, D09 and D11 directly govern runner activation. D04 applies to displaying untrusted runner output and D12 to integrated acceptance. [Mandatory conditions](../../docs/adr/SG-03D-m3-mandatory-conditions.md) · [Batch D contract](../../docs/design/SG-05I-G1-gate-closure.md#d-disposable-runner-and-recovery) · [Protected scope](../../docs/design/SG-05I-G3-recommended-scope.md)

## Controlled implementation

- The existing protected Local Engineering view projects allowlisted runner availability, open gates and the resolved baseline and pinned commit. An unstaged audit returns no baseline or commit. A pending wording edit leaves the active selection in place. Approving it yields a new baseline even on the same Git commit. Historical views retain their exact selected identity. The projection uses the existing verified graph and session boundary. It adds no persistence schema or new route and leaves runner-history and evidence admission on their existing paths. [Local audit projection](../../specguard/local_audit.py)
- Capabilities shows native disabled approval, execution, cancellation and recovery controls only with a matching protected runner projection. A capability page reload exposed an existing session-discovery problem: leaving Overview unmounted its session component before discovery completed. Session discovery now stays mounted for deep links while the terminal-code input renders only on Overview. Local shell, controlled workspace and Hosted Demo can show their generic unavailable message without protected runner data. [Workspace](../../frontend/components/Workspace.jsx) · [Session UI](../../frontend/components/LocalSession.jsx)
- Requests to runner mutation paths still end at the existing allowlist before body receipt or store access. Unknown runner names on the existing apply operation are rejected without recording a retry key or changing the audit or a prior imported report. The inert SG-05H controller refuses an old approval for a changed specification on the same pinned commit and accepts a fresh exact approval once with an in-process fake. The real QEMU adapter remains a preflight component that refuses allocation, start, and collection. [Authority boundary](../../specguard/app.py) · [QEMU adapter](../../specguard/runner_qemu.py) · [Controller regression](../../tests/test_runner.py)

## Requirement traceability

| Original criterion | G6 controlled observation | Remaining original proof |
| --- | --- | --- |
| SG-R016-AC01 | Protected response exposes only runner availability and selection. The preserved Vault tests verify scoped history, tamper withholding and unchanged verdicts. | Real result origin, exact argv, environment, timestamps, exit status, sanitized output and an integrity-verified artifact. |
| SG-R031-AC01 | The protected runner projection requires a valid loopback session and disappears on revocation. Active deep links restore the authorized read. Runner mutations are denied even with a valid session. | Designated independent D08 product review, including session and revision authority at real intent and launch. |
| SG-R033-AC01 | Changed specification bytes on the same Git commit change the baseline and manifest. Old approval fails before the adapter. A fresh grant reaches the inert fake once. | A real launch with atomic single use and final session/baseline authority. |
| SG-R034-AC01 | Preserved preflight denials cover unavailable and mismatched environments. The real adapter refuses launch. | Disposable, non-root guest, effective network and host credential isolation, no writable source mount, verified teardown and setup-failure observations. |
| SG-R034-AC02 | Preserved crash, migration and recovery-control checks retain the durable block and require verified inert cleanup and fresh approval. Protected recovery remains unavailable. | Authoritative process, storage and socket inventory, actual uncertain teardown, durable Linux restart block and independent recovery. |
| SG-R035-AC01 | Preserved fake-adapter controls check incomplete timeout/limit outcomes and output bounds. | Independently measured wall time, CPU quota, memory, process, scratch and output limits on the approved platform. |
| SG-R035-AC02 | Preserved timeout/cancellation and cleanup-proof tests require incomplete or cleanup-blocked outcomes. | Observe real workload descendants disappear under the configured teardown deadline, or record a lasting block with earlier evidence intact. |
| SG-R036-AC01 | Rejected runner requests retain the previous imported report, view, export and exact SQLite retry rows. The controller retains its existing recovery and rollback regressions. | Actual runner interruption and retry against durable product evidence without duplication. |

All rows remain pending for original product acceptance. MVP-03 requires the real disposable-runner observations above. [Original cases](../../docs/TEST_PLAN.md) · [P0 gap matrix](../../docs/design/SG-05I-G1-p0-gap-matrix.md) · [Prior independent runner closure](../review/SG-05H-closure.md)

## Findings and developer decisions

| Type | Open item | Minimum action |
| --- | --- | --- |
| Environment and approval | Existing WSL2 is a feasibility candidate. An authorized production host, reviewed image and fixtures, operator and independent observer are still required. | Name and authorize the Linux/KVM host and dedicated identity. Supply the frozen Debian guest's signed provenance, exact digest and byte count. Approve pinned benign workloads, enforceable host egress and resource policy, and the proof operator and observer. |
| Pending implementation | Real isolated adapter, guest transfer/result validation, host-observed limits and independent teardown are still missing. | Implement the approved disposable VM adapter after those inputs are confirmed. Bind the image check to attachment and prove hard limits, process and storage isolation, deadlines, quarantine and recovery. |
| Pending integration | The disabled projection supplies a verified selection. There is no served session-to-launch authority check or admissible runner artifact publication. | Bind the current authenticated principal and authoritative revision at durable intent and launch. Admit only inspected, integrity-verified, provenance-bound runner evidence after verified cleanup. Review D03, D08, D09 and D11 before any activation decision. |
| Independent verification | Component checks use synthetic stimuli and an inert fake. They cannot validate real guest containment or close a gate. G5's HTTPS wire evidence is also outstanding. | Have the designated reviewer reproduce G6 component checks and separately authorize the platform proof and G5 wire protocol. |

## Verification

The two new ASGI tests initially reported the missing runner projection and passed the existing disabled-route oracle. The new Chrome test initially failed on a direct Capabilities reload. After the session-discovery correction it passed at a 390-pixel viewport, with disabled controls, no runner requests, no external requests and an authorized view refresh after reload.

| Check | Observation |
| --- | --- |
| Full regression `python -E -s -B -m unittest discover -s tests -q` | 232 passed with zero skips, including Local Engineering, controlled and Hosted Demo Chrome 158.0.8127.37 checks. Both `SPECGUARD_TEST_BROWSER` and `SPECGUARD_WORKSPACE_BROWSER` targeted the installed Chrome executable. |
| `python -E -s -B -m unittest discover -s tests -p test_runner.py -q` | 41 passed, including an independently specified same-commit changed-spec approval case. |
| Preserved SG-05H drivers | `sg05h_rereview.py` 10 passed and `sg05h_round2.py -k UpgradeAndEvidence` 5 passed via unittest discovery. Prior drivers and controller/store code retain their baseline bytes. |
| Preserved G5 drivers | `python -s -B codex-evidence/review/sg05i_g5c2_checks.py -q` passed 6 methods. `sg05i_g5c3_checks.py -q` passed 1 method. These are synthetic controls. |
| Frontend and dependency checks | Five frontend checks, strict TypeScript checking of shared browser client modules, all three Next.js static exports, offline UV lock and npm dependency checks, Node parser syntax and scoped Ruff passed. |
| Final packaging | Rebuilt all three static profiles using the final ledger. All exported metrics matched canonical and public bytes with SHA-256 `2dafcff4f62e7567c38e20a4b332bd102b8cead0e486b9b0be582a2d63536b5b`. A scan of 15 Hosted Demo files found zero protected endpoint, private execution and session ID, QEMU binary name or provider-key markers, and zero Python or database files. |
| Gate and catalog checks | `python -E -s -B experiments/sg04r/validate_documents.py` passed for 54 requirements, 68 criteria and trace rows, five MVP scenarios and 12 open gates. The normative catalog, PRD, verification policy, test plan and mandatory register retain their baseline bytes. |
| Model and proof integrity | The report generator accepted 69 ledger records. All 16 report-generator tests passed. Scratch regeneration reproduced the report and both metrics copies byte-for-byte. The eight G6 criteria, local evidence links and seven code/test fingerprints were checked. |

Local Engineering uses the existing single-host private SQLite and pinned Git inputs. The verification fixtures use disposable temporary Git and SQLite data, in-process test doubles, and loopback Chrome with external requests denied. The sandbox needed scoped Windows IPC and loopback permission. Hosted Demo is a static export and has no runner service. No Vercel runtime or hosted deployment was exercised. There is no new runtime dependency or change to process or filesystem prerequisites for the served profile.

## Readiness

| Decision | Verdict |
| --- | --- |
| Controlled component PR | Candidate for developer and independent component review, scoped to the disabled boundary. Publication requires a developer decision. |
| Real runner activation | **BLOCKED.** Approved environment, implementation, independent proof and explicit activation authorization are outstanding. |
| Product acceptance | **NOT READY.** The product is partial and original runner acceptance remains pending. |

## Codex tracking

Execution `SG-05I-G6-20261202-01`, session `01a23717-b5df-7223-8be2-d6524fbe50ac`, 2026-12-02 Asia/Calcutta. Classification `P04 / build / implementation / default / contemporaneous`. The developer confirmed GPT-6.2 Sol / High for reasoning across protected authority, revision identity, containment and evidence. Duration, token counts and cost were unavailable. The developer synchronized and created the branch before entry. The G6 session made no Git ref or index mutation, deployment, guest execution or provider request. G7 and SG-05J remain unstarted.

Evidence changes include this BUILD record, `PLANS.md`, the P0 gap matrix, evidence index, lifecycle registry, model ledger, generated report and both metrics copies.

### Code and test fingerprints

| Candidate file | SHA-256 after CRLF-to-LF normalization |
| --- | --- |
| `specguard/local_audit.py` | `e000d63c13f678e1bc1855f3d2a61407ea2da68417b88a9e03bc6e4a70f40a48` |
| `frontend/components/LocalSession.jsx` | `5e99c641aaa837151c3b22bd909562f695551f269e00f3636a26d7f98db6269a` |
| `frontend/components/Workspace.jsx` | `49cbfc556e720d804c45b2cccde4123a5370aa26df0b9c2847072976635a4a53` |
| `frontend/pages/index.jsx` | `14fb4332dd725cb6013d2dfa39d7554680d27af09138b83e28d4cb4d5c87d21a` |
| `tests/test_local_workflow.py` | `72d9f07603d266e155ef8a120867113e60ac67e1118f62a4a9baded7730e153a` |
| `tests/test_local_workflow_browser.py` | `c049456f09d949b10e76d6079265e35fa2378cfaa37c013f998c6a17d1342702` |
| `tests/test_runner.py` | `672e315d4467571a2b827dee4da510ff9397da9b18e646658a8b68192c396fbc` |
