/**
 * Summer Engine Proxy Tools
 */

import { z } from "zod";

const SUMMER_ENGINE_URL = process.env.SUMMER_ENGINE_URL || "http://localhost:3001";

async function proxyToSummerEngine(endpoint, body) {
  try {
    const response = await fetch(`${SUMMER_ENGINE_URL}${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(30000)
    });
    
    if (!response.ok) {
      return { content: [{ type: "text", text: `Summer Engine error: ${response.status}` }] };
    }
    
    const data = await response.json();
    return { content: [{ type: "text", text: JSON.stringify(data, null, 2) }] };
  } catch (e) {
    return {
      content: [{
        type: "text",
        text: `Summer Engine not available (${e.message}). Start Summer Engine first.`
      }]
    };
  }
}

export function registerSummerEngineTools(server) {

  server.tool(
    "summer_generate_scene",
    "Generate a Godot scene from natural language (local LLM)",
    {
      description: z.string().describe("Description of the scene"),
      scene_type: z.string().default("2d").describe("Scene type (2d, 3d, ui)")
    },
    async (params) => {
      return proxyToSummerEngine("/api/generate/scene", {
        prompt: params.description,
        type: params.scene_type
      });
    }
  );

  server.tool(
    "summer_generate_script",
    "Generate GDScript from natural language",
    {
      description: z.string().describe("What the script should do"),
      extends: z.string().default("Node").describe("Base class to extend")
    },
    async (params) => {
      return proxyToSummerEngine("/api/generate/script", {
        prompt: params.description,
        base_class: params.extends
      });
    }
  );

  server.tool(
    "summer_generate_texture",
    "Generate a texture from description",
    {
      description: z.string().describe("Description of the texture"),
      width: z.number().default(256).describe("Width in pixels"),
      height: z.number().default(256).describe("Height in pixels")
    },
    async (params) => {
      return proxyToSummerEngine("/api/generate/texture", {
        prompt: params.description,
        width: params.width,
        height: params.height
      });
    }
  );

  server.tool(
    "summer_chat",
    "Chat with local AI for game design help",
    {
      message: z.string().describe("Your message")
    },
    async (params) => {
      return proxyToSummerEngine("/api/chat", { message: params.message });
    }
  );

  server.tool(
    "summer_status",
    "Check if Summer Engine is running",
    {},
    async () => {
      try {
        const response = await fetch(`${SUMMER_ENGINE_URL}/api/status`, {
          signal: AbortSignal.timeout(5000)
        });
        const data = await response.json();
        return { content: [{ type: "text", text: JSON.stringify(data, null, 2) }] };
      } catch {
        return {
          content: [{
            type: "text",
            text: "Summer Engine not running. Start: Summer.exe"
          }]
        };
      }
    }
  );
}
