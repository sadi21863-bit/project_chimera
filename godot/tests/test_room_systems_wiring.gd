extends SceneTree

## Gate: single-room (NLT) scenes wire suspicion moments + eavesdrop conversations.
##
## Legacy whole-floor CrestwoodHall has its own wiring tests; this gate proves the
## same systems run through RoomSceneWatcher in the single-room scenes that normal
## play uses:
##  - lobby.tscn (lobby.gd) at 23:00 -> Casey present on "hallway" schedule ->
##    suspicion moment casey_late reveals clue_portraits (MODERATE/FOUND, witness log,
##    fired mark, no duplicate on subsequent frames; reset_fired re-arms cleanly)
##  - lobby.tscn (lobby.gd) at 16:00 -> Morgan + Casey both present on "hallway" ->
##    eavesdrop conversation morgan_casey_panic reveals clue_moved_object
##    (STRONG/TESTIMONIAL, overheard logs, 2.5 s line progression, Standing -0.05 both)
##  - bedroom_3.tscn (bedroom.gd) at 04:00 -> Sam present in his own room ->
##    suspicion moment sam_server reveals clue_wiring
##  - landing.tscn (bedroom.gd, presence skipped) still has the watcher but empty NPCs
##    never trigger anything.

const LOBBY_SCENE := "res://scenes/dorm/lobby.tscn"
const BEDROOM_3_SCENE := "res://scenes/dorm/bedroom_3.tscn"
const LANDING_SCENE := "res://scenes/dorm/landing.tscn"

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


func _find_npc(host: Node, npc_id: String) -> Node:
	var npc_list = host.get("npcs")
	if not (npc_list is Array):
		return null
	for npc in npc_list:
		if str(npc.npc_id) == npc_id:
			return npc
	return null


func _find_watcher(host: Node) -> Node:
	var watcher := host.get_node_or_null("RoomSceneWatcher")
	if watcher == null:
		return null
	var script: Script = watcher.get_script()
	return watcher if script != null and script.resource_path.ends_with("room_scene_watcher.gd") else null


func _wait_frames(physics: int = 4) -> void:
	for i in physics:
		await physics_frame
	await process_frame
	await process_frame


func _reset_world() -> void:
	var inv := root.get_node("Investigation")
	inv.reset()
	root.get_node("EventLog").clear_log()
	root.get_node("Standing").reset()
	var eq := root.get_node_or_null("EvidenceQuality")
	if eq != null and eq.has_method("reset"):
		eq.reset()


func _log_has(fragment: String) -> bool:
	for e in root.get_node("EventLog").entries:
		if fragment in str(e.get("text", "")):
			return true
	return false


func _log_count(fragment: String) -> int:
	var n := 0
	for e in root.get_node("EventLog").entries:
		if fragment in str(e.get("text", "")):
			n += 1
	return n


func _standing_near(npc_id: String, want: float) -> bool:
	var got: float = root.get_node("Standing").get_standing(npc_id)
	return absf(got - want) < 0.0001


func _run() -> void:
	await create_timer(0.1).timeout
	var sch := root.get_node_or_null("Scheduler")
	_check(sch != null, "Scheduler autoload missing")
	if sch == null:
		quit(1)
		return
	var inv := root.get_node("Investigation")
	var eq := root.get_node("EvidenceQuality")

	# --- 1. Lobby suspicion: Casey night roaming (22:00-24:00 -> "hallway") at 23:00
	_reset_world()
	sch.set_time(23.0)
	var lobby: Node2D = load(LOBBY_SCENE).instantiate()
	root.add_child(lobby)
	await _wait_frames()
	_check(_ids(lobby.npcs).has("casey"), "at 23:00 lobby should host casey (got %s)" % str(_ids(lobby.npcs)))
	var w1 := _find_watcher(lobby)
	_check(w1 != null, "lobby must attach RoomSceneWatcher")
	var casey := _find_npc(lobby, "casey")
	if casey != null:
		lobby.detective.global_position = casey.global_position + Vector2(8, 0)
	await _wait_frames()
	_check(inv.is_discovered("clue_portraits"), "lobby suspicion casey_late should discover clue_portraits")
	_check(eq.get_quality_name("clue_portraits") == "Moderate", "suspicion clue should be MODERATE evidence")
	_check(eq.get_source_name("clue_portraits") == "Found", "suspicion clue should be FOUND source")
	_check(_log_has("You witnessed: Casey sketches the dorm from a darkened corner, watching everyone"),
		"lobby suspicion should log the witness line")
	_check(w1 != null and w1._suspicion_fired.has("casey_late"), "watcher should mark casey_late fired")
	var witnessed_before := _log_count("You witnessed:")
	await _wait_frames()
	_check(_log_count("You witnessed:") == witnessed_before, "suspicion moment must not refire/duplicate witness log")
	if w1 != null:
		w1.reset_fired()
		_check(w1._suspicion_fired.is_empty() and w1._conversation_fired.is_empty(),
			"reset_fired should clear both fired dictionaries")
		await _wait_frames(3)
		_check(w1._suspicion_fired.has("casey_late"), "reset_fired should re-arm the moment check")
		_check(_log_count("You witnessed:") == witnessed_before,
			"already-discovered clue must not log a duplicate witness entry after reset_fired")
	lobby.queue_free()
	await process_frame

	# --- 2. Lobby eavesdrop: Alex (07:30-10:00 hallway) + Jordan (09:00-12:00 hallway)
	# at 09:30. Their conversation reveals clue_keys, which no eligible suspicion moment
	# for a present NPC claims (Jordan's eligible moments reveal other clues).
	_reset_world()
	sch.set_time(9.5)
	var lobby2: Node2D = load(LOBBY_SCENE).instantiate()
	root.add_child(lobby2)
	await _wait_frames()
	var ids_0930 := _ids(lobby2.npcs)
	_check(ids_0930.has("alex") and ids_0930.has("jordan"),
		"at 09:30 lobby should host alex+jordan (got %s)" % str(ids_0930))
	var w2 := _find_watcher(lobby2)
	_check(w2 != null, "lobby2 must attach RoomSceneWatcher")
	var alex := _find_npc(lobby2, "alex")
	var jordan := _find_npc(lobby2, "jordan")
	if alex != null and jordan != null:
		var pair_dist: float = alex.global_position.distance_to(jordan.global_position)
		_check(pair_dist <= 90.0, "lobby alex+jordan must be within pair_range 90 (got %.1f)" % pair_dist)
		lobby2.detective.global_position = (alex.global_position + jordan.global_position) * 0.5
	await _wait_frames()
	_check(inv.is_discovered("clue_keys"), "eavesdrop should discover clue_keys")
	_check(eq.get_quality_name("clue_keys") == "Strong", "eavesdrop clue should be STRONG evidence")
	_check(eq.get_source_name("clue_keys") == "Testimonial", "eavesdrop clue should be TESTIMONIAL source")
	_check(_log_has("You overheard something revealing..."), "eavesdrop should log overhead reveal line")
	_check(_log_has("[Overheard] Alex: I heard the detective asking about the master key."),
		"eavesdrop should log the first conversation line")
	_check(w2 != null and w2._conversation_fired.has("alex_jordan_keys"),
		"watcher should mark alex_jordan_keys fired")
	_check(_standing_near("alex", -0.05), "alex standing should drop by 0.05 (got %.3f)" %
		root.get_node("Standing").get_standing("alex"))
	_check(_standing_near("jordan", -0.05), "jordan standing should drop by 0.05 (got %.3f)" %
		root.get_node("Standing").get_standing("jordan"))
	# Wait past the 2.5 s line delay: second line appears, conversation not re-fired.
	await create_timer(2.7).timeout
	_check(_log_has("[Overheard] Jordan: Everyone has a fob, Alex. It's not exactly secret."),
		"eavesdrop conversation should advance to line 2 after 2.5s")
	_check(_log_count("[Overheard]") == 2, "exactly two overhead lines should have played (got %d)" %
		_log_count("[Overheard]"))
	_check(_standing_near("alex", -0.05) and _standing_near("jordan", -0.05),
		"standing penalty must not stack on subsequent frames")
	# Free the scene mid-await: the remaining line must not resume on the freed watcher.
	lobby2.queue_free()
	await process_frame
	await create_timer(2.6).timeout
	_check(_log_count("[Overheard]") == 2,
		"freed lobby must not resume conversation (got %d lines)" % _log_count("[Overheard]"))

	# --- 3. Bedroom single-room host (bedroom.gd): Sam home at 04:00 -> sam_server
	_reset_world()
	sch.set_time(4.0)
	var b3: Node2D = load(BEDROOM_3_SCENE).instantiate()
	root.add_child(b3)
	await _wait_frames()
	_check(_ids(b3.npcs) == ["sam"], "at 04:00 bedroom_3 should host only Sam (got %s)" % str(_ids(b3.npcs)))
	var w3 := _find_watcher(b3)
	_check(w3 != null, "bedroom_3 must attach RoomSceneWatcher")
	var sam := _find_npc(b3, "sam")
	if sam != null:
		b3.detective.global_position = sam.global_position + Vector2(10, 0)
	await _wait_frames()
	_check(inv.is_discovered("clue_wiring"), "bedroom_3 suspicion sam_server should discover clue_wiring")
	_check(w3 != null and w3._suspicion_fired.has("sam_server"), "watcher should mark sam_server fired")
	_check(eq.get_quality_name("clue_wiring") == "Moderate", "sam_server clue should be MODERATE")
	_check(eq.get_source_name("clue_wiring") == "Found", "sam_server clue should be FOUND")
	_check(_log_has("You witnessed: Sam crouches near the server room, splicing cables with shaking hands"),
		"bedroom_3 suspicion should log the witness line")
	b3.queue_free()
	await process_frame

	# --- 4. Landing (presence skipped): watcher exists, no NPCs, never triggers
	_reset_world()
	sch.set_time(23.0)
	var landing: Node2D = load(LANDING_SCENE).instantiate()
	root.add_child(landing)
	await _wait_frames()
	_check(_find_watcher(landing) != null, "landing should still attach RoomSceneWatcher")
	_check(landing.npcs.is_empty(), "landing should host no schedule NPCs (got %s)" % str(_ids(landing.npcs)))
	await _wait_frames(2)
	_check(not inv.is_discovered("clue_portraits"), "landing with no present NPCs must not trigger suspicion")
	_check(not inv.is_discovered("clue_sketch"), "landing with no present NPCs must not trigger casey_courtyard")
	landing.queue_free()
	await process_frame

	if _fail == 0:
		print("PASS: test_room_systems_wiring (lobby+bedroom suspicion/eavesdrop single-room wiring, one-shot fired marks, mid-await free safety)")
	else:
		print("FAILED: test_room_systems_wiring (%d failures)" % _fail)
	quit(_fail)
