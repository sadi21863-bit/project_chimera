extends SceneTree

## J29 polish pins:
##  - search panel title is neutral (no "clue(s) available" / count spoiler);
##  - action buttons still render from SearchData and pressing one discovers the clue,
##    records EvidenceQuality, and emits action_selected with the right risk;
##  - risk hints still obey Difficulty.risk_hints (explicit/shown -> [RISKY],
##    subtle -> [?], hidden -> none);
##  - clue toast shows its styled card/kicker, updates the label with the clue title and
##    implicated suspect, hints at case file/notebook, and never leaks the clue's truth.

const TOAST_SCENE := "res://scenes/ui/clue_toast.tscn"
const PANEL_SCENE := "res://scenes/ui/search_panel.tscn"

var _phase := 0
var _failures := 0


func _check(label: String, cond: bool) -> void:
	if not cond:
		_failures += 1
		print("FAIL: %s" % label)


func _button_with_text(actions: Node, prefix: String) -> Button:
	for child in actions.get_children():
		if child is Button and str((child as Button).text).begins_with(prefix):
			return child as Button
	return null


func _process(_delta: float) -> bool:
	if _phase == 0:
		_phase = 1
		_body()
		if _failures == 0:
			print("PASS: test_search_polish")
		else:
			print("FAIL: test_search_polish — %d failures" % _failures)
		quit(_failures)
		return true
	return false


func _body() -> void:
	var inv = preload("res://autoload/investigation.gd").new()
	inv.set("persist_enabled", false)
	var eq := root.get_node("EvidenceQuality")
	eq.reset()

	var panel = load(PANEL_SCENE).instantiate()
	root.add_child(panel)
	var actions: VBoxContainer = panel.get_node("Panel/VBox/Actions")
	var title: Label = panel.get_node("Panel/VBox/Title")
	var response: Label = panel.get_node("Panel/VBox/Response")

	var selected: Array = []
	panel.action_selected.connect(func(pid, aid, risk): selected.append([pid, aid, risk]))

	# --- 1. de-spoilered title: never reveals how many clues/actions remain ----------
	panel.open("common_room_couch", inv)
	var couch_label: String = str(SearchData.point("common_room_couch").get("label", ""))
	_check("couch title names the object", title.text == "Searching %s" % couch_label)
	_check("couch title has no clue spoiler", title.text.to_lower().find("clue") == -1)
	_check("couch title has no '(N ... available)' count", title.text.find("available") == -1 and title.text.find("(") == -1)
	_check("couch still lists its 2 action buttons", actions.get_child_count() == 2)

	# A point that does reveal a clue must not preview that in the title either.
	panel.open("server_workstation", inv)
	_check("workstation title is neutral", title.text == "Searching Sam's workstation")
	_check("workstation title has no clue/count spoiler",
		title.text.to_lower().find("clue") == -1 and title.text.find("available") == -1 and title.text.find("(") == -1)

	# Re-opening the same point replaces buttons (no stale duplicates in the same frame).
	panel.open("common_room_couch", inv)
	panel.open("common_room_couch", inv)
	_check("reopening keeps exactly 2 action buttons", actions.get_child_count() == 2)

	# --- 2. buttons still work end-to-end ---------------------------------------------
	var check_under := _button_with_text(actions, "Check under the cushions")
	_check("couch 'check_under' button exists", check_under != null)
	if check_under != null:
		check_under.pressed.emit()
	_check("pressing check_under discovers clue_logbook", inv.is_discovered("clue_logbook"))
	_check("response shows flavor text", response.text.find("logbook") != -1 or response.text.length() > 0)
	_check("pressing check_under emitted action_selected with safe risk",
		selected.size() == 1 and selected[0] == ["common_room_couch", "check_under", "safe"])
	_check("safe search records MODERATE/FOUND evidence",
		eq.get_quality_name("clue_logbook") == "Moderate" and eq.get_source_name("clue_logbook") == "Found")

	var feel_sides := _button_with_text(actions, "Feel down the sides")
	_check("couch 'feel_sides' button exists", feel_sides != null)
	if feel_sides != null:
		feel_sides.pressed.emit()
	_check("flavor-only action reports nothing useful", response.text.find("Nothing useful here.") != -1)
	_check("flavor-only action emitted action_selected",
		selected.size() == 2 and selected[1] == ["common_room_couch", "feel_sides", "safe"])

	# Risky action with a clue: risk must resolve through the current action for EvidenceQuality.
	panel.open("bedroom_1_desk", inv)
	var check_drawer := _button_with_text(actions, "Check the top drawer")
	_check("Alex's desk 'check_drawer' button exists", check_drawer != null)
	if check_drawer != null:
		check_drawer.pressed.emit()
	_check("risky search discovers clue_keys", inv.is_discovered("clue_keys"))
	_check("risky search emits risk 'risky'",
		selected.size() == 3 and selected[2] == ["bedroom_1_desk", "check_drawer", "risky"])
	_check("risky search records DEFINITIVE/FOUND evidence",
		eq.get_quality_name("clue_keys") == "Definitive" and eq.get_source_name("clue_keys") == "Found")

	# --- 3. risk hints obey Difficulty -----------------------------------------------
	var d := root.get_node("Difficulty")
	var orig_preset: String = d.preset
	var orig_settings: Dictionary = d.settings.duplicate(true)
	var orig_persist: bool = d.persist_enabled
	d.persist_enabled = false
	d.settings["risk_hints"] = "shown"
	d.changed.emit()
	panel.open("bathroom_cabinet", inv)
	var btn_open := _button_with_text(actions, "Open the cabinet")
	var btn_hamper := _button_with_text(actions, "Check the laundry hamper")
	_check("safe action has no risk hint when shown", btn_open != null and btn_open.text == "Open the cabinet")
	_check("risky action shows [RISKY] when shown", btn_hamper != null and str(btn_hamper.text).ends_with("  [RISKY]"))
	if btn_hamper != null:
		btn_hamper.pressed.emit()
	_check("risky bathroom action emits risk 'risky'",
		selected.size() == 4 and selected[3] == ["bathroom_cabinet", "check_hamper", "risky"])

	d.set_preset("easy")
	d.persist_enabled = false
	panel.open("bathroom_cabinet", inv)
	btn_hamper = _button_with_text(actions, "Check the laundry hamper")
	_check("explicit hints show [RISKY]", btn_hamper != null and str(btn_hamper.text).ends_with("  [RISKY]"))

	d.set_preset("hard")
	d.persist_enabled = false
	panel.open("bathroom_cabinet", inv)
	btn_hamper = _button_with_text(actions, "Check the laundry hamper")
	_check("subtle hints show [?]", btn_hamper != null and str(btn_hamper.text).ends_with("  [?]"))

	d.set_preset("extreme")
	d.persist_enabled = false
	panel.open("bathroom_cabinet", inv)
	btn_hamper = _button_with_text(actions, "Check the laundry hamper")
	_check("hidden hints show no suffix", btn_hamper != null and btn_hamper.text == "Check the laundry hamper")

	d.preset = orig_preset
	d.settings = orig_settings
	d.persist_enabled = orig_persist
	d.changed.emit()

	panel.queue_free()

	# --- 4. clue toast reveal ---------------------------------------------------------
	var toast = load(TOAST_SCENE).instantiate()
	root.add_child(toast)
	var card: Node = toast.get_node("Card")
	var label: Label = toast._label

	_check("toast starts hidden (label + card)", not label.visible and not card.visible)
	toast._on_clue_discovered("definitely_not_a_clue")
	_check("unknown clue is ignored", not label.visible and not card.visible)

	toast._on_clue_discovered("clue_logbook")
	var clue_data: Dictionary = CaseData.CLUES["clue_logbook"]
	_check("toast shows label + styled card on clue", label.visible and card.visible)
	_check("toast label keeps 'Found:' prefix and clue title",
		label.text.begins_with("🔎 Found:") and label.text.find(str(clue_data["title"])) != -1)
	_check("toast names the implicated suspect", label.text.find("Alex") != -1)
	_check("toast hints at case file / notebook", label.text.find("case file") != -1 and label.text.find("notebook") != -1)
	_check("toast never leaks the clue truth", label.text.find(str(clue_data["truth"])) == -1
		and label.text.to_lower().find("failed grade") == -1)
	var kicker: Label = card.get_node("Kicker")
	_check("toast shows NEW CLUE kicker capsule", kicker != null and kicker.text == "NEW CLUE" and kicker.visible)
	_check("toast arms hold timer", float(toast._timer) == toast.HOLD_SECONDS)

	toast._fade_out()
	_check("toast stays visible right after fade-out starts", label.visible and card.visible)
	var guard := 0
	while label.visible and guard < 200:
		toast._tween.custom_step(0.05)
		guard += 1
	_check("toast hides label + card when fade completes", not label.visible and not card.visible)
	_check("toast label alpha ends at 0", is_equal_approx(label.modulate.a, 0.0))

	toast.queue_free()
	eq.reset()
