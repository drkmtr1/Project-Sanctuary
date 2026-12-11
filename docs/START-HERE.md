# Owner setup — Windows native

Use the EVO-2 first (the owner's only currently available workstation). Codex Desktop is already installed. Reserve about 250 GB free SSD space for engine, derived data, shaders and builds (planning allowance, not a measured requirement). Use a short local NTFS path, not OneDrive or a network share. The RTX 5090 is deferred; do not wait for it. Inspect actual GPU driver, OS-visible RAM and shared GPU memory budget; do not change BIOS/UMA settings.

## Required one-time installs
1. AMD Radeon GPU driver: https://www.amd.com/en/support/download/drivers.html. Check current supported driver for the EVO-2 (prefer the system vendor's validated driver if needed). Update only if necessary and with owner approval; reboot if requested.
2. Git for Windows, including Git LFS: https://git-scm.com/download/win. GitHub CLI optional https://cli.github.com/; sign in with gh auth login if needed. Do not paste tokens in chat or commit credentials.
3. Codex Desktop is already installed; no separate CLI required. Open the repository as a local Windows workspace. Ensure commands and editor tools run against native Windows paths and the local GPU, not a remote/cloud workspace.
4. Epic Games Launcher and Unreal Engine: https://www.unrealengine.com/download. Sign in, accept the engine license if acceptable, install UE 5.9 latest non-preview patch if available. Confirm version under Library; if not available, choose supported stable UE5 version after Codex compatibility check (MCP not guaranteed). Include Windows platform support; skip unrelated platforms, source/debug symbols if not needed. Never install a preview just to obtain MCP.
5. Visual Studio Community 2026: https://visualstudio.microsoft.com/downloads/; choose Game development with C++, MSVC toolset supported by installed UE, Windows SDK and Unreal integration tools where offered. UE docs for your exact version take precedence; a compatible VS 2022 toolset may be needed for older engine versions. A full IDE is not required if compatible Build Tools suffice. First Blueprint prototype can precede C++ toolchain.
6. Blender stable LTS (prefer supported 4.5 LTS or newer stable compatible version): https://www.blender.org/download/
7. Python 3.12 x64: https://www.python.org/downloads/windows/ (enable py launcher). GIS packages use separate venv; do not alter Blender or Unreal embedded Python. QGIS LTR optional GUI: https://qgis.org/download/. Codex can install GIS Python wheels/conda environment as needed.

## Clone and open in Codex Desktop
In PowerShell:
```powershell
$Projects = Join-Path $env:USERPROFILE 'Projects'
New-Item -ItemType Directory -Force $Projects | Out-Null
Set-Location $Projects
git clone https://github.com/drkmtr1/Project-Sanctuary.git
Set-Location Project-Sanctuary
git lfs install
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/doctor.ps1
```
Open the Project-Sanctuary subfolder of your Windows user-profile Projects directory (usually `%USERPROFILE%\Projects\Project-Sanctuary`) in Codex Desktop as a local project. Keep the actual checkout path local; resolve paths relative to the workspace rather than hard-coding a username. If already cloned, use that checkout; don't clone over it. With a clean working tree, use git pull --ff-only to receive the updated instructions. If a path is not on PATH, restart terminal or give Codex the installation location. If PowerShell script policy blocks it, inspect script then follow your local policy; do not globally weaken execution policy. The doctor is inventory only, does not install or download anything.

Before updating an existing clone, follow the safe sync and private configuration backup in docs/MODEL-ROUTING.md (the previous .codex/config.toml was ignored). Select Luna High / Standard in the desktop composer, verify local project trust and run the routing validation. Existing local work is authoritative; do not restart completed tasks.

First Codex message:
> Read AGENTS.md, STATUS.md, docs/START-HERE.md and docs/MODEL-ROUTING.md. You are the primary local implementation agent for Sanctuary. Validate adaptive routing, then resume the latest unfinished roadmap task (T01/T02 if not started). Use my EVO-2 as the primary and only available workstation; the RTX 5090 is unavailable. Inspect and use the actual Windows hardware and tools, start with a scalable 1080p profile and measure performance. Do not require RTX hardware. Install routine missing free dependencies when I approve; set up Unreal editor automation, create the real project, and get a working first-person prototype. Continue through M01 in testable slices. Do not stop at a plan; run, test and repair. Ask me only for actual account, permission, licensing or visual-acceptance blockers. Keep STATUS.md current.

Paste the first message into Codex Desktop. Use its supported local MCP configuration or Unreal scripting fallback; the standalone CLI is optional, not a prerequisite. GitHub web/cloud execution cannot verify your local GPU/editor.

## Later, only as Codex requests
- QGIS, GDAL/rasterio, pyproj and geopandas; use approved free packages and lock versions after first successful environment.
- Fab assets, photogrammetry tooling (COLMAP/RealityCapture if license acceptable), Cesium and Google API are optional. No paid service, external account, cloud GPU, Google API key or whole-island download for M01.
- Owner may supply original public-place reference photos/audio in reference/private/ (ignored); keep EXIF/private information out of publication.
