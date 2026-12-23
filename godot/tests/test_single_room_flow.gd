extends SceneTree

## J06 gate: NLT-style single-room entry + per-room NPC presence.
##  - default location is the Lobby single-room cutaway (not the whole floor)
##  - campus/university building doors route to the lobby
##  - lobby doors point at real locations (campus, corridor); noticeboard search point exists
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

	# bedroom_1 presence: Alex appears in her room while her schedule is BED
	sch.set_time(3.0)
	var b1: Node2D = load("res://scenes/dorm/bedroom_1.tscn").instantiate()
	root.add_child(b1)
	for i in 4:
		await physics_frame
	await process_frame
	_check(_ids(b1.npcs) == ["alex"], "at 03:00 Alex should be present in bedroom_1 (got %s)" % str(_ids(b1.npcs)))
	_check(b1.get_node_or_null("ExitDoor") != null and str(b1.get_node("ExitDoor").dest_id) == "lobby", "bedroom_1 exit should return to lobby")
	sch.set_time(9.0)
	await process_frame
	_check(_ids(b1.npcs).is_empty(), "at 09:00 Alex should have left bedroom_1 (got %s)" % str(_ids(b1.npcs)))
	b1.queue_free()
	await process_frame

	if _fail == 0:
		print("PASS: test_single_room_flow (lobby entry, lobby/campus/corridor doors, per-room NPC presence by schedule)")
	else:
		print("FAILED: test_single_room_flow (%d failures)" % _fail)
	quit(_fail)
