extends SceneTree

## D2 regression: the free-text interrogation path must use the mode-aware PUBLIC entry point
## (AIClient.request_decision) and must never render an internal marker (e.g. "schedule
## fallback") as a suspect's spoken line.
##
## The old path called AIClient's PRIVATE _local_decide() directly, so a SERVER-backed game
## answered free-text questions locally while the HUD reported SERVER, and the action's
## `reason` was rendered verbatim as dialogue.

var _phase := 0
var _deadline := 20.0


## Fake AI client. It exposes only the public contract the free-text path may use, and counts
## which entry point was actually taken.
class FakeAiClient extends Node:
	var use_ai := true
	var mode := "server"
	var response: Dictionary = {}
	var requested := 0
	var local_called := 0
	var last_context: Dictionary = {}

	func resolve_mode() -> String:
		return mode

	## The PUBLIC, mode-aware entry point the free-text path must use.
	func request_decision(npc_id: String, context: Dictionary, callback: Callable) -> void:
		requested += 1
		last_context = context
		if not use_ai:
			callback.call({"action": {"action": "idle", "reason": "schedule fallback"}, "source": "rule_based"})
			return
		callback.call(response)

	## The PRIVATE path the old free-text code used. Any call here is a regression.
	func _local_decide(_npc_id: String, _context: Dictionary, callback: Callable) -> void:
		local_called += 1
		callback.call({"action": {"action": "speak", "text": "LOCAL-ONLY-ANSWER"}, "source": "local"})


func _process(delta: float) -> bool:
	if _phase == 0:
		_phase = 1
		var router = load("res://scripts/interrogation/free_text_router.gd")
		if router == null:
			print("FAIL: free_text_router.gd failed to load")
			quit(1)
			return true
		var failures := 0

		# --- Test 1: SERVER mode goes through the mode-aware entry point -------------
		var fake := FakeAiClient.new()
		fake.mode = "server"
		fake.response = {"action": {"action": "speak", "text": "SERVER ANSWER"}, "source": "game_master"}
		var captured := {"line": ""}
		router.request_line(fake, "riley", "did you do it?", func(l: String) -> void:
			captured["line"] = l
		)
		if fake.requested != 1:
			failures += 1; print("FAIL: free-text must use the mode-aware request_decision entry point (requests=%d)" % fake.requested)
		if fake.local_called != 0:
			failures += 1; print("FAIL: free-text must not use the private _local_decide path (calls=%d)" % fake.local_called)
		if str(captured["line"]) != "SERVER ANSWER":
			failures += 1; print("FAIL: the SERVER answer should be rendered, got '%s'" % str(captured["line"]))
		if str(captured["line"]) == "LOCAL-ONLY-ANSWER":
			failures += 1; print("FAIL: a SERVER-mode client must not get a local-only answer")

		# --- Test 2: the context carries what a SERVER-backed game needs ------------
		if str(fake.last_context.get("npc_id", "")) != "riley":
			failures += 1; print("FAIL: the context must carry npc_id (the server rejects it otherwise)")
		var events: Array = fake.last_context.get("recent_events", [])
		if not events.has("did you do it?"):
			failures += 1; print("FAIL: the context must carry the detective's question")

		# --- Test 3: no provider outcome may leak an internal marker --------------
		var envelopes := [
			{"action": {"action": "idle", "reason": "schedule fallback"}, "source": "rule_based"},
			{"action": {"action": "idle", "reason": "schedule fallback"}},
			{"action": {"action": "speak", "text": "schedule fallback"}, "source": "server"},
			{"action": {"action": "speak", "text": "rule_based"}, "source": "server"},
			{"action": {"action": "speak"}, "source": "server"},
			{"action": {}},
			{},
		]
		for env in envelopes:
			fake.response = env
			var out := {"line": ""}
			router.request_line(fake, "riley", "did you do it?", func(l: String) -> void:
				out["line"] = l
			)
			var line := str(out["line"])
			if line.contains("schedule fallback"):
				failures += 1; print("FAIL: internal marker leaked as dialogue: '%s'" % line)
			if line.strip_edges().is_empty():
				failures += 1; print("FAIL: free-text must always produce a line, got ''")

		# --- Test 4: offline (no server, no model) uses the authored deflection ----
		var offline := FakeAiClient.new()
		offline.use_ai = false
		var offline_out := {"line": ""}
		router.request_line(offline, "riley", "did you do it?", func(l: String) -> void:
			offline_out["line"] = l
		)
		var expected := str(InterrogationData.SUSPECTS.get("riley", {}).get("unknown_answer", ""))
		if expected.is_empty():
			failures += 1; print("FAIL: riley has no authored unknown_answer deflection")
		if str(offline_out["line"]) != expected:
			failures += 1; print("FAIL: offline free-text should use the authored per-persona deflection, got '%s'" % str(offline_out["line"]))
		if offline.requested != 1:
			failures += 1; print("FAIL: the offline path must still go through the mode-aware entry point")

		# --- Test 5: the real scene wiring is mode-aware --------------------------
		var main = load("res://scenes/main.tscn").instantiate()
		root.add_child(main)
		main.set("ai_client_override", fake)
		fake.mode = "server"
		fake.response = {"action": {"action": "speak", "text": "SERVER ANSWER"}, "source": "game_master"}
		fake.requested = 0
		fake.local_called = 0
		var panel = main.get_node("UI/InterrogationPanel")
		panel.open("riley", root.get_node("Investigation"), root.get_node("Standing"))
		panel.submit_free_text("did you do it?")
		var shown := str(panel.get_node("Panel/VBox/Response").text)
		if fake.requested != 1:
			failures += 1; print("FAIL: the free-text path must ask the mode-aware client once (requests=%d)" % fake.requested)
		if fake.local_called != 0:
			failures += 1; print("FAIL: the free-text path must not use the private local path (calls=%d)" % fake.local_called)
		if shown != "SERVER ANSWER":
			failures += 1; print("FAIL: the panel must render the SERVER answer, got '%s'" % shown)
		if shown.contains("schedule fallback"):
			failures += 1; print("FAIL: the panel rendered 'schedule fallback' as dialogue")
		if shown.contains("LOCAL-ONLY-ANSWER"):
			failures += 1; print("FAIL: the panel rendered a local-only answer")

		# --- Test 6: the offline scene path still answers (no server, no model) ---
		var offline_fake := FakeAiClient.new()
		offline_fake.use_ai = false
		main.set("ai_client_override", offline_fake)
		panel.submit_free_text("did you do it?")
		var offline_shown := str(panel.get_node("Panel/VBox/Response").text)
		if offline_shown != expected:
			failures += 1; print("FAIL: the offline panel must show the authored deflection, got '%s'" % offline_shown)
		if offline_shown.contains("schedule fallback"):
			failures += 1; print("FAIL: the offline panel rendered 'schedule fallback' as dialogue")

		if failures == 0:
			print("PASS: test_free_text_routing")
		quit(failures)
		return true

	_deadline -= delta
	if _deadline <= 0.0:
		print("FAIL: test_free_text_routing timed out (body threw before quit())")
		quit(1)
		return true
	return false
