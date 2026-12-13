# Phase 04 | BUILD | SG-05H-B01A | Independent Positive and Denial Codec Oracles

**Frozen for separate independent approval.** The packet contains 27 positive and 200 denial expectations for the inert B01 v2 codec and synthetic source boundary. B01 remains blocked before its first codec change.

## Preflight and author eligibility

- SK7Cosmo/SpecGuard on branch `codex/sg-05h-b01-fixture-codec`. HEAD, local main and origin/main’s local tracking ref were `d34217c99489d3de6606865f98b79b8385c21107`, tree `288eb82d784daf4ef812e9bd186384a01c140021`. The local merge identifies PR #24. The [B01 checkpoint](SG-05H-B01.md) records the earlier live GitHub verification.
- The empty index and nine starting worktree paths matched the B01 checkpoint’s path list. The existing plans, roadmap, index, lifecycle and ledger changes corresponded to the blocked preflight, with its generated model report and matching metrics mirrors. The [original B01 checkpoint](SG-05H-B01.md) retained raw SHA-256 `7d132476d644d68e6461eb28bdde9344ce3cfc416a4fc59c7625190da2b2a5a1`. No B01 codec candidate, implementation diff or existing oracle artifact was present at entry.
- Rechecked all 18 historical SHA-256 pins against worktree bytes and starting Git blobs, strict UTF-8 LF, no BOM and LF Git attributes. The approved R04G.1 SHA-256 is `8b6b0b32f3ada1d4e047c36c3a431e3000e2955432e8f26898b1d734ea522c5e`. R04I’s final merged blob matched `13995df4e19b4951f0cc81ef60d86c2dabb44c51803a7b584f9ec0189afb863f` and the Windows checkout matched after CRLF normalization. R04J’s earlier R04I snapshot remains historical provenance. R04I approves D-RUN-01–06 and the separate dual-role rule at this contract digest. R04J and R04K are distinct favorable technical receipts for the inert increment. [R04I](../debug-improve/SG-P06-R04I.md) · [R04J](../debug-improve/SG-P06-R04J.md) · [R04K](../debug-improve/SG-P06-R04K.md)
- **Eligible as independent oracle author.** The product owner designated this session for B01A on December 12, 2026 (Asia/Calcutta). Actual Codex desktop session `01a269ac-0026-7f10-8419-84a0a57efb5b`, execution turn `01a269ac-1056-7f60-92bd-344da816c287`. Shell session and thread IDs and desktop metadata agreed. This session is distinct from R04C, R04G, R04H, R04I, R04J, R04K and B01. It contributed neither prior contract or oracle work nor a candidate. SG-04R and the B01 checkpoint require functional independence and attribution at this boundary. The product owner retains approval-binding authority. [SG-04R policy](../../docs/adr/SG-03D-m3-mandatory-conditions.md#sg-04r-prospective-progression-and-activation-policy) · [Verification policy](../../docs/VERIFICATION_POLICY.md)
- Lifecycle `P04 / build / specification / default / contemporaneous`. Desktop metadata reports `gpt-6.2-sol` at `high` effort. The effort fits byte-level framing, canonical Git membership and refusal analysis. Usage measurements were unavailable. The owner designation was the human intervention.

## Packet and verification

| Artifact | Binding |
| --- | --- |
| [Packet inventory](SG-05H-B01A/SHA256SUMS) | SHA-256 of its raw bytes is `64c5c7631f6599f82960806b060b9236e838ca4eb2c1114ac10be1087b42641f`. |
| [Oracle manifest](SG-05H-B01A/MANIFEST.json) | SHA-256 `14cb67e346474d38684a56ab6ac055c749b222326a988715c3961422320ff942`. |
| Fixtures and expectations | [Positive](SG-05H-B01A/positives.json) · [Denial](SG-05H-B01A/denials.json) · [Expected results](SG-05H-B01A/expected-results.json) · [Exact byte catalog](SG-05H-B01A/bytes.json) |
| Derivation and findings | [Contract traceability](SG-05H-B01A/traceability.csv) · [Coverage and limitations](SG-05H-B01A/REVIEW.md#coverage-and-findings) |

- `python -I -B codex-evidence/implement/SG-05H-B01A/verify_packet.py` verified the raw inventory, all 2,099 materialized byte objects, all case and expected-result digests, fragment geometry, source references and traceability links. A disposable copy with a changed byte catalog failed verification.
- A separate static byte cross-check by the author matched 17 positive transcripts and 680 frame expectations. It checked direction and sequence, fixed header fields, canonical BIND and Git object hash identities, reconstructed DATA and STREAM inventories, and the expected SOURCE_END, READY and RESULT bindings. These are checks of fixed artifacts. Candidate validation remains pending.
- In a disposable report-only copy using Python 3.12.7 and existing PyYAML 6.0.3, `python -E -s -B -m unittest discover -s tests -p test_generate_model_report.py` passed 16 tests. `python -E -s -B -m scripts.generate_model_report` validated 114 execution records. Both metrics files have SHA-256 `1b7ded469bb655ae0ca6c5d46d9688adb4df87cc5a59eaf8efb3c30a626eeff3`.
- The existing report generator can reorder case-equivalent effort labels across hash seeds. With `PYTHONHASHSEED=0`, a disposable `python -s -B -m scripts.generate_model_report` reproduced the starting B01 report from its exact starting ledger and registry. The same seed produced the B01A Markdown at SHA-256 `3f24037e13e078b7a8390ffa456e87a807179ef06bfddf4f411010ebb8520830`. The metrics remained byte-identical across those B01A generations.
- Final read-only checks confirmed preservation of all nine starting B01 paths, including replay of its generated artifacts, the 19 B01A paths, packet checkout attributes and links, an empty index diff, and twelve OPEN gates. `git diff --check` passed with the existing Windows line-ending notices for generated reports.
- Local Engineering stays execution-disabled and Hosted Demo stays static and synthetic. Both runtime profiles and Vercel were unexercised. The packet uses repository-relative paths, Python standard-library materialization, and LF checkout rules. Runtime dependencies and configuration are unchanged. Native and physical observations, D-RUN-07, B02, D01–D12, formal acceptance and production activation remain gated.

## Reviewer handoff

The packet is ready for the [separate independent disposition](SG-05H-B01A/REVIEW.md#required-separate-approval). The reviewer must explicitly disposition the numeric encodings in F01, the counter-only and synthetic probes, and the other scope limitations. Bind approval to the exact R04G.1, manifest and packet digests and to the fixture-only B01 action. Record any effective profile, build, fixture, detector or oracle pins before reliance. Author verification supplies no review disposition. B01 remains blocked until the independent approval and applicable bindings are recorded.

## Changed-file inventory

- This checkpoint and the nine files in [SG-05H-B01A](SG-05H-B01A/MANIFEST.json). The raw inventory includes the manifest and seven payload or support files. The inventory’s own digest is recorded above.
- Tracking and checkout attributes in [.gitattributes](../../.gitattributes), [PLANS.md](../../PLANS.md), the [implementation roadmap](../../docs/design/SG-04R-implementation-roadmap.md), the [evidence index](../EVIDENCE_INDEX.md), the [lifecycle registry](../models/LIFECYCLE_REGISTRY.yaml), and the [usage ledger](../models/MODEL_USAGE.csv).
- Generated [model report](../models/MODEL_REPORT.md), [canonical metrics](../models/MODEL_METRICS.json), and [static analytics mirror](../../frontend/public/analytics/model-metrics.json).

