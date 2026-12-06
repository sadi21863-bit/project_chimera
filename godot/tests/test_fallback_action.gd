extends SceneTree

## Regression test for the rule-based fallback's room targeting.
##
## Defect (docs/exe-gameplay-validation.md Part 2, anomaly 2 - 2026-10-20):
## `_fallback_action()` mapped ANY schedule goal that contained "bedroom" to the hard-coded
## room id "bedroom_1", whatever bedroom the goal actually named and whoever the NPC was.
## Every bedroom-dwelling NPC was therefore dragged out of its own room and the schedule
## walked it back: 29 "decided to move to bedroom_1" lines in one 5-game-hour session, 6
## round trips for a single NPC.
##
## What this pins:
##   - a goal that names a specific room is honoured as written ("sleep in bedroom_3" ->
##     bedroom_3, not bedroom_1);
##   - a goal that names no specific room falls back to the NPC's OWN current room;
##   - the fallback NEVER invents a destination - in particular it never answers
##     "bedroom_1" for a goal that names a different bedroom;
##   - the shared-room cases (kitchen / common_room / bathroom / hallway) still move the
##     NPC, and an NPC that is already in the goal room still idles;
##   - the decision is deterministic and offline: no server, no NobodyWho extension, no
##     model file, no state - the same context always yields the same action.
##
## The fallback is AIClient's rule-based policy, so the test drives the real autoload
## through its real entry point.

var failures := 0
var checks := 0
var ac: Node = null

## Safety net: the body below must reach quit() on its own. If it throws, the tree would spin
## forever and stall the whole suite - so the deadline turns that into a failure.
var _deadline := 20.0
var _finished := false

const BEDROOMS := [
	"bedroom_1", "bedroom_2", "bedroom_3", "bedroom_4", "bedroom_5", "bedroom_6",
]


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
		print("FAIL: test_fallback_action timed out (body threw before quit())")
		_finished = true
		quit(1)
		return true
	return false


func _initialize() -> void:
	_run()


func _run() -> void:
	await create_timer(0.1).timeout

	ac = root.get_node_or_null("AIClient")
	if ac == null:
		print("FAIL: AIClient autoload missing - cannot run the fallback test")
		_finished = true
		quit(1)
		return

	print("--- rule-based fallback room targeting ---")

	await _test_goal_names_room()
	await _test_goal_without_room_targets_current_room()
	await _test_never_invents_a_bedroom()
	await _test_shared_rooms_unchanged()
	await _test_deterministic()

	print("--- fallback action: %d checks, %d failures ---" % [checks, failures])
	_finished = true
	quit(failures)


# ---------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------

## The rule-based decision for a context shaped like DormNpc.build_ai_context().
func _fallback(current_room: String, goal: String) -> Dictionary:
	return ac.call("_fallback_action", {
		"npc_id": "t_npc",
		"name": "Tester",
		"personality": "methodical",
		"schedule_goal": goal,
		"current_room": current_room,
		"nearby_npcs": [],
		"recent_events": [],
		"game_hour": 8.0,
		"game_day": 1,
		"secrets": [],
	})


## The room an action sends the NPC to ("" when the action does not move the NPC).
func _target_of(action: Dictionary) -> String:
	if str(action.get("action", "")) != "move":
		return ""
	return str(action.get("target_room", ""))


# ---------------------------------------------------------------------------------------
# 1. a goal that names a room is honoured as written
# ---------------------------------------------------------------------------------------

func _test_goal_names_room() -> void:
	print("[1] a goal that names a room is honoured as written")
	var a := _fallback("bedroom_2", "visit bedroom_5")
	_check(_target_of(a) == "bedroom_5",
		"a goal naming bedroom_5 must target bedroom_5 (got %s)" % str(a))

	var b := _fallback("hallway", "have breakfast in kitchen")
	_check(_target_of(b) == "kitchen",
		"a goal naming the kitchen must target the kitchen (got %s)" % str(b))

	# Already where the goal wants it: stay put.
	var c := _fallback("bedroom_3", "sleep in bedroom_3")
	_check(_target_of(c) == "",
		"an NPC already in the room its goal names must not be moved (got %s)" % str(c))
	_check(str(c.get("action", "")) == "idle",
		"staying put is an idle action (got %s)" % str(c))


# ---------------------------------------------------------------------------------------
# 2. a goal without a specific room resolves to the NPC's own room
# ---------------------------------------------------------------------------------------

func _test_goal_without_room_targets_current_room() -> void:
	print("[2] a goal without a specific room targets the NPC's own room")
	for room in BEDROOMS:
		var action := _fallback(room, "go to the bedroom")
		var target := _target_of(action)
		_check(target == "" or target == room,
			"a category goal must not send the NPC out of its own room (room %s, got %s)"
				% [room, str(action)])
		_check(not target.begins_with("bedroom") or target == room,
			"a category goal must not pick a bedroom at all (room %s, got %s)" % [room, str(action)])

	# Same for the other categories: no specific room named -> no invented destination.
	for goal in ["have a wash", "relax in the common area", "wander", "study for the exam"]:
		var action := _fallback("bedroom_4", goal)
		var target := _target_of(action)
		_check(target == "" or target == "bedroom_4",
			"a goal that names no room id must not invent a destination (goal '%s', got %s)"
				% [goal, str(action)])


# ---------------------------------------------------------------------------------------
# 3. the fallback never invents a bedroom
# ---------------------------------------------------------------------------------------

func _test_never_invents_a_bedroom() -> void:
	print("[3] the fallback never invents a bedroom")
	for room in BEDROOMS:
		var action := _fallback(room, "sleep in %s" % room)
		var target := _target_of(action)
		_check(target == "" or target == room,
			"a goal naming %s must not send the NPC to %s (got %s)" % [room, target, str(action)])

	# The exact regression: a bedroom-dwelling NPC whose goal names its OWN bedroom must
	# never be told to go to bedroom_1 (that is what produced the round trips).
	for room in BEDROOMS:
		if room == "bedroom_1":
			continue
		var action := _fallback(room, "sleep in %s" % room)
		_check(_target_of(action) != "bedroom_1",
			"an NPC in %s must never be sent to bedroom_1 (got %s)" % [room, str(action)])

	# A goal that names no bedroom at all must not produce a bedroom move.
	var other := _fallback("bedroom_4", "wander around the dorm")
	_check(not str(other.get("target_room", "")).begins_with("bedroom"),
		"a goal that names no bedroom must not produce a bedroom move (got %s)" % str(other))


# ---------------------------------------------------------------------------------------
# 4. the shared-room cases are unchanged
# ---------------------------------------------------------------------------------------

func _test_shared_rooms_unchanged() -> void:
	print("[4] the shared-room cases still move the NPC")
	_check(_target_of(_fallback("hallway", "breakfast in kitchen")) == "kitchen",
		"a kitchen goal still moves the NPC to the kitchen")
	_check(_target_of(_fallback("bedroom_1", "socialize in common_room")) == "common_room",
		"a common_room goal still moves the NPC to the common room")
	_check(_target_of(_fallback("bedroom_1", "wash up in bathroom")) == "bathroom",
		"a bathroom goal still moves the NPC to the bathroom")
	_check(_target_of(_fallback("bedroom_1", "ra rounds in hallway")) == "hallway",
		"a hallway goal still moves the NPC to the hallway")

	# Already there -> idle (unchanged behaviour).
	var idle := _fallback("kitchen", "breakfast in kitchen")
	_check(str(idle.get("action", "")) == "idle",
		"an NPC already in the goal room still idles (got %s)" % str(idle))

	# The action shape is unchanged: an action plus the schedule-fallback reason.
	var move := _fallback("hallway", "breakfast in kitchen")
	_check(move.has("action") and move.has("reason"),
		"the fallback action keeps its shape (got %s)" % str(move))
	_check(str(move.get("reason", "")) == "schedule fallback",
		"the fallback action keeps the 'schedule fallback' reason (got %s)" % str(move))


# ---------------------------------------------------------------------------------------
# 5. the fallback is deterministic
# ---------------------------------------------------------------------------------------

func _test_deterministic() -> void:
	print("[5] the fallback is deterministic")
	for room in BEDROOMS:
		var first := str(_fallback(room, "sleep in %s" % room))
		var second := str(_fallback(room, "sleep in %s" % room))
		_check(first == second,
			"the same context must always produce the same decision (got %s then %s)"
				% [first, second])
