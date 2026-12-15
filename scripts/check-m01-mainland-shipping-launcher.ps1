[CmdletBinding()]
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$RunLabel = 'launcher')

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$buildFolder = Join-Path $root 'reports/local/m01-mainland-shipping/candidate'
$build = Get-Content -LiteralPath (Join-Path $buildFolder 'build.json') -Raw | ConvertFrom-Json
$verified = Get-Content -LiteralPath (Join-Path $buildFolder 'radeon/verified.json') -Raw | ConvertFrom-Json
$realPackage = Join-Path $build.archive 'Windows'
$bootstrap = Join-Path $realPackage 'Sanctuary.exe'
if (!$verified.startup_and_render_passed -or $verified.binary -ne $build.game_sha256 -or
    (Get-FileHash -LiteralPath $build.game).Hash -ne $build.game_sha256 -or
    (Get-FileHash -LiteralPath $bootstrap).Hash -ne $build.bootstrap_sha256) {
    throw 'The launcher check requires the exact Shipping archive that passed native day and morning rendering.'
}

$output = Join-Path $buildFolder $RunLabel
$fixture = Join-Path $output 'checkout with spaces'
$workingDirectory = Join-Path $output 'unrelated working directory'
$launcher = Join-Path $fixture 'scripts/launch-m01-mainland-cover.ps1'
$fixtureArchive = Join-Path $fixture '.local/package-MainlandCoverShipping-candidate'
$fixturePackage = Join-Path $fixtureArchive 'Windows'
$fixtureGame = Join-Path $fixturePackage 'Sanctuary/Binaries/Win64/Sanctuary-Win64-Shipping.exe'
if (Test-Path -LiteralPath $output) { throw 'Use an unused launcher report label.' }
New-Item -ItemType Directory -Path (Split-Path -Parent $launcher), $workingDirectory | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'launch-m01-mainland-cover.ps1') -Destination $launcher
$observer = @{ Launch = $null; Bootstrap = $null; RunGame = $true }

# Record the actual launcher's interactive plan, then run the same bootstrap hidden and muted for local QA.
function Start-Process {
    param([string]$FilePath, [string]$WorkingDirectory, [string]$ArgumentList, [string]$WindowStyle)
    $observer.Launch = @{ Path = $FilePath; WorkingDirectory = $WorkingDirectory; Args = $ArgumentList; Style = $WindowStyle }
    if ($observer.RunGame) {
        $observer.Bootstrap = Microsoft.PowerShell.Management\Start-Process -FilePath $FilePath `
            -WorkingDirectory $WorkingDirectory -ArgumentList "$ArgumentList -NoSound" -WindowStyle Hidden -PassThru
    }
}

function Test-StartingMap([string]$Preset, [string]$Map) {
    $observer.Bootstrap = $null
    $child = $null
    try {
        & $launcher -Morning:($Preset -eq 'morning')
        $expectedUser = (Join-Path $fixture ".local/MainlandCoverShipping-user/$Preset").Replace('\', '/') + '/'
        $config = Join-Path $expectedUser 'Saved/Config/Windows/Engine.ini'
        $expectedMap = "GameDefaultMap=/Game/GeneratedLocal/Maps/$Map.$Map"
        $launch = $observer.Launch
        if ($launch.Style -ne 'Normal' -or $launch.Path -ne (Join-Path $fixturePackage 'Sanctuary.exe') -or
            $launch.WorkingDirectory -ne $fixturePackage -or !$launch.Args.Contains('-UserDir="' + $expectedUser + '"') -or
            $launch.Args -notmatch '(^| )-NoTraceServer( |$)' -or $launch.Args -match '(^| )-NoSound( |$)' -or
            !(Get-Content -LiteralPath $config).Contains($expectedMap)) {
            throw "The actual $Preset launch plan differs from the intended interactive package and fresh map profile."
        }
        $deadline = [DateTime]::UtcNow.AddSeconds(15)
        do {
            $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId = $($observer.Bootstrap.Id)" |
                Where-Object { $_.ExecutablePath -in @($build.game, $fixtureGame) })
            if ($children.Count -gt 1) { throw "The $Preset launcher spawned multiple game children." }
            if ($children.Count -eq 1) { $child = Get-Process -Id $children[0].ProcessId; break }
            Start-Sleep -Milliseconds 250
        } while ([DateTime]::UtcNow -lt $deadline)
        if (!$child -or !$children[0].CommandLine.Contains('-UserDir="' + $expectedUser + '"')) {
            throw "The $Preset bootstrap did not forward its quoted profile arguments to the exact Shipping child."
        }

        $socketRows = @()
        $samples = 0
        $until = [DateTime]::UtcNow.AddSeconds(7)
        $owned = "($($child.Id)|$($observer.Bootstrap.Id))"
        while ([DateTime]::UtcNow -lt $until) {
            $snapshot = & netstat.exe -ano
            if ($LASTEXITCODE -ne 0) { throw 'Read-only socket observation failed.' }
            $socketRows += @($snapshot | Where-Object { $_ -match "^\s*(TCP|UDP)\s+.*\s+$owned\s*$" })
            $samples++
            Start-Sleep -Milliseconds 300
        }
        $child.Refresh()
        if ($child.HasExited -or !$child.Responding -or $socketRows.Count -or $samples -lt 5) {
            throw "The $Preset game stopped responding or a sampled bootstrap/game socket was observed."
        }
        return @{ bootstrap_pid = $observer.Bootstrap.Id; game_pid = $child.Id; responding = $true
            game_process_path = $children[0].ExecutablePath; map_setting = $expectedMap; config = $config
            owned_socket_snapshots = $samples; owned_socket_rows = @($socketRows | Sort-Object -Unique) }
    } finally {
        if ($child -and !$child.HasExited) { $child.Kill(); $child.WaitForExit(5000) | Out-Null }
        if ($observer.Bootstrap -and !$observer.Bootstrap.HasExited) { $observer.Bootstrap.Kill() }
    }
}

Push-Location -LiteralPath $workingDirectory
try {
    $missing = $null
    try { & $launcher } catch { $missing = $_.Exception.Message }
    if ($missing -notlike '*Shipping package is missing*' -or $observer.Launch -or (Test-Path (Join-Path $fixture '.local'))) {
        throw 'A missing package should fail before creating profile data or launching a process.'
    }
    New-Item -ItemType Directory -Path $fixtureArchive | Out-Null
    New-Item -ItemType Junction -Path $fixturePackage -Target $realPackage | Out-Null
    $day = Test-StartingMap 'daylight' 'L_BeachPreview'
    $morning = Test-StartingMap 'morning' 'L_BeachMorning'

    Add-Content -LiteralPath $day.config -Value "`r`n[LauncherTest]`r`nKeepExisting=true" -Encoding Ascii
    $before = (Get-FileHash -LiteralPath $day.config).Hash
    $observer.RunGame = $false
    & $launcher
    if ((Get-FileHash -LiteralPath $day.config).Hash -ne $before) { throw 'Launcher rewrote an existing profile.' }
    @{ passed = $true; existing_profile_preserved = $true; missing_package = $missing; actual_window_style = $observer.Launch.Style
        working_directory = $workingDirectory; game_sha256 = $verified.binary; day = $day; morning = $morning
        limitations = 'The actual launcher arguments were verified; the owned QA window was hidden and process audio was muted. TCP/UDP observations are sampled.'
    } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $output 'verified.json') -Encoding utf8
} finally {
    Pop-Location
}
