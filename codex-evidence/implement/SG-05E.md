# Phase 04 | BUILD | SG-05E | Adversarial Rule Generation

| Record | Value |
|---|---|
| Date and execution | 2026-11-29 in Asia/Calcutta. `SG-05E-20261129-01`. |
| Lifecycle | Existing SG-05E mapping registered as `P04` / `build`. Activity `implementation`, mode `default`, origin `contemporaneous`. |
| Codex session | `01a22612-52de-7771-9fbc-c66d9eeb6f62`, observed in the app and environment. |
| Model | Developer-confirmed GPT-6.2 Sol / High. High effort fits exact numeric comparisons, outcome conflicts and baseline-bound review states. Duration, token and resource measurements were unavailable. |
| Starting branch and commit | Clean `feat/sg-05e-adversarial-rules` at `1048dcc1352f36dd372bdbb78ec97c3d853bdb97`, equal to local `main` and containing the SG-05D merge. |
| Disposition | PARTIAL. Controlled component implementation and fixtures are ready for review. Formal independent oracle approval, gated persistence and integrated acceptance remain outstanding. |

## Component boundary

`generate_cases` consumes typed, attributed rule revisions against an SG-05C staged baseline. Numeric rules evaluate inclusive and exclusive endpoints jointly. Integers use a unit step. Decimals use declared precision and a positive representable step. Decimal literals are parsed from strings and compared as integer units of the declared precision, independent of the ambient decimal context. The controlled input profile uses the SG-04R candidate ceilings of 38 significant digits and 12 fractional places. These ceilings remain subject to activation review. Exact neighbors can carry into a new integer digit.

Field rules distinguish primitive type, required status and optional enumerated domains. They use the reviewer’s typed example and counterexamples. Missing optional fields and out-of-domain values for unrestricted fields or full Boolean sets are recorded as inapplicable. Combined field cases require an explicit set of field violations and its own outcome. The isolated controls use declared valid peer inputs in that group. The conflict check compares competing definitions within the same criterion and reports ambiguous overlapping numeric and field definitions. Workflow drafts follow only named transitions. Documented failures carry the declared condition, trigger and outcome as inert data. Diagnostics identify invalid rules without generating an outcome for them.

Immutable drafts bind the criterion and parent requirement revisions, contributing rule revisions, typed input and any confirmed SG-05D location. A reviewer can revise the expected outcome with attribution, then explicitly approve that draft revision. Input/setup changes go through the confirmed rule and regeneration. Approved cases can reference a current indexed named test in memory. The case link records the analyzer version, pinned test span, approval revision and reviewer attribution. A draft, unknown test, non-test artifact or stale baseline cannot supply that association.

## Original acceptance cases

The [original test plan](../../docs/TEST_PLAN.md), [verification policy](../../docs/VERIFICATION_POLICY.md) and [SG-04R roadmap](../../docs/design/SG-04R-implementation-roadmap.md) supplied the expectations. Expected draft tables in [test_adversarial_rules.py](../../tests/test_adversarial_rules.py) were written before the associated implementation. The first test run failed because the new module was absent. Follow-up controls reproduced an unrelated field leaking into a combined record, a shared identity for a decimal and same-spelling string, and missing explicit parent requirement provenance before the corresponding corrections. The fixture and implementation author were the same Codex session. Independent authorship and approval are outstanding.

| Original case | Controlled observation | Outstanding acceptance evidence |
|---|---|---|
| SG-R020-AC01 | Existing [SG-05D static fixtures](../../tests/test_static_analysis.py) retain all four FastAPI stub forms with pinned locations and implemented and undecorated controls. | Reviewed D02/D07 analyzer proof. |
| SG-R021-AC01 | The original SG-05D fixtures retain attached empty React handlers and the wired, unattached and unbound controls. | Reviewed D02/D07 analyzer proof. |
| SG-R022-AC01 | The original SG-05D fixtures retain marked literal responses and exclude unmarked literals and service-derived responses. | Reviewed D02/D07 analyzer proof. |
| SG-R023-AC01 | The original SG-05D dismissal check retains candidate identity, state, reviewer and rationale in memory. | Reopened audit, attributed dismissal and unchanged criterion verdict. |
| SG-R024-AC01 | Exact tuples cover 99/100/101, 2.49/2.50/2.51, combined integer and exact-decimal bounds, and a 38-digit edge. Literal tests cover missing and imprecise declarations, contradictions and overlap. | Independently authored matrix on pinned inputs. |
| SG-R025-AC01 | Two differently named string fields cover valid, missing, wrong-type and out-of-domain cases. Additional controls cover full Boolean and empty domains, isolated and explicitly combined cases, and typed input identity. | Independently reviewed matrix. |
| SG-R026-AC01 | Two workflow fixtures assert exact allowed and rejected transition sets. Undefined states and conflicting claims withhold outcomes. | Independently reviewed matrix. |
| SG-R026-AC02 | The named timeout retains setup, outcome and criterion. Unsupported prose, missing outcomes and conflicting triggers have diagnostic controls. | Independently reviewed matrix and launch observation. |
| SG-R027-AC01 | The component preserves the original and edited drafts, the reviewed outcome and attributed approved case, and a separate untouched draft. Both spec formats and changed pinned locations are exercised. | Original manual integrated review and persisted state demonstration. |
| SG-R028-AC01 | The case links to a known indexed test. Unknown references, non-test artifacts and drafts are rejected. | Durable browsable relationship and reopen verification. |

## Verification

| Reproduction command from the repository root | Result |
|---|---|
| `.venv/Scripts/python.exe -E -s -B -m unittest tests.test_adversarial_rules -v` | 8 passed. Actual ordered inputs, conditions and outcomes exactly matched the fixture tables. Generation repeated identically in both spec formats and with the combined-rule batch reordered. |
| `.venv/Scripts/python.exe -E -s -B -m unittest discover -s tests -v` | 85 discovered, 84 passed, 1 skipped. Disposable 127.0.0.1 listeners ran with permitted escalation. Case listing, approval, runner approval, run and requirement/verdict routes returned the existing 403 denial after valid local authentication. SG-05A, SG-05C and SG-05D regressions and all 16 model-report tests passed. The separate pinned-browser scenario was skipped because `SPECGUARD_TEST_BROWSER` was unset. |
| `.venv/Scripts/python.exe -E -s -B -m unittest discover -s codex-evidence/review -p sg05d_cases.py -v` | All 9 preserved review fixtures passed. |
| Ruff lint and format over `specguard` and the adversarial-rule, local-ingress and static-analysis test files, `node --check specguard/_static/typescript_worker.cjs`, `uv --no-cache --offline lock --check --no-python-downloads --python .venv/Scripts/python.exe`, and `npm.cmd ls --prefix specguard/_static --all` | Passed. An initial wider Ruff probe also found an existing import-order issue in the unchanged `tests/test_generate_model_report.py`. |
| `.venv/Scripts/python.exe -E -s -B experiments/sg04r/validate_documents.py` | Passed. 54 requirements, 68 criteria and all 12 OPEN conditions were preserved. |
| `.venv/Scripts/python.exe -E -s -B -m scripts.generate_model_report` | Passed. Repeated generation produced byte-identical report, metrics and public analytics outputs. |
| `npm.cmd run build --prefix frontend` | Next.js 16.4.6 static export passed. Canonical, public and exported analytics matched byte-for-byte at SHA-256 `ab02fec52db7c36f4c9f071b0f4bb705ce41f83dafbecbf7c15f8be84a8def9f`. Inspection confirmed aggregate-only session metadata and excluded private ledger identifiers, fixture markers, Python rules, analyzer workers and API routes. |
| `git diff --check` | Passed. |

The code and controls are in [adversarial_rules.py](../../specguard/adversarial_rules.py), [domain.py](../../specguard/domain.py), [static_analysis.py](../../specguard/static_analysis.py), [test_adversarial_rules.py](../../tests/test_adversarial_rules.py), and [test_local_ingress.py](../../tests/test_local_ingress.py). Tracking updates are in the [project plan](../../PLANS.md), [evidence index](../EVIDENCE_INDEX.md), [usage ledger](../models/MODEL_USAGE.csv), [model report](../models/MODEL_REPORT.md), [canonical metrics](../models/MODEL_METRICS.json) and [sanitized frontend asset](../../frontend/public/analytics/model-metrics.json).

## Activation and downstream obligations

**D02 OPEN.** The designated reviewer must use an independent oracle covering the exact draft matrix, original analyzer controls, reviewed revision and location scope, deliberate mismatch detection and zero launches. **D12 OPEN.** The composed P0 fixture, 53 original criteria and five scenario walkthroughs still require independent evidence. The remaining D01–D12 restrictions apply, including D08 local authority and relevant D11 persistence. Generation, component review and test association confer no product authority, verdict eligibility or launch authorization. The rule code has no repository execution, provider, runner, network or storage path.

Local Engineering uses the existing Python 3.12 environment and SG-05C/SG-05D controlled fixtures. The generator has no dependency, filesystem or process-state additions. Existing Python/Node static analyzers read fixture bytes as data. Hosted Demo remains a static Next.js export carrying sanitized analytics. The rule engine, case data and review workflow are outside the hosted build, and hosted activation and live Vercel verification were outside this execution.

Downstream work must bind approval to the current persisted rule and case revision, enforce local authority and atomic review writes, reopen drafts and approved cases distinctly, and retain and browse test links within the same audit baseline. Integrate evidence and execution eligibility only after the designated gate proofs. SG-05F was not started.
