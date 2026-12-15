param(
    [ValidatePattern('^FallRecoveryTrial[A-Za-z0-9_-]*$')]
    [string]$TrialName = 'FallRecoveryTrialV2',
    [ValidatePattern('^[A-Za-z0-9_-]+$')]
    [string]$RunLabel
)

$ErrorActionPreference = 'Stop'
$sanctuaryRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$sanctuaryTrial = Join-Path $sanctuaryRoot ".local/$TrialName"
$sanctuaryProject = Join-Path $sanctuaryTrial 'Sanctuary.uproject'
$sanctuaryReceipt = Join-Path $sanctuaryTrial 'Binaries/Win64/Sanctuary.target'
$sanctuaryArchive = Join-Path $sanctuaryRoot ".local/package-$TrialName"
$sanctuaryLogSuffix = if ($RunLabel) { "-$RunLabel" } else { '' }
$sanctuaryPackageLog = Join-Path $sanctuaryRoot "reports/local/package-$TrialName$sanctuaryLogSuffix.log"
$sanctuaryUat = 'C:/UE59Sanctuary/Engine/Build/BatchFiles/RunUAT.bat'
$sanctuaryCooker = 'C:/UE59Sanctuary/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'

if (!(Test-Path -LiteralPath $sanctuaryProject -PathType Leaf) -or
    !(Test-Path -LiteralPath $sanctuaryReceipt -PathType Leaf) -or
    !(Test-Path -LiteralPath $sanctuaryUat -PathType Leaf) -or
    !(Test-Path -LiteralPath $sanctuaryCooker -PathType Leaf)) {
    throw 'Build the isolated trial Win64 Development game target first.'
}
if ((Test-Path -LiteralPath $sanctuaryArchive) -or (Test-Path -LiteralPath $sanctuaryPackageLog)) {
    throw 'Refusing to overwrite a prior package or log.'
}

$sanctuaryTarget = Get-Content -LiteralPath $sanctuaryReceipt -Raw | ConvertFrom-Json
if ($sanctuaryTarget.Configuration -ne 'Development' -or $sanctuaryTarget.TargetName -ne 'Sanctuary') {
    throw 'Expected the isolated Sanctuary Development receipt.'
}

$sanctuaryPackageArgs = @(
    'BuildCookRun', "-project=$sanctuaryProject", '-noP4', '-platform=Win64', '-clientconfig=Development',
    '-skipbuild', '-cook', '-stage', '-pak', '-archive', "-archivedirectory=$sanctuaryArchive", "-unrealexe=$sanctuaryCooker",
    '-AdditionalCookerOptions=-NoTraceServer -UDPMESSAGING_TRANSPORT_ENABLE=0 -SkipZenStore',
    '-utf8output', '-unattended'
)
& $sanctuaryUat @sanctuaryPackageArgs *> $sanctuaryPackageLog
if ($LASTEXITCODE -ne 0) {
    throw "Packaging failed with exit code $LASTEXITCODE. Inspect $sanctuaryPackageLog."
}

$sanctuaryGame = Join-Path $sanctuaryArchive 'Windows/Sanctuary/Binaries/Win64/Sanctuary.exe'
if (!(Test-Path -LiteralPath $sanctuaryGame -PathType Leaf)) {
    throw "Packaged executable missing from $sanctuaryArchive."
}
$sanctuaryCredits = Join-Path (Split-Path -Parent $sanctuaryGame) 'CREDITS.md'
if (Test-Path -LiteralPath $sanctuaryCredits) {
    throw 'Refusing to overwrite the packaged credits.'
}
Copy-Item -LiteralPath (Join-Path $sanctuaryRoot 'docs/PROTOTYPE-CREDITS.md') -Destination $sanctuaryCredits
Write-Output $sanctuaryGame
