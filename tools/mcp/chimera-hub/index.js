#!/usr/bin/env node

/**
 * Project Chimera Hub MCP Server
 * 
 * Unified gateway that combines:
 * - Chimera-native tools (locations, NPCs, clues, endings, game data)
 * - Summer Engine proxy (local AI generation)
 * - Proxied tool MCPs (godot, blender, tiled, audacity, etc.)
 * 
 * Usage:
 *   node index.js                          # stdio mode (for Claude, Cursor)
 *   node index.js --http --port 8888       # HTTP mode (for web clients)
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { registerChimeraTools } from "./tools/chimera.js";
import { registerSummerEngineTools } from "./tools/summer-engine.js";
import { registerProxyTools } from "./tools/proxy.js";
import { registerRuntimeTools } from "./tools/runtime.js";

const server = new McpServer({
  name: "chimera-hub",
  version: "1.0.0"
});

// Register all tool categories
registerChimeraTools(server);
registerSummerEngineTools(server);
registerProxyTools(server);
registerRuntimeTools(server);

// Start server
const transport = new StdioServerTransport();
await server.connect(transport);

console.error("Chimera Hub MCP Server running on stdio");
