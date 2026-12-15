[CmdletBinding()]
param([switch]$Morning)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$package = Join-Path $root '.local/package-MainlandCoverShipping-candidate/Windows'
$executable = Join-Path $package 'Sanctuary.exe'
$required = @(
    'Sanctuary.exe', 'Sanctuary/Binaries/Win64/Sanctuary-Win64-Shipping.exe',
    'Sanctuary/Content/Paks/global.utoc', 'Sanctuary/Content/Paks/global.ucas',
    'Sanctuary/Content/Paks/Sanctuary-Windows.pak', 'Sanctuary/Content/Paks/Sanctuary-Windows.utoc',
    'Sanctuary/Content/Paks/Sanctuary-Windows.ucas'
)
foreach ($relative in $required) {
    if (!(Test-Path -LiteralPath (Join-Path $package $relative) -PathType Leaf)) {
        throw "The M01 mainland-cover Shipping package is missing '$relative'. Build or restore this separate package first."
    }
}

$preset = if ($Morning) { 'morning' } else { 'daylight' }
$mapName = if ($Morning) { 'L_BeachMorning' } else { 'L_BeachPreview' }
$userDirectory = Join-Path $root ".local/MainlandCoverShipping-user/$preset"
$configDirectory = Join-Path $userDirectory 'Saved/Config/Windows'
$config = Join-Path $configDirectory 'Engine.ini'
[System.IO.Directory]::CreateDirectory($configDirectory) | Out-Null
if (!(Test-Path -LiteralPath $config -PathType Leaf)) {
    @(
        '[/Script/EngineSettings.GameMapsSettings]'
        "GameDefaultMap=/Game/GeneratedLocal/Maps/$mapName.$mapName"
    ) | Set-Content -LiteralPath $config -Encoding Ascii
}

$unrealUserDirectory = $userDirectory.Replace('\', '/') + '/'
$arguments = '-dx12 -NoSplash -NoTraceServer -UDPMESSAGING_TRANSPORT_ENABLE=0 -windowed -ForceRes -ResX=1920 -ResY=1080 '
$arguments += '-UserDir="' + $unrealUserDirectory + '"'
Write-Host "Starting the local M01 mainland-cover Shipping candidate ($preset)."
Start-Process -FilePath $executable -WorkingDirectory $package -ArgumentList $arguments -WindowStyle Normal
