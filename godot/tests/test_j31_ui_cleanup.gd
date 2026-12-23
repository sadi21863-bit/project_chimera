extends SceneTree

## J31 UI cleanup structural pins:
##  - observer dashboard sits below the HUD top bar, keeps log/inspector cards inside
##    1280x720, flanks the room, and keeps its buttons/save/load handlers wired
##  - settings scroll/content fits, presets are a 2-column grid, rows stay in palette
##  - HUD pause pill shows/hides with Scheduler pause (no more appended " • PAUSED" text)
##  - Quit Case button has readable cream-on-charcoal contrast in normal/hover/focus
##  - interaction prompt card clears the HUD controls strip and evidence panel

const VIEW := Vector2(1280, 720)
const OBSERVER_SCENE := "res://scenes/ui/observer_panel.tscn"
const SETTINGS_SCENE := "res://scenes/ui/settings_screen.tscn"
const HUD_SCENE := "res://scenes/ui/investigation_hud.tscn"
const PROMPT_SCENE := "res://scenes/ui/interaction_prompt.tscn"
const QUIT_SCENE := "res://scenes/ui/quit_case_button.tscn"

var _checks := 0
var _failures := 0


func _initialize() -> void:
	_run()


func _check(cond: bool, msg: String) -> void:
	_checks += 1
	if not cond:
		_failures += 1
		print("FAIL: %s" % msg)


func _frames(n: int) -> void:
	for i in range(n):
		await process_frame


func _luma(c: Color) -> float:
	return 0.299 * c.r + 0.587 * c.g + 0.114 * c.b


func _rect_str(r: Rect2) -> String:
	return "(%.0f,%.0f %.0fx%.0f)" % [r.position.x, r.position.y, r.size.x, r.size.y]


func _has_pressed_connection(button: BaseButton, target: Node, method: String) -> bool:
	for conn in button.get_signal_connection_list("pressed"):
		var callable: Callable = conn.get("callable", Callable())
		if callable.is_valid() and callable.get_object() == target and callable.get_method() == method:
			return true
	return false


func _run() -> void:
	await _frames(2)
	var orig_paused: bool = root.get_node("Scheduler").is_paused
	root.get_node("Scheduler").play()
	await _test_observer_panel()
	await _test_settings()
	await _test_hud_pause_pill()
	_test_quit_case_button()
	await _test_prompt_clearance()
	if orig_paused:
		root.get_node("Scheduler").pause()
	else:
		root.get_node("Scheduler").play()
	if _failures == 0:
		print("PASS: test_j31_ui_cleanup (%d checks)" % _checks)
	else:
		print("FAIL: test_j31_ui_cleanup (%d/%d checks failed)" % [_failures, _checks])
	quit(_failures)


func _test_observer_panel() -> void:
	var panel: Control = load(OBSERVER_SCENE).instantiate()
	root.add_child(panel)
	panel.size = VIEW
	var hud: CanvasLayer = load(HUD_SCENE).instantiate()
	root.add_child(hud)
	hud.visible = true
	await _frames(4)

	# --- top bar below the HUD top bar --------------------------------------
	var topbar: Control = panel.get_node("Margin/VBox/TopBar")
	var topbar_rect := topbar.get_global_rect()
	var hud_topbar: Control = hud.get_node("TopBar")
	var hud_top_rect := hud_topbar.get_global_rect()
	_check(topbar_rect.position.y >= hud_top_rect.end.y,
		"observer TopBar (y=%.1f) sits below HUD TopBar (ends y=%.1f)" % [topbar_rect.position.y, hud_top_rect.end.y])
	for panel_name in ["LocationPanel", "TimePanel"]:
		var hud_panel: Control = hud.get_node("TopBar/" + panel_name)
		_check(not topbar_rect.intersects(hud_panel.get_global_rect()),
			"observer TopBar %s does not intersect HUD %s %s" % [_rect_str(topbar_rect), panel_name, _rect_str(hud_panel.get_global_rect())])
	var backdrop: Control = panel.get_node("TopBarBackdrop")
	_check(backdrop.get_global_rect().position.y >= hud_top_rect.end.y,
		"top bar backdrop clears HUD top bar")
	# Controls still wired (save/load/play/pause/speed/settings/inject/filter).
	for pair in [
		["Margin/VBox/TopBar/PlayBtn", "_on_play_pressed"],
		["Margin/VBox/TopBar/PauseBtn", "_on_pause_pressed"],
		["Margin/VBox/TopBar/SaveBtn", "_on_save_pressed"],
		["Margin/VBox/TopBar/LoadBtn", "_on_load_pressed"],
		["Margin/VBox/TopBar/SettingsBtn", "_on_settings_pressed"],
		["Margin/VBox/Body/LeftPanel/Pad/LeftBox/InjectRow/InjectBtn", "_on_inject_pressed"],
	]:
		var btn: BaseButton = panel.get_node(pair[0])
		_check(_has_pressed_connection(btn, panel, pair[1]),
			"%s is wired to %s" % [pair[0].get_file(), pair[1]])
	_check(panel.has_method("_on_save_pressed") and panel.has_method("_on_load_pressed"),
		"observer exposes save/load handlers")
	var slider: HSlider = panel.get_node("Margin/VBox/TopBar/SpeedSlider")
	var slider_wired := false
	for conn in slider.get_signal_connection_list("value_changed"):
		var callable: Callable = conn.get("callable", Callable())
		if callable.is_valid() and callable.get_object() == panel and callable.get_method() == "_on_speed_slider_changed":
			slider_wired = true
	_check(slider_wired, "speed slider is wired to _on_speed_slider_changed")
	var filter: OptionButton = panel.get_node("Margin/VBox/Body/LeftPanel/Pad/LeftBox/HeaderRow/FilterOption")
	var filter_wired := false
	for conn in filter.get_signal_connection_list("item_selected"):
		var callable: Callable = conn.get("callable", Callable())
		if callable.is_valid() and callable.get_object() == panel and callable.get_method() == "_on_filter_changed":
			filter_wired = true
	_check(filter_wired, "filter option is wired to _on_filter_changed")
	panel.call("_update_status")
	var status: Label = panel.get_node("Margin/VBox/TopBar/StatusLabel")
	_check(status.text.contains("AI:") and (status.text.contains("RUNNING") or status.text.contains("PAUSED")),
		"status label still reports pause + AI mode (got '%s')" % status.text)

	# --- log and inspector cards are sane and inside the viewport ------------
	var left_panel: Control = panel.get_node("Margin/VBox/Body/LeftPanel")
	var right_panel: Control = panel.get_node("Margin/VBox/Body/RightPanel")
	var log_scroll: Control = panel.get_node("Margin/VBox/Body/LeftPanel/Pad/LeftBox/LogScroll")
	var log_text: Control = panel.get_node("Margin/VBox/Body/LeftPanel/Pad/LeftBox/LogScroll/LogText")
	var graph_card: Control = panel.get_node("Margin/VBox/Body/RightPanel/GraphCard")
	var graph: Control = panel.get_node("Margin/VBox/Body/RightPanel/GraphCard/GraphPad/GraphBox/RelationshipGraph")
	var inspector_card: Control = panel.get_node("Margin/VBox/Body/RightPanel/InspectorCard")
	var info: Control = panel.get_node("Margin/VBox/Body/RightPanel/InspectorCard/InspectorPad/InspectorBox/InfoText")
	var evidence_rect: Rect2 = hud.get_node("EvidencePanel").get_global_rect()
	var controls_rect: Rect2 = hud.get_node("Controls").get_global_rect()
	for entry in [
		["LeftPanel", left_panel], ["RightPanel", right_panel], ["LogScroll", log_scroll],
		["GraphCard", graph_card], ["RelationshipGraph", graph], ["InspectorCard", inspector_card],
		["InfoText", info],
	]:
		var r: Rect2 = entry[1].get_global_rect()
		_check(r.position.x >= -0.5 and r.position.y >= -0.5 and r.end.x <= VIEW.x + 0.5 and r.end.y <= VIEW.y + 0.5,
			"%s inside 1280x720 (%s)" % [entry[0], _rect_str(r)])
	_check(left_panel.size.x >= 300.0 and left_panel.size.y >= 300.0,
		"event log panel has usable size (%s)" % _rect_str(left_panel.get_global_rect()))
	_check(log_scroll.size.y >= 120.0, "log scroll area is >= 120 px tall (got %.0f)" % log_scroll.size.y)
	_check(log_text.size.x <= log_scroll.size.x + 1.0,
		"log text fits scroll viewport width (%.0f <= %.0f)" % [log_text.size.x, log_scroll.size.x])
	_check(right_panel.size.x >= 300.0 and right_panel.size.y >= 300.0,
		"right inspector column has usable size (%s)" % _rect_str(right_panel.get_global_rect()))
	_check(graph_card.size.y >= 220.0 and graph.size.x >= 250.0 and graph.size.y >= 150.0,
		"relationship graph card has real drawing area (graph %.0fx%.0f)" % [graph.size.x, graph.size.y])
	_check(info.size.y >= 80.0, "NPC inspector text area is >= 80 px tall (got %.0f)" % info.size.y)
	_check(left_panel.get_global_rect().end.x <= 640.0 and right_panel.get_global_rect().position.x >= 640.0,
		"log/inspector cards flank the room view instead of covering it")
	for entry in [["LeftPanel", left_panel], ["RightPanel", right_panel], ["GraphCard", graph_card], ["InspectorCard", inspector_card]]:
		var r: Rect2 = entry[1].get_global_rect()
		_check(not r.intersects(evidence_rect), "%s clears HUD EvidencePanel" % entry[0])
		_check(not r.intersects(controls_rect), "%s clears HUD controls strip" % entry[0])
	_check(new_control_has_positive_min_size(left_panel) and right_panel.size.y > 0.0, "cards laid out")

	# --- no visible child control overflows the viewport width ---------------
	var overflow: Array = []
	_collect_width_overflows(panel, overflow)
	_check(overflow.is_empty(), "no observer child control overflows viewport width: %s" % str(overflow))

	# --- empty-state copy is explicit (not the old terse debug line) ---------
	var empty_check: bool = str(panel.get("EMPTY_INSPECTOR_TEXT")).length() > 20
	_check(empty_check, "inspector empty state is worded clearly")
	panel.call("select_npc", null)
	var info_text: RichTextLabel = info
	_check(info_text.text.contains("No NPC selected"), "selecting null shows the empty inspector state")

	panel.queue_free()
	hud.queue_free()
	await _frames(2)


func new_control_has_positive_min_size(c: Control) -> bool:
	return c.size.x > 0.0 and c.size.y > 0.0


func _collect_width_overflows(node: Node, out: Array) -> void:
	for child in node.get_children():
		if child is Control:
			var c: Control = child
			if c.is_visible_in_tree():
				var r := c.get_global_rect()
				if r.position.x < -1.0 or r.end.x > VIEW.x + 1.0:
					out.append("%s %s" % [str(c.name), _rect_str(r)])
		_collect_width_overflows(child, out)


func _test_settings() -> void:
	var screen: CanvasLayer = load(SETTINGS_SCENE).instantiate()
	root.add_child(screen)
	screen.open()
	await _frames(4)

	var panel: Control = screen.get_node("Panel")
	var prect := panel.get_global_rect()
	_check(prect.position.y >= 80.0,
		"settings panel starts below HUD bar (top %.1f >= 80)" % prect.position.y)
	_check(prect.end.y <= VIEW.y + 0.5 and prect.end.x <= VIEW.x + 0.5 and prect.position.x >= 0.0,
		"settings panel sits inside viewport %s" % _rect_str(prect))
	var scroll: ScrollContainer = screen.get_node_or_null("Panel/Scroll")
	_check(scroll != null and scroll is ScrollContainer, "Panel/Scroll is a ScrollContainer")
	var vbox: VBoxContainer = screen.get_node("Panel/Scroll/VBox")
	_check(vbox.size.x <= scroll.size.x + 1.0,
		"settings rows fit scroll width (%.0f <= %.0f)" % [vbox.size.x, scroll.size.x])
	var presets: GridContainer = screen.get_node("Panel/Scroll/VBox/Presets")
	_check(presets is GridContainer and presets.columns == 2, "presets use a 2-column GridContainer")
	_check(presets.get_child_count() == 4, "four preset buttons present")
	var child_overflows: Array = []
	for child in vbox.get_children():
		if child is Control and child.visible:
			var c: Control = child
			var end_x: float = c.position.x + c.size.x
			if end_x > vbox.size.x + 1.0 or c.position.x < -1.0:
				child_overflows.append("%s (%.0f..%.0f of %.0f)" % [str(c.name), c.position.x, end_x, vbox.size.x])
	_check(child_overflows.is_empty(), "settings rows don't overflow horizontally: %s" % str(child_overflows))
	# Back button is now the final row rather than wedged before Audio/Local AI.
	_check(vbox.get_child(vbox.get_child_count() - 1).name == "CloseButton",
		"Back button is the last settings row (got %s)" % str(vbox.get_child(vbox.get_child_count() - 1).name))
	# Local AI controls exist with readable labels/buttons.
	_check(screen.get_node_or_null("Panel/Scroll/VBox/LocalStatus") != null, "LocalStatus node exists")
	var download: Button = screen.get_node_or_null("Panel/Scroll/VBox/LocalDownload")
	_check(download != null and download.text.strip_edges() != "", "download button has a visible label")
	var row: Node = screen.get_node_or_null("Panel/Scroll/VBox/LocalRow")
	_check(row != null and row.get_node_or_null("LocalPause") != null and row.get_node_or_null("LocalResume") != null,
		"Local AI pause/resume controls exist")
	# Palette button styling: cream text on warm charcoal (not default blue).
	var hard_btn: Button = presets.get_child(2)
	var bg: Color = (hard_btn.get_theme_stylebox("normal") as StyleBoxFlat).bg_color
	var fg: Color = hard_btn.get_theme_color("font_color")
	_check(_luma(fg) - _luma(bg) >= 0.5,
		"settings button contrast is readable (fg %.2f vs bg %.2f)" % [_luma(fg), _luma(bg)])
	_check(bg.r >= bg.b, "settings button background is warm charcoal, not blue (r %.2f b %.2f)" % [bg.r, bg.b])
	# Preset wiring still works.
	var difficulty: Node = root.get_node("Difficulty")
	var prev_preset: String = str(difficulty.preset)
	hard_btn.pressed.emit()
	_check(str(difficulty.preset) == "hard", "pressing Hard still sets difficulty (got %s)" % str(difficulty.preset))
	if prev_preset != "hard" and prev_preset != "":
		difficulty.set_preset(prev_preset)

	screen.queue_free()
	await _frames(2)


func _test_hud_pause_pill() -> void:
	var hud: CanvasLayer = load(HUD_SCENE).instantiate()
	root.add_child(hud)
	hud.visible = true
	await _frames(3)
	var pill: Control = hud.get_node_or_null("TopBar/PausePill")
	_check(pill != null, "HUD has TopBar/PausePill")
	if pill == null:
		hud.queue_free()
		return
	var pill_label: Label = pill.get_node_or_null("Label")
	_check(pill_label != null and pill_label.text == "PAUSED", "pause pill is labelled PAUSED")
	var day_label: Label = hud.get_node("TopBar/TimePanel/Margin/Column/Day")
	var base_day: String = day_label.text
	_check(not base_day.contains("PAUSED"), "day label no longer appends PAUSED text (got '%s')" % base_day)
	root.get_node("Scheduler").play()
	await _frames(1)
	_check(not pill.visible, "pill hidden while running")
	root.get_node("Scheduler").pause()
	await _frames(2)
	_check(pill.visible, "pill visible when paused")
	_check(not day_label.text.contains("PAUSED"), "day label stays clean while paused (got '%s')" % day_label.text)
	root.get_node("Scheduler").pause()
	await _frames(1)
	_check(not day_label.text.contains("PAUSED") and not day_label.text.contains("•  PAUSED"), "pausing repeatedly does not duplicate text")
	root.get_node("Scheduler").play()
	await _frames(1)
	_check(not pill.visible, "pill hides again after play")
	# Pill placement: inside HUD top bar, between LocationPanel and TimePanel, and inside 1280.
	var pr := pill.get_global_rect()
	var loc: Rect2 = hud.get_node("TopBar/LocationPanel").get_global_rect()
	var time: Rect2 = hud.get_node("TopBar/TimePanel").get_global_rect()
	_check(pr.position.x >= loc.end.x and pr.end.x <= time.position.x,
		"pause pill sits in the gap between HUD panels %s" % _rect_str(pr))
	_check(pr.position.y >= 0.0 and pr.end.y <= 74.0, "pause pill stays inside the HUD top bar (y %.0f..%.0f)" % [pr.position.y, pr.end.y])
	var pill_style: StyleBoxFlat = pill.get_theme_stylebox("panel") as StyleBoxFlat
	if pill_style != null and pill_label != null:
		var text_luma := _luma(pill_label.get_theme_color("font_color"))
		var pill_luma := _luma(pill_style.bg_color)
		_check(absf(text_luma - pill_luma) >= 0.35,
			"pause pill contrast readable (text %.2f vs bg %.2f)" % [text_luma, pill_luma])
	hud.queue_free()
	await _frames(2)


func _test_quit_case_button() -> void:
	var scene: PackedScene = load(QUIT_SCENE)
	_check(scene != null, "quit_case_button.tscn loads")
	if scene == null:
		return
	var quit_btn: CanvasLayer = scene.instantiate()
	root.add_child(quit_btn)
	var panel: PanelContainer = quit_btn.get_node("Panel")
	var btn: Button = quit_btn.get_node("Panel/Button")
	_check(btn.text == "Quit Case", "Quit Case button label")
	_check(not quit_btn.visible, "Quit Case starts hidden until investigation phase")
	var normal: StyleBoxFlat = btn.get_theme_stylebox("normal") as StyleBoxFlat
	var hover: StyleBoxFlat = btn.get_theme_stylebox("hover") as StyleBoxFlat
	var focus: StyleBoxFlat = btn.get_theme_stylebox("focus") as StyleBoxFlat
	var panel_style: StyleBoxFlat = panel.get_theme_stylebox("panel") as StyleBoxFlat
	_check(normal != null and hover != null and focus != null and panel_style != null,
		"Quit Case has normal/hover/focus/panel styleboxes")
	if normal != null and hover != null and focus != null and panel_style != null:
		var fg := btn.get_theme_color("font_color")
		var hover_fg := btn.get_theme_color("font_hover_color")
		_check(_luma(fg) - _luma(normal.bg_color) >= 0.5,
			"Quit Case normal text is readable (fg %.2f vs bg %.2f)" % [_luma(fg), _luma(normal.bg_color)])
		_check(_luma(hover_fg) - _luma(hover.bg_color) >= 0.45,
			"Quit Case hover text is readable (fg %.2f vs bg %.2f)" % [_luma(hover_fg), _luma(hover.bg_color)])
		_check(_luma(focus.border_color) - _luma(panel_style.bg_color) >= 0.4,
			"Quit Case focus ring is visible against panel (border %.2f vs panel %.2f)" % [_luma(focus.border_color), _luma(panel_style.bg_color)])
		_check(normal.bg_color.r >= normal.bg_color.b, "Quit Case uses warm charcoal palette, not default blue")
		_check(_luma(fg) >= 0.75, "Quit Case font is bright cream (luma %.2f)" % _luma(fg))
	# Top-right placement inside the HUD top bar; no overlap with HUD panels.
	var r := panel.get_global_rect()
	_check(r.position.x >= VIEW.x - 220.0 and r.end.x <= VIEW.x - 2.0 and r.position.y >= 4.0 and r.end.y <= 60.0,
		"Quit Case panel sits in the top-right HUD corner %s" % _rect_str(r))
	quit_btn.queue_free()


func _test_prompt_clearance() -> void:
	var prompt: CanvasLayer = load(PROMPT_SCENE).instantiate()
	root.add_child(prompt)
	var hud: CanvasLayer = load(HUD_SCENE).instantiate()
	root.add_child(hud)
	hud.visible = true
	await _frames(3)
	var panel: PanelContainer = prompt.get_node("Panel")
	var label: Label = prompt.get_node("Panel/Margin/Label")
	_check(not panel.visible, "prompt card hidden when there is no target")
	prompt.call("_on_targets_changed", null, null)
	_check(not panel.visible, "_on_targets_changed(null, null) keeps the prompt hidden")
	# Long two-line prompt: must stay above the controls legend and evidence panel.
	label.text = "[E] Search the research terminal\n[F] Talk to Dean Whitfield"
	panel.visible = true
	await _frames(3)
	var pr := panel.get_global_rect()
	var controls: Rect2 = hud.get_node("Controls").get_global_rect()
	var evidence: Rect2 = hud.get_node("EvidencePanel").get_global_rect()
	_check(pr.size.x >= 200.0 and pr.size.y >= 40.0, "prompt card sized to its text %s" % _rect_str(pr))
	_check(pr.position.x >= 0.0 and pr.end.x <= VIEW.x and pr.position.y >= 0.0 and pr.end.y <= VIEW.y,
		"prompt card inside viewport %s" % _rect_str(pr))
	_check(not pr.intersects(controls),
		"prompt card does not overlap HUD controls strip (prompt %s controls %s)" % [_rect_str(pr), _rect_str(controls)])
	_check(pr.end.y <= controls.position.y,
		"prompt sits above remaining controls row (bottom %.0f <= controls top %.0f)" % [pr.end.y, controls.position.y])
	_check(not pr.intersects(evidence),
		"prompt card does not overlap evidence panel (evidence %s)" % _rect_str(evidence))
	# The old scene put the Label directly under the CanvasLayer; new contract is Panel/Margin/Label.
	_check(prompt.get_node_or_null("Panel/Margin/Label") != null, "prompt label path exists")
	prompt.queue_free()
	hud.queue_free()
	await _frames(2)
