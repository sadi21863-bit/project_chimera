extends SceneTree

## Diagnostic probe (not a test - the runner only picks up test_*.gd).
##
## Answers, against the REAL CrestwoodHall scene:
##   A. is every room-marker pair connected in the navigation mesh?
##   B. when a body physically fails to reach a target, what collider stops it?
##
## Run:
##   godot --headless --path godot --script res://tests/_probe_nav_reachability.gd

const FRAME := 1.0 / 60.0
## Simulated traversal speed. Fast enough that a 1200 px route finishes inside the
## frame budget, slow enough (6.7 px/frame) that a 10 px wall cannot be tunneled.
const PROBE_SPEED := 400.0
const MAX_PHYSICS_FRAMES := 300

var _scene: Node2D


func _initialize() -> void:
	_run()


func _run() -> void:
	await create_timer(0.2).timeout
	_scene = load("res://scenes/dorm/crestwood_hall.tscn").instantiate()
	root.add_child(_scene)
	await create_timer(0.5).timeout

	var markers := _markers()
	print("=== A. navmesh reachability between room markers ===")
	_probe_paths(markers)

	print("")
	print("=== B. physical traversal (real shape, real colliders) ===")
	await _probe_physical(markers)

	_finished = true
	quit(0)


var _finished := false


func _process(_delta: float) -> bool:
	return _finished


func _markers() -> Dictionary:
	var out := {}
	var rm := _scene.get_node_or_null("RoomMarkers")
	if rm == null:
		print("FAIL: no RoomMarkers node")
		return out
	for child in rm.get_children():
		out[child.name] = child.global_position
	return out


func _map() -> RID:
	var w := _scene.get_world_2d()
	return w.navigation_map if w else RID()


# ---------------------------------------------------------------- A. pathfinding

func _probe_paths(markers: Dictionary) -> void:
	var m := _map()
	if not m.is_valid():
		print("FAIL: invalid navigation map")
		return
	NavigationServer2D.map_force_update(m)
	var nav := _scene.get_node_or_null("NavigationRegion2D")
	print("region polygon vertices: %d, outlines: %d" % [
		nav.navigation_polygon.get_vertices().size() / 2,
		nav.navigation_polygon.get_outline_count()])

	var names := markers.keys()
	names.sort()
	for a in names:
		for b in names:
			if a == b:
				continue
			var path := NavigationServer2D.map_get_path(m, markers[a], markers[b], true)
			var status := "OK"
			if path.is_empty():
				status = "EMPTY-PATH"
			else:
				var end: Vector2 = path[path.size() - 1]
				if end.distance_to(markers[b]) > 8.0:
					status = "STOPS %.0fpx SHORT (end %s)" % [end.distance_to(markers[b]), str(end)]
			if status != "OK":
				print("  %-14s -> %-14s : %s (pts=%d)" % [a, b, status, path.size()])
	print("  (only failures printed above; a blank block means every pair is connected)")


# ---------------------------------------------------------------- B. physics

## A body driven exactly like DormNpc._physics_process does, one physics tick at a
## time so the NavigationAgent2D gets to refresh its path the way it does in-game.
func _drive(body: CharacterBody2D, agent: NavigationAgent2D, frames: int) -> int:
	for i in frames:
		if agent.is_navigation_finished():
			return i
		var next: Vector2 = agent.get_next_path_position()
		body.velocity = body.global_position.direction_to(next) * PROBE_SPEED
		body.move_and_slide()
		await physics_frame
	return frames


func _probe_physical(markers: Dictionary) -> void:
	var m := _map()
	var names := markers.keys()
	names.sort()

	# Restrict to the pairs the game actually schedules: bedrooms <-> shared rooms.
	var core := ["kitchen", "common_room", "bathroom", "hallway"]
	var bedrooms := ["bedroom_1", "bedroom_2", "bedroom_3", "bedroom_4", "bedroom_5", "bedroom_6"]
	var pairs := []
	for b in bedrooms:
		for c in core:
			pairs.append([b, c])
			pairs.append([c, b])
	for pair in pairs:
		var origin: String = pair[0]
		var target: String = pair[1]
		if not markers.has(origin) or not markers.has(target):
			continue
		# start clean in the origin room
		var body := _make_body(markers[origin])
		root.add_child(body)
		await create_timer(0.05).timeout
		NavigationServer2D.map_force_update(m)

		var agent := body.get_node("NavigationAgent2D") as NavigationAgent2D
		agent.target_desired_distance = 4.0
		agent.path_desired_distance = 4.0
		agent.target_position = markers[target]

		# let the agent bake its path
		for i in 5:
			await physics_frame

		var reached := false
		var frames := 0
		if agent.is_navigation_finished():
			reached = true
		else:
			frames = await _drive(body, agent, MAX_PHYSICS_FRAMES)
			reached = agent.is_navigation_finished()

		var line := "%-13s -> %-13s" % [origin, target]
		if reached:
			line += "  reachable (%d frames)" % frames
		else:
			var hit := _what_blocks(body)
			line += "  BLOCKED after %d frames at %s (target %s, %.0f px away)" % [
				frames, str(body.global_position), str(markers[target]),
				body.global_position.distance_to(markers[target])]
			if hit != "":
				line += "\n        blocked by: %s" % hit
			else:
				line += "\n        blocked by: NOTHING (no slide collision - path/nav issue)"
		print("  " + line)

		root.remove_child(body)
		body.queue_free()
		# Let the NavigationServer drop the agent's RIDs before the next body is created;
		# freeing immediately inside the physics step can crash the server mid-update.
		await physics_frame


func _make_body(pos: Vector2) -> CharacterBody2D:
	var body := CharacterBody2D.new()
	body.name = "ProbeBody"
	body.collision_layer = 2
	body.collision_mask = 1
	body.global_position = pos

	var cs := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	circle.radius = 20.0
	cs.shape = circle
	body.add_child(cs)

	var agent := NavigationAgent2D.new()
	agent.name = "NavigationAgent2D"
	agent.path_desired_distance = 4.0
	agent.target_desired_distance = 4.0
	body.add_child(agent)
	return body


## Report what the body is pressed against after a failed move.
func _what_blocks(body: CharacterBody2D) -> String:
	var out := []

	# Slide collisions: what the last move_and_slide() was stopped by.
	for i in body.get_slide_collision_count():
		var c := body.get_slide_collision(i)
		out.append(_describe(c.get_collider()))

	# Overlap: a body wedged INTO a collider may never register a fresh slide.
	var space := body.get_world_2d().direct_space_state
	var q := PhysicsShapeQueryParameters2D.new()
	var circle := CircleShape2D.new()
	circle.radius = 20.0
	q.shape = circle
	q.transform = body.global_transform
	q.collision_mask = 1
	q.collide_with_bodies = true
	q.collide_with_areas = false
	for hit in space.intersect_shape(q, 8):
		var collider: Object = hit.get("collider")
		var name := _describe(collider)
		if not out.has(name):
			out.append(name + " [overlapping]")

	return ", ".join(out) if not out.is_empty() else ""


func _describe(collider: Object) -> String:
	if collider == null:
		return "<null>"
	var desc := "%s" % collider.name
	if collider is Node:
		var n := collider as Node
		desc = "%s '%s'" % [n.get_class(), n.name]
		var parent := n.get_parent()
		if parent != null and parent != n.get_tree().current_scene:
			desc += " (parent '%s')" % parent.name
	return desc
