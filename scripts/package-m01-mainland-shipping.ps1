[CmdletBinding()]
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$RunLabel = 'candidate')

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$source = Join-Path $root '.local/FallRecoveryTrialM01MainlandCoverSoft'
$verified = Join-Path $root 'reports/local/m01-mainland-cover-saved'
$donorReport = Join-Path $root 'reports/local/m01-northwest-shipping/release'
$donor = Join-Path $root '.local/NWShoreShipping-release'
$target = Join-Path $root ".local/MainlandCoverShipping-$RunLabel"
$archive = Join-Path $root ".local/package-MainlandCoverShipping-$RunLabel"
$report = Join-Path $root "reports/local/m01-mainland-shipping/$RunLabel"

function Read-Receipt([string]$Path) {
    Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json
}

function Get-Sha256([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Get-TreeFiles([string]$Directory, [string]$Child) {
    $folder = Join-Path $Directory $Child
    @(Get-ChildItem -LiteralPath $folder -Recurse -File | ForEach-Object {
        $_.FullName.Substring($Directory.Length + 1).Replace('\', '/')
    } | Sort-Object)
}

function Assert-SameFiles([string]$LeftRoot, [string]$RightRoot, [string[]]$Paths) {
    foreach ($relative in $Paths) {
        if ((Get-Sha256 (Join-Path $LeftRoot $relative)) -ne (Get-Sha256 (Join-Path $RightRoot $relative))) {
            throw "Verified file differs between projects: $relative"
        }
    }
}

function Copy-ProjectFile([string]$From, [string]$To, [string]$Relative) {
    if ($Relative -notmatch '^[A-Za-z0-9_./-]+$' -or $Relative -match '(^|/)\.\.(/|$)') {
        throw "Invalid project-relative Shipping input: $Relative"
    }
    $destination = Join-Path $To $Relative
    [System.IO.Directory]::CreateDirectory((Split-Path -Parent $destination)) | Out-Null
    Copy-Item -LiteralPath (Join-Path $From $Relative) -Destination $destination
}

foreach ($path in @($target, $archive, $report)) {
    if (Test-Path -LiteralPath $path) { throw "Use an unused -RunLabel. Refusing to overwrite $path" }
}

$donorBuild = Read-Receipt (Join-Path $donorReport 'build.json')
$donorRun = Read-Receipt (Join-Path $donorReport 'radeon/verified.json')
$donorArchive = Join-Path $root '.local/package-NWShoreShipping-release/Windows'
$engine = $donorBuild.engine
$uat = Join-Path $engine 'Engine/Build/BatchFiles/RunUAT.bat'
$cooker = Join-Path $engine 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$plugin = 'Plugins/SanctuaryFallRecovery'
$module = "$plugin/Binaries/Win64/UnrealEditor.modules"
$gameRelative = 'Binaries/Win64/Sanctuary-Win64-Shipping.exe'
$targetRelative = 'Binaries/Win64/Sanctuary-Win64-Shipping.target'
$donorGame = Join-Path $donorArchive "Sanctuary/$gameRelative"
if ($donorBuild.project -ne (Join-Path $donor 'Sanctuary.uproject') -or $donorBuild.game -ne $donorGame -or
    !$donorRun.startup_and_render_passed -or $donorRun.game_sha256 -ne $donorBuild.game_sha256 -or
    (Get-Sha256 $donorGame) -ne $donorBuild.game_sha256 -or
    (Get-Sha256 (Join-Path $donor $gameRelative)) -ne $donorBuild.game_sha256 -or
    !(Test-Path -LiteralPath $uat -PathType Leaf) -or !(Test-Path -LiteralPath $cooker -PathType Leaf)) {
    throw 'Expected the verified Northwest Shipping executable and its matching installed Unreal cooker.'
}

# No native-code inputs changed. FileOpenOrder contains generated cooker/editor traces, not game build inputs.
$native = @('Sanctuary.uproject', "$plugin/SanctuaryFallRecovery.uplugin", $module,
            "$plugin/Binaries/Win64/UnrealEditor-SanctuaryFallRecovery.dll",
            "$plugin/Binaries/Win64/UnrealEditor.uclasses")
foreach ($folder in @('Build', 'Config', "$plugin/Source")) {
    $before = @(Get-TreeFiles $donor $folder | Where-Object { $_ -notlike 'Build/Windows/FileOpenOrder/*' })
    $after = @(Get-TreeFiles $source $folder | Where-Object { $_ -notlike 'Build/Windows/FileOpenOrder/*' })
    if (($before -join "`n") -cne ($after -join "`n")) { throw "Native input inventory differs: $folder" }
    $native += $after
}
Assert-SameFiles $donor $source $native
$engineModules = Read-Receipt (Join-Path $engine 'Engine/Binaries/Win64/UnrealEditor.modules')
if ((Read-Receipt (Join-Path $donor $module)).BuildId -ne $engineModules.BuildId) {
    throw 'The reused project editor module belongs to a different cooker build.'
}

$packageReceipt = Read-Receipt (Join-Path $verified 'package-identity.json')
$reopen = Read-Receipt (Join-Path $verified 'reopen.json')
$comparison = Read-Receipt (Join-Path $verified 'engine-walk-radeon/verified-window.json')
if (!$comparison.candidate.walk.passed -or !$comparison.baseline.walk.passed -or $reopen.scale -ne .77) {
    throw 'Expected the approved saved softer candidate and paired native route checks.'
}
$maps = @{day = 'Content/GeneratedLocal/Maps/L_BeachPreview.umap'; morning = 'Content/GeneratedLocal/Maps/L_BeachMorning.umap'}
foreach ($scene in $maps.Keys) {
    if ($packageReceipt.maps.$scene -ne $reopen.maps.$scene -or
        (Get-Sha256 (Join-Path $source $maps[$scene])) -ne $reopen.maps.$scene) {
        throw "The approved softer candidate $scene map no longer matches its reopen receipt."
    }
}
foreach ($asset in $reopen.assets.PSObject.Properties) {
    if ($packageReceipt.assets.($asset.Name) -ne $asset.Value -or
        (Get-Sha256 (Join-Path $source $asset.Name)) -ne $asset.Value) { throw "Approved treatment asset differs: $($asset.Name)" }
}

$targetReceipt = Read-Receipt (Join-Path $donor $targetRelative)
if ($targetReceipt.TargetName -ne 'Sanctuary' -or $targetReceipt.Configuration -ne 'Shipping' -or
    $targetReceipt.Platform -ne 'Win64' -or $targetReceipt.Project -ne '../../Sanctuary.uproject') {
    throw 'Expected the portable Win64 Shipping target receipt.'
}
$packagedFiles = @($targetReceipt.BuildProducts | Where-Object { $_.Type -ne 'SymbolFile' } | ForEach-Object {
    if ($_.Path -notmatch '^\$\(ProjectDir\)/(Binaries/Win64/.+)$') { throw "Unexpected native Shipping build product: $($_.Path)" }
    $Matches[1]
})
$oldLocalDependencies = @($targetReceipt.RuntimeDependencies | ForEach-Object {
    if ($_.Path -match '^\$\(ProjectDir\)/(Binaries/Win64/.+)$') { $Matches[1] }
})
if (@($oldLocalDependencies | Where-Object { $_ -notin $packagedFiles }).Count) {
    throw 'A project-local native runtime dependency is missing from the selected Shipping inputs.'
}

New-Item -ItemType Directory -Path $target, $report | Out-Null
Copy-ProjectFile $source $target 'Sanctuary.uproject'
foreach ($folder in @('Build', 'Config', 'Content')) {
    Copy-Item -LiteralPath (Join-Path $source $folder) -Destination $target -Recurse
}
foreach ($relative in @($native | Where-Object { $_ -like 'Plugins/*' })) {
    Copy-ProjectFile $source $target $relative
}
foreach ($relative in @($targetRelative) + $packagedFiles) { Copy-ProjectFile $donor $target $relative }
$saved = @(Get-TreeFiles $source 'Content')
if (($saved -join "`n") -cne ((Get-TreeFiles $target 'Content') -join "`n")) { throw 'Saved content inventory differs after cloning.' }
Assert-SameFiles $source $target ($saved + $native)

$project = Join-Path $target 'Sanctuary.uproject'
$arguments = @(
    'BuildCookRun', "-project=$project", '-noP4', '-platform=Win64', '-clientconfig=Shipping',
    '-skipbuild', '-skipbuildeditor', '-cook', '-stage', '-package', '-pak', '-archive', '-nodebuginfo',
    "-archivedirectory=$archive", "-unrealexe=$cooker",
    '-AdditionalCookerOptions=-NoTraceServer -UDPMESSAGING_TRANSPORT_ENABLE=0 -SkipZenStore', '-utf8output', '-unattended'
)
$inputs = [ordered]@{
    project = $project; source = $source; donor = $donor; engine = $engine; archive = $archive
    source_and_staged_maps = $reopen.maps; saved_treatment_assets = $reopen.assets
    donor_game_sha256 = $donorBuild.game_sha256; shipping_receipt_sha256 = (Get-Sha256 (Join-Path $donor $targetRelative))
    same_native_input_count = $native.Count; same_saved_input_count = $saved.Count
    packaging_arguments = $arguments; direct_native_rebuild = $false
}
$inputs | ConvertTo-Json -Depth 7 | Set-Content -LiteralPath (Join-Path $report 'inputs.json') -Encoding utf8
$log = Join-Path $report 'build-cook-run.log'
Write-Output "Cooking new Shipping content with the verified identical native executable. Log: $log"
& $uat @arguments *> $log
if ($LASTEXITCODE -ne 0) { throw "Shipping cook failed with exit code $LASTEXITCODE. Inspect $log." }

Assert-SameFiles $source $target ($saved + $native)
$windows = Join-Path $archive 'Windows'
$game = Join-Path $windows "Sanctuary/$gameRelative"
$bootstrap = Join-Path $windows 'Sanctuary.exe'
if ((Get-Sha256 $game) -ne $donorBuild.game_sha256 -or
    (Get-Sha256 (Join-Path $donor $gameRelative)) -ne $donorBuild.game_sha256) {
    throw 'The proposed archive did not preserve the exact approved Shipping executable.'
}

$devGameFolder = Join-Path $root '.local/package-FallRecoveryTrialM01MainlandCoverSoft/Windows/Sanctuary/Binaries/Win64'
$creditInputs = [ordered]@{
    'CREDITS.md' = @{ Path = (Join-Path $root 'docs/PROTOTYPE-CREDITS.md'); Sha = $packageReceipt.credits }
    'POPOIA-ATTRIBUTION.md' = @{ Path = (Join-Path $devGameFolder 'POPOIA-ATTRIBUTION.md'); Sha = $packageReceipt.island_credits }
    'MAINLAND-COVER-ATTRIBUTION.md' = @{ Path = (Join-Path $devGameFolder 'MAINLAND-COVER-ATTRIBUTION.md'); Sha = $packageReceipt.supplement }
}
$creditHashes = [ordered]@{}
foreach ($name in $creditInputs.Keys) {
    $item = $creditInputs[$name]
    if ((Get-Sha256 $item.Path) -ne $item.Sha) { throw "Attribution input differs: $name" }
    foreach ($folder in @($windows, (Split-Path -Parent $game))) {
        $destination = Join-Path $folder $name
        if (Test-Path -LiteralPath $destination) { throw "Refusing to overwrite credit: $destination" }
        Copy-Item -LiteralPath $item.Path -Destination $destination
        if ((Get-Sha256 $destination) -ne $item.Sha) { throw "Packaged attribution differs: $destination" }
    }
    $creditHashes[$name] = $item.Sha
}
$inputs.game = $game
$inputs.game_sha256 = Get-Sha256 $game
$inputs.bootstrap_sha256 = Get-Sha256 $bootstrap
$inputs.credits = $creditHashes
$inputs.target_receipt = Join-Path $target $targetRelative
$inputs | ConvertTo-Json -Depth 7 | Set-Content -LiteralPath (Join-Path $report 'build.json') -Encoding utf8
Write-Output $bootstrap
