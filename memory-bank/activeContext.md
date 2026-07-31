# Active Context
Last Updated: 2026-07-30

## Current Focus
Mass port is complete repo-side (2026-07-30): 40 skills, 19 agent personas (+15 module reference files), PM-DB tooling (`lib/`, `bin/`, `hooks/pm-db`), mcp.json gateway config, theme, and cline-docs hub. Remaining work splits into repo-side (git init + remote, jira-reader port, TS extensions) and proxy-admin-side (per-user keys, MCP registration, permanent proxy cutover).

## Recent Changes
- **Mass port from claude-dev-agents**: `skills/` grew from 2 to 40 (mastra-* suite ×13, memory-bank-*, document-hub-*, spec-plan/spec-review, start-phase-plan/execute, pm-db, feature-new, benchmark, skill-creator, subagents, diagnose-from-raw-symptom, steer/scope/menu behavior skills, quality-assess skills, and more)
- **Agent personas ported**: `agents/` with 19 personas (team-lead, spec-writer, security-auditor, mastra-*, nextjs-*, etc.) + `agents/modules/` reference docs; discovered by pi via a single `agents` symlink into `~/.pi/agent/skills/`
- **PM-DB tooling copied**: `lib/project_database.py`, `bin/` (bash-quiet, run-quiet, export-agents.py, pm-db-import), `hooks/pm-db/on-agent-assign.py` (Python hook — TS extension route still open)
- **`mcp.json` added**: litellm-gateway server (`https://litellm-sandbox.piee-dev.co/mcp/`, bearer auth via `$LITELLM_API_KEY`, lazy lifecycle)
- **install.sh expanded**: now links skills/*, agents/, models.json, lib/, hooks/, bin/
- `themes/claude-dark.json` and `cline-docs/` document hub added
- Earlier same day: scaffold proven end-to-end (pi → LiteLLM sandbox → all four providers), key rotated to `sk-` temp key, MCP gateway handshake verified (zero tools registered)

## Next Steps
- Git: initial commit + internal GitLab remote (still zero commits)
- Proxy admin: register MCP servers on the gateway (sonarqube first — restores the dropped gitlab-maintainer workflow); create internal users + personal virtual keys (daily key budget + weekly user budget)
- Port `jira-reader` as the CLI-first proof case (JQL + issue GET via curl)
- Spike a pi TypeScript extension for remaining hook needs (Stop sound, shadow-snapshot equivalents) — pm-db hook exists as Python
- Swap sandbox baseUrl + creds when the permanent proxy lands; revoke shared temp key after per-user keys exist

## Blockers
- Permanent LiteLLM proxy URL/creds not yet available (sandbox is temp)
- Per-user keys and MCP registration need the proxy master key (admin-side, not self-serve)

## Learnings
- pi discovers agent personas recursively — one `agents/` dir symlink into `~/.pi/agent/skills/` covers all 19 personas
- pi's first `-p` run picked up 4 extra skills from `~/.agents/skills/` — pi scans that dir too
- `nemotron-nano-9b` leaks `</think>` through the proxy (likely missing reasoning-content merge in that deployment's config) — flag to proxy owner
- MCP gateway rejects a raw key in `x-litellm-api-key` even with a valid Authorization header present
