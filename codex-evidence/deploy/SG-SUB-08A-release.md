# Phase 07 | DEPLOY | SG-SUB-08A | Final Owner Approval and Release

**Published and verified.** [SpecGuard 0.1.0 for Windows](https://github.com/SK7Cosmo/specGuard/releases/tag/v0.1.0) went public at `2026-12-17T16:42:44Z`. GitHub release ID `486694264`. The public Git tag `v0.1.0` resolves to `020595845de1eedf382e44678ba479716a1fe119`. [Publication receipt](SG-SUB-08A-release/receipt.json)

The owner confirmed rights to redistribute the application and packaging, original artwork, Order export fixture, and Loan API bundle and specification. The owner acknowledged the bundled third-party notices, accepted the submission-specific same-host limitation, approved SG-SUB-08A.P1.R1 and authorized this exact ZIP. A separate clean Windows machine, VM or user environment was not tested. [Final packaging review](SG-SUB-08A.P1.R1.md) · [Same-host qualification](SG-SUB-08A.R1.md)

## Preflight and public checks

- Rechecked the approved ZIP and checksum sidecar, including all 454 manifest entries and the allowed delta against the baseline. GitHub reported no matching `v0.1.0` ref before draft creation and again immediately before publication.
- Created a draft at the full approved commit. Verified the title, source, release body and the hosted digests for both assets. Published the verified draft after the final tag and draft integrity checks.
- The public release page returned HTTP 200. The GitHub API release body matched the prepared public notes after normalizing newlines. Anonymous HTTPS downloads of both assets matched the approved local files byte for byte. No cookies or authorization headers were used for the public verification.

| Public asset | Bytes | SHA-256 |
| --- | ---: | --- |
| [Windows ZIP](https://github.com/SK7Cosmo/specGuard/releases/download/v0.1.0/SpecGuard-0.1.0-windows-x64.zip) | 5,376,973 | `26c74265c543d4f5add3182cc04b9ef40cace85bcc3aecddf9f253c55d228d3a` |
| [Checksum sidecar](https://github.com/SK7Cosmo/specGuard/releases/download/v0.1.0/SpecGuard-0.1.0-windows-x64.zip.sha256) | 98 | `dc8749a4f3ee1af361f797536ad31ce1073a1ce1abe55fa3dc56d77e839708c6` |

The maintainer rebuild now writes into `release-output` under a new isolated staging directory. The corrected notes contain the exact prerequisites, build provenance, sample pins and accepted portability limitation. The approved ZIP and sidecar were unchanged. [Maintainer notes](../../release/windows/RELEASE-NOTES.md)

## Execution tracking

Execution `SG-SUB-08A-20261217-03`, Desktop session `01a284a2-e526-7d41-91e6-430d399f1b64`, P07 `deploy`, activity `deployment`, execution mode `unavailable`, record origin `contemporaneous`. Starting commit `020595845de1eedf382e44678ba479716a1fe119`. Desktop reported `gpt-6.2-sol` at `medium` for the bounded release and digest verification. Duration and usage measurements are unavailable. Scoped escalation permitted GitHub publication and public verification. Owner intervention included the rights confirmation, conditional-review acceptance and exact publication authorization.

The public receipt, draft verification, preflight tag result and signed-out verification driver were produced in `build/sg-sub-08a-final-release`. The receipt above retains public release and asset identifiers and verified bytes. Vercel was not deployed and SG-SUB-09 was not started.

## Canonical model tracking

The owner authorized folding all deferred submission records into the canonical ledger after public verification. Reconciled the standalone SG-SUB-07 closure and SG-SUB-08 walkthrough packets and the cumulative SG-SUB-08A packaging, review, blocked publication, notice remediation, final review and publication projections under `build/`. Compared their rows against the canonical ledger by `execution_id` and checked session and outcome context against the stage evidence. All overlaps agreed. Preserved the first 164 canonical records byte for byte and added eight unique executions. [Consolidation receipt](SG-SUB-08A-release/consolidation.json)

| Execution | Phase | Outcome | Evidence |
| --- | --- | --- | --- |
| `SG-SUB-07-20261217-03` | Deploy | Complete | [Hosted production closure](SG-SUB-07-production-closure.md) |
| `SG-SUB-08-20261217-01` | Test | Complete | [Protected walkthrough](../test/SG-SUB-08.md) |
| `SG-SUB-08A-20261217-01` | Deploy | Partial | [Windows packaging and qualification](SG-SUB-08A.md) |
| `SG-SUB-08A.R1-20261217-01` | Deploy | Partial | [Independent release review](SG-SUB-08A.R1.md) |
| `SG-SUB-08A-20261217-02` | Deploy | Blocked | [Redistribution review](SG-SUB-08A-publication.md) |
| `SG-SUB-08A.P1-20261217-01` | Deploy | Partial | [Notice remediation](SG-SUB-08A.P1.md) |
| `SG-SUB-08A.P1.R1-20261217-01` | Deploy | Partial | [Final independent review](SG-SUB-08A.P1.R1.md) |
| `SG-SUB-08A-20261217-03` | Deploy | Complete | [Publication receipt](SG-SUB-08A-release/receipt.json) |

All eight added rows have session IDs and reasoning effort. Two retain the contemporaneously confirmed `Sol` label without asserting an exact execution-time model version. Desktop reports the current model for those threads but does not expose a per-execution model field for the reviewed historical turns. Execution mode, duration, token totals and resource measurements remain unavailable for all eight.

Updated the canonical registry and ledger, regenerated the Markdown report and both metrics files with `python -B -m scripts.generate_model_report`, and updated the hand-maintained strategy for consolidating records after a release snapshot is frozen. The generator does not emit the strategy file. All 17 model-report tests passed. Verified 172 unique records across all eight phases, with 142 complete, 26 partial and four blocked. The canonical and frontend metrics match at SHA-256 `83b2b7b5e948b7d284a0bc7708930d79df249995ae897df2cc2a8893af5c4264`. The published ZIP still embeds its approved 164-record snapshot.
