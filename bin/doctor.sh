#!/usr/bin/env bash
# Post-install health check for pi-dev-agents. Run after ./install.sh.
# Verifies: pi binary, config symlinks, LITELLM_API_KEY, proxy reachability,
# model aliases, hook self-tests. Exits non-zero if anything critical fails.
set -uo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PI_DIR="${PI_CONFIG_DIR:-$HOME/.pi/agent}"
FAIL=0

ok()   { printf 'ok      %s\n' "$1"; }
warn() { printf 'WARN    %s\n' "$1"; }
bad()  { printf 'FAIL    %s\n' "$1"; FAIL=1; }

# 1. pi binary (and the pnpm alias trap: `alias pi='pnpm install'`)
if command -v pi >/dev/null 2>&1; then
  if pi --version >/dev/null 2>&1; then
    ok "pi $(pi --version 2>/dev/null | head -1)"
  else
    bad "pi is on PATH but won't run — if it prints ERR_PNPM_NO_PKG_MANIFEST, a shell alias shadows it (type pi)"
  fi
else
  bad "pi not on PATH — see README prerequisites (nvm installs need a version-independent symlink)"
fi

# 2. python3 (hooks, benchmark, export-agents are stdlib python)
command -v python3 >/dev/null 2>&1 && ok "python3 $(python3 -V 2>&1 | cut -d' ' -f2)" \
  || bad "python3 not found (hooks/benchmarks need it)"

# 3. symlinks into $PI_DIR
for target in skills/subagents skills/graph-orchestration skills/agents hooks lib bin models.json mcp.json extensions/sound-notify.ts; do
  dst="$PI_DIR/$target"
  if [ -L "$dst" ] && [ -e "$dst" ]; then
    case "$(readlink -f "$dst")" in
      "$REPO_DIR"*) ok "$dst -> repo" ;;
      *) warn "$dst is linked elsewhere: $(readlink -f "$dst")" ;;
    esac
  elif [ -e "$dst" ]; then
    warn "$dst exists but is not a symlink to this repo"
  else
    bad "$dst missing — run ./install.sh"
  fi
done

# 4. exported personas for pi-subagents
n=$(ls "$PI_DIR/agents/"*.md 2>/dev/null | wc -l)
[ "$n" -gt 0 ] && ok "personas exported: $n in $PI_DIR/agents" \
  || warn "no exported personas in $PI_DIR/agents — install.sh runs bin/export-agents.py"

# 5. LITELLM_API_KEY (env, or sourceable from repo .env)
if [ -n "${LITELLM_API_KEY:-}" ]; then
  ok "LITELLM_API_KEY set in environment"
elif [ -f "$REPO_DIR/.env" ] && grep -q LITELLM_API_KEY "$REPO_DIR/.env"; then
  warn "LITELLM_API_KEY only in $REPO_DIR/.env — pi reads the *process env*; add to your shell profile:
        set -a; . $REPO_DIR/.env; set +a"
  set -a; . "$REPO_DIR/.env"; set +a
else
  bad "LITELLM_API_KEY not set and no .env — get a virtual key for the LiteLLM proxy"
fi

# 6. proxy reachable + aliases live (needs the key)
if [ -n "${LITELLM_API_KEY:-}" ]; then
  base=$(python3 -c "import json;print(json.load(open('$REPO_DIR/models.json'))['providers']['litellm']['baseUrl'].removesuffix('/v1'))" 2>/dev/null)
  base="${base:-https://your-litellm-host.example}"
  models=$(curl -sS -m 10 -H "Authorization: Bearer $LITELLM_API_KEY" "$base/v1/models" 2>/dev/null \
           | python3 -c "import json,sys; print(' '.join(m['id'] for m in json.load(sys.stdin)['data']))" 2>/dev/null)
  if [ -n "$models" ]; then
    ok "proxy up: $base"
    for alias in claude-4.5-sonnet nemotron-nano-30b gpt-oss-120b gemini-2.5-flash-lite; do
      case " $models " in
        *" $alias "*) ok "alias live: $alias" ;;
        *) warn "alias missing on proxy: $alias (models.json may need updating)" ;;
      esac
    done
  else
    bad "proxy unreachable or key rejected: $base/v1/models"
  fi
fi

# 7. hook self-tests (zero-dep, fast)
if python3 "$REPO_DIR/hooks/graph/test_on_graph_validate.py" >/dev/null 2>&1; then
  ok "hooks/graph tests: 11/11"
else
  bad "hooks/graph/test_on_graph_validate.py failing"
fi

echo
if [ "$FAIL" -eq 0 ]; then
  echo "All good. Launch with: pi   (or pi --model nemotron-nano-30b for cheap recon)"
else
  echo "Problems found — fix FAIL lines above, then re-run bin/doctor.sh"
fi
exit "$FAIL"
