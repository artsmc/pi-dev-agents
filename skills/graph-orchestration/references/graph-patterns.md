# Graph patterns — worked examples

Adapted for pi from the "Graph Engineering" course (0xCodez, Jul 2026). The
original targets Claude Code's Workflow tool (`agent()` / `parallel()` /
`pipeline()`); here every pattern is expressed with this repo's tooling:
`subagents/scripts/run-agent.sh` (or the `subagent` tool when registered),
file-based edges, and pm-db hooks for tracking.

## Vocabulary mapping

| Course concept | Here |
|---|---|
| `agent(prompt, {schema})` | `run-agent.sh <persona|none> -- "<brief incl. output contract>"` — the brief pins an exact JSON shape and an output file path |
| `parallel([...thunks])` | N background runs (`-b`), then wait on all logs (barrier) |
| `pipeline(items, ...stages)` | per-item chains of background runs; item A can be in stage 3 while item B is in stage 1 — do NOT wait for a whole stage |
| schema-validated output | output contract in the brief + a validation edge: `python3 -c "import json;json.load(open('out/x.json'))"` or jq assertions; re-dispatch the node on violation |
| `model:` option per node | `-m <tier alias>` per run (AGENTS.md routing table) |
| `isolation: worktree` | `git worktree add` per writer node, merge after; or partition writes by directory |
| journaled resume | keep each node's output file; re-running the orchestration skips nodes whose output file already exists and validates |

## 1. Diamond: fan out → reduce → synthesize

```bash
mkdir -p out
# SPLIT: enumerate the work-list (plain code, zero tokens)
ls src/routes/*.ts > out/worklist.txt

# FAN OUT: one cheap node per item, contracted output file each
while read f; do
  run-agent.sh none -m nemotron-nano-30b -b -- "Audit $f for missing auth checks.
  Write findings as JSON array [{route,line,issue}] to out/$(basename $f).findings.json.
  Empty array if clean. No prose." 
done < out/worklist.txt
# ... wait for all logs (this is a barrier — earned, because reduce needs the full set)

# REDUCE: plain code edge — flatten + dedupe, zero tokens
jq -s 'add | unique_by(.route + .issue)' out/*.findings.json > out/all-findings.json

# SYNTHESIZE: one judgment node on the build tier
run-agent.sh none -m claude-4.5-sonnet -- "Write the audit report from out/all-findings.json.
Rank by severity. Cite route+line for every claim."
```

## 2. Verifier on the edge (adversarial, 3-vote)

For each finding, spawn 3 skeptics with distinct lenses; a finding survives
only if ≥2 fail to refute it. Skeptics are cheap-tier; the *structure* creates
the confidence, not the model.

```bash
jq -c '.[]' out/all-findings.json | while read finding; do
  for lens in correctness security reproduces; do
    run-agent.sh none -m gpt-oss-120b -b -- "Try to REFUTE this finding via the $lens lens.
    Finding: $finding
    Default to refuted=true if uncertain. Output {\"refuted\":bool,\"reason\":str} to out/verify/..."
  done
done
# reduce edge: keep findings with >=2 not-refuted votes (jq, zero tokens)
```

## 3. Router node (classify with an agent, route with code)

```bash
sev=$(run-agent.sh none -m nemotron-nano-30b -- "Classify this diff's risk.
Output exactly one word: low or high. Diff: $(git diff --stat)")
case "$sev" in
  high) # full parallel audit, one node per touched file
    git diff --name-only | while read f; do run-agent.sh security-auditor -b -- "Audit $f in this diff"; done ;;
  low)  run-agent.sh none -m gpt-oss-120b -- "Quick review of: $(git diff)" ;;
esac
```

The skip can't "emerge" — it would have to be written into the script, and it isn't.

## 4. Loop until dry (unknown-size discovery)

```bash
touch out/seen.txt; dry=0; round=0
while [ $dry -lt 2 ]; do
  round=$((round+1))
  # fan out finders (cheap tier, distinct angles per finder prompt)
  # ... collect out/round$round/*.json
  # dedupe vs EVERYTHING SEEN — not vs confirmed. jq/sort/comm, zero tokens:
  jq -r '.[].key' out/round$round/*.json | sort -u > out/round$round/keys.txt
  fresh=$(comm -23 out/round$round/keys.txt out/seen.txt | wc -l)
  if [ "$fresh" -eq 0 ]; then dry=$((dry+1)); continue; fi
  dry=0
  sort -u -o out/seen.txt out/seen.txt out/round$round/keys.txt
  # verify only the fresh ones (pattern 2), append survivors to confirmed
done
```

Dedupe against `confirmed` instead of `seen` and the loop never converges:
judge-rejected findings reappear every round and you pay to rediscover the
same dead ends forever.

## 5. Pipeline vs barrier — the wall-clock math

5 finders where the slowest takes 3× the fastest: a barrier wastes ~2/3 of the
fast finders' wall-clock before verification even starts. If each item's
verify depends only on that item, chain per item:

```bash
# per-item chain: find -> verify without waiting for other items
run_chain() {  # $1 = item
  run-agent.sh none -m nemotron-nano-30b -- "find issues in $1 -> out/$1.find.json"
  run-agent.sh none -m gpt-oss-120b     -- "verify out/$1.find.json -> out/$1.verified.json"
}
for item in "${ITEMS[@]}"; do run_chain "$item" & done; wait
```

Barrier only where the stage is genuinely cross-set (global dedupe, ranking,
early-exit-on-empty, "compare to the other findings" prompts).

## 6. Model tiering across one graph

| Node | Tier | Why |
|---|---|---|
| split / enumerate | no agent (code) | plumbing |
| per-item workers | `nemotron-nano-30b` / `nemotron-super-120b` | bounded, repetitive |
| long-doc readers | `gemini-2.5-flash-lite` | 1M context |
| verifiers | `gpt-oss-120b` | judgment-lite, cheap 2nd opinion |
| reduce edges | no agent (jq/python) | deterministic |
| synthesize / adjudicate | `claude-4.5-sonnet` | the actual judgment |

## 7. Failure isolation

- A dead node = a missing output file. Fan-ins consume `out/*.json` that
  exists and validates; they never *require* the full set.
- Two writers, same files = poisoned graph. Partition by directory, serialize
  the pair, or give each writer a `git worktree`. Detect mechanically:
  `hooks/graph/on-graph-validate.py` flags write collisions inside a wave.

## 8. Where the hook fits in planning

start-phase-plan produces task waves; before execution, express the tasks as
`{key, depends_on, reads, writes, est_minutes}` and pipe through
`on-graph-validate.py`. Fix what it reports:

- **cycle** → the plan is unrunnable as written; break the loop.
- **false edge** → a wait that buys nothing; move the task a wave earlier.
- **missing edge** → a race; add the dependency or re-partition the data.
- **write collision** → assign ownership (partition/serialize/worktree).
- **critical path** ≈ your wall-clock floor; if `serial_minutes /
  critical_minutes` is near 1, the plan is still a chain — redraw it.
