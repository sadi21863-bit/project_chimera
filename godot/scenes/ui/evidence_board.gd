extends CanvasLayer

## Evidence Board — visual deduction workspace with draggable cards and red-string connections.
## Styled as a dark cork pinboard with dossier-style cards using the rendered cast busts.

signal close_requested

const CARD_WIDTH := 208
const CARD_HEIGHT := 104
const SUSPECT_CARD_HEIGHT := 116
const BOARD_SIZE := Vector2(2400, 1600)

const PORTRAIT_DIR := "res://assets/2d/portraits/"
const SVG_PORTRAIT_DIR := "res://assets/ui/portraits/"

const ROLE_BY_SUSPECT := {
	"alex": "Resident Advisor",
	"jordan": "Theatre Student",
	"sam": "Computer Science Student",
	"riley": "Pre-Med Student",
	"morgan": "Track Athlete",
	"casey": "Art Student",
	"dean": "Campus Security",
}

const COL_PARCHMENT := Color(0.93, 0.9, 0.81)
const COL_BRASS := Color(0.77, 0.64, 0.376)
const COL_MUTED := Color(0.67, 0.62, 0.52)
const SUSPECT_BORDER := Color(0.84, 0.58, 0.32, 0.9)
const CLUE_BORDER := Color(0.77, 0.64, 0.376, 0.9)
const CONNECT_HIGHLIGHT := Color(1.0, 0.32, 0.24, 1.0)
const STRING_COLOR := Color(0.86, 0.22, 0.17, 0.85)
const HINT_DEFAULT := "Drag cards to arrange. Right-click two cards to draw a red-string connection. Middle-click a connection to remove it. Press B to close."

@onready var _board: Control = $Panel/VBox/BoardScroll/Board
@onready var _connections: Node2D = $Panel/VBox/BoardScroll/Board/Connections
@onready var _cards_container: Control = $Panel/VBox/BoardScroll/Board/Cards
@onready var _board_texture: TextureRect = $Panel/VBox/BoardScroll/Board/BoardTexture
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
	_ensure_pinboard_texture()


func open() -> void:
	visible = true
	_ensure_pinboard_texture()
	_load_from_notebook()
	_rebuild_board()
	_theory_input.text = _get_theory()
	_hint_label.text = HINT_DEFAULT


func set_open(open: bool) -> void:
	if open:
		open()
	else:
		visible = false


func _on_close() -> void:
	_save_to_notebook()
	visible = false
	close_requested.emit()


# ─── PINBOARD BACKGROUND ──────────────────────────────────────────────────────

func _ensure_pinboard_texture() -> void:
	if _board_texture == null or _board_texture.texture != null:
		return
	# Deterministic cork-grain tile generated in code (no external art needed).
	var rng := RandomNumberGenerator.new()
	rng.seed = 0xC0AE
	var img := Image.create(64, 64, false, Image.FORMAT_RGBA8)
	for y in range(64):
		for x in range(64):
			var n := rng.randf()
			var col: Color
			if n > 0.86:
				col = Color(0.34, 0.25, 0.17, 0.55)  # light cork fleck
			elif n < 0.12:
				col = Color(0.12, 0.085, 0.06, 0.55)  # dark pore
			else:
				var v := (n - 0.5) * 0.05
				col = Color(0.22 + v, 0.16 + v * 0.8, 0.11 + v * 0.5, 0.55)
			img.set_pixel(x, y, col)
	_board_texture.texture = ImageTexture.create_from_image(img)


# ─── BOARD REBUILD ────────────────────────────────────────────────────────────

func _rebuild_board() -> void:
	_clear_board()
	_place_suspect_cards()
	_place_clue_cards()
	_draw_all_connections()


func _clear_board() -> void:
	for child in _cards_container.get_children():
		_cards_container.remove_child(child)
		child.queue_free()
	for child in _connections.get_children():
		_connections.remove_child(child)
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
		x += CARD_WIDTH + 28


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
		if x > 1150:
			x = 40.0
			y += CARD_HEIGHT + 28


func _make_suspect_card(suspect_id: String, info: Dictionary) -> PanelContainer:
	var card := PanelContainer.new()
	card.name = "Suspect_%s" % suspect_id
	card.custom_minimum_size = Vector2(CARD_WIDTH, SUSPECT_CARD_HEIGHT)
	card.mouse_filter = Control.MOUSE_FILTER_STOP

	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.13, 0.105, 0.085, 0.97)
	style.border_color = SUSPECT_BORDER  # amber/brass border for suspects
	style.set_border_width_all(2)
	style.set_corner_radius_all(8)
	style.set_content_margin_all(8)
	style.shadow_color = Color(0, 0, 0, 0.45)
	style.shadow_size = 6
	card.add_theme_stylebox_override("panel", style)

	var row := HBoxContainer.new()
	row.name = "Row"
	row.add_theme_constant_override("separation", 8)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var portrait_frame := PanelContainer.new()
	portrait_frame.name = "PortraitFrame"
	portrait_frame.custom_minimum_size = Vector2(62, 62)
	portrait_frame.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	portrait_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var frame_style := StyleBoxFlat.new()
	frame_style.bg_color = Color(0.07, 0.06, 0.05, 0.96)
	frame_style.border_color = Color(0.77, 0.64, 0.376, 0.75)
	frame_style.set_border_width_all(1)
	frame_style.set_corner_radius_all(4)
	frame_style.set_content_margin_all(3)
	portrait_frame.add_theme_stylebox_override("panel", frame_style)
	portrait_frame.add_child(_make_card_portrait(suspect_id))
	row.add_child(portrait_frame)

	var vbox := VBoxContainer.new()
	vbox.name = "Info"
	vbox.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	vbox.add_theme_constant_override("separation", 1)
	vbox.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var name_lbl := Label.new()
	name_lbl.name = "NameLabel"
	name_lbl.text = str(info.get("name", suspect_id))
	name_lbl.add_theme_color_override("font_color", Color(0.96, 0.87, 0.68))
	name_lbl.add_theme_font_size_override("font_size", 16)
	name_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(name_lbl)

	var role_lbl := Label.new()
	role_lbl.name = "RoleLabel"
	role_lbl.text = str(ROLE_BY_SUSPECT.get(suspect_id, "Crestwood Hall Resident"))
	role_lbl.theme_type_variation = "Small"
	role_lbl.add_theme_font_size_override("font_size", 11)
	role_lbl.add_theme_color_override("font_color", COL_BRASS)
	role_lbl.clip_text = true
	role_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(role_lbl)

	var strength: int = CaseFile.case_strength(suspect_id)
	var threshold: int = info["threshold"]
	var status_lbl := Label.new()
	status_lbl.name = "EvidenceLabel"
	status_lbl.text = "%d/%d evidence" % [strength, threshold]
	status_lbl.theme_type_variation = "Small"
	status_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(status_lbl)

	var standing_val: float = Standing.get_standing(suspect_id)
	var stand_lbl := Label.new()
	stand_lbl.name = "TrustLabel"
	stand_lbl.text = "Trust: %.0f%%" % (standing_val * 100)
	stand_lbl.theme_type_variation = "Small"
	stand_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(stand_lbl)

	row.add_child(vbox)
	card.add_child(row)

	# Make draggable
	_setup_drag(card, "suspect_%s" % suspect_id)
	# Make connectable (right-click to start connection)
	card.gui_input.connect(_on_card_input.bind("suspect_%s" % suspect_id))

	return card


func _make_card_portrait(suspect_id: String) -> Control:
	var tex := _load_portrait_texture(suspect_id)
	if tex != null:
		var rect := TextureRect.new()
		rect.name = "Portrait"
		rect.texture = tex
		rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		rect.custom_minimum_size = Vector2(54, 54)
		rect.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
		return rect
	# Missing render/SVG: grayscale initial fallback keeps the card readable.
	var fallback := Label.new()
	fallback.name = "Portrait"
	fallback.text = suspect_id.left(1).to_upper() if not suspect_id.is_empty() else "?"
	fallback.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	fallback.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	fallback.custom_minimum_size = Vector2(54, 54)
	fallback.add_theme_font_size_override("font_size", 24)
	fallback.add_theme_color_override("font_color", Color(0.72, 0.72, 0.72))
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.2, 0.2, 0.2, 0.95)
	style.set_corner_radius_all(3)
	fallback.add_theme_stylebox_override("normal", style)
	fallback.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return fallback


func _load_portrait_texture(suspect_id: String) -> Texture2D:
	if suspect_id.is_empty():
		return null
	var bust_path := PORTRAIT_DIR + suspect_id + "_bust_neutral.png"
	if ResourceLoader.exists(bust_path):
		var bust := load(bust_path)
		if bust is Texture2D:
			return bust
	var svg_path := SVG_PORTRAIT_DIR + suspect_id + ".svg"
	if ResourceLoader.exists(svg_path):
		var svg := load(svg_path)
		if svg is Texture2D:
			return svg
	return null


func _make_clue_card(clue: Dictionary) -> PanelContainer:
	var card := PanelContainer.new()
	card.name = "Clue_%s" % clue["clue_id"]
	card.custom_minimum_size = Vector2(CARD_WIDTH, CARD_HEIGHT)
	card.mouse_filter = Control.MOUSE_FILTER_STOP

	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.12, 0.105, 0.085, 0.97)
	style.border_color = CLUE_BORDER  # brass/gold border for clues
	style.set_border_width_all(2)
	style.set_corner_radius_all(8)
	style.set_content_margin_all(8)
	style.shadow_color = Color(0, 0, 0, 0.45)
	style.shadow_size = 6
	card.add_theme_stylebox_override("panel", style)

	var vbox := VBoxContainer.new()
	vbox.name = "Body"
	vbox.add_theme_constant_override("separation", 2)
	vbox.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var head := HBoxContainer.new()
	head.add_theme_constant_override("separation", 4)
	head.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var room_lbl := Label.new()
	room_lbl.name = "RoomLabel"
	room_lbl.text = str(clue.get("room", "")).replace("_", " ").capitalize()
	room_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	room_lbl.theme_type_variation = "Small"
	room_lbl.add_theme_font_size_override("font_size", 11)
	room_lbl.add_theme_color_override("font_color", COL_MUTED)
	room_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	head.add_child(room_lbl)

	var quality_name := _clue_quality_name(str(clue["clue_id"]))
	var quality_lbl := _make_quality_pill(quality_name)
	quality_lbl.name = "QualityLabel"
	head.add_child(quality_lbl)
	vbox.add_child(head)

	var title_lbl := Label.new()
	title_lbl.name = "TitleLabel"
	title_lbl.text = str(clue.get("title", clue["clue_id"]))
	title_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	title_lbl.size_flags_vertical = Control.SIZE_EXPAND_FILL
	title_lbl.add_theme_font_size_override("font_size", 15)
	title_lbl.add_theme_color_override("font_color", COL_PARCHMENT)
	title_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(title_lbl)

	var impl_names: Array[String] = []
	for sid in clue.get("implicates", []):
		if CaseData.SUSPECTS.has(sid):
			impl_names.append(CaseData.SUSPECTS[sid]["name"])
	if impl_names.size() > 0:
		var impl_lbl := Label.new()
		impl_lbl.name = "ImplicatesLabel"
		impl_lbl.text = "-> %s" % ", ".join(impl_names)
		impl_lbl.theme_type_variation = "Small"
		impl_lbl.add_theme_font_size_override("font_size", 11)
		impl_lbl.add_theme_color_override("font_color", Color(0.84, 0.55, 0.34))
		impl_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
		vbox.add_child(impl_lbl)

	card.add_child(vbox)

	# Make draggable
	_setup_drag(card, "clue_%s" % clue["clue_id"])
	# Make connectable
	card.gui_input.connect(_on_card_input.bind("clue_%s" % clue["clue_id"]))

	return card


func _clue_quality_name(clue_id: String) -> String:
	var eq := get_node_or_null("/root/EvidenceQuality")
	if eq != null and eq.has_method("get_quality_name"):
		return str(eq.get_quality_name(clue_id))
	return "Moderate"


func _make_quality_pill(quality_name: String) -> Label:
	var color: Color
	match quality_name.to_lower():
		"weak":
			color = Color(0.62, 0.58, 0.52)
		"strong":
			color = Color(0.86, 0.56, 0.30)
		"definitive":
			color = Color(0.86, 0.35, 0.32)
		_:
			color = COL_BRASS
	var lbl := Label.new()
	lbl.text = quality_name.to_upper()
	lbl.add_theme_font_size_override("font_size", 10)
	lbl.add_theme_color_override("font_color", color.lightened(0.35))
	var style := StyleBoxFlat.new()
	style.bg_color = Color(color.r, color.g, color.b, 0.22)
	style.border_color = Color(color.r, color.g, color.b, 0.85)
	style.set_border_width_all(1)
	style.set_corner_radius_all(8)
	style.content_margin_left = 6.0
	style.content_margin_right = 6.0
	style.content_margin_top = 1.0
	style.content_margin_bottom = 1.0
	lbl.add_theme_stylebox_override("normal", style)
	lbl.size_flags_horizontal = Control.SIZE_SHRINK_END
	lbl.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return lbl


# ─── DRAG ─────────────────────────────────────────────────────────────────────

func _setup_drag(card: Control, card_id: String) -> void:
	card.gui_input.connect(func(event: InputEvent):
		if event is InputEventMouseButton:
			if event.button_index == MOUSE_BUTTON_LEFT:
				if event.pressed:
					_dragging_card = card
					_drag_offset = card.position - _board.get_global_mouse_position()
					card.z_index = 10
				elif _dragging_card == card:
					_card_positions[card_id] = card.position
					_dragging_card = null
					card.z_index = 0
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
				_hint_label.text = HINT_DEFAULT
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
		_connections.remove_child(child)
		child.queue_free()

	for conn in _connections_data:
		var from_card: Control = _cards.get(conn["from"], null)
		var to_card: Control = _cards.get(conn["to"], null)
		if from_card == null or to_card == null:
			continue

		var from_center := from_card.position + from_card.size / 2
		var to_center := to_card.position + to_card.size / 2

		# Red string with a gentle sag between the pinned cards.
		var line := Line2D.new()
		line.width = 3.0
		line.default_color = STRING_COLOR
		line.antialiased = true
		var dist := from_center.distance_to(to_center)
		var sag := clampf(dist * 0.06, 4.0, 24.0)
		var segments := 12
		for i in range(segments + 1):
			var t := float(i) / float(segments)
			var p := from_center.lerp(to_center, t)
			p.y += sin(t * PI) * sag
			line.add_point(p)
		_connections.add_child(line)


func _highlight_card(card_id: String, highlight: bool) -> void:
	var card: Control = _cards.get(card_id, null)
	if card == null:
		return
	var style: StyleBoxFlat = card.get_theme_stylebox("panel") as StyleBoxFlat
	if style == null:
		return
	if highlight:
		style.border_color = CONNECT_HIGHLIGHT  # bright red
		style.set_border_width_all(3)
	else:
		# Restore original color
		if card_id.begins_with("suspect"):
			style.border_color = SUSPECT_BORDER
		else:
			style.border_color = CLUE_BORDER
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
