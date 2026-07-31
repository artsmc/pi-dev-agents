# Project Brief

## Project Name
pi-dev-agents

## Core Purpose
Multi-provider sibling of `claude-dev-agents`: the same skill-library philosophy (portable Agent Skills, zero-dep helper tools, quality-gate discipline) rebuilt for the [pi](https://pi.dev) coding agent, with all models served through the company LiteLLM proxy so work can be routed by use case — cheap Nemotron for recon/bulk, Gemini for long context, GPT for general work, Claude for agentic implementation.

## Key Objectives
- Route model usage by task tier (recon / bulk / longcontext / general / build) instead of running everything on one premium model
- Keep skills in the portable SKILL.md format so they install into both pi and Claude Code from internal GitLab
- Centralize keys, budgets, fallbacks, and MCP servers on the LiteLLM proxy — nothing provider-specific in this repo
- Port the claude-dev-agents library incrementally: reasoning skills verbatim, integration skills CLI-first, hooks as pi TypeScript extensions

## Scope
**In:** pi config (`models.json`), routing policy (`AGENTS.md`), ported skills, install tooling, porting-pattern documentation.
**Out:** the LiteLLM proxy's own config (owned by proxy admin — budgets, provider keys, MCP registration); the original claude-dev-agents repo (stays as-is for Claude Code); agent-persona orchestration (pi has no subagent layer — future work via bash/tmux spawning).

## Success Criteria
- A dev can clone, `./install.sh`, export `LITELLM_API_KEY`, and get all model tiers in pi's `/model` picker
- Skills fire in pi the same way they fire in Claude Code
- Every ported integration skill works without a local MCP server (CLI-first, or the LiteLLM MCP gateway)
- Per-user usage attribution and budgets work once individual virtual keys are handed out
