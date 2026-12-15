[CmdletBinding()]
param([switch]$Morning)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$package = Join-Path $root '.local/package-NWShoreShipping-release/Windows'
$executable = Join-Path $package 'Sanctuary.exe'

foreach ($relative in @('Sanctuary.exe', 'Sanctuary/Binaries/Win64/Sanctuary-Win64-Shipping.exe',
                        'Sanctuary/Content/Paks/Sanctuary-Windows.pak', 'Sanctuary/Content/Paks/Sanctuary-Windows.utoc',
                        'Sanctuary/Content/Paks/Sanctuary-Windows.ucas')) {
    $file = Join-Path $package $relative
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "The local M01 Northwest Shore Shipping package is missing '$file'. Build or restore the separate package first."
    }
}

$preset = if ($Morning) { 'morning' } else { 'daylight' }
$mapName = if ($Morning) { 'L_BeachMorning' } else { 'L_BeachPreview' }
$userDirectory = Join-Path $root ".local/NWShoreShipping-user/$preset"
$configDirectory = Join-Path $userDirectory 'Saved/Config/Windows'
$config = Join-Path $configDirectory 'Engine.ini'
[System.IO.Directory]::CreateDirectory($configDirectory) | Out-Null
if (!(Test-Path -LiteralPath $config -PathType Leaf)) {
    @(
        '[/Script/EngineSettings.GameMapsSettings]'
        "GameDefaultMap=/Game/GeneratedLocal/Maps/$mapName.$mapName"
    ) | Set-Content -LiteralPath $config -Encoding Ascii
}

# Shipping reads the saved map setting. Keep each preset in its own user directory.
$unrealUserDirectory = $userDirectory.Replace('\', '/') + '/'
$arguments = '-NoSplash -windowed -ResX=1920 -ResY=1080 -ForceRes -UserDir="' + $unrealUserDirectory + '"'
Write-Host "Starting the local M01 Northwest Shore Shipping candidate ($preset)."
Start-Process -FilePath $executable -WorkingDirectory $package -ArgumentList $arguments -WindowStyle Normal
