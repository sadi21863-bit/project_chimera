extends SceneTree

## WorldObjects: the reservation/used-action registry behind NPC interactions.
##
## What this pins:
##   - the catalogue is SearchData.POINTS, so ids, rooms and actions are the real ones;
##   - two NPCs cannot hold the same object at once, and only the holder can release it;
##   - an unknown object cannot be reserved or interacted with;
##   - each action on an object is performed once, in catalogue order.

var failures := 0
var checks := 0
var wo: Node = null


func _check(cond: bool, msg: String) -> void:
	checks += 1
	if not cond:
		failures += 1
		print("FAIL: ", msg)


func _initialize() -> void:
	_run()


func _run() -> void:
	await create_timer(0.1).timeout

	wo = root.get_node_or_null("WorldObjects")
	if wo == null:
		print("FAIL: WorldObjects autoload missing")
		quit(1)
		return

	print("--- world objects ---")
	wo.reset()

	# 1. backed by the real catalogue
	print("[1] catalogue is SearchData.POINTS")
	_check(wo.has_object("hall_board"), "hall_board is a known object")
	_check(not wo.has_object("no_such_object"), "an unknown id is rejected")
	_check(wo.room_of("hall_board") == "hallway",
		"hall_board belongs to the hallway (got '%s')" % wo.room_of("hall_board"))
	_check(wo.label_of("hall_board") != "",
		"a known object has a label (got '%s')" % wo.label_of("hall_board"))
	_check(wo.actions_of("hall_board").size() >= 2,
		"hall_board exposes its authored actions (got %d)" % wo.actions_of("hall_board").size())

	# 2. reservations are exclusive
	print("[2] reservations are exclusive")
	_check(wo.reserve("hall_board", "alex"), "alex can claim hall_board")
	_check(wo.is_reserved("hall_board"), "the claim is recorded")
	_check(wo.reserved_by("hall_board") == "alex", "alex is the holder")
	_check(not wo.reserve("hall_board", "jordan"), "jordan cannot claim a held object")
	_check(wo.reserved_by("hall_board") == "alex", "jordan's refusal did not steal the claim")
	_check(wo.reserve("hall_board", "alex"), "re-claiming your own object is a no-op success")

	wo.release("hall_board", "jordan")
	_check(wo.reserved_by("hall_board") == "alex",
		"a non-holder cannot release the object")

	wo.release("hall_board", "alex")
	_check(not wo.is_reserved("hall_board"), "the holder can release the object")
	_check(wo.reserve("hall_board", "jordan"), "the object can be claimed once released")

	# 3. unknown objects
	print("[3] unknown objects cannot be reserved")
	_check(not wo.reserve("no_such_object", "alex"), "an unknown object cannot be reserved")
	_check(not wo.reserve("hall_board", ""), "an empty npc id cannot reserve")

	# 4. actions are consumed in order, once each
	print("[4] actions are performed once, in order")
	var first: String = wo.first_unused_action("hall_board")
	_check(first != "", "an unused object offers an action")
	wo.mark_action_used("hall_board", first)
	_check(wo.was_action_used("hall_board", first), "the action is marked used")
	var second: String = wo.first_unused_action("hall_board")
	_check(second != first, "the next action is offered (got '%s' then '%s')" % [first, second])

	for action in wo.actions_of("hall_board"):
		wo.mark_action_used("hall_board", str(action.get("id", "")))
	_check(wo.first_unused_action("hall_board") == "",
		"an exhausted object offers no further action")
	_check(wo.first_unused_action("no_such_object") == "",
		"an unknown object offers no action")

	# 5. reset
	print("[5] reset clears state")
	wo.reset()
	_check(not wo.is_reserved("hall_board"), "reset drops reservations")
	_check(not wo.was_action_used("hall_board", first), "reset drops used actions")

	print("--- world objects: %d checks, %d failures ---" % [checks, failures])
	quit(failures)
