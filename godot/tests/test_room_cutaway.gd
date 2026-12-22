extends SceneTree

## J07 gate: 3D cutaway rooms are wired from docs/room_layouts/<room>.json.
## Checks the baked plant, scene layout sync (exit door / search / spawn),
## diamond wall colliders + convex furniture colliders (physically queried),
## and that real floor positions are clear while furniture/walls block.

const ROOM := "bedroom_1"
const SCENE := "res://scenes/dorm/bedroom_1.tscn"

var _fail := 0


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fail += 1
		print("FAIL: ", msg)


func _initialize() -> void:
	_run()


func _load_layout() -> Dictionary:
	var path := ProjectSettings.globalize_path("res://").path_join("../docs/room_layouts/%s.json" % ROOM)
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return {}
	var parsed = JSON.parse_string(f.get_as_text())
	return parsed if parsed is Dictionary else {}


func _hits(space: PhysicsDirectSpaceState2D, pos: Vector2, radius: float = 12.0) -> Array:
	var q := PhysicsShapeQueryParameters2D.new()
	var c := CircleShape2D.new()
	c.radius = radius
	q.shape = c
	q.collision_mask = 1
	q.transform = Transform2D(0.0, pos)
	return space.intersect_shape(q, 16)


func _run() -> void:
	await create_timer(0.1).timeout
	var layout := _load_layout()
	_check(not layout.is_empty(), "missing docs/room_layouts/%s.json" % ROOM)
	if layout.is_empty():
		quit(1)
		return

	var scene: Node2D = load(SCENE).instantiate()
	root.add_child(scene)
	for i in 12:
		await physics_frame
	await process_frame

	# --- backdrop: baked cutaway plate this room
	var backdrop := scene.get_node_or_null("Backdrop")
	_check(backdrop != null, "Backdrop node missing")
	if backdrop != null:
		_check(str(backdrop.get("plate_key")) == ROOM, "plate_key should be %s" % ROOM)
		var entry: Dictionary = ArchivalBackdrop.ROOM_PLATES.get(ROOM, {})
		_check(bool(entry.get("cutaway", false)), "ROOM_PLATES[%s].cutaway must be true" % ROOM)
		var void_bg := backdrop.get_node_or_null("CutawayVoid") as ColorRect
		_check(void_bg != null, "cutaway backdrop must fill the surround with CutawayVoid charcoal")
		if void_bg != null:
			_check(void_bg.color == Color8(26, 24, 22), "CutawayVoid colour must match the plate base #1a1816")
			_check(void_bg.position.x <= -1000.0 and void_bg.size.x >= 4000.0, "CutawayVoid must cover the room at any zoom")
		_check(str(entry.get("day", "")).ends_with("rooms/%s_day.png" % ROOM), "day plate path " + str(entry.get("day", "")))
		_check(str(entry.get("night", "")).ends_with("rooms/%s_night.png" % ROOM), "night plate path " + str(entry.get("night", "")))
		var day_tex: Texture2D = null
		for ch in backdrop.get_children():
			if ch is Sprite2D and ch.texture != null:
				var sz: Vector2 = ch.texture.get_size()
				_check(absf(sz.x / sz.y - 1.2) < 0.01, "plate aspect must be 1.2 (got %s)" % str(sz))
				if sz.x >= 1440.0:
					day_tex = ch.texture
				_check(absf(ch.scale.x - 192.0 / sz.x) < 0.0005, "plate cover scale mismatch: %s" % str(ch.scale))
		_check(day_tex != null, "final plates should be 1440x1200")

	# --- no flat legacy furniture / sprite props on a baked cutaway
	_check(scene.find_children("Prop_*", "Sprite2D", true, false).is_empty(), "baked cutaway must not add sprite props")
	var legacy_visuals := scene.find_children("Visual", "ColorRect", true, false)
	_check(legacy_visuals.is_empty(), "legacy ColorRect furniture visuals should be gone")

	# --- exit door / search / spawn positions match the layout JSON
	var ex: Dictionary = layout["exit"]
	var exit_door := scene.get_node_or_null(str(ex.get("node", "ExitDoor"))) as DoorTrigger
	_check(exit_door != null, "ExitDoor missing")
	if exit_door != null:
		_check(exit_door.position.distance_to(Vector2(ex["pos_logical"][0], ex["pos_logical"][1])) < 0.1,
			"ExitDoor at %s, layout says %s" % [str(exit_door.position), str(ex["pos_logical"])])
		_check(exit_door.dest_id == str(ex["dest_id"]), "ExitDoor dest_id " + exit_door.dest_id)
		_check(exit_door.get_prompt() == "Go to the hallway", "ExitDoor prompt: " + exit_door.get_prompt())

	var spawn_pos := Vector2(layout["spawn"]["pos_logical"][0], layout["spawn"]["pos_logical"][1])
	var spawn := scene.get_node_or_null("PlayerSpawn") as Marker2D
	_check(spawn != null and spawn.position.distance_to(spawn_pos) < 0.1, "PlayerSpawn not at layout spawn")
	var det := scene.get("detective") as Node2D
	_check(det != null and det.global_position.distance_to(spawn_pos) < 1.0, "detective did not spawn at layout spawn")

	for pid in layout["search_points"].keys():
		var want: Array = layout["search_points"][pid]["pos_logical"]
		var found := false
		for ch in scene.find_children("*", "Area2D", true, false):
			if ch is SearchPoint and ch.point_id == str(pid):
				found = true
				_check(ch.global_position.distance_to(Vector2(want[0], want[1])) < 0.2,
					"search point %s at %s, layout says %s" % [pid, str(ch.position), str(want)])
		_check(found, "missing SearchPoint " + str(pid))

	# --- wall colliders: four rotated rectangles along the floor diamond
	var walls := scene.get_node_or_null("Walls")
	_check(walls != null, "Walls missing")
	var wall_shapes := {}
	if walls != null:
		for ch in walls.get_children():
			if ch is CollisionShape2D:
				var rs := ch.shape as RectangleShape2D
				_check(rs != null, "wall %s must be a RectangleShape2D" % ch.name)
				if rs != null:
					wall_shapes[str(ch.name)] = {"pos": ch.position, "rot": ch.rotation, "size": rs.size}
		_check(wall_shapes.size() == 4, "expected 4 wall colliders, got %d" % wall_shapes.size())
		var vis := 0
		for ch in walls.get_children():
			if ch is ColorRect:
				vis += 1
		_check(vis == 4, "expected 4 hidden ColorRect visuals on Walls (cover-fit rect), got %d" % vis)
	for w in layout["walls"]:
		var got: Dictionary = wall_shapes.get(str(w["name"]), {})
		_check(not got.is_empty(), "wall collider missing: " + str(w["name"]))
		if not got.is_empty():
			_check((got["pos"] as Vector2).distance_to(Vector2(w["center"][0], w["center"][1])) < 0.05, "wall %s centre mismatch" % w["name"])
			_check(absf(wrapf(got["rot"] - deg_to_rad(float(w["angle_deg"])), -PI, PI)) < 0.002, "wall %s angle mismatch" % w["name"])
			_check(absf((got["size"] as Vector2).x - float(w["length"])) < 0.05, "wall %s length mismatch" % w["name"])

	# --- furniture colliders: convex polygons matching the layout
	var furniture := scene.get_node_or_null("Furniture")
	_check(furniture != null, "Furniture container missing")
	var col_nodes := {}
	if furniture != null:
		for ch in furniture.get_children():
			if ch is StaticBody2D:
				col_nodes[str(ch.name)] = ch
		_check(col_nodes.size() == layout["colliders"].size(), "collider count %d != layout %d" % [col_nodes.size(), layout["colliders"].size()])
	for col in layout["colliders"]:
		var body: StaticBody2D = col_nodes.get(str(col["name"]))
		_check(body != null, "furniture collider missing: " + str(col["name"]))
		if body == null:
			continue
		var cs := body.get_node_or_null("CollisionShape2D") as CollisionShape2D
		_check(cs != null and cs.shape is ConvexPolygonShape2D, "%s collider must be ConvexPolygonShape2D" % col["name"])
		if cs != null and cs.shape is ConvexPolygonShape2D:
			var pts: PackedVector2Array = (cs.shape as ConvexPolygonShape2D).points
			_check(pts.size() == col["polygon"].size(), "%s polygon point count" % col["name"])
			if pts.size() == col["polygon"].size():
				for i in pts.size():
					var world_pt: Vector2 = body.position + pts[i]
					var want := Vector2(float(col["polygon"][i][0]), float(col["polygon"][i][1]))
					_check(world_pt.distance_to(want) < 0.05,
						"%s polygon vertex %d mismatch" % [col["name"], i])

	# --- physics sanity: real floor spots clear, furniture/walls block
	var space := scene.get_world_2d().direct_space_state
	_nav_checks(space, spawn_pos, layout)

	scene.queue_free()
	await process_frame
	if _fail == 0:
		print("PASS: test_room_cutaway (%s plate 1440x1200, layout synced, colliders physically verified)" % ROOM)
	else:
		print("FAILED: test_room_cutaway (%d failures)" % _fail)
	quit(_fail)


func _nav_checks(space: PhysicsDirectSpaceState2D, spawn_pos: Vector2, layout: Dictionary) -> void:
	# Free standing spots: spawn, a spot in front of the desk, the doorway approach.
	var free_pts := {
		"spawn": spawn_pos,
		"desk_approach": Vector2(127.5, 102.0),
		"door_approach": Vector2(156.5, 101.5),
	}
	for k in free_pts.keys():
		var hits := _hits(space, free_pts[k])
		_check(hits.is_empty(), "body at %s (%s) should be clear but overlaps %s" % [k, str(free_pts[k]), str(hits)])

	# Blocked spots: bed interior, desk interior, outside the floor diamond.
	var blocked_pts := {
		"bed_inside": Vector2(82.1, 93.0),
		"desk_inside": Vector2(129.6, 78.5),
		"outside_floor": Vector2(96.0, 30.0),
	}
	for k in blocked_pts.keys():
		var hits2 := _hits(space, blocked_pts[k])
		_check(not hits2.is_empty(), "body at %s (%s) should collide with a static collider" % [k, str(blocked_pts[k])])

	# The spawn must be within interaction reach (40 + 20) of the desk search point
	# and clear of the exit trigger, so the room opens on the desk prompt.
	var sp: Array = layout["search_points"]["bedroom_1_desk"]["pos_logical"]
	var ex: Array = layout["exit"]["pos_logical"]
	var d_search := spawn_pos.distance_to(Vector2(sp[0], sp[1]))
	var d_exit := spawn_pos.distance_to(Vector2(ex[0], ex[1]))
	_check(d_search < 60.0, "spawn should be within reach of the desk search point (dist %.1f)" % d_search)
	_check(d_search < d_exit, "desk search should be nearer than the exit at spawn (%.1f vs %.1f)" % [d_search, d_exit])
