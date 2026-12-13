# SG-05H-B02F2 independent closure handoff

Review **B02-04 only** on candidate `a56d26db3f806a5f451b2d6a7663ecba2bb2c628`, tree `76cedc65f83e24cc5d15944f828588f2008ea5ef`, direct child of reviewed `da556bb0a5369b3e2e3a9dd64b52109488bd69a4`. The sole source change is `tests/test_runner_v2_fixture.py`. Record the owner's reviewer designation, actual session and independence from the governing contract, critical oracle authors and candidate authors, including current author session `01a26d54-7a7e-7390-9d95-3b8e3c63e8db`. Carry forward B02-01 through B02-03 and the prior dual-role disposition at their recorded scope. [Candidate bundle](candidate.bundle) · [Digest pins](candidate-pins.json) · [Attachment inventory](SHA256SUMS) · [Prior independent receipt](../SG-05H-B02F-R.md)

For each of the frozen writer and link-count cases, confirm that the unchanged approved setup reaches a matching READY and accepted START, and that the attempt enters collection in `executed` state. Confirm that its sole changed fact reaches the real modeled predicate and returns a sanitized `guest-confinement` denial with zero collections, no stage, and unchanged complete evidence rows and prior history on reopen. The unchanged matched companion collects. Suppressing each predicate only in collection must accept one modeled collection and fail that case's denial assertion. [Frozen cases](../SG-05H-B01A-R2/inventory-authority.json) · [Collection clause](../../../docs/adr/SG-P06-R04C-runner-contract.md#guest-privilege-and-filesystem) · [Traces](transitions.jsonl) · [Negative controls](negative-controls.txt)

From the workspace root, verify the inventory and reconstruct into a fresh ignored directory. The verifier chains the two historical bundles before binding the new bundle, commit, tree, archive and selected file bytes. This uses test-local identities, a fake clock and disposable SQLite with Windows Python 3.12.7 and Git 2.53.0.windows.2.

```powershell
$repo = (Get-Location).Path
$impl = Join-Path $repo 'codex-evidence/implement'
$packet = Join-Path $impl 'SG-05H-B02F2'
$work = Join-Path $repo 'build/sg-05h-b02f2-independent'
Get-Content (Join-Path $packet 'SHA256SUMS') | ForEach-Object {
    $expected, $file = $_ -split '  ', 2
    if ((Get-FileHash -LiteralPath (Join-Path $packet $file)).Hash -ne $expected) { throw $file }
}
python -I -B (Join-Path $packet 'verify.py') reconstruct $work
if ($LASTEXITCODE -ne 0) { throw 'Candidate reconstruction failed' }
Set-Location (Join-Path $work 'revised')
$env:TEMP = $work
$env:TMP = $work
$env:SG_B01_CASE_OBSERVATIONS = Join-Path $work 'observations.jsonl'
$env:SG_B02F_TRANSITIONS = Join-Path $work 'transitions.jsonl'
python -E -s -B -m unittest discover -s tests -p 'test_runner_v2*.py' -v
$fixtureStatus = $LASTEXITCODE
Remove-Item Env:SG_B01_CASE_OBSERVATIONS,Env:SG_B02F_TRANSITIONS
if ($fixtureStatus -ne 0) { throw 'Fixture suite failed' }
python -I -B (Join-Path $packet 'verify.py') compare (Join-Path $work 'observations.jsonl') (Join-Path $work 'transitions.jsonl')
if ($LASTEXITCODE -ne 0) { throw 'Evidence comparison failed' }
python -I -B (Join-Path $packet 'negative_controls.py') .
if ($LASTEXITCODE -ne 0) { throw 'Targeted negative controls failed' }
python -E -s -B -m unittest discover -s tests -p 'test_runner.py' -v
```

Return a digest-bound B02-04 collection disposition. Product and browser verification remain open. Fixture approval and controlled disabled-component PR readiness await independent disposition. Native execution stays disabled, and D01–D12 stay OPEN. [Implementation record](../SG-05H-B02F2.md) · [Carried verification limits](../SG-05H-B02F-R.md#reproduction-and-carried-limits)
