# SG-05H-B02F-R reproduction

Use an ignored fresh directory in the controlled checkout. The reconstruction checks the immutable B01 and B02F evidence inventories and extracts the exact commits into disposable directories. The initial run included `--check-opening-records` before appending the review and advancing shared metadata. The reconstruction log retains that check. [Closure receipt](../SG-05H-B02F-R.md) · [Attachment hashes](SHA256SUMS)

From the repository root, use Windows PowerShell with Python 3.12.7, SQLite 3.45.3 and Git 2.53.0.windows.2.

```powershell
$repo = (Get-Location).Path
$impl = Join-Path $repo 'codex-evidence/implement'
$review = Join-Path $impl 'SG-05H-B02F-R'
$packet = Join-Path $impl 'SG-05H-B02F'
$scratch = Join-Path $repo 'build/sg-05h-b02f-r-replay'
python -I -B (Join-Path $review 'reconstruct.py') $scratch
Set-Location (Join-Path $scratch 'candidate')
$env:TEMP = $scratch
$env:TMP = $scratch
$env:GIT_DIR = Join-Path $scratch 'objects.git'
$env:GIT_CONFIG_NOSYSTEM = '1'
$env:GIT_CONFIG_GLOBAL = 'NUL'
python -I -B codex-evidence/implement/SG-05H-B01A-R3/verify_overlay.py .
python -I -B codex-evidence/implement/SG-05H-B01B-R3-audit.py .
Remove-Item Env:GIT_DIR
$env:SG_B01_CASE_OBSERVATIONS = Join-Path $scratch 'observations.jsonl'
$env:SG_B02F_TRANSITIONS = Join-Path $scratch 'transitions.jsonl'
python -E -s -B -m unittest discover -s tests -p 'test_runner_v2*.py' -v
Remove-Item Env:SG_B01_CASE_OBSERVATIONS,Env:SG_B02F_TRANSITIONS
python -E -s -B -m unittest discover -s tests -p 'test_runner.py' -v
python -I -B (Join-Path $packet 'verify_evidence.py') . (Join-Path $scratch 'observations.jsonl') (Join-Path $scratch 'transitions.jsonl') (Join-Path $impl 'SG-05H-B01-build/candidate-cases.jsonl') (Join-Path $impl 'SG-05H-B02/verify_observations.py')
python -I -B (Join-Path $packet 'negative_controls.py') .
python -I -B (Join-Path $review 'audit.py') . $scratch $impl
python -E -s -B -m unittest discover -s tests -p 'test_generate_model_report.py' -v
```

For ledger validation, run `python -E -s -B -m scripts.generate_model_report` from the verified archive with `--input` and `--registry` pointing to the updated shared ledger and lifecycle registry. Use `--output`, `--json-output` and `--frontend-json-output` to write disposable outputs before placing the validated files in their shared destinations. The report test suite passed all 16 tests. [Generation](model-report-generation.txt) · [Tests](model-report-tests.txt)

The focused run emitted observation and transition files byte-identical to the retained B02F files. The closure inventory links their hashes through the audit transcript. [Exact retained observations](../SG-05H-B02F/candidate-cases.jsonl) · [Exact retained transitions](../SG-05H-B02F/transitions.jsonl) · [Rerun byte comparison and boundary audit](independent-audit.txt)
