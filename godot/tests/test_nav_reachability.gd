extends SceneTree

## Regression test for Crestwood Hall navigation (wall-aware, J05b).
##
## History: the original navmesh was one big rectangle and the scene had no
## interior colliders, so NPC paths cut straight across the walls drawn on the
## building plate. The navmesh is now baked from docs/crestwood_layout.json by
## godot/tests/_bake_navmesh.gd: corridor band + room interiors connected ONLY
## through the door openings (agent_radius 8, outline inset 17). Re-bake with:
##   godot --headless --path godot --script res://tests/_bake_navmesh.gd
##
## What this pins:
##   1. the navmesh boundary clears the outer walls (>= body radius + path slack)
##      and clears every interior wall by the bake's agent radius;
##   2. every room marker is connected to every other marker;
##   3. nav paths between rooms never cross an interior wall and always pass
##      through the corridor band (they use door openings);
##   4. a real 20 px CharacterBody2D can physically traverse room pairs through
##      those doors along the navmesh path.
##
## No network, no model: the real CrestwoodHall scene, real colliders, real nav server.

const SCENE_PATH := "res://scenes/dorm/crestwood_hall.tscn"
const LAYOUT_REL := "../docs/crestwood_layout.json"
const WALL_T := 0.18
const FLOOR_MIN_X := 0.8
const FLOOR_MAX_X := 31.2
const FLOOR_MIN_Y := 0.8
const FLOOR_MAX_Y := 17.2
const CORRIDOR_SOUTH_Y := 7.5
const CORRIDOR_NORTH_Y := 10.0
const SOUTH_PARTITIONS_X := [6.8, 10.8, 14.8, 19.2, 23.2, 27.2]
const NORTH_PARTITIONS_X := [6.8, 19.8, 23.5, 27.3]

## npc.tscn: CircleShape2D radius 20.
const BODY_RADIUS := 20.0
## npc.tscn: NavigationAgent2D.path_desired_distance / target_desired_distance.
const PATH_DESIRED_DISTANCE := 4.0

## The navmesh boundary must clear a wall by the body radius *plus* the distance the
## agent is allowed to stray from the path. Below this, a body can still graze a wall.
const MIN_CLEARANCE := BODY_RADIUS + PATH_DESIRED_DISTANCE

## Faster than the real 80 px/s so the test stays quick. 400 px/s at 60 Hz is 6.7 px per
## frame, well under the 10 px wall thickness, so the body cannot tunnel through a wall.
const SPEED := 400.0
const MAX_FRAMES := 220

## Room pairs that cross the corridor in both directions (markers sit at room
## centres / lobby / north-row rooms, so each pair exercises at least two doors).
const PAIRS := [
	["bedroom_1", "kitchen"],
	["kitchen", "bedroom_1"],
	["bedroom_6", "bathroom"],
	["bathroom", "bedroom_6"],
	["bedroom_1", "common_room"],
	["common_room", "bedroom_6"],
	["bedroom_1", "hallway"],
	["hallway", "bedroom_1"],
	["bedroom_2", "bedroom_4"],
	["bedroom_5", "bathroom"],
]

## Pairs checked on the navigation server directly for wall crossings.
const PATH_PAIRS := [
	["bedroom_1", "kitchen"], ["kitchen", "bedroom_1"],
	["bedroom_1", "bedroom_2"], ["bedroom_2", "bedroom_4"],
	["bedroom_5", "bathroom"], ["daniel_room", "bedroom_6"],
	["hallway", "kitchen"], ["common_room", "bedroom_1"],
	["bedroom_6", "bathroom"], ["hallway", "common_room"],
]

var failures := 0
var checks := 0

var _scene: Node2D
var _markers := {}
var _walls := []
var _int_walls := []
var _layout := {}
var _ref_x0 := 0.0
var _ref_y0 := 0.0
var _ref_cx_px := 0.0
var _ref_cy_px := 0.0
var _px_x := 0.0
var _px_y := 0.0

## Safety net: a scene that fails to load, or a body that never finishes, would stall the
## whole suite. Turn that into a failure instead.
var _deadline := 90.0
var _finished := false


func _check(cond: bool, msg: String) -> void:
	checks += 1
	if not cond:
		failures += 1
		print("FAIL: ", msg)


func _process(delta: float) -> bool:
	if _finished:
		return false
	_deadline -= delta
	if _deadline <= 0.0:
		print("FAIL: test_nav_reachability timed out (body threw before quit())")
		_finished = true
		quit(1)
		return true
	return false


func _initialize() -> void:
	_run()


func _run() -> void:
	await create_timer(0.1).timeout

	print("--- nav reachability ---")

	var packed: PackedScene = load(SCENE_PATH)
	if packed == null:
		_check(false, "%s must load" % SCENE_PATH)
		await _finish()
		return
	_scene = packed.instantiate()
	root.add_child(_scene)
	await create_timer(0.3).timeout

	_markers = _marker_positions()
	_walls = _wall_rects()
	_check(not _markers.is_empty(), "the scene must expose RoomMarkers")
	_check(not _walls.is_empty(), "the scene must expose wall colliders")
	if _load_layout():
		_int_walls = _interior_wall_rects()
		_check(not _int_walls.is_empty(), "layout interior walls must load")

	if not _markers.is_empty() and not _walls.is_empty() and not _int_walls.is_empty():
		_test_mesh_is_inset_from_walls()
		_test_every_marker_is_connected()
		_test_paths_respect_walls()
		await _test_bodies_can_traverse_both_gaps()

	await _finish()


func _finish() -> void:
	print("--- nav reachability: %d checks, %d failures ---" % [checks, failures])
	_finished = true
	# Tear the scene down explicitly and let the NavigationServer release the region
	# before quitting. Quitting with a live nav region has been seen to abort teardown
	# intermittently (exit -1 with no error output).
	if _scene != null and is_instance_valid(_scene):
		root.remove_child(_scene)
		_scene.free()
		_scene = null
	await process_frame
	quit(failures)


# ---------------------------------------------------------------------------------------
# 1. the mesh boundary is inset from every wall by at least the body radius
# ---------------------------------------------------------------------------------------

## This is the invariant the defect violated. On the old mesh the closest boundary point
## to a wall was 0 px (the outlines sat on the wall faces) and the body is 20 px.
func _test_mesh_is_inset_from_walls() -> void:
	print("[1] the navmesh boundary is inset from every wall")
	var poly := _navigation_polygon()
	if poly == null:
		_check(false, "the scene must have a NavigationRegion2D with a NavigationPolygon")
		return
	_check(not poly.polygons.is_empty(), "the navmesh must contain polygons")

	var edges := _boundary_edges(poly)
	_check(not edges.is_empty(), "the navmesh must have a boundary")

	var worst := INF
	var worst_at := Vector2.ZERO
	var worst_wall := ""
	for e in edges:
		var a: Vector2 = e[0]
		var b: Vector2 = e[1]
		for k in 16:
			var p := a.lerp(b, float(k) / 16.0)
			for w in _walls:
				var d := _dist_to_rect(p, w["rect"])
				if d < worst:
					worst = d
					worst_at = p
					worst_wall = w["name"]

	var msg := "the navmesh must stay at least %.0f px from the outer walls " % MIN_CLEARANCE
	msg += "(%.0f px body radius + %.0f px path tolerance), " % [BODY_RADIUS, PATH_DESIRED_DISTANCE]
	msg += "but its boundary comes within %.2f px of %s at %s" % [
		worst, worst_wall, str(worst_at)]
	_check(worst >= MIN_CLEARANCE - 0.01, msg)

	# The navmesh is baked with agent_radius 8 around interior walls, so its boundary
	# must never touch or cross a partition / corridor wall.
	var worst_int := INF
	var worst_int_at := Vector2.ZERO
	for e in edges:
		var a: Vector2 = e[0]
		var b: Vector2 = e[1]
		for k in 16:
			var p := a.lerp(b, float(k) / 16.0)
			for w in _int_walls:
				var d := _dist_to_rect(p, w)
				if d < worst_int:
					worst_int = d
					worst_int_at = p
	_check(worst_int >= 4.0,
		"the navmesh boundary must clear interior walls (agent_radius 8); comes within %.2f px at %s"
			% [worst_int, str(worst_int_at)])


# ---------------------------------------------------------------------------------------
# 2b. nav paths never cross interior walls and always use the corridor
# ---------------------------------------------------------------------------------------

func _test_paths_respect_walls() -> void:
	print("[2b] paths go through corridor doors, never across walls")
	var map := _navigation_map()
	NavigationServer2D.map_force_update(map)
	var corridor_top := _py(CORRIDOR_NORTH_Y)
	var corridor_bottom := _py(CORRIDOR_SOUTH_Y)
	for pair in PATH_PAIRS:
		var a: String = pair[0]
		var b: String = pair[1]
		var path: PackedVector2Array = NavigationServer2D.map_get_path(map, _markers[a], _markers[b], true)
		_check(not path.is_empty(), "no nav path from %s to %s" % [a, b])
		if path.is_empty():
			continue
		var worst := INF
		var worst_at := Vector2.ZERO
		var used_corridor := false
		for p in path:
			if p.y > corridor_top + 2.0 and p.y < corridor_bottom - 2.0:
				used_corridor = true
		for i in path.size() - 1:
			for k in 48:
				var p: Vector2 = path[i].lerp(path[i + 1], float(k) / 48.0)
				if p.y > corridor_top + 2.0 and p.y < corridor_bottom - 2.0:
					used_corridor = true
				for w in _int_walls:
					var d := _dist_to_rect(p, w)
					if d < worst:
						worst = d
						worst_at = p
		_check(worst >= 2.0,
			"path %s -> %s crosses an interior wall (%.2f px from a wall at %s)" % [a, b, worst, str(worst_at)])
		_check(used_corridor, "path %s -> %s did not pass through the corridor" % [a, b])


# ---------------------------------------------------------------------------------------
# 2. no room is orphaned
# ---------------------------------------------------------------------------------------

func _test_every_marker_is_connected() -> void:
	print("[2] every room marker is connected")
	var map := _navigation_map()
	if not map.is_valid():
		_check(false, "the scene must have a valid navigation map")
		return
	NavigationServer2D.map_force_update(map)

	var names := _markers.keys()
	names.sort()
	var failures_before := failures
	for a in names:
		for b in names:
			if a == b:
				continue
			var path := NavigationServer2D.map_get_path(map, _markers[a], _markers[b], true)
			if path.is_empty():
				_check(false, "no navigation path from %s to %s" % [a, b])
			elif (path[path.size() - 1] as Vector2).distance_to(_markers[b]) > 8.0:
				_check(false, "the path from %s to %s stops %.1f px short" % [
					a, b, (path[path.size() - 1] as Vector2).distance_to(_markers[b])])
	_check(failures == failures_before,
		"every room marker must be connected to every other marker")


# ---------------------------------------------------------------------------------------
# 3. a real 20 px body can physically cross both chokepoints
# ---------------------------------------------------------------------------------------

func _test_bodies_can_traverse_both_gaps() -> void:
	print("[3] a real body crosses both chokepoints")
	for pair in PAIRS:
		var origin: String = pair[0]
		var target: String = pair[1]
		var result := await _traverse(origin, target)
		_check(bool(result["reached"]),
			"%s -> %s must be physically traversable, but the body stopped at %s "
				% [origin, target, str(result["at"])]
				+ "after %d frames, %.0f px from the target%s"
				% [result["frames"], (result["at"] as Vector2).distance_to(_markers[target]),
					_blocks_suffix(result)])


## Drive a body exactly the way DormNpc._physics_process does, one physics tick at a time
## so the NavigationAgent2D refreshes its path as it does in game.
func _traverse(origin: String, target: String) -> Dictionary:
	var body := CharacterBody2D.new()
	body.collision_layer = 2
	body.collision_mask = 1

	var shape := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	circle.radius = BODY_RADIUS
	shape.shape = circle
	body.add_child(shape)

	var agent := NavigationAgent2D.new()
	agent.path_desired_distance = PATH_DESIRED_DISTANCE
	agent.target_desired_distance = PATH_DESIRED_DISTANCE
	body.add_child(agent)

	root.add_child(body)
	body.global_position = _markers[origin]
	await create_timer(0.05).timeout
	NavigationServer2D.map_force_update(_navigation_map())

	agent.target_position = _markers[target]
	for i in 5:
		await physics_frame

	var frames := 0
	while frames < MAX_FRAMES and not agent.is_navigation_finished():
		frames += 1
		var next := agent.get_next_path_position()
		body.velocity = body.global_position.direction_to(next) * SPEED
		body.move_and_slide()
		await physics_frame

	var reached := agent.is_navigation_finished()
	var at := body.global_position
	var blockers := _blockers(body)

	root.remove_child(body)
	body.queue_free()
	# Let the NavigationServer drop the agent's RIDs before the next body is created;
	# freeing immediately inside the physics step can crash the server mid-update.
	# The idle frame then flushes the deferred deletion so nothing is left at quit().
	await physics_frame
	await process_frame

	return {"reached": reached, "frames": frames, "at": at, "blockers": blockers}


## What the body is resting against: slide collisions plus an overlap probe, because a body
## wedged *into* a collider may never register a fresh slide collision.
func _blockers(body: CharacterBody2D) -> Array:
	var out := []
	for i in body.get_slide_collision_count():
		var c := body.get_slide_collision(i).get_collider()
		if c is Node and not out.has(c.name):
			out.append(c.name)

	var space := body.get_world_2d().direct_space_state
	if space != null:
		var q := PhysicsShapeQueryParameters2D.new()
		var circle := CircleShape2D.new()
		circle.radius = BODY_RADIUS
		q.shape = circle
		q.transform = body.global_transform
		q.collision_mask = 1
		q.collide_with_bodies = true
		q.collide_with_areas = false
		for hit in space.intersect_shape(q, 8):
			var collider: Object = hit.get("collider")
			if collider is Node:
				var n := "%s [overlapping]" % (collider as Node).name
				if not out.has(n):
					out.append(n)
	return out


func _blocks_suffix(result: Dictionary) -> String:
	var blockers: Array = result["blockers"]
	if blockers.is_empty():
		return " with nothing blocking it (path problem, not collision)"
	return " blocked by %s" % ", ".join(blockers)


# ---------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------

func _navigation_polygon() -> NavigationPolygon:
	var region := _scene.get_node_or_null("NavigationRegion2D") as NavigationRegion2D
	if region == null:
		return null
	return region.navigation_polygon


func _navigation_map() -> RID:
	var w := _scene.get_world_2d()
	return w.navigation_map if w else RID()


func _marker_positions() -> Dictionary:
	var out := {}
	var rm := _scene.get_node_or_null("RoomMarkers")
	if rm == null:
		return out
	for child in rm.get_children():
		out[child.name] = (child as Node2D).global_position
	return out


## World-space rectangles of the scene's wall colliders.
func _wall_rects() -> Array:
	var out := []
	for body_name in ["Walls", "CorridorWalls", "InteriorWalls"]:
		var body := _scene.get_node_or_null(body_name)
		if body == null:
			continue
		for child in body.get_children():
			if child is CollisionShape2D:
				var cs := child as CollisionShape2D
				if cs.shape is RectangleShape2D:
					var size: Vector2 = (cs.shape as RectangleShape2D).size
					var centre: Vector2 = cs.global_position
					out.append({
						"name": "%s/%s" % [body_name, cs.name],
						"rect": Rect2(centre - size * 0.5, size),
					})
	return out


## Edges that belong to exactly one polygon - i.e. the outline of the mesh, not the
## internal triangulation.
func _boundary_edges(poly: NavigationPolygon) -> Array:
	var counts := {}
	var points := {}
	for p in poly.polygons:
		var idx: PackedInt32Array = p
		for i in idx.size():
			var a: int = idx[i]
			var b: int = idx[(i + 1) % idx.size()]
			var key := "%d:%d" % [min(a, b), max(a, b)]
			counts[key] = int(counts.get(key, 0)) + 1
			points[key] = [poly.vertices[a], poly.vertices[b]]

	var out := []
	for key in counts.keys():
		if int(counts[key]) == 1:
			out.append(points[key])
	return out


func _dist_to_rect(p: Vector2, r: Rect2) -> float:
	var closest := Vector2(
		clampf(p.x, r.position.x, r.position.x + r.size.x),
		clampf(p.y, r.position.y, r.position.y + r.size.y))
	return p.distance_to(closest)


# ---------------------------------------------------------------------------------------
# layout helpers (same geometry contract as godot/tests/_bake_navmesh.gd)
# ---------------------------------------------------------------------------------------

func _load_layout() -> bool:
	var path := ProjectSettings.globalize_path("res://").path_join(LAYOUT_REL)
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		_check(false, "cannot open " + path)
		return false
	var parsed = JSON.parse_string(f.get_as_text())
	if not parsed is Dictionary:
		_check(false, "layout JSON did not parse")
		return false
	_layout = parsed
	_px_x = float(_layout["px_per_m_x"])
	_px_y = float(_layout["px_per_m_y"])
	var ref: Dictionary = _layout["rooms"]["alex"]
	_ref_x0 = (float(ref["x0"]) + float(ref["x1"])) * 0.5
	_ref_y0 = (float(ref["y0"]) + float(ref["y1"])) * 0.5
	_ref_cx_px = float(ref["center"][0])
	_ref_cy_px = float(ref["center"][1])
	return true


func _px(xm: float) -> float:
	return _ref_cx_px + (xm - _ref_x0) * _px_x


func _py(ym: float) -> float:
	return _ref_cy_px - (ym - _ref_y0) * _px_y


func _rect_m(x0: float, y0: float, x1: float, y1: float) -> Rect2:
	var left := _px(x0)
	var right := _px(x1)
	var top := _py(y1)
	var bottom := _py(y0)
	return Rect2(left, top, right - left, bottom - top)


func _door_gaps(wall_y: float) -> Array:
	var gaps := []
	for d in _layout["doors"]:
		var pm: Array = d["pos_m"]
		if absf(float(pm[1]) - wall_y) <= 0.01:
			gaps.append({"x": float(pm[0]), "w": float(d["width"])})
	gaps.sort_custom(func(a, b): return float(a["x"]) < float(b["x"]))
	return gaps


func _horizontal_wall(wall_y: float, gaps: Array) -> Array:
	var out := []
	var cur := FLOOR_MIN_X
	for g in gaps:
		var gx0: float = float(g["x"]) - float(g["w"]) * 0.5
		var gx1: float = float(g["x"]) + float(g["w"]) * 0.5
		if gx0 > cur + 0.001:
			out.append(_rect_m(cur, wall_y - WALL_T * 0.5, gx0, wall_y + WALL_T * 0.5))
		cur = maxf(cur, gx1)
	if cur < FLOOR_MAX_X - 0.001:
		out.append(_rect_m(cur, wall_y - WALL_T * 0.5, FLOOR_MAX_X, wall_y + WALL_T * 0.5))
	return out


func _interior_wall_rects() -> Array:
	var out := []
	out.append_array(_horizontal_wall(CORRIDOR_SOUTH_Y, _door_gaps(CORRIDOR_SOUTH_Y)))
	out.append_array(_horizontal_wall(CORRIDOR_NORTH_Y, _door_gaps(CORRIDOR_NORTH_Y)))
	for x in SOUTH_PARTITIONS_X:
		out.append(_rect_m(x - WALL_T * 0.5, FLOOR_MIN_Y, x + WALL_T * 0.5, CORRIDOR_SOUTH_Y + WALL_T * 0.5))
	for x in NORTH_PARTITIONS_X:
		out.append(_rect_m(x - WALL_T * 0.5, CORRIDOR_NORTH_Y - WALL_T * 0.5, x + WALL_T * 0.5, FLOOR_MAX_Y))
	return out
