extends SceneTree

## Regression test for the ROOT CAUSE of the navigation wedge.
##
## Defect (docs/exe-gameplay-validation.md Part 2, anomaly 1 - 2026-10-20):
## NPCs stopped publishing AI decisions because MoveToMarker never completed. The watchdog
## in move_to_marker.gd treats that as a symptom; it does not repair the cause.
##
## The cause was the navigation mesh, not the body controller. The shipped
## NavigationPolygon was authored flush against the wall faces - outlines sat exactly on
## y=490/500 and x=500/660, with no agent radius. An NPC is a 20 px-radius circle whose
## NavigationAgent2D follows a path to within path_desired_distance (4 px) of the mesh
## boundary, so the body's centre was driven to ~4 px from a wall: the circle overlapped
## the wall by ~16 px and got pinned tangentially on the wall's corner. Measured on the
## old mesh, 45 of 48 room pairs were physically untraversable, and every stop was exactly
## on a wall corner - x=500.0, x=660.0, x=449.8, x=650.1.
##
## The fix bakes the mesh from the scene's own StaticBody2D wall colliders with
## NavigationPolygon.agent_radius = 28 (body radius 20 + 8 px slack), so the mesh boundary
## is inset from every wall. Re-bake with godot/tests/_bake_navmesh.gd.
##
## What this pins:
##   1. the mesh boundary is inset from every wall by at least the body radius - the
##      invariant that was violated, and the one a hand-edit can silently break again;
##   2. every room marker is connected in the mesh (no orphaned room);
##   3. a real 20 px CharacterBody2D can physically cross both chokepoints in both
##      directions - the bedroom corridor gap and the upper-hall gap.
##
## No network, no model: the real CrestwoodHall scene, real colliders, real nav server.

const SCENE_PATH := "res://scenes/dorm/crestwood_hall.tscn"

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

## Pairs that cross both chokepoints in both directions.
## The corridor gap is x 500-660 at y 490-500; the upper-hall gap is x 450-650 at y 245-255.
## The hallway pairs matter twice over: the Detective player body spawns exactly on the
## hallway marker, so they also pin that NPCs do not collide with the player.
const PAIRS := [
	["bedroom_1", "kitchen"],      # west bedroom -> west kitchen, both gaps
	["kitchen", "bedroom_1"],      # ... and back
	["bedroom_6", "bathroom"],     # east bedroom -> east bathroom, both gaps
	["bathroom", "bedroom_6"],     # ... and back
	["bedroom_1", "common_room"],  # corridor gap only
	["common_room", "bedroom_6"],  # corridor gap only, opposite side
	["bedroom_1", "hallway"],      # straight at the marker the player spawns on
	["hallway", "bedroom_1"],      # ... and back
]

var failures := 0
var checks := 0

var _scene: Node2D
var _markers := {}
var _walls := []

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

	if not _markers.is_empty() and not _walls.is_empty():
		_test_mesh_is_inset_from_walls()
		_test_every_marker_is_connected()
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

	var msg := "the navmesh must stay at least %.0f px from every wall " % MIN_CLEARANCE
	msg += "(%.0f px body radius + %.0f px path tolerance), " % [BODY_RADIUS, PATH_DESIRED_DISTANCE]
	msg += "but its boundary comes within %.2f px of %s at %s" % [
		worst, worst_wall, str(worst_at)]
	_check(worst >= MIN_CLEARANCE, msg)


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
