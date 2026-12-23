extends SceneTree

## J07+ gate: 3D cutaway bedroom scenes are wired from docs/room_layouts/<room>.json.
## For every cutaway room this checks the baked plates (1440x1200 day/night, cover
## scale), CutawayVoid surround, zero sprite props, ExitDoor/SearchPoints/PlayerSpawn
## sync, diamond wall colliders + convex furniture colliders (geometry + physics
## clearance), and which interactable wins the prompt at key standing spots.

const ROOMS := {
	"bedroom_1": {
		"scene": "res://scenes/dorm/bedroom_1.tscn",
		"free": {
			"desk_approach": Vector2(127.5, 102.0),
			"door_approach": Vector2(156.5, 101.5),
		},
		"blocked": {
			"bed_inside": Vector2(82.1, 93.0),
			"desk_inside": Vector2(129.6, 78.5),
			"outside_floor": Vector2(96.0, 30.0),
		},
		"nearest": [
			["spawn", "search:bedroom_1_desk"],
			["desk_approach", "search:bedroom_1_desk"],
			["door_approach", "exit"],
		],
	},
	"bedroom_2": {
		"scene": "res://scenes/dorm/bedroom_2.tscn",
		"free": {
			"dresser_front": Vector2(68.5, 104.0),
			"mirror_front": Vector2(77.1, 96.5),
			"door_approach": Vector2(46.0, 114.0),
		},
		"blocked": {
			"bed_inside": Vector2(99.55, 82.65),
			"trunk_inside": Vector2(123.18, 97.21),
			"dresser_inside": Vector2(57.0, 87.9),
			"outside_floor": Vector2(96.0, 30.0),
		},
		"nearest": [
			["spawn", "search:jordan_costume_trunk"],
			["dresser_front", "search:jordan_dresser"],
			["mirror_front", "search:bedroom_2_mirror"],
			["door_approach", "exit"],
		],
	},
	"bedroom_3": {
		"scene": "res://scenes/dorm/bedroom_3.tscn",
		"free": {
			"desk_approach": Vector2(115.3, 100.39),
			"nightstand_approach": Vector2(83.0, 96.29),
			"door_approach": Vector2(156.67, 100.61),
		},
		"blocked": {
			"bed_inside": Vector2(51.09, 110.62),
			"nightstand_inside": Vector2(53.85, 90.83),
			"bookshelf_inside": Vector2(85.36, 70.36),
			"fridge_inside": Vector2(106.44, 62.75),
			"desk_inside": Vector2(126.92, 77.07),
			"chair_inside": Vector2(102.7, 81.28),
			"doorleaf_inside": Vector2(147.41, 90.49),
			"backpack_inside": Vector2(95.21, 118.35),
			"plant_inside": Vector2(21.35, 110.51),
			"outside_floor": Vector2(96.0, 30.0),
		},
		"nearest": [
			["spawn", "search:bedroom_3_desk"],
			["desk_approach", "search:bedroom_3_desk"],
			["nightstand_approach", "search:sam_nightstand"],
			["door_approach", "exit"],
		],
	},
	"lobby": {
		"scene": "res://scenes/dorm/lobby.tscn",
		"free": {
			"door_approach": Vector2(127.5, 86.95),
			"corridor_approach": Vector2(49.6, 108.05),
			"noticeboard_stand": Vector2(146.23, 104.6),
		},
		"blocked": {
			"desk_inside": Vector2(72.16, 81.15),
			"bench_inside": Vector2(167.3, 96.7),
			"outside_floor": Vector2(96.0, 30.0),
		},
		"nearest": [
			["spawn", ""],
			["door_approach", "exit"],
			["corridor_approach", "extra:DoorToCorridor"],
			["noticeboard_stand", "search:dorm_entrance"],
		],
	},
	"hallway": {
		"scene": "res://scenes/dorm/hallway.tscn",
		"free": {
			"exit_approach": Vector2(35.0, 117.0),
			"common_approach": Vector2(61.0, 102.0),
			"kitchen_approach": Vector2(82.0, 90.0),
			"bath_approach": Vector2(127.0, 64.0),
			"alex_approach": Vector2(139.0, 68.0),
			"board_stand": Vector2(113.0, 72.0),
			"vending_front": Vector2(104.0, 87.0),
			"stairs_base": Vector2(157.0, 72.0),
		},
		"blocked": {
			"vending_inside": Vector2(92.2, 75.56),
			"bench_inside": Vector2(140.05, 52.46),
			"wall_back": Vector2(91.25, 69.25),
			"wall_right": Vector2(161.89, 57.25),
		},
		"nearest": [
			["spawn", "search:hall_board"],
			["exit_approach", "exit"],
			["common_approach", "extra:DoorToCommon"],
			["kitchen_approach", "extra:DoorToKitchen"],
			["bath_approach", "extra:DoorToBathroom"],
			["alex_approach", "extra:DoorToBedroom1"],
			["board_stand", "search:hall_board"],
			["vending_front", "search:hallway_vending"],
			["stairs_base", "extra:DoorToLanding"],
		],
	},
	"landing": {
		"scene": "res://scenes/dorm/landing.tscn",
		"free": {
			"exit_approach": Vector2(152.0, 71.0),
			"jordan_approach": Vector2(34.0, 119.0),
			"sam_approach": Vector2(54.0, 107.0),
			"riley_approach": Vector2(75.0, 95.0),
			"morgan_approach": Vector2(95.0, 84.0),
			"casey_approach": Vector2(115.0, 72.0),
			"daniel_approach": Vector2(132.0, 62.0),
			"stairs_stand": Vector2(143.0, 65.0),
		},
		"blocked": {
			"seat_inside": Vector2(152.08, 53.4),
			"wall_back": Vector2(73.06, 81.36),
			"wall_right": Vector2(163.8, 55.46),
		},
		"nearest": [
			["spawn", "search:hallway_stairs"],
			["exit_approach", "exit"],
			["jordan_approach", "extra:DoorToBedroom2"],
			["sam_approach", "extra:DoorToBedroom3"],
			["riley_approach", "extra:DoorToBedroom4"],
			["morgan_approach", "extra:DoorToBedroom5"],
			["casey_approach", "extra:DoorToBedroom6"],
			["daniel_approach", "extra:DoorToDaniel"],
			["stairs_stand", "search:hallway_stairs"],
		],
	},
}

var _fail := 0
var _room := ""


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fail += 1
		print("FAIL [%s]: %s" % [_room, msg])


func _initialize() -> void:
	_run()


func _load_layout(room_id: String) -> Dictionary:
	var path := ProjectSettings.globalize_path("res://").path_join(
		"../docs/room_layouts/%s.json" % room_id)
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
	for room in ROOMS.keys():
		await _test_room(str(room), ROOMS[room])
	if _fail == 0:
		print("PASS: test_room_cutaway (%d cutaway rooms: plates, layout sync, colliders and prompt selection verified)" % ROOMS.size())
	else:
		print("FAILED: test_room_cutaway (%d failures)" % _fail)
	quit(_fail)


func _test_room(room_id: String, cfg: Dictionary) -> void:
	_room = room_id
	var layout := _load_layout(room_id)
	_check(not layout.is_empty(), "missing docs/room_layouts/%s.json" % room_id)
	if layout.is_empty():
		return
	var scene: Node2D = load(str(cfg["scene"])).instantiate()
	root.add_child(scene)
	for i in 12:
		await physics_frame
	await process_frame

	# --- backdrop: baked cutaway plates for this room
	var backdrop := scene.get_node_or_null("Backdrop")
	_check(backdrop != null, "Backdrop node missing")
	if backdrop != null:
		_check(str(backdrop.get("plate_key")) == room_id, "plate_key should be %s" % room_id)
		var entry: Dictionary = ArchivalBackdrop.ROOM_PLATES.get(room_id, {})
		_check(bool(entry.get("cutaway", false)), "ROOM_PLATES[%s].cutaway must be true" % room_id)
		_check(str(entry.get("day", "")).ends_with("rooms/%s_day.png" % room_id), "day plate path " + str(entry.get("day", "")))
		_check(str(entry.get("night", "")).ends_with("rooms/%s_night.png" % room_id), "night plate path " + str(entry.get("night", "")))
		var void_bg := backdrop.get_node_or_null("CutawayVoid") as ColorRect
		_check(void_bg != null, "CutawayVoid charcoal surround missing")
		if void_bg != null:
			_check(void_bg.color == Color8(26, 24, 22), "CutawayVoid colour must be #1a1816")
			_check(void_bg.position.x <= -1000.0 and void_bg.size.x >= 4000.0, "CutawayVoid must cover any zoom")
		var plate_sprites := 0
		for ch in backdrop.get_children():
			if ch is Sprite2D and ch.texture != null:
				plate_sprites += 1
				var sz: Vector2 = ch.texture.get_size()
				_check(sz.x >= 1440.0 and sz.y >= 1200.0, "plate %s must be final 1440x1200+ (got %s)" % [ch.name, str(sz)])
				_check(absf(sz.x / sz.y - 1.2) < 0.01, "plate aspect must be 1.2 (got %s)" % str(sz))
				_check(absf(ch.scale.x - 192.0 / sz.x) < 0.0005, "plate cover scale mismatch: %s" % str(ch.scale))
		_check(plate_sprites == 2, "expected day+night plate sprites, got %d" % plate_sprites)

	# --- baked cutaway: no sprite props / legacy ColorRect furniture visuals
	_check(scene.find_children("Prop_*", "Sprite2D", true, false).is_empty(), "baked cutaway must not add sprite props")
	_check(scene.find_children("Visual", "ColorRect", true, false).is_empty(), "legacy ColorRect furniture visuals should be gone")

	# --- exit door / search / spawn positions match the layout JSON
	var ex: Dictionary = layout["exit"]
	var exit_door := scene.get_node_or_null(str(ex.get("node", "ExitDoor"))) as DoorTrigger
	_check(exit_door != null, "ExitDoor missing")
	if exit_door != null:
		_check(exit_door.position.distance_to(Vector2(ex["pos_logical"][0], ex["pos_logical"][1])) < 0.1,
			"ExitDoor at %s, layout says %s" % [str(exit_door.position), str(ex["pos_logical"])])
		_check(exit_door.dest_id == str(ex["dest_id"]), "ExitDoor dest_id " + exit_door.dest_id)
		_check(exit_door.get_prompt() == "Go to %s" % str(ex["dest_label"]),
			"ExitDoor prompt: " + exit_door.get_prompt())
	for ed in layout.get("extra_doors", []):
		var door := scene.get_node_or_null(str(ed["node"])) as DoorTrigger
		_check(door != null, "extra door missing: " + str(ed["node"]))
		if door != null:
			_check(door.position.distance_to(Vector2(ed["pos_logical"][0], ed["pos_logical"][1])) < 0.1,
				"%s at %s, layout says %s" % [ed["node"], str(door.position), str(ed["pos_logical"])])
			_check(door.dest_id == str(ed["dest_id"]), "%s dest_id %s" % [ed["node"], door.dest_id])
			_check(door.get_prompt() == "Go to %s" % str(ed["dest_label"]),
				"%s prompt: %s" % [ed["node"], door.get_prompt()])

	var spawn_pos := Vector2(layout["spawn"]["pos_logical"][0], layout["spawn"]["pos_logical"][1])
	var spawn_marker := scene.get_node_or_null("PlayerSpawn") as Marker2D
	_check(spawn_marker != null and spawn_marker.position.distance_to(spawn_pos) < 0.1, "PlayerSpawn not at layout spawn")
	var det := scene.get("detective") as Node2D
	_check(det != null and det.global_position.distance_to(spawn_pos) < 1.0, "detective did not spawn at layout spawn")

	var search_areas := []
	for ch in scene.find_children("*", "Area2D", true, false):
		if ch is SearchPoint:
			search_areas.append(ch)
	for sp in search_areas:
		_check(sp.get_node_or_null("SearchGlint") != null,
			"search point %s should carry a SearchGlint sparkle marker" % sp.point_id)
	_check(search_areas.size() == layout["search_points"].size(),
		"search point count %d != layout %d" % [search_areas.size(), layout["search_points"].size()])
	for pid in layout["search_points"].keys():
		var want: Array = layout["search_points"][pid]["pos_logical"]
		var found := false
		for sp in search_areas:
			if sp.point_id == str(pid):
				found = true
				_check(sp.global_position.distance_to(Vector2(want[0], want[1])) < 0.2,
					"search point %s at %s, layout says %s" % [pid, str(sp.position), str(want)])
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
		_check(vis == 4, "expected 4 hidden ColorRect visuals on Walls, got %d" % vis)
	for w in layout["walls"]:
		var got: Dictionary = wall_shapes.get(str(w["name"]), {})
		_check(not got.is_empty(), "wall collider missing: " + str(w["name"]))
		if not got.is_empty():
			_check((got["pos"] as Vector2).distance_to(Vector2(w["center"][0], w["center"][1])) < 0.05,
				"wall %s centre mismatch" % w["name"])
			_check(absf(wrapf(got["rot"] - deg_to_rad(float(w["angle_deg"])), -PI, PI)) < 0.002,
				"wall %s angle mismatch" % w["name"])
			_check(absf((got["size"] as Vector2).x - float(w["length"])) < 0.05,
				"wall %s length mismatch" % w["name"])

	# --- furniture colliders: convex polygons matching the layout
	var furniture := scene.get_node_or_null("Furniture")
	_check(furniture != null, "Furniture container missing")
	var col_nodes := {}
	if furniture != null:
		for ch in furniture.get_children():
			if ch is StaticBody2D:
				col_nodes[str(ch.name)] = ch
		_check(col_nodes.size() == layout["colliders"].size(),
			"collider count %d != layout %d" % [col_nodes.size(), layout["colliders"].size()])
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
					_check(world_pt.distance_to(want) < 0.05, "%s polygon vertex %d mismatch" % [col["name"], i])

	# --- physics: standing spots clear, furniture/walls block, prompt winner
	var space := scene.get_world_2d().direct_space_state
	var free_pts: Dictionary = cfg["free"]
	for k in free_pts.keys():
		_check(_hits(space, free_pts[k]).is_empty(),
			"body at %s (%s) should be clear but overlaps %s" % [k, str(free_pts[k]), str(_hits(space, free_pts[k]))])
	_check(_hits(space, spawn_pos).is_empty(),
		"spawn %s should be clear but overlaps %s" % [str(spawn_pos), str(_hits(space, spawn_pos))])
	var blocked_pts: Dictionary = cfg["blocked"]
	for k in blocked_pts.keys():
		_check(not _hits(space, blocked_pts[k]).is_empty(),
			"body at %s (%s) should collide with a static collider" % [k, str(blocked_pts[k])])

	var targets := _interaction_targets(scene, layout, exit_door)
	for pair in cfg["nearest"]:
		var label: String = pair[0]
		var pos: Vector2 = spawn_pos if label == "spawn" else free_pts[label]
		var got_key := _nearest_overlap(pos, targets)
		_check(got_key == str(pair[1]),
			"nearest interactable at %s (%s) should be %s, got %s" % [label, str(pos), str(pair[1]), got_key])

	scene.queue_free()
	await process_frame


func _interaction_targets(scene: Node, layout: Dictionary, exit_door: DoorTrigger) -> Dictionary:
	# Mirror the real Interactor: reach circle radius from the detective's
	# ReachShape + each interactable's own Area2D collision radius.
	var reach := 40.0
	var det := scene.get("detective") as Node2D
	if det != null:
		var rs := det.get_node_or_null("Interactor/ReachShape") as CollisionShape2D
		if rs != null and rs.shape is CircleShape2D:
			reach = (rs.shape as CircleShape2D).radius
	var targets := []
	if exit_door != null:
		var ecs := exit_door.get_node_or_null("CollisionShape2D") as CollisionShape2D
		var er := 20.0
		if ecs != null and ecs.shape is CircleShape2D:
			er = (ecs.shape as CircleShape2D).radius
		var el: Array = layout["exit"]["pos_logical"]
		targets.append({"key": "exit", "pos": Vector2(el[0], el[1]), "radius": er})
	for ed in layout.get("extra_doors", []):
		var door := scene.get_node_or_null(str(ed["node"])) as DoorTrigger
		if door == null:
			continue
		var dcs := door.get_node_or_null("CollisionShape2D") as CollisionShape2D
		var dr := 20.0
		if dcs != null and dcs.shape is CircleShape2D:
			dr = (dcs.shape as CircleShape2D).radius
		var dl: Array = ed["pos_logical"]
		targets.append({"key": "extra:" + str(ed["node"]), "pos": Vector2(dl[0], dl[1]), "radius": dr})
	for pid in layout["search_points"].keys():
		var sp: Array = layout["search_points"][pid]["pos_logical"]
		var sr := 16.0
		for ch in scene.find_children("*", "Area2D", true, false):
			if ch is SearchPoint and ch.point_id == str(pid):
				var scs := ch.get_node_or_null("CollisionShape2D") as CollisionShape2D
				if scs != null and scs.shape is CircleShape2D:
					sr = (scs.shape as CircleShape2D).radius
		targets.append({"key": "search:" + str(pid), "pos": Vector2(sp[0], sp[1]), "radius": sr})
	return {"reach": reach, "targets": targets}


func _nearest_overlap(pos: Vector2, info: Dictionary) -> String:
	var reach: float = info["reach"]
	var best := ""
	var best_d := INF
	for t in info["targets"]:
		var d: float = pos.distance_to(t["pos"])
		if d < reach + float(t["radius"]) and d < best_d:
			best_d = d
			best = str(t["key"])
	return best
