# Phase 04 | BUILD | SG-05I-G8F2 | Authoritative Observation Integrity

**G8C-01 and the outstanding G8R-02 obligation are ready for independent closure review. D01–D12 remain OPEN. Capability activation is withheld, SG-05J entry is NOT READY and formal acceptance is pending.**

## Entry

The existing `feat/sg-05i-g8-offline-product` branch, HEAD and main merge base were at `00442ddd86206d3aaf0c397144e14922c7a037f2` and the index was empty. Reviewed the G8R, G8F and G8C records and the preserved reproduction. All existing product work, the case matrix, the G8F contract and all independent reports and drivers were preserved. Status here applies to the unstaged candidate. [G8R](../review/SG-05I-G8R.md) · [G8F](SG-05I-G8F.md) · [G8C](../review/SG-05I-G8C.md)

Task `SG-05I-G8F2`, execution `SG-05I-G8F2-20261204-01`, platform session `01a23c4e-b55a-78d3-ae32-ba655033e4e6`. Registry values are `P04 / build / remediation / default / contemporaneous`. On December 4, 2026 in Asia/Calcutta the developer confirmed Sol / Medium. Medium effort fits the focused evidence verification and regression work. Exact model version, resource use, tokens and whole-session duration were unavailable.

## Root cause and design

The matrix publishes its authoritative BUILD disposition in `build_observation`, cited evidence in `replay` and actual outcome or remaining obligation in `actual_or_remaining`. G8F checked the disposition and evidence but only required the last field to be nonempty. A reader could therefore see a contradictory outcome in a verified handoff.

The verifier now pins the exact canonical rows from the G8C-reviewed matrix, including observation text, for all 58 IDs. The current matrix and G8C scratch copy both produced SHA-256 `13c63b1718104349f173cb500193264667a0626771cbdc3b740738553d98f7aa` over ordered rows serialized as compact JSON with sorted keys and ASCII escaping. Exact columns are required. CSV quoting and record terminators may vary while parsed values and row order must agree. The exact result statement remains authoritative. Optional explanation belongs in separately attributed reports and cannot change the matrix verdict. Verification uses exact equality and needs no language inference.

The verifier separately anchors the exact G8F contract bytes to SHA-256 `45ecaa3c7100c9c89b8955baf4ecbf8b6cea9290c0aaae0a077ad15108141b7e`. This is the independently recorded contract identity from G8C, and keeps the expected scenario outcomes, dispositions and digest-bound receipts outside the control of candidate data. The preserved contract includes a historical pin for the old verifier. The current verifier validates the other pins and is itself the trust root for the reviewed digests. A reviewer must validate this code and its embedded reference values. For a legitimate update, independently review the revised result against its cited evidence, update the contract where references or receipts change, and adopt the reviewed digests in the verifier. A test simulates authorized adoption of equivalent wording and confirms that the supporting receipt is still required. No result or gate changed in this task. [Verifier](sg05i_g8_verify.py) · [Matrix](SG-05I-G8-case-results.csv)

## Before and after

- The unchanged G8C method `HandoffChecks.test_scenario_actual_claim_matches_reviewed_outcome` failed on the old verifier in `build/g8f2`. The contradictory MVP-01 text was accepted and output still showed 35 observed, five partial and three rehearsals. The same method passes against the amended verifier because the changed matrix is refused.
- Seven text-only mutations changed all three offline scenarios, an observed and a promoted criterion, a partial criterion and an externally blocked scenario. Each failed the reviewed matrix comparison while its disposition and evidence references stayed intact.
- A coordinated edit to an observation, a receipt and its digest in the candidate contract failed the independently pinned contract check. The authentic handoff passed, and simulated reviewed wording still failed if its evidence receipt was removed.
- The existing G8F negative tests and both original G8R mutations continue to exercise disposition, reference, receipt and scenario expectation integrity. All original 53 P0 IDs and five scenario IDs remain in the matrix. The 35 observed, five partial and three offline rehearsal dispositions are preserved.

## Verification

Ran executable checks in the disposable `build/g8f2` copy with the pinned dependencies and scoped Windows IPC approval. Tests used synthetic inputs, inert runner controls and mocked or socket-free transport. All independent review files match the entry copy byte-for-byte. The starting commit, branch and empty index were verified again.

| Check | Result |
|---|---|
| `python -E -s -B -m unittest discover -s tests -v` | 259 tests passed in 235.349 seconds with zero skips, including the protected and Hosted Demo Chrome checks and the original handoff integrity suite. |
| `python -I -B -m unittest discover -s tests -p test_g8f2_observations.py -v` | Three tests passed. They covered seven text-only mutations, coordinated receipt and contract alteration, and reviewed rewording with and without its supporting receipt. |
| Preserved independent drivers | G4A 11/11, G4C 3/3, G5C2 6/6, G5C3 1/1 and G6C 3/3 passed using `python -E -s -B codex-evidence/review/sg05i_<review>_checks.py -v`. G8R passed 5/5. G8C passed 4/4 in `AdmissionChecks HandoffChecks` and 2/2 in `ReceiptChecks` using fresh receipts from this run. |
| `python -I -B codex-evidence/implement/sg05i_g7_check_manifest.py` and `python -I -B experiments/sg04r/validate_documents.py` | Verified 54 requirements, 68 criterion/plan pairs, 53 P0 cases, five scenarios, 12 open gates and 341 local document links. |
| `npm.cmd test` and `tsc --noEmit --allowJs --checkJs --strict` | Five frontend tests passed. Strict checking passed for `workflow.mjs`, `local-client.mjs` and `controlled-client.mjs` with ES2022, NodeNext and DOM libraries. |
| `npm.cmd run build`, `npm.cmd run build:controlled`, `npm.cmd run build:hosted` | All three offline builds succeeded. Each had 15 files and nine resolved index resources. |
| `python -I -B codex-evidence/implement/sg05i_g8_verify.py --exports` | Zero matches for 148 protected markers and, in a separate scan, 41 fresh receipt identifiers and digests in Hosted Demo. Installed exports match the disposable builds by full file digest. The tracked metrics and all three export assets have SHA-256 `0ab98fe94283978ddaaa937404d8ee7c063bf0ad39b6d580ae03a195c2dd975a`. Live Vercel behavior is unverified. |
| `python -E -s -B -m scripts.generate_model_report` and focused tests | Validated 78 ledger records. All 16 generator tests passed. |

## Independent closure

Confirm the verifier's two anchors against the reviewed G8C matrix and contract independently. Run the preserved G8C red reproduction against the old verifier and rerun it and the preserved G8R mutations against the candidate. Replay the adjacent tests and verify that edited candidate data cannot change the trusted references. Confirm the authentic 35/5/3 handoff and the requirement for corresponding evidence after separately reviewed updates. G8R-01 and G8R-03 retain their prior component closure.

## Changed files

- `codex-evidence/implement/sg05i_g8_verify.py` and new `tests/test_g8f2_observations.py`.
- This record, `PLANS.md`, `codex-evidence/EVIDENCE_INDEX.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml` and `codex-evidence/models/MODEL_USAGE.csv`.
- Regenerated `codex-evidence/models/MODEL_REPORT.md`, `codex-evidence/models/MODEL_METRICS.json`, `frontend/public/analytics/model-metrics.json` and the three ignored frontend export directories.
