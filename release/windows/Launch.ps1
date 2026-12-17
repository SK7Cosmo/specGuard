#Requires -Version 7.0
[CmdletBinding(DefaultParameterSetName='Sample')]
param(
    [Parameter(ParameterSetName='Sample')]
    [ValidateSet('Order', 'Loan')]
    [string]$Sample = 'Loan',
    [Parameter(ParameterSetName='Sample')]
    [ValidatePattern('^[a-z0-9][a-z0-9-]{0,47}$')]
    [string]$Workspace = 'first',
    [Parameter(ParameterSetName='Sample')]
    [switch]$Fresh,
    [Parameter(Mandatory, ParameterSetName='Custom')]
    [string]$Profile,
    [Parameter(ParameterSetName='Custom')]
    [string]$GitHubRepository,
    [string]$StateRoot
)
. (Join-Path $PSScriptRoot 'Common.ps1')

if ($Fresh -and $PSBoundParameters.ContainsKey('Workspace')) { throw 'Choose either -Fresh or -Workspace.' }
$tools = Get-ReleaseTools
if ($PSCmdlet.ParameterSetName -eq 'Custom') {
    $customProfile = (Resolve-Path -LiteralPath $Profile).ProviderPath
}
$state = Get-ReleaseState $StateRoot
$lease = Enter-ReleaseState $state
Push-Location -LiteralPath $PSScriptRoot
try {
    $python = Join-Path $state 'app-venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Run Setup.ps1 with the same -StateRoot first.' }
    Assert-ReleaseAssets $tools.Node
    Invoke-ReleaseCommand $python @('-IB', '-c', 'import fastapi, httpx, uvicorn, yaml') 'App environment unavailable. Rerun Setup.ps1 with the same -StateRoot.'
    if ($PSCmdlet.ParameterSetName -eq 'Sample') {
        if ($Sample -eq 'Loan') {
            $loanPython = Join-Path $state 'loan-venv/Scripts/python.exe'
            if (-not (Test-Path -LiteralPath $loanPython -PathType Leaf)) {
                throw 'Loan site-packages is missing. Rerun Setup.ps1 with the same -StateRoot.'
            }
            Invoke-ReleaseCommand $loanPython @('-IB', '-c', 'import pytest, fastapi, pydantic, httpx, uvicorn') 'Loan site-packages unavailable. Rerun Setup.ps1 with the same -StateRoot.'
        }
        if ($Fresh) { $Workspace = [guid]::NewGuid().ToString('N') }
        $profilePath = Invoke-ReleaseCommand $python @('-EsB', '-m', 'release_support', 'workspace',
            $state, $tools.Git, $tools.Node, $Sample, $Workspace) 'Cannot open the sample workspace. Check the setup and state directory.'
        Write-Host "Workspace: $Sample / $Workspace"
        Write-Host "Reopen: .\Launch.ps1 -Sample $Sample -Workspace $Workspace (reuse -StateRoot if specified)"
        if ($Sample -eq 'Loan') { Write-Host "Specification to upload: $(Join-Path $PSScriptRoot 'samples/loan-api-specification.md')" }
    } else {
        $profilePath = $customProfile
    }
    $launchArgs = @('-EsB', '-m', 'specguard', '--synthetic-workflow', $profilePath)
    if ($GitHubRepository) { $launchArgs += @('--github-repository', $GitHubRepository) }
    Invoke-ReleaseCommand $python $launchArgs 'SpecGuard stopped. Check the terminal message and QUICKSTART.md.'
} finally {
    Pop-Location
    $lease.Dispose()
}
