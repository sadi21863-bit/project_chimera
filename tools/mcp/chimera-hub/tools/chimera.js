/**
 * Chimera-native tools — direct access to game data
 */

import { z } from "zod";
import { readFileSync, writeFileSync, readdirSync, existsSync } from "fs";
import { join } from "path";

const PROJECT_ROOT = process.env.CHIMERA_ROOT || "C:/Users/aditya/Desktop/project-chimera/godot";

function readFile(path) {
  return readFileSync(join(PROJECT_ROOT, path), "utf-8");
}

function writeFile(path, content) {
  writeFileSync(join(PROJECT_ROOT, path), content, "utf-8");
}

function listFiles(dir) {
  const fullPath = join(PROJECT_ROOT, dir);
  if (!existsSync(fullPath)) return [];
  return readdirSync(fullPath, { recursive: true }).filter(f => f.endsWith(".gd") || f.endsWith(".tscn"));
}

export function registerChimeraTools(server) {

  server.tool(
    "chimera_get_locations",
    "List all game locations with their display names and search points",
    {},
    async () => {
      const content = readFile("autoload/location_manager.gd");
      const locationMatch = content.match(/LOCATIONS\s*(?::=|=)\s*\{([\s\S]*?)\n\s*\}/);
      if (!locationMatch) return { content: [{ type: "text", text: "Could not parse LOCATIONS" }] };

      const locations = {};
      const regex = /"(\w+)"\s*:\s*\{\s*"name"\s*:\s*"([^"]*)"\s*,\s*"scene"\s*:\s*"([^"]*)"\s*,\s*"travel_hours"\s*:\s*([0-9.]+)\s*\}/g;
      let m;
      while ((m = regex.exec(locationMatch[1])) !== null) {
        locations[m[1]] = {
          display_name: m[2],
          scene: m[3],
          travel_hours: Number(m[4])
        };
      }

      return { content: [{ type: "text", text: JSON.stringify(locations, null, 2) }] };
    }
  );

  server.tool(
    "chimera_add_search_point",
    "Add a new search point to search_data.gd",
    {
      location_id: z.string().describe("Location ID (e.g. 'library')"),
      point_id: z.string().describe("Search point ID"),
      description: z.string().describe("Player-facing description"),
      search_time: z.number().default(4).describe("Search time in seconds"),
      difficulty: z.number().default(0.3).describe("Difficulty 0.0-1.0"),
      clues: z.array(z.string()).default([]).describe("Clue IDs found here")
    },
    async (params) => {
      const content = readFile("scripts/interrogation/search_data.gd");
      
      const newEntry = `    "${params.point_id}": {
        "location": "${params.location_id}",
        "description": "${params.description}",
        "search_time": ${params.search_time},
        "difficulty": ${params.difficulty},
        "clues": ${JSON.stringify(params.clues)},
        "suspicion": 0.0,
        "items": [],
        "npcs": []
    },`;
      
      const insertPoint = content.lastIndexOf("    },");
      if (insertPoint === -1) return { content: [{ type: "text", text: "Could not find insertion point" }] };
      
      const insertAt = insertPoint + "    },".length;
      const newContent = content.slice(0, insertAt) + "\n" + newEntry + content.slice(insertAt);
      
      writeFile("scripts/interrogation/search_data.gd", newContent);
      
      return { content: [{ type: "text", text: `Added search point '${params.point_id}' to ${params.location_id}` }] };
    }
  );

  server.tool(
    "chimera_get_search_points",
    "List all search points, optionally filtered by location",
    {
      location_id: z.string().optional().describe("Filter by location ID")
    },
    async (params) => {
      const content = readFile("scripts/interrogation/search_data.gd");

      const regex = /"(\w+)"\s*:\s*\{\s*"room"\s*:\s*"([^"]+)"\s*,\s*"label"\s*:\s*"([^"]*)"/g;
      const points = [];
      let m;
      while ((m = regex.exec(content)) !== null) {
        if (!params.location_id || m[2] === params.location_id) {
          points.push({ id: m[1], room: m[2], location: m[2], label: m[3] });
        }
      }

      return { content: [{ type: "text", text: JSON.stringify(points, null, 2) }] };
    }
  );

  server.tool(
    "chimera_get_npcs",
    "List all NPCs with their roles, locations, and personality",
    {},
    async () => {
      const content = readFile("resources/npc_profiles/npc_profile_factory.gd");
      const npcData = content.match(/NPC_DATA\s*(?::=|=)\s*\[([\s\S]*?)\n\s*\]/);
      if (!npcData) return { content: [{ type: "text", text: "Could not parse NPC_DATA" }] };

      const npcRegex = /"id"\s*:\s*"([^"]+)"[\s\S]*?"name"\s*:\s*"([^"]*)"[\s\S]*?"personality"\s*:\s*"([^"]*)"[\s\S]*?"bedroom"\s*:\s*"([^"]*)"/g;
      const npcs = [];
      let m;
      while ((m = npcRegex.exec(npcData[1])) !== null) {
        npcs.push({
          id: m[1],
          name: m[2],
          role: "",
          personality: m[3],
          bedroom: m[4],
          location: m[4]
        });
      }

      return { content: [{ type: "text", text: JSON.stringify(npcs, null, 2) }] };
    }
  );

  server.tool(
    "chimera_get_relationships",
    "Get current NPC relationships (trust/suspicion/cooperation)",
    {
      npc_id: z.string().optional().describe("NPC ID to query")
    },
    async (params) => {
      const content = readFile("autoload/npc_relationships.gd");
      return { content: [{ type: "text", text: content.slice(0, 3000) }] };
    }
  );

  server.tool(
    "chimera_get_clues",
    "List all clues and evidence",
    {},
    async () => {
      const content = readFile("scripts/case/case_data.gd");
      return { content: [{ type: "text", text: content.slice(0, 3000) }] };
    }
  );

  server.tool(
    "chimera_get_endings",
    "List all endings with their conditions and content",
    {},
    async () => {
      const content = readFile("scripts/case/ending_content.gd");
      return { content: [{ type: "text", text: content.slice(0, 4000) }] };
    }
  );

  server.tool(
    "chimera_get_gossip",
    "List all gossip conversations",
    {},
    async () => {
      const content = readFile("scripts/interrogation/gossip_data.gd");
      return { content: [{ type: "text", text: content.slice(0, 3000) }] };
    }
  );

  server.tool(
    "chimera_get_suspicion_moments",
    "List all suspicion-triggering moments",
    {},
    async () => {
      const content = readFile("scripts/interrogation/suspicion_data.gd");
      return { content: [{ type: "text", text: content.slice(0, 3000) }] };
    }
  );

  server.tool(
    "chimera_project_info",
    "Get project overview — autoloads, scenes, test status",
    {},
    async () => {
      const project = readFile("project.godot");
      const autoloads = [];
      const autoMatch = project.match(/\[autoload\]([\s\S]*?)(?=\n\[)/);
      if (autoMatch) {
        const lines = autoMatch[1].trim().split("\n");
        for (const line of lines) {
          const m = line.match(/^(\w+)\s*=\s*"?\*?res:\/\/(.+?)"?\s*$/);
          if (m) autoloads.push({ name: m[1], path: m[2] });
        }
      }
      
      const testFiles = listFiles("tests").filter(f => f.startsWith("test_"));
      
      return {
        content: [{
          type: "text",
          text: JSON.stringify({
            autoloads: autoloads.length,
            autoload_list: autoloads,
            test_files: testFiles,
            project_root: PROJECT_ROOT
          }, null, 2)
        }]
      };
    }
  );

  server.tool(
    "chimera_get_sfx_data",
    "Get procedural SFX configurations",
    {},
    async () => {
      const content = readFile("scripts/audio/sfx_data.gd");
      return { content: [{ type: "text", text: content.slice(0, 3000) }] };
    }
  );

  server.tool(
    "chimera_add_sfx",
    "Add a new procedural SFX configuration",
    {
      name: z.string().describe("SFX name"),
      category: z.string().describe("Category (UI, clue, travel, dialogue, etc.)"),
      waveform: z.string().default("sine").describe("Waveform type"),
      frequency: z.number().default(440).describe("Base frequency in Hz"),
      duration: z.number().default(0.3).describe("Duration in seconds")
    },
    async (params) => {
      const content = readFile("scripts/audio/sfx_data.gd");
      
      const newEntry = `    "${params.name}": {
        "category": "${params.category}",
        "waveform": "${params.waveform}",
        "base_freq": ${params.frequency},
        "duration": ${params.duration}
    },`;
      
      const insertPoint = content.lastIndexOf("    },");
      if (insertPoint === -1) return { content: [{ type: "text", text: "Could not find insertion point" }] };
      
      const insertAt = insertPoint + "    },".length;
      const newContent = content.slice(0, insertAt) + "\n" + newEntry + content.slice(insertAt);
      
      writeFile("scripts/audio/sfx_data.gd", newContent);
      
      return { content: [{ type: "text", text: `Added SFX '${params.name}' to category ${params.category}` }] };
    }
  );

  server.tool(
    "chimera_read_file",
    "Read a file from the project",
    {
      path: z.string().describe("Path relative to godot/")
    },
    async (params) => {
      try {
        const content = readFile(params.path);
        return { content: [{ type: "text", text: content }] };
      } catch (e) {
        return { content: [{ type: "text", text: `Error: ${e.message}` }] };
      }
    }
  );

  server.tool(
    "chimera_write_file",
    "Write a file to the project",
    {
      path: z.string().describe("Path relative to godot/"),
      content: z.string().describe("File content")
    },
    async (params) => {
      try {
        writeFile(params.path, params.content);
        return { content: [{ type: "text", text: `Wrote ${params.path}` }] };
      } catch (e) {
        return { content: [{ type: "text", text: `Error: ${e.message}` }] };
      }
    }
  );

  server.tool(
    "chimera_list_files",
    "List files in a project directory",
    {
      directory: z.string().describe("Directory relative to godot/")
    },
    async (params) => {
      const files = listFiles(params.directory);
      return { content: [{ type: "text", text: JSON.stringify(files, null, 2) }] };
    }
  );
}
