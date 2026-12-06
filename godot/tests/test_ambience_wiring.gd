extends SceneTree

## Pins the ambience wiring:
##
##   1. the three "Chimera Audio Pass" loops on disk are actually selected for
##      the dorm / outdoor / server-room locations (they used to be dead files);
##   2. the selected streams LOOP instead of playing once, and the loop covers
##      the whole file (a wrong loop_end would click once per cycle);
##   3. moving between locations that share an ambience profile does NOT
##      restart the loop - it keeps playing.

var _phase := 0
var _deadline := 15.0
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
			print("PASS: test_ambience_wiring")
		else:
			print("FAIL: test_ambience_wiring — %d failures" % _failures)
		quit(_failures)
		return true
	_deadline -= delta
	if _deadline <= 0.0:
		print("FAIL: test_ambience_wiring timed out (body threw before quit())")
		quit(1)
		return true
	return false


func _body() -> void:
	var mm: Variant = root.get_node_or_null("MusicManager")
	_check("MusicManager autoload present", mm != null)
	if mm == null:
		return

	# --- location -> ambience profile ---------------------------------------
	_check("dorm uses the dorm profile", str(mm.LOCATION_AMBIENCE.get("dorm", "")) == "ambience_dorm")
	_check("bedroom_1 uses the dorm profile", str(mm.LOCATION_AMBIENCE.get("bedroom_1", "")) == "ambience_dorm")
	_check("campus uses the outside profile", str(mm.LOCATION_AMBIENCE.get("campus", "")) == "ambience_outside")
	_check("courtyard uses the outside profile", str(mm.LOCATION_AMBIENCE.get("courtyard", "")) == "ambience_outside")
	_check("server_room uses the server profile", str(mm.LOCATION_AMBIENCE.get("server_room", "")) == "ambience_server")

	# The mapping is also reachable through the public accessor (the UI asks
	# "what would this room sound like" without touching the map).
	_check("public accessor agrees for the dorm", str(mm.get_ambience_key_for_location("dorm")) == "ambience_dorm")
	_check("public accessor agrees for the campus", str(mm.get_ambience_key_for_location("campus")) == "ambience_outside")
	_check("public accessor agrees for the server room", str(mm.get_ambience_key_for_location("server_room")) == "ambience_server")
	_check("public accessor falls back for an unknown room", str(mm.get_ambience_key_for_location("nowhere")) == "ambience_room")

	# --- ambience profile -> the real asset on disk --------------------------
	var expected_asset := {
		"ambience_dorm": "ambient_dorm_loop.wav",
		"ambience_outside": "ambient_outdoor_loop.wav",
		"ambience_server": "ambient_server_loop.wav",
	}
	for key in expected_asset.keys():
		var profile := str(key)
		var asset_path: String = str(mm.AMBIENT_LOOP_PATHS.get(profile, ""))
		_check("%s points at a file that exists" % profile,
			asset_path != "" and ResourceLoader.exists(asset_path))
		var stream: Variant = mm._get_ambience_stream(profile)
		_check("%s resolves to a stream" % profile, stream != null)
		if stream == null:
			continue
		_check("%s plays the %s asset" % [profile, str(expected_asset[key])],
			str(stream.resource_path).ends_with(str(expected_asset[key])))
		_check("%s loops instead of playing once" % profile,
			stream is AudioStreamWAV and stream.loop_mode == AudioStreamWAV.LOOP_FORWARD)
		_check("%s has a loop end point" % profile,
			stream is AudioStreamWAV and stream.loop_end > 0)
		# The loop must cover the whole file, otherwise the bed clicks once per
		# cycle. The three loops are 6.0 s of 22050 Hz stereo audio.
		if stream is AudioStreamWAV:
			var expected_frames: int = int(round(stream.get_length() * float(stream.mix_rate)))
			_check("%s loops the whole file" % profile, stream.loop_end == expected_frames)
			_check("%s loop length matches the asset" % profile,
				absf(stream.get_length() - 6.0) < 0.5)
		_check("%s is cached (same instance every call)" % profile,
			mm._get_ambience_stream(profile) == stream)

	# --- the loop must not restart when the location changes -----------------
	var dorm_stream: Variant = mm._get_ambience_stream("ambience_dorm")
	_check("dorm ambience is the startup profile", str(mm._current_ambience_key) == "ambience_dorm")
	mm._ambience_player.stream = dorm_stream
	mm._ambience_player.play()
	var crossfade_before: Variant = mm._ambience_crossfade
	mm._on_location_changed("bedroom_1")
	_check("bedroom_1 keeps the dorm ambience profile", str(mm._current_ambience_key) == "ambience_dorm")
	_check("bedroom_1 did not swap the ambience loop", mm._ambience_player.stream == dorm_stream)
	_check("bedroom_1 did not start a new crossfade", mm._ambience_crossfade == crossfade_before)

	# --- switching profiles does crossfade -----------------------------------
	mm._on_location_changed("campus")
	_check("campus switches to the outside profile", str(mm._current_ambience_key) == "ambience_outside")
	mm._on_location_changed("courtyard")
	_check("courtyard keeps the outside profile", str(mm._current_ambience_key) == "ambience_outside")
	mm._on_location_changed("server_room")
	_check("server room switches to the server profile", str(mm._current_ambience_key) == "ambience_server")
