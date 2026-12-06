extends SceneTree

## Pins the audio preference persistence:
##
##   1. the music / ambience volumes survive a save -> load round trip, so the
##      settings screen sliders remember their values between sessions;
##   2. a change made right before the game closes is still written (the
##      debounced write would never fire otherwise);
##   3. the SFX API the settings screen can call later exists and works
##      (set/get volume on the SFX bus, plus mute);
##   4. the music / ambience / SFX players sit on the buses their sliders
##      govern, and an ambience slider move reaches the player that is
##      playing the loop - the settings really control the audio.
##
## Everything is written to a scratch file so the test never touches the
## player's real preferences.

const SCRATCH_PATH := "user://test_audio_settings_roundtrip.json"

var _phase := 0
var _deadline := 20.0
var _failures := 0


func _check(label: String, cond: bool) -> void:
	if not cond:
		_failures += 1
		print("FAIL: %s" % label)


func _process(delta: float) -> bool:
	if _phase == 0:
		_phase = 1
		_body()
		if _failures == 0:
			print("PASS: test_audio_settings")
		else:
			print("FAIL: test_audio_settings — %d failures" % _failures)
		quit(_failures)
		return true
	_deadline -= delta
	if _deadline <= 0.0:
		print("FAIL: test_audio_settings timed out (body threw before quit())")
		quit(1)
		return true
	return false


func _body() -> void:
	var mm: Variant = root.get_node_or_null("MusicManager")
	_check("MusicManager autoload present", mm != null)
	if mm == null:
		return

	_remove_scratch()

	# Redirect the autoload's writes to a scratch file so the test never
	# touches the player's real preferences.
	mm.set("_settings_path", SCRATCH_PATH)
	mm.set_music_volume(-21.0)
	mm.set_ambience_volume(-33.0)
	mm.flush_audio_settings()
	_check("preferences file written", FileAccess.file_exists(SCRATCH_PATH))

	var parsed: Variant = _read_scratch()
	_check("preferences file holds valid JSON", parsed is Dictionary)
	if parsed is Dictionary:
		_check("music volume persisted", is_equal_approx(float(parsed.get("music_db", 0.0)), -21.0))
		_check("ambience volume persisted", is_equal_approx(float(parsed.get("ambience_db", 0.0)), -33.0))

	# --- a new session restores them ----------------------------------------
	var mm2: Variant = load("res://autoload/music_manager.gd").new()
	mm2.set("_settings_path", SCRATCH_PATH)
	root.add_child(mm2)
	_check("new session restores the music volume", is_equal_approx(mm2.get_music_volume(), -21.0))
	_check("new session restores the ambience volume", is_equal_approx(mm2.get_ambience_volume(), -33.0))

	# --- the API the settings screen can use for SFX later -------------------
	var sfx_idx := AudioServer.get_bus_index("SFX")
	_check("SFX bus exists", sfx_idx != -1)
	mm2.set_sfx_volume(-9.0)
	_check("sfx volume round-trips", is_equal_approx(mm2.get_sfx_volume(), -9.0))
	if sfx_idx != -1:
		_check("sfx volume reaches the SFX bus", is_equal_approx(AudioServer.get_bus_volume_db(sfx_idx), -9.0))
	mm2.set_sfx_muted(true)
	_check("sfx mute round-trips", mm2.is_sfx_muted() == true)
	if sfx_idx != -1:
		_check("sfx bus is muted", AudioServer.is_bus_mute(sfx_idx) == true)
	mm2.set_sfx_muted(false)
	_check("sfx mute can be cleared", mm2.is_sfx_muted() == false)
	if sfx_idx != -1:
		_check("sfx bus is unmuted", AudioServer.is_bus_mute(sfx_idx) == false)

	# --- mute flags persist as well -----------------------------------------
	mm2.set_music_muted(true)
	mm2.flush_audio_settings()
	var mm3: Variant = load("res://autoload/music_manager.gd").new()
	mm3.set("_settings_path", SCRATCH_PATH)
	root.add_child(mm3)
	_check("mute flag survives the round trip", mm3.is_music_muted() == true)

	# --- a change made just before the game closes is still written ---------
	mm3.set_ambience_volume(-7.0)
	_check("a slider move leaves the write pending", float(mm3.get("_save_delay")) > 0.0)
	mm3.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
	_check("the pending write is flushed on close", float(mm3.get("_save_delay")) == 0.0)
	var flushed: Variant = _read_scratch()
	_check("the flushed file holds the last value set",
		flushed is Dictionary and is_equal_approx(float(flushed.get("ambience_db", 0.0)), -7.0))

	# --- the loops play on the buses the sliders govern ----------------------
	# The asset ambience loops run through the ambience player on the Ambience
	# bus, so the ambience slider and mute actually govern them (the same for
	# music on Music and stingers on SFX).
	_check("ambience loop plays on the Ambience bus", str(mm._ambience_player.bus) == "Ambience")
	_check("music plays on the Music bus", str(mm._music_player.bus) == "Music")
	var sfx_pool_on_bus := true
	for p in mm._sfx_players:
		if str(p.bus) != "SFX":
			sfx_pool_on_bus = false
	_check("every SFX pool player plays on the SFX bus", sfx_pool_on_bus)

	# A slider move must reach the player that is playing the loop. While a
	# crossfade is in flight the ramp owns the volume, so settle it first.
	_settle_ambience_player(mm)
	mm.set_ambience_volume(-15.0)
	_check("ambience slider move reaches the ambience player",
		is_equal_approx(float(mm._ambience_player.volume_db), -15.0))

	# --- cleanup -------------------------------------------------------------
	# Cancel any pending write before restoring the real path, so the test can
	# never leave the player's preferences changed.
	mm.set("_save_delay", 0.0)
	mm.set("_settings_path", mm.SETTINGS_PATH)
	mm2.set("_save_delay", 0.0)
	mm3.set("_save_delay", 0.0)
	mm2.queue_free()
	mm3.queue_free()
	_remove_scratch()


## Stops the boot-time ambience crossfade so a volume set is applied to the
## player immediately (while a crossfade runs, the fade's own ramp owns the
## volume and application is deferred).
func _settle_ambience_player(mm: Variant) -> void:
	var tween: Variant = mm.get("_ambience_crossfade")
	if tween != null and tween.is_valid():
		tween.kill()
	mm.set("_ambience_crossfading", false)


func _read_scratch() -> Variant:
	if not FileAccess.file_exists(SCRATCH_PATH):
		return {}
	var file := FileAccess.open(SCRATCH_PATH, FileAccess.READ)
	if file == null:
		return {}
	var text := file.get_as_text()
	file.close()
	return JSON.parse_string(text)


func _remove_scratch() -> void:
	if not FileAccess.file_exists(SCRATCH_PATH):
		return
	var dir := DirAccess.open("user://")
	if dir != null:
		dir.remove(SCRATCH_PATH.get_file())
