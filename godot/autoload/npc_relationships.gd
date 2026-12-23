extends Node
## Tracks relationship levels with NPCs: trust, suspicion, cooperation.
## Each NPC has values from 0.0 to 1.0 that affect their behavior and dialogue.

var relationships := {}  # { npc_id: { trust: float, suspicion: float, cooperation: float } }

const BASE_TRUST := 0.5
const BASE_SUSPICION := 0.3
const BASE_COOPERATION := 0.5

const NPC_IDS := ["alex", "jordan", "sam", "riley", "morgan", "casey", "dean"]

const SAVE_PATH := "user://npc_relationships.json"

func _ready() -> void:
	_load()
	for npc_id in NPC_IDS:
		if npc_id not in relationships:
			relationships[npc_id] = {
				"trust": BASE_TRUST,
				"suspicion": BASE_SUSPICION,
				"cooperation": BASE_COOPERATION,
			}

func get_trust(npc_id: String) -> float:
	if npc_id in relationships:
		return relationships[npc_id].trust
	return BASE_TRUST

func get_suspicion(npc_id: String) -> float:
	if npc_id in relationships:
		return relationships[npc_id].suspicion
	return BASE_SUSPICION

func get_cooperation(npc_id: String) -> float:
	if npc_id in relationships:
		return relationships[npc_id].cooperation
	return BASE_COOPERATION

func modify_trust(npc_id: String, amount: float) -> void:
	if npc_id not in relationships:
		return
	relationships[npc_id].trust = clampf(relationships[npc_id].trust + amount, 0.0, 1.0)
	_save()

func modify_suspicion(npc_id: String, amount: float) -> void:
	if npc_id not in relationships:
		return
	relationships[npc_id].suspicion = clampf(relationships[npc_id].suspicion + amount, 0.0, 1.0)
	_save()

func modify_cooperation(npc_id: String, amount: float) -> void:
	if npc_id not in relationships:
		return
	relationships[npc_id].cooperation = clampf(relationships[npc_id].cooperation + amount, 0.0, 1.0)
	_save()

func adjust_resistance(npc_id: String, amount: float) -> void:
	if npc_id not in relationships:
		return
	relationships[npc_id].suspicion = clampf(relationships[npc_id].suspicion + amount * 0.5, 0.0, 1.0)
	relationships[npc_id].cooperation = clampf(relationships[npc_id].cooperation - amount * 0.3, 0.0, 1.0)
	_save()

func get_relationship_summary(npc_id: String) -> String:
	if npc_id not in relationships:
		return "Unknown"
	var r: Dictionary = relationships[npc_id]
	var t: float = r.trust
	var s: float = r.suspicion
	var c: float = r.cooperation
	if s > 0.8:
		return "Hostile"
	elif s > 0.6:
		return "Suspicious"
	elif t > 0.8 and c > 0.7:
		return "Allied"
	elif t > 0.6:
		return "Friendly"
	elif c > 0.6:
		return "Cooperative"
	else:
		return "Neutral"

func get_relationship_color(npc_id: String) -> Color:
	var summary := get_relationship_summary(npc_id)
	match summary:
		"Hostile": return Color.RED
		"Suspicious": return Color.YELLOW
		"Allied": return Color.GREEN
		"Friendly": return Color(0.5, 0.8, 1.0)  # Light blue
		"Cooperative": return Color(0.7, 0.9, 0.7)  # Light green
		_: return Color.GRAY

func is_willing_to_talk(npc_id: String) -> bool:
	if npc_id not in relationships:
		return true
	return relationships[npc_id].suspicion < 0.8

func will_reveal_information(npc_id: String) -> bool:
	if npc_id not in relationships:
		return true
	var r: Dictionary = relationships[npc_id]
	return r.trust > 0.6 or r.cooperation > 0.7

func get_resistance_modifier(npc_id: String) -> float:
	if npc_id not in relationships:
		return 0.0
	var r: Dictionary = relationships[npc_id]
	# High trust reduces resistance, high suspicion increases it
	return (r.trust - 0.5) * 0.3 + (0.5 - r.suspicion) * 0.2

func get_save_data() -> Dictionary:
	return relationships.duplicate(true)

## Restore every resident with clamped values so a slot save can move relationships
## between profiles/devices instead of relying on the separate user:// file.
func load_save_data(data: Dictionary) -> void:
	relationships.clear()
	for npc_id in NPC_IDS:
		var raw: Variant = data.get(npc_id, {})
		var entry: Dictionary = raw if raw is Dictionary else {}
		relationships[npc_id] = {
			"trust": clampf(float(entry.get("trust", BASE_TRUST)), 0.0, 1.0),
			"suspicion": clampf(float(entry.get("suspicion", BASE_SUSPICION)), 0.0, 1.0),
			"cooperation": clampf(float(entry.get("cooperation", BASE_COOPERATION)), 0.0, 1.0),
		}
	# Preserve any extra ids written by older/newer saves.
	for npc_id in data:
		if relationships.has(npc_id) or not (data[npc_id] is Dictionary):
			continue
		var extra: Dictionary = data[npc_id]
		relationships[str(npc_id)] = {
			"trust": clampf(float(extra.get("trust", BASE_TRUST)), 0.0, 1.0),
			"suspicion": clampf(float(extra.get("suspicion", BASE_SUSPICION)), 0.0, 1.0),
			"cooperation": clampf(float(extra.get("cooperation", BASE_COOPERATION)), 0.0, 1.0),
		}
	_save()

func _save() -> void:
	var file := FileAccess.open(SAVE_PATH, FileAccess.WRITE)
	if file != null:
		file.store_string(JSON.stringify(relationships))

func _load() -> void:
	if not FileAccess.file_exists(SAVE_PATH):
		return
	var file := FileAccess.open(SAVE_PATH, FileAccess.READ)
	if file == null:
		return
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if parsed is Dictionary:
		relationships = parsed

func reset() -> void:
	relationships.clear()
	for npc_id in NPC_IDS:
		relationships[npc_id] = {
			"trust": BASE_TRUST,
			"suspicion": BASE_SUSPICION,
			"cooperation": BASE_COOPERATION,
		}
	_save()
