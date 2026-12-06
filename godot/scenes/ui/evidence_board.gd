extends CanvasLayer

## Evidence Board — visual deduction workspace with draggable cards and red-string connections.

signal close_requested

const CARD_WIDTH := 160
const CARD_HEIGHT := 80
const SUSPECT_CARD_HEIGHT := 100
const BOARD_SIZE := Vector2(2400, 1600)

@onready var _board: Control = $Panel/VBox/BoardScroll/Board
@onready var _connections: Node2D = $Panel/VBox/BoardScroll/Board/Connections
@onready var _cards_container: Control = $Panel/VBox/BoardScroll/Board/Cards
@onready var _title: Label = $Panel/VBox/Title
@onready var _close_btn: Button = $Panel/VBox/CloseButton
@onready var _theory_input: TextEdit = $Panel/VBox/TheoryRow/TheoryInput
@onready var _hint_label: Label = $Panel/VBox/HintLabel
@onready var _scroll: ScrollContainer = $Panel/VBox/BoardScroll

var _cards: Dictionary = {}  # id -> Control (clue_xxx or suspect_xxx)
var _connections_data: Array[Dictionary] = []  # [{from_id, to_id}]
var _dragging_card: Control = null
var _drag_offset := Vector2.ZERO
var _connecting_from: String = ""
var _card_positions: Dictionary = {}  # id -> Vector2 (persisted)

var _notebook: Node = null


func _ready() -> void:
	_notebook = get_node_or_null("/root/Notebook")
	_close_btn.pressed.connect(_on_close)
	visible = false
	if _board:
		_board.gui_input.connect(_on_board_input)


func open() -> void:
	visible = true
	_load_from_notebook()
	_rebuild_board()
	_theory_input.text = _get_theory()


func set_open(open: bool) -> void:
	if open:
		open()
	else:
		visible = false


func _on_close() -> void:
	_save_to_notebook()
	visible = false
	close_requested.emit()


# ─── BOARD REBUILD ────────────────────────────────────────────────────────────

func _rebuild_board() -> void:
	_clear_board()
	_place_suspect_cards()
	_place_clue_cards()
	_draw_all_connections()


func _clear_board() -> void:
	for child in _cards_container.get_children():
		child.queue_free()
	for child in _connections.get_children():
		child.queue_free()
	_cards.clear()


func _place_suspect_cards() -> void:
	var x := 40.0
	for suspect_id in CaseData.SUSPECTS:
		var info: Dictionary = CaseData.SUSPECTS[suspect_id]
		var pos: Vector2 = _card_positions.get("suspect_%s" % suspect_id, Vector2(x, 40))
		var card := _make_suspect_card(suspect_id, info)
		card.position = pos
		_cards_container.add_child(card)
		_cards["suspect_%s" % suspect_id] = card
		x += CARD_WIDTH + 30


func _place_clue_cards() -> void:
	if _notebook == null:
		return
	var x := 40.0
	var y := 200.0
	for clue in _notebook.clues:
		var clue_id: String = clue["clue_id"]
		var pos: Vector2 = _card_positions.get("clue_%s" % clue_id, Vector2(x, y))
		var card := _make_clue_card(clue)
		card.position = pos
		_cards_container.add_child(card)
		_cards["clue_%s" % clue_id] = card
		x += CARD_WIDTH + 20
		if x > 900:
			x = 40.0
			y += CARD_HEIGHT + 30


func _make_suspect_card(suspect_id: String, info: Dictionary) -> PanelContainer:
	var card := PanelContainer.new()
	card.name = "Suspect_%s" % suspect_id
	card.custom_minimum_size = Vector2(CARD_WIDTH, SUSPECT_CARD_HEIGHT)

	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.2, 0.15, 0.12, 0.95)
	style.border_color = Color(0.7, 0.4, 0.2, 0.8)  # orange border for suspects
	style.set_border_width_all(2)
	style.set_corner_radius_all(6)
	style.set_content_margin_all(8)
	card.add_theme_stylebox_override("panel", style)

	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 3)

	var name_lbl := Label.new()
	name_lbl.text = info["name"]
	name_lbl.add_theme_font_size_override("font_size", 15)
	name_lbl.add_theme_color_override("font_color", Color(0.95, 0.85, 0.65))
	vbox.add_child(name_lbl)

	var strength: int = CaseFile.case_strength(suspect_id)
	var threshold: int = info["threshold"]
	var status_lbl := Label.new()
	status_lbl.text = "%d/%d evidence" % [strength, threshold]
	status_lbl.add_theme_font_size_override("font_size", 11)
	status_lbl.add_theme_color_override("font_color", Color(0.7, 0.65, 0.55))
	vbox.add_child(status_lbl)

	var standing_val: float = Standing.get_standing(suspect_id)
	var stand_lbl := Label.new()
	stand_lbl.text = "Trust: %.0f%%" % (standing_val * 100)
	stand_lbl.add_theme_font_size_override("font_size", 10)
	stand_lbl.add_theme_color_override("font_color", Color(0.6, 0.6, 0.5))
	vbox.add_child(stand_lbl)

	card.add_child(vbox)

	# Make draggable
	_setup_drag(card, "suspect_%s" % suspect_id)
	# Make connectable (right-click to start connection)
	card.gui_input.connect(_on_card_input.bind("suspect_%s" % suspect_id))

	return card


func _make_clue_card(clue: Dictionary) -> PanelContainer:
	var card := PanelContainer.new()
	card.name = "Clue_%s" % clue["clue_id"]
	card.custom_minimum_size = Vector2(CARD_WIDTH, CARD_HEIGHT)

	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.15, 0.14, 0.12, 0.95)
	style.border_color = Color(0.55, 0.45, 0.25, 0.8)  # gold border for clues
	style.set_border_width_all(2)
	style.set_corner_radius_all(6)
	style.set_content_margin_all(8)
	card.add_theme_stylebox_override("panel", style)

	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 2)

	var title_lbl := Label.new()
	title_lbl.text = clue["title"]
	title_lbl.add_theme_font_size_override("font_size", 12)
	title_lbl.add_theme_color_override("font_color", Color(0.92, 0.88, 0.8))
	title_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	vbox.add_child(title_lbl)

	var room_lbl := Label.new()
	room_lbl.text = clue["room"].replace("_", " ").capitalize()
	room_lbl.add_theme_font_size_override("font_size", 10)
	room_lbl.add_theme_color_override("font_color", Color(0.6, 0.55, 0.45))
	vbox.add_child(room_lbl)

	var impl_names: Array[String] = []
	for sid in clue["implicates"]:
		if CaseData.SUSPECTS.has(sid):
			impl_names.append(CaseData.SUSPECTS[sid]["name"])
	if impl_names.size() > 0:
		var impl_lbl := Label.new()
		impl_lbl.text = "-> %s" % ", ".join(impl_names)
		impl_lbl.add_theme_font_size_override("font_size", 10)
		impl_lbl.add_theme_color_override("font_color", Color(0.8, 0.5, 0.3))
		vbox.add_child(impl_lbl)

	card.add_child(vbox)

	# Make draggable
	_setup_drag(card, "clue_%s" % clue["clue_id"])
	# Make connectable
	card.gui_input.connect(_on_card_input.bind("clue_%s" % clue["clue_id"]))

	return card


# ─── DRAG ─────────────────────────────────────────────────────────────────────

func _setup_drag(card: Control, card_id: String) -> void:
	card.gui_input.connect(func(event: InputEvent):
		if event is InputEventMouseButton:
			if event.button_index == MOUSE_BUTTON_LEFT:
				if event.pressed:
					_dragging_card = card
					_drag_offset = card.position - _board.get_global_mouse_position()
				elif _dragging_card == card:
					_card_positions[card_id] = card.position
					_dragging_card = null
	)


func _process(_delta: float) -> void:
	if _dragging_card != null:
		_dragging_card.position = _board.get_global_mouse_position() + _drag_offset
		_draw_all_connections()


# ─── CONNECTIONS ──────────────────────────────────────────────────────────────

func _on_card_input(event: InputEvent, card_id: String) -> void:
	# Right-click to start/end connection
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_RIGHT:
			if _connecting_from.is_empty():
				_connecting_from = card_id
				_highlight_card(card_id, true)
				_hint_label.text = "Connecting from %s — right-click another card to connect" % _card_label(card_id)
			else:
				if _connecting_from != card_id:
					_add_connection(_connecting_from, card_id)
				_highlight_card(_connecting_from, false)
				_connecting_from = ""
				_hint_label.text = "Right-click a card to start a connection, right-click again to finish"
				_draw_all_connections()


func _add_connection(from_id: String, to_id: String) -> void:
	# Check if connection already exists
	for conn in _connections_data:
		if (conn["from"] == from_id and conn["to"] == to_id) or \
		   (conn["from"] == to_id and conn["to"] == from_id):
			return  # already connected
	_connections_data.append({"from": from_id, "to": to_id})
	Notebook.add_timeline_event("Connected: %s <-> %s" % [_card_label(from_id), _card_label(to_id)], "connection")


func _remove_connection(from_id: String, to_id: String) -> void:
	_connections_data = _connections_data.filter(func(c):
		return not ((c["from"] == from_id and c["to"] == to_id) or \
		             (c["from"] == to_id and c["to"] == from_id))
	)
	_draw_all_connections()


func _draw_all_connections() -> void:
	for child in _connections.get_children():
		child.queue_free()

	for conn in _connections_data:
		var from_card: Control = _cards.get(conn["from"], null)
		var to_card: Control = _cards.get(conn["to"], null)
		if from_card == null or to_card == null:
			continue

		var from_center := from_card.position + from_card.size / 2
		var to_center := to_card.position + to_card.size / 2

		var line := Line2D.new()
		line.width = 2.0
		line.default_color = Color(0.85, 0.2, 0.15, 0.7)  # red string
		line.add_point(from_center)
		line.add_point(to_center)
		_connections.add_child(line)


func _highlight_card(card_id: String, highlight: bool) -> void:
	var card: Control = _cards.get(card_id, null)
	if card == null:
		return
	var style: StyleBoxFlat = card.get_theme_stylebox("panel") as StyleBoxFlat
	if style == null:
		return
	if highlight:
		style.border_color = Color(1.0, 0.3, 0.2, 1.0)  # bright red
		style.set_border_width_all(3)
	else:
		# Restore original color
		if card_id.begins_with("suspect"):
			style.border_color = Color(0.7, 0.4, 0.2, 0.8)
		else:
			style.border_color = Color(0.55, 0.45, 0.25, 0.8)
		style.set_border_width_all(2)


func _card_label(card_id: String) -> String:
	if card_id.begins_with("suspect_"):
		var sid: String = card_id.substr(8)
		return CaseData.SUSPECTS[sid]["name"] if CaseData.SUSPECTS.has(sid) else sid
	elif card_id.begins_with("clue_"):
		var clue_id: String = card_id.substr(5)
		if _notebook != null:
			for c in _notebook.clues:
				if c["clue_id"] == clue_id:
					return c["title"]
		return clue_id
	return card_id


# ─── THEORY ───────────────────────────────────────────────────────────────────

func _get_theory() -> String:
	if _notebook != null:
		for n in _notebook.notes:
			if n.get("id", "").begins_with("theory_"):
				return n["text"]
	return ""


func _save_theory() -> void:
	var text: String = _theory_input.text.strip_edges()
	if _notebook == null:
		return
	# Remove old theory note
	_notebook.notes = _notebook.notes.filter(func(n): return not n.get("id", "").begins_with("theory_"))
	# Add new one if non-empty
	if not text.is_empty():
		_notebook.notes.append({
			"id": "theory_main",
			"text": text,
			"created_at": Scheduler.get_time_string(),
			"created_day": Scheduler.game_day,
			"clue_id": "",
		})
		_notebook._save()


# ─── SAVE/LOAD BOARD STATE ───────────────────────────────────────────────────

func _save_to_notebook() -> void:
	if _notebook == null:
		return
	_save_theory()
	# Save connections
	_notebook.set_meta("evidence_connections", _connections_data.duplicate(true))
	_notebook.set_meta("evidence_card_positions", _card_positions.duplicate(true))
	_notebook._save()


func _load_from_notebook() -> void:
	if _notebook == null:
		return
	_connections_data.clear()
	_card_positions.clear()
	var conns_variant: Variant = _notebook.get_meta("evidence_connections", [])
	if conns_variant is Array:
		for c in conns_variant:
			if c is Dictionary:
				_connections_data.append(c)
	var positions_variant: Variant = _notebook.get_meta("evidence_card_positions", {})
	if positions_variant is Dictionary:
		for k in positions_variant:
			_card_positions[k] = positions_variant[k]


# ─── BOARD INPUT ──────────────────────────────────────────────────────────────

func _on_board_input(event: InputEvent) -> void:
	# Middle-click to remove connections
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_MIDDLE:
			# Remove connection closest to mouse
			var mouse_pos: Vector2 = _board.get_global_mouse_position()
			var closest_idx := -1
			var closest_dist := 30.0  # threshold
			for i in range(_connections_data.size()):
				var conn: Dictionary = _connections_data[i]
				var from_card: Control = _cards.get(conn["from"], null)
				var to_card: Control = _cards.get(conn["to"], null)
				if from_card == null or to_card == null:
					continue
				var from_center := from_card.position + from_card.size / 2
				var to_center := to_card.position + to_card.size / 2
				var mid := (from_center + to_center) / 2
				var dist: float = mouse_pos.distance_to(mid)
				if dist < closest_dist:
					closest_dist = dist
					closest_idx = i
			if closest_idx >= 0:
				var removed: Dictionary = _connections_data[closest_idx]
				_connections_data.remove_at(closest_idx)
				Notebook.add_timeline_event("Disconnected: %s <-> %s" % [
					_card_label(removed["from"]), _card_label(removed["to"])], "connection")
				_draw_all_connections()
