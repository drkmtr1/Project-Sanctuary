# Current state — foundation v0.1-dev

Updated: 2026-12-11

- Status: initial repository seed; no Unreal project, downloaded terrain, assets, local Windows benchmarks or packaged build yet.
- Foundation commit: `149264967141ac439d25e7aa9fdddcda06fe8586` (22 files, verified GitHub tree).
- Current owner environment: EVO-2 Windows workstation, Codex Desktop (local workspace). RTX 5090 unavailable; defer Ultra/Cinematic benchmarking. Measure actual RAM/GPU budget and engine capability; no BIOS changes.
- Approved routing v1.0: native Codex project config and four specialist roles; adaptive capability-based routing, Luna High primary default, Standard speed, one specialist at a time. See docs/MODEL-ROUTING.md. Local adoption and runtime tests pending; no usage savings measured. Before syncing, preserve any previously ignored local .codex/config.toml (may contain MCP settings) outside Git.
- Routing static acceptance: 5/5 new Python unit tests passed in Linux, plus the validator passed for all five TOML files. All seven tested file contents matched GitHub blob hashes in integration commit `3426066eaa06ae04d1a5d576efd14e47d991f1af`. This is not a local Codex runtime/entitlement or usage test.
- Active milestone: M01 Return to Kailua.
- Next task: locally validate routing with scripts/validate_agents.py and a bounded smoke test as described in docs/MODEL-ROUTING.md; then continue T01/T02/T03 or the latest actual local task. Do not restart completed local work.
- Run: from repo root, `powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/doctor.ps1` (or run script directly in PowerShell). Run Python checks with `py -3.12 -m unittest discover -s tests -v`.
- Evidence: 4/4 pure Python tests passed in a Linux test environment using the three exact GitHub blobs (pipeline/geo_frame.py, tests/test_geo_frame.py, config/aoi.json), verified by matching Git blob SHA-1. This does not validate the actual Unreal axis convention, GIS coverage, or Windows doctor script.
- Current blockers: local Windows installations/permissions and exact data coverage unverified. Direct git clone in the test environment was unavailable due to DNS; repository tree verified via GitHub connector. PowerShell/Unreal/GPU execution not tested here.
- After each session replace this snapshot with actual result, commit/ref, local artifact paths, tests/screenshots and smallest next task. Keep private absolute paths in local reports only.
