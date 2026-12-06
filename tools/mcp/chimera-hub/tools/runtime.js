/**
 * Chimera Runtime Tools — MCP tools that communicate with a running Godot instance.
 * Connects to MCPBridge TCP server on port 9879.
 */

import { z } from "zod";
import { Socket } from "net";
import { appendFileSync } from "fs";
import { formatResponse, formatError, formatStandingChange, CATEGORY_EMOJI } from "./format.js";

const DBG = process.env.CHIMERA_RUNTIME_DEBUG
  ? "C:/Users/aditya/Desktop/project-chimera/tools/mcp/chimera-hub/runtime_debug.log"
  : null;
function dbg(msg) {
  if (DBG) {
    try { appendFileSync(DBG, `${Date.now()} ${msg}\n`); } catch {}
  }
}

const GODOT_HOST = "127.0.0.1";
const GODOT_PORT = 9879;
const DEFAULT_TIMEOUT_MS = 5000;

function sendCommand(command, args = {}, timeoutMs = DEFAULT_TIMEOUT_MS) {
  dbg(`sendCommand enter ${command}`);
  return new Promise((resolve, reject) => {
    const socket = new Socket();
    const timer = setTimeout(() => {
      socket.destroy();
      dbg(`sendCommand TIMEOUT ${command}`);
      reject(new Error(`Timeout connecting to Godot on port ${GODOT_PORT}. Is the game running?`));
    }, timeoutMs);

    let buffer = "";

    socket.connect(GODOT_PORT, GODOT_HOST, () => {
      const msg = JSON.stringify({ command, args }) + "\n";
      socket.write(msg);
    });

    socket.on("data", (data) => {
      buffer += data.toString();
      if (buffer.includes("\n")) {
        clearTimeout(timer);
        socket.destroy();
        dbg(`sendCommand done ${command} bytes=${buffer.length}`);
        try {
          const lines = buffer.split("\n").filter(l => l.trim());
          const lastLine = lines[lines.length - 1];
          resolve(JSON.parse(lastLine));
        } catch (e) {
          reject(new Error(`Invalid response from Godot: ${buffer.slice(0, 200)}`));
        }
      }
    });

    socket.on("error", (err) => {
      clearTimeout(timer);
      reject(new Error(`Connection failed: ${err.message}. Is the game running with MCPBridge?`));
    });
  });
}

export function registerRuntimeTools(server) {

  server.tool(
    "chimera_runtime_state",
    "Get live game state from running Godot instance (location, time, standing, clues)",
    {},
    async () => {
      try {
        const state = await sendCommand("get_state");
        const location = state.location || "unknown";
        const day = state.day || 1;
        const hour = state.hour || 7;
        const clues = state.discovered_clues?.length || 0;
        const standing = state.standing || {};
        const standingText = Object.entries(standing)
          .map(([npc, val]) => {
            const v = val;
            const arrow = v > 0.3 ? "🟢" : v < -0.3 ? "🔴" : "🟡";
            return `${arrow} ${npc}: ${v > 0 ? "+" : ""}${v.toFixed(2)}`;
          })
          .join("\n");
        const summary = `📍 **Location:** ${location}\n⏰ **Time:** Day ${day}, ${Math.floor(hour)}:${String(Math.round((hour % 1) * 60)).padStart(2, '0')}\n🧩 **Clues:** ${clues} discovered\n\n**Standing:**\n${standingText}`;
        return {
          content: [{
            type: "text",
            text: `${CATEGORY_EMOJI.state} **Game State**\n\n${summary}\n\n---\n\n${JSON.stringify(state, null, 2)}`,
            annotations: { audience: ["user", "assistant"], priority: 0.9 }
          }]
        };
      } catch (e) {
        return formatError(e.message, "State query failed");
      }
    }
  );

  server.tool(
    "chimera_runtime_travel",
    "Travel to a location in the running game",
    {
      destination: z.string().describe("Location ID (e.g. 'dorm', 'library', 'university')")
    },
    async (params) => {
      try {
        const result = await sendCommand("travel", { destination: params.destination });
        return {
          content: [{
            type: "text",
            text: `${CATEGORY_EMOJI.travel} **Traveled to ${result.location || params.destination}**\n\n${JSON.stringify(result, null, 2)}`,
            annotations: { audience: ["user", "assistant"], priority: 0.8 }
          }]
        };
      } catch (e) {
        return formatError(e.message, "Travel failed");
      }
    }
  );

  server.tool(
    "chimera_runtime_talk",
    "Get available dialogue topics for an NPC in the running game",
    {
      npc_id: z.string().describe("NPC ID (e.g. 'alex', 'jordan', 'sam')")
    },
    async (params) => {
      try {
        const result = await sendCommand("talk", { npc_id: params.npc_id });
        return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }] };
      } catch (e) {
        return { content: [{ type: "text", text: `Error: ${e.message}` }] };
      }
    }
  );

  server.tool(
    "chimera_runtime_interrogate",
    "Interrogate an NPC with a specific topic and style in the running game",
    {
      npc_id: z.string().describe("NPC ID"),
      topic_id: z.string().describe("Topic ID (e.g. 'that_night', 'the_camera')"),
      style: z.number().default(0).describe("Style: 0=Direct, 1=Empathetic, 2=Confrontational")
    },
    async (params) => {
      try {
        const result = await sendCommand("interrogate", {
          npc_id: params.npc_id,
          topic_id: params.topic_id,
          style: params.style,
        });
        const styleName = result.style || (params.style === 0 ? "Direct" : params.style === 1 ? "Empathetic" : "Confrontational");
        const reveal = result.reveal_clue ? `\n🧩 **Clue revealed:** ${result.reveal_clue}` : "";
        const followUp = result.follow_up ? `\n🔓 **Follow-up unlocked:** ${result.follow_up}` : "";
        const standing = result.standing_change ? `\n${result.standing_change}` : "";
        return {
          content: [{
            type: "text",
            text: `${CATEGORY_EMOJI.interrogation} **Interrogating ${params.npc_id}** (${styleName})\n\n**Topic:** ${params.topic_id}\n**Response:** ${result.response || "N/A"}${reveal}${followUp}${standing}\n\n---\n\n${JSON.stringify(result, null, 2)}`,
            annotations: { audience: ["user", "assistant"], priority: 0.9 }
          }]
        };
      } catch (e) {
        return formatError(e.message, "Interrogation failed");
      }
    }
  );

  server.tool(
    "chimera_runtime_search",
    "Search a location for clues in the running game",
    {
      point_id: z.string().describe("Search point ID (e.g. 'desk_case_notes', 'university_noticeboard')")
    },
    async (params) => {
      try {
        const result = await sendCommand("search", { point_id: params.point_id });
        const clues = result.clues_found || [];
        const actions = result.actions || [];
        const clueCount = actions.filter((a) => a.has_clue).length;
        const clueText = clues.length > 0
          ? `\n🧩 **Clues found:** ${clues.join(", ")}`
          : `\n${CATEGORY_EMOJI.warning} **No clues found** at this location`;
        const actionList = actions.map((a) => {
          const icon = a.has_clue ? "🔍" : "  ";
          return `${icon} ${a.label} (${a.risk})`;
        }).join("\n");
        return {
          content: [{
            type: "text",
            text: `${CATEGORY_EMOJI.search} **Searched: ${result.label || params.point_id}**\n\n${clueText}\n\n**Actions available:**\n${actionList}\n\n---\n\n${JSON.stringify(result, null, 2)}`,
            annotations: { audience: ["user", "assistant"], priority: 0.8 }
          }]
        };
      } catch (e) {
        return formatError(e.message, "Search failed");
      }
    }
  );

  server.tool(
    "chimera_runtime_accuse",
    "Accuse a suspect in the running game",
    {
      suspect_id: z.string().describe("Suspect ID (e.g. 'alex', 'jordan')")
    },
    async (params) => {
      try {
        const result = await sendCommand("accuse", { suspect_id: params.suspect_id });
        return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }] };
      } catch (e) {
        return { content: [{ type: "text", text: `Error: ${e.message}` }] };
      }
    }
  );

  server.tool(
    "chimera_runtime_npcs",
    "Get all NPCs with current standing from running game",
    {},
    async () => {
      try {
        const result = await sendCommand("get_npcs");
        return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }] };
      } catch (e) {
        return { content: [{ type: "text", text: `Error: ${e.message}` }] };
      }
    }
  );

  server.tool(
    "chimera_runtime_clues",
    "Get all clues with discovery status from running game",
    {},
    async () => {
      try {
        const result = await sendCommand("get_clues");
        return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }] };
      } catch (e) {
        return { content: [{ type: "text", text: `Error: ${e.message}` }] };
      }
    }
  );

  server.tool(
    "chimera_runtime_endings",
    "Get all endings from running game",
    {},
    async () => {
      try {
        const result = await sendCommand("get_endings");
        return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }] };
      } catch (e) {
        return { content: [{ type: "text", text: `Error: ${e.message}` }] };
      }
    }
  );

  server.tool(
    "chimera_runtime_relationships",
    "Get NPC relationships from running game",
    {},
    async () => {
      try {
        const result = await sendCommand("get_relationships");
        return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }] };
      } catch (e) {
        return { content: [{ type: "text", text: `Error: ${e.message}` }] };
      }
    }
  );

  server.tool(
    "chimera_runtime_adjust_standing",
    "Adjust NPC standing in the running game",
    {
      npc_id: z.string().describe("NPC ID"),
      delta: z.number().describe("Standing change (-1.0 to 1.0)")
    },
    async (params) => {
      try {
        const result = await sendCommand("adjust_standing", {
          npc_id: params.npc_id,
          delta: params.delta,
        });
        return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }] };
      } catch (e) {
        return { content: [{ type: "text", text: `Error: ${e.message}` }] };
      }
    }
  );

  server.tool(
    "chimera_runtime_time",
    "Get current game time from running game",
    {},
    async () => {
      try {
        const result = await sendCommand("get_time");
        return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }] };
      } catch (e) {
        return { content: [{ type: "text", text: `Error: ${e.message}` }] };
      }
    }
  );

  server.tool(
    "chimera_runtime_rapport",
    "Build rapport with an NPC through small talk, compliments, listening, or sharing",
    {
      npc_id: z.string().describe("NPC ID"),
      approach: z.enum(["small_talk", "compliment", "listen", "share"]).default("small_talk").describe("Rapport building approach")
    },
    async (params) => {
      try {
        const result = await sendCommand("rapport", {
          npc_id: params.npc_id,
          approach: params.approach,
        });
        const trustGain = result.trust_gain || 0;
        const standing = result.standing || 0;
        const arrow = trustGain > 0.1 ? "🟢" : trustGain > 0 ? "🟡" : "⚪";
        const standingBar = "█".repeat(Math.round(Math.max(0, standing) * 10)) + "░".repeat(10 - Math.round(Math.max(0, standing) * 10));
        return {
          content: [{
            type: "text",
            text: `${CATEGORY_EMOJI.rapport} **Rapport with ${params.npc_id}**\n\n**Approach:** ${result.approach || params.approach}\n**Response:** ${result.response || "N/A"}\n${arrow} **Trust:** +${trustGain.toFixed(2)}\n❤️ **Standing:** [${standingBar}] ${standing.toFixed(2)}`,
            annotations: { audience: ["user", "assistant"], priority: 0.8 }
          }]
        };
      } catch (e) {
        return formatError(e.message, "Rapport failed");
      }
    }
  );

  server.tool(
    "chimera_runtime_scheduled_events",
    "Get upcoming scheduled events from running game",
    {
      day: z.number().optional().describe("Current day (defaults to game day)"),
      hour: z.number().optional().describe("Current hour (defaults to game hour)"),
      lookahead_hours: z.number().default(168).describe("Hours to look ahead")
    },
    async (params) => {
      try {
        const result = await sendCommand("get_scheduled_events", {
          day: params.day,
          hour: params.hour,
          lookahead_hours: params.lookahead_hours,
        });
        const events = result.events || [];
        const eventList = events.map((e) => {
          const emoji = e.urgent ? "🔴" : e.soon ? "🟡" : "🟢";
          return `${emoji} **${e.name}** - ${e.location} (Day ${e.day}, ${e.hour}:00)`;
        }).join("\n");
        return {
          content: [{
            type: "text",
            text: `${CATEGORY_EMOJI.event} **Scheduled Events**\n\n${events.length > 0 ? eventList : "No upcoming events"}`,
            annotations: { audience: ["user", "assistant"], priority: 0.7 }
          }]
        };
      } catch (e) {
        return formatError(e.message, "Events query failed");
      }
    }
  );

  server.tool(
    "chimera_runtime_evidence_quality",
    "Get evidence quality breakdown from running game",
    {},
    async () => {
      try {
        const result = await sendCommand("get_evidence_quality");
        return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }] };
      } catch (e) {
        return { content: [{ type: "text", text: `Error: ${e.message}` }] };
      }
    }
  );

  server.tool(
    "chimera_runtime_search_actions",
    "Get search point actions and details from running game",
    {
      point_id: z.string().optional().describe("Search point ID (omit to list all points)")
    },
    async (params) => {
      try {
        const result = await sendCommand("get_search_actions", {
          point_id: params.point_id,
        });
        return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }] };
      } catch (e) {
        return { content: [{ type: "text", text: `Error: ${e.message}` }] };
      }
    }
  );

  server.tool(
    "chimera_runtime_screenshot",
    "Capture a screenshot of the running game. Returns base64 image data.",
    {
      format: z.enum(["png", "jpg"]).default("png").describe("Image format"),
      max_width: z.number().default(0).describe("Max width in pixels (0 = full resolution)")
    },
    async (params) => {
      try {
        const result = await sendCommand("screenshot", {
          format: params.format,
          max_width: params.max_width,
        }, 15000);
        if (result.error) {
          return formatError(result.error, "Screenshot failed");
        }
        const sizeKB = Math.round((result.size_bytes || 0) / 1024);
        return {
          content: [
            {
              type: "text",
              text: `${CATEGORY_EMOJI.screenshot} **Screenshot Captured**\n\n**Size:** ${result.width}x${result.height} (${sizeKB}KB)\n**Format:** ${result.mime}`,
              annotations: { audience: ["user", "assistant"], priority: 0.6 }
            },
            {
              type: "image",
              data: result.data,
              mimeType: result.mime,
            }
          ]
        };
      } catch (e) {
        return formatError(e.message, "Screenshot failed");
      }
    }
  );
}
