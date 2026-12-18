# Codex development model usage report

This report summarizes **Codex development model usage only**. It does not describe SpecGuard runtime LLM usage.
Execution counts are record counts; they do not represent token usage, monetary cost, or computational consumption.

Model and effort labels use trimmed, case-insensitive values and verified model aliases. Historical ledger labels remain as recorded.

`MODEL_METRICS.json` uses schema `specguard-model-metrics` version 2. The same sanitized JSON is emitted to `frontend/public/analytics/model-metrics.json` for static frontend builds.

## Recorded activity

| Measure | Count |
|---|---:|
| Recorded executions | 176 |
| Distinct tasks | 137 |
| Records with session ID | 159 |
| Distinct known platform sessions | 94 |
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
| Build | P04 | 94 | unavailable |
| Test | P05 | 20 | unavailable |
| Debug & Improve | P06 | 26 | unavailable |
| Deploy | P07 | 14 | unavailable |
| Automate | P08 | 3 | unavailable |

## Model distribution

| Value | Count |
|---|---:|
| astra | 1 |
| gpt-6-luna | 13 |
| gpt-6.1 sol | 1 |
| gpt-6.2-astra | 13 |
| gpt-6.2-sol | 131 |
| sol | 15 |
| unavailable | 2 |

## Reasoning effort distribution

| Value | Count |
|---|---:|
| high | 101 |
| medium | 70 |
| unavailable | 3 |
| xhigh | 2 |

## Activity type distribution

| Value | Count |
|---|---:|
| architecture | 10 |
| automation | 1 |
| deployment | 5 |
| documentation | 4 |
| feasibility | 3 |
| implementation | 28 |
| initialization | 1 |
| metadata_maintenance | 4 |
| planning | 1 |
| remediation | 39 |
| research | 1 |
| review | 63 |
| specification | 5 |
| testing | 11 |

## Execution mode distribution

| Value | Count |
|---|---:|
| agent | 1 |
| default | 119 |
| plan | 4 |
| unavailable | 52 |

## Completion status distribution

| Value | Count |
|---|---:|
| blocked | 4 |
| complete | 144 |
| partial | 28 |

## Phase by model

| Phase | astra | gpt-6-luna | gpt-6.1 sol | gpt-6.2-astra | gpt-6.2-sol | sol | unavailable |
|---|---:|---:|---:|---:|---:|---:|---:|
| understand | 0 | 3 | 0 | 0 | 0 | 0 | 0 |
| plan | 0 | 2 | 0 | 0 | 5 | 0 | 1 |
| design | 0 | 5 | 0 | 0 | 3 | 0 | 0 |
| build | 1 | 3 | 1 | 13 | 70 | 5 | 1 |
| test | 0 | 0 | 0 | 0 | 16 | 4 | 0 |
| debug_improve | 0 | 0 | 0 | 0 | 25 | 1 | 0 |
| deploy | 0 | 0 | 0 | 0 | 11 | 3 | 0 |
| automate | 0 | 0 | 0 | 0 | 1 | 2 | 0 |

## Phase by reasoning effort

| Phase | high | medium | unavailable | xhigh |
|---|---:|---:|---:|---:|
| understand | 1 | 2 | 0 | 0 |
| plan | 6 | 1 | 1 | 0 |
| design | 8 | 0 | 0 | 0 |
| build | 67 | 25 | 2 | 0 |
| test | 3 | 17 | 0 | 0 |
| debug_improve | 16 | 8 | 0 | 2 |
| deploy | 0 | 14 | 0 | 0 |
| automate | 0 | 3 | 0 | 0 |

## Escalations

Known escalation values: 168; escalated: 102; unavailable: 8.

## Resource measurements

| Measure | Available | Missing | Total |
|---|---:|---:|---:|
| duration_seconds | 0 | 176 | N/A |
| input_tokens | 0 | 176 | N/A |
| output_tokens | 0 | 176 | N/A |
| resource_usage | 0 | 176 | N/A |

## Timeline records

Chronological, privacy-limited task records are available in `MODEL_METRICS.json`; execution/session IDs, sensitive request content and raw notes are excluded.
