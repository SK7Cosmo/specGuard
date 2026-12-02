# Phase 04 | BUILD | SG-05I-G5 | Production AI Transport and Consent Integration

**Developer and independent review pending.** The protected synthetic Local Engineering workflow can opt in to Groq request preview and consent. The shipped profile has real dispatch disabled. The developer-authorized test seam captures HTTPX requests in-process. All D01–D12 remain OPEN. SG-05J and P0 acceptance remain NOT READY.

## Scope and implementation

- Reused the SG-05G exact Groq endpoint and payload, structured response schema, bounded excerpt builder and secret inspection, strict response envelope and proposal validation, consent digests and expiry, and HTTPX request preparation. The profile pins `openai/gpt-oss-120b` with medium reasoning and reads a configured credential from `GROQ_API_KEY`. Local Engineering adds session attribution and a SQLite reservation for one dispatch attempt per explicit approval. Identical operation retry reads the existing outcome. A different key cannot recapture, including after restart. The original SG-05G controller behavior stays available to its component callers.
- `ai_preview` defaults to false. With the profile opt-in, an authorized operator selects one pinned source artifact and a requirement or criterion. The UI displays the exact UTF-8 body, full endpoint, model and digest. Prepared bytes and active approvals stay in memory. The original AI requirements prescribe current consent and replay safety and specify no separate fixed AI expiry. Local Engineering binds approval to its originating session's absolute deadline and the existing idle/revocation/restart rules. A new preview or changed audit version requires fresh approval.
- The asynchronous candidate verifies the fixed HTTPS URL, explicit numeric IPv4 address and connected peer. The default CA bundle and host verification are explicit. HTTPX uses no ambient environment or proxy, redirect, compression or retry. The final handoff precedes the first HTTP write after verified TLS. The candidate uses HTTP/1.1, the existing 3/20/5/2-second I/O timeouts, a cancellable 30-second overall deadline, 32 KiB maximum serialized body and 1 MiB response bound. The runtime lock promotes already locked HTTPX 0.28.1 and HTTPcore 1.0.9 to direct dependencies. No profile field loads a real transport.
- The audit graph retains attributed decisions, binding digests, statuses, timestamps, and inferred suggestion references and bounded rationale. It keeps no request bodies, raw provider envelope, quotes copied from the provider, credential or session proof. Export includes safe activity metadata and human review provenance. Human confirmation uses the existing manual trace action. Cached proposals are scoped to the original target revision and excluded from verdict inputs. A single Local Engineering process and its existing private SQLite and pinned Git store remain the profile assumptions. The graph reader accepts pre-G5 records without the optional AI section.

The candidate uses a separately approved IPv4 pin and no DNS fallback. The shipped synthetic profile permits keyless preview. Its only dispatch fixture uses an injected HTTPX `MockTransport` with a synthetic key. An audit graph containing the G5 AI section requires a G5-aware reader. [Local decision](../../docs/adr/SG-05I-G5-ai-consent.md) · [AI controller](../../specguard/local_ai.py) · [Protected workflow](../../specguard/local_workflow.py) · [HTTPS candidate](../../specguard/groq_https.py) · [SG-05G component](SG-05G.md) · [Groq mapper](SG-05G-groq.md)

## Original acceptance traceability

| Original case | Observed implementation coverage | Outstanding proof |
|---|---|---|
| SG-R013-AC01 | The protected route and browser accept an inferred suggestion tied to the pinned target and source. Human confirmation creates a reviewed link. Prior verdicts are equal. | Independent reference completeness, render and joined acceptance oracle. |
| SG-R013-AC02 | HTTPX mock timeout, malformed envelope and unsafe response produce safe failures and retain verdicts. SG-05G covers malformed references, tools and response limits. | Independent controlled HTTPS failure and real reopen oracle. |
| SG-R038-AC01 | SG-05G covered-class fixtures plus protected synthetic credential exclusion from the preview, stored graph, browser and JSON export. | Approved combined secret-class and sink matrix with independent wire capture. |
| SG-R038-AC02 | Configured-key upload rejection, Groq envelope rejection, bounded output, rollback and sanitized handler status were exercised. | Paired redaction/validation failure injection over the authorized HTTPS environment and sinks. |
| SG-R039-AC01 | The final mock captured the exact displayed bytes only after approval. Changed content, revision and separate audits with identical bytes required fresh approval. Decline, replay, a competing dispatch and expired or revoked authority were exercised. The candidate denies alternate destinations. | Exact body/destination oracle plus two independently observed HTTPS receivers. |
| SG-R039-AC02 | The mock and simulated HTTPcore stream both returned redirects with one handoff. The protected audit kept its prior verdicts and reopened its safe history. | Independently observe actual destination A and zero egress to redirect target B. |

The protected fixture advances the MVP-02 walkthrough. The SG-05J original acceptance program remains outside this session. [Approved catalog](../../docs/REQUIREMENTS.yaml) · [Original test plan](../../docs/TEST_PLAN.md)

## Gate evidence

| Gate | Implementation-session evidence | Independent prerequisite |
|---|---|---|
| D01 | Exact credential screening at local ingress and Groq formatting/mapping, covered-class handling inherited from SG-05G, synthetic canary sink assertions. | Full approved secret-class and sink matrix, observation of real transport and durable/log sinks. |
| D08 | Protected authority before body receive, authenticated session binding, expiry and revocation before transport, authorization before durable publication. | Independent replay of the original D08 route, peer, headers, proof, state and restart matrix. |
| D10 | Fixed production candidate, exact consent and mock HTTPX capture, socket-free HTTPcore boundary checks and controlled failure behavior. | Two authorized HTTPS receivers, independent network and exact-byte capture, and a separate authorized Groq compatibility decision. |
| D11 | Durable, bounded AI metadata in the existing graph, reservation and retry in one SQLite transaction, restart and human review. | Crash/checkpoint, stale-backup, retention and resource checks, including the new reservation and in-flight states. |

D04 gains inert Chrome rendering evidence for provider rationale and the protected preview. D02, D03, D05, D06, D07, D09 and D12 retain their G4C dispositions. No external receiver, live provider, runner, audited code execution or hosted deployment was part of this session. [HTTPS protocol](../../docs/design/SG-05I-G5-https-verification.md) · [G4C closure](../review/SG-05I-G4C.md)

## Verification

Python 3.12.7, Windows Git 2.53.0.windows.2, Node 26.3.0, Next.js 16.4.6 and Chrome 158.0.8127.37 were used. Initial sandboxed asyncio runs stalled and were stopped. Scoped escalation permitted synthetic Windows IPC and disposable loopback. The first offline UV check hit a sandbox cache permission error. The final locked dependency check succeeded offline with `--no-cache` and the installed interpreter.

| Check | Observed result |
|---|---|
| Python unittest discovery for `test_*ai.py` and `test_groq*.py` | All 14 prior consent and 10 prior Groq regressions passed. The three new HTTPS boundary checks used simulated streams and verified numeric peer selection, TLS configuration and authorization before the first simulated write. |
| Python unittest discovery for `test_local_ai.py` | **8/8 passed.** Included authority before receive, exact-byte binding, a separate audit with identical serialized bytes, revision/content changes, decline, expiry, revocation, single-use dispatch and approval rollback. Mock failures preserved the deterministic verdict projection. A fresh app instance reopened the provenance and accepted human review. |
| Python unittest discovery for `test_local_workflow_browser.py` with `SPECGUARD_WORKSPACE_BROWSER` | **2/2 passed.** Real loopback Chrome exercised exact displayed bytes against the in-process capture, inert rationale, human confirmation and the existing process-restart workflow. Browser request interception allowed only loopback. |
| `python -E -s -B -m unittest discover -s tests -q` with both browser selectors | **215/215 passed, zero skips.** |
| `npm.cmd test --prefix frontend`, strict installed `tsc`, scoped Ruff lint and format check | Five frontend tests passed. Strict ES2022/NodeNext with DOM and DOM.Iterable passed for `workflow.mjs`, `controlled-client.mjs` and `local-client.mjs`. Ruff passed on all twelve touched Python files. |
| `npm.cmd run build --prefix frontend`, `build:hosted`, `build:controlled` and `rg -uuu -a` packaging scans | All three builds passed. Each had 15 scanned files. Protected routes and the Groq panel appeared only in Local Engineering. The intercepted route appeared only in Controlled. The endpoint, model, credential markers, runner and private session/execution markers were absent from all exports. Hosted deployment remains unverified. |
| `python -I -B experiments/sg04r/validate_documents.py` and focused link, ancestry and preservation checks | Passed. 54 requirements, 68 criteria and traceability rows, 53 P0 criteria, five MVP scenarios, twelve OPEN conditions and 283 baseline links. New links resolved and the approved baseline, gate matrix and historical closure evidence passed preservation checks. |
| `python -E -s -B -m scripts.generate_model_report` and report-generator unittest discovery | Validated 61 executions. **16/16 tests passed.** Scratch regeneration matched the report and metrics. Canonical, public and all three exported metrics files matched byte-for-byte at SHA-256 `963547036465998592d1ca4f67e3acb996695da7a9175b33478fee68d19f511b`. The ledger adds exactly one row. |
| `uv lock --check --offline --no-cache --python .venv/Scripts/python.exe` and `git diff --check` | Passed. The branch and starting HEAD were preserved. |

## Changed files

| Area | Paths |
|---|---|
| Local service | `specguard/__main__.py`, `ai.py`, `app.py`, `groq.py`, `groq_https.py`, `local_ai.py`, `local_audit.py`, `local_workflow.py`, `server.py` |
| Local interface | `frontend/components/LocalAI.jsx`, `Workspace.jsx`, `local-client.mjs`, `frontend/pages/index.jsx` |
| Dependencies and tests | `pyproject.toml`, `uv.lock`, `tests/test_groq_https.py`, `test_local_ai.py`, `test_local_workflow_browser.py` |
| Guidance and decision | `README.md`, `PLANS.md`, `docs/adr/README.md`, `docs/adr/SG-05I-G5-ai-consent.md`, `docs/design/SG-05I-G5-https-verification.md` |
| Evidence and metrics | This BUILD record, `codex-evidence/EVIDENCE_INDEX.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml`, `MODEL_USAGE.csv`, `MODEL_REPORT.md`, `MODEL_METRICS.json`, `frontend/public/analytics/model-metrics.json` |

## Tracking

2026-12-01, Asia/Calcutta. Task `SG-05I-G5`, execution `SG-05I-G5-20261201-01`, observed session `01a2321b-67b5-7cb0-83b8-4f1ae188b16a`. Lifecycle `P04 / build / implementation / default / contemporaneous`. The developer confirmed GPT-6.2 Sol / High for cross-boundary authorization, transport and transactional provenance. Clean starting branch `feat/sg-05i-ai-transport` at `f5d64cecfb8a2f23a2af1c49e5706202e008d127`, equal to local `main` and `origin/main` at inspection. SG-05G, SG-05H, SG-05I and the merged G1–G4C batch are in that history. Whole-session duration, token/resource usage and cost were unavailable.

The GitHub main reference resolved to the same commit. The SG-05G Groq PR exposed no review submissions or inline review threads. The existing independent D10 assessment and integrated SG-05I regression are the available review evidence for that component. [Merged baseline](https://github.com/SK7Cosmo/SpecGuard/commit/f5d64cecfb8a2f23a2af1c49e5706202e008d127) · [Independent D10 assessment](../review/SG-05I-G2.md) · [SG-05I review](../review/SG-05I.md)
