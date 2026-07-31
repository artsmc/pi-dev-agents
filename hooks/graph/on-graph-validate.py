#!/usr/bin/env python3
"""Lint a task graph before dispatching it to subagents.

Encodes the graph-orchestration skill's mechanical checks:
  - cycles              -> plan is unrunnable (fatal)
  - false edges         -> dependency declared but no data flows (wasted wait)
  - missing edges       -> data flows but no dependency path (race condition)
  - write collisions    -> two tasks in the same wave write the same file
  - waves               -> topological levels (what can run in parallel)
  - critical path       -> wall-clock floor by est_minutes

Contract (matches hooks/pm-db): JSON on stdin, JSON on stdout; on error write
to stderr and exit 0 (non-blocking).

Input:
  {"tasks": [{"key": "2.1a",
              "depends_on": ["1.1"],          # optional
              "reads":  ["out/a.json"],       # optional
              "writes": ["src/auth.ts"],      # optional
              "est_minutes": 5}]}             # optional, default 1

Output:
  {"status": "ok" | "cycle" | "error",
   "waves": [["1.1"], ["2.1a", "2.1b"]],
   "cycles": [["a", "b", "a"]],
   "false_edges":     [{"from": u, "to": t, "reason": ...}],
   "missing_edges":   [{"from": u, "to": t, "files": [...]}],
   "write_collisions":[{"wave": 1, "tasks": [t1, t2], "files": [...]}],
   "unknown_deps":    [{"task": t, "dep": d}],
   "critical_path": {"keys": [...], "minutes": n},
   "stats": {"tasks": n, "serial_minutes": s, "critical_minutes": c,
             "max_parallelism": p, "speedup": s/c}}
"""
import json
import sys


def _fail(msg):
    print(json.dumps({"status": "error", "error": msg}))
    print(msg, file=sys.stderr)
    sys.exit(0)


def find_cycle(nodes, deps):
    """Return one dependency cycle as a key list (closed), or None."""
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {k: WHITE for k in nodes}
    stack = []

    def dfs(k):
        color[k] = GRAY
        stack.append(k)
        for d in deps.get(k, []):
            if d not in color:
                continue
            if color[d] == GRAY:
                return stack[stack.index(d):] + [d]
            if color[d] == WHITE:
                cyc = dfs(d)
                if cyc:
                    return cyc
        stack.pop()
        color[k] = BLACK
        return None

    for k in nodes:
        if color[k] == WHITE:
            cyc = dfs(k)
            if cyc:
                return cyc
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError) as e:
        _fail(f"invalid JSON on stdin: {e}")

    tasks = payload.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        _fail("input needs a non-empty 'tasks' array")

    by_key, order = {}, []
    for t in tasks:
        k = t.get("key")
        if not k:
            _fail("every task needs a 'key'")
        if k in by_key:
            _fail(f"duplicate task key: {k}")
        by_key[k] = t
        order.append(k)

    deps = {}          # task -> declared upstream deps (known keys only)
    unknown_deps = []
    for k in order:
        known = []
        for d in by_key[k].get("depends_on") or []:
            if d in by_key:
                known.append(d)
            else:
                unknown_deps.append({"task": k, "dep": d})
        deps[k] = known

    result = {
        "status": "ok",
        "waves": [],
        "cycles": [],
        "false_edges": [],
        "missing_edges": [],
        "write_collisions": [],
        "unknown_deps": unknown_deps,
        "critical_path": {"keys": [], "minutes": 0},
        "stats": {},
    }

    cyc = find_cycle(order, deps)
    if cyc:
        result["status"] = "cycle"
        result["cycles"] = [cyc]
        print(json.dumps(result, indent=2))
        return

    # Waves: Kahn topological levels off declared deps.
    remaining = set(order)
    placed = {}
    waves = []
    while remaining:
        wave = [k for k in order
                if k in remaining and all(d not in remaining for d in deps[k])]
        for k in wave:
            placed[k] = len(waves)
            remaining.discard(k)
        waves.append(wave)
    result["waves"] = waves

    # Reachability (u -> ... -> t over declared edges) for missing-edge check.
    children = {k: [] for k in order}
    for k in order:
        for d in deps[k]:
            children[d].append(k)
    reach = {}
    for k in reversed(order):  # order not topological; compute per-node DFS
        seen = set()
        frontier = list(children[k])
        while frontier:
            n = frontier.pop()
            if n in seen:
                continue
            seen.add(n)
            frontier.extend(children[n])
        reach[k] = seen

    def rw(k, field):
        return set(by_key[k].get(field) or [])

    declares = {k: bool(by_key[k].get("reads") is not None
                        or by_key[k].get("writes") is not None)
                for k in order}

    # False edge: declared dep but no data crosses (both endpoints declare I/O).
    for t in order:
        for u in deps[t]:
            if declares[t] and declares[u] and not (rw(t, "reads") & rw(u, "writes")):
                result["false_edges"].append({
                    "from": u, "to": t,
                    "reason": f"'{t}' declares a dependency on '{u}' but reads none of its writes — wasted wait",
                })

    # Missing edge: data flows but no dependency path (race).
    for u in order:
        for t in order:
            if u == t or t in reach[u] or u in reach[t]:
                continue
            files = rw(u, "writes") & rw(t, "reads")
            if files:
                result["missing_edges"].append({
                    "from": u, "to": t, "files": sorted(files),
                })

    # Write collisions inside a wave (only same-wave pairs can run concurrently).
    for i, wave in enumerate(waves):
        for a_idx in range(len(wave)):
            for b_idx in range(a_idx + 1, len(wave)):
                a, b = wave[a_idx], wave[b_idx]
                files = rw(a, "writes") & rw(b, "writes")
                if files:
                    result["write_collisions"].append({
                        "wave": i, "tasks": [a, b], "files": sorted(files),
                    })

    # Critical path over the DAG by est_minutes.
    minutes = {k: float(by_key[k].get("est_minutes") or 1) for k in order}
    topo = [k for wave in waves for k in wave]
    dist, prev = {}, {}
    for k in topo:
        best, best_prev = 0.0, None
        for d in deps[k]:
            if dist[d] > best:
                best, best_prev = dist[d], d
        dist[k] = best + minutes[k]
        prev[k] = best_prev
    end = max(dist, key=lambda k: dist[k])
    path, cur = [], end
    while cur is not None:
        path.append(cur)
        cur = prev[cur]
    path.reverse()
    serial = sum(minutes.values())
    critical = dist[end]
    result["critical_path"] = {"keys": path, "minutes": critical}
    result["stats"] = {
        "tasks": len(order),
        "serial_minutes": serial,
        "critical_minutes": critical,
        "max_parallelism": max(len(w) for w in waves),
        "speedup": round(serial / critical, 2) if critical else 1.0,
    }

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
