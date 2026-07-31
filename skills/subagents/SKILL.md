---
name: subagents
description: Delegate work to specialist agent personas (debugger, frontend, security auditor, spec-writer, …) — pi's replacement for Claude Code's Task tool and TeamCreate. Use when work should be fanned out to a specialist, when several independent tasks can run in parallel, when a cheap model should do recon/bulk work while you stay on the build tier, or when a ported skill says "spawn a subagent", "Task tool", "TeamCreate", or "launch N agents in parallel". Prefer the `subagent` tool (pi-subagents extension) when it is available; this skill's run-agent.sh is the zero-dep fallback and the harness used by benchmark scripts.
---

# Subagents (specialist delegation)

The personas live at `~/.pi/agent/skills/agents/<name>/SKILL.md` (ported from
claude-dev-agents) and are exported to `~/.pi/agent/agents/<name>.md` for the
pi-subagents extension (`bin/export-agents.py`, run by install.sh).

## Preferred: the `subagent` tool (pi-subagents extension)

If a `subagent` tool is registered in this session, use it — it does in-process
delegation with async runs, chains, parallel fan-out, artifacts, and status
(`orchestrate`/workflow tools may also be present from the other orchestration
extensions). All 19 ported personas are discovered automatically, each pinned
to its tier via `model:` frontmatter. Manage them with `/subagents`.

## Fallback: the headless dispatcher

```bash
~/.pi/agent/skills/subagents/scripts/run-agent.sh <agent|none> [options] -- <task brief>
```

| Option | Meaning |
|---|---|
| `-m MODEL` | model alias override (default: persona's `pi-model` metadata, else `claude-4.5-sonnet`) |
| `-C DIR` | working directory for the spawned instance |
| `-s NAME` | also load skill NAME from `~/.pi/agent/skills` (repeatable) |
| `-b` | background; prints `PID LOGFILE`, logs to `~/.pi/agent/logs/subagents/` |

`none` = no persona, just a scoped headless run (right for recon/bulk on cheap tiers).

List available personas: `ls ~/.pi/agent/skills/agents/`

## Rules for good delegation

0. **Shape before dispatch.** For anything beyond a single hand-off, draw the
   graph first (graph-orchestration skill): apply the edge test (*does the next
   step read the last step's output?*), default to per-item pipelines over
   barriers, and lint multi-task plans with
   `hooks/graph/on-graph-validate.py` (cycles, false edges, write collisions).
1. **Scoped briefs, never whole context.** Follow the scope-question-and-delegate
   skill: task + exact inputs (file paths, commands) + output contract + constraints.
   The spawned instance starts cold; everything it needs goes in the brief.
2. **Route the model to the job** (AGENTS.md policy): recon/bulk → `-m nemotron-nano-30b`
   / `-m nemotron-super-120b`, long-context reads → `-m gemini-2.5-flash-lite`,
   implementation/review → default build tier.
3. **Parallel fan-out** = several `-b` runs, then poll the logs:
   ```bash
   scripts/run-agent.sh frontend-developer -b -- "…" ; scripts/run-agent.sh nextjs-qa-developer -b -- "…"
   # then: tail/read the printed logfiles; a finished run's log ends with the final answer
   ```
4. **Verify, don't trust.** Quality gates (lint/build/test, prove-it-live-before-done)
   decide whether delegated work is done — not the subagent's own claim.
5. **Writes need ownership.** Never point two background writers at the same files.
   Partition by directory/app, or serialize.

## Mapping from Claude Code orchestration (for ported skills)

| Claude Code | Here |
|---|---|
| `Task` tool (`subagent_type: X`) | `run-agent.sh X -- "<brief>"` |
| N parallel Task calls in one turn | N `run-agent.sh … -b` calls, then wait on logs |
| `TeamCreate` / `SendMessage` / `TaskList` | no persistent teams — use waves of background runs + a working-memory file (`~/.pi/agent/working-memory/<job>.md`) that you update between waves; for real long-running coordination use the Orca `orchestration` skill instead |
| grader/reviewer subagent | `run-agent.sh none -m gpt-oss-120b -- "<grade rubric + artifact paths>"` |

## Adopting a persona in-session

Personas are hidden from the system prompt (`disable-model-invocation: true`).
To become one in the current session: `/skill:<agent-name>` (e.g. `/skill:security-auditor`).
