extends SceneTree

## Pins the clue banner behaviour:
##
##   1. a found clue makes the banner appear;
##   2. the banner fades IN on a tween instead of popping in;
##   3. the exit is graceful - the banner fades out and is only hidden once
##      the fade is over (it used to vanish the instant the hold time was up);
##   4. the banner also leaves on its own when the hold time runs out.

var _phase := 0
var _deadline := 20.0
var _failures := 0
var _done := false
var _toast2: Variant = null


func _check(label: String, cond: bool) -> void:
	if not cond:
		_failures += 1
		print("FAIL: %s" % label)


func _process(delta: float) -> bool:
	if _done:
		return true
	_deadline -= delta
	if _deadline <= 0.0:
		print("FAIL: test_clue_toast timed out (body threw before quit())")
		quit(1)
		return true
	if _phase == 0:
		_phase = 1
		_body()
		return false
	if _phase == 1:
		# the banner has to leave on its own once the hold time is up
		if _toast2 != null and not _toast2._label.visible:
			_check("banner hides itself when the hold time is up", true)
			_finish()
	return false


func _body() -> void:
	var scene: Variant = load("res://scenes/ui/clue_toast.tscn")
	if scene == null:
		print("FAIL: clue_toast.tscn failed to load")
		_failures += 1
		_finish()
		return
	var toast: Variant = scene.instantiate()
	root.add_child(toast)

	_check("toast label exists", toast._label != null)
	_check("toast starts hidden", not toast._label.visible)

	# --- a clue makes the banner appear -------------------------------------
	toast._on_clue_discovered("clue_keys")
	_check("banner appears when a clue is found", toast._label.visible)
	_check("banner starts its fade-in from transparent", is_equal_approx(toast._label.modulate.a, 0.0))
	_check("banner arms a hold timer", float(toast._timer) > 0.0)
	_check("banner shows the clue title", str(toast._label.text).length() > 0)

	# --- the fade-in is gradual ---------------------------------------------
	_check("banner fade-in is tweened", toast._tween != null and toast._tween.is_valid())
	toast._tween.custom_step(0.09)
	var mid: float = toast._label.modulate.a
	_check("banner fades in gradually", mid > 0.05 and mid < 0.95)

	# --- the exit is graceful, not a cut -------------------------------------
	toast._fade_out()
	_check("banner is not hidden the instant the exit is requested", toast._label.visible)
	_check("banner exit is driven by a tween", toast._tween != null and toast._tween.is_valid())
	toast._tween.custom_step(0.05)
	var fading: float = toast._label.modulate.a
	_check("banner fades out gradually", fading < mid and fading > 0.0)
	_check("banner is still visible mid fade", toast._label.visible)
	var guard := 0
	while toast._label.visible and guard < 200:
		toast._tween.custom_step(0.05)
		guard += 1
	_check("banner is hidden once the fade finishes", not toast._label.visible)
	_check("banner alpha ends at 0", is_equal_approx(toast._label.modulate.a, 0.0))

	# --- and it also leaves on its own when the hold time runs out ----------
	_toast2 = scene.instantiate()
	root.add_child(_toast2)
	_toast2._on_clue_discovered("clue_logbook")
	_check("second banner is visible", _toast2._label.visible)
	_toast2._timer = 0.0001


func _finish() -> void:
	if _done:
		return
	_done = true
	if _failures == 0:
		print("PASS: test_clue_toast")
	else:
		print("FAIL: test_clue_toast — %d failures" % _failures)
	quit(_failures)
