extends CanvasLayer

## Lightweight debug panel — shows game state, shortcuts, and quick actions.
## Toggle with F3 (add "toggle_debug" to project settings Input Map).

@onready var _panel: PanelContainer = $Panel
@onready var _log: RichTextLabel = $Panel/VBox/Log

var _visible := false
var _lines: Array[String] = []


func _ready() -> void:
	_panel.visible = false
	_panel.mouse_filter = Control.MOUSE_FILTER_STOP


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("toggle_debug"):
		_visible = not _visible
		_panel.visible = _visible
		if _visible:
			_refresh()
		get_viewport().set_input_as_handled()


func _refresh() -> void:
	_lines.clear()
	_add_section("TIME", [
		"Day: %d" % Scheduler.game_day,
		"Hour: %d:%02d" % [Scheduler.get_hour(), Scheduler.get_minute()],
	])
	_add_section("LOCATION", [
		"Current: %s" % LocationManager.location_name(LocationManager.current_id),
	])
	_add_section("INVESTIGATION", [
		"Clues discovered: %d / %d" % [Investigation.discovered_count(), CaseData.CLUES.size()],
	])
	_add_section("EVIDENCE QUALITY", _get_evidence_summary())
	_add_section("STANDING", _get_standing_summary())
	_add_section("NPC RELATIONSHIPS", _get_relationship_summary())
	_add_section("SHORTCUTS", [
		"F3 — Toggle this panel",
		"N — Notebook",
		"B — Evidence board",
		"C — Case panel",
		"M — Travel map",
		"I — Interrogation",
		"O — Observer mode",
		"R — NPC relationships",
	])
	_render()


func _add_section(title: String, lines: Array) -> void:
	_lines.append("[b]%s[/b]" % title)
	for line in lines:
		_lines.append("  %s" % line)
	_lines.append("")


func _get_evidence_summary() -> Array:
	var result: Array = []
	if EvidenceQuality == null:
		return ["EvidenceQuality not loaded"]
	var eq = EvidenceQuality
	var total := 0
	var by_quality := {"Weak": 0, "Moderate": 0, "Strong": 0, "Definitive": 0}
	for clue_id in CaseData.CLUES:
		if eq.has_evidence(clue_id):
			total += 1
			var qn: String = eq.get_quality_name(clue_id)
			if by_quality.has(qn):
				by_quality[qn] += 1
	result.append("Total recorded: %d" % total)
	for qn in ["Weak", "Moderate", "Strong", "Definitive"]:
		if by_quality[qn] > 0:
			result.append("  %s: %d" % [qn, by_quality[qn]])
	return result


func _get_standing_summary() -> Array:
	var result: Array = []
	for suspect_id in CaseData.SUSPECTS:
		var st: float = Standing.get_standing(suspect_id)
		var name: String = CaseData.SUSPECTS[suspect_id]["name"]
		result.append("%s: %.2f" % [name, st])
	return result


func _get_relationship_summary() -> Array:
	var result: Array = []
	if NPCRelationships == null:
		return ["NPCRelationships not loaded"]
	for suspect_id in CaseData.SUSPECTS:
		var trust: float = NPCRelationships.get_trust(suspect_id)
		var susp: float = NPCRelationships.get_suspicion(suspect_id)
		var coop: float = NPCRelationships.get_cooperation(suspect_id)
		var name: String = CaseData.SUSPECTS[suspect_id]["name"]
		result.append("%s: T%.2f S%.2f C%.2f" % [name, trust, susp, coop])
	return result


func _render() -> void:
	_log.clear()
	_log.push_color(Color(0.8, 0.8, 0.8))
	for line in _lines:
		_log.append_text(line + "\n")
	_log.pop()
