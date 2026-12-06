/**
 * Tests for format.js helper functions.
 */

import { test, summary, assert } from "./runner.js";
import { formatResponse, formatError, formatStandingChange, CATEGORY_EMOJI } from "../tools/format.js";

console.log("  format.js Helpers\n");

// Test 1: formatResponse produces correct structure
test("formatResponse produces MCP content format", () => {
  const result = formatResponse("state", "Game State", { location: "dorm" });
  assert.ok(result.content, "Should have content array");
  assert.ok(result.content[0].type === "text", "Content type should be text");
  assert.ok(result.content[0].text.includes("Game State"), "Should include title");
  assert.ok(result.content[0].text.includes("dorm"), "Should include data");
  assert.ok(result.content[0].annotations, "Should have annotations");
  assert.ok(result.content[0].annotations.audience, "Should have audience annotation");
  assert.ok(result.content[0].annotations.priority, "Should have priority annotation");
});

// Test 2: formatResponse includes emoji
test("formatResponse includes category emoji", () => {
  const result = formatResponse("state", "Game State", {});
  assert.ok(result.content[0].text.includes("📊"), "State should use 📊 emoji");
});

// Test 3: formatResponse with different categories
test("formatResponse uses correct emoji per category", () => {
  const categories = {
    state: "📊", travel: "🚶", dialogue: "💬", interrogation: "🔍",
    search: "🔎", npc: "👤", clue: "🧩", evidence: "📋",
    accusation: "⚖️", relationship: "❤️", time: "⏰", event: "📅",
    rapport: "🤝", screenshot: "📸"
  };
  for (const [cat, emoji] of Object.entries(categories)) {
    const result = formatResponse(cat, "Test", {});
    assert.ok(result.content[0].text.includes(emoji),
      `${cat} should use ${emoji}`);
  }
});

// Test 4: formatError sets isError flag
test("formatError sets isError: true", () => {
  const result = formatError("Something went wrong", "Test");
  assert.ok(result.isError === true, "Should set isError flag");
  assert.ok(result.content[0].text.includes("Something went wrong"), "Should include error message");
  assert.ok(result.content[0].text.includes("❌"), "Should include error emoji");
});

// Test 5: formatError with context
test("formatError includes context prefix", () => {
  const result = formatError("failed", "Interrogation");
  assert.ok(result.content[0].text.includes("Interrogation"), "Should include context");
  assert.ok(result.content[0].text.includes("failed"), "Should include error");
});

// Test 6: formatError without context
test("formatError works without context", () => {
  const result = formatError("no context");
  assert.ok(result.content[0].text.includes("no context"), "Should include error");
  assert.ok(!result.content[0].text.includes("undefined"), "Should not have undefined");
});

// Test 7: CATEGORY_EMOJI has all categories
test("CATEGORY_EMOJI has all expected categories", () => {
  const expectedCategories = [
    "state", "travel", "dialogue", "interrogation", "search",
    "npc", "clue", "evidence", "accusation", "relationship",
    "time", "event", "rapport", "screenshot", "error", "success", "warning"
  ];
  for (const cat of expectedCategories) {
    assert.ok(CATEGORY_EMOJI[cat], `Should have emoji for category: ${cat}`);
    assert.ok(typeof CATEGORY_EMOJI[cat] === "string", `${cat} emoji should be string`);
  }
});

// Test 8: formatStandingChange formats positive
test("formatStandingChange formats positive trust changes", () => {
  const result = formatStandingChange("riley", 0.15);
  assert.ok(result.includes("+"), "Should include + sign");
  assert.ok(result.includes("trust"), "Should include trust");
  assert.ok(result.includes("riley"), "Should include NPC name");
});

// Test 9: formatStandingChange formats negative
test("formatStandingChange formats negative trust changes", () => {
  const result = formatStandingChange("jordan", -0.1);
  assert.ok(result.includes("-"), "Should include - sign");
  assert.ok(result.includes("trust"), "Should include trust");
});

// Test 10: formatStandingChange formats zero
test("formatStandingChange formats zero as no change", () => {
  const result = formatStandingChange("sam", 0);
  assert.ok(result.includes("no change"), "Zero should say no change");
});

// Test 11: formatStandingChange uses correct emoji
test("formatStandingChange uses correct emoji", () => {
  const positive = formatStandingChange("riley", 0.1);
  assert.ok(positive.includes("✅"), "Positive should use ✅ emoji");

  const negative = formatStandingChange("jordan", -0.1);
  assert.ok(negative.includes("⚠️"), "Negative should use ⚠️ emoji");

  const neutral = formatStandingChange("sam", 0);
  // Neutral doesn't use an emoji, just returns "sam: no change"
  assert.ok(neutral.includes("no change"), "Neutral should say no change");
  assert.ok(!neutral.includes("✅"), "Neutral should not have success emoji");
  assert.ok(!neutral.includes("⚠️"), "Neutral should not have warning emoji");
});

// Test 12: formatResponse handles complex data
test("formatResponse handles nested objects", () => {
  const data = { npcs: { riley: { trust: 0.5 }, jordan: { trust: -0.3 } } };
  const result = formatResponse("npc", "NPCs", data);
  assert.ok(result.content[0].text.includes("riley"), "Should include nested data");
  assert.ok(result.content[0].text.includes("0.5"), "Should include nested values");
});

// Test 13: formatResponse handles arrays
test("formatResponse handles arrays", () => {
  const data = { clues: ["clue_1", "clue_2", "clue_3"] };
  const result = formatResponse("clue", "Clues", data);
  assert.ok(result.content[0].text.includes("clue_1"), "Should include array items");
});

// Test 14: formatError has annotations
test("formatError has annotations", () => {
  const result = formatError("test error");
  assert.ok(result.content[0].annotations, "Should have annotations");
  assert.ok(result.content[0].annotations.audience, "Should have audience");
});

// Test 15: All CATEGORY_EMOJI values are single characters or emoji
test("CATEGORY_EMOJI values are non-empty strings", () => {
  for (const [cat, emoji] of Object.entries(CATEGORY_EMOJI)) {
    assert.ok(emoji.length > 0, `${cat} emoji should not be empty`);
  }
});
