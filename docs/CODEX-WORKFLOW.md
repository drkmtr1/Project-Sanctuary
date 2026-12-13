# Codex — local development and automation

Use the owner's existing Codex Desktop with the repository open as a local native Windows workspace on EVO-2. No separate CLI install is required. Use native Windows editor/tool processes and verify local GPU access. AGENTS.md is persistent guidance. Start each new session with "Continue from STATUS.md. Execute the next unfinished task, test, update status." Owner should not need a separate ChatGPT chat.

## Native model routing
Follow docs/MODEL-ROUTING.md for configuration validation, capability-based routing, local activation and usage comparison. Default primary Luna High; select Standard speed in the UI. Use a single bounded specialist only where useful. Do not change global configuration, API authentication or spend credits. Preserve existing local work and MCP settings when syncing the tracked project config.

## Editor integration (version-dependent)
Epic official Unreal MCP: https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor
Experimental feature documented for 5.9. Verify installed stable patch/plugin availability; open the actual project. Follow the docs' Enable Plugins step and restart editor. Verify server status and loopback endpoint in editor preferences. Use Unreal Assistant external Codex integration if available; alternatively generate Codex client config via editor UI or console:
```
ModelContextProtocol.GenerateClientConfig Codex
```
Inspect generated config and endpoint; it is write-once if existing config, so merge only the relevant entry instead of overwriting. Use the desktop app's supported MCP configuration workflow with the actual endpoint, preserving existing settings. Consult official documentation for the installed app version. The following is an alternative only if the standalone CLI is already available or the owner chooses it:
```powershell
codex mcp add unreal-mcp --url <verified-local-endpoint>
codex mcp list
```
Do not execute placeholder literally; read the endpoint in editor. Keep loopback, no external forwarding. The project .codex/config.toml is now tracked and intentionally contains only routing defaults. Keep machine-specific MCP endpoints, credentials and private paths in supported private user settings; do not add them to the tracked file or overwrite the shared defaults. Restart agent session after changes. First call read-only inspect scene, then spawn/delete one disposable actor, save only intentional changes. Record tool availability and errors. If unavailable use UE Python Editor Script Plugin, editor commandlets (verify supported flags/version), Blueprint/C++ and local CLI; never block the project on MCP.

Optional documentation MCP (configure through the desktop app where supported; CLI alternative shown below):
```powershell
codex mcp add openaiDeveloperDocs --url https://developers.openai.com/mcp
codex mcp list
```
Official Codex docs: https://github.com/openai/codex and https://learn.chatgpt.com/docs/cli. Do not add random third-party servers. Use Blender background Python scripts (`blender --background --python path/to/script.py`), versioned source and reproducible exports; inspect any community Blender MCP before installation, pin revision and use least privilege only if it demonstrably helps.

## Execution cycle
Inspect -> change small slice -> run/test -> capture screenshot -> review actual image/log -> repair -> retain last good build -> update STATUS.md. For actual GUI interactions use supported local tools/owner intervention only where needed. If agent cannot see screenshots, save local captures and ask owner for visual feedback; do not claim inspection. Never pretend local machine actions succeeded in cloud.
- Keep normal permissions and ask for approvals as required. Avoid destructive or broad shell permissions; no API keys in source.
- Codex may use winget/free packages after reviewing official identity/version and obtaining permission if required. No paid license, subscriptions, account provisioning, driver changes or admin installs silently.
- Version pin engine patch, Python dependencies and asset release once validated; document exact installed paths in ignored local report.
- Inspect changes and synchronize meaningful, verified checkpoints to GitHub main under the owner's standing authorization; verify the remote after each push or merge. Keep incomplete experiments off main and exclude secrets, private metadata, restricted assets, generated caches and large local data. Never force-push or bypass protections.
- Maintain enough local provenance and scripts to rebuild from clean checkout. At each completion, tell owner exactly how to launch and what visible improvement was made. Keep owner interactions focused on actual experience.
