extends Node

## Tutorial tracker: shows contextual hints during the first few minutes of gameplay.
## Tracks what the player has done and only shows each hint once.

signal tutorial_completed()
signal hint_shown(hint_id: String)

var persist_enabled := true
const SAVE_PATH := "user://tutorial.json"

var _shown: Dictionary = {}  # hint_id -> true
var _step := 0
var _active := false

const HINTS := [
	{"id": "welcome", "title": "Welcome to Crestwood Hall",
		"text": "You're investigating Daniel's death. Talk to residents, search rooms, and gather evidence.\n\nUse WASD to move. Approach NPCs and objects to interact.",
		"auto_show": true},
	{"id": "examine", "title": "Examining Clues",
		"text": "Walk near a glowing hotspot and press [E] to examine it.\nClues appear in your notebook automatically.",
		"trigger": "first_approach_clue"},
	{"id": "talk", "title": "Talking to NPCs",
		"text": "Walk near a resident and press [F] to talk.\nChoose your questioning style carefully — it affects what they reveal.",
		"trigger": "first_approach_npc"},
	{"id": "case_file", "title": "Case File",
		"text": "Press [C] to open the case file.\nSee which suspects you have evidence against and who you can accuse.",
		"trigger": "first_clue_found"},
	{"id": "notebook", "title": "Detective's Notebook",
		"text": "Press [N] to open your notebook.\nReview clues, suspects, and write your own notes.",
		"trigger": "first_clue_found"},
	{"id": "evidence_board", "title": "Evidence Board",
		"text": "Press [B] to open the evidence board.\nDrag cards, draw connections, and map out your theory.",
		"trigger": "third_clue_found"},
	{"id": "travel", "title": "Travel Map",
		"text": "Press [M] to open the travel map.\nVisit different locations to find more evidence.",
		"trigger": "first_day_pass"},
	{"id": "time", "title": "Time Management",
		"text": "Days pass as you investigate. You have a deadline.\nRest at the dorm to advance to the next day.",
		"trigger": "first_day_pass"},
	{"id": "interrogation_styles", "title": "Questioning Styles",
		"text": "During interrogation, choose a style:\n• Direct — straightforward questions\n• Indirect — circle around the topic\n• Confrontational — press hard\n• Sympathetic — show understanding\n\nMatch the suspect's personality for better results.",
		"trigger": "first_interrogation"},
	{"id": "standing", "title": "Trust & Standing",
		"text": "Your standing with each suspect affects what they reveal.\nAccusations damage trust. Building rapport unlocks deeper topics.",
		"trigger": "first_interrogation"},
]


func _ready() -> void:
	if persist_enabled:
		_load()


func start() -> void:
	_active = true
	_step = 0
	if "welcome" not in _shown:
		_show_hint("welcome")


func stop() -> void:
	_active = false


func advance() -> void:
	if not _active:
		return
	_step += 1


func on_clue_found() -> void:
	if not _active:
		return
	var count := _shown.size()
	if count <= 1 and "examine" not in _shown:
		_show_hint("examine")
	if count <= 2 and "case_file" not in _shown:
		_show_hint("case_file")
	if count <= 2 and "notebook" not in _shown:
		_show_hint("notebook")
	if count >= 3 and "evidence_board" not in _shown:
		_show_hint("evidence_board")


func on_npc_approached() -> void:
	if not _active:
		return
	if "talk" not in _shown:
		_show_hint("talk")


func on_interrogation_started() -> void:
	if not _active:
		return
	if "interrogation_styles" not in _shown:
		_show_hint("interrogation_styles")
	if "standing" not in _shown:
		_show_hint("standing")


func on_day_passed() -> void:
	if not _active:
		return
	if "travel" not in _shown:
		_show_hint("travel")
	if "time" not in _shown:
		_show_hint("time")


func _show_hint(hint_id: String) -> void:
	if hint_id in _shown:
		return
	_shown[hint_id] = true
	hint_shown.emit(hint_id)
	SFXHelper.search()
	if persist_enabled:
		_save()
	# Check if tutorial is complete (all hints shown)
	if _shown.size() >= HINTS.size():
		tutorial_completed.emit()
		_active = false


func is_hint_shown(hint_id: String) -> bool:
	return _shown.has(hint_id)


func is_active() -> bool:
	return _active


func get_step() -> int:
	return _step


func get_save_data() -> Dictionary:
	return {"shown": _shown.duplicate(true), "step": _step, "active": _active}


func load_save_data(data: Dictionary) -> void:
	_shown.clear()
	var raw: Variant = data.get("shown", {})
	if raw is Dictionary:
		for hint_id in raw:
			if bool(raw[hint_id]):
				_shown[str(hint_id)] = true
	_step = int(data.get("step", 0))
	_active = bool(data.get("active", false))
	if persist_enabled:
		_save()


func get_hint(hint_id: String) -> Dictionary:
	for h in HINTS:
		if str(h["id"]) == hint_id:
			return h
	return {}


func reset() -> void:
	_shown.clear()
	_step = 0
	_active = false
	if persist_enabled:
		_save()


func _save() -> void:
	var file := FileAccess.open(SAVE_PATH, FileAccess.WRITE)
	if file != null:
		file.store_string(JSON.stringify(_shown))


func _load() -> void:
	if not FileAccess.file_exists(SAVE_PATH):
		return
	var file := FileAccess.open(SAVE_PATH, FileAccess.READ)
	if file == null:
		return
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if parsed is Dictionary:
		_shown = parsed
