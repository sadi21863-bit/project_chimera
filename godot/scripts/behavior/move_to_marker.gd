extends BTActionLeaf

## Move NPC to schedule target marker via NavigationAgent2D.
##
## WEDGE GUARD - docs/exe-gameplay-validation.md Part 2, anomaly 1 (2026-10-20).
##
## The leaf used to trust `npc.is_navigating()` unconditionally: while it was true the leaf
## returned RUNNING. DormNpc clears its own `_navigating` flag in one place only - when
## `NavigationAgent2D.is_navigation_finished()` becomes true - and that never happens for a
## body that cannot advance: the nav agent holds a valid path and a reachable target, but a
## CharacterBody2D that is physically blocked (wall, furniture, the edge of the nav mesh)
## never gets closer, so `move_and_slide()` cannot make progress and the flag stays true
## forever. The ScheduleBranch sequence then never completed, the root selector never
## advanced to the AIBranch, and the NPC was never AI-eligible: no decision was ever
## published for it and it never acted on one (alex and riley, pinned for a whole session).
##
## The leaf therefore runs its own watchdog. It watches the body for progress; when the move
## is confirmed stuck it ABORTS it - clearing the NPC's navigation state - and reports
## FAILURE. FAILURE is what makes the ScheduleBranch fail, which is what lets the root
## selector fall through to the AIBranch, so a wedged NPC becomes AI-eligible again instead
## of being stuck for the rest of the session.
##
## The successful path is unchanged: a move that arrives still reports SUCCESS, updates
## current_room and logs the arrival.

## Seconds without measurable progress before a move is declared wedged.
const STALL_TIMEOUT_S := 5.0
## Hard cap for one move attempt, progress or not (backstop for a body that creeps).
const MOVE_TIMEOUT_S := 120.0
## Seconds before the same wedged target is attempted again.
const RETRY_COOLDOWN_S := 20.0
## Movement (px) that counts as progress while the stall timer runs.
const PROGRESS_MIN_PX := 2.0

var _waiting := false
var _elapsed := 0.0
var _stalled_for := 0.0
var _travelled := 0.0
var _last_position := Vector2.ZERO
var _tracked := false
## Target whose move was abandoned - it is not retried until the cooldown expires.
var _blocked_target := ""
var _retry_in := 0.0


func tick(delta: float) -> Status:
	var npc: CharacterBody2D = actor as CharacterBody2D
	if npc == null or not npc.has_method("move_to_room"):
		return Status.FAILURE

	var target_room: String = blackboard.get_value("schedule_target_room", "")
	if target_room.is_empty():
		_reset_move()
		return Status.FAILURE

	# Validate the destination before moving. Otherwise move_to_room() returns without
	# navigating, the arrival check below sees is_navigating() == false, and the NPC is
	# teleported logically into a room it never reached.
	if npc.has_method("has_room_marker") and not npc.has_room_marker(target_room):
		EventLog.log_action(
			"%s cannot move to unknown room %s" % [npc.display_name, target_room],
			"error", npc.npc_id)
		_blocked_target = target_room
		_retry_in = RETRY_COOLDOWN_S
		return Status.FAILURE

	if npc.current_room == target_room:
		_reset_move()
		return Status.SUCCESS

	# A previous attempt at this target was abandoned. Report failure (so the tree falls
	# through to the AI branch) until the cooldown expires - re-issuing the move every frame
	# would only wedge the NPC again.
	if _blocked_target == target_room:
		_retry_in -= delta
		if _retry_in > 0.0:
			return Status.FAILURE
		# Cooldown over: try the move again.
		_blocked_target = ""
	elif not _blocked_target.is_empty():
		# A different target - the latch no longer applies.
		_blocked_target = ""

	if not _waiting:
		npc.move_to_room(target_room)
		_waiting = true
		_start_watch(npc)

	if npc.is_navigating():
		_elapsed += delta
		_watch_progress(npc, delta)
		if _stalled_for >= STALL_TIMEOUT_S or _elapsed >= MOVE_TIMEOUT_S:
			_abort(npc, target_room)
			return Status.FAILURE
		return Status.RUNNING

	_waiting = false
	if npc.current_room == target_room or not npc.is_navigating():
		npc.current_room = target_room
		EventLog.log_action("%s arrived at %s" % [npc.display_name, target_room], "movement", npc.npc_id)
		return Status.SUCCESS
	return Status.FAILURE


## Forget the current move attempt. The blocked-target latch is tracked separately.
func _reset_move() -> void:
	_waiting = false
	_elapsed = 0.0
	_stalled_for = 0.0
	_travelled = 0.0
	_tracked = false


## Start watching a fresh move attempt from the NPC's current position.
func _start_watch(npc: CharacterBody2D) -> void:
	_elapsed = 0.0
	_stalled_for = 0.0
	_travelled = 0.0
	_last_position = npc.global_position
	_tracked = true


## Track how far the body actually moved.
##
## A blocked body keeps its position, so the accumulated travel stays below
## PROGRESS_MIN_PX and the stall timer runs out. The travel is accumulated over several
## frames instead of compared frame to frame, so the check does not depend on the frame
## rate (a slow frame moves the body further, a fast one less).
func _watch_progress(npc: CharacterBody2D, delta: float) -> void:
	var pos: Vector2 = npc.global_position
	if not _tracked:
		_last_position = pos
		_tracked = true
		return
	_travelled += pos.distance_to(_last_position)
	_last_position = pos
	if _travelled >= PROGRESS_MIN_PX:
		_travelled = 0.0
		_stalled_for = 0.0
	else:
		_stalled_for += delta


## Abandon a wedged move: clear the NPC's navigation state and report the failure upwards.
func _abort(npc: CharacterBody2D, target_room: String) -> void:
	_reset_move()
	_blocked_target = target_room
	_retry_in = RETRY_COOLDOWN_S
	_clear_navigation(npc)
	EventLog.log_action(
		"%s could not reach %s - movement blocked" % [npc.display_name, target_room],
		"movement", npc.npc_id)


## Clear the NPC's navigation state after a wedged move.
##
## DormNpc clears `_navigating` only when the NavigationAgent2D reports the navigation as
## finished, which never happens for a body that cannot move - so the flag has to be
## cleared from the outside. The agent is also re-pointed at the NPC's current position so
## the engine's own state agrees with it: the agent stops steering at the unreachable
## target and the body comes to a halt.
func _clear_navigation(npc: CharacterBody2D) -> void:
	var agent := _find_nav_agent(npc)
	if agent != null:
		agent.target_position = npc.global_position
	if _has_property(npc, "_navigating"):
		npc.set("_navigating", false)


## The NPC's NavigationAgent2D, if it has one.
func _find_nav_agent(npc: Node) -> NavigationAgent2D:
	var direct := npc.get_node_or_null("NavigationAgent2D")
	if direct is NavigationAgent2D:
		return direct
	for child in npc.get_children():
		if child is NavigationAgent2D:
			return child
	return null


## True when the object exposes a property with that name (script variables included).
func _has_property(obj: Object, property: String) -> bool:
	for info in obj.get_property_list():
		if str(info.get("name", "")) == property:
			return true
	return false
