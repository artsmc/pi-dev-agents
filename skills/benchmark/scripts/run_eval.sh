#!/usr/bin/env bash
# Run one agent-outcome benchmark eval as a headless pi session.
#
# Usage: run_eval.sh <iteration-dir> <eval-name> <config-name> <model> <persona-skill-md|none> <prompt-file> [cwd]
#   iteration-dir   e.g. ~/.pi/agent/benchmarks/20260730-agent-outcomes
#   config-name     e.g. new | old (a run-1/ layer is created for the aggregator)
#   persona-skill-md  agents/<name>/SKILL.md (frontmatter stripped into system prompt) or "none"
#   cwd             repo the agent grounds itself in (default: current dir)
#
# Writes: run dir with raw.jsonl (full event stream), outputs/deliverable.md
# (final assistant text), timing.json (tokens/cost/duration for the aggregator).
set -u
WS=$1; EVAL=$2; CFG=$3; MODEL=$4; PERSONA=$5; PROMPT_FILE=$6; RUNCWD=${7:-$PWD}
RUNDIR=$WS/$EVAL/$CFG/run-1
mkdir -p "$RUNDIR/outputs"

NOTE='(Non-interactive run: nobody can answer questions mid-run. If you find conflicts or ambiguity, flag them briefly under "Assumptions & conflicts", then still deliver the complete requested artifact under the most reasonable interpretation.)'

ARGS=(--mode json --model "$MODEL" --no-skills)
if [ "$PERSONA" != "none" ]; then
  SYSFILE=$RUNDIR/system_prompt.md
  awk 'BEGIN{fm=0} NR==1&&/^---$/{fm=1;next} fm==1&&/^---$/{fm=2;next} fm!=1{print}' "$PERSONA" > "$SYSFILE"
  ARGS+=(--append-system-prompt "$(cat "$SYSFILE")")
fi

START=$(date +%s%3N)
( cd "$RUNCWD" && pi "${ARGS[@]}" "$(cat "$PROMPT_FILE")

$NOTE" ) > "$RUNDIR/raw.jsonl" 2> "$RUNDIR/stderr.log"
RC=$?
END=$(date +%s%3N)

python3 - "$RUNDIR" "$((END-START))" "$RC" <<'PY'
import json, sys
rundir, duration_ms, rc = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
last_text, tokens, cost = "", 0, 0.0
for line in open(f"{rundir}/raw.jsonl"):
    try:
        ev = json.loads(line)
    except json.JSONDecodeError:
        continue
    if ev.get("type") != "message_end":
        continue
    msg = ev.get("message") or {}
    if msg.get("role") == "assistant":
        parts = [b.get("text", "") for b in msg.get("content", [])
                 if isinstance(b, dict) and b.get("type") == "text"]
        if parts:
            last_text = "\n".join(parts)
        u = msg.get("usage") or {}
        for k in ("input", "output", "cacheRead", "cacheWrite"):
            v = u.get(k)
            if isinstance(v, (int, float)):
                tokens += v
        c = (u.get("cost") or {})
        if isinstance(c, dict):
            cost += sum(v for v in c.values() if isinstance(v, (int, float)))
        elif isinstance(c, (int, float)):
            cost += c
open(f"{rundir}/outputs/deliverable.md", "w").write(last_text)
json.dump({"total_tokens": tokens, "cost_usd": round(cost, 6),
           "duration_ms": duration_ms, "exit_code": rc},
          open(f"{rundir}/timing.json", "w"), indent=2)
print(f"{rundir}: exit={rc} tokens={tokens} cost=${cost:.4f} dur={duration_ms}ms")
PY
exit $RC
