# Phase 06 | DEBUG & IMPROVE | SG-P06-R04A | Runner Contract Definition & Review

**Definition complete. Approval and independent review pending.** The current baseline contains approved constraints and an independently reviewed disabled controller. No complete reviewed production runner and trusted guest-agent contract was found. The owner reported that no complete contract had been confirmed and directed the pivot from R04 to contract definition before implementation. [Proposed decision record](../../docs/adr/SG-P06-R04A-runner-contract.md)

## Session and baseline

December 12, 2026, Asia/Calcutta. Task `SG-P06-R04A`, execution `SG-P06-R04A-20261212-01`, Codex session `01a26881-2eb1-7853-911b-9496c50b33ce`. Registry `P06 / debug_improve / architecture / default / contemporaneous`. Desktop metadata reports `gpt-6.2-sol` and `high` effort. That effort fits the authority, isolation and failure-recovery design. Session duration, token use and cost were unavailable.

The clean `main` and local `origin/main` agreed at `ec93a2ed82d3057af36f34eb1b5e0b80ec62969f`, the PR #23 merge. Direct `git ls-remote` failed under the restricted shell. The GitHub comparison of that SHA with remote `main` returned identical, zero ahead and zero behind. Created the requested local branch and renamed it to `codex/sg-p06-r04a-runner-contract` after the pivot. [Verified baseline](https://github.com/SK7Cosmo/SpecGuard/commit/ec93a2ed82d3057af36f34eb1b5e0b80ec62969f)

## Approval search and coverage

Searched the tracked baseline with `git grep` for runner approval, guest agent, proof-only and authoritative inventory/cleanup. Followed the decision links from the requirements, acceptance matrix, architecture, ADR index, roadmap, SG-05H closure, G6C, G11, G12 and the latest P06 handoff. Used `git log` for provenance and checked the existing adapter/controller ports. The records below cover all five G12 decision areas.

| Area | Exact record and provenance | Missing reviewed production decision |
| --- | --- | --- |
| Host and service authority | Owner approved QEMU 10.2.1/KVM and limits for disabled development in [SG-05H controlled continuation](../implement/SG-05H.md#owner-authorized-controlled-continuation) (`SG-05H-20261130-02`, merged via PR #8). [G11 designation requirements](../implement/SG-05I-G11.md#developer-decision) (PR #18) recommend a dedicated native x86-64 Linux host. | Named host and operator, service UID/groups, binary and tool identity, actual KVM access and host egress, cgroup and storage ownership. |
| Image and attachment | [SG-05H provisioning ADR](../../docs/adr/SG-05H-runner-provisioning.md#acquire-and-freeze-the-guest-image) specifies signed acquisition, raw identity checks and descriptor binding. The reviewed disabled adapter checks configured bytes and closes the descriptor. | Approved signed acquisition and base/agent artifacts, selected and reviewed descriptor-to-QEMU attachment, physical overlay and scratch quota. |
| Guest protocol and confinement | [SG-05H isolated attempt profile](../../docs/adr/SG-05H-runner-provisioning.md#isolated-attempt-profile) specifies framed local transport, immutable source and a non-root workload. [G12 production boundary](../implement/SG-05I-G12.md#production-runner-decision-boundary) records decisions still required. | Reviewed frame grammar, peer/channel trust and startup, bounds, allowlists and guest privilege, mount and cgroup policy. |
| Exact dispatch and evidence | [SG-05H controlled continuation](../implement/SG-05H.md#owner-authorized-controlled-continuation) approved simulated workflow. [G6C independent review](../review/SG-05I-G6C.md), introduced at `da7ee3d` via PR #12, covers revision-scoped availability and denied protected mutations. | Designated proof-only operator path, exact protected binding and fixture pins, retained-provenance and artifact admission contract with an independent witness. |
| Limits, teardown and recovery | [SG-05H provisioning ADR](../../docs/adr/SG-05H-runner-provisioning.md#disabled-controller-persistence) and [independent closure](../review/SG-05H-closure.md) cover the durable state, challenge and simulated inventory. [G11 verification](../verify/SG-05I-G11.md#six-runner-p0-criteria) keeps physical observations pending. | Authoritative host identity and cleanup inventory, enforcement and telemetry settings, deadline/termination and restart reconciliation mechanisms and observer. |

[G12's production boundary](../implement/SG-05I-G12.md#production-runner-decision-boundary) and the [R03 handoff](SG-P06-R03.md#critical-path-and-handoff) explicitly require these reviews. Historical merges record the bounded scope of their individual decisions. The R04A proposal consolidates the missing terms and leaves the owner and review receipts pending.

## Non-invasive host checks

Ordinary-user CIM reported Windows 11 Home Single Language build 26300, x64 and an active hypervisor. The same query reported the three processor virtualization exposure flags as false. `Get-Command qemu-system-x86_64,qemu-img` did not resolve either executable. Restricted CIM and WSL inventory were initially denied. Scoped `wsl.exe --list --verbose` found one stopped Ubuntu WSL2 distribution. These observations establish neither current service-account KVM access nor a qualified Linux execution environment. No distro was started, VM booted, image obtained or settings changed. The prior paused WSL/KVM probe remains historical feasibility evidence. [G11 host qualification](../implement/SG-05I-G11.md#host-qualification)

## Verification

Used the starting Git archive in ignored disposable scratch (`build/sg-p06-r04/replay`), with installed locked tools, synthetic fixtures and credential/proxy variables cleared from fixture processes. Archive SHA-256 `32efd9976cd0650d4e7160be81809a065e7f73170802dc847b9e8e024fe88450`. Scoped ordinary-user IPC was used for in-process ASGI tests. No real execution, guest protocol, provider dispatch or production deployment was observed.

| Check | Result |
| --- | --- |
| `python -u -E -s -B -m unittest discover -s tests -p test_runner.py -q` | **41 passed**. Covers the disabled adapter and inert lifecycle, image checks, authorization, teardown uncertainty and restart. |
| `unittest` methods `test_disabled_runner_status_follows_selected_revision_and_session`, `test_protected_runner_routes_deny_before_receive_or_store_access`, `test_runner_routes_remain_gated_with_valid_session` and module `test_evidence_vault` | **20 passed**. Three protected status/denial methods plus 17 JUnit and Vault methods. |
| `npm.cmd test --prefix frontend` and locked TypeScript with `--noEmit --allowJs --checkJs --strict --target ES2022 --module NodeNext --moduleResolution NodeNext --lib ES2022,DOM,DOM.Iterable` | **6 passed** and strict types passed for the workflow, local, controlled and GitHub client modules. |
| `uv --no-cache lock --check --offline` | Passed. No dependency update. |
| `python -m scripts.generate_model_report` and `unittest discover -s tests -p test_generate_model_report.py -q` | **102 valid ledger executions**, **16 tests passed**. |
| `experiments/sg04r/validate_documents.py` and local links in the two R04A records | **54 requirements**, **68 criteria**, **five scenarios**, **12 OPEN gates**, **503 links** and **34 extra R04A links and heading anchors** checked. The initial archive replay failed on line-ending differences in historical receipts. The rerun copied receipt bytes into scratch only after verifying their recorded hashes. |
| `node build.mjs local`, `node build.mjs hosted` and `node build.mjs controlled` from `frontend/`, then `python -E -s -B codex-evidence/implement/sg05i_g8_verify.py --exports` | All three static exports passed. The verifier confirmed 58 preserved case identities, 15 files and nine resolved index resources per export, and zero matches for 190 protected markers in Hosted Demo. All exported analytics matched the canonical bytes at SHA-256 `ce067abe59fb6726167b0cdc337ba9a425b7d6015b03a6153c194a7de996c240`. An initial incomplete dependency copy and a subsequent wrong working directory were corrected in scratch. These were local static exports. |

## Disposition and handoff

All D01–D12 remain **OPEN**. D02, D05 and D07 retain their partial R03 evidence. D03, D08, D09 and D11 still need designated runner observations and independent review, with D01/D04 applicable to output sinks and D12 to the joined proof. All six runner P0 criteria and full MVP-03 remain blocked, SG-R036-AC01 retains its prior offline evidence, and formal SG-05J entry and P0 acceptance remain pending. [G11 matrix](../verify/SG-05I-G11.md#six-runner-p0-criteria) · [R03 disposition](SG-P06-R03.md)

The next decision is to approve exact values for each of the five proposed rows and capture independent platform and security dispositions against that revision. Once recorded, resume the authorized runner increment using inert framing, validation and lifecycle fixtures before any live proof. Host/media preparation, proof execution and product activation retain separate authority. [Approval record](../../docs/adr/SG-P06-R04A-runner-contract.md#approval-record-to-complete)

Changed evidence comprises this report, `EVIDENCE_INDEX.md`, `LIFECYCLE_REGISTRY.yaml`, `MODEL_USAGE.csv`, `MODEL_REPORT.md` and `MODEL_METRICS.json`. The public analytics mirror is generated from the ledger. `PLANS.md`, the proposed ADR and its index carry the review handoff. Application code, requirements and historical gate records retain their baseline contents. No commit or push was made.
