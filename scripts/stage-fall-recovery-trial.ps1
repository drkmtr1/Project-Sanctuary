param(
    [ValidatePattern('^FallRecoveryTrial[A-Za-z0-9_-]*$')]
    [string]$TrialName = 'FallRecoveryTrial',
    [ValidatePattern('^ProductionCheckE462$')]
    [string]$SourceName = 'ProductionCheckE462'
)

$ErrorActionPreference = 'Stop'
$sanctuaryRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$sanctuaryLocal = Join-Path $sanctuaryRoot '.local'
$sanctuarySource = Join-Path $sanctuaryLocal $SourceName
$sanctuaryTrial = Join-Path $sanctuaryLocal $TrialName
$sanctuaryPlugin = Join-Path $sanctuaryRoot 'unreal/experiments/SanctuaryFallRecovery'
$sanctuaryProject = Join-Path $sanctuarySource 'Sanctuary.uproject'
$sanctuaryTrialProject = Join-Path $sanctuaryTrial 'Sanctuary.uproject'

if ((Test-Path -LiteralPath $sanctuaryTrial) -or !(Test-Path -LiteralPath $sanctuaryProject -PathType Leaf)) {
    throw 'Requires the saved E462 source project and a new disposable FallRecoveryTrial directory.'
}

$sanctuaryDescriptor = Get-Content -LiteralPath $sanctuaryProject -Raw | ConvertFrom-Json
if ($sanctuaryDescriptor.Plugins.Name -contains 'SanctuaryFallRecovery') {
    throw 'The source project already refers to the experimental recovery plugin.'
}

New-Item -Path $sanctuaryTrial -ItemType Directory | Out-Null
foreach ($sanctuaryFolder in 'Config', 'Content') {
    Copy-Item -LiteralPath (Join-Path $sanctuarySource $sanctuaryFolder) -Destination $sanctuaryTrial -Recurse
}
New-Item -Path (Join-Path $sanctuaryTrial 'Plugins') -ItemType Directory | Out-Null
Copy-Item -LiteralPath $sanctuaryPlugin -Destination (Join-Path $sanctuaryTrial 'Plugins') -Recurse
$sanctuaryDescriptor.Plugins += @{Name = 'SanctuaryFallRecovery'; Enabled = $true}
$sanctuaryDescriptor | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $sanctuaryTrialProject -Encoding UTF8

$sanctuaryCharacterRelative = 'Content/FirstPerson/Blueprints/BP_FirstPersonCharacter.uasset'
$sanctuarySourceCharacter = Get-FileHash -LiteralPath (Join-Path $sanctuarySource $sanctuaryCharacterRelative)
$sanctuaryTrialCharacter = Get-FileHash -LiteralPath (Join-Path $sanctuaryTrial $sanctuaryCharacterRelative)
if ($sanctuarySourceCharacter.Hash -ne $sanctuaryTrialCharacter.Hash) {
    throw 'The copied pawn Blueprint does not match the saved disposable source.'
}
[PSCustomObject]@{
    source_project = $sanctuaryProject
    target_project = $sanctuaryTrialProject
    copied_pawn_blueprint_sha256 = $sanctuaryTrialCharacter.Hash
}
