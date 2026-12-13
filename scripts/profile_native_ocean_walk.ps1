$ErrorActionPreference = 'Stop'
$path = Join-Path $PSScriptRoot 'profile_walk_v36.ps1'
$source = Get-Content -LiteralPath $path -Raw
$source = $source.Replace('$root = Split-Path -Parent $PSScriptRoot', '$root = (Get-Location).Path')
$source = $source.Replace('.local\package-walkprofile-v36-nozen\Windows', '.local\package-native-ocean-walkprofile\Windows')
$source = $source.Replace('walkprofile-v36-', 'native-ocean-walkprofile-')
$source = $source.Replace('SanctuaryV36Walk', 'SanctuaryNativeOceanWalk')
Invoke-Expression $source
