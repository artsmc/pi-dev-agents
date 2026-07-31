---
name: mastra-mcp-tools
description: "Mastra MCP integration in application code. NOT for installing/registering an MCP server in claude code, pi, cursor, or any agent host ('where do we install a user-level MCP?', 'set up pageindex MCP in claude code') — those are host-config questions, answer with the host's own docs. Covers: MCPClient (consuming tools, getTools()/listToolsets(), debugging listToolsets() returning empty), MCPServer (exposing agents/workflows; transports startStdio/startSSE/startHTTP incl. which to run behind nginx), converting existing helper functions into proper Mastra tools via createTool() with Zod schemas, publishing your Mastra MCP server to npm so other teams consume your agents from their own clients, and reusing external MCP servers instead of rebuilding tools."
---

# Mastra MCP (Model Context Protocol) Integration

Comprehensive guide for MCP integration with Mastra. Covers MCPClient for consuming external MCP servers (stdio/HTTP), MCPServer for exposing Mastra agents and workflows as MCP tools, custom tool creation with `createTool()`, and publishing MCP servers.

## Usage

```bash
/mastra-mcp-tools
```

Provides context for:
- `MCPClient` with `listTools()` and `listToolsets()`
- `MCPServer` constructor: `{ name, version, tools, agents }`
- Server methods: `startStdio()`, `startSSE()`, `startHTTP()`
- `createTool()` with `execute: async ({ context }) => {}`
- Agents become `ask_<key>` tools, workflows become `run_<key>` tools
- Tool annotations (`readOnlyHint`, `destructiveHint`)
- Publishing via npm, Docker, or HTTP
