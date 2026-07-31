---
name: mastra-agents
description: "Mastra Agent development guide — creating or adding a new agent to a repo ('add an agent in apps/mastra/src/agents that reviews PR diffs'), binding createTool() tools to an agent with runtime/requestContext (per-user units, auth), structured JSON output validated by Zod schemas, step caps / maxSteps so an agent doesn't loop forever, voice/TTS speaking agents, memory, networks (agent.network()), inputProcessors/outputProcessors (PII detection, moderation), dynamic instructions/models, and requireToolApproval HITL. Prefer this over mastra-dev when the work is about an agent's behavior or capabilities rather than project scaffolding."
---

# Mastra Agent Development

Comprehensive guide for building Mastra agents with LLM integration, tool binding, memory configuration, agent networks, processors, guardrails, and voice capabilities. Loads validated API patterns from official Mastra documentation.

## Usage

```bash
/mastra-agents
```

Provides context for:
- Agent class constructor and configuration
- Model string format (`'provider/model-name'`)
- Tool integration with `createTool()`
- Memory integration with options-based config
- Structured output with `structuredOutput: { schema }`
- Agent networks via `.network()`
- Input/output processors
- Voice integration (TTS/STT)
