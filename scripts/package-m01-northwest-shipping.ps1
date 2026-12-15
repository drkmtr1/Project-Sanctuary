[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_-]+$')][string]$RunLabel = 'candidate',
    [string]$EngineRoot = 'C:/UE59Sanctuary'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$source = Join-Path $root '.local/FallRecoveryTrialM01NorthwestShore'
$target = Join-Path $root ".local/NWShoreShipping-$RunLabel"
$archive = Join-Path $root ".local/package-NWShoreShipping-$RunLabel"
$report = Join-Path $root "reports/local/m01-northwest-shipping/$RunLabel"
$uat = Join-Path $EngineRoot 'Engine/Build/BatchFiles/RunUAT.bat'
$cooker = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$reopen = Join-Path $root 'reports/local/m01-northwest-shore-saved/reopen.json'
$credits = Join-Path $root 'docs/PROTOTYPE-CREDITS.md'

foreach ($file in @($uat, $cooker, $reopen, $credits, (Join-Path $source 'Sanctuary.uproject'))) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing required input: $file" }
}
foreach ($path in @($target, $archive, $report)) {
    if (Test-Path -LiteralPath $path) { throw "Use an unused -RunLabel. Refusing to overwrite $path" }
}

$expected = (Get-Content -LiteralPath $reopen -Raw | ConvertFrom-Json).maps
$mapPaths = @{
    day = 'Content/GeneratedLocal/Maps/L_BeachPreview.umap'
    morning = 'Content/GeneratedLocal/Maps/L_BeachMorning.umap'
}
foreach ($scene in $mapPaths.Keys) {
    $actual = (Get-FileHash -LiteralPath (Join-Path $source $mapPaths[$scene])).Hash
    if ($actual -ne $expected.$scene) { throw "The verified source $scene map has changed." }
}

New-Item -ItemType Directory -Path $target, $report | Out-Null
Copy-Item -LiteralPath (Join-Path $source 'Sanctuary.uproject') -Destination $target
foreach ($folder in @('Build', 'Config', 'Content')) {
    Copy-Item -LiteralPath (Join-Path $source $folder) -Destination $target -Recurse
}
$plugin = 'Plugins/SanctuaryFallRecovery'
New-Item -ItemType Directory -Path (Join-Path $target $plugin) | Out-Null
foreach ($relative in @('SanctuaryFallRecovery.uplugin', 'Source')) {
    Copy-Item -LiteralPath (Join-Path (Join-Path $source $plugin) $relative) -Recurse -Destination (Join-Path $target $plugin)
}
$editorBinaries = "$plugin/Binaries/Win64"
New-Item -ItemType Directory -Path (Join-Path $target $editorBinaries) | Out-Null
$editorPluginHashes = [ordered]@{}
foreach ($name in @('UnrealEditor-SanctuaryFallRecovery.dll', 'UnrealEditor.modules', 'UnrealEditor.uclasses')) {
    $editorBinarySource = Join-Path (Join-Path $source $editorBinaries) $name
    Copy-Item -LiteralPath $editorBinarySource -Destination (Join-Path $target $editorBinaries)
    $editorPluginHashes[$name] = (Get-FileHash -LiteralPath $editorBinarySource).Hash.ToLowerInvariant()
}

$maps = [ordered]@{}
foreach ($scene in $mapPaths.Keys) {
    $actual = (Get-FileHash -LiteralPath (Join-Path $target $mapPaths[$scene])).Hash
    if ($actual -ne $expected.$scene) { throw "Copy did not preserve the $scene map." }
    $maps[$scene] = $actual.ToLowerInvariant()
}
$project = Join-Path $target 'Sanctuary.uproject'
$arguments = @(
    'BuildCookRun', "-project=$project", '-noP4', '-platform=Win64', '-clientconfig=Shipping',
    '-build', '-skipbuildeditor', '-cook', '-stage', '-package', '-pak', '-archive', "-archivedirectory=$archive", "-unrealexe=$cooker",
    '-ubtargs=-NoUBA -NoUBALocal -NoXGE -NoFASTBuild -NoSNDBS -NoUBTMakefiles',
    '-AdditionalCookerOptions=-NoTraceServer -UDPMESSAGING_TRANSPORT_ENABLE=0 -SkipZenStore',
    '-utf8output', '-unattended'
)
$receipt = [ordered]@{
    project = $project; source = $source; engine = $EngineRoot; archive = $archive
    source_and_staged_maps = $maps; cooker_plugin_hashes = $editorPluginHashes; packaging_arguments = $arguments
}
$receipt | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $report 'inputs.json') -Encoding utf8
$log = Join-Path $report 'build-cook-run.log'
Write-Output "Building the separate Shipping candidate. Build log: $log"
& $uat @arguments *> $log
if ($LASTEXITCODE -ne 0) { throw "Shipping build failed with exit code $LASTEXITCODE. Inspect $log." }

$game = Join-Path $archive 'Windows/Sanctuary/Binaries/Win64/Sanctuary-Win64-Shipping.exe'
$bootstrap = Join-Path $archive 'Windows/Sanctuary.exe'
$targetReceipt = Join-Path $target 'Binaries/Win64/Sanctuary-Win64-Shipping.target'
foreach ($file in @($game, $bootstrap, $targetReceipt)) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing expected Shipping output: $file" }
}
$build = Get-Content -LiteralPath $targetReceipt -Raw | ConvertFrom-Json
if ($build.TargetName -ne 'Sanctuary' -or $build.Configuration -ne 'Shipping' -or $build.Platform -ne 'Win64') {
    throw "Unexpected Win64 Shipping build receipt: $targetReceipt"
}

$creditTargets = @((Join-Path (Split-Path -Parent $game) 'CREDITS.md'), (Join-Path (Split-Path -Parent $bootstrap) 'CREDITS.md'))
$creditsHash = (Get-FileHash -LiteralPath $credits).Hash
foreach ($destination in $creditTargets) {
    if (Test-Path -LiteralPath $destination) { throw "Refusing to overwrite packaged credits: $destination" }
    Copy-Item -LiteralPath $credits -Destination $destination
    if ((Get-FileHash -LiteralPath $destination).Hash -ne $creditsHash) { throw "Packaged credits differ: $destination" }
}

$receipt.game = $game
$receipt.game_sha256 = (Get-FileHash -LiteralPath $game).Hash.ToLowerInvariant()
$receipt.bootstrap_sha256 = (Get-FileHash -LiteralPath $bootstrap).Hash.ToLowerInvariant()
$receipt.credits_sha256 = $creditsHash.ToLowerInvariant()
$receipt.target_receipt = $targetReceipt
$receipt | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $report 'build.json') -Encoding utf8
Write-Output $bootstrap
