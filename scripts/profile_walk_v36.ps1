$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$package = Join-Path $root '.local\package-walkprofile-v36-nozen\Windows'
$exe = Join-Path $package 'Sanctuary.exe'
$monitor = Join-Path $root '.local\tools\PresentMon-2.5.1-x64.exe'
$csv = Join-Path $root 'reports\local\walkprofile-v36-moving-present.csv'
if (-not (Test-Path -LiteralPath $exe) -or -not (Test-Path -LiteralPath $monitor)) { throw 'Profiling executable or PresentMon missing' }
if (Test-Path -LiteralPath $csv) { throw 'Refusing to overwrite an earlier capture' }
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class SanctuaryWalkClientRect {
    [StructLayout(LayoutKind.Sequential)] public struct Rect { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hWnd, out Rect rect);
}
'@
$wrapper=$null; $gameId=$null
try {
    $wrapper=Start-Process -FilePath $exe -WorkingDirectory $package -ArgumentList '-windowed -ResX=1920 -ResY=1080 -ForceRes' -WindowStyle Hidden -PassThru
    $deadline=(Get-Date).AddSeconds(30)
    do {
        $children=@(Get-CimInstance Win32_Process -Filter "Name = 'Sanctuary-Win64-Shipping.exe'" | Where-Object { $_.ParentProcessId -eq $wrapper.Id })
        if ($children.Count -gt 1) { throw 'Unexpected multiple game children' }
        if ($children.Count -eq 1) { $gameId=$children[0].ProcessId; break }
        Start-Sleep -Seconds 1
    } while ((Get-Date) -lt $deadline)
    if (-not $gameId) { throw 'Game child missing' }
    Start-Sleep -Seconds 20
    $game=Get-Process -Id $gameId -ErrorAction Stop
    if (-not $game.Responding) { throw 'Game not responding' }
    $rect=New-Object SanctuaryWalkClientRect+Rect
    $ok=($game.MainWindowHandle -ne [IntPtr]::Zero) -and [SanctuaryWalkClientRect]::GetClientRect($game.MainWindowHandle,[ref]$rect)
    [pscustomobject]@{requested='1920x1080'; client_width=if($ok){$rect.Right-$rect.Left}else{$null}; client_height=if($ok){$rect.Bottom-$rect.Top}else{$null}; limitation='Client rectangle is not internal rendering resolution or displayed refresh; actual route and motion require separate confirmation.'} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $root 'reports\local\walkprofile-v36-window.json')
    & $monitor --process_id $gameId --output_file $csv --timed 60 --terminate_after_timed --session_name 'SanctuaryV36Walk' --no_console_stats
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $csv)) { throw 'PresentMon did not produce a capture' }
    python (Join-Path $root 'scripts\summarize_presentmon.py') $csv --activity automated-walk
    if ($LASTEXITCODE -ne 0) { throw 'Could not summarize capture' }
} finally {
    if ($gameId) { $child=Get-CimInstance Win32_Process -Filter "ProcessId = $gameId" -ErrorAction SilentlyContinue; if($child -and $wrapper -and $child.ParentProcessId -eq $wrapper.Id) { Stop-Process -Id $gameId -ErrorAction SilentlyContinue } }
    if ($wrapper -and -not $wrapper.HasExited) { Stop-Process -Id $wrapper.Id -ErrorAction SilentlyContinue }
}
