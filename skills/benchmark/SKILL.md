---
name: benchmark
description: Benchmark the pi agent/skill library against REAL usage history — mines actual prompts from Claude Code history (~/.claude/history.jsonl, ~/.claude/projects) and pi's own sessions (~/.pi/agent/sessions), then runs (1) an agent outcome benchmark (headless pi runs per persona/model, graded and aggregated), (2) a labeled skill-trigger benchmark (per-skill recall / false-fire against the installed roster), and (3) a real-usage replay showing which skills fire on your actual prompts. Every run is recorded in ~/.pi/agent/benchmarks/history.jsonl so results are comparable over time. Use after editing agents/skills, after a model release, when picking model tiers, or when asked "did the change help", "re-run the benchmarks", "are skills triggering correctly", "which model should X use".
---

# Benchmark (agents + skills, grounded in real history)

Workspace: `~/.pi/agent/benchmarks/`
- `corpus/` — mined query corpora (real prompts from Claude Code + pi history)
- `<ts>-<label>/` — one iteration dir per run (full results.json, run dirs)
- `history.jsonl` — append-only summary of every benchmark run (our own history; scripts append automatically). Compare runs by diffing lines with the same `kind`.

All scripts are zero-dep (bash / Python stdlib). Trigger benchmarks call the LiteLLM proxy directly — need `LITELLM_API_KEY` exported.

## 0. Mine the corpus (do this first, refresh occasionally)

```bash
python3 scripts/mine_history.py                       # all sources -> corpus/queries.jsonl
python3 scripts/mine_history.py --project low-code --since 2026-06-01 --sample 300 \
  --out ~/.pi/agent/benchmarks/corpus/lowcode-recent.jsonl
```

Sources: `~/.claude/history.jsonl` (7k+ real prompts), Claude session transcripts, pi's own sessions. Filters out slash commands, tool results, pasted blobs; dedupes.

## 1. Skill-trigger benchmark (labeled)

Measures per-skill recall and false-fire rate against the **installed** roster (`~/.pi/agent/skills`), using each skill's `evals/trigger-eval.json` (36 ported skills ship one).

```bash
python3 scripts/run_trigger_benchmark.py                          # full library
python3 scripts/run_trigger_benchmark.py --only pm-db,spec-plan   # focused
```

Judge model defaults to `gpt-oss-120b` (cheap, good enough for routing); pass `--model claude-4.5-sonnet` to sanity-check against the build tier. Read the tail of the report: skills sorted by accuracy — bottom entries need description edits (then re-run `--only` to confirm).

## 2. Real-usage replay (unlabeled, from your history)

Routes real mined prompts against the roster; reports the firing distribution.

```bash
python3 scripts/run_trigger_benchmark.py --corpus ~/.pi/agent/benchmarks/corpus/queries.jsonl --limit 300
```

What to look for:
- **Skills that never fire** on real usage → description too narrow, or dead weight.
- **Skills that fire on everything** → description too greedy (false-fire risk).
- **High NONE rate on prompts a skill should own** → open results.json, find those queries, add them to that skill's `evals/trigger-eval.json` as labeled cases, fix the description, re-run mode 1.

## 3. Agent outcome benchmark

Compare persona/model configs on fixed eval prompts against a real repo. One eval = a prompt file + assertions.

```bash
# one run per (eval × config):
scripts/run_eval.sh ~/.pi/agent/benchmarks/$(date +%Y%m%d)-agents debug-500 new \
  claude-4.5-sonnet ~/.pi/agent/skills/agents/debugger-specialist/SKILL.md \
  prompts/debug-500.md /home/artsmc/applications/low-code
```

Good eval prompts come from the corpus: pick real past tasks (mine with `--project`), pin them as prompt files, write 5-10 assertions each. Then:

1. **Snapshot before editing** — `cp -r ~/.pi/agent/skills/agents <iteration-dir>/agents-snapshot` so old vs new is reproducible.
2. **Run both configs** per eval (`old`/`new`, or `sonnet`/`nemotron` for tier decisions). Parallelize with `&`.
3. **Grade** — spawn graders via the subagents skill: `run-agent.sh none -m gpt-oss-120b -- "<grader instructions from ~/.pi/agent/skills/skill-creator/agents/grader.md + assertions + run dir>"`. Graders write `grading.json` (`expectations: [{text, passed, evidence}]` + `summary: {passed, failed, total, pass_rate}`).
4. **Aggregate** — `cd ~/.pi/agent/skills/skill-creator && python3 -m scripts.aggregate_benchmark <iteration-dir> --skill-name <label>` (timing.json written by run_eval.sh feeds tokens/cost/latency).
5. **Report honestly** — totals for tokens/cost; thinking models spend more exploration tokens. Quality gates decide, not vibes.

## Cadence

- After editing any skill description → mode 1 `--only` that skill.
- After adding/porting skills → mode 2 (does the roster still route sanely?).
- After a model release or tier-routing change → mode 3 on 2-3 evals, both models.
- Monthly-ish → refresh corpus (mode 0) + full mode 1; diff `history.jsonl` against the previous entry.
