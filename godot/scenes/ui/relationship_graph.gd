extends Control

## Draws NPC nodes with weighted relationship edges inside the observer side card.
## Palette: cream labels with dark outlines, teal for positive ties, crimson for
## negative ties, brass ring for the inspected NPC.

signal node_clicked(npc: DormNpc)

const NODE_RADIUS := 14.0
const CREAM := Color(0.93, 0.9, 0.81, 1.0)
const MUTED := Color(0.67, 0.62, 0.52, 1.0)
const TEAL := Color(0.36, 0.72, 0.68, 1.0)
const CRIMSON := Color(0.82, 0.36, 0.33, 1.0)
const BRASS := Color(0.95, 0.72, 0.38, 1.0)
const INK := Color(0.045, 0.04, 0.035, 0.96)
const LABEL_SIZE := 12
const SCORE_SIZE := 10

var _npcs: Array = []
var _relationships: Array = []
var _node_positions: Dictionary = {}
var _selected_npc_id: String = ""


func setup(npcs: Array) -> void:
	_npcs = npcs
	_layout_nodes()
	queue_redraw()


func update_relationships(rels: Array) -> void:
	_relationships = rels
	queue_redraw()


func set_selected(npc_id: String) -> void:
	if _selected_npc_id == npc_id:
		return
	_selected_npc_id = npc_id
	queue_redraw()


func _layout_nodes() -> void:
	_node_positions.clear()
	if _npcs.is_empty():
		return
	var center := size * 0.5
	# Keep room for the name labels under each node and the selection ring.
	var radius := maxf(12.0, minf(size.x * 0.5 - 62.0, size.y * 0.5 - 34.0))
	for i in range(_npcs.size()):
		var angle := (TAU / _npcs.size()) * i - PI / 2.0
		_node_positions[_npcs[i].npc_id] = center + Vector2(cos(angle), sin(angle)) * radius


func _draw() -> void:
	var font := ThemeDB.fallback_font
	if _npcs.is_empty():
		var hint := "No NPCs to display yet."
		var hint_size := font.get_string_size(hint, HORIZONTAL_ALIGNMENT_LEFT, -1, LABEL_SIZE)
		draw_string(font, (size - Vector2(hint_size.x, -hint_size.y * 0.35)) * 0.5, hint,
			HORIZONTAL_ALIGNMENT_LEFT, -1, LABEL_SIZE, MUTED)
		return
	for rel in _relationships:
		var a: String = str(rel.get("from_npc", ""))
		var b: String = str(rel.get("to_npc", ""))
		if not _node_positions.has(a) or not _node_positions.has(b):
			continue
		var score: float = clampf(float(rel.get("score", 0.0)), -1.0, 1.0)
		var color: Color = TEAL.lerp(CRIMSON, 0.5 - score * 0.5)
		color.a = 0.4 + absf(score) * 0.5
		var from_pos: Vector2 = _node_positions[a]
		var to_pos: Vector2 = _node_positions[b]
		draw_line(from_pos, to_pos, color, 2.0 + absf(score) * 3.0)
		_draw_arrow(from_pos, to_pos, color, absf(score) * 0.3 + 0.1)
		var mid: Vector2 = (from_pos + to_pos) * 0.5
		var label_text: String = "%.1f" % score
		var score_size := font.get_string_size(label_text, HORIZONTAL_ALIGNMENT_LEFT, -1, SCORE_SIZE)
		var score_pos := mid - Vector2(score_size.x * 0.5, -score_size.y * 0.5)
		draw_string(font, score_pos + Vector2(1, 1), label_text, HORIZONTAL_ALIGNMENT_LEFT, -1, SCORE_SIZE, INK)
		draw_string(font, score_pos, label_text, HORIZONTAL_ALIGNMENT_LEFT, -1, SCORE_SIZE, CREAM)

	for npc in _npcs:
		var pos: Vector2 = _node_positions.get(npc.npc_id, Vector2.ZERO)
		if npc.npc_id == _selected_npc_id:
			draw_arc(pos, NODE_RADIUS + 5.0, 0, TAU, 32, BRASS, 2.5, true)
		var fill: Color = npc.profile.color if npc.profile else BRASS
		draw_circle(pos, NODE_RADIUS, fill)
		draw_arc(pos, NODE_RADIUS, 0, TAU, 32, INK, 2.0, true)
		var name_text: String = str(npc.display_name)
		var name_size := font.get_string_size(name_text, HORIZONTAL_ALIGNMENT_LEFT, -1, LABEL_SIZE)
		var name_pos := pos + Vector2(-name_size.x * 0.5, NODE_RADIUS + 16.0)
		# Small ink plate keeps names legible where an edge or score crosses them.
		draw_rect(Rect2(name_pos + Vector2(-4.0, -1.0), name_size + Vector2(8.0, 3.0)),
			Color(0.05, 0.045, 0.04, 0.82), true)
		draw_string(font, name_pos, name_text, HORIZONTAL_ALIGNMENT_LEFT, -1, LABEL_SIZE, CREAM)


func _draw_arrow(from: Vector2, to: Vector2, color: Color, size: float) -> void:
	var dir: Vector2 = (to - from).normalized()
	var arrow_pos: Vector2 = from + dir * (from.distance_to(to) * 0.65)
	var perp: Vector2 = Vector2(-dir.y, dir.x)
	var points: PackedVector2Array = [
		arrow_pos + dir * 6.0,
		arrow_pos - dir * 3.0 + perp * 4.0,
		arrow_pos - dir * 3.0 - perp * 4.0,
	]
	draw_colored_polygon(points, color)


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		var clicked := _hit_test(event.position)
		if clicked != null:
			_selected_npc_id = clicked.npc_id
			queue_redraw()
			node_clicked.emit(clicked)


func _hit_test(pos: Vector2) -> DormNpc:
	for npc in _npcs:
		var node_pos: Vector2 = _node_positions.get(npc.npc_id, Vector2.ZERO)
		if pos.distance_to(node_pos) <= NODE_RADIUS:
			return npc
	return null


func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED:
		_layout_nodes()
		queue_redraw()
