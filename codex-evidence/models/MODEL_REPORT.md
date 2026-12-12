# Codex development model usage report

This report summarizes **Codex development model usage only**. It does not describe SpecGuard runtime LLM usage.
Execution counts are record counts; they do not represent token usage, monetary cost, or computational consumption.

`MODEL_METRICS.json` uses schema `specguard-model-metrics` version 2. The same sanitized JSON is emitted to `frontend/public/analytics/model-metrics.json` for static frontend builds.

## Recorded activity

| Measure | Count |
|---|---:|
| Recorded executions | 121 |
| Distinct tasks | 92 |
| Records with session ID | 104 |
| Distinct known platform sessions | 57 |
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
| Build | P04 | 81 | unavailable |
| Test | P05 | 2 | unavailable |
| Debug & Improve | P06 | 19 | unavailable |
| Deploy | P07 | 0 | unavailable |
| Automate | P08 | 0 | unavailable |

## Model distribution

| Value | Count |
|---|---:|
| Astra | 1 |
| GPT-6 Luna | 13 |
| GPT-6.1 Sol | 1 |
| GPT-6.2 Astra | 13 |
| GPT-6.2 Sol | 58 |
| gpt-6.2-sol | 27 |
| Sol | 6 |
| unavailable | 2 |

## Reasoning effort distribution

| Value | Count |
|---|---:|
| High | 79 |
| high | 13 |
| Medium | 23 |
| medium | 1 |
| unavailable | 3 |
| xhigh | 2 |

## Activity type distribution

| Value | Count |
|---|---:|
| architecture | 10 |
| automation | 1 |
| documentation | 2 |
| feasibility | 3 |
| implementation | 16 |
| initialization | 1 |
| metadata_maintenance | 3 |
| planning | 1 |
| remediation | 27 |
| research | 1 |
| review | 47 |
| specification | 5 |
| testing | 4 |

## Execution mode distribution

| Value | Count |
|---|---:|
| agent | 1 |
| default | 110 |
| plan | 4 |
| unavailable | 6 |

## Completion status distribution

| Value | Count |
|---|---:|
| blocked | 2 |
| complete | 102 |
| partial | 17 |

## Phase by model

| Phase | Astra | GPT-6 Luna | GPT-6.1 Sol | GPT-6.2 Astra | GPT-6.2 Sol | gpt-6.2-sol | Sol | unavailable |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| understand | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| plan | 0 | 2 | 0 | 0 | 5 | 0 | 0 | 1 |
| design | 0 | 5 | 0 | 0 | 3 | 0 | 0 | 0 |
| build | 1 | 3 | 1 | 13 | 48 | 9 | 5 | 1 |
| test | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 |
| debug_improve | 0 | 0 | 0 | 0 | 0 | 18 | 1 | 0 |
| deploy | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| automate | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Phase by reasoning effort

| Phase | High | high | medium | Medium | unavailable | xhigh |
|---|---:|---:|---:|---:|---:|---:|
| understand | 1 | 0 | 0 | 2 | 0 | 0 |
| plan | 6 | 0 | 0 | 1 | 1 | 0 |
| design | 8 | 0 | 0 | 0 | 0 | 0 |
| build | 51 | 9 | 0 | 19 | 2 | 0 |
| test | 2 | 0 | 0 | 0 | 0 | 0 |
| debug_improve | 11 | 4 | 1 | 1 | 0 | 2 |
| deploy | 0 | 0 | 0 | 0 | 0 | 0 |
| automate | 0 | 0 | 0 | 0 | 0 | 0 |

## Escalations

Known escalation values: 113; escalated: 70; unavailable: 8.

## Resource measurements

| Measure | Available | Missing | Total |
|---|---:|---:|---:|
| duration_seconds | 0 | 121 | N/A |
| input_tokens | 0 | 121 | N/A |
| output_tokens | 0 | 121 | N/A |
| resource_usage | 0 | 121 | N/A |

## Timeline records

Chronological, privacy-limited task records are available in `MODEL_METRICS.json`; execution/session IDs, sensitive request content and raw notes are excluded.
