extends SceneTree

## D1 regression: present-evidence must be reachable by a human. The mechanic (authored
## reaction, +0.08 standing) existed and was only callable from the external agent harness;
## the interrogation panel had no UI element for it.
##
## The panel now carries an evidence strip: one button per discovered clue the suspect can
## answer for. Presenting a clue shows the authored reaction and raises standing exactly once;
## a second present of the same clue is refused.

var _phase := 0
var _deadline := 20.0


func _find_button(container: Node, title: String) -> Button:
	for child in container.get_children():
		if child is Button and str(child.text).contains(title):
			return child
	return null


func _process(delta: float) -> bool:
	if _phase == 0:
		_phase = 1
		var inv = preload("res://autoload/investigation.gd").new()
		inv.set("persist_enabled", false)
		var st = preload("res://autoload/standing.gd").new()
		st.set("persist_enabled", false)
		var panel = load("res://scenes/ui/enhanced_interrogation_panel.tscn").instantiate()
		root.add_child(panel)
		var failures := 0
		var row = panel.get_node("Panel/VBox/EvidenceRow")
		var buttons = panel.get_node("Panel/VBox/EvidenceRow/EvidenceButtons")
		var response = panel.get_node("Panel/VBox/Response")

		# --- Test 1: nothing discovered -> no strip -------------------------------
		panel.open("riley", inv, st)
		if row.visible:
			failures += 1; print("FAIL: the evidence strip should be hidden when no clue is discovered")
		if buttons.get_child_count() != 0:
			failures += 1; print("FAIL: the evidence strip should have no buttons when no clue is discovered")

		# --- Test 2: a discovered clue makes the strip appear ---------------------
		inv.discover_clue("clue_pills")
		if not row.visible:
			failures += 1; print("FAIL: the evidence strip should appear for a discovered clue")
		var btn = _find_button(buttons, "Unlabeled pill bottle")
		if btn == null:
			failures += 1; print("FAIL: the evidence strip has no button for clue_pills")
		else:
			# --- Test 3: presenting it triggers the authored reaction exactly once --
			var standing_before: float = st.get_standing("riley")
			btn.emit_signal("pressed")
			var reaction := str(response.text)
			if reaction != str(InterrogationData.respond_to_evidence("riley", "clue_pills")):
				failures += 1; print("FAIL: presenting evidence should render the authored reaction, got '%s'" % reaction)
			if not reaction.contains("sleep aid"):
				failures += 1; print("FAIL: presenting evidence should render the authored reaction for clue_pills")
			if not is_equal_approx(st.get_standing("riley"), standing_before + 0.08):
				failures += 1; print("FAIL: presenting evidence should raise standing by exactly 0.08 (%.3f -> %.3f)" % [standing_before, st.get_standing("riley")])

			# --- Test 4: the button is spent ---------------------------------------
			if not btn.disabled:
				failures += 1; print("FAIL: the present button should be disabled after use")
			if not btn.text.begins_with("Used"):
				failures += 1; print("FAIL: the present button should read as used, got '%s'" % btn.text)

			# --- Test 5: a second present is refused -------------------------------
			var standing_after: float = st.get_standing("riley")
			btn.emit_signal("pressed")
			if not is_equal_approx(st.get_standing("riley"), standing_after):
				failures += 1; print("FAIL: a second present of the same clue must not change standing")
			if str(response.text) != reaction:
				failures += 1; print("FAIL: a second present of the same clue must be refused")
			panel.present_evidence("clue_pills")
			if not is_equal_approx(st.get_standing("riley"), standing_after):
				failures += 1; print("FAIL: present_evidence() must refuse a clue that was already presented")
			if str(response.text) != reaction:
				failures += 1; print("FAIL: present_evidence() must not overwrite the reaction on a refused second present")

		# --- Test 6: an unrelated discovered clue is not offered, and deflects -----
		inv.discover_clue("clue_ghost_sighting")
		if _find_button(buttons, "Ghost near the courtyard") != null:
			failures += 1; print("FAIL: the strip must only offer clues this suspect can answer")
		var standing_before_deflect: float = st.get_standing("riley")
		panel.present_evidence("clue_ghost_sighting")
		if str(response.text) != str(InterrogationData.EVIDENCE_DEFLECTION):
			failures += 1; print("FAIL: an unrelated clue should get the deflection line, got '%s'" % str(response.text))
		if not is_equal_approx(st.get_standing("riley"), standing_before_deflect):
			failures += 1; print("FAIL: an unrelated clue must not change standing")

		# --- Test 7: a newly discovered clue joins the strip -----------------------
		inv.discover_clue("clue_medbook")
		if _find_button(buttons, "Pharmacology notes") == null:
			failures += 1; print("FAIL: a newly discovered clue should appear in the strip")
		if buttons.get_child_count() != 2:
			failures += 1; print("FAIL: the strip should list exactly the two riley clues, got %d" % buttons.get_child_count())

		if failures == 0:
			print("PASS: test_present_evidence_ui")
		quit(failures)
		return true

	_deadline -= delta
	if _deadline <= 0.0:
		print("FAIL: test_present_evidence_ui timed out (body threw before quit())")
		quit(1)
		return true
	return false
