extends Node
class_name RoomNpcPresence

## NLT-style per-room NPC presence for single-room interiors (J06 pivot).
##
## In the whole-floor dorm scene every NPC is simulated at once on a shared
## navmesh. Single-room scenes instead show only the people whose schedule puts
## them in THIS room right now: NPCs appear at standing spots inside the room,
## idle there (behavior tree: current_room == schedule target), and vanish when
## their schedule moves them elsewhere. No cross-room pathfinding happens here,
## so a resident can never walk across a drawn wall.
##
## The host location node must expose `npcs: Array` (plus `detective`) and should
## attach this helper before main._bind_location runs (i.e. in its own _ready).

const NPC_SCENE := preload("res://scenes/npcs/npc.tscn")

var host: Node2D = null
var schedule_rooms: PackedStringArray = PackedStringArray()
var spots: Array = []
var _by_id: Dictionary = {}
var _profiles: Array = []


func setup(host_node: Node2D, room_ids: Array, stand_spots: Array) -> void:
	host = host_node
	schedule_rooms = PackedStringArray()
	for r in room_ids:
		schedule_rooms.append(str(r))
	spots = stand_spots.duplicate()
	if _profiles.is_empty():
		_profiles = NpcProfileFactory.create_all_profiles()


func _ready() -> void:
	if host == null:
		host = get_parent() as Node2D
	if not Scheduler.time_changed.is_connected(_on_time_changed):
		Scheduler.time_changed.connect(_on_time_changed)
	_refresh()


func _on_time_changed(_hour: float, _minute: int, _day: int) -> void:
	_refresh()


func present_ids() -> Array:
	return _by_id.keys()


func _refresh() -> void:
	if host == null or not is_instance_valid(host):
		return
	var npc_list = host.get("npcs")
	if not (npc_list is Array):
		return
	var hour := Scheduler.get_hour()
	var desired := {}
	for p in _profiles:
		if p.schedule == null:
			continue
		var entry = p.schedule.get_entry_for_hour(hour)
		if entry != null and schedule_rooms.has(str(entry.target_room)):
			desired[p.npc_id] = {"profile": p, "room": str(entry.target_room), "activity": str(entry.activity)}

	for id in _by_id.keys():
		if not desired.has(id):
			var gone = _by_id[id]
			_by_id.erase(id)
			if is_instance_valid(gone):
				var idx: int = npc_list.find(gone)
				if idx >= 0:
					npc_list.remove_at(idx)
				gone.queue_free()

	for id in desired.keys():
		var d: Dictionary = desired[id]
		if _by_id.has(id) and is_instance_valid(_by_id[id]):
			var ex = _by_id[id]
			ex.current_room = d["room"]
			ex.current_activity = d["activity"]
			continue
		_spawn_one(d, npc_list)

	_place_all()


func _spawn_one(d: Dictionary, npc_list: Array) -> void:
	var p = d["profile"]
	var room: String = str(d["room"])
	var npc = NPC_SCENE.instantiate()
	npc.profile = p
	host.add_child(npc)
	var markers := {}
	var marker := Marker2D.new()
	marker.position = _spot_for(int(_by_id.size()))
	host.add_child(marker)
	markers[room] = marker
	npc.setup(p, markers, npc_list)
	npc.current_room = room
	npc.current_activity = str(d["activity"])
	var tree = npc.get_node_or_null("BehaviorTree")
	if tree != null:
		tree.get_blackboard().set_value("schedule_target_room", room)
	npc.global_position = marker.global_position
	var lbl = npc.get_node_or_null("Label")
	if lbl is CanvasItem:
		(lbl as CanvasItem).visible = false
	_add_talk_area(npc)
	_by_id[p.npc_id] = npc
	npc_list.append(npc)
	_bind_late_npc(npc)
	_style_sprite(npc)


func _spot_for(index: int) -> Vector2:
	if spots.is_empty():
		return Vector2(96, 100)
	var p = spots[index % spots.size()]
	if p is Vector2:
		return p
	return Vector2(float(p[0]), float(p[1]))


func _place_all() -> void:
	var i := 0
	for id in _by_id.keys():
		var npc = _by_id[id]
		if is_instance_valid(npc):
			npc.global_position = _spot_for(i)
		i += 1


func _add_talk_area(npc: Node) -> void:
	var talk := NpcInteractable.new()
	talk.npc_name = npc.display_name
	talk.npc_id = npc.npc_id
	var shape := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	# 12 px (not 18): talk target enters range at 40 + 12 = 52 logical units so
	# residents only prompt [F] when actually nearby in wider single rooms.
	circle.radius = 12.0
	shape.shape = circle
	talk.add_child(shape)
	npc.add_child(talk)


## Spawns after the location was bound (time changes) still need their talk
## signals connected; find Main by its talk handler rather than by node path.
func _bind_late_npc(npc: Node) -> void:
	var main: Node = null
	for ch in get_tree().root.get_children():
		if ch.has_method("_on_talk_requested") and ch.has_method("_on_npc_approached"):
			main = ch
			break
	if main == null:
		return
	for ch in npc.get_children():
		if ch is NpcInteractable:
			if not ch.talk_requested.is_connected(main._on_talk_requested):
				ch.talk_requested.connect(main._on_talk_requested)
			if not ch.talk_requested.is_connected(main._on_npc_approached):
				ch.talk_requested.connect(main._on_npc_approached)
	var area := npc.get_node_or_null("ClickArea") as Area2D
	if area != null:
		area.input_pickable = true
		if not area.input_event.is_connected(main._on_npc_input):
			area.input_event.connect(main._on_npc_input.bind(npc))


func _style_sprite(npc: Node) -> void:
	var spr := npc.get_node_or_null("Sprite") as Node2D
	if spr == null:
		return
	var det = host.get("detective")
	var z := 3.4
	if det is Node:
		var cam := (det as Node).get_node_or_null("Camera2D") as Camera2D
		if cam != null:
			z = maxf(cam.zoom.x, 0.01)
	var s := 96.0 / (32.0 * z)
	spr.scale = Vector2(s, s)
	spr.position = Vector2(0.0, -16.0 * s)


func _process(_delta: float) -> void:
	if host == null or not is_instance_valid(host) or _by_id.is_empty():
		return
	# Keep resident sprites at the same apparent height as the detective when
	# the room camera zoom changes (zoom is applied after the scene's _ready).
	for id in _by_id.keys():
		var npc = _by_id[id]
		if is_instance_valid(npc):
			_style_sprite(npc)
