# Phase 04 | BUILD | SG-05H | Isolated Runner Backend

**Authorized disabled component scope — COMPLETE. Real repository execution — BLOCKED.** The owner authorized the controlled continuation after the entry stop below. Current implementation and verification follow the historical entry record.

## Entry decision

- On 2026-11-30 (Asia/Calcutta), task SG-05H used record `SG-05H-20261130-01` and observed Codex session `01a22a68-7c17-7b00-9c91-e4857f3266a9`. The registry maps the task to P04 / build. This entry check is classified as feasibility, default, contemporaneous. The developer supplied GPT-6.2 Sol / High for reasoning about virtualization, approval ordering and crash recovery. Session duration, token use, cost and resource measurements are unavailable.
- The clean local checkout started at `db233d51004a4319367fc8e77f77a3a7e8d8a77e` on `feat/sg-05g-groq-transport`. A temporary no-checkout Git clone confirmed GitHub `main` at `9d75cb4d0ed68a7b4cbf1a3e03f22c1b8dcbc6bc`, the PR #7 merge. The local commit is an ancestor of the merge, and both commits have tree `fdac94c7f7924bf44f31d9ab1eed4ffb8a4a2507`. The remote feature branch was absent from the live head listing. The original SG-05G implementation and Groq follow-up are integrated. The temporary clone was removed. [Merged PR #7](https://github.com/SK7Cosmo/SpecGuard/pull/7)
- The roadmap requires SG-05A local authority and durable records and an approved host, backend, image and operator. SG-05A has synthetic local-session and database metadata evidence. The migration has no audit or attempt tables. SG-05C has an inert, pinned Git snapshot interface and SG-05F has controlled Vault reopen and retry evidence. The durable launch-intent, cleanup block, recovery and product reopen dependency remains outstanding. [Roadmap](../../docs/design/SG-04R-implementation-roadmap.md) · [SG-05A](SG-05A.md) · [SG-05C](SG-05C.md) · [SG-05F](SG-05F.md)
- SG-04R prefers per-attempt QEMU/KVM on Linux and proposes resource limits. The supplied WSL2 environment is a feasibility candidate. No owner-approved runner profile, digest-pinned guest image, designated operator, or approved provisioning and recovery procedure was identified. The mandatory entry stop applies before implementation. The gate register permits inert controller work under an approved design, and the current request explicitly requires the entry decision before starting SG-05H. [Implementation decisions](../../docs/adr/SG-04R-implementation-decisions.md) · [Gate register](../../docs/adr/SG-03D-m3-mandatory-conditions.md)

## Requirements and pending acceptance checks

| Criterion | Pending checks |
| --- | --- |
| SG-R033-AC01 | Use unit and controlled integration checks for missing, expired, revoked and replayed approval, post-approval manifest or revision changes, shell metacharacters and invalid arguments, and races for the same approval. Observe single-use dispatch with the approved synthetic fixture. |
| SG-R034-AC01 | Use unit and controlled integration checks for missing QEMU/KVM, inaccessible KVM, reported fallback, missing or corrupted image, digest mismatch, path traversal and symlinks, startup failure and early VM exit. In an authorized VM, independently observe fresh per-attempt isolation, non-root execution, host mount and credential sentinels, blocked network, and teardown after success and setup failures. Check concurrency, resource collisions and cross-attempt isolation. |
| SG-R034-AC02 | Inject allocation and teardown failures, interrupt execution and restart the service. Verify the persistent execution block, independent cleanup, fresh approval requirement and preservation of prior evidence. |
| SG-R035-AC01 | Use controlled boundary tests for bounds and malformed results. Measure actual wall time, CPU, memory, process count, scratch disk and output enforcement with independent per-limit fixtures. Verify incomplete results on overruns. |
| SG-R035-AC02 | Check timeout and cancellation state transitions with controlled doubles. Observe forced process-tree termination and verified teardown of benign descendants in an authorized VM. Check the persistent block when cleanup is uncertain. |
| SG-R036-AC01 | Interrupt and restart the approved audit workflow. Verify durable reopen, safe reason and audit history, Vault integrity, and fresh execution authorization without duplicate earlier evidence. |
| SG-R016-AC01 (shared Vault integration) | Validate bounded and malformed guest results at the adapter boundary. For an authorized synthetic run, inspect baseline, exact invocation, environment identity, timestamps, exit status, outcome and sanitized artifact references. Validate result provenance independently of guest output. |

All six primary runner criteria and the shared runner provenance case remain pending. The existing loopback regression confirms denial of runner approval and run requests even with valid local session proof. [Requirements](../../docs/REQUIREMENTS.yaml) · [Acceptance test plan](../../docs/TEST_PLAN.md) · [Architecture traceability](../../docs/architecture/SG-04A-architecture-traceability.csv)

## QEMU and KVM capability

The command sandbox denied WSL access with `Wsl/E_ACCESSDENIED`. An allowed bounded check identified Ubuntu as WSL2. QEMU reported 10.2.1 (Ubuntu package `1:10.2.1+ds-1ubuntu3.3`). A QMP query returned `{"enabled":true,"present":true}` for KVM and `{"status":"prelaunch","running":false}` for guest status. QMP quit returned success and the command exited 0. QEMU reported that the requested CPUID SVM feature was unavailable. The KVM-only process used an empty application environment, an explicit system path, no attached image or storage, no network device, no QEMU user configuration and no guest execution. [QEMU invocation](https://www.qemu.org/docs/master/system/invocation.html) · [QMP reference](https://www.qemu.org/docs/master/interop/qemu-qmp-ref.html)

The probe is reproducible from PowerShell as the intended WSL user.

```powershell
@(
  '{"execute":"qmp_capabilities","id":"caps"}'
  '{"execute":"query-kvm","id":"kvm"}'
  '{"execute":"query-status","id":"status"}'
  '{"execute":"quit","id":"quit"}'
) | wsl.exe --distribution Ubuntu --cd / --exec /usr/bin/timeout --kill-after=2s 12s /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/qemu-system-x86_64 -no-user-config -nodefaults -machine q35,accel=kvm -smp 1 -m 128 -S -display none -monitor none -serial none -nic none -qmp stdio
$LASTEXITCODE
```

Require the KVM response with both flags true, guest status prelaunch and stopped, and exit 0. The earlier developer-reported exit 124 establishes only a timeout. This session verified effective acceleration in a paused process. Guest boot, image integrity, guest isolation, limits, teardown after workload execution, and restart recovery remain unverified.

## Gates and environment profiles

| Condition | Status and outstanding proof |
| --- | --- |
| D03 | OPEN. Atomic attempt consumption, replay protection, crash ordering and fresh approval after recovery. |
| D08 | OPEN. Independent local authority review and authorization of the actual runner request path. |
| D09 | OPEN. Owner-approved runner profile and independent platform, isolation, limit, termination, cleanup and recovery observations. |
| D11 | OPEN. Reviewed durable attempts, evidence history, integrity, atomicity and restart reconciliation. |

Local Engineering has a KVM feasibility observation and disabled runner routes. Hosted Demo has no runner, and Vercel runtime compatibility for this capability was not tested. No runtime dependency, filesystem contract, process-state contract or provider dispatch policy changed. [Vercel register](../../docs/adr/SG-05A-vercel-readiness.md)

## Verification

Python commands used `.venv/Scripts/python.exe -E -s -B` from the repository root. The source under test matches the verified merge tree.

| Category | Checks and observed result |
| --- | --- |
| Backend baseline | 128 discovered across three runs, 127 passed and one approved-browser skip. The default sandbox stalled in the Windows async authority suite. A `unittest` discovery run excluding `test_local_authority` and `test_local_ingress` passed 111 tests in the sandbox. Those two synthetic modules ran separately with permission for Windows async and ephemeral loopback using `-m unittest discover -s tests -p <module>.py -v`. Authority passed 10 tests, and ingress passed six tests with one browser skip. Ingress confirmed authenticated runner-route denial. |
| Prior independent fixtures | `-m unittest discover -s codex-evidence/review -p sg05d_cases.py -q` passed all nine fixtures. |
| New runner tests | No unit, mocked integration, guest boot, or workload acceptance tests ran for SG-05H. The paused QMP probe is capability evidence. |
| Static analysis and dependency checks | Ruff passed for `specguard`. Ruff lint and format passed for the five SG-05G source and test files. The wider `specguard tests scripts` lint found the existing I001 import-order issue in `tests/test_generate_model_report.py`. `uv --no-cache lock --check --offline`, Node worker syntax and offline npm parser-tree checks passed. The initial cached UV attempt could not write the sandbox cache. |
| Documentation and mappings | `experiments/sg04r/validate_documents.py` passed for all 54 requirements, 68 criteria and original case mappings, five MVP scenarios and 12 OPEN mandatory conditions. `git diff --check` passed. |
| Model evidence | `-m scripts.generate_model_report` validated the ledger. `-m unittest discover -s tests -p test_generate_model_report.py -q` passed all 16 tests. |
| Hosted Demo static export | Offline `npm.cmd run build --prefix frontend` passed with telemetry disabled. The canonical, public and exported analytics matched byte-for-byte. The 15 exported files contained neither the concrete session ID nor the execution ID. |

## Resumption

The developer should approve and identify the intended Linux host and QEMU profile, supply the reviewed guest image identity and expected digest, designate the operator, and confirm provisioning, recovery and resource policy. Establish the approved durable-record dependency or explicitly authorize its scoped development with the disabled controller. Separately authorize the pinned benign guest fixture and nominate an independent observer before proof runs. Independent review should cover host process and mount inventories, network and credential sentinels, enforcement, immutable snapshot and image identity, launch races and crash recovery, and Vault provenance.

At the developer's request, the checkout moved to the local `feat/sg-05h-isolated-runner` branch, based on verified GitHub `main` at `9d75cb4d0ed68a7b4cbf1a3e03f22c1b8dcbc6bc`. The worktree contains the uncommitted session report, `PLANS.md`, evidence index, ledger, generated report and metrics, and generated public analytics. The branch has no upstream and no commit, push, merge, PR, or deployment was performed in this session. Work for SG-05I did not start.

## Owner-authorized controlled continuation

On 2026-11-30 (Asia/Calcutta), the owner authorized the disabled controller, durable records and simulated verification. They supplied session-principal attribution and approved QEMU 10.2.1 / KVM and the proposed resource targets for controlled development. Task execution `SG-05H-20261130-02` started at `9d75cb4d0ed68a7b4cbf1a3e03f22c1b8dcbc6bc` on `feat/sg-05h-isolated-runner`, with the earlier evidence updates in the worktree. Observed Codex session `01a22a68-7c17-7b00-9c91-e4857f3266a9` continued the developer-confirmed GPT-6.2 Sol / High assignment for isolation and transactional crash reasoning. Classification is P04 / build, implementation, default, contemporaneous. Duration, token use, resource usage and cost are unavailable.

### Controlled implementation

- The runner schema is an explicit, transactional SQLite v2 migration of the existing foundation database. Normal opens require an existing recognized schema, WAL, `synchronous=FULL` and foreign keys. Approval, attempt and event writes share a transaction when they depend on each other. A unique approval reference and a partial unique index protect against replay and a second active attempt even across connections. The case for local durability assumes the owner keeps the database, SQLite sidecars and runner lease file together in a trusted single-host directory on a filesystem with working locks and durable writes. Restoration of stale backups, power-loss durability, Linux filesystem behavior and live operations remain outside the tested guarantees.
- The controller requires a trusted current staged baseline and a session-scoped principal attribution ID that is distinct from the session proof. The immutable manifest commits to audit, baseline, snapshot, full revision, argv, working directory, image digest, QEMU profile and version, empty host environment and mounts, network-off policy and numeric limits. An approval expires at or before the existing eight-hour absolute-session maximum. The controlled API uses a trusted UTC clock. Consumption is atomic. Revocation and expiration are rechecked in the durable transition to launch intent. Recovery invalidates outstanding approvals. No runner endpoint or production session-to-controller wiring is registered.
- The process lease extends over the intent transaction, the simulated external side effect, and cleanup verification. A consumed attempt interrupted before intent closes incomplete and retains consumption. An interrupted post-intent attempt holds the one-attempt slot and reconciles to a persistent cleanup block. A failed state write after allocation leaves the durable intent intact. A fresh controller must take the lease, then use attempt-specific process and allocation absence proof before recovery. Failed proof and integrity mismatches preserve the block.
- The default QEMU adapter inventories reviewed observations and verifies an explicitly supplied image identity. It refuses dispatch even on a matching image and verified inventory. Capture metadata contains no raw output or exception diagnostics. A read-only, baseline-checked Evidence Vault method exposes attributable runner audit history without admitting results as verdict evidence or changing its existing export. [Provisioning and verification](../../docs/adr/SG-05H-runner-provisioning.md)

### Acceptance evidence for the continuation

| Criterion | Passing controlled observations | Pending or blocked production evidence |
| --- | --- | --- |
| SG-R033-AC01 | Immutable manifest, exact baseline and approved argv, one attempt per approval, wrong principal, expiry and revocation including during preflight, concurrent denial, and changed manifest denial. | Independent D03 replay and authorization proof with the real dispatch boundary. |
| SG-R034-AC01 | Candidate inventory and image refusals, no production launch, startup failure, authenticated route denial, and randomized identities in isolated synthetic attempts. | Approved Linux image, safe snapshot transfer, pinned guest boot, host process/mount/network/credential oracles, and cross-attempt containment. |
| SG-R034-AC02 | Crash before and after intent, process exit after running, persistent cleanup block, post-allocation SQLite write fault, mismatched or uncertain proof, fresh approval after recovery, and preserved prior history. | Independent host process and allocation inventory, actual verified teardown and restart recovery. |
| SG-R035-AC01 | Bounded output metadata and rejection of malformed, oversized or synthetic limit outcomes. | Effective guest and host limit configuration, independent per-resource overruns and telemetry. |
| SG-R035-AC02 | Simulated timeout, cancellation, early exit, and unverified cleanup stay incomplete or blocked. | Actual deadline enforcement, forced termination and process-tree absence proof. |
| SG-R036-AC01 | Atomic rollback, reopening durable attempt history, tamper refusal, idempotent reconciliation and preserved Vault results. | Independent D11 durability and integrated reopen, history and export evidence. |
| SG-R016-AC01 | Validated exit type and bounded output metadata, baseline-scoped audit history and unchanged criterion verdicts. | Real attempt provenance, artifact byte inspection and durable publication of sanitized artifact references. |

The unit and simulated integration suite includes a real Python fixture-process exit with an inert adapter. That test proves a controller-process failure and reopen on the Windows development filesystem. No VM or guest was started for the continuation. The prior paused QEMU probe is capability evidence only. D03, D08, D09 and D11 remain OPEN.

### Continuation verification

| Check | Observed result |
| --- | --- |
| Focused runner | `.venv/Scripts/python.exe -E -s -B -m unittest discover -s tests -p test_runner.py -q` passed all 20. Test-first runs caught the missing component and approval freshness gap. The wider suite exposed a Windows path/descriptor timestamp representation difference. A new targeted reproduction passed after comparing like-for-like metadata, and a separate check verified 400 freshly written synthetic images. |
| In-process authority | `-m unittest discover -s tests -p test_local_authority.py -v` passed all 11. This includes authenticated denial of runner approval, run and recovery requests. The fixture used ASGI transport and started no live HTTP listener. |
| Other backend fixtures | `unittest` discovery excluding the separately executed authority module and the live-ingress module passed 131 tests. Across the two runs, 142 passed and seven live-ingress/browser cases were omitted because live network and browser execution were outside this verification. `-m unittest discover -s codex-evidence/review -p sg05d_cases.py -q` passed all nine prior fixtures. |
| Static and dependency checks | New and changed Python code and application Ruff checks passed. Broad lint still reports the pre-existing I001 in `tests/test_generate_model_report.py`. Offline UV lock, parser dependency and worker syntax checks passed. |
| Documentation and ledger | `experiments/sg04r/validate_documents.py` passed with 54 requirements and 68 original case mappings. `-m scripts.generate_model_report` validated the ledger and produced the model report and both analytics copies. All 16 report-generator tests passed. |
| Hosted Demo | Offline `npm.cmd run build --prefix frontend` passed. All 15 export files passed the privacy check for concrete session and execution IDs and runner-route markers. The generated, public and exported analytics were byte-identical. |

No runtime dependency, outbound network, external provider, telemetry client, privileged installation, host configuration or guest workload was introduced. The application retains normal deterministic and manual behavior. Hosted Demo has no runner and Vercel runtime compatibility for execution was not tested. No changes were committed, pushed, deployed or submitted for review. The next action is separate authorization of reviewed image provisioning and independent guest and host verification against the documented procedure.
