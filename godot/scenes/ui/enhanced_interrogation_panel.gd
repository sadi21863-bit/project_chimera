extends CanvasLayer

## Enhanced interrogation UI with branching paths, questioning styles, and pressure mechanics.
## Uses EnhancedInterrogationData for style-based branching and follow-up unlocking.

const EID = preload("res://scripts/interrogation/enhanced_interrogation_data.gd")

signal free_text_submitted(suspect_id: String, text: String)
signal closed()
signal confess_triggered()

@onready var _name: Label = $Panel/VBox/NameLabel
@onready var _topics: VBoxContainer = $Panel/VBox/Topics
@onready var _styles: HBoxContainer = $Panel/VBox/StyleRow
@onready var _response: Label = $Panel/VBox/Response
@onready var _input: LineEdit = $Panel/VBox/InputRow/Input
@onready var _pressure_bar: ProgressBar = $Panel/VBox/PressureRow/PressureBar
@onready var _pressure_label: Label = $Panel/VBox/PressureRow/PressureLabel
@onready var _style_hint: Label = $Panel/VBox/StyleHint
@onready var _panel: PanelContainer = $Panel
@onready var _evidence_row: HBoxContainer = $Panel/VBox/EvidenceRow
@onready var _evidence_buttons: HBoxContainer = $Panel/VBox/EvidenceRow/EvidenceButtons

var _suspect_id := ""
var _investigation: Node = null
var _standing: Node = null
var _evidence_quality: Node = null
var _npc_relationships: Node = null
var _pressure: int = 0
var _selected_style: int = EID.Style.DIRECT
var _asked_topics: Array = []
var _unlocked_topics: Array = []
## suspect_id -> topics asked / follow-ups unlocked, kept for the whole run. Clearing
## these on open() let a player close and re-open the interrogation to re-ask a topic
## and collect its standing reward again every time.
var _asked_by_suspect: Dictionary = {}
var _unlocked_by_suspect: Dictionary = {}
## suspect_id -> clue ids already presented. One-shot per suspect AND clue, kept for the whole
## run so a clue cannot be farmed for standing by re-opening the interrogation.
var _presented: Dictionary = {}
## clue_id -> Button of the evidence strip (kept so the strip updates in place).
var _evidence_buttons_by_clue: Dictionary = {}


func _ready() -> void:
	$Panel/VBox/InputRow/SubmitButton.pressed.connect(_on_submit_pressed)
	_input.text_submitted.connect(_on_input_submitted)
	$Panel/VBox/CloseButton.pressed.connect(close)
	$Panel/VBox/ConfessButton.pressed.connect(_on_confess_pressed)
	visible = false


func open(suspect_id: String, investigation: Node, standing: Node) -> void:
	_suspect_id = suspect_id
	_investigation = investigation
	_standing = standing
	_evidence_quality = get_node_or_null("/root/EvidenceQuality")
	_npc_relationships = get_node_or_null("/root/NPCRelationships")
	_pressure = 0
	_selected_style = EID.Style.DIRECT
	if not _asked_by_suspect.has(suspect_id):
		_asked_by_suspect[suspect_id] = []
	if not _unlocked_by_suspect.has(suspect_id):
		_unlocked_by_suspect[suspect_id] = []
	_asked_topics = _asked_by_suspect[suspect_id]
	_unlocked_topics = _unlocked_by_suspect[suspect_id]
	SFXHelper.interrogation_start()
	Effects.show_vignette()
	_name.text = "Interrogating %s" % str(CaseData.SUSPECTS.get(suspect_id, {}).get("name", suspect_id))
	_response.text = ""
	_style_hint.text = ""
	_init_styles()
	_refresh_topics()
	_refresh_evidence()
	_update_pressure_display()
	var current_standing: float = standing.get_standing(suspect_id) if standing != null else 0.0
	$Panel/VBox/ConfessButton.visible = current_standing >= 0.5
	# A clue discovered while the panel is open has to show up in the evidence strip.
	if _investigation != null and _investigation.has_signal("clue_discovered"):
		if not _investigation.is_connected("clue_discovered", _on_clue_discovered):
			_investigation.connect("clue_discovered", _on_clue_discovered)
	visible = true


func close() -> void:
	visible = false
	Effects.hide_vignette()
	closed.emit()


func _init_styles() -> void:
	for child in _styles.get_children():
		child.queue_free()
	for style in EID.STYLE_NAMES:
		var btn := Button.new()
		btn.text = EID.STYLE_NAMES[style]
		btn.toggle_mode = true
		btn.button_pressed = (style == _selected_style)
		btn.pressed.connect(_on_style_selected.bind(style))
		_styles.add_child(btn)


func _refresh_topics() -> void:
	for child in _topics.get_children():
		child.queue_free()
	var standing_val: float = _standing.get_standing(_suspect_id) if _standing != null else 0.0
	var available := EID.get_available_topics(_suspect_id, _asked_topics, _unlocked_topics)
	for topic_id in available:
		var btn := Button.new()
		var label := _get_topic_label(topic_id)
		var trust_min := _get_topic_trust_min(topic_id)
		if trust_min > 0.0:
			if standing_val >= trust_min:
				label += " (Ready)"
				btn.add_theme_color_override("font_color", Color(0.3, 0.9, 0.3))
			else:
				label += " (Needs rapport)"
				btn.add_theme_color_override("font_color", Color(0.6, 0.6, 0.6))
		btn.text = label
		btn.pressed.connect(select_topic.bind(topic_id))
		_topics.add_child(btn)
	_update_trust_display(standing_val)


func _get_topic_label(topic_id: String) -> String:
	var labels := {
		"that_night": "Where were you that night?",
		"the_keys": "About those master keys...",
		"the_grade": "Tell me about your academic record.",
		"the_lie": "You lied about being there. Why?",
		"the_tip": "Give me something to work with.",
		"the_camera": "Why was the camera disabled?",
		"the_pills": "Did you give them anything?",
		"the_scene": "Did you touch the scene?",
		"the_window": "Tell me about the window sketch.",
		"the_hint": "You said you see everything.",
		"the_double_life": "What was he hiding here?",
		"the_family": "What's the Crestwood family's involvement?",
		"the_coverup": "Who told you to stay quiet?",
		"the_student_id": "Daniel had two student IDs. How?",
		"the_favor": "You owe Alex something, don't you?",
	}
	return labels.get(topic_id, topic_id.replace("_", " ").capitalize())


func select_topic(topic_id: String) -> void:
	var standing_val: float = _standing.get_standing(_suspect_id) if _standing != null else 0.0
	var result: Dictionary = EID.get_branching_response(_suspect_id, topic_id, _selected_style, standing_val)
	_response.text = str(result["text"])
	var reveal: String = str(result["reveal_clue"])
	var follow_up: String = str(result["follow_up"])
	var resistance_inc: float = float(result.get("resistance_increase", 0.0))
	_asked_topics.append(topic_id)
	if follow_up != "" and follow_up not in _asked_topics and follow_up not in _unlocked_topics:
		_unlocked_topics.append(follow_up)
		_response.text += "\n\n[New line of questioning unlocked]"
	if reveal != "" and _investigation != null and _investigation.discover_clue(reveal):
		if _standing != null:
			_standing.adjust(_suspect_id, 0.05)
		if _evidence_quality != null:
			_evidence_quality.record(reveal, _evidence_quality.EvidenceQuality.STRONG, _evidence_quality.EvidenceSource.TESTIMONIAL)
		_log("%s revealed %s via %s approach" % [_suspect_id, reveal, EID.STYLE_NAMES[_selected_style]])
	if resistance_inc > 0.0 and _npc_relationships != null:
		_npc_relationships.adjust_resistance(_suspect_id, resistance_inc)
	var modifier := EID.get_style_modifier(_selected_style)
	if _standing != null and modifier.trust_delta != 0.0:
		_standing.adjust(_suspect_id, modifier.trust_delta)
	_pressure = mini(_pressure + 1, 10)
	_update_pressure_display()
	SFXHelper.pressure_increase()
	_refresh_topics()
	_refresh_evidence()
	_update_style_hint(topic_id)


func present_evidence(clue_id: String) -> void:
	# One-shot: a clue can only be presented once per suspect.
	if _was_presented(clue_id):
		_log("refused duplicate evidence %s for %s" % [clue_id, _suspect_id])
		return
	var reaction: String = InterrogationData.respond_to_evidence(_suspect_id, clue_id)
	_mark_presented(clue_id)
	_response.text = reaction
	if _standing != null and reaction != InterrogationData.EVIDENCE_DEFLECTION:
		_standing.adjust(_suspect_id, 0.08)
		_pressure = mini(_pressure + 2, 10)
		_update_pressure_display()
	_log("presented %s to %s" % [clue_id, _suspect_id])
	_refresh_evidence()


## The clues the detective can put on the table for this suspect: everything discovered that
## implicates them, plus every discovered clue they have an authored reaction to.
func _presentable_clues() -> Array:
	var result: Array = []
	if _investigation == null:
		return result
	for clue_id in CaseData.clues_for_suspect(_suspect_id):
		if _investigation.is_discovered(clue_id) and not result.has(clue_id):
			result.append(clue_id)
	var suspect_data: Dictionary = InterrogationData.SUSPECTS.get(_suspect_id, {})
	var authored: Dictionary = suspect_data.get("evidence", {})
	for clue_id in authored.keys():
		var id := str(clue_id)
		if _investigation.is_discovered(id) and not result.has(id):
			result.append(id)
	return result


## Rebuild the evidence strip: one button per presentable clue, disabled once used.
func _refresh_evidence() -> void:
	if _evidence_row == null or _evidence_buttons == null:
		return
	var clues := _presentable_clues()
	_evidence_row.visible = not clues.is_empty()
	for clue_id in _evidence_buttons_by_clue.keys():
		if not clues.has(clue_id):
			var stale: Button = _evidence_buttons_by_clue[clue_id]
			_evidence_buttons_by_clue.erase(clue_id)
			if is_instance_valid(stale):
				stale.queue_free()
	for clue_id in clues:
		var btn: Button = _evidence_buttons_by_clue.get(clue_id, null)
		if btn == null or not is_instance_valid(btn):
			btn = Button.new()
			btn.pressed.connect(_on_present_pressed.bind(clue_id))
			_evidence_buttons.add_child(btn)
			_evidence_buttons_by_clue[clue_id] = btn
		var used := _was_presented(clue_id)
		var title := _clue_title(clue_id)
		btn.text = ("Used: %s" % title) if used else ("Present: %s" % title)
		btn.disabled = used


func _on_present_pressed(clue_id: String) -> void:
	present_evidence(clue_id)


func _on_clue_discovered(_clue_id: String) -> void:
	_refresh_evidence()


func _clue_title(clue_id: String) -> String:
	return str(CaseData.CLUES.get(clue_id, {}).get("title", clue_id.replace("_", " ")))


func _was_presented(clue_id: String) -> bool:
	var list: Array = _presented.get(_suspect_id, [])
	return list.has(clue_id)


func _mark_presented(clue_id: String) -> void:
	var list: Array = _presented.get(_suspect_id, [])
	if not list.has(clue_id):
		list.append(clue_id)
	_presented[_suspect_id] = list


func show_response(text: String) -> void:
	_response.text = text


func submit_free_text(text: String) -> void:
	if text.strip_edges().is_empty():
		return
	free_text_submitted.emit(_suspect_id, text)
	_input.text = ""
	_pressure = mini(_pressure + 1, 10)
	_update_pressure_display()


func _on_submit_pressed() -> void:
	submit_free_text(_input.text)


func _on_input_submitted(_text: String) -> void:
	_on_submit_pressed()


func _on_confess_pressed() -> void:
	confess_triggered.emit()
	close()


func _on_style_selected(style: int) -> void:
	_selected_style = style
	for i in _styles.get_child_count():
		var btn: Button = _styles.get_child(i)
		btn.button_pressed = (i == style)
	_style_hint.text = "Style: %s" % EID.STYLE_NAMES[style]
	_style_hint.add_theme_color_override("font_color", Color(0.7, 0.7, 0.7))


func _update_style_hint(topic_id: String) -> void:
	var best_style := _selected_style
	_style_hint.text = "Approach: %s" % EID.STYLE_NAMES[_selected_style]
	_style_hint.add_theme_color_override("font_color", Color(0.7, 0.7, 0.7))


func _update_pressure_display() -> void:
	if _pressure_bar != null:
		_pressure_bar.value = _pressure
	if _pressure_label != null:
		_pressure_label.text = "Pressure: %d/10" % _pressure


func get_pressure() -> int:
	return _pressure


func _get_topic_trust_min(topic_id: String) -> float:
	if not EID.BRANCHING_TOPICS.has(_suspect_id):
		return 0.0
	var topics: Dictionary = EID.BRANCHING_TOPICS[_suspect_id]
	if not topics.has(topic_id):
		return 0.0
	var style_paths: Dictionary = topics[topic_id]
	var min_trust := 0.0
	for style in style_paths:
		var trust_min: float = float(style_paths[style].get("trust_min", 0.0))
		if trust_min > min_trust:
			min_trust = trust_min
	return min_trust


func _update_trust_display(standing_val: float) -> void:
	var trust_label: Label = $Panel/VBox/TrustLabel
	if trust_label == null:
		return
	var trust_text := "Trust: "
	if standing_val < -0.3:
		trust_text += "Hostile"
		trust_label.add_theme_color_override("font_color", Color(0.9, 0.2, 0.2))
	elif standing_val < 0.0:
		trust_text += "Suspicious"
		trust_label.add_theme_color_override("font_color", Color(0.9, 0.6, 0.2))
	elif standing_val < 0.3:
		trust_text += "Neutral"
		trust_label.add_theme_color_override("font_color", Color(0.7, 0.7, 0.7))
	elif standing_val < 0.6:
		trust_text += "Friendly"
		trust_label.add_theme_color_override("font_color", Color(0.3, 0.8, 0.3))
	else:
		trust_text += "Allied"
		trust_label.add_theme_color_override("font_color", Color(0.2, 0.9, 0.5))
	trust_text += " (%.0f%%)" % (standing_val * 100)
	trust_label.text = trust_text


func _log(text: String) -> void:
	var loop := Engine.get_main_loop()
	if loop is SceneTree:
		var node := (loop as SceneTree).root.get_node_or_null("EventLog")
		if node != null:
			node.call("log_action", text, "interrogation")
