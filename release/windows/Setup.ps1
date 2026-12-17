#Requires -Version 7.0
[CmdletBinding()]
param(
    [string]$PythonPath,
    [string]$StateRoot,
    [switch]$Offline,
    [string]$CacheDirectory
)
. (Join-Path $PSScriptRoot 'Common.ps1')

$tools = Get-ReleaseTools
$uv = Get-ReleaseTool uv.exe 'Install uv for Windows and add it to PATH.'
$versionCheck = "import sys, struct; ok = sys.implementation.name == 'cpython' and sys.version_info[:3] == (3,12,7) and struct.calcsize('P') == 8; sys.exit(1) if not ok else print(sys._base_executable)"
$candidates = @()
if ($PythonPath) {
    $candidates += @{ Path = (Resolve-Path -LiteralPath $PythonPath).ProviderPath; Arguments = @() }
} else {
    $python = Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($python) {
        $candidates += @{ Path = $python.Source; Arguments = @() }
    }
    if ($launcher) {
        $candidates += @{ Path = $launcher.Source; Arguments = @('-3.12') }
    }
}
if (-not $candidates.Count) { throw 'Missing python.exe. Install CPython 3.12.7 x64 or pass -PythonPath to its python.exe.' }
$basePython = $null
foreach ($candidate in $candidates) {
    $pythonArgs = $candidate.Arguments
    $resolved = & $candidate.Path @pythonArgs -IB -c $versionCheck 2>$null
    if ($LASTEXITCODE -eq 0 -and $resolved -and (Test-Path -LiteralPath $resolved -PathType Leaf)) {
        $basePython = $resolved
        break
    }
}
if (-not $basePython) { throw 'Install CPython 3.12.7 x64 and pass -PythonPath to its python.exe if needed.' }

$state = Get-ReleaseState $StateRoot
if ($CacheDirectory) {
    $CacheDirectory = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($CacheDirectory)
}
$lease = Enter-ReleaseState $state
$savedEnvironment = $env:UV_PROJECT_ENVIRONMENT
$savedGroups = $env:UV_NO_DEV
Push-Location -LiteralPath $PSScriptRoot
try {
    Assert-ReleaseAssets $tools.Node
    Invoke-ReleaseCommand $basePython @('-EsB', '-m', 'release_support', 'prepare', $state, $tools.Git, $tools.Node) 'Sample preparation failed.'
    $sync = @('sync', '--locked', '--no-python-downloads', '--no-managed-python', '--no-config',
        '--no-build', '--link-mode', 'copy', '--python', $basePython)
    if ($Offline) { $sync += '--offline' }
    if ($CacheDirectory) { $sync += @('--cache-dir', $CacheDirectory) }
    $env:UV_PROJECT_ENVIRONMENT = Join-Path $state 'app-venv'
    Invoke-ReleaseCommand $uv ($sync + @('--project', $PSScriptRoot, '--no-default-groups')) 'App setup failed. Check access to PyPI or use a fully populated uv cache, then rerun Setup.ps1.'
    $env:UV_PROJECT_ENVIRONMENT = Join-Path $state 'loan-venv'
    $env:UV_NO_DEV = $null
    Invoke-ReleaseCommand $uv ($sync + @('--project', (Join-Path $state 'inputs/loan-lock'), '--group', 'dev')) 'Loan setup failed. Check access to PyPI or use a fully populated uv cache, then rerun Setup.ps1.'
    Invoke-ReleaseCommand (Join-Path $state 'app-venv/Scripts/python.exe') @('-IB', '-c', 'import fastapi, httpx, uvicorn, yaml') 'App dependency check failed.'
    Invoke-ReleaseCommand (Join-Path $state 'loan-venv/Scripts/python.exe') @('-IB', '-c', 'import pytest, fastapi, pydantic, httpx, uvicorn') 'Loan dependency check failed.'
    Write-Host "Setup complete. State directory: $state"
    Write-Host 'Run .\Launch.ps1 -Sample Loan or .\Launch.ps1 -Sample Order. Reuse -StateRoot if specified.'
} finally {
    $env:UV_PROJECT_ENVIRONMENT = $savedEnvironment
    $env:UV_NO_DEV = $savedGroups
    Pop-Location
    $lease.Dispose()
}
