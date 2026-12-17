# Phase 06 | DEBUG & IMPROVE | SG-SUB-04C.3-20261217-01 | Native Runner Log Download

The sole material SG-SUB-04C.2 finding was a missing process log download in the selected native run panel. Evidence Vault now offers **Download Process Log** beside the existing report actions whenever that run has retained log text. It downloads the exact protected view's UTF-8 log text as `<run-id>-process.log`. A run with a log can export it even when no JUnit was admitted. A terminal run without retained text shows that state and offers no log download. Native execution, evidence storage and authorization use the existing interfaces. [Independent finding](../test/SG-SUB-04C.2.md)

The uncommitted candidate is on `feat/sg-sub-04c1-native-runner` over `c38d5d69ef46bd0cb0f6a92796143a0811ceb976`. Against the reviewed 14-file implementation inventory, the only changed product and test files are `frontend/components/NativeExecution.jsx` and `tests/test_native_loan.py`. The replacement inventory hashes the candidate working-tree bytes. Its SHA-256 is `e025b53e2d043cd64980c2afb84ee8d61e978c9a066dd3e6e4c32cd9c69a0737`. The prior implementation inventory and independent review artifacts remain available as historical evidence. [Candidate inventory](SG-SUB-04C.3/implementation.sha256) · [Reviewed inventory](../implement/SG-SUB-04C.1/implementation.sha256)

Task `SG-SUB-04C.3` is P06 / `debug_improve` / `remediation`. Execution `SG-SUB-04C.3-20261217-01` ran in Desktop session `01a272db-a80a-7802-9e93-25b6e0201344` on December 17, 2026, Asia/Calcutta. Desktop reported `gpt-6.2-sol` with medium reasoning. The active session was reused for the bounded UI change and protected browser replay. Desktop preserved the manually selected chat title. [Usage ledger](../models/MODEL_USAGE.csv)

## Focused verification

Chrome and Playwright exercised the built Local Engineering UI at 390 px through the protected loopback app. One pinned Loan suite run supplied JUnit and its process log. A second real worker attempt used an empty dependency directory and supplied a distinct process log without JUnit. The test read both receipts independently through the existing protected view and downloaded the first log, the second log, and the first log again. Each filename contained its selected run ID and each file matched the UTF-8 bytes of that run's stored log. The test also checked the displayed log, the missing-log action state during execution, the original JUnit download and native report link. This replay passed in 25.552 seconds.

The eight frontend checks and 18 evidence-vault tests passed. The existing case and verdict findings from SG-SUB-04C.2 were reused. The catalog hash mismatch and revision-approval retry were outside this remediation. Historical isolated-runner qualification remains open. [Native browser regression](../../tests/test_native_loan.py)

The Local Engineering, Controlled and Hosted Demo builds passed with `npm run build`, `npm run build:controlled` and `npm run build:hosted`. The Hosted Demo export matched the generated model metrics. Report generation validated the new ledger row, all 17 report-generator tests passed, and `git diff --check` passed. The lifecycle registry, evidence index, usage ledger, report and both metrics copies record this checkpoint. The independent review Markdown, JUnit and replay receipt retain their original SHA-256 values.

The two focused Chrome profile checks passed. The Controlled fixture completed evidence review and export, and Hosted Demo showed native execution as unavailable without sending audit API requests. No material defect was observed in the remediation. The candidate is ready for focused independent closure.

With the owner-provisioned Loan sample and Chrome environment variables set as in SG-SUB-04C.1, replay the check from the repository root.

```powershell
$env:PYTHONPATH = 'tests'
.\.venv\Scripts\python.exe -B -m unittest -v test_native_loan.NativeLoanBrowserTests.test_local_execution_from_evidence_vault
```
