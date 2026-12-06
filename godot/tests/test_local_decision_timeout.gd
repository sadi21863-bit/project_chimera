extends SceneTree

## LOCAL decision wall-clock cap (design doc section 9.4).
##
## What this pins:
##   - a LOCAL decision that never resolves is abandoned once the cap expires, and the leaf ends
##     in a state where the NPC can decide again (it is NOT stuck in WAITING);
##   - the cap is configurable and observable - the default is 120 s and a test seam shortens it,
##     so it is not hard-wired;
##   - the cap is LOCAL-only: SERVER and RULE_BASED decisions are not subject to it.
##
## No network, no NobodyWho extension and no model file: AIClient's local provider is swapped
## for a stub that accepts the decision request and never answers it - the exact wedge the cap
## exists to break.

var failures := 0
var checks := 0
var ac: Node = null
var _LeafScript: GDScript = null
var _orig_provider: Node = null
var _orig_use_ai: bool = true
var _orig_server_online: bool = false
var _orig_ai_mode: int = 0

# Beehave Status enum (addons/beehave/nodes/beehave_node.gd): SUCCESS=0, FAILURE=1, RUNNING=2
const ST_SUCCESS := 0
const ST_FAILURE := 1
const ST_RUNNING := 2

## Cap used by this test (seconds). Short enough to keep the test quick, long enough that the
## "not expired yet" tick is deterministic.
const TEST_TIMEOUT_S := 0.35

## Safety net: the body below must reach quit() on its own. If it throws, the tree would spin
## forever and stall the whole suite - so the deadline turns that into a failure.
var _deadline := 20.0
var _finished := false


class FakeNpc:
	extends Node
	var npc_id: String = "t_npc"
	var display_name: String = "Tester"
	var current_room: String = "hallway"
	var executed: Array = []

	func build_ai_context() -> Dictionary:
		return {
			"name": display_name,
			"personality": "methodical",
			"secrets": [],
			"schedule_goal": "idle in hallway",
			"current_room": current_room,
			"nearby_npcs": [],
			"recent_events": [],
		}

	func execute_action(action: Dictionary) -> void:
		executed.append(action)

	func is_action_running() -> bool:
		return false


## Local provider that accepts a decision request and NEVER answers it.
class SilentProvider:
	extends Node
	var decide_calls := 0

	func is_available() -> bool:
		return true

	func is_ready() -> bool:
		return true

	func reload_model() -> void:
		pass

	func decide(_npc_id: String, _persona: String, _prompt: String, _cb: Callable) -> bool:
		decide_calls += 1
		return true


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
		print("FAIL: test_local_decision_timeout timed out (body threw before quit())")
		_finished = true
		quit(1)
		return true
	return false


func _initialize() -> void:
	_run()


func _run() -> void:
	await create_timer(0.1).timeout

	ac = root.get_node_or_null("AIClient")
	_LeafScript = load("res://scripts/behavior/request_ai_decision.gd")

	if ac == null:
		print("FAIL: AIClient autoload missing - cannot run the local decision timeout test")
		_finished = true
		quit(1)
		return
	if _LeafScript == null:
		print("FAIL: request_ai_decision.gd failed to load")
		_finished = true
		quit(1)
		return

	_orig_provider = ac.get("_local_provider")
	_orig_use_ai = ac.use_ai
	_orig_server_online = ac.server_online
	_orig_ai_mode = ac.ai_mode

	print("--- LOCAL decision wall-clock cap ---")

	await _test_cap_is_configurable()
	await _test_timeout_abandons_and_recovers()
	await _test_cap_is_local_only()

	_restore_state()

	print("--- local decision timeout: %d checks, %d failures ---" % [checks, failures])
	_finished = true
	quit(failures)


# ---------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------

func _make_leaf() -> Dictionary:
	var npc := FakeNpc.new()
	var leaf = _LeafScript.new()
	leaf.actor = npc
	leaf.blackboard = Blackboard.new()
	return {"leaf": leaf, "npc": npc}


## LOCAL mode backed by a provider that never answers.
func _use_silent_local_provider() -> SilentProvider:
	var stub := SilentProvider.new()
	ac.use_ai = true
	ac.server_online = false
	ac.set("ai_mode", int(ac.AiMode.AUTO))
	ac.set("_local_provider", stub)
	return stub


## RULE_BASED mode: AIClient answers synchronously.
func _use_rule_based() -> void:
	ac.use_ai = false
	ac.server_online = false
	ac.set("ai_mode", int(ac.AiMode.AUTO))
	ac.set("_local_provider", null)


func _restore_state() -> void:
	ac.use_ai = _orig_use_ai
	ac.server_online = _orig_server_online
	ac.ai_mode = _orig_ai_mode
	if _orig_provider != null:
		ac.set("_local_provider", _orig_provider)


func _state_of(leaf) -> int:
	return int(leaf.get("_state"))


# ---------------------------------------------------------------------------------------
# 1. the cap is configurable / observable, not hard-wired to 120 s
# ---------------------------------------------------------------------------------------

func _test_cap_is_configurable() -> void:
	print("[1] cap is configurable and observable")
	var consts: Dictionary = _LeafScript.get_script_constant_map()
	var def: float = float(consts.get("LOCAL_DECISION_TIMEOUT_S", -1.0))
	_check(def == 120.0, "default cap should be LOCAL_DECISION_TIMEOUT_S = 120 s (got %s)" % str(def))

	var m := _make_leaf()
	var leaf = m["leaf"]
	_check(absf(float(leaf.effective_timeout_s()) - def) < 0.0001,
		"without an override the effective cap is the constant (got %s)" % str(leaf.effective_timeout_s()))

	leaf.set("timeout_override_s", TEST_TIMEOUT_S)
	_check(absf(float(leaf.effective_timeout_s()) - TEST_TIMEOUT_S) < 0.0001,
		"the override drives the effective cap (got %s)" % str(leaf.effective_timeout_s()))

	m["npc"].queue_free()


# ---------------------------------------------------------------------------------------
# 2. a never-resolving LOCAL decision is abandoned, and the NPC can decide again
# ---------------------------------------------------------------------------------------

func _test_timeout_abandons_and_recovers() -> void:
	print("[2] a never-resolving LOCAL decision is abandoned after the cap")
	var stub := _use_silent_local_provider()
	var m := _make_leaf()
	var leaf = m["leaf"]
	leaf.set("timeout_override_s", TEST_TIMEOUT_S)

	_check(int(ac.resolve_mode()) == int(ac.AiMode.LOCAL),
		"the router must resolve LOCAL for this test (got %d)" % int(ac.resolve_mode()))

	var s1: int = leaf.tick(0.0)
	_check(s1 == ST_RUNNING, "local: first tick returns RUNNING (got %d)" % s1)
	_check(stub.decide_calls == 1, "local: exactly one request issued (got %d)" % stub.decide_calls)
	_check(_state_of(leaf) == int(_LeafScript.State.WAITING),
		"local: the leaf waits for the answer (got %d)" % _state_of(leaf))
	_check(bool(leaf.get("_local_capped")),
		"local: a LOCAL request must be subject to the cap")

	# before the cap: still waiting, nothing published
	await create_timer(TEST_TIMEOUT_S * 0.4).timeout
	leaf.tick(0.0)
	_check(_state_of(leaf) == int(_LeafScript.State.WAITING),
		"local: the leaf still waits before the cap expires (got %d)" % _state_of(leaf))
	_check(leaf.blackboard.get_value("ai_action", null) == null,
		"local: nothing is published before the cap expires")

	# after the cap: the decision is abandoned and the rule-based one is published
	await create_timer(TEST_TIMEOUT_S).timeout
	var s2: int = leaf.tick(0.0)
	_check(s2 == ST_SUCCESS,
		"local: the abandoned decision resolves instead of hanging (got %d)" % s2)
	_check(_state_of(leaf) != int(_LeafScript.State.WAITING),
		"local: the leaf is not stuck in WAITING (got %d)" % _state_of(leaf))

	var action = leaf.blackboard.get_value("ai_action", null)
	_check(action is Dictionary and not action.is_empty(),
		"local: the rule-based action reached the blackboard (got %s)" % str(action))
	_check(action is Dictionary and str(action.get("action", "")) != "",
		"local: the published action names an action (got %s)" % str(action))
	_check(str(leaf.blackboard.get_value("ai_source", "")) == "rule_based",
		"local: the fallback is the rule-based decision (got %s)" % str(leaf.blackboard.get_value("ai_source", "")))
	_check(int(leaf.blackboard.get_value("ai_decision_seq", -1)) >= 0,
		"local: the decision sequence was bumped, so the AwaitingAI gate re-arms")

	# the NPC can decide again: a new decision window (the gate bumps the epoch) re-arms the leaf
	leaf.blackboard.set_value("ai_decision_epoch",
		int(leaf.blackboard.get_value("ai_decision_epoch", 0)) + 1)
	var s3: int = leaf.tick(0.0)
	_check(s3 == ST_RUNNING, "local: the leaf re-arms for the next window (got %d)" % s3)
	_check(stub.decide_calls == 2, "local: a new decision is requested (got %d)" % stub.decide_calls)
	_check(_state_of(leaf) == int(_LeafScript.State.WAITING),
		"local: the leaf waits for the new decision (got %d)" % _state_of(leaf))

	m["npc"].queue_free()
	# Hand the real provider back before the stub is freed, so nothing can query a node that
	# is queued for deletion.
	ac.set("_local_provider", _orig_provider)
	stub.queue_free()


# ---------------------------------------------------------------------------------------
# 3. the cap is LOCAL-only
# ---------------------------------------------------------------------------------------

func _test_cap_is_local_only() -> void:
	print("[3] the cap applies to LOCAL only")
	var m := _make_leaf()
	var leaf = m["leaf"]

	_check(bool(leaf.mode_is_capped(int(ac.AiMode.LOCAL))),
		"LOCAL decisions are subject to the cap")
	_check(not bool(leaf.mode_is_capped(int(ac.AiMode.SERVER))),
		"SERVER decisions are not subject to the cap (bounded by the HTTP timeout)")
	_check(not bool(leaf.mode_is_capped(int(ac.AiMode.RULE_BASED))),
		"RULE_BASED decisions are not subject to the cap (answered synchronously)")
	_check(not bool(leaf.mode_is_capped(int(ac.AiMode.AUTO))),
		"an unresolved AUTO is not subject to the cap")
	m["npc"].queue_free()

	# RULE_BASED: the answer arrives synchronously, no cap is armed and the leaf never waits
	_use_rule_based()
	var m2 := _make_leaf()
	var rb_leaf = m2["leaf"]
	rb_leaf.set("timeout_override_s", 0.01)
	var s: int = rb_leaf.tick(0.0)
	_check(not bool(rb_leaf.get("_local_capped")),
		"a RULE_BASED request must not arm the cap")
	_check(_state_of(rb_leaf) != int(_LeafScript.State.WAITING),
		"a RULE_BASED decision resolves without waiting (state %d)" % _state_of(rb_leaf))
	_check(s == ST_RUNNING, "rule_based: first tick returns RUNNING (got %d)" % s)
	m2["npc"].queue_free()
