param()
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$exe = Join-Path $root '.local\package-combined-shore-candidate\Windows\Sanctuary\Binaries\Win64\Sanctuary-Win64-Shipping.exe'
$monitor = Join-Path $root '.local\tools\PresentMon-2.5.1-x64.exe'
$csv = Join-Path $root 'reports\local\combined-candidate-stationary-present.csv'
if (-not (Test-Path -LiteralPath $exe) -or -not (Test-Path -LiteralPath $monitor)) { throw 'Candidate or profiler missing.' }
if (Test-Path -LiteralPath $csv) { throw 'Refusing to overwrite prior capture.' }
$game=$null
try {
 $game=Start-Process -FilePath $exe -WorkingDirectory (Split-Path $exe) -ArgumentList '-windowed','-ResX=1920','-ResY=1080','-ForceRes','-nosplash' -WindowStyle Hidden -PassThru
 Start-Sleep -Seconds 20
 $game.Refresh(); if ($game.HasExited -or -not $game.Responding) { throw 'Candidate did not remain responsive.' }
 & $monitor --process_id $game.Id --output_file $csv --timed 30 --terminate_after_timed --session_name 'SanctuaryCombinedCandidateStationary' --no_console_stats
 if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $csv)) { throw 'PresentMon failed.' }
 python (Join-Path $root 'scripts\summarize_presentmon.py') $csv
 if ($LASTEXITCODE -ne 0) { throw 'Summary failed.' }
} finally {
 if ($game) { $owned=Get-Process -Id $game.Id -ErrorAction SilentlyContinue; if ($owned -and $owned.Path -eq $exe) { Stop-Process -Id $game.Id -ErrorAction SilentlyContinue } }
}
