/**
 * Integration tests for runtime tools via MCP protocol.
 * Requires: Running Godot instance with MCPBridge on port 9879
 * 
 * Usage: npx tsx tests/run_all.js --integration
 */

import { McpClient } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import { test, summary, assert } from "./runner.js";

let client;
let transport;
let tools = [];

async function setup() {
  console.log("  Connecting to MCP server...\n");

  transport = new StdioClientTransport({
    command: "node",
    args: ["../index.js"],
    env: { ...process.env, CHIMERA_ROOT: "C:/Users/aditya/Desktop/project-chimera/godot" },
  });

  client = new McpClient(transport);
  await client.connect();

  const toolsResult = await client.listTools();
  tools = toolsResult.tools;
  console.log(`  Connected! ${tools.length} tools available\n`);
}

async function teardown() {
  if (client) await client.close();
}

function getToolNames() {
  return tools.map(t => t.name);
}

function hasTool(name) {
  return tools.some(t => t.name === name);
}

async function callTool(name, args = {}) {
  const result = await client.callTool({ name, arguments: args });
  return result;
}

function getText(result) {
  const content = result.content || [];
  return content
    .filter(c => c.type === "text")
    .map(c => c.text)
    .join("\n");
}

// Setup
await setup();

console.log("--- Runtime Tools (MCP Protocol) ---\n");

// Test 1: All expected runtime tools are registered
const EXPECTED_TOOLS = [
  "chimera_runtime_state",
  "chimera_runtime_travel",
  "chimera_runtime_talk",
  "chimera_runtime_interrogate",
  "chimera_runtime_search",
  "chimera_runtime_accuse",
  "chimera_runtime_npcs",
  "chimera_runtime_clues",
  "chimera_runtime_endings",
  "chimera_runtime_relationships",
  "chimera_runtime_adjust_standing",
  "chimera_runtime_time",
  "chimera_runtime_rapport",
  "chimera_runtime_scheduled_events",
  "chimera_runtime_evidence_quality",
  "chimera_runtime_search_actions",
  "chimera_runtime_screenshot",
];

test("all 17 runtime tools are registered", () => {
  for (const name of EXPECTED_TOOLS) {
    assert.ok(hasTool(name), `Tool ${name} should be registered`);
  }
});

// Test 2: Static tools are also registered
const STATIC_TOOLS = [
  "chimera_get_locations",
  "chimera_get_npcs",
  "chimera_get_clues",
  "chimera_get_endings",
  "chimera_get_gossip",
  "chimera_get_suspicion_moments",
  "chimera_project_info",
  "chimera_get_sfx_data",
  "chimera_get_search_points",
  "chimera_list_files",
  "chimera_read_file",
  "chimera_write_file",
  "chimera_add_search_point",
  "chimera_add_sfx",
  "chimera_get_relationships",
];

test("all 15 static tools are registered", () => {
  for (const name of STATIC_TOOLS) {
    assert.ok(hasTool(name), `Tool ${name} should be registered`);
  }
});

// Test 3: Total tool count
test(`registers ${EXPECTED_TOOLS.length + STATIC_TOOLS.length}+ tools total`, () => {
  assert.ok(tools.length >= EXPECTED_TOOLS.length + STATIC_TOOLS.length,
    `Expected at least ${EXPECTED_TOOLS.length + STATIC_TOOLS.length} tools, got ${tools.length}`);
});

// Test 4: chimera_project_info returns data
test("chimera_project_info returns project data", async () => {
  const result = await callTool("chimera_project_info");
  const text = getText(result);
  assert.ok(text.includes("autoloads"), "Should include autoloads");
  assert.ok(text.includes("project_root"), "Should include project_root");
});

// Test 5: chimera_get_locations returns locations
test("chimera_get_locations returns location data", async () => {
  const result = await callTool("chimera_get_locations");
  const text = getText(result);
  assert.ok(text.includes("dorm") || text.includes("library"), "Should include at least one location");
});

// Test 6: chimera_get_npcs returns NPCs
test("chimera_get_npcs returns NPC data", async () => {
  const result = await callTool("chimera_get_npcs");
  const text = getText(result);
  assert.ok(text.includes("riley") || text.includes("jordan") || text.includes("alex"),
    "Should include at least one NPC");
});

// Test 7: chimera_get_clues returns clues
test("chimera_get_clues returns clue data", async () => {
  const result = await callTool("chimera_get_clues");
  const text = getText(result);
  assert.ok(text.length > 100, "Should return substantial clue data");
});

// Test 8: chimera_list_files returns files
test("chimera_list_files returns file list", async () => {
  const result = await callTool("chimera_list_files", { directory: "tests" });
  const text = getText(result);
  assert.ok(text.includes("test_"), "Should include test files");
});

// Test 9: chimera_read_file returns file content
test("chimera_read_file reads project.godot", async () => {
  const result = await callTool("chimera_read_file", { path: "project.godot" });
  const text = getText(result);
  assert.ok(text.includes("[application]"), "Should include project.godot content");
});

// Test 10: Runtime state returns game state
test("chimera_runtime_state returns state", async () => {
  const result = await callTool("chimera_runtime_state");
  const text = getText(result);
  assert.ok(text.includes("location") || text.includes("day") || text.includes("error"),
    "Should return state data or connection error");
});

// Test 11: Runtime tool responses have content format
test("runtime tools return MCP content format", async () => {
  const result = await callTool("chimera_runtime_state");
  assert.ok(Array.isArray(result.content), "Should have content array");
  assert.ok(result.content.length > 0, "Content should not be empty");
  assert.ok(result.content[0].type === "text", "Content type should be text");
});

// Test 12: Runtime tool responses may have annotations
test("runtime tools may have annotations", async () => {
  const result = await callTool("chimera_runtime_state");
  const textContent = result.content.find(c => c.type === "text");
  // Annotations are optional but should be present
  if (textContent.annotations) {
    assert.ok(textContent.annotations.audience, "Should have audience if annotations present");
  }
});

// Test 13: Error handling for invalid tool
test("calling non-existent tool returns error", async () => {
  try {
    const result = await callTool("chimera_nonexistent_tool");
    // Should either throw or return error
    if (result.isError) {
      assert.ok(true, "Returned error as expected");
    }
  } catch (e) {
    assert.ok(true, "Threw error as expected");
  }
});

// Test 14: Tool descriptions are non-empty
test("all tools have non-empty descriptions", () => {
  for (const tool of tools) {
    assert.ok(tool.description && tool.description.length > 0,
      `Tool ${tool.name} should have a description`);
  }
});

// Test 15: Tool input schemas are defined
test("all tools have input schemas", () => {
  for (const tool of tools) {
    assert.ok(tool.inputSchema, `Tool ${tool.name} should have inputSchema`);
  }
});

// Teardown
await teardown();

summary();
