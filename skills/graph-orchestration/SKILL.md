---
name: graph-orchestration
description: Shape multi-agent work as a graph BEFORE dispatching — what fans out in parallel, what must wait, how results converge. Use for planning any fan-out (N files/routes/sources → N subagents), "can these run in parallel or does one need the other's output", verification of findings (N skeptics trying to kill/refute each, diverse-lens reviewers, judge panels), discovery sweeps of unknown size (sweep until rounds turn up nothing new — loop-until-dry), a fan-out stuck waiting on its slowest worker (barrier vs pipeline), tiering cheap vs expensive models across nodes, parallel workers colliding on the same files, or computing dependency waves for a dispatch plan. Ships the on-graph-validate hook (cycles, false edges, write collisions, waves, critical path). NOT for Mastra createWorkflow code (mastra-workflows), task-list.md planning with approval (start-phase-plan), scoping an ambiguous big ask (scope-question-and-delegate), spawning/briefing workers (subagents), or watching running fleets (fleet-dispatch-and-watch).
---

# Graph orchestration (shape the work before you dispatch it)

A linear agent — do A, then B, then C — is a *degenerate graph*: every node one
edge in, one edge out. It's correct, slow, and fragile. Most "and then"s carry
no data. The job of this skill is to redraw the line as a graph, then hand the
graph to the `subagents` skill (or the `subagent`/workflow tools) to execute.

**Node** = one bounded job: one agent, explicit input, contracted output.
**Edge** = data actually moving: one node's output read by another's input.

## The edge test (apply to every "and then")

> Does the next step read the last step's output?

If no variable/file/artifact crosses, there is no edge — the two nodes are
independent and can run in parallel. If you can't draw the arrow, cut it.
Most chains lose 2–3 arrows this way and collapse into a *diamond*:

```
split → [worker × N in parallel] → reduce (plain code) → synthesize (one agent)
```

That skeleton (fan out → reduce → synthesize) is the workhorse behind repo
audits, dependency scans, multi-source research, and parallel code review.

## Contracts make nodes parallelizable

- **Node contract:** bounded input passed explicitly in the brief (never
  assumed from shared context — spawned instances start cold), output in a
  declared JSON shape the next node can consume without guessing.
- **Edge contract:** name the edge by its data shape, not its order. Then you
  can swap either endpoint without breaking the graph.
- **Edges are code, not agents.** Flatten/dedupe/filter/merge between stages is
  plain bash/Python/jq — deterministic, instant, zero tokens. Save agents for
  judgment, not plumbing. A graph where every edge is an agent pays rent on
  its own wiring.

## Topology rules (this is your latency and cost)

1. **Default to pipeline, not barrier.** A barrier (wait for ALL workers, then
   continue) makes everything wait on the slowest node. Stream each item
   through its stages independently unless a stage genuinely needs the whole
   set at once.
2. **A barrier is earned only by cross-set work:** dedupe across all results,
   rank the full set, early-exit when the total is empty, or a prompt that
   compares against "the other findings."
3. **Smell test:** `parallel → transform → parallel` where the middle transform
   has no cross-item dependency should have been a pipeline.
4. **Router nodes:** when the path depends on what a node found, let an agent
   *classify* (validated enum output) and let plain code *route* (if/switch).
   Judgment at the node, determinism on the edge — no emergent "the agent
   decided to skip the audit."

## Verification structures (the graph's real leverage)

Put a **verifier on the edge** — its only job is to try to *kill* a finding
before it flows downstream:

- **Adversarial verify:** N independent skeptics prompted to refute; keep the
  finding only if a majority fail to kill it.
- **Perspective-diverse verify:** each verifier gets a distinct lens
  (correctness / security / does-it-reproduce) — diversity catches failure
  modes N identical checks never will.
- **Judge panel:** N attempts from different angles, parallel judges score,
  synthesize from the winner grafting the runners-up's best ideas.

Verification is a *structural* property here, not a model property — which is
what makes routing worker nodes to cheap tiers safe (see AGENTS.md quality-gate
rule).

## Unknown-size discovery: loop until dry

When you can't know the job's size up front (bug sweeps, issue discovery):
keep spawning finder rounds until K consecutive rounds surface nothing new
(K=2 is typical). The detail that makes or breaks convergence: **dedupe
against everything SEEN, not just confirmed** — otherwise rejected findings
reappear every round and the loop never dries.

## Failure isolation

- One dead worker must not sink the batch: treat a failed node's output as
  null, drop it, and design every fan-in to tolerate missing inputs.
- **Writers need ownership.** Two parallel nodes writing the same files is a
  poisoned graph. Partition writes by directory/app, or serialize that pair —
  the on-graph-validate hook detects these collisions mechanically.

## Tier the models across the nodes

A graph makes the split obvious: bounded/repetitive nodes (extract, classify,
triage, bulk transform) route to cheap tiers; judgment nodes (synthesize,
adjudicate, review) stay on the build tier. Per AGENTS.md: recon →
`nemotron-nano-30b`, bulk → `nemotron-super-120b`, long-context reads →
`gemini-2.5-flash-lite`, merge/judgment → `claude-4.5-sonnet`. This turns a
token-hungry graph economical without touching its shape.

## Validate the graph mechanically (hook)

Before dispatching a multi-task plan, lint it:

```bash
echo '{"tasks":[
  {"key":"scan-a","writes":["out/a.json"],"est_minutes":5},
  {"key":"scan-b","writes":["out/b.json"],"est_minutes":8},
  {"key":"merge","depends_on":["scan-a","scan-b"],"reads":["out/a.json","out/b.json"],"est_minutes":3}
]}' | python3 ~/.pi/agent/hooks/graph/on-graph-validate.py
```

Reports: **cycles** (fatal), **false edges** (dependency declared but no data
flows — a wasted wait), **missing edges** (data flows but no dependency — a
race), **write collisions** within a wave, plus computed **waves**, **critical
path**, and the serial-vs-parallel speedup. Use it in start-phase-plan wave
planning and before any ≥3-node dispatch.

## Division of labor with sibling skills

| Question | Skill |
|---|---|
| What shape should this work be? (this skill) | graph-orchestration |
| How do I spawn/brief the workers? | subagents |
| Is this too big/ambiguous to start? What context does each worker get? | scope-question-and-delegate |
| Long-running fleet: dispatch, poll, escalate | fleet-dispatch-and-watch |
| Is the merged result actually done? | prove-it-live-before-done |

Deeper patterns with worked pseudo-code: `references/graph-patterns.md`.
