# Graph Hooks

Explicit-call utility scripts (same contract as `hooks/pm-db`): JSON on stdin,
JSON on stdout; errors go to stderr with exit 0 (non-blocking). Zero
dependencies (Python stdlib).

## on-graph-validate.py

Lints a task graph before it's dispatched to subagents. Mechanical companion
to the `graph-orchestration` skill: it catches the four plan defects that
waste wall-clock or corrupt results, and computes the parallel structure.

```bash
echo '{"tasks":[
  {"key":"scan-a","writes":["out/a.json"],"est_minutes":5},
  {"key":"scan-b","writes":["out/b.json"],"est_minutes":8},
  {"key":"merge","depends_on":["scan-a","scan-b"],"reads":["out/a.json","out/b.json"],"est_minutes":3}
]}' | python3 ~/.pi/agent/hooks/graph/on-graph-validate.py
```

**Task fields:** `key` (required), `depends_on`, `reads`, `writes`,
`est_minutes` (default 1). `reads`/`writes` are free-form artifact labels —
file paths, `api:*`, table names — intersection is what matters.

**Checks:**

| Field | Meaning | Fix |
|---|---|---|
| `cycles` | dependency loop — plan is unrunnable (`status: "cycle"`) | break the loop |
| `false_edges` | dep declared but the downstream task reads none of the upstream's writes | remove the dep; task moves a wave earlier |
| `missing_edges` | data flows between tasks with no dependency path — a race | add the dep or re-partition the data |
| `write_collisions` | two tasks in the same wave write the same file | partition ownership, serialize, or use git worktrees |
| `unknown_deps` | dep names no task in the plan | typo or missing task |

**Computed:** `waves` (topological levels — what runs in parallel),
`critical_path` + `stats.speedup` (serial ÷ critical minutes). A speedup near
1.0 means the plan is still a chain — redraw it (see the graph-orchestration
skill's edge test).

False-edge detection only fires when *both* endpoints declare `reads`/`writes`;
tasks without I/O metadata have their dependencies trusted as-is.

**Tests:** `python3 hooks/graph/test_on_graph_validate.py`

**Callers:** `start-phase-plan` (wave planning), `graph-orchestration` (any
≥3-node dispatch), `subagents` (before parallel fan-out with writers).
