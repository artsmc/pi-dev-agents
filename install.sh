#!/usr/bin/env bash
# Symlink this repo's runtime pieces into pi's config dir (~/.pi/agent by default).
# Same philosophy as claude-dev-agents/install.sh: clone to a stable location,
# symlink back to the live checkout, never delete anything (moves conflicts to .bak.<ts>).
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PI_DIR="${PI_CONFIG_DIR:-$HOME/.pi/agent}"
TS="$(date +%s)"

mkdir -p "$PI_DIR/skills"

link() {
  local src="$1" dst="$2"
  if [ -L "$dst" ] && [ "$(readlink -f "$dst")" = "$(readlink -f "$src")" ]; then
    echo "ok      $dst (already linked)"
    return
  fi
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    mv "$dst" "$dst.bak.$TS"
    echo "backup  $dst -> $dst.bak.$TS"
  fi
  ln -s "$src" "$dst"
  echo "link    $dst -> $src"
}

# Skills: one symlink per skill dir, so machine-local skills can coexist.
for skill in "$REPO_DIR"/skills/*/; do
  name="$(basename "$skill")"
  link "${skill%/}" "$PI_DIR/skills/$name"
done

# Agent personas: one dir symlink; pi discovers agents/<name>/SKILL.md recursively.
# Personas are disable-model-invocation — adopt via /skill:<name> or subagents/run-agent.sh.
link "$REPO_DIR/agents" "$PI_DIR/skills/agents"

# Export personas into pi-subagents' agent-discovery dir (~/.pi/agent/agents).
# Plain generated files (not symlinks) — re-run install.sh after editing personas.
python3 "$REPO_DIR/bin/export-agents.py" --out "$PI_DIR/agents"

# Shared infra used by pm-db / benchmark / start-phase skills.
link "$REPO_DIR/lib" "$PI_DIR/lib"
link "$REPO_DIR/hooks" "$PI_DIR/hooks"
link "$REPO_DIR/bin" "$PI_DIR/bin"

# models.json: custom providers (Nemotron via NVIDIA NIM). If you already have
# machine-local custom models, merge by hand from the .bak file this creates.
link "$REPO_DIR/models.json" "$PI_DIR/models.json"

# mcp.json: pi-mcp-adapter config — MCP servers registered centrally on the
# LiteLLM proxy, bridged through its single /mcp/ gateway endpoint.
link "$REPO_DIR/mcp.json" "$PI_DIR/mcp.json"

# Extensions: one symlink per file, so machine-local extensions (e.g. Orca's)
# coexist. pi auto-loads ~/.pi/agent/extensions/*.ts.
if compgen -G "$REPO_DIR/extensions/*.ts" > /dev/null; then
  mkdir -p "$PI_DIR/extensions"
  for ext in "$REPO_DIR"/extensions/*.ts; do
    link "$ext" "$PI_DIR/extensions/$(basename "$ext")"
  done
fi

# Themes: one symlink per theme file (select via /settings or settings.json).
if compgen -G "$REPO_DIR/themes/*.json" > /dev/null; then
  mkdir -p "$PI_DIR/themes"
  for theme in "$REPO_DIR"/themes/*.json; do
    link "$theme" "$PI_DIR/themes/$(basename "$theme")"
  done
fi

echo
echo "Done. Export LITELLM_API_KEY (see .env), then verify the tiers show up: pi --models 2>/dev/null || pi (then /model)"
