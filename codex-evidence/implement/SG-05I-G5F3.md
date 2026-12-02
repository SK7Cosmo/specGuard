# Phase 04 | BUILD | SG-05I-G5F3 | Final Startup Logging Remediation

Implementation handoff for targeted independent closure of G5C2-01 and the linked startup portion of G5C-04/G5R-03. D01–D12 remain OPEN. Real provider dispatch remains disabled. [Independent finding](../review/SG-05I-G5C2.md)

## Before and after

The unchanged G5C2 startup check delivered four unrelated records before constructing the server and zero afterward. The baseline G5C2 run passed five methods and reproduced one assertion failure. The previous Uvicorn dictionary replaced the HTTPX and HTTPcore handlers and turned off propagation. Python's non-incremental dictionary configuration also closes registered handlers process-wide.

The factory now uses no Uvicorn logging dictionary. It installs a reusable NullHandler on the Uvicorn parent, error and ASGI loggers and prevents propagation. Access logging stays disabled at the protocol and logger. Uvicorn removes the access handlers when access logging is off, so the explicit logger disable also prevents warning-or-higher records from reaching Python's lastResort handler. The repeated construction regression checks both attached collectors and stderr. This process-wide Uvicorn namespace policy preserves existing ASGI confidentiality while leaving HTTPX, HTTPcore and other handlers in service. The app lifespan, CLI shutdown path and both Groq exchanges have no equivalent logging reconfiguration. The transport and authorization logic are outside this remediation. The revised protocol now checks logging through normal Local Engineering launch and shutdown. [Server](../../specguard/server.py) · [Ingress regression](../../tests/test_local_ingress.py) · [Controlled HTTPS protocol](../../docs/design/SG-05I-G5-https-verification.md)

## Verification

The repeated construction regression passed. Three constructions delivered all 12 unrelated records, preserved handler identity, level, propagation and enabled state, and kept synthetic ingress errors out of both the attached collector and stderr. Scoped Ruff lint and formatting passed.

The final full Python regression passed 228/228 with zero skips using `python -E -s -B -m unittest discover -s tests -q` and both Chrome selectors. The focused `test_local_ingress.py` run passed 8/8, including Chrome bootstrap/revocation, real loopback shutdown and malformed request diagnostics.

All three review-driver SHA-256 values matched before and after. Each driver ran with `python -s -B codex-evidence/review/<driver>.py -q` under normal environment semantics. The baseline G5C2 run also used `-v` to identify the startup failure.

| Driver | Result |
|---|---|
| G5R | 11/11 passed. |
| G5C | 10/11 passed. The historical TLS control check still times out while waiting at the old unsupported backend barrier. |
| G5C2 | 6/6 passed. Startup preserved all four unrelated diagnostic records. Concurrent exchanges preserved diagnostics across success, cancellation and failure. The independent socketless Proactor replacement retained its 11 passing subcases. |

The preserved drivers rechecked the closed request boundary, backend admission, exception confidentiality, graph integrity, TLS key logging, exact header set, single-use replay and migration/export behavior. These are synthetic component results. Real TLS and wire evidence still requires separate authorization.

The document and traceability validator passed with 68 traceability rows and 301 baseline links. Scoped evidence links and Git whitespace, index and approved baseline checks passed. The model generator validated 67 executions, its tests passed 16/16, and scratch regeneration matched the report and both metrics copies byte-for-byte. The canonical and public metrics SHA-256 is `f7efb493a0591808d19d197de247b596cbe45c3490391ddbe09c5d27c6b45a7b`.

## Tracking

Task SG-05I-G5F3, execution SG-05I-G5F3-20261202-01, observed session 01a2321b-67b5-7cb0-83b8-4f1ae188b16a. Date 2026-12-02 Asia/Calcutta. Lifecycle P04 / build / remediation / default / contemporaneous. Developer confirmed GPT-6.2 Sol / Medium for bounded startup remediation. Starting branch feat/sg-05i-ai-transport at f5d64cecfb8a2f23a2af1c49e5706202e008d127 with the existing uncommitted G5 work and reviews. Duration, tokens and cost unavailable. Scoped permission allowed synthetic Windows IPC and the existing disposable Chrome/loopback suite. External HTTPS and live Groq were outside this run.

Changed server.py, the ingress tests and the controlled HTTPS protocol. Tracking covers this BUILD report, PLANS.md, the evidence index, lifecycle registry, model ledger, generated report and canonical/public metrics.
