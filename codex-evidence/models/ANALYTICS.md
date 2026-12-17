# Codex Development Analytics

The dashboard is available at `/development-analytics.html` in each frontend profile. It loads the generated same-origin JSON asset, validates the schema and renders charts and explorer filters in the browser. Local Engineering serves only the two explicitly named dashboard files through the existing loopback boundary. Controlled and Hosted Demo use static exports.

## Data flow

`MODEL_USAGE.csv` records development executions. `LIFECYCLE_REGISTRY.yaml` supplies canonical phase names and task-to-phase mappings. Run the existing generator from the repository root after a ledger change.

```powershell
.\.venv\Scripts\python.exe -B -m scripts.generate_model_report
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_generate_model_report.py -v
npm.cmd test --prefix frontend
npm.cmd run build:hosted --prefix frontend
```

The generator writes `MODEL_REPORT.md`, `MODEL_METRICS.json` and a byte-identical JSON copy at `frontend/public/analytics/model-metrics.json`. The workflow checks all three tracked outputs byte for byte. The three generated paths use LF via Git attributes. The dashboard preserves schema version 2 and projects filtered counts from the sanitized timeline. The raw ledger stays outside frontend assets.

## Reading the charts

- Executions are ledger rows. Distinct tasks deduplicate task IDs, and known platform sessions deduplicate recorded session IDs. Session IDs are absent from the public timeline, so session totals describe the whole ledger.
- Model families group explicitly identifiable Sol, Astra and Luna labels. The recorded-label view preserves normalized verified aliases and generic labels separately. Unknown families are shown as unavailable.
- The whole-ledger comparison can apply phase and model or effort filters. Filters also update activity, historical outcomes, the timeline and explorer. Dates are inclusive. The cumulative series restarts at the beginning of the visible range. Deterministic same-day display order comes from the generator's sequence.
- Phase descriptions refer to repository checkpoints recorded in the [implementation checkpoint](../implement/SG-SUB-06.md). Milestone progression is unavailable from the ledger. A zero execution count can appear alongside activity in later phases.
- Metadata coverage counts availability. Missing measurements remain unavailable. Monetary cost and Groq-hosted runtime model inference are outside the development analytics.

Hosted Demo uses no backend. A local static export exercises the routes and assets for SG-SUB-06. Live Vercel verification belongs to SG-SUB-07.
