extends SceneTree

## Regression test for the navigation wedge.
##
## Defect (docs/exe-gameplay-validation.md Part 2, anomaly 1 - 2026-10-20):
## two NPCs (alex, riley) never became AI-eligible. Their ScheduleBranch stayed inside
## MoveToMarker because the NPC's `_navigating` flag never cleared: DormNpc clears it in one
## place only - when `NavigationAgent2D.is_navigation_finished()` becomes true - and that
## never happens for a body that cannot advance. The path was "valid and reachable" as the
## nav server reported it, but the body could not physically follow it, so the flag stayed
## true for the whole session. The ScheduleBranch sequence therefore never completed, the
## root selector never reached the AIBranch, and no decision was ever published for those
## NPCs (their `ai_decision_seq` key was never even created).
##
## The physical blockage itself was caused by the navigation mesh, not by this leaf: the
## shipped NavigationPolygon was authored flush against the wall faces with no agent
## radius, so a 20 px body following a path that hugged a wall overlapped that wall and
## wedged on its corner. That root cause and its regression test live in
## test_nav_reachability.gd; the tree below is deliberately a stub so this test pins the
## watchdog contract in isolation.
##
## What this pins:
##   - a stuck/blocked agent clears its navigation state within a bounded number of frames;
##   - the leaf reports FAILURE (not RUNNING) so the tree can fall through to the AI branch;
##   - the tree really does reach the AI branch for a stuck NPC - and keeps reaching it;
##   - the leaf does not re-issue the wedged move every frame;
##   - a move that works still behaves exactly as before: SUCCESS, current_room updated,
##     arrival logged.
##
## No game scene, no network, no model: the NPC is a stub that mimics DormNpc's navigation
## API, and the tree is the real beehave composition (selector -> schedule sequence + AI
## sequence) built from the real leaves.

var failures := 0
var checks := 0

## Safety net: the body below must reach quit() on its own. If it throws, the tree would spin
## forever and stall the whole suite - so the deadline turns that into a failure.
var _deadline := 30.0
var _finished := false

# Beehave Status enum (addons/beehave/nodes/beehave_node.gd): SUCCESS=0, FAILURE=1, RUNNING=2
const ST_SUCCESS := 0
const ST_FAILURE := 1
const ST_RUNNING := 2

## Simulated frame length used by the test.
const FRAME := 0.1
## Upper bound on the frames a wedged agent may take to clear its navigation state.
## The leaf's own stall timeout is 5 s, i.e. 50 such frames; 120 leaves headroom.
const MAX_FRAMES := 120
## Lower bound: the move must be given a chance before it is declared wedged.
const MIN_FRAMES := 45


## Stand-in for DormNpc: the navigation API the leaf uses, plus the `_navigating` flag the
## real NPC clears only when the nav agent reports the navigation as finished.
class StubNpc:
	extends CharacterBody2D
	var npc_id: String = "t_npc"
	var display_name: String = "Tester"
	var current_room: String = "bedroom_1"
	var move_calls: int = 0
	## "stuck"  - the body never advances and the navigation never finishes (the wedge)
	## "arrive" - the navigation finishes at once
	## "walk"   - the body advances every frame and arrives after `walk_ticks` frames
	var mode: String = "stuck"
	var walk_ticks: int = 3
	var _navigating: bool = false
	var _ticks: int = 0

	func move_to_room(_room_id: String) -> void:
		move_calls += 1
		_navigating = true
		_ticks = 0

	func is_navigating() -> bool:
		if not _navigating:
			return false
		_ticks += 1
		match mode:
			"stuck":
				return true
			"arrive":
				_navigating = false
				return false
			_:
				position += Vector2(8.0, 0.0)
				if _ticks >= walk_ticks:
					_navigating = false
					return false
				return true


## Stand-in for the AI branch: records that the tree reached it.
class CountingAiLeaf:
	extends BTActionLeaf
	var ticks: int = 0

	func tick(_delta: float) -> Status:
		ticks += 1
		return Status.SUCCESS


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
		print("FAIL: test_navigation_wedge timed out (body threw before quit())")
		_finished = true
		quit(1)
		return true
	return false


func _initialize() -> void:
	_run()


func _run() -> void:
	await create_timer(0.1).timeout

	print("--- navigation wedge ---")

	await _test_stuck_agent_clears_navigation()
	await _test_tree_falls_through_to_ai_branch()
	await _test_working_move_still_succeeds()
	await _test_real_npc_navigation_state_cleared()

	print("--- navigation wedge: %d checks, %d failures ---" % [checks, failures])
	_finished = true
	quit(failures)


# ---------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------

## The real beehave composition the NPC ships with:
##   RootSelector (selector)
##     ScheduleBranch (sequence): ScheduleActive -> MoveToMarker -> IdleAtLocation
##     AIBranch (sequence): <counting leaf>
##
## The beehave scripts are loaded at runtime on purpose: beehave_tree.gd references the
## Scheduler autoload, and a compile-time dependency on it would fail while the autoload
## singletons are not yet registered (the same limitation `--check-only` has).
func _build_tree(npc: Node, bb: Blackboard) -> Dictionary:
	var selector = load("res://addons/beehave/nodes/composites/selector.gd").new()
	var schedule = load("res://addons/beehave/nodes/composites/sequence.gd").new()
	selector.add_child(schedule)
	var schedule_active = load("res://scripts/behavior/schedule_active.gd").new()
	schedule.add_child(schedule_active)
	var move_leaf = load("res://scripts/behavior/move_to_marker.gd").new()
	schedule.add_child(move_leaf)
	var idle_leaf = load("res://scripts/behavior/idle_at_location.gd").new()
	schedule.add_child(idle_leaf)

	var ai_branch = load("res://addons/beehave/nodes/composites/sequence.gd").new()
	selector.add_child(ai_branch)
	var ai_leaf := CountingAiLeaf.new()
	ai_branch.add_child(ai_leaf)

	_propagate(selector, npc, bb)
	return {"tree": selector, "selector": selector, "ai_leaf": ai_leaf, "move_leaf": move_leaf}


## Mirror BehaviorTree._setup_children: every node gets the actor and the blackboard.
func _propagate(node: Node, actor: Node, bb: Blackboard) -> void:
	for child in node.get_children():
		var bee := child as BeehaveNode
		if bee == null:
			continue
		bee.actor = actor
		bee.blackboard = bb
		_propagate(child, actor, bb)


## The EventLog lines recorded for one NPC.
func _log_lines(npc_id: String) -> Array:
	var log := root.get_node_or_null("EventLog")
	if log == null:
		return []
	return log.get_filtered(npc_id)


# ---------------------------------------------------------------------------------------
# 1. a stuck agent clears its navigation state within a bounded number of frames
# ---------------------------------------------------------------------------------------

func _test_stuck_agent_clears_navigation() -> void:
	print("[1] a stuck agent clears its navigation state")
	var npc := StubNpc.new()
	npc.mode = "stuck"
	npc.current_room = "bedroom_1"
	var bb := Blackboard.new()
	bb.set_value("schedule_target_room", "kitchen")
	var t := _build_tree(npc, bb)
	var selector = t["selector"]
	var move_leaf = t["move_leaf"]

	var status: int = selector.tick(FRAME)
	_check(status == ST_RUNNING,
		"a move in progress must report RUNNING (got %d)" % status)
	_check(npc.is_navigating(), "the move must have been started")
	_check(npc.move_calls == 1, "the move must be started once (got %d calls)" % npc.move_calls)

	# The wedge: the body never advances, so the navigation never finishes.
	var frames := 0
	var leaf_status: int = ST_RUNNING
	while frames < MAX_FRAMES:
		frames += 1
		leaf_status = int(move_leaf.tick(FRAME))
		if not npc.is_navigating():
			break

	_check(not npc.is_navigating(),
		"a stuck agent must clear its navigation state within %d frames (still navigating after %d)"
			% [MAX_FRAMES, frames])
	_check(frames >= MIN_FRAMES,
		"the move must be given a chance before it is declared wedged (gave up after %d frames)"
			% frames)
	_check(frames <= MAX_FRAMES,
		"a stuck agent must not stay wedged for more than %d frames (gave up after %d)"
			% [MAX_FRAMES, frames])
	_check(leaf_status == ST_FAILURE,
		"a wedged move must report FAILURE upwards, not RUNNING (got %d)" % leaf_status)

	# The failure is reported, not swallowed.
	var reported := false
	for line in _log_lines(npc.npc_id):
		if str(line).contains("could not reach"):
			reported = true
	_check(reported, "the abandoned move must be reported (EventLog lines: %s)"
		% str(_log_lines(npc.npc_id)))

	selector.free()
	npc.free()


# ---------------------------------------------------------------------------------------
# 2. the tree falls through to the AI branch for a wedged NPC
# ---------------------------------------------------------------------------------------

func _test_tree_falls_through_to_ai_branch() -> void:
	print("[2] the tree falls through to the AI branch")
	var npc := StubNpc.new()
	npc.mode = "stuck"
	npc.current_room = "bedroom_1"
	var bb := Blackboard.new()
	bb.set_value("schedule_target_room", "kitchen")
	var t := _build_tree(npc, bb)
	var selector = t["selector"]
	var ai_leaf = t["ai_leaf"]

	# While the move is in flight the schedule branch holds the tree: the AI branch is
	# unreachable - that is exactly the wedge being fixed.
	var status: int = selector.tick(FRAME)
	_check(status == ST_RUNNING, "the wedged schedule branch must report RUNNING (got %d)" % status)
	_check(ai_leaf.ticks == 0,
		"the AI branch must not be reached while the move is in flight (ticks %d)" % ai_leaf.ticks)

	var frames := 0
	while frames < MAX_FRAMES and ai_leaf.ticks == 0:
		frames += 1
		selector.tick(FRAME)

	_check(ai_leaf.ticks > 0,
		"the tree must reach the AI branch once the move is abandoned (frames %d)" % frames)
	_check(frames <= MAX_FRAMES,
		"the AI branch must become reachable within %d frames (took %d)" % [MAX_FRAMES, frames])
	_check(not npc.is_navigating(),
		"the navigation state must be cleared when the tree falls through")

	# The wedge must not come back: the AI branch stays reachable and the leaf does not
	# re-issue the wedged move every frame.
	var ticks_before: int = ai_leaf.ticks
	for i in range(10):
		selector.tick(FRAME)
	_check(ai_leaf.ticks > ticks_before,
		"the AI branch must stay reachable for a wedged NPC")
	_check(npc.move_calls == 1,
		"the leaf must not re-issue the wedged move every frame (got %d calls)" % npc.move_calls)

	selector.free()
	npc.free()


# ---------------------------------------------------------------------------------------
# 3. a move that works still behaves exactly as before
# ---------------------------------------------------------------------------------------

func _test_working_move_still_succeeds() -> void:
	print("[3] a move that works still succeeds")
	var npc := StubNpc.new()
	npc.mode = "walk"
	npc.current_room = "bedroom_1"
	var bb := Blackboard.new()
	bb.set_value("schedule_target_room", "kitchen")
	var t := _build_tree(npc, bb)
	var selector = t["selector"]
	var move_leaf = t["move_leaf"]

	var status: int = selector.tick(FRAME)
	_check(status == ST_RUNNING, "the first tick of a move in progress is RUNNING (got %d)" % status)

	var leaf_status: int = ST_RUNNING
	for i in range(60):
		leaf_status = int(move_leaf.tick(FRAME))
		if leaf_status == ST_SUCCESS:
			break

	_check(leaf_status == ST_SUCCESS, "a normal move must end in SUCCESS (got %d)" % leaf_status)
	_check(npc.current_room == "kitchen",
		"a normal move must update current_room (got %s)" % npc.current_room)
	_check(npc.move_calls == 1, "a normal move is started once (got %d calls)" % npc.move_calls)

	var arrived := false
	for line in _log_lines(npc.npc_id):
		if str(line).contains("arrived at kitchen"):
			arrived = true
	_check(arrived, "a normal move must log the arrival (lines: %s)" % str(_log_lines(npc.npc_id)))

	selector.free()
	npc.free()


# ---------------------------------------------------------------------------------------
# 4. the abort clears the REAL DormNpc's navigation state
# ---------------------------------------------------------------------------------------

func _test_real_npc_navigation_state_cleared() -> void:
	print("[4] the abort clears the real NPC's navigation state")
	var scene: PackedScene = load("res://scenes/npcs/npc.tscn")
	if scene == null:
		_check(false, "npc.tscn must load")
		return
	var npc = scene.instantiate()
	root.add_child(npc)
	await create_timer(0.05).timeout

	# Simulate the wedge on the real NPC class: it is navigating and will never finish.
	npc.set("_navigating", true)
	_check(npc.is_navigating(), "the real NPC must report itself as navigating before the abort")

	var leaf = load("res://scripts/behavior/move_to_marker.gd").new()
	_check(leaf.has_method("_clear_navigation"),
		"the leaf must expose a way to abort a wedged navigation")
	if leaf.has_method("_clear_navigation"):
		leaf.call("_clear_navigation", npc)
		_check(not npc.is_navigating(),
			"the abort must clear the real NPC's navigation state (is_navigating still true)")
	var nav := npc.get_node_or_null("NavigationAgent2D")
	_check(nav is NavigationAgent2D, "the real NPC must have a NavigationAgent2D")
	if nav is NavigationAgent2D:
		_check(nav.target_position.is_equal_approx(npc.global_position),
			"the nav agent must be re-pointed at the NPC (agent %s, npc %s)"
				% [str(nav.target_position), str(npc.global_position)])

	leaf.free()
	root.remove_child(npc)
	npc.free()
