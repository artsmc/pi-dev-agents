# Progress
Last Updated: 2026-07-30

## What's Working
- ✅ pi installed globally; `install.sh` symlinks skills/*, agents/, models.json, lib/, hooks/, bin/ into `~/.pi/agent/`
- ✅ `pi --list-models litellm` shows all 7 tier models with correct context/thinking/image flags
- ✅ End-to-end pi run through the LiteLLM sandbox (`claude-4.5-sonnet` and `nemotron-nano-30b`), skills loaded
- ✅ **40 skills ported** (mastra suite, memory-bank/document-hub systems, spec-plan/review, start-phase plan/execute, pm-db, feature-new, benchmark, skill-creator, subagents, quality-assess, behavior skills, prove-it-live-before-done, gitlab-maintainer)
- ✅ **19 agent personas** in `agents/` + `agents/modules/` reference docs, discovered by pi via one dir symlink
- ✅ **PM-DB tooling**: `lib/project_database.py`, `bin/` utilities (bash-quiet, run-quiet, export-agents.py, pm-db-import), `hooks/pm-db/on-agent-assign.py`
- ✅ `mcp.json` — litellm-gateway registered (bearer via `$LITELLM_API_KEY`, lazy lifecycle)
- ✅ `themes/claude-dark.json`; `cline-docs/` document hub initialized
- ✅ Both temp keys tested against `/v1/models` + chat completions; current key: the `sk-` one in `.env`
- ✅ LiteLLM MCP gateway handshake (`/mcp/`, streamable HTTP, session flow) — empty tool list for now

## What's Left to Build
- ⏳ Initial git commit + internal GitLab remote (everything is still untracked)
- ⏳ Per-user virtual keys + daily/weekly budgets (proxy admin; plan documented in session 2026-07-30)
- ⏳ MCP servers registered on the gateway (sonarqube → jira → miro)
- ⏳ jira-reader port (CLI-first proof case)
- ⏳ pi TypeScript extension for remaining hook equivalents (Stop sound, shadow-snapshot); pm-db hook exists as Python
- ⏳ Permanent proxy cutover (baseUrl + creds swap, revoke shared temp key)

## Current Status
Library port essentially complete repo-side — skills, agents, PM-DB tools, hooks, MCP config all in place and installed via symlinks. Blocked-on-admin items (per-user keys, MCP registration, permanent proxy) are the critical path; only git init/remote, jira-reader, and TS extension spike remain self-serve.

## Known Issues
- 2026-07-30 — pi budget/limits enforcement is entirely LiteLLM-side: stack a `1d` budget on the key with a `7d` budget on the internal user; both checked per request. `internal_user` role self-serves keys via invite links.
- 2026-07-30 — pi talks openai-completions to the proxy, so Anthropic caching/thinking rides LiteLLM's translation; passthrough provider block is the fallback if build-tier cache perf matters.
- 2026-07-30 — skills.sh CLI (`npx skills add`) accepts arbitrary git URLs incl. self-hosted GitLab over SSH; the public registry never sees private repos.
