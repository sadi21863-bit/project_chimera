/**
 * Simple test runner for MCP tools.
 * No external dependencies — uses Node's built-in assert.
 */

import assert from "assert";

let passed = 0;
let failed = 0;
const failures = [];

export function test(name, fn) {
  try {
    fn();
    passed++;
    console.log(`  ✓ ${name}`);
  } catch (e) {
    failed++;
    failures.push({ name, error: e });
    console.log(`  ✗ ${name}`);
    console.log(`    ${e.message}`);
  }
}

export function summary() {
  console.log(`\n${passed + failed} tests: ${passed} passed, ${failed} failed`);
  if (failures.length > 0) {
    console.log("\nFailures:");
    for (const f of failures) {
      console.log(`  ${f.name}: ${f.error.message}`);
    }
    process.exit(1);
  }
}

export function getTool(server, name) {
  if (server._registeredTools) {
    return server._registeredTools[name];
  }
  return null;
}

export { assert };
