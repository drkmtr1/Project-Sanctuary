# Owner setup — Windows native

Use the RTX 5090 desktop first; reserve at least 250 GB free SSD space for engine, derived data, shaders and builds (planning allowance, not a measured requirement). Use a short local NTFS path, not OneDrive or a network share. Keep the EVO-X2 optional until the first walk works.

## Required one-time installs
1. Latest stable GPU driver: https://www.nvidia.com/en-us/drivers/ (AMD secondary: https://www.amd.com/en/support/download/drivers.html). Reboot if requested.
2. Git for Windows, including Git LFS: https://git-scm.com/download/win. GitHub CLI optional https://cli.github.com/; sign in with gh auth login if needed. Do not paste tokens in chat or commit credentials.
3. Codex local CLI: https://github.com/openai/codex (Windows installer from official README or verified Windows release); alternatively ChatGPT desktop app with native Windows Codex: https://learn.chatgpt.com/docs/app/windows. Sign in with your ChatGPT account. Use local workspace, not cloud execution/WSL for editor work.
4. Epic Games Launcher and Unreal Engine: https://www.unrealengine.com/download. Sign in, accept the engine license if acceptable, install UE 5.9 latest non-preview patch if available. Confirm version under Library; if not available, choose supported stable UE5 version after Codex compatibility check (MCP not guaranteed). Include Windows platform support; skip unrelated platforms, source/debug symbols if not needed. Never install a preview just to obtain MCP.
5. Visual Studio Community 2026: https://visualstudio.microsoft.com/downloads/; choose Game development with C++, MSVC toolset supported by installed UE, Windows SDK and Unreal integration tools where offered. UE docs for your exact version take precedence; a compatible VS 2022 toolset may be needed for older engine versions. A full IDE is not required if compatible Build Tools suffice. First Blueprint prototype can precede C++ toolchain.
6. Blender stable LTS (prefer supported 4.5 LTS or newer stable compatible version): https://www.blender.org/download/
7. Python 3.12 x64: https://www.python.org/downloads/windows/ (enable py launcher). GIS packages use separate venv; do not alter Blender or Unreal embedded Python. QGIS LTR optional GUI: https://qgis.org/download/. Codex can install GIS Python wheels/conda environment as needed.

## Clone and launch Codex
In PowerShell:
```powershell
New-Item -ItemType Directory -Force C:\Projects | Out-Null
Set-Location C:\Projects
git clone https://github.com/drkmtr1/Project-Sanctuary.git
Set-Location Project-Sanctuary
git lfs install
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/doctor.ps1
codex
```
If already cloned, use that checkout; don't clone over it. If a path is not on PATH, restart terminal or give Codex the installation location. If PowerShell script policy blocks it, inspect script then follow your local policy; do not globally weaken execution policy. The doctor is inventory only, does not install or download anything.

First Codex message:
> Read AGENTS.md, STATUS.md and docs/START-HERE.md. You are the sole local implementation agent for Sanctuary. Start T01 and then T02 in the roadmap. Inspect and use the actual Windows hardware and tools. Install routine missing free dependencies when I approve; set up Unreal editor automation, create the real project, and get a working first-person prototype. Continue through M01 in testable slices. Do not stop at a plan; run, test and repair. Ask me only for actual account, permission, licensing or visual-acceptance blockers. Keep STATUS.md current.

If starting in desktop Codex instead, open the cloned folder as a local project and paste the same message. GitHub web Codex cannot verify your local GPU/editor. No need for both app and CLI if one works, but CLI is convenient for MCP.

## Later, only as Codex requests
- QGIS, GDAL/rasterio, pyproj and geopandas; use approved free packages and lock versions after first successful environment.
- Fab assets, photogrammetry tooling (COLMAP/RealityCapture if license acceptable), Cesium and Google API are optional. No paid service, external account, cloud GPU, Google API key or whole-island download for M01.
- Owner may supply original public-place reference photos/audio in reference/private/ (ignored); keep EXIF/private information out of publication.
