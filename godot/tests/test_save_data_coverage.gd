extends SceneTree

## Round-trips get_save_data() -> load_save_data() for the autoloads that persist case
## progress (GameFlow, Consequences, LocationManager, CaseFile, Investigation, Standing,
## WorldObjects, NPCRelationships, ScheduledEvents, Tutorial).

var _done := false

func _process(_delta: float) -> bool:
	if _done:
		return true
	_done = true

	var game_flow = root.get_node("GameFlow")
	var consequences = root.get_node("Consequences")
	var location_manager = root.get_node("LocationManager")
	var case_file = root.get_node("CaseFile")
	var failures := 0

	# GameFlow
	game_flow.phase = game_flow.Phase.ENDING
	game_flow.current_ending_id = "ending_riley"
	var gf_data: Dictionary = game_flow.get_save_data()
	game_flow.phase = game_flow.Phase.CHOICE
	game_flow.current_ending_id = ""
	game_flow.load_save_data(gf_data)
	if game_flow.phase != game_flow.Phase.ENDING or game_flow.current_ending_id != "ending_riley":
		failures += 1; print("FAIL: GameFlow save/load round trip")

	# Consequences
	consequences.strikes = 3
	consequences.set("_case_start_day", 7)
	var c_data: Dictionary = consequences.get_save_data()
	consequences.reset()
	consequences.load_save_data(c_data)
	if consequences.strikes != 3 or consequences.get("_case_start_day") != 7:
		failures += 1; print("FAIL: Consequences save/load round trip")

	# LocationManager
	location_manager.current_id = "police_station"
	var captured := {"dest": ""}
	location_manager.location_changing.connect(func(d): captured["dest"] = d)
	var lm_data: Dictionary = location_manager.get_save_data()
	location_manager.current_id = "dorm"
	location_manager.load_save_data(lm_data)
	if location_manager.current_id != "police_station":
		failures += 1; print("FAIL: LocationManager save/load round trip")
	if captured["dest"] != "police_station":
		failures += 1; print("FAIL: LocationManager.load_save_data should re-emit location_changing")

	# CaseFile
	case_file.resolved = true
	case_file.accused_id = "sam"
	var cf_data: Dictionary = case_file.get_save_data()
	case_file.resolved = false
	case_file.accused_id = ""
	case_file.load_save_data(cf_data)
	if case_file.resolved != true or case_file.accused_id != "sam":
		failures += 1; print("FAIL: CaseFile save/load round trip")

	# Investigation — discovered clues restore quietly (no clue_discovered replay)
	var investigation = root.get_node("Investigation")
	investigation.reset()
	var signals := {"count": 0}
	var clue_cb := func(_c): signals["count"] += 1
	investigation.clue_discovered.connect(clue_cb)
	investigation.discover_clue("clue_camera")
	var inv_data: Dictionary = investigation.get_save_data()
	investigation.reset()
	signals["count"] = 0
	investigation.load_save_data(inv_data)
	if not investigation.is_discovered("clue_camera") or investigation.is_discovered("clue_keys"):
		failures += 1; print("FAIL: Investigation save/load round trip")
	if signals["count"] != 0:
		failures += 1; print("FAIL: Investigation.load_save_data should not re-emit clue_discovered")
	investigation.clue_discovered.disconnect(clue_cb)
	investigation.reset()

	# Standing
	var standing = root.get_node("Standing")
	standing.reset()
	standing.adjust("alex", 0.4)
	var st_data: Dictionary = standing.get_save_data()
	standing.reset()
	standing.load_save_data(st_data)
	if absf(standing.get_standing("alex") - 0.4) > 0.001 or absf(standing.get_standing("sam")) > 0.001:
		failures += 1; print("FAIL: Standing save/load round trip")
	standing.reset()

	# WorldObjects — used actions survive, live reservations are transient
	var world_objects = root.get_node("WorldObjects")
	world_objects.reset()
	world_objects.reserve("hall_board", "alex")
	world_objects.mark_action_used("hall_board", "read")
	var wo_data: Dictionary = world_objects.get_save_data()
	world_objects.reset()
	world_objects.load_save_data(wo_data)
	if not world_objects.was_action_used("hall_board", "read"):
		failures += 1; print("FAIL: WorldObjects used action not restored")
	if world_objects.is_reserved("hall_board"):
		failures += 1; print("FAIL: WorldObjects live reservation should not persist into a load")
	world_objects.reset()

	# NPCRelationships
	var npc_rel = root.get_node("NPCRelationships")
	npc_rel.load_save_data({})
	npc_rel.modify_trust("sam", 0.25)
	npc_rel.modify_suspicion("alex", 0.3)
	var nr_data: Dictionary = npc_rel.get_save_data()
	npc_rel.load_save_data({})
	npc_rel.load_save_data(nr_data)
	if absf(npc_rel.get_trust("sam") - 0.75) > 0.001 or absf(npc_rel.get_suspicion("alex") - 0.6) > 0.001:
		failures += 1; print("FAIL: NPCRelationships save/load round trip")
	npc_rel.load_save_data({"sam": {"trust": 9.0}})
	if absf(npc_rel.get_trust("sam") - 1.0) > 0.001 or absf(npc_rel.get_trust("jordan") - 0.5) > 0.001:
		failures += 1; print("FAIL: NPCRelationships load should clamp and default missing residents")
	npc_rel.reset()

	# ScheduledEvents (triggered/locks/reduced access/warned-hour memory)
	var sched = root.get_node("ScheduledEvents")
	sched.reset()
	sched._triggered_events["alexis_meeting"] = true
	sched._locked_npcs["dean"] = true
	sched._locked_locations["university"] = true
	sched._reduced_access["alex"] = 6
	sched._warned_hour["final_deadline"] = 321
	var se_data: Dictionary = sched.get_save_data()
	sched.reset()
	sched.load_save_data(se_data)
	if not sched.is_npc_locked("dean") or not sched.is_location_locked("university") or not sched.is_npc_reduced("alex"):
		failures += 1; print("FAIL: ScheduledEvents locks/reduced access not restored")
	if not sched._triggered_events.has("alexis_meeting") or int(sched._warned_hour.get("final_deadline", -1)) != 321:
		failures += 1; print("FAIL: ScheduledEvents triggered/warned_hour not restored")
	sched.load_save_data({})
	if not sched._warned_hour.is_empty() or not sched._triggered_events.is_empty():
		failures += 1; print("FAIL: ScheduledEvents load should replace state (not merge)")
	sched.reset()

	# Tutorial
	var tutorial = root.get_node("Tutorial")
	tutorial.reset()
	tutorial.start()
	tutorial.advance()
	var tut_data: Dictionary = tutorial.get_save_data()
	tutorial.reset()
	tutorial.load_save_data(tut_data)
	if not tutorial.is_hint_shown("welcome") or tutorial.is_active() != true or tutorial.get_step() != 1:
		failures += 1; print("FAIL: Tutorial save/load round trip")
	tutorial.reset()

	if failures == 0:
		print("PASS: test_save_data_coverage")
	quit(failures)
	return true
