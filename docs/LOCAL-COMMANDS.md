# Local commands

From repository root:
- Doctor: powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/doctor.ps1
- Non-default Unreal path: powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/doctor.ps1 -UnrealRoot "D:\Epic\UE_5.9"
- Tests: py -3.12 -m unittest discover -s tests -v
- Routing configuration: py -3.12 scripts/validate_agents.py (static checks only; local runtime verification in docs/MODEL-ROUTING.md).
- Codex: open repository root in existing Codex Desktop as a local Windows workspace; standalone CLI optional.
- Version: git rev-parse HEAD; git status --short

T02 must create reusable scripts for editor launch, tests and Win64 packaging based on detected engine path; do not hard-code an unverified path or build flags. Add exact working commands here after verifying. T03 must add bounded acquire/prepare commands. No actual UE package exists yet.
