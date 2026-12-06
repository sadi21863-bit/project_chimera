extends RefCounted

## Mode-aware routing for the free-text interrogation path.
##
## The interrogation panel emits `free_text_submitted` and the scene used to answer it by
## calling AIClient's PRIVATE `_local_decide()` directly. That path always talks to the LOCAL
## provider, so a SERVER-backed game answered free-text questions locally (or not at all) while
## the HUD reported SERVER. The same call site rendered `action.reason` as dialogue, which is
## where the literal "schedule fallback" came from.
##
## This router is the single seam:
##   * decisions go through the PUBLIC, mode-aware `AIClient.request_decision()`
##     (SERVER -> LOCAL -> RULE_BASED),
##   * only `action.text` is ever rendered - `reason` is an internal marker,
##   * every other outcome (offline, server down, model unavailable, marker text) falls back to
##     an authored per-persona deflection, so the offline path needs no server and no model.

## Shown while a decision is in flight (SERVER/LOCAL answer asynchronously).
const PENDING_LINE := "..."

## Authored fallback for a suspect with no persona-specific line.
const DEFAULT_DEFLECTION := "Ask me something specific, detective."

## Internal markers (fallback reasons, provider tags) that must never be spoken as dialogue.
const INTERNAL_MARKERS := [
	"schedule fallback",
	"social fallback",
	"rule_based",
	"invalid speak target",
	"invalid room rejected",
	"already in target room",
	"missing interact target",
]


## Context handed to the mode-aware entry point. `npc_id` is required by the server's
## NpcContext schema (the server answers 422 without it, which would silently degrade a
## SERVER-backed game back to the rule fallback).
static func build_context(suspect_id: String, text: String) -> Dictionary:
	var suspect_data: Dictionary = InterrogationData.SUSPECTS.get(suspect_id, {})
	return {
		"npc_id": suspect_id,
		"name": _display_name(suspect_id),
		"personality": str(suspect_data.get("persona", "")),
		"schedule_goal": "answer the detective",
		"current_room": "hallway",
		"nearby_npcs": [],
		"recent_events": [text],
		"secrets": [],
	}


## Ask the AI client for a line and hand the resolved text to `callback`.
## `ai_client` only has to expose `request_decision(npc_id, context, callback)` - the same
## public contract AIClient exposes - so tests can inject a fake without a server.
static func request_line(ai_client: Node, suspect_id: String, text: String, callback: Callable) -> void:
	if ai_client == null or not ai_client.has_method("request_decision"):
		callback.call(deflection_for(suspect_id))
		return
	ai_client.request_decision(suspect_id, build_context(suspect_id, text), func(resp: Variant) -> void:
		callback.call(resolve_line(resp, suspect_id))
	)


## Resolve the spoken line from a decision envelope.
## `reason` is never rendered, and any text that still carries an internal marker is replaced
## by the authored deflection - internal markers can never reach the player as dialogue.
static func resolve_line(resp: Variant, suspect_id: String) -> String:
	if not resp is Dictionary:
		return deflection_for(suspect_id)
	var envelope: Dictionary = resp
	var source := str(envelope.get("source", "")).to_lower()
	if source == "rule_based":
		return deflection_for(suspect_id)
	var raw_action: Variant = envelope.get("action", null)
	if not raw_action is Dictionary:
		return deflection_for(suspect_id)
	var action: Dictionary = raw_action
	var line := str(action.get("text", "")).strip_edges()
	if line.is_empty() or is_internal_marker(line):
		return deflection_for(suspect_id)
	return line


## The authored per-persona deflection (offline / no answer / marker text).
static func deflection_for(suspect_id: String) -> String:
	var suspect_data: Dictionary = InterrogationData.SUSPECTS.get(suspect_id, {})
	var line := str(suspect_data.get("unknown_answer", "")).strip_edges()
	if line.is_empty():
		line = DEFAULT_DEFLECTION
	return line


## True when the text carries an internal marker and must not be spoken.
static func is_internal_marker(text: String) -> bool:
	var lower := text.to_lower()
	for marker in INTERNAL_MARKERS:
		if lower.contains(marker):
			return true
	return false


static func _display_name(suspect_id: String) -> String:
	var suspect_data: Dictionary = CaseData.SUSPECTS.get(suspect_id, {})
	var name := str(suspect_data.get("name", ""))
	if name.is_empty():
		name = suspect_id
	return name
