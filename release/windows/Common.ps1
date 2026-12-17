Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-ReleaseTool($Name, $HelpText) {
    $command = Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $command) { throw "Missing $Name. $HelpText Reopen PowerShell after installation." }
    $command.Source
}

function Invoke-ReleaseCommand($Executable, [string[]]$Arguments, $Failure) {
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Failure (exit $LASTEXITCODE)" }
}

function Get-ReleaseTools {
    if (-not $IsWindows -or [Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'X64') {
        throw 'This release requires Windows x64.'
    }
    $git = Get-ReleaseTool git.exe 'Install Git for Windows and add it to PATH.'
    $node = Get-ReleaseTool node.exe 'Install Node.js 26.3.0 x64 and add it to PATH.'
    $version = & $node --version
    if ($LASTEXITCODE -ne 0 -or $version -ne 'v26.3.0') { throw 'Use Node.js 26.3.0 x64 for this release.' }
    @{ Git = $git; Node = $node }
}

function Get-ReleaseState($Path) {
    if (-not $Path) {
        if (-not $env:LOCALAPPDATA) { throw 'Pass -StateRoot with a private local directory.' }
        $release = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'release-manifest.json') -Raw | ConvertFrom-Json
        $Path = Join-Path $env:LOCALAPPDATA "SpecGuard/$($release.version)"
    }
    $full = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
    $package = $PSScriptRoot.TrimEnd('\') + '\'
    if (($full.TrimEnd('\') + '\').StartsWith($package, [StringComparison]::OrdinalIgnoreCase) -or
        $full.StartsWith('\\')) {
        throw 'Choose a private local StateRoot outside the extracted package.'
    }
    [IO.Directory]::CreateDirectory($full).FullName
}

function Enter-ReleaseState($State) {
    try {
        [IO.File]::Open((Join-Path $State '.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    } catch [IO.IOException] {
        throw 'The state directory is in use or unavailable. Stop the other SpecGuard setup or launch, or use a different -StateRoot.'
    }
}

function Assert-ReleaseAssets($Node) {
    foreach ($path in @('frontend/out/index.html', 'frontend/out/development-analytics.html',
            'frontend/out/analytics/model-metrics.json', 'specguard/_static/node_modules/typescript/lib/typescript.js',
            'specguard/_static/node_modules/@babel/parser/lib/index.js')) {
        if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot $path) -PathType Leaf)) {
            throw "Missing release file $path. Verify the ZIP checksum and extract the full archive again."
        }
    }
    Invoke-ReleaseCommand $Node @('-e', "require('./specguard/_static/node_modules/typescript'); require('./specguard/_static/node_modules/@babel/parser');") 'Cannot load the shipped syntax tooling. Extract the full ZIP again.'
}
