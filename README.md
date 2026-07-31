# pi-dev-agents — pi Development Environment

**Status:** library port complete (repo-side) — sibling of [`claude-dev-agents`](https://gitlab-ent.esmc-host.com/aiswf/claude-dev-agents)
**Last Updated:** 2026-07-30
**Architecture:** Portable Agent Skills, agent personas, PM-DB tracking, and multi-provider model routing through the internal LiteLLM proxy (Anthropic · OpenAI · Gemini · Nemotron)

The `claude-dev-agents` skill library rebuilt for the [pi](https://pi.dev) coding agent. Clone anywhere, run `install.sh`, export one key — and pi becomes a coordinated development environment: 40 skills, 19 agent personas, a SQLite project-tracking database, quality-gate discipline, and per-task model tiering behind a single proxy endpoint.

---

## Why

`claude-dev-agents` is bound to Claude Code and Anthropic models. pi's provider layer supports any OpenAI-compatible endpoint — with mid-session model switching and cross-provider context handoff. We point it at the internal **LiteLLM proxy**, which fronts all four providers behind one endpoint and one virtual key. That lets us route by use case: cheap Nemotron for recon and bulk transforms, Gemini for long-context reads, GPT for general work, Claude for agentic implementation — while the proxy centralizes keys, spend tracking, fallbacks, and retries. Skills stay in the portable Agent Skills (SKILL.md) format, so they remain installable into Claude Code too.

---

## Layout

pi's config root is `~/.pi` — the equivalent of Claude Code's `~/.claude` — with everything under `~/.pi/agent`: pi itself keeps `settings.json`, `auth.json`, `sessions/`, `extensions/`, and package caches there, and this repo symlinks its runtime pieces in alongside them (override the target with `PI_CONFIG_DIR`).

```
pi-dev-agents/
├── AGENTS.md          # pi project context (≈ CLAUDE.md) — includes the model routing policy
├── models.json        # One provider: the internal LiteLLM proxy (OpenAI-compatible)
│                      #   → symlinked to ~/.pi/agent/models.json
│                      #   model ids = the proxy's model_name aliases (claude/gpt/gemini/nemotron tiers)
├── mcp.json           # MCP bridge config → the LiteLLM /mcp/ gateway (one endpoint, all servers)
├── install.sh         # Symlinks everything below into ~/.pi/agent (idempotent, .bak on conflict)
│
├── skills/            # 40 SKILL.md skills (see inventory below)
├── agents/            # 19 agent personas + modules/ (15 loadable reference docs)
├── lib/               # project_database.py — zero-dep SQLite PM-DB layer
├── hooks/             # explicit-call stdin/stdout JSON utilities (Python, fail-open)
│   ├── pm-db/         #   project-tracking hooks → ~/.pi/agent/projects.db
│   └── graph/         #   on-graph-validate.py — task-graph lint (cycles, false edges, write collisions, waves)
├── bin/               # bash-quiet · run-quiet · pm-db-import · export-agents.py · doctor.sh
├── extensions/        # sound-notify.ts — pi TUI extensions (auto-loaded from ~/.pi/agent/extensions/)
├── themes/            # claude-dark.json — Claude Code-styled pi TUI theme
├── cline-docs/        # Document Hub (systemArchitecture, keyPairResponsibility, glossary, techStack)
└── memory-bank/       # Memory Bank (6-file persistent project memory)
```

---

## Install

### Prerequisites

- **pi** installed and on your `PATH` (see [pi.dev](https://pi.dev)) — run `pi --version` to check.
  If `pi` prints `ERR_PNPM_NO_PKG_MANIFEST` in every directory, a shell alias is shadowing the binary — pnpm alias packs commonly define `alias pi='pnpm install'` (check with `type pi`; fix by renaming the alias, e.g. to `pni`, in `~/.bash_aliases`).

  If pi was installed as an npm global under nvm, its launcher lives in that node version's bin dir and disappears when you switch node versions. Symlink it somewhere version-independent instead:

  ```bash
  ln -sfn ~/.nvm/versions/node/<version>/lib/node_modules/@earendil-works/pi-coding-agent/dist/cli.js ~/.local/bin/pi
  ```

  The `#!/usr/bin/env node` shebang uses whatever node is active, so this works across nvm switches. Recreate the link if you uninstall that node version or reinstall pi under another one.
- **Python 3.8+** — every helper tool is pure stdlib, no `pip install` needed
- **Node 20+** (only needed for the `npx skills` install path)
- A **LiteLLM virtual key** for the internal proxy (temp sandbox creds live in the gitignored `.env`)

### 1. Clone to a stable location and symlink

```bash
git clone <this repo on gitlab-ent.esmc-host.com> ~/dev/pi-dev-agents
cd ~/dev/pi-dev-agents && ./install.sh
```

`install.sh` (override target with `PI_CONFIG_DIR`; default `~/.pi/agent`):

- Symlinks each `skills/<name>` dir individually — machine-local skills can coexist
- Symlinks `agents/` as one dir — pi discovers `agents/<name>/SKILL.md` recursively
- Exports personas into pi-subagents' discovery dir (`~/.pi/agent/agents/`) via `bin/export-agents.py` — these are **generated files, not symlinks**; re-run `install.sh` after editing personas
- Symlinks `lib/`, `hooks/`, `bin/` (shared infra for pm-db / benchmark / start-phase skills)
- Symlinks `models.json`, `mcp.json`, and each `themes/*.json`
- Idempotent and never deletes: anything already at a destination is moved to `*.bak.<timestamp>` — merge machine-local customizations back by hand from the `.bak` file

Because these are symlinks to the live checkout, a `git pull` updates everything in place; re-run `install.sh` only when skills/personas are added or personas are edited.

Alternative, per-machine via the skills CLI (works from internal GitLab over SSH; also installable into Claude Code with `-a claude-code`):

```bash
npx skills add git@gitlab-ent.esmc-host.com:<group>/pi-dev-agents.git
```

### 2. Set the proxy key

One variable, everything goes through LiteLLM. pi resolves `$LITELLM_API_KEY` from the process environment (not from `.env`), so either export it in your shell profile:

```bash
export LITELLM_API_KEY=<your virtual key>
```

…or have your shell profile source the repo's `.env` so every new shell has it (add to `~/.bashrc`):

```bash
if [ -f "$HOME/dev/pi-dev-agents/.env" ]; then
  set -a; . "$HOME/dev/pi-dev-agents/.env"; set +a
fi
```

### 3. Verify

One command checks everything — pi binary (and the pnpm-alias trap), python3, every symlink, exported personas, the key, proxy reachability, live model aliases, and the hook self-tests:

```bash
./bin/doctor.sh
```

Fix any `FAIL` lines and re-run; `WARN` lines are advisory. Manual equivalents if you want them piecemeal:

```bash
# Proxy reachable and aliases live:
curl -s -H "Authorization: Bearer $LITELLM_API_KEY" \
  https://litellm-sandbox.piee-dev.co/v1/models | jq -r '.data[].id'

# pi sees the custom models (or launch pi and run /model):
pi --list-models
```

You should see the tiers from `models.json`: `claude-4.5-sonnet[-thinking]`, `gemini-2.5-flash-lite`, `gpt-oss-120b`, `nemotron-super-120b`, `nemotron-nano-30b`, `claude-3-haiku`.

`models.json` currently points at the **sandbox proxy** (`litellm-sandbox.piee-dev.co`) with aliases verified live against `GET /v1/models` on 2026-07-30. When the permanent proxy lands: update `baseUrl`, re-check the alias list with the `curl` above, and adjust `contextWindow`/`maxTokens` if the underlying models change.

Provider keys, fallbacks, spend caps, and retries live in the LiteLLM proxy config — not in this repo.

If models don't show up (pi warns "No models available. Use /login"): the models.json loaded but auth didn't resolve — confirm `echo $LITELLM_API_KEY` is non-empty in the shell that launched pi, and that `~/.pi/agent/models.json` is a symlink into this checkout (`ls -l ~/.pi/agent/models.json`).

---

## Start

Launch pi from the project you're working on (it picks up that repo's `AGENTS.md` for context):

```bash
pi                                # default model
pi --model nemotron-nano-30b      # start on the cheap recon tier
pi --model claude-4.5-sonnet      # start on the build tier
```

In-session:

- `/model` — switch tiers mid-session; pi converts provider-specific context (e.g. thinking traces) on switch, so escalating from a cheap model to Claude mid-task is safe.
- Start on the cheapest tier that can do the current step and escalate when the work turns agentic — the full routing policy (which tier for which job) is in `AGENTS.md`.
- Installed skills load automatically from `~/.pi/agent/skills/`; no per-session setup.

### Model routing

The routing policy lives in `AGENTS.md` (so it's in the agent's context, not just docs):

| Use case | Tier | LiteLLM alias |
|---|---|---|
| Agentic implementation, debugging, code review | build | `claude-4.5-sonnet` (`-thinking` for hard problems) |
| Long-context: big docs, whole-repo reads, log dumps | longcontext | `gemini-2.5-flash-lite` (1M context) |
| General chat, spec drafting, second-opinion review | general | `gpt-oss-120b` |
| Cheap recon: file triage, summarization, search-and-report | recon | `nemotron-nano-30b` (alt: `claude-3-haiku`) |
| Bulk mechanical transforms across many files | bulk | `nemotron-super-120b` |

Quality gates are model-agnostic — lint/build/test decide done-ness, never the model's own claim (see `prove-it-live-before-done`). That's what makes routing to cheaper tiers safe.

One trade-off to know: pi talks to LiteLLM over the OpenAI-completions API, so Anthropic-native features (prompt caching, thinking blocks) depend on LiteLLM's translation layer. If Claude caching performance ever matters more than single-endpoint simplicity, add a second provider block pointing pi's `anthropic-messages` API at LiteLLM's Anthropic passthrough route (or straight at Anthropic) just for the build tier — the other tiers stay on the proxy either way.

---

## Skills (41)

Skills load from `~/.pi/agent/skills/` and trigger via their always-in-context frontmatter descriptions — same trigger discipline as claude-dev-agents.

### 🧠 Reasoning & metacognitive (9)

Procedural-judgment skills encoding *how* to plan, debug, verify, delegate, and respond to steering — invoked by terse signals rather than a build command.

`research-gated-build-plan` · `diagnose-from-raw-symptom` · `prove-it-live-before-done` · `fleet-dispatch-and-watch` · `steer-and-correct-the-agent` · `enumerated-menu-pick-and-sweep` · `reference-as-executable-spec` · `scope-question-and-delegate` · `graph-orchestration` (shape fan-out/fan-in/verification topology before dispatch; pairs with `subagents` + the `hooks/graph` lint)

### 🎯 Feature workflow & execution (6)

The spec → plan → execute pipeline with human checkpoints, quality gates, and PM-DB tracking.

- `feature-new` — end-to-end feature orchestration (`--continue` resumes interrupted work)
- `spec-plan` / `spec-review` — spec authoring + critique
- `start-phase-plan` / `start-phase-execute` — strategic planning with human approval, then structured execution with quality gates (`--team` for multi-agent)
- `pm-db` — the project-tracking database skill (init / import / dashboard)

### 🧠 Brain — Memory Bank + Document Hub (7)

- `memory-bank-initialize` / `memory-bank-read` / `memory-bank-update` (`--quick` for a fast 2-file sync) — six-file persistent project memory
- `document-hub-initialize` / `document-hub-read` / `document-hub-analyze` / `document-hub-update` — the `cline-docs` documentation lifecycle

### 🔍 Code quality assessment (3)

`architecture-quality-assess` · `security-quality-assess` · `code-duplication`

### ⚙️ Mastra framework (11)

`mastra-dev` (router) · `mastra-planning` · `mastra-agents` · `mastra-workflows` · `mastra-memory` · `mastra-rag` · `mastra-streaming` · `mastra-mcp-tools` · `mastra-deploy` · `mastra-evals` · `mastra-workspace`

### 🔌 Integrations (1)

- `gitlab-maintainer` — CI triage/fix + MR review via `glab` (SonarQube MCP workflow dropped pending gateway registration; see MCP policy below)

### 🛠️ Meta & tooling (4)

- `skill-creator` — author / eval / optimize skills
- `benchmark` — benchmark the agent+skill library against real usage history (pi-specific, not in claude-dev-agents)
- `subagents` — delegate to specialist personas; pi's replacement for Task/TeamCreate (prefers the `pi-subagents` extension, ships a zero-dep `run-agent.sh` fallback)
- `new-product` — deep research + architecture design for new products

**Not ported (yet):** `jira-reader` / `jira-writer` / `miro-diagram` / `miro-infographic` / `headroom-context-compression` — all MCP-backed; see [MCP policy](#mcp-policy). `jira-reader` is next, as the CLI-first proof case.

---

## Agents (19 personas + 15 modules)

The claude-dev-agents personas, ported as skill dirs under `agents/` (one `SKILL.md` each, `disable-model-invocation` — adopt via `/skill:<name>` or the subagents skill). Heavy persona content lives in `agents/modules/*.md`, loaded on demand.

**Development:** `frontend-developer` · `ui-developer` · `express-api-developer` · `nextjs-backend-developer` · `database-schema-specialist` · `devops-infrastructure` · `mastra-core-developer` · `mastra-framework-expert`
**Quality & review:** `nextjs-code-reviewer` · `security-auditor` · `refactoring-specialist` · `debugger-specialist` · `nextjs-qa-developer` · `accessibility-specialist`
**Planning & docs:** `strategic-planner` · `team-lead` · `spec-writer` · `api-designer` · `technical-writer`

Two discovery paths, both wired by `install.sh`:

1. `agents/` symlinked into `~/.pi/agent/skills/agents` — pi finds every persona as a skill
2. `bin/export-agents.py` generates persona files into `~/.pi/agent/agents/` for the **pi-subagents** extension's agent discovery

Claude Code's Opus/Sonnet routing maps to LiteLLM tiers here: deep-reasoning personas (debugger, security-auditor, strategic-planner, team-lead, mastra-core/expert) run on the build tier; implementation/review/docs personas can run on cheaper tiers — quality gates catch the difference.

---

## Hooks & Tools

pi has no Claude Code-style settings.json event hooks; what ports as automation vs. explicit-call:

- **`hooks/pm-db/`** — explicit-call Python tracking hooks (fail-open: on error → stderr + exit 0), invoked by the execution skills to write records into the PM-DB (job/task/phase-run lifecycle, quality gates, code reviews, memory-bank sync — see `hooks/pm-db/README.md`).
- **`hooks/graph/`** — `on-graph-validate.py`, the task-graph lint behind the `graph-orchestration` skill: cycles, false edges (declared dep, no data flow), missing edges (data flow, no dep = race), same-wave write collisions, waves + critical path. Same stdin/stdout JSON contract; `test_on_graph_validate.py` is its self-test (doctor.sh runs it).
- **`lib/project_database.py`** — the ~71KB zero-dependency SQLite layer (PM-DB v2: 17 tables, WAL, planning split from execution). Copied unchanged from claude-dev-agents.
- **`bin/`** — `bash-quiet` / `run-quiet` (locale-warning filters), `pm-db-import` (locale-safe import entrypoint), `export-agents.py` (persona export for pi-subagents).
- **`extensions/`** — pi TypeScript extensions, symlinked per-file into `~/.pi/agent/extensions/` (auto-loaded; hot-reload with `/reload`). `sound-notify.ts` is the Stop-hook sound equivalent: plays a notification sound on `agent_settled` (run finished, pi idle and waiting on you). WSL2 routes audio through Windows PowerShell; macOS `afplay`; Linux `paplay`; terminal bell as fallback. Silent in headless runs (`-p`/JSON — benchmarks stay quiet); disable with `PI_SOUND_NOTIFY=0`.
- **Planned:** pi TypeScript extensions for the remaining event-hook equivalents (shadow-snapshot). Claude Code hooks that were markdown workflow docs (quality-gate lifecycle) port inside their skills.

All Python is stdlib-only — no `pip install`, ever.

---

## MCP policy

pi ships no MCP client by design (tool-definition token cost). Policy: **CLI-first; the LiteLLM MCP gateway as the escape hatch.**

- Prefer converting each MCP-backed skill to CLI/`curl` calls (the `glab` pattern — see `gitlab-maintainer`).
- MCPs worth keeping as MCPs get registered **centrally on the LiteLLM proxy**, which exposes all of them at one streamable-HTTP endpoint (`$LITELLM_BASE_URL/mcp/`). Auth: `Authorization: Bearer <key>` alone, or `x-litellm-api-key: Bearer <key>` — don't send a raw key in the x- header.
- `mcp.json` (symlinked to `~/.pi/agent/mcp.json`) already points a bridge — [pi-mcp-adapter](https://github.com/nicobailon/pi-mcp-adapter) (lazy-loads tool schemas) — at the gateway with bearer auth from `$LITELLM_API_KEY`.
- `mcp.json` also declares `"imports": ["claude-code"]` — pi-mcp-adapter reads each dev's own Claude Code MCP registrations (`~/.claude.json`, `~/.claude/mcp.json`) as a compatibility import. No credentials are copied into this repo; servers stay lazy (zero context cost until a tool is actually called). Run `/reload` in pi (or restart) after changing MCP config.
- Verified live on the sandbox 2026-07-30: handshake OK (`litellm-mcp-server` v1.0.0), zero tools registered so far. Registration order once the proxy admin has the master key: sonarqube (restores the dropped gitlab-maintainer workflow) → jira → miro.
- The filesystem MCP is redundant — pi's native tools cover it.

---

## UI theme

pi's TUI is themeable via JSON (51 color tokens). This repo ships `themes/claude-dark.json` — a Claude Code-styled dark theme (terracotta `#D97757` accent, warm grays, green/red diffs) — which `install.sh` symlinks into `~/.pi/agent/themes/`. Activate it in `~/.pi/agent/settings.json`:

```json
{
  "theme": "claude-dark",
  "defaultModel": "claude-4.5-sonnet"
}
```

…or pick it live with `/settings` inside pi. Edits to the theme file hot-reload while pi is running. Theme format reference: `docs/themes.md` in the pi package.

---

## Quick start

```bash
# === ONE-TIME SETUP (per project) ===
# memory-bank-initialize     — bootstrap the 6-file Memory Bank (cues Document Hub)
# pm-db init                 — bootstrap the project database

# === FOR EACH FEATURE ===
# feature-new "add user login"
#   spec → [checkpoint 1: approve] → plan → [checkpoint 2: approve]
#   → PM-DB import → execution with quality gates between every task

# === IF INTERRUPTED ===
# feature-new --continue ./job-queue/feature-login/task-list.md

# === AFTER ===
# memory-bank-update --quick — fast 2-file save
# pm-db dashboard            — progress report
```

In pi, invoke skills by name in the prompt (pi surfaces them via frontmatter descriptions) or explicitly with `/skill:<name>`.

---

## Porting notes (from claude-dev-agents)

What the port demonstrated, by layer:

| Layer | Result |
|---|---|
| Reasoning skills | Verbatim — pure SKILL.md prose, no harness dependencies |
| Integration skills | Scripts/references copy untouched (zero-dep bash); MCP workflows stripped → CLI/curl or gateway note |
| Agent personas | Port as `disable-model-invocation` skill dirs + a generated export for pi-subagents |
| Python tools (PM-DB, quality gates) | Copied unchanged — zero-dep stdlib |
| Hooks | Explicit-call Python hooks port as-is; settings.json event hooks await pi TypeScript extensions |
| CLAUDE.md | `AGENTS.md` — pi loads it natively |
| MCP-backed skills (jira, miro, headroom) | Deferred to the CLI-first / gateway policy above |

## Statistics

| Metric | Count |
|---|---|
| Skills | **41** (`SKILL.md` per dir) |
| Agent personas | **19** (+ 15 loadable modules) |
| Model tiers | **5** (build / longcontext / general / recon / bulk) behind 7 models.json entries |
| Providers behind one endpoint | **4** (Anthropic, Google, OpenAI-oss, NVIDIA) |
| External dependencies | **0** (Python stdlib + bash only) |
| Per-dev config | **1** env var (`LITELLM_API_KEY`) |

---

**Sibling repo:** `claude-dev-agents` (stays as-is for Claude Code) · **Registry:** internal GitLab (`gitlab-ent.esmc-host.com`), never published publicly
