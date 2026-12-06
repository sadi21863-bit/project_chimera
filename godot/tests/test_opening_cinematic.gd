extends SceneTree

## Pins two behaviours of the opening cinematic:
##
##   1. the scripted death beats ("thud" / "scream") actually REQUEST A SOUND.
##      Before this the steps only moved the camera and the flash - the death
##      moment of the intro was completely silent. The assertion is behavioural:
##      the MusicManager SFX pool has to receive a stream with audio data, and
##      the two beats have to be two different sounds.
##   2. the type-on reveal writes the line out progressively (not all at once),
##      the skip path can complete it instantly, and a long line is not cut off
##      by the step timer.
##
## The cinematic scene is instantiated on its own - no game scene, no network.

## SFXHelper.ACCUSE (== SFXData.Category.ACCUSE) is the category the scream
## beat reuses: the catalogue has no "scream".
const SFX_CATEGORY_ACCUSE := 6

var _phase := 0
var _deadline := 20.0
var _failures := 0
var _done := false

var _cinematic: Variant = null
var _mm: Variant = null
var _pool_before: Array = []
var _thud_stream: Variant = null
var _scream_stream: Variant = null
var _typed_line := ""
var _frames := 0


func _check(label: String, cond: bool) -> void:
	if not cond:
		_failures += 1
		print("FAIL: %s" % label)


func _process(delta: float) -> bool:
	if _done:
		return true
	_deadline -= delta
	if _deadline <= 0.0:
		print("FAIL: test_opening_cinematic timed out (body threw before quit())")
		quit(1)
		return true
	if _phase == 0:
		_phase = 1
		_setup()
		return false
	if _phase == 1:
		_frames += 1
		_check_typewriter()
	return false


func _setup() -> void:
	var scene: Variant = load("res://scenes/ui/opening_cinematic.tscn")
	if scene == null:
		print("FAIL: opening_cinematic.tscn failed to load")
		_failures += 1
		_finish()
		return
	_cinematic = scene.instantiate()
	root.add_child(_cinematic)

	_mm = root.get_node_or_null("MusicManager")
	_check("MusicManager autoload present", _mm != null)
	if _mm == null:
		_finish()
		return

	# --- the script really carries the two death beats -----------------------
	var has_thud := false
	var has_scream := false
	for step in _cinematic.PARTY_SCRIPT:
		if str(step.get("type", "")) == "sfx":
			if str(step.get("sound", "")) == "thud":
				has_thud = true
			elif str(step.get("sound", "")) == "scream":
				has_scream = true
	_check("script contains a thud beat", has_thud)
	_check("script contains a scream beat", has_scream)

	# --- thud: must request a sound ----------------------------------------
	_pool_before = _pool_snapshot()
	_cinematic._play_sfx("thud")
	_thud_stream = _new_pool_stream(_pool_before)
	_check("thud beat requests a sound", _thud_stream != null)
	_check("thud sound carries audio data", _thud_stream is AudioStreamWAV and _thud_stream.data.size() > 0)
	_check("thud is played on the SFX bus", _sfx_pool_bus() == "SFX")

	# --- scream: must request a sound --------------------------------------
	_pool_before = _pool_snapshot()
	_cinematic._play_sfx("scream")
	_scream_stream = _new_pool_stream(_pool_before)
	_check("scream beat requests a sound", _scream_stream != null)
	_check("scream sound carries audio data", _scream_stream is AudioStreamWAV and _scream_stream.data.size() > 0)
	_check("thud and scream are different sounds", _thud_stream != null and _scream_stream != null and _thud_stream != _scream_stream)

	# --- the scream reuses the ACCUSE category (the catalogue has no scream) -
	var helper: Variant = root.get_node_or_null("SFXHelper")
	_check("SFXHelper autoload present", helper != null)
	if helper != null and _scream_stream != null:
		_check("scream is the ACCUSE category", _scream_stream == helper._gen.generate(SFX_CATEGORY_ACCUSE))
		_check("thud is not the ACCUSE category", _thud_stream != helper._gen.generate(SFX_CATEGORY_ACCUSE))

	# --- type-on reveal ------------------------------------------------------
	_typed_line = ""
	while _typed_line.length() < 220:
		_typed_line += "Crestwood Hall was alive with music and laughter. "
	_cinematic._typewriter_text(_typed_line)
	_check("typewriter starts with an empty label", str(_cinematic._body.text) == "")
	_check("typewriter reports that it is typing", _cinematic._typing == true)


func _check_typewriter() -> void:
	var revealed: String = str(_cinematic._body.text)
	if revealed.is_empty():
		return  # still waiting for the first character
	_check("typewriter reveals a prefix of the line", _typed_line.begins_with(revealed))
	_check("typewriter reveals progressively (not the whole line at once)", revealed.length() < _typed_line.length())

	# instant complete
	_cinematic.complete_typing()
	_check("typewriter can be completed instantly", str(_cinematic._body.text) == _typed_line)
	_check("typewriter is no longer typing after completion", _cinematic._typing == false)

	# the skip path must not leave a half typed line behind
	var other := "A detective with more questions than answers."
	_cinematic._typewriter_text(other)
	_cinematic._on_skip()
	_check("skip completes the line instantly", str(_cinematic._body.text) == other)

	# --- a long line is not cut off by the step timer ------------------------
	var long_line := ""
	while long_line.length() < 200:
		long_line += "Crestwood Hall was alive with music and laughter. "
	_cinematic._show_narration(long_line)
	var needed: float = float(long_line.length()) / 45.0
	_check("a long line stays up long enough to be typed", float(_cinematic._timer.time_left) >= needed)

	_finish()


func _pool_snapshot() -> Array:
	var out: Array = []
	if _mm == null:
		return out
	for p in _mm._sfx_players:
		out.append(p.stream)
	return out


func _new_pool_stream(before: Array) -> Variant:
	if _mm == null:
		return null
	for i in range(_mm._sfx_players.size()):
		var p: Variant = _mm._sfx_players[i]
		if p.stream == null:
			continue
		if i >= before.size() or before[i] != p.stream:
			return p.stream
	return null


func _sfx_pool_bus() -> String:
	if _mm == null:
		return ""
	for p in _mm._sfx_players:
		return str(p.bus)
	return ""


func _finish() -> void:
	if _done:
		return
	_done = true
	if _failures == 0:
		print("PASS: test_opening_cinematic")
	else:
		print("FAIL: test_opening_cinematic — %d failures" % _failures)
	quit(_failures)
