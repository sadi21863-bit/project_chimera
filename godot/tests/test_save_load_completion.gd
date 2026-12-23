extends SceneTree

## J32 save/load completion gate, driven through the real ObserverPanel handlers.
##
## A) Saving while outdoors bundles every case-progress autoload (investigation,
##    standing, scheduled events, evidence quality, NPC relationships, world objects,
##    tutorial) and loading restores both that state and the live outdoor scene +
##    detective position (not just LocationManager.current_id).
## B) Saving inside a single-room cutaway (bedroom_3) and loading from elsewhere
##    restores that exact room scene and the case state changed there.

var _failures := 0
var _checks := 0


func _initialize() -> void:
	_run()


func _check(cond: bool, what: String) -> bool:
	_checks += 1
	if not cond:
		_failures += 1
		print("FAIL: %s" % what)
	return cond


func _frames(n: int = 3) -> void:
	for i in range(n):
		await process_frame


func _is_bedroom_3(node: Node) -> bool:
	if node == null:
		return false
	return str(node.scene_file_path).ends_with("bedroom_3.tscn") or str(node.name) == "Sam"


func _finish() -> void:
	if _failures == 0:
		print("PASS: test_save_load_completion (%d checks)" % _checks)
	else:
		print("FAIL: test_save_load_completion (%d/%d checks failed)" % [_failures, _checks])
	quit(_failures)


func _run() -> void:
	var main: Node = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	await _frames(4)

	var observer = main.get_node_or_null("UI/ObserverPanel")
	if not _check(observer != null, "Main/UI/ObserverPanel exists"):
		_finish()
		return
	var lm := root.get_node("LocationManager")
	var save_manager := root.get_node("SaveManager")
	var investigation := root.get_node("Investigation")
	var standing := root.get_node("Standing")
	var scheduled := root.get_node("ScheduledEvents")
	var evidence := root.get_node("EvidenceQuality")
	var npc_rel := root.get_node("NPCRelationships")
	var world_objects := root.get_node("WorldObjects")
	var tutorial := root.get_node("Tutorial")

	# ---- A: save outdoors ----------------------------------------------------
	lm.travel("campus")
	await _frames(4)
	var world: Node2D = main.get("_outdoor_world") as Node2D
	if not _check(world != null and world.visible, "campus outdoor world is active"):
		_finish()
		return
	_check(main.get("_location") == world, "main tracks the outdoor world as the active location")
	var saved_pos := Vector2(560.0, 690.0)  # open lawn south-west of the fountain, clear of building solids
	world.set_detective_position(saved_pos)
	await _frames(1)

	investigation.reset()
	standing.reset()
	scheduled.reset()
	evidence.reset()
	world_objects.reset()
	tutorial.reset()
	investigation.discover_clue("clue_camera")
	standing.adjust("sam", 0.3)
	scheduled._triggered_events["alexis_meeting"] = true
	scheduled._locked_npcs["dean"] = true
	scheduled._reduced_access["alex"] = 6
	scheduled._warned_hour["final_deadline"] = 321
	evidence.record("clue_camera", evidence.EvidenceQuality.STRONG, evidence.EvidenceSource.TESTIMONIAL)
	npc_rel.load_save_data({})
	npc_rel.modify_trust("sam", 0.25)
	npc_rel.modify_suspicion("alex", 0.3)
	world_objects.reserve("hall_board", "alex")
	world_objects.mark_action_used("hall_board", "read")
	tutorial.start()
	tutorial.advance()

	observer._on_save_pressed()
	var saved: Dictionary = save_manager.load_game(save_manager.DEFAULT_SLOT)
	_check(not saved.is_empty(), "slot save written")
	_check(int(saved.get("save_version", 0)) == 2, "save carries save_version 2")
	for key in ["investigation", "standing", "scheduled_events", "evidence_quality", "npc_relationships", "world_objects", "tutorial", "world"]:
		_check(saved.has(key), "save bundles '%s'" % key)
	var saved_world: Dictionary = saved.get("world", {})
	_check(bool(saved_world.get("outdoor_active", false)), "saved world records outdoor_active=true")
	var raw_pos: Dictionary = saved_world.get("detective_position", {})
	var stored_pos := Vector2(float(raw_pos.get("x", -1.0)), float(raw_pos.get("y", -1.0)))
	_check(stored_pos.distance_to(saved_pos) <= 0.5, "saved detective position matches (got %s)" % str(raw_pos))

	# drive state forward + leave the outdoor world, then load
	lm.travel("detective_room")
	await _frames(4)
	_check(lm.current_id == "detective_room", "travelled to detective_room before loading")
	_check(not world.visible, "outdoor world hidden while indoors")
	investigation.reset()
	standing.reset()
	scheduled.reset()
	evidence.reset()
	world_objects.reset()
	tutorial.reset()
	npc_rel.load_save_data({})
	world.set_detective_position(Vector2(100.0, 100.0))

	observer._on_load_pressed()
	await _frames(5)

	_check(lm.current_id == "campus", "LocationManager restored to campus (got %s)" % lm.current_id)
	_check(world.visible, "outdoor world re-activated on load")
	_check(main.get("_location") == world, "main active location is the outdoor world after load")
	_check(str(world.get("logical_area")) == "campus", "outdoor world logical area restored to campus")
	var pos_now: Vector2 = world.get_detective_position()
	_check(pos_now.distance_to(saved_pos) <= 1.0, "detective restored at saved outdoor position (got %s, want %s)" % [str(pos_now), str(saved_pos)])
	_check(investigation.is_discovered("clue_camera"), "Investigation clue restored")
	_check(absf(standing.get_standing("sam") - 0.3) <= 0.001, "Standing restored")
	_check(scheduled.is_npc_locked("dean") and scheduled.is_npc_reduced("alex"), "ScheduledEvents locks restored")
	_check(scheduled._triggered_events.has("alexis_meeting") and int(scheduled._warned_hour.get("final_deadline", -1)) == 321,
		"ScheduledEvents triggered/warned_hour restored")
	_check(evidence.has_evidence("clue_camera") and evidence.get_quality("clue_camera") == evidence.EvidenceQuality.STRONG,
		"EvidenceQuality restored")
	_check(evidence.get_source("clue_camera") == evidence.EvidenceSource.TESTIMONIAL, "EvidenceQuality source restored")
	_check(absf(npc_rel.get_trust("sam") - 0.75) <= 0.001 and absf(npc_rel.get_suspicion("alex") - 0.6) <= 0.001,
		"NPC relationships restored")
	_check(world_objects.was_action_used("hall_board", "read"), "WorldObjects used action restored")
	_check(not world_objects.is_reserved("hall_board"), "WorldObjects reservations stay transient after load")
	_check(tutorial.is_hint_shown("welcome") and tutorial.is_active() and tutorial.get_step() == 1, "Tutorial state restored")

	# ---- B: save inside a cutaway room, load from elsewhere ------------------
	lm.travel("bedroom_3")
	await _frames(4)
	var host := main.get_node("LocationHost")
	_check(lm.current_id == "bedroom_3", "travelled to bedroom_3")
	_check(host.get_child_count() == 1 and _is_bedroom_3(host.get_child(0)),
		"bedroom_3 cutaway scene loaded (got %s)" % (str(host.get_child(0).scene_file_path) if host.get_child_count() > 0 else "none"))
	standing.adjust("jordan", 0.2)
	investigation.discover_clue("clue_keys")
	observer._on_save_pressed()

	lm.travel("campus")
	await _frames(4)
	_check(lm.current_id == "campus" and world.visible, "travelled back outdoors before loading")
	standing.reset()
	investigation.reset()

	observer._on_load_pressed()
	await _frames(5)
	_check(lm.current_id == "bedroom_3", "LocationManager restored to bedroom_3 (got %s)" % lm.current_id)
	_check(host.get_child_count() == 1 and _is_bedroom_3(host.get_child(0)),
		"bedroom_3 scene re-activated on load (got %s)" % (str(host.get_child(0).scene_file_path) if host.get_child_count() > 0 else "none"))
	_check(main.get("_location") != world and not world.visible, "outdoor world hidden after indoor save load")
	_check(absf(standing.get_standing("jordan") - 0.2) <= 0.001, "Standing restored from indoor save")
	_check(investigation.is_discovered("clue_keys"), "Investigation clue restored from indoor save")

	# cleanup persisted test state
	investigation.reset()
	standing.reset()
	scheduled.reset()
	evidence.reset()
	world_objects.reset()
	tutorial.reset()
	npc_rel.reset()
	main.queue_free()
	await _frames(2)
	lm.reset()
	_finish()
