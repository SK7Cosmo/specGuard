# Codex development model usage report

This report summarizes **Codex development model usage only**. It does not describe SpecGuard runtime LLM usage.
Execution counts are record counts; they do not represent token usage, monetary cost, or computational consumption.

Model and effort labels use trimmed, case-insensitive values and verified model aliases. Historical ledger labels remain as recorded.

`MODEL_METRICS.json` uses schema `specguard-model-metrics` version 2. The same sanitized JSON is emitted to `frontend/public/analytics/model-metrics.json` for static frontend builds.

## Recorded activity

| Measure | Count |
|---|---:|
| Recorded executions | 139 |
| Distinct tasks | 109 |
| Records with session ID | 122 |
| Distinct known platform sessions | 70 |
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
| Build | P04 | 90 | unavailable |
| Test | P05 | 5 | unavailable |
| Debug & Improve | P06 | 25 | unavailable |
| Deploy | P07 | 0 | unavailable |
| Automate | P08 | 0 | unavailable |

## Model distribution

| Value | Count |
|---|---:|
| astra | 1 |
| gpt-6-luna | 13 |
| gpt-6.1 sol | 1 |
| gpt-6.2-astra | 13 |
| gpt-6.2-sol | 103 |
| sol | 6 |
| unavailable | 2 |

## Reasoning effort distribution

| Value | Count |
|---|---:|
| high | 101 |
| medium | 33 |
| unavailable | 3 |
| xhigh | 2 |

## Activity type distribution

| Value | Count |
|---|---:|
| architecture | 10 |
| automation | 1 |
| documentation | 2 |
| feasibility | 3 |
| implementation | 18 |
| initialization | 1 |
| metadata_maintenance | 4 |
| planning | 1 |
| remediation | 35 |
| research | 1 |
| review | 51 |
| specification | 5 |
| testing | 7 |

## Execution mode distribution

| Value | Count |
|---|---:|
| agent | 1 |
| default | 119 |
| plan | 4 |
| unavailable | 15 |

## Completion status distribution

| Value | Count |
|---|---:|
| blocked | 2 |
| complete | 120 |
| partial | 17 |

## Phase by model

| Phase | astra | gpt-6-luna | gpt-6.1 sol | gpt-6.2-astra | gpt-6.2-sol | sol | unavailable |
|---|---:|---:|---:|---:|---:|---:|---:|
| understand | 0 | 3 | 0 | 0 | 0 | 0 | 0 |
| plan | 0 | 2 | 0 | 0 | 5 | 0 | 1 |
| design | 0 | 5 | 0 | 0 | 3 | 0 | 0 |
| build | 1 | 3 | 1 | 13 | 66 | 5 | 1 |
| test | 0 | 0 | 0 | 0 | 5 | 0 | 0 |
| debug_improve | 0 | 0 | 0 | 0 | 24 | 1 | 0 |
| deploy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| automate | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Phase by reasoning effort

| Phase | high | medium | unavailable | xhigh |
|---|---:|---:|---:|---:|
| understand | 1 | 2 | 0 | 0 |
| plan | 6 | 1 | 1 | 0 |
| design | 8 | 0 | 0 | 0 |
| build | 67 | 21 | 2 | 0 |
| test | 3 | 2 | 0 | 0 |
| debug_improve | 16 | 7 | 0 | 2 |
| deploy | 0 | 0 | 0 | 0 |
| automate | 0 | 0 | 0 | 0 |

## Escalations

Known escalation values: 131; escalated: 78; unavailable: 8.

## Resource measurements

| Measure | Available | Missing | Total |
|---|---:|---:|---:|
| duration_seconds | 0 | 139 | N/A |
| input_tokens | 0 | 139 | N/A |
| output_tokens | 0 | 139 | N/A |
| resource_usage | 0 | 139 | N/A |

## Timeline records

Chronological, privacy-limited task records are available in `MODEL_METRICS.json`; execution/session IDs, sensitive request content and raw notes are excluded.
