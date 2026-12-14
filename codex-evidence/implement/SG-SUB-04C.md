# Phase 04 | BUILD | SG-SUB-04C | Realistic Loan API Sample and Audit Demonstration Package

## Baseline and handoff

Task `SG-SUB-04C`, session `01a272c7-01be-7481-a3b3-8c69d4712e7f`, December 14, 2026 (Asia/Calcutta). Codex Desktop reported `gpt-6.2-sol` at medium reasoning. This level fits a bounded implementation with pinned-source, application and importer verification. The clean local main, cached origin/main and live GitHub main matched at `6691694e5bc0dfb16868573f404b830322b6adfa` before switching to `feat/sg-sub-04c-loan-api`.

Standalone checkout `build/sg-sub-04c/loan-api` at `3c04a45b9afe098b45c3ca04a758270be8013997`, tree `fc20624f3555aeccc17b4f3d395618b9ecf89709`. The standalone root commit uses the synthetic author `SpecGuard Samples <samples@example.test>`. [Cloneable Git bundle](SG-SUB-04C/loan-api.bundle), SHA-256 `acddd9e4ecea7035ba3f35a8b30cf709dbd4018f8874483ec2691c180b89e891`. To reconstruct, run `git clone codex-evidence/implement/SG-SUB-04C/loan-api.bundle build/sg-sub-04c/loan-api` from SpecGuard if the destination is unoccupied. The original standalone checkout has no remote. Owner review, any push and PR against SpecGuard main, any merge, and any publication of Loan API remain separate Git actions. Suggested PR title **Add the pinned Loan API audit demonstration package**.

Use only the standalone Git clone and [product specification](SG-SUB-04C/loan-api-specification.md) for initial audit input. The clone contains the FastAPI service, ordinary pytest tests, README and a pinned uv lock. There are no acceptance criterion IDs or signal annotations in its files and no precomputed mapping or execution report. The [request inputs and guide](SG-SUB-04C/demo-input-guide.md) are reusable outside that initial intake. The owner-only ground truth is in `build/sg-sub-04c/owner/ground-truth.md`, outside both Git histories and the analyzer's repository input. Retain it locally with the checkpoint.

## Execution

Verified the bundle and cloned the exact commit to the disposable `build/sg-sub-04c/replay`. Windows x64, CPython 3.12.7, Git 2.53.0.windows.2 and uv 0.11.21. Dependencies were first provisioned from PyPI into a dedicated cache; `uv sync --locked --offline --cache-dir ../uv-cache --no-python-downloads` then installed 22 packages in the disposable replay. The test client used FastAPI 0.139.0, Starlette 1.10.0, HTTPX 0.28.1 and pytest 8.4.2. Uvicorn 0.49.0 started the API over Windows loopback and the smoke requests exercised approval, rejection, validation, both numeric discrepancies, the pricing discrepancy, the 50000 maximum and an exact response-body replay on status GET. The listener was confirmed closed afterward. The test suite uses isolated app instances and synthetic fixtures, with no external services. A Windows sandbox probe stalled on the in-process test client. The verified run used the disposable clone in a scoped escalated local command. The suite emitted one deprecation warning for Starlette's HTTPX TestClient backend.

From the disposable clone, the executed command was:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
.venv/Scripts/python.exe -B -m pytest -q --tb=short --junitxml=../../../codex-evidence/implement/SG-SUB-04C/loan-api-junit.xml
```

To regenerate from any clean clone at the same commit, provision with `uv sync --locked`, set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` and run `uv run --locked --no-sync python -B -m pytest -q --tb=short --junitxml=loan-api-junit.xml` from its root. The Windows run returned exit 1 with **31 passed, 3 failed, 0 skipped, 0 errors**. The three planned failures were the approval at score 679, the rejection at exactly 40 percent debt-to-income, and the 37-month loan returning 6.50 instead of 7.75. Each failure was a genuine assertion mismatch. The raw XML is retained locally at `build/sg-sub-04c/loan-api-junit.raw.xml`. For the portable [JUnit artifact](SG-SUB-04C/loan-api-junit.xml), only the machine hostname attribute was removed, without altering test identities, outcomes, times or failure details.

| Optional import binding | Value |
| --- | --- |
| Report SHA-256 / `report_origins` key | `f20998bea3955ed4dceb326c93c5d5c8295209351cfb4469a8c306f188df6aac` |
| `commit` | `3c04a45b9afe098b45c3ca04a758270be8013997` |
| `specification_digest` | `b7466bc2f406e1ba82585b42de3f13146816f3f01532acaa57b4c66dbf0942ee` |
| `acquisition_reference` | `SG-SUB-04C Windows pinned pytest replay` |

## SpecGuard compatibility and limits

The [focused verifier](SG-SUB-04C/verify_compatibility.py) ran against the reconstructed clone. It pinned the Git snapshot, ingested six Markdown requirements and 13 criteria, indexed 23 source and test artifacts, and surfaced zero exact-ID candidates. Static coverage was partial because `.python-version` is unsupported as source. Existing exact-ID discovery does not infer semantic relationships on this unannotated repository. The pinned artifact inventory supports manual links and optional AI-assisted trace review. The confirmed amount and email rule probes generated nine drafts. The email out-of-domain variation was marked inapplicable because this rule probe supplies no allowed-value set. This probe seeds neither the primary audit nor its trace mappings.

The controlled evidence importer accepted the optional XML with matched origin and all 34 identities retained. The report was imported only into the disposable in-memory check. No main demonstration audit was opened. The guest invocation shape was accepted, and the [native runner handoff](SG-SUB-04C/native-runner-handoff.md) supplies the pinned environment, exit interpretation and bindings for SG-SUB-04C.1. The pinned pytest run establishes repository-test behavior. The native runner, approved generated-case execution, and live AI-assisted audit remain unexercised for this sample. Local Engineering compatibility was checked at the component boundaries. The static Hosted Demo profile was not deployed or exercised. Package work does not change SpecGuard runtime, approved product requirements or activation gates. No live AI request was made.

From SpecGuard's root, with existing dependencies installed:

```powershell
$env:PYTHONPATH = $PWD.Path
.venv/Scripts/python.exe -B codex-evidence/implement/SG-SUB-04C/verify_compatibility.py build/sg-sub-04c/replay (Get-Command git.exe).Source
.venv/Scripts/python.exe -B -m unittest tests.test_specification tests.test_static_analysis tests.test_evidence_vault
.venv/Scripts/python.exe -B -m unittest discover -s tests -p test_generate_model_report.py
.venv/Scripts/python.exe -B -m scripts.generate_model_report
```

The focused SpecGuard component suite passed 50 tests. Model-report validation passed 17 tests. Accounting artifacts updated are the lifecycle registry, model usage ledger, regenerated Markdown report and both metrics copies. The evidence index links this record and the package.
