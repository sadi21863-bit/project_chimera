/**
 * Proxy Tools — routes requests to external MCP servers
 */

import { z } from "zod";

const PROXIES = {
  godot: { name: "Godot MCP", port: parseInt(process.env.GODOT_MCP_PORT || "6505") },
  blender: { name: "Blender MCP", port: parseInt(process.env.BLENDER_MCP_PORT || "9876") },
  tiled: { name: "Tiled MCP", port: parseInt(process.env.TILED_MCP_PORT || "8080") },
  audacity: { name: "Audacity MCP", port: parseInt(process.env.AUDACITY_MCP_PORT || "8000") },
  pixelorama: { name: "Pixelorama MCP", port: parseInt(process.env.PIXELORAMA_MCP_PORT || "9877") }
};

async function proxyToMCP(proxyName, toolName, args) {
  const proxy = PROXIES[proxyName];
  if (!proxy) return { content: [{ type: "text", text: `Unknown proxy: ${proxyName}` }] };
  
  try {
    const response = await fetch(`http://localhost:${proxy.port}/mcp`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        jsonrpc: "2.0",
        method: "tools/call",
        params: { name: toolName, arguments: args },
        id: Date.now()
      }),
      signal: AbortSignal.timeout(30000)
    });
    
    if (!response.ok) {
      return { content: [{ type: "text", text: `${proxy.name} error: ${response.status}. Is it running?` }] };
    }
    
    const data = await response.json();
    return data.result || { content: [{ type: "text", text: JSON.stringify(data) }] };
  } catch (e) {
    return { content: [{ type: "text", text: `${proxy.name} not available (${e.message})` }] };
  }
}

export function registerProxyTools(server) {

  for (const [name, proxy] of Object.entries(PROXIES)) {
    server.tool(
      `proxy_${name}`,
      `Call a tool on ${proxy.name}`,
      {
        tool: z.string().describe(`Tool name on ${proxy.name}`),
        args: z.record(z.any()).default({}).describe("Tool arguments")
      },
      async (params) => {
        return proxyToMCP(name, params.tool, params.args);
      }
    );
  }

  server.tool(
    "pipeline_import_tiled_to_godot",
    "Import a Tiled map into Godot as a scene",
    {
      tiled_file: z.string().describe("Path to .tmj/.tmx file"),
      godot_scene: z.string().describe("Target Godot scene path")
    },
    async (params) => {
      return {
        content: [{
          type: "text",
          text: `Pipeline: Tiled → Godot\nSource: ${params.tiled_file}\nTarget: ${params.godot_scene}\n\nUse proxy_tiled to read, then chimera_write_file to create scene.`
        }]
      };
    }
  );

  server.tool(
    "pipeline_export_godot_to_blender",
    "Export Godot mesh/scene to Blender",
    {
      godot_path: z.string().describe("Path to Godot resource"),
      blender_target: z.string().describe("Target Blender project")
    },
    async (params) => {
      return {
        content: [{
          type: "text",
          text: `Pipeline: Godot → Blender\nSource: ${params.godot_path}\nTarget: ${params.blender_target}`
        }]
      };
    }
  );

  server.tool(
    "pipeline_process_audio",
    "Process audio through Audacity",
    {
      input_file: z.string().describe("Source audio file"),
      output_file: z.string().describe("Target audio file"),
      operations: z.array(z.string()).describe("Operations (normalize, trim, fade)")
    },
    async (params) => {
      return {
        content: [{
          type: "text",
          text: `Pipeline: Audio\nInput: ${params.input_file}\nOutput: ${params.output_file}\nOperations: ${params.operations.join(", ")}\n\nUse proxy_audacity to execute.`
        }]
      };
    }
  );

  server.tool(
    "proxy_status",
    "Check status of all proxied MCP servers",
    {},
    async () => {
      const status = {};
      for (const [name, proxy] of Object.entries(PROXIES)) {
        try {
          const response = await fetch(`http://localhost:${proxy.port}/health`, {
            signal: AbortSignal.timeout(2000)
          });
          status[name] = { port: proxy.port, status: response.ok ? "online" : "error" };
        } catch {
          status[name] = { port: proxy.port, status: "offline" };
        }
      }
      return { content: [{ type: "text", text: JSON.stringify(status, null, 2) }] };
    }
  );
}
