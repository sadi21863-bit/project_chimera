extends SceneTree

## J06 gate: NLT-style single-room entry + per-room NPC presence.
##  - default location is the Lobby single-room cutaway (not the whole floor)
##  - campus/university building doors route to the lobby
##  - lobby doors point at real locations (campus, corridor); noticeboard search point exists
##  - corridor exposes spaced doors (Lobby/Common/Kitchen/Bath + Alex + stairs to
##    the landing) plus noticeboard and vending search points; the upper landing
##    connects six more rooms (Jordan/Sam/Riley/Morgan/Casey/Daniel) + stairs back;
##    every single-room exit matches the walkable room graph.
##  - residents materialise inside the room only while their schedule puts them there
##    (lobby = "hallway" routine block; bedroom_1 = Alex's own room), and vanish when
##    their schedule moves on.

var _fail := 0


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fail += 1
		print("FAIL: ", msg)


func _initialize() -> void:
	_run()


func _ids(npcs: Array) -> Array:
	var out := []
	for n in npcs:
		out.append(str(n.npc_id))
	out.sort()
	return out


func _run() -> void:
	await create_timer(0.1).timeout
	var lm := root.get_node_or_null("LocationManager")
	var sch := root.get_node_or_null("Scheduler")
	_check(lm != null and sch != null, "LocationManager/Scheduler autoloads missing")
	if lm == null or sch == null:
		quit(1)
		return
	_check(str(lm.current_id) == "lobby", "default location should be lobby, got " + str(lm.current_id))
	var locs: Dictionary = lm.LOCATIONS
	_check(locs.has("lobby") and str(locs["lobby"]["scene"]).ends_with("lobby.tscn"), "lobby location not registered")
	_check(str(locs["lobby"]["scene"]) != str(locs["dorm"]["scene"]), "lobby must not load the whole-floor scene")

	# campus + university building doors route into the lobby room
	for path in ["res://scenes/locations/campus.tscn", "res://scenes/locations/university.tscn"]:
		var inst: Node = load(path).instantiate()
		root.add_child(inst)
		await process_frame
		var routed := false
		for ch in inst.find_children("*", "Area2D", true, false):
			if str(ch.get("dest_id")) == "lobby":
				routed = true
		_check(routed, "%s has no building door routing to lobby" % path.get_file())
		inst.queue_free()
		await process_frame

	# lobby scene: doors, noticeboard, presence
	sch.set_time(11.0)
	var lobby: Node2D = load("res://scenes/dorm/lobby.tscn").instantiate()
	root.add_child(lobby)
	for i in 4:
		await physics_frame
	await process_frame
	var exit_door = lobby.get_node_or_null("ExitDoor")
	var corridor_door = lobby.get_node_or_null("DoorToCorridor")
	_check(exit_door != null and str(exit_door.dest_id) == "campus", "lobby front doors should lead to campus")
	_check(corridor_door != null and str(corridor_door.dest_id) == "hallway", "lobby interior door should lead to corridor")
	_check(locs.has("campus") and locs.has("hallway"), "lobby destinations missing from LOCATIONS")
	var board: SearchPoint = lobby.find_children("NoticeBoard", "Area2D", true, false)[0] if lobby.find_children("NoticeBoard", "Area2D", true, false).size() > 0 else null
	_check(board != null and board.point_id == "dorm_entrance", "lobby entrance noticeboard search point missing")
	# 11:00 -> Jordan's schedule is "hallway" (rehearsing); Alex is in the common room
	var ids_11 := _ids(lobby.npcs)
	_check(ids_11 == ["jordan"], "at 11:00 lobby should host only Jordan (got %s)" % str(ids_11))
	for n in lobby.npcs:
		_check(str(n.current_room) == "hallway", "lobby resident %s has wrong schedule room" % str(n.npc_id))
		var talks := 0
		for ch in n.get_children():
			if ch is NpcInteractable:
				talks += 1
		_check(talks == 1, "lobby resident %s must expose one talk interactable" % str(n.npc_id))

	# 09:30 -> Alex (RA rounds) + Jordan (rehearsing) both on "hallway"
	sch.set_time(9.5)
	await process_frame
	var ids_0930 := _ids(lobby.npcs)
	_check(ids_0930 == ["alex", "jordan"], "at 09:30 lobby should host Alex and Jordan (got %s)" % str(ids_0930))
	# 03:00 -> everyone asleep in bedrooms, lobby empties
	sch.set_time(3.0)
	await process_frame
	_check(_ids(lobby.npcs).is_empty(), "at 03:00 lobby should be empty (got %s)" % str(_ids(lobby.npcs)))
	lobby.queue_free()
	await process_frame

	# corridor scene: five roomy doors (4 back + Alex on the end wall), not a packed row
	var corridor: Node2D = load("res://scenes/dorm/hallway.tscn").instantiate()
	root.add_child(corridor)
	for i in 4:
		await physics_frame
	await process_frame
	var want_doors := {
		"ExitDoor": "lobby", "DoorToCommon": "common_room", "DoorToKitchen": "kitchen",
		"DoorToBathroom": "bathroom", "DoorToBedroom1": "bedroom_1", "DoorToLanding": "landing",
	}
	var corridor_doors := 0
	for ch in corridor.get_children():
		if ch is DoorTrigger:
			var door := ch as DoorTrigger
			corridor_doors += 1
			var door_name := str(door.name)
			_check(want_doors.has(door_name) and str(door.dest_id) == str(want_doors.get(door_name, "")),
				"corridor door %s should lead to %s (got %s)" % [door_name, str(want_doors.get(door_name, "?")), str(door.dest_id)])
	_check(corridor_doors == want_doors.size(),
		"corridor should expose %d spaced doors, got %d" % [want_doors.size(), corridor_doors])
	var corridor_points := []
	for ch in corridor.find_children("*", "Area2D", true, false):
		if ch is SearchPoint:
			corridor_points.append(str(ch.point_id))
	corridor_points.sort()
	_check(corridor_points == ["hall_board", "hallway_vending"],
		"corridor search points: %s" % str(corridor_points))
	sch.set_time(11.0)
	await process_frame
	_check(_ids(corridor.npcs) == ["jordan"], "at 11:00 corridor should host only Jordan (got %s)" % str(_ids(corridor.npcs)))
	sch.set_time(3.0)
	await process_frame
	_check(_ids(corridor.npcs).is_empty(), "at 03:00 corridor should be empty (got %s)" % str(_ids(corridor.npcs)))
	corridor.queue_free()
	await process_frame

	# upper landing: STAIRS door back to the corridor + six resident doors + landing search point
	_check(locs.has("landing") and str(locs["landing"]["name"]) == "Upper Landing", "landing location missing")
	var landing: Node2D = load("res://scenes/dorm/landing.tscn").instantiate()
	root.add_child(landing)
	for i in 4:
		await physics_frame
	await process_frame
	var want_landing := {
		"ExitDoor": "hallway", "DoorToBedroom2": "bedroom_2", "DoorToBedroom3": "bedroom_3",
		"DoorToBedroom4": "bedroom_4", "DoorToBedroom5": "bedroom_5", "DoorToBedroom6": "bedroom_6",
		"DoorToDaniel": "daniel_room",
	}
	var landing_doors := 0
	for ch in landing.get_children():
		if ch is DoorTrigger:
			var door := ch as DoorTrigger
			landing_doors += 1
			var door_name := str(door.name)
			_check(want_landing.has(door_name) and str(door.dest_id) == str(want_landing.get(door_name, "")),
				"landing door %s should lead to %s (got %s)" % [door_name, str(want_landing.get(door_name, "?")), str(door.dest_id)])
	_check(landing_doors == want_landing.size(),
		"landing should expose %d doors, got %d" % [want_landing.size(), landing_doors])
	var landing_points := []
	for ch in landing.find_children("*", "Area2D", true, false):
		if ch is SearchPoint:
			landing_points.append(str(ch.point_id))
	_check(landing_points == ["hallway_stairs"], "landing search points: %s" % str(landing_points))
	_check(_ids(landing.npcs).is_empty(), "upper landing should host no schedule NPCs (got %s)" % str(_ids(landing.npcs)))
	landing.queue_free()
	await process_frame

	# every single-room exit matches the walkable room graph
	var exit_targets := {
		"bedroom_1": "hallway", "bathroom": "hallway",
		"bedroom_2": "landing", "bedroom_3": "landing", "bedroom_4": "landing",
		"bedroom_5": "landing", "bedroom_6": "landing", "daniel_room": "landing",
	}
	for room_scene in exit_targets:
		var rs: Node2D = load("res://scenes/dorm/%s.tscn" % room_scene).instantiate()
		var ed = rs.get_node_or_null("ExitDoor")
		_check(ed != null and str(ed.get("dest_id")) == str(exit_targets[room_scene]),
			"%s exit should return to %s (got %s)" % [room_scene, str(exit_targets[room_scene]), str(ed.get("dest_id")) if ed != null else "missing"])
		rs.queue_free()

	# bedroom_1 presence: Alex appears in her room while her schedule is BED
	sch.set_time(3.0)
	var b1: Node2D = load("res://scenes/dorm/bedroom_1.tscn").instantiate()
	root.add_child(b1)
	for i in 4:
		await physics_frame
	await process_frame
	_check(_ids(b1.npcs) == ["alex"], "at 03:00 Alex should be present in bedroom_1 (got %s)" % str(_ids(b1.npcs)))
	_check(b1.get_node_or_null("ExitDoor") != null and str(b1.get_node("ExitDoor").dest_id) == "hallway", "bedroom_1 exit should return to the corridor")
	sch.set_time(9.0)
	await process_frame
	_check(_ids(b1.npcs).is_empty(), "at 09:00 Alex should have left bedroom_1 (got %s)" % str(_ids(b1.npcs)))
	b1.queue_free()
	await process_frame

	if _fail == 0:
		print("PASS: test_single_room_flow (lobby entry, spaced corridor doors, campus portal, per-room NPC presence by schedule)")
	else:
		print("FAILED: test_single_room_flow (%d failures)" % _fail)
	quit(_fail)
