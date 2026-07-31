#!/usr/bin/env bash
# run-agent.sh — spawn a headless pi instance with a specialist persona.
# pi's replacement for Claude Code's Task tool / TeamCreate subagents.
#
# Usage:
#   run-agent.sh <agent-name|none> [options] -- <task brief...>
#
# Options:
#   -m MODEL   model alias override (default: persona's `pi-model` metadata,
#              else claude-4.5-sonnet). Aliases come from ~/.pi/agent/models.json.
#   -C DIR     working directory for the spawned pi (default: current dir)
#   -s NAME    also load skill NAME from ~/.pi/agent/skills (repeatable)
#   -b         background mode: returns immediately, prints "PID LOGFILE".
#              Fan out several -b runs, then `wait` and read the logs.
#
# Examples:
#   run-agent.sh debugger-specialist -- "Repro + root-cause the 500 on POST /api/jobs. Repo: $(pwd). Report only."
#   run-agent.sh none -m nemotron-nano-30b -- "List every file that imports lodash. Paths only."
#   run-agent.sh frontend-developer -b -C ~/apps/web -- "Implement DarkModeToggle per spec.md section 3."
set -euo pipefail

PI_DIR="${PI_CONFIG_DIR:-$HOME/.pi/agent}"
AGENTS_DIR="$PI_DIR/skills/agents"
LOG_DIR="$PI_DIR/logs/subagents"

usage() { grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
[ $# -ge 1 ] || usage

AGENT="$1"; shift
MODEL="" CWD="$PWD" BG=0
SKILL_ARGS=()

while [ $# -gt 0 ]; do
  case "$1" in
    -m) MODEL="$2"; shift 2 ;;
    -C) CWD="$2"; shift 2 ;;
    -s) SKILL_ARGS+=(--skill "$PI_DIR/skills/$2"); shift 2 ;;
    -b) BG=1; shift ;;
    --) shift; break ;;
    *) break ;;
  esac
done
TASK="$*"
[ -n "$TASK" ] || { echo "error: no task brief given" >&2; exit 1; }

PERSONA=""
if [ "$AGENT" != "none" ]; then
  SKILL_MD="$AGENTS_DIR/$AGENT/SKILL.md"
  [ -f "$SKILL_MD" ] || { echo "error: unknown agent '$AGENT' (looked in $AGENTS_DIR)" >&2; exit 1; }
  # Body = SKILL.md minus frontmatter; default model = pi-model metadata.
  PERSONA="$(awk 'BEGIN{fm=0} NR==1&&/^---$/{fm=1;next} fm==1&&/^---$/{fm=2;next} fm!=1{print}' "$SKILL_MD")"
  if [ -z "$MODEL" ]; then
    MODEL="$(awk '/^  pi-model: /{print $2; exit}' "$SKILL_MD" || true)"
  fi
fi
MODEL="${MODEL:-claude-4.5-sonnet}"

CMD=(pi --model "$MODEL" --no-skills)
[ ${#SKILL_ARGS[@]} -gt 0 ] && CMD+=("${SKILL_ARGS[@]}")
[ -n "$PERSONA" ] && CMD+=(--append-system-prompt "$PERSONA")
CMD+=(-p)

if [ "$BG" -eq 1 ]; then
  mkdir -p "$LOG_DIR"
  LOG="$LOG_DIR/${AGENT}-$(date +%Y%m%d-%H%M%S)-$$.log"
  ( cd "$CWD" && nohup "${CMD[@]}" "$TASK" >"$LOG" 2>&1 & echo "$! $LOG" )
else
  ( cd "$CWD" && "${CMD[@]}" "$TASK" )
fi
