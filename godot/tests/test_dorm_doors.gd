extends SceneTree

## J04 gate: the dorm's real-door layout.
##  - 13 door triggers at drawn door thresholds, all reachable on the navmesh
##  - prompts name their destination; the campus exit sits at the front lobby doors
##  - no chevron DoorMat sprites remain (doors are in the plate now)
##  - every RoomMarker sits on the navmesh inside the walkable floor

func _initialize() -> void:
	_run()


func _run() -> void:
	await create_timer(0.1).timeout
	var scene: Node2D = load("res://scenes/dorm/crestwood_hall.tscn").instantiate()
	root.add_child(scene)
	for i in 20:
		await physics_frame
	await process_frame
	var failures := 0

	var map: RID = scene.get_world_2d().navigation_map
	NavigationServer2D.map_force_update(map)
	var floor_rect := Rect2(60, 70, 1160, 590)

	var doors: Array = []
	for ch in scene.get_children():
		if ch is DoorTrigger:
			doors.append(ch)
	if doors.size() != 13:
		failures += 1
		print("FAIL: expected 13 door triggers, found ", doors.size())

	var campus: DoorTrigger = null
	for d in doors:
		var p: Vector2 = d.global_position
		if not floor_rect.has_point(p):
			failures += 1
			print("FAIL: door %s outside floor at %s" % [d.name, p])
		if d.get_prompt().strip_edges() == "Go to":
			failures += 1
			print("FAIL: door %s has empty destination prompt" % d.name)
		var cp := NavigationServer2D.map_get_closest_point(map, p)
		# The campus exit trigger sits on the drawn front-door landing just
		# outside the walled floor; the wall-aware navmesh stops at the lobby
		# floor edge (inset by outline 17 + agent radius 8), so its closest
		# point is ~39 px away. Interior doors must stay within 35 px.
		var max_nav_gap := 45.0 if d.dest_id == "campus" else 35.0
		if p.distance_to(cp) > max_nav_gap:
			failures += 1
			print("FAIL: door %s too far from navmesh (%.1f px)" % [d.name, p.distance_to(cp)])
		if d.dest_id == "campus":
			campus = d
	if campus == null:
		failures += 1
		print("FAIL: no campus exit door")
	elif campus.global_position.distance_to(Vector2(678.1, 643.5)) > 2.0:
		failures += 1
		print("FAIL: campus exit not at front lobby doors: ", campus.global_position)

	var mats := scene.find_children("DoorMat", "", true, false)
	if mats.size() > 0:
		failures += 1
		print("FAIL: chevron DoorMat sprites still present: ", mats.size())

	var markers := scene.get_node_or_null("RoomMarkers")
	if markers == null:
		failures += 1
		print("FAIL: RoomMarkers missing")
	else:
		for m in markers.get_children():
			var mp: Vector2 = (m as Node2D).global_position
			var cp := NavigationServer2D.map_get_closest_point(map, mp)
			if mp.distance_to(cp) > 4.0:
				failures += 1
				print("FAIL: marker %s off navmesh (%.1f px) at %s" % [m.name, mp.distance_to(cp), mp])

	var walls := scene.get_node_or_null("Walls")
	if walls == null:
		failures += 1
		print("FAIL: outer Walls missing")
	elif scene.get_node_or_null("CorridorWalls") != null or scene.get_node_or_null("InteriorWalls") != null:
		failures += 1
		print("FAIL: old corridor/interior wall colliders still present")

	scene.queue_free()
	await process_frame
	if failures == 0:
		print("PASS: test_dorm_doors (13 doors, markers on navmesh, real-door plate)")
	quit(failures)
