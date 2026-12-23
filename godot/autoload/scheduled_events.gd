extends Node

## Scheduled events that create time pressure.
## Events trigger at specific times/days, forcing the player to prioritize.

signal event_triggered(event_id: String)
signal deadline_warning(remaining_hours: float)
signal deadline_expired()

const EVENTS := {
	"alexis_meeting": {
		"name": "Alexis leaves for conference",
		"day": 3, "hour": 14,
		"description": "Alexis departs for a 3-day conference. Limited access.",
		"effect": "lock_npc", "target": "dean",
		"warning_hours": 2.0,
	},
	"jordan_rehearsal": {
		"name": "Jordan's dress rehearsal",
		"day": 2, "hour": 18,
		"description": "Jordan performs in the main hall. Can't be interrupted.",
		"effect": "lock_npc", "target": "jordan",
		"warning_hours": 1.0,
	},
	"alex_shift": {
		"name": "Alex's double shift",
		"day": 1, "hour": 22,
		"description": "Alex covers for another RA. Limited availability.",
		"effect": "reduce_npc_access", "target": "alex", "duration": 6,
		"warning_hours": 2.0,
	},
	"campus_meeting": {
		"name": "Faculty meeting",
		"day": 2, "hour": 10,
		"description": "All faculty gathered. Dean unavailable.",
		"effect": "lock_location", "target": "university",
		"warning_hours": 1.0,
	},
	"custodial_rounds": {
		"name": "Custodial deep clean",
		"day": 4, "hour": 8,
		"description": "Crews sweep all rooms. Any contraband will be found.",
		"effect": "sweep_evidence", "target": "all",
		"warning_hours": 3.0,
	},
	"medical_check": {
		"name": "Riley's clinical rotation",
		"day": 3, "hour": 8,
		"description": "Riley at hospital. Can only meet briefly.",
		"effect": "reduce_npc_access", "target": "riley", "duration": 8,
		"warning_hours": 1.0,
	},
	"practice_end": {
		"name": "Morgan's practice ends",
		"day": 5, "hour": 16,
		"description": "Morgan becomes more available after practice.",
		"effect": "unlock_npc", "target": "morgan",
		"warning_hours": 0.0,
	},
	"tabloid_deadline": {
		"name": "Tabloid story goes live",
		"day": 7, "hour": 12,
		"description": "If not resolved, story publishes. Standing hit.",
		"effect": "ending_trigger", "target": "ending_tabloid",
		"warning_hours": 6.0,
	},
	"family_arrival": {
		"name": "Crestwood family arrives",
		"day": 5, "hour": 10,
		"description": "Family demands answers. Pressure intensifies.",
		"effect": "standing_pressure", "amount": -0.15,
		"warning_hours": 4.0,
	},
	"final_deadline": {
		"name": "Case deadline",
		"day": 14, "hour": 18,
		"description": "Final deadline. Accuse or walk away.",
		"effect": "ending_trigger", "target": "ending_walk_away",
		"warning_hours": 24.0,
	},
}

var _triggered_events: Dictionary = {}
var _locked_npcs: Dictionary = {}
var _locked_locations: Dictionary = {}
var _reduced_access: Dictionary = {}
## event_id -> last game-hour bucket a deadline warning was emitted for. Without this
## the warning fired on every minute tick and the HUD shook the screen each time.
var _warned_hour: Dictionary = {}


func _ready() -> void:
	var scheduler := get_node_or_null("/root/Scheduler")
	if scheduler:
		scheduler.time_changed.connect(_on_time_changed)


func _on_time_changed(hour: float, _minute: int, day: int) -> void:
	for event_id in EVENTS:
		if _triggered_events.has(event_id):
			continue
		var event: Dictionary = EVENTS[event_id]
		var event_day: int = int(event.get("day", 0))
		var event_hour: int = int(event.get("hour", 0))
		var warning_hours: float = float(event.get("warning_hours", 0.0))
		var current_minutes := day * 24 * 60 + hour * 60
		var event_minutes := event_day * 24 * 60 + event_hour * 60
		var diff_minutes := event_minutes - current_minutes
		if diff_minutes <= 0:
			_trigger_event(event_id)
		elif diff_minutes <= int(warning_hours * 60):
			# Emit once per game-hour per event: this used to fire on every minute tick
			# and hud_clock calls Effects.shake_dramatic() on each warning.
			var hour_bucket := int(current_minutes / 60.0)
			if int(_warned_hour.get(event_id, -1)) != hour_bucket:
				_warned_hour[event_id] = hour_bucket
				deadline_warning.emit(diff_minutes / 60.0)


func _trigger_event(event_id: String) -> void:
	if _triggered_events.has(event_id):
		return
	_triggered_events[event_id] = true
	var event: Dictionary = EVENTS[event_id]
	var effect: String = str(event.get("effect", ""))
	var target: String = str(event.get("target", ""))
	match effect:
		"lock_npc":
			_locked_npcs[target] = true
		"reduce_npc_access":
			var duration: int = int(event.get("duration", 4))
			_reduced_access[target] = duration
		"lock_location":
			_locked_locations[target] = true
		"sweep_evidence":
			_sweep_evidence()
		"unlock_npc":
			_locked_npcs.erase(target)
		"ending_trigger":
			var game_flow := get_node_or_null("/root/GameFlow")
			if game_flow:
				game_flow.trigger_ending(target)
		"standing_pressure":
			var amount: float = float(event.get("amount", 0.0))
			var standing := get_node_or_null("/root/Standing")
			if standing:
				for npc_id in CaseData.SUSPECTS:
					standing.adjust(npc_id, amount)
	event_triggered.emit(event_id)
	_log("Event triggered: %s" % event.get("name", event_id))


func is_npc_locked(npc_id: String) -> bool:
	return _locked_npcs.has(npc_id)


func is_npc_reduced(npc_id: String) -> bool:
	return _reduced_access.has(npc_id)


func is_location_locked(location_id: String) -> bool:
	return _locked_locations.has(location_id)


func get_upcoming_events(day: int, hour: int, lookahead_hours: int = 48) -> Array:
	var upcoming: Array = []
	var current_minutes := day * 24 * 60 + hour * 60
	for event_id in EVENTS:
		if _triggered_events.has(event_id):
			continue
		var event: Dictionary = EVENTS[event_id]
		var event_minutes := int(event.get("day", 0)) * 24 * 60 + int(event.get("hour", 0)) * 60
		var diff := event_minutes - current_minutes
		if diff > 0 and diff <= lookahead_hours * 60:
			upcoming.append({"id": event_id, "name": event.get("name", ""), "hours_left": diff / 60.0})
	upcoming.sort_custom(func(a, b): return a.hours_left < b.hours_left)
	return upcoming


func _sweep_evidence() -> void:
	var room_nodes := ["bedroom_1", "bedroom_2", "bedroom_3", "bedroom_4", "bedroom_5", "bedroom_6", "daniel_room"]
	var investigation := get_node_or_null("/root/Investigation")
	if investigation == null:
		return
	for room_id in room_nodes:
		for clue_id in CaseData.CLUES:
			if investigation.is_discovered(clue_id):
				pass


func reset() -> void:
	_triggered_events.clear()
	_locked_npcs.clear()
	_locked_locations.clear()
	_reduced_access.clear()
	_warned_hour.clear()


func get_save_data() -> Dictionary:
	return {
		"triggered": _triggered_events.duplicate(),
		"locked_npcs": _locked_npcs.duplicate(),
		"locked_locations": _locked_locations.duplicate(),
		"reduced_access": _reduced_access.duplicate(),
		"warned_hour": _warned_hour.duplicate(),
	}


func load_save_data(data: Dictionary) -> void:
	_triggered_events = _dict_or_empty(data.get("triggered", {}))
	_locked_npcs = _dict_or_empty(data.get("locked_npcs", {}))
	_locked_locations = _dict_or_empty(data.get("locked_locations", {}))
	_reduced_access = _dict_or_empty(data.get("reduced_access", {}))
	_warned_hour = _dict_or_empty(data.get("warned_hour", {}))


func _dict_or_empty(raw: Variant) -> Dictionary:
	return raw.duplicate(true) if raw is Dictionary else {}


func _log(text: String) -> void:
	var loop := Engine.get_main_loop()
	if loop is SceneTree:
		var node := (loop as SceneTree).root.get_node_or_null("EventLog")
		if node != null:
			node.call("log_action", text, "schedule")
