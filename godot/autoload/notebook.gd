extends Node

## Detective's Notebook — persistent state for clues, player notes, and timeline.
## Integrates with Investigation.clue_discovered to auto-populate entries.

signal notebook_updated

const SAVE_PATH := "user://notebook.json"

var clues: Array[Dictionary] = []  # [{clue_id, title, room, implicates, discovered_at, notes}]
var notes: Array[Dictionary] = []  # [{id, text, created_at, clue_id?}]
var timeline: Array[Dictionary] = []  # [{event, time, day, category}]

var _investigation: Node = null


func _ready() -> void:
	_investigation = get_node_or_null("/root/Investigation")
	if _investigation != null:
		_investigation.clue_discovered.connect(_on_clue_discovered)
	_load()


func add_clue(clue_id: String) -> void:
	for c in clues:
		if c["clue_id"] == clue_id:
			return  # already tracked
	if not CaseData.CLUES.has(clue_id):
		return
	var clue_data: Dictionary = CaseData.CLUES[clue_id]
	var entry := {
		"clue_id": clue_id,
		"title": clue_data.get("title", ""),
		"room": clue_data.get("room", ""),
		"implicates": clue_data.get("implicates", []),
		"discovered_at": Scheduler.get_time_string(),
		"discovered_day": Scheduler.game_day,
		"notes": "",
	}
	clues.append(entry)
	add_timeline_event("Found: %s" % entry["title"], "clue")
	_save()
	notebook_updated.emit()


func add_note(text: String, clue_id: String = "") -> void:
	var entry := {
		"id": "note_%d" % Time.get_unix_time_from_system(),
		"text": text,
		"created_at": Scheduler.get_time_string(),
		"created_day": Scheduler.game_day,
		"clue_id": clue_id,
	}
	notes.append(entry)
	add_timeline_event("Note: %s" % text.left(40), "note")
	_save()
	notebook_updated.emit()


func update_note(note_id: String, new_text: String) -> void:
	for n in notes:
		if n["id"] == note_id:
			n["text"] = new_text
			_save()
			notebook_updated.emit()
			return


func remove_note(note_id: String) -> void:
	notes = notes.filter(func(n): return n["id"] != note_id)
	_save()
	notebook_updated.emit()


func update_clue_notes(clue_id: String, note_text: String) -> void:
	for c in clues:
		if c["clue_id"] == clue_id:
			c["notes"] = note_text
			_save()
			notebook_updated.emit()
			return


func add_timeline_event(event: String, category: String = "system") -> void:
	timeline.append({
		"event": event,
		"time": Scheduler.get_time_string(),
		"day": Scheduler.game_day,
		"category": category,
	})
	if timeline.size() > 100:
		timeline.pop_front()
	notebook_updated.emit()


func get_clues_for_suspect(suspect_id: String) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for c in clues:
		if suspect_id in c["implicates"]:
			result.append(c)
	return result


func get_notes_for_clue(clue_id: String) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for n in notes:
		if n.get("clue_id", "") == clue_id:
			result.append(n)
	return result


func get_timeline_filtered(category: String = "") -> Array[Dictionary]:
	if category.is_empty():
		return timeline.duplicate(true)
	return timeline.filter(func(t): return t["category"] == category)


func reset() -> void:
	clues.clear()
	notes.clear()
	timeline.clear()
	_save()
	notebook_updated.emit()


func get_save_data() -> Dictionary:
	return {
		"clues": clues.duplicate(true),
		"notes": notes.duplicate(true),
		"timeline": timeline.duplicate(true),
	}


func load_save_data(data: Dictionary) -> void:
	clues.clear()
	notes.clear()
	timeline.clear()
	for c in data.get("clues", []):
		if c is Dictionary:
			clues.append(c)
	for n in data.get("notes", []):
		if n is Dictionary:
			notes.append(n)
	for t in data.get("timeline", []):
		if t is Dictionary:
			timeline.append(t)
	notebook_updated.emit()


func _on_clue_discovered(clue_id: String) -> void:
	add_clue(clue_id)


func _save() -> void:
	var file := FileAccess.open(SAVE_PATH, FileAccess.WRITE)
	if file != null:
		file.store_string(JSON.stringify(get_save_data()))


func _load() -> void:
	if not FileAccess.file_exists(SAVE_PATH):
		return
	var file := FileAccess.open(SAVE_PATH, FileAccess.READ)
	if file == null:
		return
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if parsed is Dictionary:
		load_save_data(parsed)
