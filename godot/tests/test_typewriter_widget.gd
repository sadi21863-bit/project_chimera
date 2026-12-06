extends SceneTree

## Pins the type-on reveal of the dialogue widget (scripts/ui/portrait_display.gd):
##
##   1. the line is set up front but revealed PROGRESSIVELY, not dumped in at
##      once (the widget used to be a plain text swap);
##   2. the instant-complete path still works, so a skip can finish the line.
##
## The widget is instantiated on its own - no game scene, no network.

var _phase := 0
var _deadline := 20.0
var _failures := 0
var _done := false

var _widget: Variant = null
var _line := ""


func _check(label: String, cond: bool) -> void:
	if not cond:
		_failures += 1
		print("FAIL: %s" % label)


func _process(delta: float) -> bool:
	if _done:
		return true
	_deadline -= delta
	if _deadline <= 0.0:
		print("FAIL: test_typewriter_widget timed out (body threw before quit())")
		quit(1)
		return true
	if _phase == 0:
		_phase = 1
		_setup()
		return false
	if _phase == 1:
		_check_reveal()
	return false


func _setup() -> void:
	var scene: Variant = load("res://scenes/ui/portrait_display.tscn")
	if scene == null:
		print("FAIL: portrait_display.tscn failed to load")
		_failures += 1
		_finish()
		return
	_widget = scene.instantiate()
	root.add_child(_widget)

	_check("widget has a dialogue label", _widget.dialogue_text != null)
	if _widget.dialogue_text == null:
		_finish()
		return

	_line = ""
	while _line.length() < 180:
		_line += "Crestwood Hall was alive with music and laughter. "
	_widget.show_dialogue("alex", _line)
	_check("the full line is set up front", str(_widget.dialogue_text.text) == _line)
	_check("nothing is revealed yet", is_equal_approx(float(_widget.dialogue_text.visible_ratio), 0.0))


func _check_reveal() -> void:
	var ratio: float = float(_widget.dialogue_text.visible_ratio)
	if ratio <= 0.0:
		return  # still waiting for the first character
	_check("the reveal is progressive, not a dump", ratio < 1.0)
	_check("the reveal starts at the beginning of the line", ratio < 0.5)

	# --- the instant complete path ------------------------------------------
	_widget.complete_typing()
	_check("the line can be completed instantly", is_equal_approx(float(_widget.dialogue_text.visible_ratio), 1.0))
	_check("the completed text is the whole line", str(_widget.dialogue_text.text) == _line)

	_finish()


func _finish() -> void:
	if _done:
		return
	_done = true
	if _failures == 0:
		print("PASS: test_typewriter_widget")
	else:
		print("FAIL: test_typewriter_widget — %d failures" % _failures)
	quit(_failures)
