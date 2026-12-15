[CmdletBinding()]
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$RunLabel = 'standalone')

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$output = Join-Path $root "reports/local/m01-northwest-launcher/$RunLabel"
$fixture = Join-Path $output 'checkout with spaces'
$workingDirectory = Join-Path $output 'unrelated working directory'
$launcher = Join-Path $fixture 'scripts/launch-m01-northwest-shore.ps1'
$build = Get-Content -LiteralPath (Join-Path $root 'reports/local/m01-northwest-shipping/release/build.json') -Raw |
    ConvertFrom-Json
$actualPackage = Join-Path $build.archive 'Windows'
if (Test-Path -LiteralPath $output) { throw "Use a fresh -RunLabel. Existing report: $output" }
New-Item -ItemType Directory -Path (Split-Path -Parent $launcher), $workingDirectory | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'launch-m01-northwest-shore.ps1') -Destination $launcher
$fixtureArchive = Join-Path $fixture '.local/package-NWShoreShipping-release'
$fixturePackage = Join-Path $fixtureArchive 'Windows'
$observer = @{ Call = $null; RunGame = $true; Bootstrap = $null }

# Verify the launcher's process arguments. Request a hidden test bootstrap and mute its game.
function Start-Process {
    param([string]$FilePath, [string]$WorkingDirectory, [string]$ArgumentList, [string]$WindowStyle)
    $observer.Call = @{ FilePath = $FilePath; WorkingDirectory = $WorkingDirectory
        ArgumentList = $ArgumentList; WindowStyle = $WindowStyle }
    if ($observer.RunGame) {
        $observer.Bootstrap = Microsoft.PowerShell.Management\Start-Process -FilePath $FilePath `
            -WorkingDirectory $WorkingDirectory -ArgumentList "$ArgumentList -NoSound" -WindowStyle Hidden -PassThru
    }
}

function Test-Preset([string]$Preset, [string]$Map) {
    $observer.Bootstrap = $null
    $child = $null
    try {
        & $launcher -Morning:($Preset -eq 'morning')
        $expectedUser = (Join-Path $fixture ".local/NWShoreShipping-user/$Preset").Replace('\', '/') + '/'
        $config = Join-Path $expectedUser 'Saved/Config/Windows/Engine.ini'
        $expectedMap = "GameDefaultMap=/Game/GeneratedLocal/Maps/$Map.$Map"
        if ($observer.Call.WindowStyle -ne 'Normal' -or $observer.Call.WorkingDirectory -ne $fixturePackage -or
            $observer.Call.FilePath -ne (Join-Path $fixturePackage 'Sanctuary.exe') -or
            !$observer.Call.ArgumentList.Contains('-UserDir="' + $expectedUser + '"') -or
            !(Get-Content -LiteralPath $config).Contains($expectedMap)) {
            throw "Unusable executable path, window mode, or settings for $Preset."
        }
        $fixtureGame = Join-Path $fixturePackage 'Sanctuary/Binaries/Win64/Sanctuary-Win64-Shipping.exe'
        $deadline = [DateTime]::UtcNow.AddSeconds(15)
        do {
            $processInfo = Get-CimInstance Win32_Process -Filter "ParentProcessId = $($observer.Bootstrap.Id)" |
                Where-Object { $_.ExecutablePath -in @($build.game, $fixtureGame) }
            if ($processInfo) { $child = Get-Process -Id $processInfo.ProcessId; break }
            Start-Sleep -Milliseconds 300
        } while ([DateTime]::UtcNow -lt $deadline)
        if (!$child -or !$processInfo.CommandLine.Contains('-UserDir="' + $expectedUser + '"')) {
            throw "The $Preset bootstrap did not forward the quoted isolated settings path to its own game."
        }

        $socketRows = @()
        $snapshots = 0
        $until = [DateTime]::UtcNow.AddSeconds(7)
        while ([DateTime]::UtcNow -lt $until) {
            $socketRows += @(& netstat.exe -ano | Where-Object { $_ -match "^\s*(TCP|UDP)\s+.*\s+$($child.Id)\s*$" })
            if ($LASTEXITCODE -ne 0) { throw 'Windows socket sampling failed.' }
            $snapshots++
            Start-Sleep -Milliseconds 300
        }
        $child.Refresh()
        if ($child.HasExited -or !$child.Responding -or $socketRows.Count) {
            throw "The $Preset game stopped responding or opened a socket."
        }
        return @{ game_pid = $child.Id; bootstrap_pid = $observer.Bootstrap.Id; responding = $true
            map_setting = $expectedMap; config = $config; owned_socket_snapshots = $snapshots; owned_socket_rows = $socketRows }
    } finally {
        if ($child -and !$child.HasExited) { $child.Kill(); $child.WaitForExit(5000) | Out-Null }
        if ($observer.Bootstrap -and !$observer.Bootstrap.HasExited) { $observer.Bootstrap.Kill() }
    }
}

Push-Location -LiteralPath $workingDirectory
try {
    $missingMessage = $null
    try { & $launcher } catch { $missingMessage = $_.Exception.Message }
    if ($missingMessage -notlike '*Shipping package is missing*' -or $observer.Call -or (Test-Path (Join-Path $fixture '.local'))) {
        throw 'The missing-package launch did not fail before starting a process or creating settings.'
    }
    New-Item -ItemType Directory -Path $fixtureArchive | Out-Null
    New-Item -ItemType Junction -Path $fixturePackage -Target $actualPackage | Out-Null
    $day = Test-Preset 'daylight' 'L_BeachPreview'
    $morning = Test-Preset 'morning' 'L_BeachMorning'

    Add-Content -LiteralPath $day.config -Value "`r`n[LauncherTest]`r`nKeepExisting=true" -Encoding Ascii
    $before = (Get-FileHash -LiteralPath $day.config).Hash
    $observer.RunGame = $false
    & $launcher
    if ((Get-FileHash -LiteralPath $day.config).Hash -ne $before) { throw 'The launcher rewrote an existing profile.' }
    @{ passed = $true; launch_plan_window_style = $observer.Call.WindowStyle; missing_package = $missingMessage
        existing_profile_preserved = $true; working_directory = $workingDirectory; package_fixture = $fixturePackage
        daylight = $day; morning = $morning } | ConvertTo-Json -Depth 5 |
        Set-Content -LiteralPath (Join-Path $output 'verified.json') -Encoding utf8
} finally {
    Pop-Location
}
