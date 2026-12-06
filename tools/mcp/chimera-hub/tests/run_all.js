#!/usr/bin/env node

/**
 * Run all MCP tool tests.
 * - Static tools (chimera.js): tested via direct import
 * - Runtime tools (runtime.js): tested via MCP protocol (requires running Godot)
 * - Format helpers (format.js): tested via direct import
 * 
 * Usage: npx tsx tests/run_all.js
 * For full stack test: npx tsx tests/run_all.js --integration
 */

import { test, summary, assert } from "./runner.js";

const isIntegration = process.argv.includes("--integration");

console.log("\n=== MCP Tool Tests ===\n");

// Test format.js helpers (pure JS, no dependencies)
console.log("--- format.js Helpers ---\n");
await import("./test_format_helpers.test.js");

// Test chimera.js static tools (pure JS, reads files)
console.log("\n--- chimera.js Static Tools ---\n");
await import("./test_chimera_static.test.js");

// Integration tests (requires running Godot + MCP server)
if (isIntegration) {
  console.log("\n--- Integration Tests (MCP Protocol) ---\n");
  await import("./test_integration.test.js");
} else {
  console.log("\n--- Skipping integration tests (run with --integration) ---");
}

summary();
