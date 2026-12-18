extends SceneTree

var _phase := 0

func _process(_delta: float) -> bool:
	if _phase == 0:
		_phase = 1
		var screen = load("res://scenes/ui/settings_screen.tscn").instantiate()
		root.add_child(screen)
		var diff = root.get_node("Difficulty")
		var failures := 0

		screen.open()
		# Regression: the settings panel used to overflow 720 px under the 16/20 px type
		# scale (title cut at the top, attribution off the bottom). It must sit inside
		# the viewport and below the HUD bar, with its content scrollable.
		var panel: Control = screen.get_node("Panel")
		var vp: Vector2 = screen.get_viewport().get_visible_rect().size
		if panel.position.y < 80.0:
			failures += 1; print("FAIL: settings panel starts under the HUD (top %.0f)" % panel.position.y)
		if panel.position.y + panel.size.y > vp.y:
			failures += 1; print("FAIL: settings panel runs off the bottom (%.0f > %.0f)" % [
				panel.position.y + panel.size.y, vp.y])
		var scroll: ScrollContainer = screen.get_node_or_null("Panel/Scroll")
		if scroll == null or not (scroll is ScrollContainer):
			failures += 1; print("FAIL: settings panel content is not inside a ScrollContainer")
		var preset_btns: int = screen.get_node("Panel/Scroll/VBox/Presets").get_child_count()
		if preset_btns != 4:
			failures += 1; print("FAIL: expected 4 preset buttons, got %d" % preset_btns)

		# index 2 = hard (easy, medium, hard, extreme)
		var hard_btn = screen.get_node("Panel/Scroll/VBox/Presets").get_child(2)
		hard_btn.pressed.emit()
		if diff.preset != "hard":
			failures += 1; print("FAIL: pressing hard should set difficulty (got %s)" % diff.preset)
		if int(diff.get_value("deadline_days")) != 10:
			failures += 1; print("FAIL: hard deadline should be 10")

		if failures == 0:
			print("PASS: test_settings_screen")
		quit(failures)
		return true
	return false
