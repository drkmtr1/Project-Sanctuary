param()
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$project = Join-Path $root '.local\ProductionCheckE462\Sanctuary.uproject'
$archive = Join-Path $root '.local\package-combined-shore-candidate'
$log = Join-Path $root 'reports\local\package-combined-shore-candidate.log'
$uat = 'C:\UE59Sanctuary\Engine\Build\BatchFiles\RunUAT.bat'
if (-not (Test-Path -LiteralPath $project) -or -not (Test-Path -LiteralPath $uat)) { throw 'Disposable project or source-engine UAT missing.' }
if (Test-Path -LiteralPath $archive) { throw 'Archive destination already exists; do not overwrite a prior candidate.' }
if (Test-Path -LiteralPath $log) { throw 'Package log already exists; preserve the prior run.' }
& $uat BuildCookRun "-project=$project" -noP4 -platform=Win64 -clientconfig=Shipping -skipbuild -cook -stage -pak -archive "-archivedirectory=$archive" '-AdditionalCookerOptions=-NoTraceServer -UDPMESSAGING_TRANSPORT_ENABLE=0 -SkipZenStore' -utf8output -unattended *> $log
if ($LASTEXITCODE -ne 0) { throw "Packaging failed with exit code $LASTEXITCODE; inspect $log" }
Write-Output "Candidate packaged to $archive"
