param()
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$package = Join-Path $root 'artifacts\Win64-NativeOcean-Candidate'
$executable = Join-Path $package 'Sanctuary.exe'
if (-not (Test-Path -LiteralPath $executable)) { throw "Missing local native-ocean candidate: $executable" }
if (Get-Process -Name 'Sanctuary-Win64-Shipping' -ErrorAction SilentlyContinue) { throw 'Close the running Sanctuary preview first.' }
Write-Host 'Experimental native-ocean preview. The current day/morning choice is shared with the regular launcher.'
Write-Host 'WASD move; mouse or arrow keys look; Shift sprint; R reset; Escape pause; Q quit; I information; L Lanikai.'
Write-Host 'Chrome Remote Desktop requires Relative mouse mode for unrestricted mouse look.'
Start-Process -FilePath $executable -WorkingDirectory $package -ArgumentList '-windowed -ResX=1920 -ResY=1080 -ForceRes'
