# Phase 04 | BUILD | SG-05H-B02F2-META | Model Metadata Normalization

The owner authorized a separate reporting commit and a controlled disabled-component PR handoff. The approved fixture remains `a56d26db3f806a5f451b2d6a7663ecba2bb2c628`. This task changes Codex development reporting and the static Hosted Demo analytics filter controls.

## Attribution and baseline

December 13, 2026, Asia/Calcutta. `P04 / build / metadata_maintenance / default / contemporaneous`. The shared checkout started at `d34217c99489d3de6606865f98b79b8385c21107` with preexisting fixture and evidence work and an empty index. Codex Desktop attributes session `01a26d5e-35d6-7923-885b-8cae7341fd87`, execution `01a26d69-50bd-7ad3-933c-cae559dd12d3` and `gpt-6.2-sol / high`. The effort fits exact evidence preservation and checks across the ledger, report, filters and candidate ancestry. Usage measurements were unavailable. This is one new execution in the existing closure session. [Lifecycle registry](../models/LIFECYCLE_REGISTRY.yaml) · [Usage ledger](../models/MODEL_USAGE.csv)

## Normalization and distributions

The opening generator trimmed labels but separated categories by case and display spelling. One shared projection now normalizes model and effort at ledger ingestion and aggregation. It trims and case-folds labels, maps verified full IDs, and emits `unavailable` for empty or unavailable values. It leaves unknown labels as recorded apart from case and surrounding whitespace. In particular, `Sol` and `Astra` each remain a separate family label, and `GPT-6.1 Sol` retains the reported version and wording with lowercase display. Source rows were preserved byte for byte. The dashboard uses distribution keys directly and filters the canonical timeline. [Generator](../../scripts/generate_model_report.py) · [Future recording instructions](../models/MODEL_STRATEGY.md)

| Opening model categories | Canonical categories for the same 127 records |
| --- | --- |
| `GPT-6.2 Sol` 58, `gpt-6.2-sol` 33 | `gpt-6.2-sol` 91 |
| `GPT-6.2 Astra` 13 | `gpt-6.2-astra` 13 |
| `GPT-6 Luna` 13 | `gpt-6-luna` 13 |
| `GPT-6.1 Sol` 1 | `gpt-6.1 sol` 1 |
| `Sol` 6, `Astra` 1, `unavailable` 2 | `sol` 6, `astra` 1, `unavailable` 2 |

| Opening effort categories | Canonical categories for the same 127 records |
| --- | --- |
| `High` 79, `high` 19 | `high` 98 |
| `Medium` 23, `medium` 1 | `medium` 24 |
| `xhigh` 2, `unavailable` 3 | `xhigh` 2, `unavailable` 3 |

The newly attributed execution adds one `gpt-6.2-sol / high` record, for 128 executions across 98 tasks and 63 known desktop sessions. There are 111 records with session IDs and 17 without. The six records carried from the workspace into the approved candidate's reporting descendant predate this task and retain their original data. [Generated report](../models/MODEL_REPORT.md) · [Canonical metrics](../models/MODEL_METRICS.json) · [Hosted metrics](../../frontend/public/analytics/model-metrics.json)

## Verification and handoff boundary

- The focused normalization regression first failed on the old generator. The updated suite passed 17 report tests, including raw-ledger preservation, casing, whitespace, verified aliases, unknown labels, repeated execution counts and idempotence. All eight frontend tests passed, including two analytics filter tests covering real generated distributions and joint filtering. The local Hosted Demo static build passed with Node 26.3.0 and Next.js 16.4.6. It used a disposable copy and existing dependencies. The managed sandbox denied a scratch dependency junction, so the build used a copied dependency directory. Runtime dependencies and deployment configuration did not change.
- Regenerated `MODEL_REPORT.md`, `MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json` with `python -m scripts.generate_model_report`. Verified equal metric bytes and reconciled distributions, phase matrices and timeline counts. Verified the historical CSV prefix, unique new execution, and 219 opening hashes for protected fixture files, frozen oracles, governing contracts and evidence receipts. The separate metadata commit has the exact approved fixture candidate as its sole parent.
- The bounded metadata change does not warrant a new fixture review. Product regression, Local Engineering and Hosted Demo browser verification, and Vercel verification remain open. Local Engineering execution and native execution stay disabled, Hosted Demo stays static and synthetic, and D01–D12 remain OPEN. Publication remains an owner decision.

Repeat the applicable checks from a disposable copy with the existing Python and Node dependencies.

```powershell
python -E -s -B -m unittest discover -s tests -p test_generate_model_report.py -v
python -E -s -B -m scripts.generate_model_report
Set-Location frontend
npm test
npm run build:hosted
```
