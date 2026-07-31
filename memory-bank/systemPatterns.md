# System Patterns
Last Updated: 2026-07-30

## Architecture Overview
```
dev shell (LITELLM_API_KEY)
   └── pi (harness: tools, skills, AGENTS.md, sessions)
        ├── ~/.pi/agent/models.json ──► LiteLLM proxy /v1 (one endpoint, all providers)
        │                                 ├── Anthropic (build tier)
        │                                 ├── Google    (longcontext tier)
        │                                 ├── OpenAI/oss(general tier)
        │                                 └── NVIDIA    (recon + bulk tiers)
        ├── ~/.pi/agent/skills/* ──► symlinks into this repo's skills/
        └── (future) pi-mcp-adapter ──► LiteLLM /mcp/ gateway (central MCP servers)
```

## Component Relationships
- `models.json` (repo) → symlinked to `~/.pi/agent/models.json` → defines the `litellm` provider pi talks to
- `skills/*` (repo) → symlinked per-dir into `~/.pi/agent/skills/` → discovered by pi at startup
- `agents/` (repo, 19 personas + modules/) → single dir symlink into `~/.pi/agent/skills/agents` → pi discovers `agents/<name>/SKILL.md` recursively
- `lib/`, `hooks/`, `bin/` (repo) → symlinked to `~/.pi/agent/{lib,hooks,bin}` → PM-DB library, pm-db hook, helper CLIs
- `mcp.json` (repo) → litellm-gateway MCP server (bearer via `$LITELLM_API_KEY`, lazy lifecycle)
- `AGENTS.md` (repo) → loaded by pi as project context when working in this repo → carries the routing policy
- `.env` (gitignored) → reference for the dev's shell export; pi never reads it directly
- LiteLLM proxy → owns provider keys, budgets, MCP servers; this repo only references its aliases

## Key Technical Decisions
- **Tier routing over model pinning.** `AGENTS.md` (in the agent's context) maps use cases → LiteLLM aliases: build → claude-4.5-sonnet, longcontext → gemini-2.5-flash-lite, general → gpt-oss-120b, recon → nemotron-nano-30b, bulk → nemotron-super-120b. The `name` field in models.json carries the tier label so `/model` doubles as the routing menu.
- **Proxy owns policy, repo owns selection.** Fallbacks, retries, spend caps, provider keys, MCP registration all live in LiteLLM config; this repo only names aliases and picks per-task tiers.
- **Model-agnostic quality gates.** Lint/build/test gates decide done-ness, never the model's own claim — this is what makes cheap-tier routing safe (see prove-it-live-before-done).
- **CLI-first for integrations; LiteLLM MCP gateway as escape hatch.** Convert MCP-backed skills to CLI/`curl` (the `glab` pattern). MCPs worth keeping get registered centrally on the proxy and bridged via pi-mcp-adapter — one remote endpoint, not N local servers.
- **Symlink install, never copy.** Clone lives in a stable location; `install.sh` links back to the live checkout; `git pull` alone updates every machine.

## Design Patterns
| Layer | Pattern |
|---|---|
| Reasoning skills | Verbatim copy; only fix cross-references to unported skills |
| Integration skills | Copy scripts/references untouched; strip MCP workflows → CLI/curl or gateway note |
| Hooks | pm-db hook ported as Python (`hooks/pm-db/on-agent-assign.py`); TS extensions for Stop sound / shadow-snapshot still open |
| Agent personas / teams | 19 personas ported as skill dirs under `agents/` (+ modules/ references); pi discovers them via one symlink — tmux/bash spawning still future |
| Python tools (PM-DB, quality gates) | Copied unchanged — `lib/project_database.py`, `bin/pm-db-import`, etc. (zero-dep stdlib) |
| CLAUDE.md | AGENTS.md (pi loads it natively) |
