# Phase 04 | BUILD | SG-05I-G5F2 | Targeted TLS authorization and diagnostic remediation

Implementation handoff for targeted independent closure. The developer accepted the schema decision. Controlled component PR readiness and the real HTTPS decision remain with the independent reviewer and developer. D01–D12 are OPEN. SG-05J and P0 acceptance remain pending.

## Four before and after observations

| Finding | Preserved baseline | Remediation result |
|---|---|---|
| G5C-01 / G5R-01 | A TLS-only flush consumed the guard, then two simulated application writes followed revocation. | The whole h11 request is encoded into private memory. Either application WANT, short acceptance or empty output discards the batch. An approved batch reaches one synchronous writer under SQLite exclusion. In the protected pipeline the positive control queued one synthetic batch. Revocation, expiry, session invalidation, revision replacement and graph corruption after encoding each queued zero. Cancellation at the writable barrier also queued zero. The original G5C oracle times out at its obsolete barrier. |
| G5C-02 | A generic asyncio transport passed the real-stream check. | The unchanged direct negative passes. The candidate requires the reviewed Windows loop, concrete transport, protocol and stream and rechecks ownership at submission. A generic transport, lookalike and derived concrete transport were refused. |
| G5C-03 / G5R-03 | A malformed redirect caused a direct HTTPX exception containing the synthetic bearer. The protected response was already bounded. | The direct exchange returned 307 with no redirect parse or second dial. Malformed status/headers and injected I/O errors gave bounded categories without tainted message, repr, traceback, cause or context. Protected response, export and disk canary controls passed. |
| G5C-04 / G5R-03 | Both unrelated diagnostics were suppressed following a SpecGuard exchange. | Both unrelated records survived. Additional DEBUG probes reached both loggers during concurrent success/failure/cancellation and after completion. The exchange performs no logger mutation. |

[Independent G5C report](../review/SG-05I-G5C.md) · [G5R findings](../review/SG-05I-G5R.md) · [New boundary regressions](../../tests/test_groq_tls_batch.py) · [Protected workflow regressions](../../tests/test_local_ai.py)

## Boundary and runtime

Reviewed the installed HTTPX client (redirect construction and logging), HTTPcore connection pooling, HTTP/1.1 tracing and AnyIO backend, AnyIO TLSStream WANT/flush and SocketStream writable waits, CPython SSLObject/MemoryBIO and asyncio Proactor queue. A post-handshake encrypted write in the former stack could contain just TLS control. The application now retains all encoded output until the complete HTTP request has been accepted by a single SSLObject.write. A WANT during application encoding closes the raw connection without emitting its pending output, retrying SSL or initiating TLS shutdown. Handshake retries can flush before any HTTP plaintext exists. Reads after submission cannot initiate another write.

The application submits at most one immutable request-bearing batch after the writable wait. The durable graph, approval, session and operation are revalidated under the SQLite writer lock through the actual synchronous Proactor.write call. The event loop can queue or partially deliver accepted bytes. The approval remains spent even on uncertainty. This session observed the genuine CPython buffering branch with a pending synthetic future, an inert TLS codec and no socket. It did not observe a real handshake, IOCP send completion, encrypted egress or peer receipt.

The activation candidate is limited to Windows CPython 3.12.7, OpenSSL 3.0.15, the standard Proactor event loop, its exact socket transport, exact AnyIO 4.16.0 asyncio stream/protocol and HTTPcore 1.0.9 AnyIOStream. The transport checks the connected numerical peer. HTTPX 0.28.1 provides preparation only. The existing locked h11 0.16.0 dependency is now direct and supplies HTTP framing without HTTPcore trace or HTTPX redirect/cookie/log machinery. Fresh connections have no pool contention. Explicit Certifi trust, verified hostname and disabled key logging remain in force. A runtime change requires new backend review. The disabled socket-free fixture branch cannot be admitted to an activated dispatch path. [Transport](../../specguard/groq_https.py) · [Exchange](../../specguard/groq.py) · [Workflow](../../specguard/local_workflow.py)

The four originally closed findings (G5R-02/04/05/06) retained their passing graph-integrity, ambient TLS-key-log, strict-header and migration/export controls. The developer accepted one-way AI graph v2 and AI export v3, preserved non-AI graph v1 and export v2, explicit old-reader refusal and restart-safe evidence preservation. D11 crash, checkpoint, stale backup and retention proof remains outstanding. [Accepted ADR](../../docs/adr/SG-05I-G5-ai-consent.md)

## Independent driver custody and interpretation

Both drivers were hashed before and after and run with normal environment semantics using the project virtual environment. Commands are relative to the repository root.

| Command | Before | After |
|---|---|---|
| `python -s -B codex-evidence/review/sg05i_g5r_checks.py -q` | 11/11 passed | 11/11 passed |
| `python -s -B codex-evidence/review/sg05i_g5c_checks.py -q` | 7/11 passed, four assertions failed | 10/11 passed, one timeout error |

The G5C TLS test constructs the same unsupported RawSink as the G5C-02 negative and waits for the old AnyIO TLSStream to receive peer input. The candidate rejects that transport before TLS. The revised path also aborts application WANT without reading peer input. The original barrier therefore never signals. Count this as an unresolved independent oracle, not a passing test. Recommend an independently authored positive and negative control at the full encode and actual writable boundary. The original custody hashes (SHA-256) are `6ea8c94acf617d0afd6ca4f60224ebf6180162ce4a486fa06457648676509881` for G5R and `939fc2814cf711126f9ad5a6b2c35c6a824f1499c32a292179ff054d3d189643` for G5C. [G5R driver](../review/sg05i_g5r_checks.py) · [G5C driver](../review/sg05i_g5c_checks.py)

## Verification

The new regressions cover both handshake and application WANT paths, partial/empty encoding, the concrete Proactor buffer, cancellation, protected consent interleavings, malformed redirects/headers/status and concurrent unrelated diagnostics. One early run exposed loss of the local authorization-changed classification on operation-binding tamper. The workflow now translates that local denial before entering the exchange error mapping. An initial target-specific test skip exposed CPython's five-part OpenSSL version tuple. The predicate and queue fixture were corrected and the target-specific test was exercised.

| Check | Observed result |
|---|---|
| Full Python, `python -E -s -B -m unittest discover -s tests -q` with both SPECGUARD_TEST_BROWSER and SPECGUARD_WORKSPACE_BROWSER set to the installed Chrome executable | **227/227 passed, zero skips** in the final run. This includes the five batch/diagnostic methods, the protected six-case batch test, and the previously failing operation-binding classification. |
| Protected Chrome, `python -E -s -B -m unittest discover -s tests -p test_local_workflow_browser.py -q` with SPECGUARD_WORKSPACE_BROWSER pointing to Chrome 158.0.8127.37 | Both workflows passed on the rebuilt Local Engineering export. |
| Frontend, `npm.cmd test --prefix frontend`, and installed TypeScript 6.0.3 | 5/5 passed. Strict `--allowJs --checkJs --noEmit --strict --target ES2022 --module NodeNext --moduleResolution NodeNext --lib ES2022,DOM,DOM.Iterable` passed on workflow.mjs, controlled-client.mjs and local-client.mjs. |
| `ruff check` and `ruff format --check` | Passed on the four changed Python modules and three test files. |
| Offline `npm.cmd run build`, `build:hosted` and `build:controlled` under frontend | All three built. Scanned 15 files per export. Protected route and Groq panel markers appeared only in Local Engineering, and the intercepted operation only in Controlled. The provider endpoint/model, key-log setting, credential and private tracking markers were absent. Hosted deployment remains unverified. |
| `python -I -B experiments/sg04r/validate_documents.py` and focused links | PASS. 54 requirements, 68 criteria, 68 traceability rows, 53 P0 criteria, five MVP scenarios, twelve OPEN gates, 296 baseline links. All 16 local links in the BUILD record, ADR and protocol resolved. |
| `python -E -s -B -m scripts.generate_model_report` and unittest discovery for test_generate_model_report.py | 65 executions validated, 16/16 generator tests passed. Scratch regeneration reproduced all three artifacts. Canonical, public and three exported metrics matched SHA-256 `87aa633bae6a3625d06c1787bf3038699663d73912dc34d1c5ecbba02ed40396`. |
| Lockfile and Git | `uv lock --check --offline --no-cache --python .venv/Scripts/python.exe` verified 21 packages. Offline resolution with an empty cache initially failed; adding the already locked h11 pin to the project lock metadata verified cleanly. `git diff --check`, empty index, unchanged approved baseline, driver digests and `git fsck --connectivity-only --no-dangling` passed. |

## Controlled verification and exit

The revised protocol proposes one disposable Windows environment with two approved receivers, a separately enforced sender allowlist, independent lower-write and egress observations, an independently constructed plaintext HTTP oracle and exact transient comparison at receiver A. It covers TLS-only flushes and retries, invalidations before the batch, partial/cancel/replay, redirect denial at B, and diagnostic/control-plane retention. Separate approval must first identify the frozen fixture, CA, egress controls, evidence identity and observers. An unobservable or uninducible required case remains open. No receiver was provisioned or contacted. Real provider dispatch remains gated. No runner, audited code, deployment or Git publication was authorized. [Controlled HTTPS protocol](../../docs/design/SG-05I-G5-https-verification.md)

## Tracking and files

Execution `SG-05I-G5F2-20261202-01`, 2026-12-02 Asia/Calcutta. Observed session `01a2321b-67b5-7cb0-83b8-4f1ae188b16a`. Lifecycle `P04 / build / remediation / default / contemporaneous`. Developer-confirmed GPT-6.2 Astra / High for cross-boundary TLS and diagnostic remediation. Starting branch `feat/sg-05i-ai-transport` at `f5d64cecfb8a2f23a2af1c49e5706202e008d127` with uncommitted G5, G5R, G5F and G5C work. Duration, token use and cost were unavailable. Scoped Windows IPC and disposable Chrome loopback were used for verification. Three stalled sandbox test processes were stopped after scoped reruns.

Changes include the Groq exchange and HTTPS adapter, shared error codes and protected workflow, direct h11 dependency and lock metadata, transport/TLS and local AI tests, the schema ADR and controlled protocol. Tracking changes include this BUILD record, PLANS.md, the evidence index, lifecycle registry, MODEL_USAGE.csv, generated MODEL_REPORT.md, canonical MODEL_METRICS.json and its public frontend copy.
