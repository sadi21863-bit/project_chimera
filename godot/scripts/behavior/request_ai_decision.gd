extends BTActionLeaf

## Request one AI decision per decision window from AIClient (Phase 3).
##
## CHI-003 - explicit lifecycle instead of the old single `_pending` boolean:
##
##     IDLE -> WAITING -> READY -> CONSUMED      (or WAITING -> FAILED)
##
## Why: `_pending` used to serve double duty as "no request issued yet" and "the response has
## already been handled". The callback cleared it the instant a response arrived, so the next
## tick matched the "not requested yet" branch again: it wiped `_result`, issued a duplicate
## request and returned RUNNING. The SUCCESS block below - the only place `ai_action` is ever
## published - was unreachable, so NPC AI never executed anything (not even the rule-based
## fallback, which flows through the same leaf).
##
## Contract (test_chi002_decision_lifecycle.gd):
##   - exactly one request per decision window, regardless of how many ticks occur while it
##     is in flight;
##   - a completed callback reaches blackboard "ai_action" exactly once, on a later tick;
##   - a late/duplicate delivery can never overwrite a settled decision;
##   - an unusable response resolves to FAILED instead of hanging RUNNING forever.
##
## LOCAL wall-clock cap (design doc section 9.4):
##
## A downloaded 1 B model was measured at 90 s+ per decision on this hardware class, and this
## leaf held WAITING with no deadline - one slow LOCAL decision froze that NPC for as long as
## the model cared to think. The leaf now caps the LOCAL wait; when the cap expires the decision
## is abandoned and the rule-based decision is taken instead (the same shape AIClient delivers
## when a local answer comes back unusable), so the NPC keeps acting and the decision window
## closes normally instead of hanging.
##
## Scope - LOCAL only. A SERVER decision is already bounded by AIClient's HTTP timeout
## (DECIDE_TIMEOUT_SECONDS) and a RULE_BASED decision arrives synchronously, so neither may
## change semantics here. Mode seam: the leaf samples AIClient.resolve_mode() at request time
## (the same resolution the router itself performs) and arms the deadline only for LOCAL.
##
## The CHI-002/CHI-003 state machine is unchanged - a timeout travels WAITING -> READY ->
## CONSUMED, i.e. exactly the path a normal answer takes, so the contract above still holds.

enum State { IDLE, WAITING, READY, CONSUMED, FAILED }

const KEY_ACTION := "ai_action"
const KEY_SOURCE := "ai_source"
## Bumped every time a decision is published. AwaitingAI restarts its cooldown from this.
const KEY_SEQ := "ai_decision_seq"
## Bumped by AwaitingAI when a new decision window opens - the only thing that re-arms us
## from CONSUMED, so ticks that follow a consumed decision can never fire a second request.
const KEY_EPOCH := "ai_decision_epoch"

## Wall-clock cap for a single LOCAL decision. Measured 90 s+ per decision for a 1 B model on
## this hardware class, so 120 s is generous but finite: past it the decision is abandoned and
## the rule-based decision is used.
const LOCAL_DECISION_TIMEOUT_S := 120.0

var _state: int = State.IDLE
var _result: Dictionary = {}
var _epoch_seen := -1  # sentinel: synced from the blackboard on the first tick
## Context of the request in flight - kept so a timed-out LOCAL decision can still be turned
## into the rule-based decision the router would have produced for it.
var _context: Dictionary = {}
## Wall-clock deadline of the in-flight LOCAL request (0 = no cap armed). Wall clock, not an
## accumulated delta: this leaf is only ticked when the AwaitingAI gate opens (once per
## decision window), so a delta counter would advance far slower than real time.
var _deadline_ms: int = 0
## True while the in-flight request is subject to the LOCAL cap.
var _local_capped: bool = false

## Test seam: when > 0 this replaces LOCAL_DECISION_TIMEOUT_S for this leaf, so a test can use a
## fraction of a second instead of 120 s. Negative (the default) = use the constant.
var timeout_override_s: float = -1.0


func tick(_delta: float) -> Status:
	var npc = actor
	if npc == null or not npc.has_method("build_ai_context"):
		return Status.FAILURE

	if _epoch_seen < 0:
		_epoch_seen = int(blackboard.get_value(KEY_EPOCH, 0))

	match _state:
		State.IDLE:
			_result = {}
			_state = State.WAITING
			var context: Dictionary = npc.build_ai_context()
			_context = context
			_arm_local_cap()
			AIClient.request_decision(npc.npc_id, context, _on_response)
			# The response may already have landed: RULE_BASED and the local provider both call
			# back synchronously, before request_decision returns. Publication is deliberately
			# deferred to the next tick so "request issued" always reports RUNNING exactly once
			# and the caller can never observe a half-published decision.
			return Status.RUNNING

		State.WAITING:
			# In flight. Never issue a second request for the same decision window.
			if _local_cap_expired():
				# The local runtime did not answer in time. Abandon the decision and take the
				# rule-based one instead, so the NPC is not frozen for the rest of the model's
				# think time. Publication goes through the normal path (READY -> CONSUMED), so
				# the decision window closes exactly like an answered one.
				_time_out()
				_publish()
				return Status.SUCCESS
			return Status.RUNNING

		State.READY:
			_publish()
			return Status.SUCCESS

		State.CONSUMED:
			# A new window opened: re-arm and fall through so the request is issued now
			# rather than a wasted cycle later.
			var epoch := int(blackboard.get_value(KEY_EPOCH, 0))
			if epoch != _epoch_seen:
				_epoch_seen = epoch
				_state = State.IDLE
				return tick(_delta)
			return Status.FAILURE

		State.FAILED:
			_state = State.IDLE
			return Status.FAILURE

	return Status.FAILURE


## Called for every provider/scheduler delivery. Ignores anything that arrives once the
## decision has already settled (duplicate or stale callbacks).
func _on_response(response) -> void:
	if _state != State.WAITING:
		return

	var action = response.get("action") if response is Dictionary else null
	var usable: bool = response is Dictionary \
		and response.has("action") \
		and action != null \
		and not (action is Dictionary and action.is_empty())

	if usable:
		_result = response
		_state = State.READY
	else:
		_result = {}
		_state = State.FAILED


func _publish() -> void:
	blackboard.set_value(KEY_ACTION, _result.get("action", {}))
	blackboard.set_value(KEY_SOURCE, str(_result.get("source", "unknown")))
	blackboard.set_value(KEY_SEQ, int(blackboard.get_value(KEY_SEQ, -1)) + 1)
	_result = {}
	_state = State.CONSUMED


# --- LOCAL wall-clock cap ---

## The cap that applies to this leaf, in seconds (the constant, or the test override).
func effective_timeout_s() -> float:
	if timeout_override_s > 0.0:
		return timeout_override_s
	return LOCAL_DECISION_TIMEOUT_S


## True when a decision issued while `mode` is effective must respect the LOCAL cap.
##
## Only the local runtime needs a cap: a SERVER decision is bounded by AIClient's HTTP timeout
## (DECIDE_TIMEOUT_SECONDS) and a RULE_BASED decision arrives synchronously. An unresolved
## AUTO is treated as "not capped" - AIClient resolves it before it answers.
func mode_is_capped(mode: int) -> bool:
	return mode == int(AIClient.AiMode.LOCAL)


## Arm the LOCAL cap for the request that is about to be issued.
##
## The mode is sampled here, before AIClient.request_decision, because the router resolves AUTO
## itself - sampling the same way keeps the leaf's idea of "who is going to answer" in step with
## the decision the router actually takes.
func _arm_local_cap() -> void:
	_local_capped = false
	_deadline_ms = 0
	if AIClient == null:
		return
	if not mode_is_capped(int(AIClient.resolve_mode())):
		return
	_local_capped = true
	_deadline_ms = Time.get_ticks_msec() + int(effective_timeout_s() * 1000.0)


## True once the in-flight LOCAL request has outlived its cap.
func _local_cap_expired() -> bool:
	return _local_capped and Time.get_ticks_msec() >= _deadline_ms


## Abandon an unanswered LOCAL decision and fall back to the rule-based decision.
##
## The result carries the same shape AIClient delivers when a local answer comes back
## unusable ("action" + source "rule_based"), so ExecuteAction picks it up exactly like any
## other decision and the gate re-arms through the ai_decision_seq bump in _publish().
func _time_out() -> void:
	_result = {
		"action": _rule_based_action(_context),
		"source": "rule_based",
	}
	_state = State.READY


## The rule-based action for `context`.
##
## AIClient owns the rule-based policy (its _fallback_action helper builds the same "move to
## the scheduled room, else idle" decision the rule-based and server paths deliver), so we ask
## it for that decision instead of keeping a second copy of the policy in this leaf. The helper
## is private by convention, hence the guarded dynamic call: if AIClient ever renames it, we
## degrade to a plain idle rather than wedging the NPC.
func _rule_based_action(context: Dictionary) -> Dictionary:
	if AIClient != null and AIClient.has_method("_fallback_action"):
		var action = AIClient.call("_fallback_action", context)
		if action is Dictionary and not action.is_empty():
			var marked: Dictionary = (action as Dictionary).duplicate()
			marked["reason"] = "%s (local decision timed out)" % str(marked.get("reason", "rule-based fallback"))
			return marked
	return {"action": "idle", "reason": "local decision timed out"}
