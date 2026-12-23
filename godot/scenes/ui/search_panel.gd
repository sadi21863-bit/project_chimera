extends CanvasLayer

## Detailed-examination panel: shows an object's actions (look under / dig / lift). Each action
## prints its flavor and may reveal a clue. Risky actions are flagged (the consequence comes with
## the later sneaking slice). The title stays neutral: it never hints how many clues or actions
## an object still holds.

signal closed()
signal action_selected(point_id: String, action_id: String, risk: String)

@onready var _title: Label = $Panel/VBox/Title
@onready var _actions: VBoxContainer = $Panel/VBox/Actions
@onready var _response: Label = $Panel/VBox/Response

const PARCHMENT := Color(0.94, 0.9, 0.8, 1.0)
const BRASS := Color(0.72, 0.59, 0.36, 0.95)
const RISK_AMBER := Color(0.86, 0.6, 0.32, 0.95)
const RISK_RED := Color(0.82, 0.38, 0.3, 0.95)

var _point_id := ""
var _action_id := ""
var _investigation: Node = null
var _evidence_quality: Node = null


func _ready() -> void:
	var close_button: Button = $Panel/VBox/CloseButton
	close_button.pressed.connect(close)
	_style_button(close_button, BRASS)
	visible = false


func open(point_id: String, investigation: Node) -> void:
	_point_id = point_id
	_action_id = ""
	_investigation = investigation
	_evidence_quality = get_node_or_null("/root/EvidenceQuality")
	var p: Dictionary = SearchData.point(point_id)
	_title.text = "Searching %s" % str(p.get("label", point_id))
	_response.text = ""
	# Remove old buttons immediately (not only queue_free) so a quick re-open in the
	# same frame cannot leave stale actions sitting in the list.
	for child in _actions.get_children():
		_actions.remove_child(child)
		child.queue_free()
	var risk_hints: String = str(Difficulty.get_value("risk_hints", "shown"))
	for action in p.get("actions", []):
		var btn := Button.new()
		var risk: String = str(action.get("risk", "safe"))
		btn.text = str(action["label"]) + RiskAssessor.hint_for(risk, risk_hints)
		btn.alignment = HORIZONTAL_ALIGNMENT_LEFT
		btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_style_button(btn, _risk_accent(risk))
		btn.pressed.connect(select_action.bind(str(action["id"])))
		_actions.add_child(btn)
	visible = true


func select_action(action_id: String) -> void:
	SFXHelper.search()
	_action_id = action_id
	var res: Dictionary = SearchData.resolve(_point_id, action_id)
	_response.text = str(res["flavor"])
	var reveal: String = str(res["reveal_clue"])
	if reveal != "" and _investigation != null and _investigation.discover_clue(reveal):
		_log("Your search turned up a clue: %s" % reveal)
		_record_evidence_quality(reveal)
		Effects.shake_subtle()
	else:
		_response.text += "\n\nNothing useful here."
		_log("Searched but found nothing of interest.")
	action_selected.emit(_point_id, action_id, _risk_for(action_id))
	var screen_center := Vector2(640, 360)
	Effects.dust(screen_center)


func _record_evidence_quality(clue_id: String) -> void:
	if _evidence_quality == null:
		return
	var risk := _risk_for_current_action()
	var quality: int
	match risk:
		"dangerous", "risky":
			quality = _evidence_quality.EvidenceQuality.DEFINITIVE
		"medium":
			quality = _evidence_quality.EvidenceQuality.STRONG
		_:
			quality = _evidence_quality.EvidenceQuality.MODERATE
	_evidence_quality.record(clue_id, quality, _evidence_quality.EvidenceSource.FOUND)


func _risk_for(action_id: String) -> String:
	var p: Dictionary = SearchData.point(_point_id)
	for action in p.get("actions", []):
		if str(action["id"]) == action_id:
			return str(action.get("risk", "safe"))
	return "safe"


func _risk_for_current_action() -> String:
	return _risk_for(_action_id)


func _risk_accent(risk: String) -> Color:
	match risk:
		"dangerous":
			return RISK_RED
		"risky", "medium":
			return RISK_AMBER
		_:
			return BRASS


func _style_box(bg: Color, border: Color, border_width: int) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(border_width)
	sb.set_corner_radius_all(5)
	sb.content_margin_left = 14.0
	sb.content_margin_right = 14.0
	sb.content_margin_top = 8.0
	sb.content_margin_bottom = 8.0
	return sb


func _style_button(btn: Button, accent: Color) -> void:
	btn.add_theme_stylebox_override("normal", _style_box(Color(0.15, 0.125, 0.105, 0.97), accent.darkened(0.35), 1))
	btn.add_theme_stylebox_override("hover", _style_box(Color(0.23, 0.19, 0.14, 0.99), accent, 1))
	btn.add_theme_stylebox_override("pressed", _style_box(Color(0.34, 0.27, 0.17, 1.0), accent.lightened(0.15), 2))
	btn.add_theme_stylebox_override("focus", _style_box(Color(0.23, 0.19, 0.14, 0.99), accent, 1))
	btn.add_theme_color_override("font_color", PARCHMENT)
	btn.add_theme_color_override("font_hover_color", Color(0.98, 0.93, 0.8, 1.0))
	btn.add_theme_color_override("font_pressed_color", Color(1.0, 0.95, 0.82, 1.0))
	btn.add_theme_color_override("font_focus_color", Color(0.98, 0.93, 0.8, 1.0))


func close() -> void:
	visible = false
	closed.emit()


func _log(text: String) -> void:
	var loop := Engine.get_main_loop()
	if loop is SceneTree:
		var node := (loop as SceneTree).root.get_node_or_null("EventLog")
		if node != null:
			node.call("log_action", text, "search")
