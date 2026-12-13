# Local commands

From repository root:
- Doctor: powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/doctor.ps1
- Non-default Unreal path: powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/doctor.ps1 -UnrealRoot "D:\Epic\UE_5.9"
- Tests: py -3.12 -m unittest discover -s tests -v
- Routing configuration: py -3.12 scripts/validate_agents.py (static checks only; local runtime verification in docs/MODEL-ROUTING.md).
- Codex: open repository root in existing Codex Desktop as a local Windows workspace; standalone CLI optional.
- Version: git rev-parse HEAD; git status --short

The locally packaged v40 prototype runs with `powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/launch-preview.ps1`; use `-Prior` for v39 or `-Previous` for the owner-tested v17. These local packages and imported assets are excluded from Git. See STATUS.md for actual verification, limitations and required local data; a checkout alone does not contain a packaged game. The source-engine packaging used the installed local Unreal 5.9 build and is documented in the local package log.
