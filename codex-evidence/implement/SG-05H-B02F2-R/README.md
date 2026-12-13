# SG-05H-B02F2-R reproduction

Use Windows PowerShell in the workspace and a fresh ignored `build/` directory. Verify the 18 B02F2 attachment hashes against `SHA256SUMS`, then follow the reconstruction in the author handoff. The bundle chain uses shared Git objects as a read-only alternate and stores the three candidate archives and detached objects under the scratch directory. The reconstructed `candidate/` directory is the reviewed B02F baseline and `revised/` is B02F2. [Author handoff](../SG-05H-B02F2/REVIEW.md) · [Reconstruction log](identity.txt)

Run the applicable fixtures and compare both archives from the workspace root after reconstruction. The commands inherit the managed sandbox and use disposable SQLite, fake clocks and synthetic evidence. The reviewer audit observes the candidate methods in process, and its two mutations affect only the selected collection call. It opens SQLite read-only for direct row comparison, including after the fixture has closed. Use fresh audit paths for each replay.

```powershell
$repo = (Get-Location).Path
$work = (Resolve-Path 'build/sg-05h-b02f2-r-01').Path
$impl = "$repo/codex-evidence/implement"
$review = "$impl/SG-05H-B02F2-R"
$env:TEMP = $work
$env:TMP = $work
$env:GIT_CONFIG_NOSYSTEM = '1'
$env:GIT_CONFIG_GLOBAL = 'NUL'
$env:GIT_TERMINAL_PROMPT = '0'
foreach ($archive in 'candidate','revised') {
    Set-Location "$work/$archive"
    $env:SG_B01_CASE_OBSERVATIONS = "$work/$archive-observations.jsonl"
    $env:SG_B02F_TRANSITIONS = "$work/$archive-transitions.jsonl"
    python -E -s -B -m unittest discover -s tests -p 'test_runner_v2*.py' -v
    if ($LASTEXITCODE) { throw "$archive fixture suite failed" }
}
Remove-Item Env:SG_B01_CASE_OBSERVATIONS,Env:SG_B02F_TRANSITIONS
$pairs = @(
    @("$work/candidate-observations.jsonl", "$impl/SG-05H-B02F/candidate-cases.jsonl"),
    @("$work/candidate-transitions.jsonl", "$impl/SG-05H-B02F/transitions.jsonl"),
    @("$work/revised-observations.jsonl", "$work/candidate-observations.jsonl"),
    @("$work/revised-transitions.jsonl", "$impl/SG-05H-B02F2/transitions.jsonl")
)
foreach ($pair in $pairs) {
    if ((Get-FileHash -LiteralPath $pair[0]).Hash -ne (Get-FileHash -LiteralPath $pair[1]).Hash) { throw $pair[0] }
}
python -I -B "$impl/SG-05H-B02F2/verify.py" compare "$work/revised-observations.jsonl" "$work/revised-transitions.jsonl"
python -I -B "$impl/SG-05H-B02F/verify_evidence.py" . "$work/revised-observations.jsonl" "$work/revised-transitions.jsonl" "$impl/SG-05H-B01-build/candidate-cases.jsonl" "$impl/SG-05H-B02/verify_observations.py"
python -I -B "$review/collection_audit.py" . $work
python -I -B "$impl/SG-05H-B02F2/negative_controls.py" .
python -I -B "$impl/SG-05H-B02F/negative_controls.py" .
python -E -s -B -m unittest discover -s tests -p 'test_runner.py' -v
```

In `revised/`, set `GIT_DIR` to the reconstructed `objects.git` for the two oracle checks. Clear it before further commands. Verify `historical-files.sha256` from the workspace root by checking the hash and repository-relative path on every line. [Comparison](comparison.txt) · [Independent collection audit](collection-audit.txt) · [Historical hashes](historical-files.sha256)

```powershell
$env:GIT_DIR = "$work/objects.git"
$env:GIT_NO_LAZY_FETCH = '1'
$env:GIT_NO_REPLACE_OBJECTS = '1'
python -I -B codex-evidence/implement/SG-05H-B01A-R3/verify_overlay.py .
python -I -B codex-evidence/implement/SG-05H-B01B-R3-audit.py .
Remove-Item Env:GIT_DIR
python -E -s -B -m unittest discover -s tests -p 'test_generate_model_report.py' -v
python -E -s -B -m scripts.generate_model_report --input "$repo/codex-evidence/models/MODEL_USAGE.csv" --registry "$repo/codex-evidence/models/LIFECYCLE_REGISTRY.yaml" --output "$work/MODEL_REPORT.md" --json-output "$work/MODEL_METRICS.json" --frontend-json-output "$work/frontend-model-metrics.json"
```

The retained transitions in the author packet reproduce exactly. This review retains the independent guard and SQL transcript, comparison and test logs, and a hash inventory of the review attachments. [Frozen candidate transitions](../SG-05H-B02F2/transitions.jsonl) · [Attachment inventory](SHA256SUMS)
