extends SceneTree

## Pins the ambience wiring:
##
##   1. the three "Chimera Audio Pass" loops on disk are actually selected for
##      the dorm / outdoor / server-room locations (they used to be dead files);
##      the library shares the server-room bed - it is the university wing's
##      terminal room;
##   2. every location the game can travel to has an explicit ambience profile,
##      so a location added to LocationManager cannot silently fall back to a
##      generated pad;
##   3. the selected streams LOOP instead of playing once, and the loop covers
##      the whole file (a wrong loop_end would click once per cycle);
##   4. moving between locations that share an ambience profile does NOT
##      restart the loop - it keeps playing;
##   5. switching to a location with a DIFFERENT profile really reassigns the
##      ambience player's stream through the runtime path (signal handler ->
##      crossfade tween -> swap), not just in the lookup dictionaries.

var _stage := 0
var _deadline := 20.0
var _failures := 0

var _mm: Variant = null
var _expected_ambience_db := 0.0
var _proof_before_stream: Variant = null


func _check(label: String, cond: bool) -> void:
	if not cond:
		_failures += 1
		print("FAIL: %s" % label)


func _process(delta: float) -> bool:
	_deadline -= delta
	if _deadline <= 0.0:
		print("FAIL: test_ambience_wiring timed out before the crossfades settled")
		quit(1)
		return true
	if _stage == 0:
		_stage = 1
		_sync_body()
		if _failures > 0:
			return _finish()
		_begin_crossfade_proof("campus")
		_stage = 2
	elif _stage == 2:
		if not bool(_mm.get("_ambience_crossfading")):
			_check_landed("campus", "ambient_outdoor_loop.wav")
			_begin_crossfade_proof("library")
			_stage = 3
	elif _stage == 3:
		if not bool(_mm.get("_ambience_crossfading")):
			_check_landed("library", "ambient_server_loop.wav")
			_key_sequence_body()
			return _finish()
	return false


func _sync_body() -> void:
	_mm = root.get_node_or_null("MusicManager")
	_check("MusicManager autoload present", _mm != null)
	if _mm == null:
		return

	# --- location -> ambience profile ---------------------------------------
	_check("dorm uses the dorm profile", str(_mm.LOCATION_AMBIENCE.get("dorm", "")) == "ambience_dorm")
	_check("bedroom_1 uses the dorm profile", str(_mm.LOCATION_AMBIENCE.get("bedroom_1", "")) == "ambience_dorm")
	_check("campus uses the outside profile", str(_mm.LOCATION_AMBIENCE.get("campus", "")) == "ambience_outside")
	_check("courtyard uses the outside profile", str(_mm.LOCATION_AMBIENCE.get("courtyard", "")) == "ambience_outside")
	_check("server_room uses the server profile", str(_mm.LOCATION_AMBIENCE.get("server_room", "")) == "ambience_server")
	_check("library shares the server profile", str(_mm.LOCATION_AMBIENCE.get("library", "")) == "ambience_server")

	# The mapping is also reachable through the public accessor (the UI asks
	# "what would this room sound like" without touching the map).
	_check("public accessor agrees for the dorm", str(_mm.get_ambience_key_for_location("dorm")) == "ambience_dorm")
	_check("public accessor agrees for the campus", str(_mm.get_ambience_key_for_location("campus")) == "ambience_outside")
	_check("public accessor agrees for the server room", str(_mm.get_ambience_key_for_location("server_room")) == "ambience_server")
	_check("public accessor agrees for the library", str(_mm.get_ambience_key_for_location("library")) == "ambience_server")
	_check("public accessor falls back for an unknown room", str(_mm.get_ambience_key_for_location("nowhere")) == "ambience_room")

	# --- every real location carries an explicit profile ---------------------
	# If a location were missing from the map it would silently play a
	# generated pad instead of one of the real loop assets.
	var lm: Variant = root.get_node_or_null("LocationManager")
	_check("LocationManager autoload present", lm != null)
	if lm != null:
		for loc_id in lm.LOCATIONS.keys():
			_check("location '%s' has an explicit ambience profile" % loc_id,
				_mm.LOCATION_AMBIENCE.has(loc_id))

	# --- ambience profile -> the real asset on disk --------------------------
	var expected_asset := {
		"ambience_dorm": "ambient_dorm_loop.wav",
		"ambience_outside": "ambient_outdoor_loop.wav",
		"ambience_server": "ambient_server_loop.wav",
	}
	for key in expected_asset.keys():
		var profile := str(key)
		var asset_path: String = str(_mm.AMBIENT_LOOP_PATHS.get(profile, ""))
		_check("%s points at a file that exists" % profile,
			asset_path != "" and ResourceLoader.exists(asset_path))
		var stream: Variant = _mm._get_ambience_stream(profile)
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
			_mm._get_ambience_stream(profile) == stream)

	# The three profiles must resolve to three DIFFERENT real assets - if two
	# keys pointed at one file, the crossfade proof below could not tell a
	# location change from "same loop, keep playing".
	_check("dorm and outside loops are different assets",
		_mm._get_ambience_stream("ambience_dorm") != _mm._get_ambience_stream("ambience_outside"))
	_check("dorm and server loops are different assets",
		_mm._get_ambience_stream("ambience_dorm") != _mm._get_ambience_stream("ambience_server"))
	_check("outside and server loops are different assets",
		_mm._get_ambience_stream("ambience_outside") != _mm._get_ambience_stream("ambience_server"))

	# --- the loop must not restart when the location changes -----------------
	# Neutralise the boot-time crossfade first (MusicManager fades the startup
	# ambience in over ~2 s) so the player below is in a stable, known state.
	_settle_ambience_player()
	_expected_ambience_db = float(_mm.get_ambience_volume())
	_mm._ambience_player.volume_db = _expected_ambience_db
	var dorm_stream: Variant = _mm._get_ambience_stream("ambience_dorm")
	_check("dorm ambience is the startup profile", str(_mm.get("_current_ambience_key")) == "ambience_dorm")
	_mm._ambience_player.stream = dorm_stream
	_mm._ambience_player.play()
	var crossfade_before: Variant = _mm.get("_ambience_crossfade")
	_mm._on_location_changed("bedroom_1")
	_check("bedroom_1 keeps the dorm ambience profile", str(_mm.get("_current_ambience_key")) == "ambience_dorm")
	_check("bedroom_1 did not swap the ambience loop", _mm._ambience_player.stream == dorm_stream)
	_check("bedroom_1 did not start a new crossfade", _mm.get("_ambience_crossfade") == crossfade_before)


## Kills the in-flight ambience crossfade (if any) and clears its flag so
## volume application / the direct stream assignment below are deterministic.
func _settle_ambience_player() -> void:
	var tween: Variant = _mm.get("_ambience_crossfade")
	if tween != null and tween.is_valid():
		tween.kill()
	_mm.set("_ambience_crossfading", false)


## Triggers a real location change and records what was playing, so the
## landed check can prove the stream actually changed.
func _begin_crossfade_proof(loc: String) -> void:
	_proof_before_stream = _mm._ambience_player.stream
	_mm._on_location_changed(loc)
	_check("%s starts an ambience crossfade" % loc, bool(_mm.get("_ambience_crossfading")))


## Called once the crossfade to `loc` has settled: the player must be playing
## the destination location's real loop asset.
func _check_landed(loc: String, expected_file: String) -> void:
	var stream: Variant = _mm._ambience_player.stream
	_check("%s crossfade assigned the %s asset" % [loc, expected_file],
		stream != null and str(stream.resource_path).ends_with(expected_file))
	_check("%s changed the stream that was playing" % loc, stream != _proof_before_stream)
	_check("%s loop is playing after the crossfade" % loc, _mm._ambience_player.playing)
	_check("%s crossfade restored the ambience volume" % loc,
		is_equal_approx(float(_mm._ambience_player.volume_db), _expected_ambience_db))
	_check("%s crossfade completed" % loc, not bool(_mm.get("_ambience_crossfading")))


## The profile key must follow location switches as well (it is what keeps a
## later same-profile move from restarting the loop).
func _key_sequence_body() -> void:
	_mm._on_location_changed("campus")
	_check("campus switches to the outside profile", str(_mm.get("_current_ambience_key")) == "ambience_outside")
	_mm._on_location_changed("courtyard")
	_check("courtyard keeps the outside profile", str(_mm.get("_current_ambience_key")) == "ambience_outside")
	_mm._on_location_changed("server_room")
	_check("server room switches to the server profile", str(_mm.get("_current_ambience_key")) == "ambience_server")


func _finish() -> bool:
	if _failures == 0:
		print("PASS: test_ambience_wiring")
	else:
		print("FAIL: test_ambience_wiring — %d failures" % _failures)
	quit(_failures)
	return true
