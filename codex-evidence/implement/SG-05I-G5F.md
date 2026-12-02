# Phase 04 | BUILD | SG-05I-G5F | AI Transport Security Remediation

Implementation handoff for independent closure review. D01–D12 remain OPEN. Provider dispatch is gated and SG-05J remains unstarted. This scope exercised socket-free provider fixtures and disposable loopback application tests.

## Six findings

| ID | Before remediation | Implementation-session result |
|---|---|---|
| G5R-01 | Revocation, expiry, session invalidation and revision replacement after the old callback each allowed three simulated writes. | The unchanged driver observed zero writes in all four post-wait interleavings and all four earlier controls. The actual AnyIO writer in the socket-free oracle invokes the guard after its writable wait. |
| G5R-02 | Replacing the graph BLOB while preserving its digest column allowed three simulated writes. | The guard hashes and decodes the actual graph under SQLite writer exclusion and verifies the durable operation, attempt and approval bindings. The unchanged corruption control observed zero writes. |
| G5R-03 | HTTPcore DEBUG emitted a synthetic bearer from a redirect header. | The unchanged redirect canary was absent from logs and outward responses. HTTPX/HTTPcore diagnostics are muted at the emitting loggers and dependency exceptions are sanitized. |
| G5R-04 | Ambient `SSLKEYLOGFILE` created a key-log sink during construction. | A directly constructed TLS client context uses explicit Certifi roots and disables key logging. The unchanged normal-environment test observed no sink. |
| G5R-05 | Substituted User-Agent and Connection reached capture. | The unchanged substitutions for those fields, Host, Authorization and Content-Type produced zero captures. A header name can vary in case and order while values and multiplicity must match. |
| G5R-06 | The reader used an implicit seven-field extension and reused export v2 for AI evidence. | SQLite graph v2 and its AI section v1 are explicit. Legacy non-AI graphs remain v1. The startup migrator upgrades the G5 draft atomically. The unchanged driver verified old-reader refusal and export v3 for AI-bearing evidence. |

The boundary is the first synchronous post-handshake submission to the asyncio socket transport, below the AnyIO writable wait. The submission and durable revalidation share the event-loop turn and SQLite writer exclusion. TCP, TLS, lower buffering and peer receipt remain separate observations. An uncertain or partial submission consumes the reserved attempt. Revocation still suppresses proposal publication and later cancellation may stop remaining work. [ADR](../../docs/adr/SG-05I-G5-ai-consent.md) · [Revised protocol](../../docs/design/SG-05I-G5-https-verification.md)

## Verification

Python 3.12.7 and Chrome 158.0.8127.37 were used with disposable fixtures. The HTTPS candidate pins the existing AnyIO 4.16.0 and Certifi 2026.11.20 as direct dependencies. HTTPX 0.28.1 and HTTPcore 1.0.9 retain their lock versions. Scoped escalation allowed synthetic Windows IPC and loopback Chrome. Receiver traffic, TLS handshakes with external peers and live Groq remained outside this run.

| Command or check | Observed result |
|---|---|
| `python -s -B codex-evidence/review/sg05i_g5r_checks.py -q`, before and after | Before, 11 methods ran with five passing controls and six methods showing findings. Ten expectations failed including subtests. After, **11/11 passed with zero skips**, including the ambient key-log test under normal environment semantics. The independent driver and review document retain their preflight SHA-256 values. |
| `python -E -s -B -m unittest discover -s tests -p test_groq*.py -q` and `test_local_ai.py` | Groq **16/16** and protected AI **11/11** passed. Added coverage includes partial submission without retry, confidential dependency failures, ambient TLS overrides, duplicate or extra headers, SQLite reservation binding changes, migration rollback and restart, and cancellation after mock submission. |
| `python -E -s -B -m unittest discover -s tests -p test_local_workflow_browser.py -q` with Chrome | **2/2 passed** with synthetic provider responses and disposable loopback. |
| `python -E -s -B -m unittest discover -s tests -q` with both browser selectors | **221/221 passed with zero skips.** |
| `npm.cmd test --prefix frontend`, strict installed `tsc`, and scoped Ruff lint/format | Five frontend tests passed. TypeScript checked `workflow.mjs`, `controlled-client.mjs` and `local-client.mjs` with strict ES2022/NodeNext and DOM libraries. Ruff passed on eight G5F source and test files. |
| `npm.cmd run build --prefix frontend`, `build:hosted`, `build:controlled`, and packaging scans | Three builds passed with 15 scanned files per profile. Local protected and AI panel markers appeared only in Local Engineering. The intercepted operation appeared only in Controlled. Provider, TLS key-log setting, test credential and private tracking markers were absent from exports. Hosted deployment remains unverified. |
| `python -I -B experiments/sg04r/validate_documents.py`, link and source preservation checks, and `git diff --check` | Passed. 54 requirements, 68 criteria and traceability rows, 53 P0 criteria, five MVP scenarios, twelve OPEN conditions and 290 baseline links. Reviewed the changed links and verified that the approved baseline and independent review files were preserved. |
| `python -E -s -B -m scripts.generate_model_report`, report-generator tests, and offline lock check | 63 executions validated and **16/16 report-generator tests** passed. Scratch regeneration matched. Canonical, public and all three exported metrics copies share SHA-256 `183883801855fa4a46bfe00a2b63ccede4b69989acbb7162d3f46404017a9a26`. `uv lock --check --offline --no-cache --python .venv/Scripts/python.exe` passed. |

The unchanged independent document SHA-256 is `daa7401a33b6f7d39962c8c064f92076a690a70739109a7aaa3eb50ba3491a0f`. The unchanged driver SHA-256 is `6ea8c94acf617d0afd6ca4f60224ebf6180162ce4a486fa06457648676509881`. These were implementation-session reruns of the preserved independent oracle. The reviewer owns closure. [Independent report](../review/SG-05I-G5R.md) · [Preserved driver](../review/sg05i_g5r_checks.py)

## Files changed by G5F

- Transport and storage changes cover `specguard/groq.py`, `specguard/groq_https.py`, `specguard/local_ai.py`, `specguard/local_audit.py`, `specguard/local_workflow.py`, `specguard/local_workflow_records.py`, `pyproject.toml` and `uv.lock`.
- Regressions and contracts cover `tests/test_groq_https.py`, `tests/test_local_ai.py`, `docs/adr/SG-05I-G5-ai-consent.md` and `docs/design/SG-05I-G5-https-verification.md`.
- Tracking includes this BUILD record, `PLANS.md`, `codex-evidence/EVIDENCE_INDEX.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml`, `MODEL_USAGE.csv`, `MODEL_REPORT.md`, `MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json`.

## Tracking

2026-12-02 Asia/Calcutta. Execution `SG-05I-G5F-20261202-01`, observed Codex session `01a2321b-67b5-7cb0-83b8-4f1ae188b16a`. Lifecycle `P04 / build / remediation / default / contemporaneous`. The developer confirmed GPT-6.2 Sol / High for cross-boundary transport authorization and durable migration. Started from `f5d64cecfb8a2f23a2af1c49e5706202e008d127` on `feat/sg-05i-ai-transport` with the existing uncommitted G5 and G5R work. Session duration, usage and cost were unavailable.
