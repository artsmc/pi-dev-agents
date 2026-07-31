# Tech Context
Last Updated: 2026-07-30

## Technology Stack
- **pi coding agent** — `@earendil-works/pi-coding-agent` (npm, global install). Minimal harness: read/bash/edit/write tools, Agent Skills, prompt templates, TypeScript extensions, session branching. Deliberately no built-in MCP client and no subagent tool.
- **LiteLLM proxy** — the single model gateway. Sandbox: `https://litellm-sandbox.piee-dev.co` (TEMP — permanent proxy TBD). OpenAI-compatible `/v1`, MCP gateway at `/mcp/`, virtual-key auth.
- **Agent Skills (SKILL.md)** — portable skill format shared with Claude Code; installable via `npx skills add <git-url>` (vercel-labs/skills CLI, works with internal GitLab over SSH).
- **bash + Python stdlib** — helper scripts stay zero-dependency (inherited convention from claude-dev-agents).
- **mcp.json** — declares the litellm-gateway MCP server (`/mcp/` on the sandbox proxy, bearer auth from `$LITELLM_API_KEY`, lazy lifecycle); no tools registered on the gateway yet.

## Development Setup
```bash
npm i -g @earendil-works/pi-coding-agent
git clone <internal gitlab>/pi-dev-agents && cd pi-dev-agents && ./install.sh
export LITELLM_API_KEY=<personal virtual key>   # shell profile; temp shared key in gitignored .env
```
`install.sh` symlinks `skills/*`, `agents/` (one dir link), `models.json`, `lib/`, `hooks/`, and `bin/` into `~/.pi/agent/` (idempotent, `.bak.<ts>` on conflict).

## Model Catalog (sandbox, verified live 2026-07-30 via GET /v1/models)
`claude-4.5-sonnet[-thinking]`, `claude-3.7-*`, `claude-3.5-sonnet`, `claude-3-haiku`, `gemini-2.5-flash-lite`, `gpt-oss-120b/20b`, `nemotron-super-120b`, `nemotron-nano-30b/9b/12b-vl`, `titan-embed-text-v2` (embeddings, not in models.json).

## Key Dependencies
- `@earendil-works/pi-coding-agent` (npm global) — the only install
- `LITELLM_API_KEY` + reachable LiteLLM proxy — the only runtime dependency
- No package.json, no pip installs — scripts are bash/Python-stdlib

## Constraints
- pi resolves `$LITELLM_API_KEY` from the process environment — the repo `.env` is reference only, not auto-loaded.
- pi ↔ LiteLLM uses `openai-completions`; Anthropic-native prompt caching / thinking blocks depend on LiteLLM translation. Escape hatch: a second provider block on pi's `anthropic-messages` API against a passthrough route for the build tier.
- `nemotron-nano-9b` leaks raw `</think>` content through the proxy — excluded from models.json; use `nemotron-nano-30b` for recon.
- LiteLLM MCP gateway auth: `Authorization: Bearer <key>` alone, or `x-litellm-api-key: Bearer <key>`. A raw key in the x- header fails even when Authorization is also present.
- pi also scans `~/.agents/skills/` — four unrelated skills (computer-use, find-skills, orca-cli, orchestration) load from there on this machine.
- The sandbox virtual keys are scoped to `llm_api_routes` — admin routes (`/user/new`, `/key/generate`, `/key/info`) need the proxy master key.
