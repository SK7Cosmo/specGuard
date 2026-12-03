# Codex development model usage report

This report summarizes **Codex development model usage only**. It does not describe SpecGuard runtime LLM usage.
Execution counts are record counts; they do not represent token usage, monetary cost, or computational consumption.

`MODEL_METRICS.json` uses schema `specguard-model-metrics` version 2. The same sanitized JSON is emitted to `frontend/public/analytics/model-metrics.json` for static frontend builds.

## Recorded activity

| Measure | Count |
|---|---:|
| Recorded executions | 72 |
| Distinct tasks | 44 |
| Records with session ID | 55 |
| Distinct known platform sessions | 20 |
| Records missing session ID | 17 |
| Retrospective records | 2 |

Session-ID-bearing records and missing-session records partition the ledger rows; distinct platform sessions deduplicate repeated session IDs.

Lifecycle progression status is unavailable from execution counts and is not inferred.

## Lifecycle phases

| Phase | ID | Recorded executions | Progression status |
|---|---|---:|---|
| Understand | P01 | 3 | unavailable |
| Plan | P02 | 8 | unavailable |
| Design | P03 | 8 | unavailable |
| Build | P04 | 53 | unavailable |
| Test | P05 | 0 | unavailable |
| Debug & Improve | P06 | 0 | unavailable |
| Deploy | P07 | 0 | unavailable |
| Automate | P08 | 0 | unavailable |

## Model distribution

| Value | Count |
|---|---:|
| Astra | 1 |
| GPT-6 Luna | 13 |
| GPT-6.1 Sol | 1 |
| GPT-6.2 Astra | 10 |
| GPT-6.2 Sol | 45 |
| unavailable | 2 |

## Reasoning effort distribution

| Value | Count |
|---|---:|
| High | 51 |
| Medium | 18 |
| unavailable | 3 |

## Activity type distribution

| Value | Count |
|---|---:|
| architecture | 9 |
| automation | 1 |
| feasibility | 1 |
| implementation | 13 |
| initialization | 1 |
| metadata_maintenance | 3 |
| planning | 1 |
| remediation | 16 |
| research | 1 |
| review | 25 |
| specification | 1 |

## Execution mode distribution

| Value | Count |
|---|---:|
| agent | 1 |
| default | 61 |
| plan | 4 |
| unavailable | 6 |

## Completion status distribution

| Value | Count |
|---|---:|
| blocked | 1 |
| complete | 62 |
| partial | 9 |

## Phase by model

| Phase | Astra | GPT-6 Luna | GPT-6.1 Sol | GPT-6.2 Astra | GPT-6.2 Sol | unavailable |
|---|---:|---:|---:|---:|---:|---:|
| understand | 0 | 3 | 0 | 0 | 0 | 0 |
| plan | 0 | 2 | 0 | 0 | 5 | 1 |
| design | 0 | 5 | 0 | 0 | 3 | 0 |
| build | 1 | 3 | 1 | 10 | 37 | 1 |
| test | 0 | 0 | 0 | 0 | 0 | 0 |
| debug_improve | 0 | 0 | 0 | 0 | 0 | 0 |
| deploy | 0 | 0 | 0 | 0 | 0 | 0 |
| automate | 0 | 0 | 0 | 0 | 0 | 0 |

## Phase by reasoning effort

| Phase | High | Medium | unavailable |
|---|---:|---:|---:|
| understand | 1 | 2 | 0 |
| plan | 6 | 1 | 1 |
| design | 8 | 0 | 0 |
| build | 36 | 15 | 2 |
| test | 0 | 0 | 0 |
| debug_improve | 0 | 0 | 0 |
| deploy | 0 | 0 | 0 |
| automate | 0 | 0 | 0 |

## Escalations

Known escalation values: 64; escalated: 42; unavailable: 8.

## Resource measurements

| Measure | Available | Missing | Total |
|---|---:|---:|---:|
| duration_seconds | 0 | 72 | N/A |
| input_tokens | 0 | 72 | N/A |
| output_tokens | 0 | 72 | N/A |
| resource_usage | 0 | 72 | N/A |

## Timeline records

Chronological, privacy-limited task records are available in `MODEL_METRICS.json`; execution/session IDs, sensitive request content and raw notes are excluded.
