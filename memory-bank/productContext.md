# Product Context

## User Problems
`claude-dev-agents` turned Claude Code into a coordinated development environment, but it is bound to one harness and one model family. The team leverages LiteLLM as its model gateway and wants to pick models per use case (Nemotron, OpenAI/gpt-oss, Gemini, Anthropic) without rebuilding the skill library per harness. pi was chosen because its provider layer speaks to any OpenAI-compatible endpoint, switches models mid-session with cross-provider context handoff, and consumes the same Agent Skills format.

## Solution Approach
Rebuild the library on pi with LiteLLM as the single gateway: one repo of portable skills + a `models.json` naming proxy aliases, installed via symlinks. Internal developers (Credence) each clone the repo, run `install.sh`, and authenticate with a personal LiteLLM virtual key. The proxy admin (separate role) owns budgets, keys, and MCP registration.

## Key Features
- **One key, all models:** `export LITELLM_API_KEY` is the entire per-dev auth story.
- **Tier switching is a menu, not a config edit:** `/model` in-session shows tier-labeled entries (the `name` field carries the tier); `pi --model <alias>` at launch.
## User Experience Goals
- **Skills behave identically to claude-dev-agents:** same trigger discipline, same terse output style, same quality skepticism (`prove-it-live-before-done`).
- **Cheap by default, escalate deliberately:** start sessions on recon-tier models; move up when work turns agentic.
- **Zero per-dev config beyond the key:** clone, install, export — no provider setup, no model wrangling.

## Key Workflows
1. Daily driving: pi + LiteLLM tiers + ported skills.
2. GitLab maintenance: `gitlab-maintainer` skill (pipeline triage/fix, MR review) via `glab`.
3. Verification: `prove-it-live-before-done` gates every completion claim.
4. Future: PM-DB-backed phase execution once execution skills are ported.
