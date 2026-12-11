# Cost-aware adaptive model routing v1.0

Owner approved 2026-12-11. This is a reversible native Codex experiment, not an external router, billing cap, or promise of savings. Keep the existing ChatGPT sign-in. No API key or API billing, global config changes, purchased credits, new subscription, service, or new software is needed for this integration if the models and features are available to the signed-in account. Do not change authentication or buy credits.

## Defaults and roles

| Role | Requested model ID | Effort | Typical fit |
|---|---|---|---|
| Primary | gpt-6-luna | high | Routine tasks, coordination, evidence and continuity |
| visual_specialist | gpt-6.1-terra | medium | Actual image comparison or visual diagnosis |
| engineering_specialist | gpt-6.2-sol | medium | General engineering, unfamiliar tasks and implementation |
| advanced_engineer | gpt-6.2-sol | high | Complex debugging, integration and reasoning |
| escalation_specialist | gpt-6.3-astra | medium | Exceptional unresolved/high-consequence work |

Select Standard speed in the desktop composer and verify effective settings. The tracked .codex/config.toml defines project defaults, not a forced change of an existing thread's model. One concurrent spawned thread is configured, excluding the primary. Close finished specialists before starting another. Do not spawn nested agents. Parent and specialists inherit permissions/provider/MCP settings; role instructions are not separate sandboxes.

## Routing policy (applies to every task, including new ones)

Examples are illustrative, never a whitelist. Assess complexity, familiarity, uncertainty, required capabilities, consequences of error, and expected total usage (including retries, coordination and tool work). Prefer the cheapest available capable path, not the cheapest model regardless of quality.
- Execute directly when the primary can reliably complete and verify the task (downloads, known scripts, routine tests, simple edits, logs, docs, Git).
- For unfamiliar tasks, inspect just enough to classify them. If the right approach is still unclear, use engineering_specialist as the general-purpose fallback; use visual_specialist when actual perceptual analysis is the bottleneck.
- Select advanced_engineer directly for complex reasoning, shaders, cross-system integration, or debugging when justified. Skip unnecessary intermediate levels.
- Use escalation_specialist only for a bounded high-value problem where lower-cost approaches are inadequate or the consequences justify it. One Astra escalation per task before reassessment; do not repeatedly retry. Prefer an established simpler approach, report a blocker or seek the owner's decision if needed.
- Reassess when tests fail, APIs are unsupported, evidence conflicts, defects persist, performance regresses or progress stalls. Self-reported confidence alone is insufficient.
- A missing role/model/effort is not a development blocker. Verify available models in the installed client; if a requested specialist fails to spawn, use the closest appropriate available specialist or a supported built-in agent with explicit model/effort. Record the actual effective model if visible, or unknown if not. Never silently claim the intended model ran. Do not automatically substitute an expensive model for routine work. If delegation is unavailable or Luna cannot reliably coordinate, select Sol Medium as primary in the UI and continue using the same policy where possible.
- Return control to the primary after every bounded assignment. Review diffs, outputs and objective tests before accepting; if needed, request a focused engineering review rather than duplicating whole investigations. Never allow routing uncertainty to halt useful development.

## Resource and usage controls

One specialist at a time. One writer/editor controller at a time; wait for completion before parent edits overlapping files or touches the editor. Do not run competing shader builds, GPU renders, heavy GIS jobs or asset generation on EVO-2. Route by task capability, not rigid table; do not delegate merely because a specialist exists. Give one concise task, relevant file paths, constraints, actual error evidence and success criteria; require succinct handoffs. Do not flood the main context with raw logs; store local output and inspect targeted sections. No unnecessary repeated reviews, benchmarks, arbitrary retry loops or broad reads. Do not switch speed tiers automatically. No paid credits or API usage as fallback. Preserve working builds.

## Adoption and acceptance (local Codex Desktop)

1. Before pulling, stop active work at a safe checkpoint; inspect git status and current branch. The old repository ignored .codex/config.toml, so an existing local file could be overwritten by checkout/pull. If it exists and is untracked, make a private backup outside the checkout before syncing. Preserve any local MCP settings separately and never commit credentials. If local changes or divergent commits exist, reconcile without reset/force/stash of sensitive files; ask owner only for conflicts requiring a decision. Do not overwrite active development.
2. Pull the approved integration using git pull --ff-only from a clean compatible branch. Read AGENTS.md and this document. Start a new local trusted project thread; trust only the inspected repository. Select GPT-6 Luna / High / Standard under the composer; session choices can override defaults. Confirm effective configuration via supported UI/client diagnostics. Keep user/global config and authentication unchanged. Use existing supported desktop MCP settings or local scripting fallback; no need to install CLI.
3. Run `py -3.12 scripts/validate_agents.py` (or Python 3.11+). This verifies TOML syntax, exact project policy fields, names/model IDs/efforts, and rejects extra keys in tracked routing config to avoid accidentally committing local MCP/auth/security settings. It does NOT prove runtime support or billing.
4. Smoke-test one available specialist at a time, using a tiny read-only task with evidence. Verify the requested role, model and effort from client metadata if exposed; otherwise record requested versus observed/unknown. Confirm tool access and close each thread before starting the next. Do not run costly repeated smoke tests or force unavailable roles. Record missing features and use fallback. Check parent remains active, permissions unchanged, concurrency and single-editor discipline.
5. Resume the actual next unfinished Sanctuary task. Prove routing with a real bounded useful change, verify results and maintain STATUS.md. If Luna fails repeatedly to classify/verify, switch to Sol Medium for the parent rather than burning usage.
6. Compare similar useful completed tasks with a single-agent baseline where practical, without duplicating entire development solely for an experiment. Use available desktop usage analytics/Settings > Usage (including subagents where shown), same speed, similar complexity, track accepted outcome, retries, observed usage, elapsed work and quality. No claim of savings from model rates alone; additional subagent context and tools can offset them. Do not infer account entitlements from a successful TOML parse. Keep private usage details in reports/local/; update STATUS.md with concise non-sensitive results.

## Rollback

No custom orchestration application to uninstall. To disable delegation temporarily, instruct the parent not to spawn agents and choose Sol Medium or another available model. To permanently disable project routing, change the tracked project defaults deliberately (agents.enabled = false; desired primary model/effort), update validator expectations and docs together, or revert the integration commit if safe. Restart local session and verify effective settings. Do not revert unrelated owner development or erase MCP settings.

Official references, verified 2026-12-11:
- https://learn.chatgpt.com/docs/agent-configuration/subagents
- https://learn.chatgpt.com/docs/config-file/config-reference
- https://learn.chatgpt.com/docs/models
- https://learn.chatgpt.com/docs/pricing
- https://help.openai.com/en/articles/20001625-understanding-chatgpt-and-codex-usage-limits
