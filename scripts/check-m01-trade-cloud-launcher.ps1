[CmdletBinding()]
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$RunLabel = 'launcher')

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$report = Join-Path $root 'reports/local/m01-trade-cloud-shipping/candidate'
$build = Get-Content -LiteralPath (Join-Path $report 'build.json') -Raw | ConvertFrom-Json
$verified = Get-Content -LiteralPath (Join-Path $report 'radeon/verified.json') -Raw | ConvertFrom-Json
$archive = Join-Path $build.archive 'Windows'
$gameName = 'Sanctuary/Binaries/Win64/Sanctuary-Win64-Shipping.exe'
if (!$verified.startup_and_render_passed -or $verified.binary -ne $build.game_sha256 -or
    (Get-FileHash -LiteralPath (Join-Path $archive $gameName)).Hash -ne $build.game_sha256 -or
    (Get-FileHash -LiteralPath (Join-Path $archive 'Sanctuary.exe')).Hash -ne $build.bootstrap_sha256) {
    throw 'Use the exact archive that passed the Shipping render checks.'
}

$output = Join-Path $report $RunLabel
$fixture = Join-Path $output 'checkout with spaces'
$caller = Join-Path $output 'unrelated working directory'
$launcher = Join-Path $fixture 'scripts/launch-m01-trade-clouds.ps1'
$package = Join-Path $fixture '.local/package-TradeCloudShipping-candidate/Windows'
if (Test-Path -LiteralPath $output) { throw 'Use an unused test run label.' }
New-Item -ItemType Directory -Path (Split-Path -Parent $launcher), $caller | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'launch-m01-trade-clouds.ps1') -Destination $launcher
$observer = @{ Plan = $null; Bootstrap = $null; RunGame = $true }

# Use the real launch plan. Own only the test child and keep this automated QA quiet and hidden.
function Start-Process {
    param([string]$FilePath, [string]$WorkingDirectory, [string]$ArgumentList, [string]$WindowStyle)
    $observer.Plan = @{ Path = $FilePath; WorkingDirectory = $WorkingDirectory; Args = $ArgumentList; Style = $WindowStyle }
    if ($observer.RunGame) {
        $observer.Bootstrap = Microsoft.PowerShell.Management\Start-Process -FilePath $FilePath `
            -WorkingDirectory $WorkingDirectory -ArgumentList "$ArgumentList -NoSound" -WindowStyle Hidden -PassThru
    }
}

function Test-Preset([string]$Preset, [string]$Map) {
    $child = $null
    $observer.Bootstrap = $null
    try {
        & $launcher -Morning:($Preset -eq 'morning')
        $profile = (Join-Path $fixture ".local/TradeCloudShipping-user/$Preset").Replace('\', '/') + '/'
        $config = Join-Path $profile 'Saved/Config/Windows/Engine.ini'
        $expectedMap = "GameDefaultMap=/Game/GeneratedLocal/Maps/$Map.$Map"
        $userArg = '-UserDir="' + $profile + '"'
        $plan = $observer.Plan
        if ($plan.Style -ne 'Normal' -or $plan.Path -ne (Join-Path $package 'Sanctuary.exe') -or
            $plan.WorkingDirectory -ne $package -or !$plan.Args.Contains($userArg) -or
            $plan.Args -notmatch '(^| )-NoTraceServer( |$)' -or $plan.Args -match '(^| )-NoSound( |$)' -or
            !(Get-Content -LiteralPath $config).Contains($expectedMap)) { throw "The visible $Preset launch plan differs." }
        $deadline = [DateTime]::UtcNow.AddSeconds(15)
        do {
            $record = @(Get-CimInstance Win32_Process -Filter "ParentProcessId = $($observer.Bootstrap.Id)" |
                Where-Object { $_.ExecutablePath -in @((Join-Path $archive $gameName), (Join-Path $package $gameName)) })
            if ($record.Count -gt 1) { throw 'The launcher spawned multiple Shipping children.' }
            if ($record.Count -eq 1) { $child = Get-Process -Id $record[0].ProcessId; break }
            Start-Sleep -Milliseconds 250
        } while ([DateTime]::UtcNow -lt $deadline)
        if (!$child -or !$record[0].CommandLine.Contains($userArg)) { throw 'The bootstrap did not forward the quoted profile.' }

        $rows = @()
        $samples = 0
        $deadline = [DateTime]::UtcNow.AddSeconds(7)
        $owned = "($($observer.Bootstrap.Id)|$($child.Id))"
        while ([DateTime]::UtcNow -lt $deadline) {
            $snapshot = & netstat.exe -ano
            if ($LASTEXITCODE -ne 0) { throw 'Read-only socket observation failed.' }
            $rows += @($snapshot | Where-Object { $_ -match "^\s*(TCP|UDP)\s+.*\s+$owned\s*$" })
            $samples++
            Start-Sleep -Milliseconds 300
        }
        $child.Refresh()
        if ($child.HasExited -or !$child.Responding -or $rows.Count -or $samples -lt 5) {
            throw "The $Preset child stopped responding or a sampled process socket was observed."
        }
        return @{ config = $config; bootstrap_pid = $observer.Bootstrap.Id; game_pid = $child.Id;
            game_process_path = $record[0].ExecutablePath; map_setting = $expectedMap; responding = $true;
            owned_socket_snapshots = $samples; owned_socket_rows = @($rows | Sort-Object -Unique) }
    } finally {
        if ($child -and !$child.HasExited) { $child.Kill(); $child.WaitForExit(5000) | Out-Null }
        if ($observer.Bootstrap -and !$observer.Bootstrap.HasExited) { $observer.Bootstrap.Kill() }
    }
}

Push-Location -LiteralPath $caller
try {
    $missing = $null
    try { & $launcher } catch { $missing = $_.Exception.Message }
    if ($missing -notlike '*Shipping package is missing*' -or $observer.Plan -or (Test-Path (Join-Path $fixture '.local'))) {
        throw 'Missing archive must fail before launching or writing settings.'
    }
    New-Item -ItemType Directory -Path (Split-Path -Parent $package) | Out-Null
    New-Item -ItemType Junction -Path $package -Target $archive | Out-Null
    $day = Test-Preset 'daylight' 'L_BeachPreview'
    $morning = Test-Preset 'morning' 'L_BeachMorning'
    Add-Content -LiteralPath $day.config -Value "`r`n[LauncherTest]`r`nKeepExisting=true" -Encoding Ascii
    $hash = (Get-FileHash -LiteralPath $day.config).Hash
    $observer.RunGame = $false
    & $launcher
    if ((Get-FileHash -LiteralPath $day.config).Hash -ne $hash) { throw 'The launcher changed existing settings.' }
    @{ passed = $true; missing_package = $missing; existing_profile_preserved = $true; actual_window_style = $observer.Plan.Style;
        working_directory = $caller; day = $day; morning = $morning; game_sha256 = $build.game_sha256;
        limitations = 'Test bootstrap and game hidden and muted. Socket observations are sampled.' } |
        ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $output 'verified.json') -Encoding utf8
} finally { Pop-Location }
