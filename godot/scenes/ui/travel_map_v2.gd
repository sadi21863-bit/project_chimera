extends CanvasLayer

## Visual travel map: node-based diagram showing connected locations, travel times, and NPC positions.

signal travel_requested(dest_id: String)

@onready var _dim: ColorRect = $Dim
@onready var _panel: PanelContainer = $Panel
@onready var _close_button: Button = $Panel/VBox/CloseButton
@onready var _map_container: Control = $Panel/VBox/MapContainer
@onready var _tooltip: Label = $Panel/VBox/Tooltip
@onready var _legend: HBoxContainer = $Panel/VBox/Legend

var _nodes: Dictionary = {}
var _connections: Array = []
var _npc_dots: Dictionary = {}
var _hovered_node: String = ""
var _lm: Node = null

const MAP_POSITIONS := {
	"dorm": Vector2(0.5, 0.45),
	"campus": Vector2(0.5, 0.15),
	"detective_room": Vector2(0.2, 0.45),
	"police_station": Vector2(0.15, 0.7),
	"university": Vector2(0.85, 0.7),
	"courtyard": Vector2(0.7, 0.45),
	"server_room": Vector2(0.5, 0.65),
	"library": Vector2(0.3, 0.85),
	"hospital": Vector2(0.1, 0.9),
	"bar": Vector2(0.9, 0.9),
	"bedroom_1": Vector2(0.35, 0.3),
	"bedroom_2": Vector2(0.35, 0.55),
	"bedroom_3": Vector2(0.65, 0.3),
	"bedroom_4": Vector2(0.65, 0.55),
	"bedroom_5": Vector2(0.4, 0.35),
	"bedroom_6": Vector2(0.6, 0.35),
	"daniel_room": Vector2(0.5, 0.35),
}

const CONNECTIONS := [
	["dorm", "campus", 0],
	["dorm", "detective_room", 1],
	["dorm", "police_station", 1],
	["dorm", "university", 1],
	["dorm", "courtyard", 0],
	["dorm", "server_room", 0],
	["dorm", "bedroom_1", 0],
	["dorm", "bedroom_2", 0],
	["dorm", "bedroom_3", 0],
	["dorm", "bedroom_4", 0],
	["dorm", "bedroom_5", 0],
	["dorm", "bedroom_6", 0],
	["dorm", "daniel_room", 0],
	["campus", "university", 1],
	["campus", "courtyard", 0],
	["police_station", "library", 1],
	["university", "library", 1],
	["university", "bar", 1],
	["library", "hospital", 2],
]


func _ready() -> void:
	_close_button.pressed.connect(close)
	visible = false


func _get_lm() -> Node:
	if _lm == null:
		_lm = get_node_or_null("/root/LocationManager")
	return _lm


func open() -> void:
	_clear_map()
	_build_connections()
	_build_nodes()
	_build_npc_dots()
	visible = true


func close() -> void:
	visible = false


func _clear_map() -> void:
	for child in _map_container.get_children():
		child.queue_free()
	_nodes.clear()
	_connections.clear()
	_npc_dots.clear()


func _build_connections() -> void:
	for conn in CONNECTIONS:
		var from_id: String = conn[0]
		var to_id: String = conn[1]
		var travel_time: int = conn[2]
		if not MAP_POSITIONS.has(from_id) or not MAP_POSITIONS.has(to_id):
			continue
		var from_pos: Vector2 = MAP_POSITIONS[from_id] * _map_container.size
		var to_pos: Vector2 = MAP_POSITIONS[to_id] * _map_container.size
		var line := Line2D.new()
		line.points = PackedVector2Array([from_pos, to_pos])
		line.width = 2.0
		line.default_color = Color(0.4, 0.4, 0.5)
		_map_container.add_child(line)
		_connections.append({"from": from_id, "to": to_id, "travel_time": travel_time})


func _build_nodes() -> void:
	var lm := _get_lm()
	if lm == null:
		return
	var locs = lm.get("LOCATIONS")
	if locs == null or not locs is Dictionary:
		return
	for loc_id in locs:
		if not MAP_POSITIONS.has(loc_id):
			continue
		var pos: Vector2 = MAP_POSITIONS[loc_id] * _map_container.size
		var map_node := _create_map_node(loc_id, pos)
		_map_container.add_child(map_node)
		_nodes[loc_id] = map_node


func _create_map_node(loc_id: String, pos: Vector2) -> Control:
	var lm := _get_lm()
	var container := VBoxContainer.new()
	container.position = pos - Vector2(40, 30)
	container.size = Vector2(80, 60)
	container.alignment = BoxContainer.ALIGNMENT_CENTER

	var circle := ColorRect.new()
	circle.custom_minimum_size = Vector2(24, 24)
	circle.size = Vector2(24, 24)
	circle.anchor_left = 0.5
	circle.anchor_right = 0.5
	circle.offset_left = -12
	circle.offset_right = 12

	var current_id := "dorm"
	var visited := {}
	if lm != null:
		var cid = lm.get("current_id")
		if cid != null:
			current_id = str(cid)
		if bool(lm.call("is_outdoor", current_id)):
			current_id = "campus"
		var v = lm.get("visited")
		if v != null and v is Dictionary:
			visited = v

	var is_current: bool = (loc_id == current_id) or (current_id == "lobby" and loc_id == "dorm")
	var is_visited: bool = visited.has(loc_id)

	if is_current:
		circle.color = Color(0.2, 0.9, 0.3)
	elif is_visited:
		circle.color = Color(0.3, 0.6, 0.9)
	else:
		circle.color = Color(0.5, 0.5, 0.5)

	container.add_child(circle)

	var label := Label.new()
	var loc_name := loc_id
	if lm != null:
		var result = lm.call("location_name", loc_id)
		if result != null:
			loc_name = str(result)
	label.text = loc_name
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.theme_type_variation = "Small"
	if is_current:
		label.add_theme_color_override("font_color", Color(0.2, 0.9, 0.3))
	elif not is_visited:
		label.add_theme_color_override("font_color", Color(0.6, 0.6, 0.6))
	container.add_child(label)

	var btn := Button.new()
	btn.flat = true
	btn.modulate.a = 0.01
	btn.size = Vector2(80, 60)
	# Outdoor destinations (campus / courtyard) are clickable like any other
	# location: the map is an alternative to walking through the dorm's doors.
	btn.pressed.connect(_on_node_clicked.bind(loc_id))
	btn.mouse_entered.connect(_on_node_hover.bind(loc_id))
	btn.mouse_exited.connect(_on_node_unhover)
	container.add_child(btn)

	return container


func _build_npc_dots() -> void:
	for dot in _npc_dots.values():
		if is_instance_valid(dot):
			dot.queue_free()
	_npc_dots.clear()

	var main := get_tree().current_scene
	if main == null:
		return
	var loc = main.get("_location")
	if loc == null:
		return
	var npcs = loc.get("npcs")
	if npcs == null or not npcs is Array:
		return
	for npc in npcs:
		if npc == null or not npc.has_method("get"):
			continue
		var room = npc.get("current_room")
		if room == null:
			room = "dorm"
		room = str(room)
		if not MAP_POSITIONS.has(room):
			room = "dorm"
		var pos: Vector2 = MAP_POSITIONS[room] * _map_container.size
		var dot := ColorRect.new()
		dot.custom_minimum_size = Vector2(8, 8)
		dot.size = Vector2(8, 8)
		dot.position = pos + Vector2(10, -5)
		var profile = npc.get("profile")
		if profile != null:
			var c = profile.get("color")
			dot.color = c if c != null else Color.WHITE
		else:
			dot.color = Color.WHITE
		_map_container.add_child(dot)
		var npc_id = npc.get("npc_id")
		if npc_id != null:
			_npc_dots[str(npc_id)] = dot


func _on_node_clicked(loc_id: String) -> void:
	var lm := _get_lm()
	if lm == null:
		return
	var current_id = lm.get("current_id")
	if current_id != null:
		var cur := str(current_id)
		if loc_id == cur or (cur == "lobby" and loc_id == "dorm"):
			return
	travel_requested.emit(loc_id)
	close()


func _on_node_hover(loc_id: String) -> void:
	var lm := _get_lm()
	_hovered_node = loc_id
	var loc_name := loc_id
	var current_id := ""
	var travel_time := 0
	if lm != null:
		var result = lm.call("location_name", loc_id)
		if result != null:
			loc_name = str(result)
		var cid = lm.get("current_id")
		if cid != null:
			current_id = str(cid)
		travel_time = _get_travel_time(current_id, loc_id)
	var is_current: bool = (loc_id == current_id)
	var time_text: String = "" if travel_time == 0 else " (%dh travel)" % travel_time
	var status: String = " [HERE]" if is_current else ""
	_tooltip.text = "%s%s%s" % [loc_name, status, time_text]
	_tooltip.add_theme_color_override("font_color", Color.WHITE)


func _on_node_unhover() -> void:
	_hovered_node = ""
	_tooltip.text = ""


func _get_travel_time(from_id: String, to_id: String) -> int:
	for conn in _connections:
		if (conn["from"] == from_id and conn["to"] == to_id) or (conn["from"] == to_id and conn["to"] == from_id):
			return conn["travel_time"]
	return 0
