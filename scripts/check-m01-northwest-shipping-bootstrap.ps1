[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_-]+$')][string]$BuildLabel = 'release',
    [ValidatePattern('^[A-Za-z0-9_-]+$')][string]$RunLabel = 'bootstrap'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$base = Join-Path $root "reports/local/m01-northwest-shipping/$BuildLabel"
$build = Get-Content -LiteralPath (Join-Path $base 'build.json') -Raw | ConvertFrom-Json
$bootstrap = Join-Path $build.archive 'Windows/Sanctuary.exe'
$output = Join-Path $base $RunLabel
if ((Get-FileHash -LiteralPath $bootstrap).Hash -ne $build.bootstrap_sha256 -or
    (Get-FileHash -LiteralPath $build.game).Hash -ne $build.game_sha256) {
    throw 'The verified Shipping entry point or game has changed.'
}
if (Test-Path -LiteralPath $output) { throw 'Refusing to overwrite an existing bootstrap test.' }
$userData = (Join-Path $output 'user').Replace('\', '/') + '/'
New-Item -ItemType Directory -Path $output | Out-Null
$wrapper = $null
$child = $null

try {
    $arguments = @('-NoSplash', '-NoSound', '-windowed', '-ResX=1920', '-ResY=1080', '-ForceRes', "-UserDir=`"$userData`"")
    $wrapper = Start-Process -FilePath $bootstrap -WorkingDirectory (Split-Path -Parent $bootstrap) `
        -ArgumentList $arguments -WindowStyle Hidden -PassThru
    $deadline = [DateTime]::UtcNow.AddSeconds(20)
    do {
        $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId = $($wrapper.Id)" |
            Where-Object { $_.ExecutablePath -eq $build.game })
        if ($children.Count -gt 1) { throw 'Multiple owned Shipping children were found.' }
        if ($children.Count -eq 1) { $child = Get-Process -Id $children[0].ProcessId; break }
        Start-Sleep -Milliseconds 300
    } while ([DateTime]::UtcNow -lt $deadline)
    if (!$child) { throw 'The top-level bootstrap did not start the expected Shipping game.' }

    $sockets = @()
    $snapshots = 0
    $until = [DateTime]::UtcNow.AddSeconds(8)
    while ([DateTime]::UtcNow -lt $until) {
        $owned = & netstat.exe -ano | Where-Object { $_ -match "^\s*(TCP|UDP)\s+.*\s+$($child.Id)\s*$" }
        if ($LASTEXITCODE -ne 0) { throw 'Windows socket sampling failed.' }
        $sockets += @($owned)
        $snapshots++
        Start-Sleep -Milliseconds 300
    }
    $child.Refresh()
    $running = !$child.HasExited
    $responding = $running -and $child.Responding
    $isolated = $children[0].CommandLine.Contains($userData) -and
        (Test-Path -LiteralPath (Join-Path $userData 'Saved/Config') -PathType Container)
    $ready = $running -and $responding -and $isolated
    $receipt = [ordered]@{ passed = ($ready -and !$sockets.Count); bootstrap_pid = $wrapper.Id; owned_game_pid = $child.Id
        running = $running; responding = $responding; fresh_user_path_used = $isolated
        child_exit_code = $(if (!$running) { $child.ExitCode })
        owned_socket_snapshots = $snapshots; owned_socket_rows = @($sockets | Sort-Object -Unique)
        limits = 'Hidden startup with process audio disabled. Socket observations are sampled.' }
    $receipt | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $output 'verified.json') -Encoding utf8
    if (!$receipt.passed) { throw 'The Shipping bootstrap or its game socket guard failed.' }
    Write-Output "Shipping bootstrap started the exact game and passed $snapshots process socket snapshots."
} finally {
    # Stop only the process handles owned by this check.
    if ($child -and !$child.HasExited) { $child.Kill() }
    if ($wrapper -and !$wrapper.HasExited) { $wrapper.Kill() }
}
