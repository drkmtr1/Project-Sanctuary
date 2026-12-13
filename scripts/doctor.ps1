# Read-only local inventory. Does not install software or change settings.
[CmdletBinding()]
param([string]$UnrealRoot = "", [string]$BlenderPath = "")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
function Find-CommandPath([string]$Name) {
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { return $cmd.Source }
    return $null
}
function Read-Cim([string]$ClassName) {
    try { @(Get-CimInstance -ClassName $ClassName -ErrorAction Stop) } catch { @() }
}
$editor = @()
if ($UnrealRoot) {
    $candidate = Join-Path $UnrealRoot "Engine\Binaries\Win64\UnrealEditor.exe"
    if (Test-Path $candidate) { $editor += $candidate }
}
$engineParent = Join-Path $env:ProgramFiles "Epic Games"
foreach ($engineParent in @($engineParent, (Join-Path $env:USERPROFILE "Epic Games"))) {
  if (Test-Path $engineParent) {
    Get-ChildItem $engineParent -Directory -Filter "UE_*" | ForEach-Object {
        $candidate = Join-Path $_.FullName "Engine\Binaries\Win64\UnrealEditor.exe"
        if (Test-Path $candidate) { $editor += $candidate }
    }
  }
}
$blender = [System.Collections.Generic.List[string]]::new()
$blenderCommand = Find-CommandPath "blender.exe"
if ($blenderCommand) { $blender.Add($blenderCommand) }
if ($BlenderPath -and (Test-Path $BlenderPath)) { $blender.Add($BlenderPath) }
$blenderParent = Join-Path $env:ProgramFiles "Blender Foundation"
if (Test-Path $blenderParent) {
    Get-ChildItem $blenderParent -Directory | ForEach-Object {
        $candidate = Join-Path $_.FullName "blender.exe"
        if (Test-Path $candidate) { $blender.Add($candidate) }
    }
}
$gpu = @(Read-Cim "Win32_VideoController" | Select-Object Name, DriverVersion, VideoProcessor)
$computer = Read-Cim "Win32_ComputerSystem" | Select-Object -First 1
$os = Read-Cim "Win32_OperatingSystem" | Select-Object -First 1
$disk = @(Read-Cim "Win32_LogicalDisk" | Where-Object DriveType -eq 3 | Select-Object DeviceID, @{n="FreeGiB";e={[math]::Round($_.FreeSpace/1GB,1)}})
$tools = [ordered]@{}
foreach ($name in @("git","git-lfs","gh","codex","py","python","winget","nvidia-smi","gdalinfo")) { $tools[$name] = Find-CommandPath $name }
$vswhere = Join-Path ([Environment]::GetFolderPath("ProgramFilesX86")) "Microsoft Visual Studio\Installer\vswhere.exe"
$vs = @()
if (Test-Path $vswhere) { $vs = @(& $vswhere -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath) }
$report = [ordered]@{
  timestamp_utc = [DateTime]::UtcNow.ToString("o")
  os = $os.Caption; os_build = $os.BuildNumber
  ram_gib = if ($computer) { [math]::Round($computer.TotalPhysicalMemory/1GB,1) } else { $null }
  gpu = $gpu; disks = $disk; tools = $tools
  unreal_editor_candidates = @($editor | Sort-Object -Unique)
  blender_candidates = @($blender | Sort-Object -Unique)
  visual_studio_cpp_candidates = $vs
  notes = "Inventory only. Verify actual DX12/SM6/RT support, VRAM and driver in editor; WMI AdapterRAM is intentionally omitted. Paths are local/private."
}
$local = Join-Path $root "reports\local"
New-Item -ItemType Directory -Force -Path $local | Out-Null
$json = $report | ConvertTo-Json -Depth 6
$incomplete = -not $os -or -not $computer -or $gpu.Count -eq 0 -or $disk.Count -eq 0
$reportName = if ($incomplete) { "doctor-incomplete.json" } else { "doctor.json" }
$json | Set-Content -Encoding UTF8 (Join-Path $local $reportName)
$json
if ($incomplete) {
    Write-Warning "Hardware inventory is incomplete; the previous complete report was preserved. Retry with normal Windows access."
}
Write-Host "Local report: reports/local/$reportName"
