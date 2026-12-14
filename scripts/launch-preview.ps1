param([switch]$Morning, [switch]$Previous, [switch]$Prior)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if ($Previous -and $Prior) { throw 'Choose only one fallback: -Previous or -Prior.' }
$packageName = if ($Previous) { 'Win64-Shipping-v17' } elseif ($Prior) { 'Win64-Shipping-v45' } else { 'Win64-Shipping-v46' }
$package = Join-Path $root (Join-Path 'artifacts' $packageName)
$executable = Join-Path $package 'Sanctuary.exe'
if (-not (Test-Path -LiteralPath $executable)) { throw "Missing local Shipping build: $executable" }
Write-Host 'Prototype controls: WASD move, mouse look or arrow keys look, Left Shift toggle sprint, R reset, Escape pause/resume, Q quit, I controls and credits, L Lanikai viewpoint. (Arrow keys and Q apply to the current build.)'
Write-Host 'The local terrain and water are provisional; missing data and datum differences remain.'
Write-Host 'Top-left: local grid east/north meters and approximate grid heading (0=N, 90=E).'
$configDir = Join-Path $env:LOCALAPPDATA 'Sanctuary\Saved\Config\Windows'
$configFile = Join-Path $configDir 'Engine.ini'
$section = '[/Script/EngineSettings.GameMapsSettings]'
$map = if ($Morning) { '/Game/GeneratedLocal/Maps/L_BeachMorning' } else { '/Game/GeneratedLocal/Maps/L_BeachPreview' }
# Shipping ignores command-line startup maps. Update only the relevant saved setting.
if (Get-Process -Name 'Sanctuary-Win64-Shipping' -ErrorAction SilentlyContinue) {
    throw 'Close the running Sanctuary preview before switching its startup map.'
}
New-Item -ItemType Directory -Path $configDir -Force | Out-Null
$lines = [System.Collections.Generic.List[string]]::new()
if (Test-Path -LiteralPath $configFile) { $lines.AddRange([string[]](Get-Content -LiteralPath $configFile)) }
$matches = @(); for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i].Trim() -ieq $section) { $matches += $i } }
if ($matches.Count -gt 1) { throw "Duplicate map settings sections in $configFile; preserve the file and resolve them manually." }
if ($matches.Count -eq 0) { $lines.Add($section); $lines.Add("GameDefaultMap=$map") }
else {
    $start = $matches[0]; $end = $start + 1
    while ($end -lt $lines.Count -and $lines[$end].Trim() -notmatch '^\[') { $end++ }
    $keys = @(); for ($i = $start + 1; $i -lt $end; $i++) { if ($lines[$i] -match '^\s*GameDefaultMap\s*=') { $keys += $i } }
    if ($keys.Count -gt 1) { throw "Duplicate GameDefaultMap entries in $configFile; preserve the file and resolve them manually." }
    if ($keys.Count -eq 1) { $lines[$keys[0]] = "GameDefaultMap=$map" } else { $lines.Insert($end, "GameDefaultMap=$map") }
}
Set-Content -LiteralPath $configFile -Value $lines -Encoding UTF8
$arguments = '-windowed -ResX=1920 -ResY=1080 -ForceRes'
Start-Process -FilePath $executable -WorkingDirectory $package -ArgumentList $arguments
