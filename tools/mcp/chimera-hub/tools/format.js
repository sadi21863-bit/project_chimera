/**
 * Formatting helpers for MCP tool responses with visual indicators.
 */

export const CATEGORY_EMOJI = {
  state: "📊",
  travel: "🚶",
  dialogue: "💬",
  interrogation: "🔍",
  search: "🔎",
  npc: "👤",
  clue: "🧩",
  evidence: "📋",
  accusation: "⚖️",
  relationship: "❤️",
  time: "⏰",
  event: "📅",
  rapport: "🤝",
  screenshot: "📸",
  error: "❌",
  success: "✅",
  warning: "⚠️",
};

export function formatResponse(category, title, data) {
  const emoji = CATEGORY_EMOJI[category] || "📋";
  const jsonStr = JSON.stringify(data, null, 2);
  return {
    content: [{
      type: "text",
      text: `${emoji} **${title}**\n\n${jsonStr}`,
      annotations: {
        audience: ["user", "assistant"],
        priority: 0.8,
      }
    }],
  };
}

export function formatError(error, context) {
  const prefix = context ? `${context}: ` : "";
  return {
    content: [{
      type: "text",
      text: `${CATEGORY_EMOJI.error} **${prefix}${error}**`,
      annotations: {
        audience: ["user"],
        priority: 1.0,
      }
    }],
    isError: true,
  };
}

export function formatStandingChange(npcId, delta) {
  if (delta > 0) return `${CATEGORY_EMOJI.success} ${npcId}: +${delta.toFixed(2)} trust`;
  if (delta < 0) return `${CATEGORY_EMOJI.warning} ${npcId}: ${delta.toFixed(2)} trust`;
  return `${npcId}: no change`;
}
