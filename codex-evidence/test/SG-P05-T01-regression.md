# SG-P05-T01 regression and boundary record

## Environment and reproducibility

Ran the pinned source at `654d3434063db59679323947262f52ef6b6fbc44` from the ignored disposable copy `build/sg-p05-t01-01a265cc/source`. The repository workspace started clean. Windows used Python 3.12.7, SQLite 3.45.3, OpenSSL 3.0.15, Git 2.53.0.windows.2, Node 26.3.0, Next.js 16.4.6, TypeScript 5.9.3, Babel parser 7.29.15, Playwright 1.65.2 and Chromium 158.0.8127.108. Existing installed dependencies were reused. The test setup used ordinary-user Windows IPC, private temporary SQLite/WAL, file-only Git and IPv4 loopback. Provider and GitHub credential variables and ambient HTTP proxies were cleared for test children. Next telemetry was disabled. Browser probes blocked external requests.

| Frozen input | LF-normalized SHA-256 |
| --- | --- |
| `uv.lock` | `ea94755157a3d9379e6e8a6ef965176458063f331db967fe26200fe2d80055aa` |
| `frontend/package-lock.json` | `3208861f9edc84cc8772d59beb078af439086b4d3330c248f310a6105e673b17` |
| `specguard/_static/package-lock.json` | `fb02b44348af2eefd40d0734eb5326278509f90c21af34d828f6cd6bc7431b78` |
| `docs/REQUIREMENTS.yaml` | `9d399e0068278a02404707a3de040cc9f18d73479f3421ea7e52544efc21a877` |
| `docs/TEST_PLAN.md` | `ab862b54d3bf41ea6452387c7c1bb1fb7275aa5ab4d1835e32f8ee3134241be2` |
| [G8 fixture/oracle manifest](../implement/SG-05I-G8-fixture-oracles.json) | `2d23df291db4aa1016a4b3fc8c577aad949e7c7a3ace2947dee5a2030e4d820c` |

Set `SPECGUARD_TEST_BROWSER` and `SPECGUARD_WORKSPACE_BROWSER` to the approved Chromium path. The run also set `SPECGUARD_TEST_BROWSER_VERSION=158.0.8127.108`. In the commands below, `python` refers to the existing Python 3.12 environment. The new [browser driver](sg_p05_t01_browser.py) also records the per-run synthetic Git commit and catalog digest. Preserved fixture drivers generate some commit IDs and temporary locations at run time and verify them within the corresponding oracle.

## Commands and results

```powershell
python -u -E -s -B -m unittest discover -s tests -v
npm.cmd test --prefix frontend
node specguard/_static/node_modules/typescript/lib/tsc.js --noEmit --allowJs --checkJs --strict --target ES2022 --module NodeNext --moduleResolution NodeNext --lib ES2022,DOM,DOM.Iterable frontend/components/workflow.mjs frontend/components/controlled-client.mjs frontend/components/local-client.mjs frontend/components/github-client.mjs
# Run the three commands below from frontend.
node build.mjs local
node build.mjs hosted
node build.mjs controlled
# Run from the disposable source root.
python -B codex-evidence/implement/sg05i_g8_verify.py --exports
python -u -E -s -B codex-evidence/test/sg_p05_t01_browser.py --output ../state/browser
python -B experiments/sg04r/validate_documents.py
```

Python discovery passed **289/289** in 398.568 seconds with zero failures or skips. It includes 23 Chromium test methods and 19 GitHub checks (16 Insights methods, including two browser methods, plus three G10 proof guards). See the [sanitized result for each method](SG-P05-T01-test-results.csv). The three builds and strict client types passed. Frontend unit tests passed **6/6**, zero skips.

Each export had 15 files and nine resolved index resources. The frozen G8 verifier joined all 58 original G8 identities, found zero hits for 168 protected markers in Hosted Demo and matched the baseline canonical, mirror and export metrics SHA-256 `0552d1490046d04f7e3737c62d73006a2b48fbe4781e724449745774ba88b73e`. A second case-insensitive scan found zero hits for 120 historical fixture values and seven Hosted or five Controlled boundary markers across all 15 files in each export. A static loopback server and Chromium tested desktop, tablet, mobile and keyboard in Hosted Demo. Vercel service behavior and public deployment remain unverified.

The SG-04R validator confirmed normative bytes, 54 requirements, 68 mappings, five MVP scenarios and 12 open conditions. It checked 432 local links on the baseline and 441 after the updates. An additional check resolved 84 links in the new evidence pages and confirmed all 73 original mappings and 310 sanitized method outcomes. Scoped Ruff and `git diff --check` passed.

The archive's newline conversion required restoring the exact committed normative files in scratch. Two historical SG-04D receipts were copied from the original workspace after matching the authoritative historical hashes. An initial named-driver loop unpacked two method selectors incorrectly in PowerShell. The corrected explicit G4A invocation produced the recorded results. The initial browser probe omitted the launcher-equivalent offline GitHub service. The corrected probe exercised GitHub's disabled state and finished with zero page errors and zero external browser requests. Raw attempts and test logs remain in the ignored scratch location.

`python -B -m scripts.generate_model_report` validated 92 execution rows. `python -E -s -B -m unittest discover -s tests -p test_generate_model_report.py -v` passed **16/16** on the updated ledger. The targeted Hosted Demo rebuild with `node build.mjs hosted` passed on the regenerated public metrics. The export, public mirror and canonical report metrics matched SHA-256 `6b354a8149bd5f3145ee9d590b7a9fea3772682617138e8afe2e6ec51bb50e54`. The refreshed export resolved nine resources across 15 files and contained zero matches for 245 private identifiers and nine boundary markers.

### Preserved independent drivers

These checks replay independent-authored oracles. T02 is the independent review of the integrated evidence.

```powershell
python -u -E -s -B codex-evidence/review/sg05i_g4a_checks.py -v IndependentChecks.test_combined_rules_and_inapplicable_diagnostics_through_product IndependentChecks.test_independent_mvp04_origin_conflict_and_scope_export IndependentChecks.test_independent_mvp05_case_links_to_three_mapped_failures
python -u -E -s -B codex-evidence/review/sg05i_g4a_checks.py -v IndependentBrowserChecks.test_original_local_ui_export_shape_and_inert_content IndependentChecks.test_nested_history_does_not_present_tampered_evidence_as_intact
python -u -E -s -B codex-evidence/review/sg05i_g4c_checks.py -v
python -u -E -s -B codex-evidence/review/sg05i_g5c2_checks.py -v
python -u -E -s -B codex-evidence/review/sg05i_g5c3_checks.py -v
python -u -E -s -B codex-evidence/review/sg05i_g6c_checks.py -v
python -u -E -s -B codex-evidence/review/sg05i_g8c3_checkout.py -v
python -u -E -s -B codex-evidence/review/sg05i_g9f5_checks.py -v BrowserClosure G4ARollback.test_corrected_transaction_and_sink_oracle
```

G4A **5/5**, G4C **3/3**, G5C2 **6/6**, G5C3 **1/1**, G6C **3/3** and G9F5 **3/3**, zero skips. The G8C3 standalone driver passed three corrected checkout modes and the expected historical refusal without attributes. G9F5 confirmed one terminal receipt after each interrupted report import, two exact replays, unchanged earlier evidence and changed-source denial. The original G4A whole-operation-table equality assertion, the archived G9 failures, and the G5/G11 historical replay discrepancies remain recorded with their existing classifications. [G9F5 reconciliation](../review/SG-05I-G9F5.md) · [G11 regression and replay](../verify/SG-05I-G11.md#regression-and-replay)

## Security and profile boundaries

| Boundary | Controlled evidence |
| --- | --- |
| Local authority and session | The IPv4 loopback ingress rejected protected reads and writes with missing, invalid, expired or revoked session proof, and handled origin and host restrictions before protected data disclosure or state changes. Fresh session and restart browser controls recovered. |
| Input, revision and write integrity | Protected upload tests exercised malformed/over-limit specifications and JUnit, stale selection and replay, and unavailable pins. Recovery replay preserved existing exports and links across interrupted or rejected commits. Exact retry converged on one terminal receipt. Changed-source retry returned 409. |
| Evidence and leakage | Reviewed evidence kept baseline, case and test references. Foreign, unproven, unrelated, conflicting and integrity-failed evidence stayed subject to the applicable admissibility rules. Synthetic secret, raw diagnostic and protected marker checks passed in their inspected sink scope. Native process observation and physical provider and runner sink proof remain outstanding. |
| AI and runner | Consent checks used inert adapters and controlled bodies and kept suggestions inferred with reviewed provenance. Unauthorized, stale and replayed attempts did not gain new consent. Disabled runner controls and protected denials remained in effect. Zero live Groq dispatches and zero runner or guest workloads. |
| GitHub | The default Local Engineering profile displayed the disabled state and mock-backed regression covered read-only projection, authority before transport, cache/refresh and safe errors. A browser context observed zero external requests in the default profile. The historical G10 live receipt stays within its original authorization. |
| Hosted Demo | Local-only routes, fixture identifiers and credentials were absent in tested static bytes. Chromium exercised the static metadata and stage navigation. No protected audit payload or live audit API was served by the static fixture. |
