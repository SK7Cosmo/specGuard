# Phase 04 | BUILD | SG-05I-G5C3 | Targeted Startup Logging Closure

Reviewed the G5C2 finding and the G5F3 working-tree remediation on `feat/sg-05i-ai-transport` at `f5d64cecfb8a2f23a2af1c49e5706202e008d127`. The review covers logging composition, ingress confidentiality and preserved component checks. [G5C2 review](SG-05I-G5C2.md) · [G5F3 BUILD](../implement/SG-05I-G5F3.md) · [Server](../../specguard/server.py#L27)

## Startup and repeated construction

**G5C2-01 CLOSED at component scope.** The unchanged G5C2 startup oracle delivered all four pre-construction and all four post-construction library records. G5F3 passes `log_config=None` and limits direct logging changes to the Uvicorn namespace. The new independent check constructed four servers and loaded each Uvicorn config using an inert listener. All 20 unrelated DEBUG records reached their original handler. Handler identity and open state, level, propagation and enabled state were preserved for HTTPX, the tested HTTPcore loggers and root. [Preserved driver](sg05i_g5c2_checks.py) · [Independent repeated-load check](sg05i_g5c3_checks.py)

## Ingress confidentiality and exchange logging

**G5C-04 CLOSED at component scope.** The unchanged G5C2 concurrent exchange test passed for success, failure and cancellation. Normal server construction and repeated config load now preserve shared library diagnostics. Uvicorn parent, error and ASGI diagnostics use a NullHandler without propagation. The access logger is disabled even when Uvicorn removes its handlers. The independent check observed no synthetic ingress warning in the collector, an explicitly installed `logging.lastResort` handler or redirected stderr. [Server diagnostic policy](../../specguard/server.py#L42) · [Ingress regression](../../tests/test_local_ingress.py#L190)

**G5R-03 CLOSED at component scope.** The original redirect canary and subsequent malformed response and I/O controls remained bounded. The preserved G5C2 checks still cover direct exceptions and their chains, protected responses, persisted evidence and exports. There is no remaining component logging isolation finding. [Original G5R review](SG-05I-G5R.md) · [G5C2 checks](sg05i_g5c2_checks.py)

## Prior closure and readiness

The original G5C fixture timeout remains recorded as ten passing methods and one timeout in the historical run. The unsupported fixture explanation and its independently validated replacement are retained. The unchanged G5C2 replacement passed its eleven socketless Proactor subcases in this review. This bounded review did not rerun the obsolete original fixture or count it as a pass. [Historical disposition](SG-05I-G5C2.md#a-original-fixture-timeout-and-replacement)

The controlled component PR is ready for developer review and separately authorized publication. The revised HTTPS protocol is ready for separate approval and fixture preparation. Its logging case now covers normal launch and shutdown, as well as concurrent exchanges. Before execution, freeze the pinned Windows Proactor sender and harness, two synthetic receiver identities, fixture CA, enforced egress, exact-byte oracle, independent observer, and evidence handling. Real TLS, wire delivery and receiver observations remain outstanding. Live Groq requires separate authorization. Real provider dispatch stays disabled, D01–D12 stay OPEN, and SG-05J remains unstarted. No new material defect was observed in the targeted review. [HTTPS protocol](../../docs/design/SG-05I-G5-https-verification.md)

## Verification

| Check | Observed result |
|---|---|
| Preserved drivers with `python -s -B` | G5C2 **6/6** and G5R **11/11** passed. The latter exercised the environment-sensitive TLS key-log case. The G5C2 replay retained the established backend, request-bearing authorization, exception confidentiality and replay controls. Neither this review nor the replacement recategorizes the original G5C timeout. |
| `python -s -B codex-evidence/review/sg05i_g5c3_checks.py -v` | **1/1**, covering four construction and configuration loads and the `lastResort` fallback. |
| Focused discovery of `test_local_ingress.py` and `test_local_workflow_browser.py` with Chrome enabled | **8/8 ingress, 2/2 protected Chrome.** Raw malformed loopback HTTP returned a sanitized 400. The denied body/query/cookie control returned 403. Both the synthetic request marker and bootstrap value were absent from captured diagnostics. |
| `python -E -s -B -m unittest discover -s tests -q` with both Chrome selectors | **228/228 passed, zero skips.** |
| Scoped Ruff, SG-04R document validation, link and Git checks | Passed. 68 traceability rows, 11 local review links, and an empty Git index. |
| `python -E -s -B -m scripts.generate_model_report` and report-generator tests | **68 ledger records, 16/16 tests.** Scratch regeneration reproduced the report and both generated metrics copies. |

## Tracking

Execution `SG-05I-G5C3-20261202-01`, observed session `01a23246-5fcb-7ea0-85cd-7068d5bdf26a`, December 2, 2026 in Asia/Calcutta. Lifecycle `P04 / build / review / default / contemporaneous`. The developer confirmed GPT-6.2 Sol / Medium for the bounded startup review. Whole-session duration, usage and cost were unavailable. Scoped authorization allowed synthetic Windows IPC and disposable loopback Chrome. No external HTTPS or live provider request, infrastructure provisioning, production change or publication occurred.
