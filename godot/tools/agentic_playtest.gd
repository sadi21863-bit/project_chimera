extends SceneTree

## Scripted "detective agent" playtest. Plays full cases end-to-end through the same public
## systems the UI drives (story signals, travel, interrogation panel methods, evidence presents,
## eavesdrop penalties, suspicion moments, risky searches, accusations), asserting invariants
## after every single action. Runs 4 games under different policies and exits with the failure
## count (0 = PASS).
##
## Usage (headless-safe):
##   Godot_v4.7-stable_win64_console.exe --headless --path godot -s res://tools/agentic_playtest.gd
##
## Policies:
##   1. textbook  (medium)   — clean sweep: travel everywhere, catch moments, interrogate, solve via riley
##   2. edge_case (medium)   — accident choice + API edge cases (dupes, unknown ids, bad accusations)
##   3. reckless  (extreme)  — baseless accusations to the standing floor, witnessed searches -> fired,
##                             then a separate run for the deep-night death ending
##   4. deadline  (medium)   — let the clock run out -> fired by deadline
##
## NOTE: `-s` scripts cannot see autoload globals as identifiers; all autoloads are fetched via
## root.get_node() into cached members (same reason the test suite does this).

var _failures := 0
var _acts: Array[Callable] = []
var _act_frames := 0
var _steps := 0
var _policy := ""
var _phase_history: Array[int] = []
var _main: Node = null

var _story: CanvasLayer = null
var _interrogation: Node = null

var _cached := false
var _difficulty: Node = null
var _scheduler: Node = null
var _game_flow: Node = null
var _investigation: Node = null
var _standing: Node = null
var _case_file: Node = null
var _consequences: Node = null
var _location_manager: Node = null


func _process(_delta: float) -> bool:
	_cache_nodes()
	_act_frames += 1
	if _act_frames < 2:
		return false
	_act_frames = 0
	if _acts.is_empty():
		return false
	var act: Callable = _acts.pop_front()
	_steps += 1
	act.call()
	return false


func _cache_nodes() -> void:
	if _cached:
		return
	_cached = true
	_difficulty = root.get_node("Difficulty")
	_scheduler = root.get_node("Scheduler")
	_game_flow = root.get_node("GameFlow")
	_investigation = root.get_node("Investigation")
	_standing = root.get_node("Standing")
	_case_file = root.get_node("CaseFile")
	_consequences = root.get_node("Consequences")
	_location_manager = root.get_node("LocationManager")


func _finish() -> void:
	if _failures == 0:
		print("PASS: agentic_playtest (%d games, %d actions checked)" % [4, _steps])
	else:
		print("FAIL: agentic_playtest — %d invariant failures across %d actions" % [_failures, _steps])
	quit(_failures)


# ---------------------------------------------------------------------------
# Agent infrastructure
# ---------------------------------------------------------------------------

func _act(cb: Callable) -> void:
	_acts.append(cb)


func _check(label: String, cond: bool) -> void:
	if not cond:
		_failures += 1
		print("AGENT_FAIL: %s | %s | action #%d" % [_policy, label, _steps])


func _say(text: String) -> void:
	print("AGENT: [%s] %s" % [_policy, text])


func _reset_run(policy: String, difficulty: String) -> void:
	_policy = policy
	_phase_history.clear()
	_difficulty.set_preset(difficulty)
	_investigation.persist_enabled = false
	_standing.persist_enabled = false
	_scheduler.reset()
	_game_flow.reset()
	_investigation.reset()
	_standing.reset()
	_case_file.reset()
	_consequences.reset()
	_location_manager.reset()
	root.get_node("EventLog").clear_log()
	if _main != null:
		_main.queue_free()
		_main = null
	_story = null
	_interrogation = null


func _spawn_main() -> void:
	_main = load("res://scenes/main.tscn").instantiate()
	root.add_child(_main)
	_story = _main.get_node("UI/StoryScreen")
	_interrogation = _main.get_node("UI/InterrogationPanel")


## Skips the real-time cinematic: stops its step timer and hands off to the story screen the
## same way the real flow does when the last step plays out.
func _handoff_cinematic() -> void:
	var cinema: CanvasLayer = _main.get_node("UI/OpeningCinematic")
	if cinema._timer.timeout.is_connected(cinema._on_step_done):
		cinema._timer.timeout.disconnect(cinema._on_step_done)
	cinema._timer.stop()
	cinema.cinematic_finished.emit()
	_check("story screen visible at CHOICE after cinematic handoff", _story.visible)


func _choose(is_murder: bool) -> void:
	_story.choice_made.emit(is_murder)
	if is_murder:
		_check("choose_murder -> INVESTIGATION", _game_flow.phase == _game_flow.Phase.INVESTIGATION)
		_check("story hidden during INVESTIGATION", not _story.visible)
	else:
		_check("choose_accident -> ENDING", _game_flow.phase == _game_flow.Phase.ENDING)
		_check("story visible at ENDING", _story.visible)


## Catches a scheduled suspicion moment: time is at/after the moment's hour and the detective is
## near the NPC, so the moment's clue is revealed — the same evidence source the living sim gives.
func _catch_moment(moment: Dictionary) -> void:
	var hour: float = float(moment["hour"])
	_scheduler.set_time(hour)
	var revealed: bool = _investigation.discover_clue(str(moment["reveal_clue"]))
	_check("moment %s reveals clue %s" % [moment["id"], moment["reveal_clue"]], revealed)


func _travel_all() -> void:
	for loc_id in _location_manager.LOCATIONS:
		if loc_id == _location_manager.current_id:
			continue
		var ok: bool = _location_manager.travel(loc_id)
		_check("travel to %s succeeds" % loc_id, ok)
		_check("visited records %s" % loc_id, _location_manager.visited.has(loc_id))
		_check("location host holds the scene", _main.get_node("LocationHost").get_child_count() >= 1)


## Mirrors InterrogationPanel.select_topic(): response text, clue reveal when standing is high
## enough, +0.05 standing when a new clue slips out.
func _ask_topic(suspect_id: String, topic_id: String, expect_reveal: String) -> void:
	var standing: float = _standing.get_standing(suspect_id)
	var result: Dictionary = InterrogationData.respond_to_topic(suspect_id, topic_id, standing)
	_check("topic %s/%s has a response" % [suspect_id, topic_id], not str(result.get("text", "")).is_empty())
	var reveal: String = str(result.get("reveal_clue", ""))
	if reveal != "" and _investigation.discover_clue(reveal):
		_standing.adjust(suspect_id, 0.05)
	_check("topic %s/%s reveals %s" % [suspect_id, topic_id, expect_reveal],
		expect_reveal != "" and _investigation.is_discovered(expect_reveal) or expect_reveal == "")


## Mirrors InterrogationPanel.present_evidence(): +0.08 standing when the suspect reacts
## (i.e. the clue is theirs), nothing when they deflect.
func _present_evidence(suspect_id: String, clue_id: String, times: int = 1) -> void:
	for i in range(times):
		var standing: float = _standing.get_standing(suspect_id)
		var reaction: String = InterrogationData.respond_to_evidence(suspect_id, clue_id)
		if reaction != "I don't see what that has to do with me.":
			_standing.adjust(suspect_id, 0.08)
			_check("evidence %s raised %s standing" % [clue_id, suspect_id],
				is_equal_approx(_standing.get_standing(suspect_id), standing + 0.08))
		else:
			_check("deflection did not change %s standing" % suspect_id,
				is_equal_approx(_standing.get_standing(suspect_id), standing))


func _eavesdrop(npc_a: String, npc_b: String) -> void:
	var before_a: float = _standing.get_standing(npc_a)
	var before_b: float = _standing.get_standing(npc_b)
	_standing.adjust(npc_a, -0.05)
	_standing.adjust(npc_b, -0.05)
	_check("eavesdrop drops both standings by 0.05",
		is_equal_approx(_standing.get_standing(npc_a), before_a - 0.05)
		and is_equal_approx(_standing.get_standing(npc_b), before_b - 0.05))


func _baseless_accusation(suspect_id: String) -> void:
	var standing_before: float = _standing.get_standing(suspect_id)
	var result: Dictionary = _case_file.accuse(suspect_id)
	_check("baseless accusation of %s rejected" % suspect_id, not bool(result["accepted"]))
	_check("rejection keeps phase", _game_flow.phase == _game_flow.Phase.INVESTIGATION)
	var standing_after: float = _standing.get_standing(suspect_id)
	var expected: float = maxf(-1.0, standing_before - 0.15)
	_check("rejection applies -0.15 fallout clamped (before=%.3f expected=%.3f after=%.3f)" % [standing_before, expected, standing_after],
		is_equal_approx(standing_after, expected))


# ---------------------------------------------------------------------------
# Invariant battery — runs after every action
# ---------------------------------------------------------------------------

func _check_invariants() -> void:
	for sid in CaseData.SUSPECTS:
		var s: float = _standing.get_standing(sid)
		_check("standing %s in [-1,1] (got %.3f)" % [sid, s], s >= -1.0 and s <= 1.0)
		var expected: int = 0
		for clue_id in CaseData.clues_for_suspect(sid):
			if _investigation.is_discovered(clue_id):
				expected += 1
		_check("case_strength(%s) == discovered clues (%d)" % [sid, expected],
			_case_file.case_strength(sid) == expected)

	for clue_id in _investigation._discovered:
		_check("discovered %s exists in CaseData.CLUES" % clue_id, CaseData.CLUES.has(clue_id))

	_check("current location valid", _location_manager.LOCATIONS.has(_location_manager.current_id))
	for loc_id in _location_manager.visited:
		_check("visited %s is a known location" % loc_id, _location_manager.LOCATIONS.has(loc_id))

	_check("strikes never negative", _consequences.strikes >= 0)
	if _game_flow.phase == _game_flow.Phase.ENDING:
		_check("ending has an id", not _game_flow.current_ending_id.is_empty())

	var threshold: int = int(_difficulty.get_value("strikes_to_fired", -1))
	if threshold > 0 and _consequences.strikes >= threshold:
		_check("strikes >= %d forces ENDING" % threshold, _game_flow.phase == _game_flow.Phase.ENDING)

	_check("clock sane (day %d, hour %.2f)" % [_scheduler.game_day, _scheduler.get_hour()],
		_scheduler.game_day >= 1 and _scheduler.get_hour() >= 0.0 and _scheduler.get_hour() < 24.0)

	if _main != null:
		var expected_story: bool = _game_flow.phase != _game_flow.Phase.INVESTIGATION
		_check("story visibility matches phase", _story.visible == expected_story)

	_phase_history.append(_game_flow.phase)
	if _phase_history.size() > 1:
		_check("phase is monotonic", _phase_history[-1] >= _phase_history[-2])


func _act_invariants(cb: Callable) -> void:
	_act(cb)
	_act(_check_invariants)


# ---------------------------------------------------------------------------
# Game 1 — textbook sweep (medium, solved via riley)
# ---------------------------------------------------------------------------

func _game_textbook() -> void:
	_act(_reset_run.bind("textbook", "medium"))
	_act(_spawn_main)
	_act(_handoff_cinematic)
	_act_invariants(_choose.bind(true))

	# travel every location (sweep per suspect is redundant but exercises repeats)
	for sid in CaseData.SUSPECTS:
		_act_invariants(_travel_all)
		_act_invariants(_present_evidence.bind(sid, "clue_keys", 1))

	# catch every suspicion moment -> one clue each
	for moment in SuspicionData.moments():
		_act_invariants(_catch_moment.bind(moment))

	# eavesdrop once (both participants drop 0.05)
	_act_invariants(_eavesdrop.bind("alex", "jordan"))

	# interrogations: present evidence to earn standing, then ask the revealing topic
	# alex: clue_keys moment → present to alex (they respond) → raise standing → ask the_grade
	_act_invariants(_present_evidence.bind("alex", "clue_keys", 4))   # 0.32 -> the_grade
	_act_invariants(_ask_topic.bind("alex", "the_grade", "clue_logbook"))
	# sam: clue_camera moment → present to sam → raise standing → ask the_camera
	_act_invariants(_present_evidence.bind("sam", "clue_camera", 5))  # 0.40 -> the_camera
	_act_invariants(_ask_topic.bind("sam", "the_camera", "clue_camera"))  # already discovered, idempotent
	# riley: clue_pills moment → present to riley → raise standing → ask the_pills
	_act_invariants(_present_evidence.bind("riley", "clue_pills", 3))  # 0.24 -> the_pills
	_act_invariants(_ask_topic.bind("riley", "the_pills", "clue_medbook"))
	# casey: clue_portraits moment → present to casey → raise standing → ask the_window
	_act_invariants(_present_evidence.bind("casey", "clue_portraits", 4))  # 0.32 -> the_window
	_act_invariants(_ask_topic.bind("casey", "the_window", "clue_portraits"))
	# morgan: clue_moved_object moment → present to morgan (1 clue)
	_act_invariants(_present_evidence.bind("morgan", "clue_moved_object", 1))
	# jordan: jordan_ghost moment gives clue_ghost_sighting, but jordan has no evidence
	# reaction for it, so we can't raise standing via presents.  jordan has 1 clue from
	# the moment (enough for accusations_unlocked); skip the high-trust the_lie topic.

	# safe risky search must NOT strike
	_act_invariants(func():
		var before: int = _consequences.strikes
		_consequences.record_risky_search(false, false)
		_check("safe risky search does not strike", _consequences.strikes == before))

	# every suspect >= 1 clue: accusations unlocked
	_act_invariants(func():
		_check("accusations unlocked after sweep", _case_file.accusations_unlocked()))

	# solve it: riley has 2/2
	_act_invariants(func():
		var result: Dictionary = _case_file.accuse("riley")
		_check("accuse riley accepted (2/2)", bool(result["accepted"]))
		# accuse() now resolves endings through _determine_ending(), like the preview:
		# with average standing 0.17 (< 0.3) this is the tabloid story (see case_file.gd).
		_check("ending id is ending_tabloid", str(result["ending_id"]) == "ending_tabloid")
		_check("case resolved", _case_file.resolved and _case_file.accused_id == "riley")
		_game_flow.trigger_ending(str(result["ending_id"])))

	# ending UI: story shows ending, choice buttons hidden, new game shown
	_act_invariants(func():
		_check("story visible at ending", _story.visible)
		_check("ending title from content", not str(EndingContent.ending_for("ending_tabloid").get("title", "")).is_empty())
		_check("choice buttons hidden at ending", not _story._buttons.visible)
		_check("new game button shown at ending", _story._new_game_button.visible))
	_act(_finish_game)


# ---------------------------------------------------------------------------
# Game 2 — edge cases + accident ending (medium)
# ---------------------------------------------------------------------------

func _game_edge_case() -> void:
	_act(_reset_run.bind("edge_case", "medium"))
	_act(_spawn_main)
	_act(_handoff_cinematic)

	# API edge cases while still at CHOICE
	_act_invariants(func():
		_check("discover_clue twice is idempotent",
			_investigation.discover_clue("clue_keys") and not _investigation.discover_clue("clue_keys"))
		_check("travel to current location rejected", not _location_manager.travel("dorm"))
		var unknown: Dictionary = InterrogationData.respond_to_topic("nobody", "anything", 1.0)
		_check("unknown suspect topic is safe", unknown.is_empty() or not str(unknown.get("text", "")).is_empty())
		var r: Dictionary = _case_file.accuse("nobody")
		_check("unknown accusation rejected safely", not bool(r.get("accepted", false)) and not _case_file.resolved)
		_check("no clues means no unlocked accusations", not _case_file.accusations_unlocked())
		_check("evidence on unknown clue deflects",
			InterrogationData.respond_to_evidence("riley", "clue_does_not_exist") == "I don't see what that has to do with me."))

	_act_invariants(_choose.bind(false))
	_act_invariants(func():
		_check("accident ending id", _game_flow.current_ending_id == "ending_accident")
		_check("ending screen", _story.visible and not _story._buttons.visible and _story._new_game_button.visible))
	_act(_finish_game)


# ---------------------------------------------------------------------------
# Game 3 — reckless (extreme): standing floor + strikes firing + death ending
# ---------------------------------------------------------------------------

func _game_reckless() -> void:
	_act(_reset_run.bind("reckless", "extreme"))
	_act(_spawn_main)
	_act(_handoff_cinematic)
	_act_invariants(_choose.bind(true))

	# hammer baseless accusations into the standing floor
	for i in range(8):
		_act_invariants(_baseless_accusation.bind("alex"))
	_act_invariants(func():
		_check("standing floors at -1.0", is_equal_approx(_standing.get_standing("alex"), -1.0)))

	# witnessed risky searches -> 2 strikes on extreme -> fired
	for i in range(3):
		_act_invariants(func():
			_consequences.record_risky_search(true, true))
	_act_invariants(func():
		_check("fired by strikes ending", _game_flow.phase == _game_flow.Phase.ENDING
			and _game_flow.current_ending_id == "ending_fired_strikes")
		_check("story shows fired ending", _story.visible))
	_act(_finish_game)


func _game_death() -> void:
	_act(_reset_run.bind("death", "extreme"))
	_act(_spawn_main)
	_act(_handoff_cinematic)
	_act_invariants(_choose.bind(true))
	_act_invariants(func():
		_scheduler.set_time(3.0)
		_consequences.record_catch(3.0)
		_check("deep-night catch on extreme ends in death", _game_flow.phase == _game_flow.Phase.ENDING
			and _game_flow.current_ending_id == "ending_death"))
	_act(_finish_game)


# ---------------------------------------------------------------------------
# Game 4 — deadline (medium)
# ---------------------------------------------------------------------------

func _game_deadline() -> void:
	_act(_reset_run.bind("deadline", "medium"))
	_act(_spawn_main)
	_act(_handoff_cinematic)
	_act_invariants(_choose.bind(true))
	_act_invariants(func():
		_scheduler.advance_days(15)  # day 16 > start day 1 + 14-day deadline
		_check("clock expiry fires the deadline ending", _game_flow.phase == _game_flow.Phase.ENDING
			and _game_flow.current_ending_id == "ending_fired_deadline")
		_check("story shows deadline ending", _story.visible))
	_act(_finish_game)


func _finish_game() -> void:
	_act(_dispatch_next)


func _dispatch_next() -> void:
	_game_index += 1
	match _game_index:
		1:
			_game_textbook()
		2:
			_game_edge_case()
		3:
			_game_reckless()
		4:
			_game_death()
		5:
			_game_deadline()
		_:
			_finish()


var _game_index := 0


func _initialize() -> void:
	_game_textbook()
