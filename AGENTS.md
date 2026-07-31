# pi-dev-agents

Multi-provider agent config for the [pi](https://pi.dev) coding agent — the pi-based sibling of `claude-dev-agents`. Skills are the same Agent Skills (SKILL.md) format; model routing spans Anthropic, OpenAI, Google, and NVIDIA Nemotron.

## Model routing policy

All models are served through the internal **LiteLLM proxy** — one OpenAI-compatible endpoint, one virtual key (`LITELLM_API_KEY`), all four providers behind it. Model ids in `models.json` are the proxy's `model_name` aliases. Pick the tier for the job; switch in-session with `/model`, or launch with `pi --model <name>`.

| Use case | Tier | LiteLLM alias |
|---|---|---|
| Agentic implementation, debugging, code review | build | `claude-4.5-sonnet` (or `-thinking` for hard problems) |
| Long-context analysis: big docs, whole-repo reads, log dumps | longcontext | `gemini-2.5-flash-lite` (1M context) |
| General chat, spec drafting, second-opinion review | general | `gpt-oss-120b` |
| Cheap recon: file triage, summarization, search-and-report | recon | `nemotron-nano-30b` (alt: `claude-3-haiku`) |
| Bulk mechanical transforms across many files | bulk | `nemotron-super-120b` |

Sandbox quirk: `nemotron-nano-9b` leaks raw thinking (`…</think>`) into message content through the proxy — prefer `nemotron-nano-30b` for recon until the proxy strips think tags.

Rules of thumb:

- Start sessions on the cheapest tier that can do the current step; escalate with `/model` when the work turns agentic. pi converts provider-specific context (e.g. thinking traces) on switch, so escalating mid-session is safe.
- Quality gates are model-agnostic: lint/build/test gates decide whether work is done, not the model's own claim (see the `prove-it-live-before-done` skill). This is what makes routing work to cheaper models safe.
- Cross-provider fallbacks, spend caps, and retries belong in the LiteLLM proxy config, not here — this file only names the aliases and picks per-task tiers.

## Repo conventions

- Skills live in `skills/<name>/SKILL.md` (+ optional `scripts/`, `references/`, `evals/`). Frontmatter: `name` (kebab-case) and `description` (≤1024 chars, says *when* to use it) are required.
- Heavy content goes in `references/` — SKILL.md stays lean; the agent reads references on demand.
- Helper scripts are zero-dependency (bash or Python stdlib only).
- This repo is internal (GitLab Enterprise). Install via `./install.sh` symlinks or `npx skills add <git-url>`; nothing here is published publicly.
- Conventional commit messages.
