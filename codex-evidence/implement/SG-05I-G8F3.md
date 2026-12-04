# Phase 04 | BUILD | SG-05I-G8F3 | Raw-Pinned Evidence Checkout Portability

**G8C2-01 is submitted for independent closure. G8R-01, G8R-02, G8R-03 and G8C-01 retain their component dispositions. D01–D12 remain OPEN. Capability activation remains withheld, SG-05J entry is not ready and formal acceptance is pending.**

## Entry and root cause

Remained on `feat/sg-05i-g8-offline-product` at `00442ddd86206d3aaf0c397144e14922c7a037f2`, with local main and origin/main at the same commit. The project index was empty. Examined the trusted verifier, G8F contract and the preserved G8C2 report and reproduction. The system Git config enables `core.autocrlf=true`. Repository and local Git attributes supplied no rule for the pinned paths. Git reported `text`, `eol`, `filter` and `working-tree-encoding` as unspecified. [Independent review](../review/SG-05I-G8C2.md) · [Historical reproduction](../review/sg05i_g8c2_checks.py)

In `build/g8f3`, before the attribute edit, `python -I -B codex-evidence/review/sg05i_g8c2_checks.py CheckoutRepro -v` reproduced the original failure. The contract blob matched the authentic LF input. The Windows checkout filter produced only a line-ending change, with SHA-256 `f73d48d3f8ae9df9a374bfd3dd54c679f4103dfcad3cc3c7c697ffd7eeba34b4`. The verifier refused those bytes at its raw contract check. The log is `build/g8f3/red.log`.

Task `SG-05I-G8F3`, execution `SG-05I-G8F3-20261204-01`, session `01a23c4e-b55a-78d3-ae32-ba655033e4e6`, recorded December 4, 2026 Asia/Calcutta. Registry values are `P04 / build / remediation / default / contemporaneous`. The developer confirmed Sol / Medium. Medium effort fits the scoped Git policy and deterministic verification. Exact model version, token use, cost and whole-session duration were unavailable.

## Raw-pin inventory and attribute policy

| Artifact | Exact reviewed SHA-256 | Role |
|---|---|---|
| `codex-evidence/implement/SG-05I-G8F-handoff-contract.json` | `45ecaa3c7100c9c89b8955baf4ecbf8b6cea9290c0aaae0a077ad15108141b7e` | Contract bytes checked before parsing |
| `codex-evidence/review/SG-05I-G8R.md` | `55fe2a0fa0d6f93e98f34889cc80a6ba91bf4a663344923473b842b3404e9ab7` | Review report in `independent_review_bytes_sha256` |
| `codex-evidence/review/sg05i_g8r_checks.py` | `09b5505a164549fbfa604cd6728f2fdc0bc0c4a77da103ef8a4e318912e094b6` | Review driver in `independent_review_bytes_sha256` |
| `codex-evidence/implement/sg05i_g8_verify.py` | `f78f6203af2f8a160a6949290925421ce1f55edcc432dde40de578f50a2e743e` | Verifier source identity recorded in G8C2, reviewed separately from its runtime inputs |

The root `.gitattributes` sets `text eol=lf` on these four exact paths. All four authentic files already use LF. Effective attributes are `text=set`, `eol=lf`, with no filter or working-tree encoding. Paths outside the four rules, including binary and intentionally byte-sensitive fixtures, retain their existing handling. The verifier, contract, cited evidence, fixtures and trusted digest values are unchanged. The parsed matrix anchor and existing normalized-text receipt and source checks retain their previous semantics. No global config changes or repository-wide renormalization were made.

## Git round trips

`python -I -B -m unittest discover -s tests -p test_g8f3_checkout.py -v` uses a separate synthetic repository per mode. It stages the actual handoff dependencies and commits them, then materializes a fresh detached worktree. Both add and checkout use the selected local `core.autocrlf` and conflicting `core.eol=crlf`. No project refs or index are involved.

The preserved historical `CheckoutRepro` asserts that filtered bytes differ before checking the verifier. With the fix, it stops at that assertion because the checkout bytes now equal the original. The new round trip asserts byte equality and continues through authentic verification and mutation denial. The independent driver itself was preserved.

| Scratch `core.autocrlf` | Effective attributes | Blob and fresh checkout | Verifier |
|---|---|---|---|
| `true` | All four paths `text eol=lf`. Unscoped plain-text control checked out as CRLF. | All four blobs, checkouts and original files matched byte-for-byte and reproduced the four SHA-256 values above. | Authentic and restored handoffs passed. Contradictory MVP-01 text and byte additions to each of the three raw-pinned inputs failed. |
| `false` | All four paths `text eol=lf`. | All four blobs and checkouts matched the original bytes and the four exact SHA-256 values. | Authentic and restored handoffs passed. All four mutations failed. |
| `input` | All four paths `text eol=lf`. | All four blobs and checkouts matched the original bytes and the four exact SHA-256 values. | Authentic and restored handoffs passed. All four mutations failed. |

The synthetic binary control included NUL, CRLF and a non-UTF-8 byte and retained its exact bytes during add and checkout in every mode. The plain-text control, PRD and lockfile had no explicit text or EOL attribute. The new test passed all three mode subcases in 11.502 seconds. The scratch logs are `roundtrip.log` and `historical-green.log`.

## Regression and export synchronization

The executable checks used the disposable `build/g8f3` copy, installed pinned tooling and scoped Windows IPC permission. Fixtures and browser checks used synthetic local data.

| Check | Result |
|---|---|
| `python -E -s -B -m unittest discover -s tests -v` | 260 tests passed in 153.429 seconds with zero skips, including the three-mode checkout test and protected and Hosted Demo browser checks. |
| Preserved review drivers | G8R passed 5/5. G8C passed 4/4 for `AdmissionChecks HandoffChecks` and 2/2 for `ReceiptChecks` using fresh receipts. All 24 historical checks passed across G4A, G4C, G5C2, G5C3 and G6C. These replays used `python -E -s -B codex-evidence/review/sg05i_<review>_checks.py -v` with the named G8C classes. |
| `python -I -B codex-evidence/review/sg05i_g8c2_checks.py Closure -v` | 4/4 passed, including individual observation mutations on all 58 rows, coordinated substitutions and reviewed updates. The separate historical `CheckoutRepro` has the behavior documented above. |
| Frontend tests, strict client type checking and static builds | Five frontend tests passed. TypeScript strict checking passed for `workflow.mjs`, `local-client.mjs` and `controlled-client.mjs` with ES2022, NodeNext and DOM libraries. `npm.cmd run build`, `build:controlled` and `build:hosted` all passed. |
| `python -I -B codex-evidence/implement/sg05i_g8_verify.py --exports` | All three exports contained 15 files and nine resolved index resources. Hosted Demo had zero matches for 150 protected markers and, in a separate scan, 41 fresh receipt identifiers and digests. Installed exports match fresh builds by file digest. The two tracked metrics and three exported copies share SHA-256 `08d5649d70d1bd4bce5817da8d1c4f4831c1f75163e9348a6082ecd3775fb015`. |
| `python -I -B codex-evidence/implement/sg05i_g7_check_manifest.py` and `python -I -B experiments/sg04r/validate_documents.py` | Passed. 54 requirements and 68 criterion mappings, 53 P0 cases and five scenario IDs, 12 open gates and 346 local links. The document validator read historical blobs from the project Git directory using `git show`. |
| `python -E -s -B -m scripts.generate_model_report` and report-generator tests | Validated 80 ledger records. All 16 generator tests passed. |

All independent review files matched their entry copies byte-for-byte. The branch, HEAD and empty index were checked again. The authentic handoff retains 35 observed and five partial offline criteria and three rehearsals.

## Independent closure requirements

Compare the four exact rules and hashes against the independent G8C2 record and the trusted contract. Replay the historical fixture on the pre-fix attributes, then run the affirmative scratch add, commit and checkout checks under all three settings. Confirm byte equality and the authentic handoff's 35 observed and five partial criteria and three rehearsals. Check rejection of the original and coordinated mutations and genuinely changed raw bytes. Record the closure disposition independently.

## Changed files

- Added `.gitattributes`, `tests/test_g8f3_checkout.py` and this record.
- Updated `PLANS.md`, `codex-evidence/EVIDENCE_INDEX.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml` and `codex-evidence/models/MODEL_USAGE.csv`.
- Regenerated `codex-evidence/models/MODEL_REPORT.md`, `codex-evidence/models/MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json`. Refreshed ignored `frontend/out`, `frontend/out-controlled` and `frontend/out-hosted`.
