extends Node

## Centralised music + ambience manager. Responds to time-of-day, location changes,
## and game-phase transitions to crossfade between procedural ambient pads.
##
## Audio buses are created on the fly if they don't exist yet, so no .tres layout
## file is required. Procedural streams use sine + filtered-noise pads that fit the
## detective-mystery mood.
##
## Volume / mute preferences are persisted to user://audio_settings.json (the same
## user:// + JSON pattern as autoload/tutorial.gd) so the settings screen sliders
## remember their values between sessions. The SFX bus has the same API so the
## settings screen can grow an SFX slider later without another round trip.

signal music_volume_changed(db: float)
signal ambience_volume_changed(db: float)
signal sfx_volume_changed(db: float)
signal audio_mute_changed(channel: String, muted: bool)

const CROSSFADE_SECONDS := 2.0

## Where the audio preferences live. Same user:// + JSON pattern as tutorial.gd.
const SETTINGS_PATH := "user://audio_settings.json"
## Writes are debounced so dragging a slider does not hammer the disk.
const SAVE_DEBOUNCE_SECONDS := 1.0
## The first frames of a process have a huge delta (the engine is still
## booting), so the write waits a couple of frames before it starts counting.
const SAVE_SETTLE_FRAMES := 2

const DEFAULT_MUSIC_DB := -6.0
const DEFAULT_AMBIENCE_DB := -12.0
const DEFAULT_SFX_DB := 0.0
const MIN_DB := -60.0
const MAX_DB := 12.0

var _music_player: AudioStreamPlayer = null
var _ambience_player: AudioStreamPlayer = null
var _sfx_players: Array[AudioStreamPlayer] = []
const SFX_POOL_SIZE := 4

var _current_music_key := ""
var _current_ambience_key := ""

# Music and ambience crossfade independently (hour-of-day vs location), so they
# get their own tween - a location change must not cancel a music crossfade.
var _music_crossfade: Tween = null
var _ambience_crossfade: Tween = null
var _music_crossfading := false
var _ambience_crossfading := false

# User-facing preferences (persisted between sessions).
var _music_volume_db := DEFAULT_MUSIC_DB
var _ambience_volume_db := DEFAULT_AMBIENCE_DB
var _sfx_volume_db := DEFAULT_SFX_DB
var _muted := {"music": false, "ambience": false, "sfx": false}

# Stream caches. Returning the SAME resource for a key is what lets the
# crossfade helper tell "same loop, keep playing" from "new loop, fade across".
var _music_stream_cache: Dictionary = {}
var _ambience_stream_cache: Dictionary = {}

var _settings_path := SETTINGS_PATH
var _save_delay := 0.0
var _save_frames := 0

var _scheduler: Node = null
var _location_manager: Node = null
var _game_flow: Node = null

# Mood map: hour-of-day -> mood key
const HOUR_MOOD := {
	0: "night", 1: "night", 2: "night", 3: "night", 4: "night",
	5: "dawn", 6: "dawn", 7: "dawn",
	8: "day", 9: "day", 10: "day", 11: "day",
	12: "day", 13: "day", 14: "day", 15: "day",
	16: "dusk", 17: "dusk", 18: "dusk",
	19: "night", 20: "night", 21: "night", 22: "night", 23: "night",
}

# Per-location ambience overrides
const LOCATION_AMBIENCE := {
	"lobby": "ambience_dorm",
	"dorm": "ambience_dorm",
	"bedroom_1": "ambience_dorm", "bedroom_2": "ambience_dorm",
	"bedroom_3": "ambience_dorm", "bedroom_4": "ambience_dorm",
	"bedroom_5": "ambience_dorm", "bedroom_6": "ambience_dorm",
	"daniel_room": "ambience_dorm",
	"hallway": "ambience_dorm", "landing": "ambience_dorm", "kitchen": "ambience_dorm",
	"common_room": "ambience_dorm", "bathroom": "ambience_dorm",
	"detective_room": "ambience_room",
	"police_station": "ambience_room",
	"university": "ambience_room",
	"campus": "ambience_outside",
	"courtyard": "ambience_outside",
	"server_room": "ambience_server",
	# The library is the university wing's terminal room (search_data.gd puts
	# the research terminal there), so it shares the server-room machine bed
	# instead of falling back to a generated pad.
	"library": "ambience_server",
	"hospital": "ambience_hospital",
	"bar": "ambience_bar",
}


func _ready() -> void:
	_ensure_buses()
	_music_player = AudioStreamPlayer.new()
	_music_player.name = "MusicPlayer"
	_music_player.bus = "Music"
	_music_player.volume_db = _music_volume_db
	add_child(_music_player)

	_ambience_player = AudioStreamPlayer.new()
	_ambience_player.name = "AmbiencePlayer"
	_ambience_player.bus = "Ambience"
	_ambience_player.volume_db = _ambience_volume_db
	add_child(_ambience_player)

	for i in range(SFX_POOL_SIZE):
		var p := AudioStreamPlayer.new()
		p.name = "SfxPool_%d" % i
		p.bus = "SFX"
		add_child(p)
		_sfx_players.append(p)

	_scheduler = _get_node_safe("Scheduler")
	_location_manager = _get_node_safe("LocationManager")
	_game_flow = _get_node_safe("GameFlow")

	if _scheduler != null:
		_scheduler.time_changed.connect(_on_time_changed)
	if _location_manager != null:
		_location_manager.location_changing.connect(_on_location_changed)
	if _game_flow != null:
		_game_flow.phase_changed.connect(_on_phase_changed)

	# Restore persisted preferences before anything plays.
	_load_settings()

	var start_loc: String = "dorm"
	if _location_manager != null:
		start_loc = str(_location_manager.current_id)
	_update_ambience_for_location(start_loc)


func _get_node_safe(autoload_name: String) -> Node:
	return get_node_or_null("/root/" + autoload_name)


# ---------------------------------------------------------------------------
# Bus setup
# ---------------------------------------------------------------------------

func _ensure_buses() -> void:
	if AudioServer.get_bus_index("Music") == -1:
		var idx := AudioServer.bus_count
		AudioServer.add_bus(idx)
		AudioServer.set_bus_name(idx, "Music")
		AudioServer.set_bus_send(idx, "Master")
	if AudioServer.get_bus_index("SFX") == -1:
		var idx := AudioServer.bus_count
		AudioServer.add_bus(idx)
		AudioServer.set_bus_name(idx, "SFX")
		AudioServer.set_bus_send(idx, "Master")
	if AudioServer.get_bus_index("Ambience") == -1:
		var idx := AudioServer.bus_count
		AudioServer.add_bus(idx)
		AudioServer.set_bus_name(idx, "Ambience")
		AudioServer.set_bus_send(idx, "Master")


# ---------------------------------------------------------------------------
# Procedural stream generators
# ---------------------------------------------------------------------------

func _make_pad_stream(fundamental: float, harmonics: Array[float], amp: float,
		duration: float = 8.0) -> AudioStreamWAV:
	var mix_rate := 22050
	var sample_count := int(mix_rate * duration)
	var data := PackedByteArray()
	data.resize(sample_count * 2)
	var inv_mix := 1.0 / float(mix_rate)
	for i in range(sample_count):
		var t := float(i) * inv_mix
		var sample := 0.0
		for h_idx in range(harmonics.size()):
			var freq: float = fundamental * harmonics[h_idx]
			var harmonic_amp: float = amp / float(h_idx + 1)
			sample += sin(TAU * freq * t) * harmonic_amp
		# gentle tremolo (0.3 Hz)
		sample *= 0.7 + 0.3 * sin(TAU * 0.3 * t)
		sample = clampf(sample, -1.0, 1.0)
		var val: int = int(sample * 32767.0)
		data[i * 2] = val & 0xFF
		data[i * 2 + 1] = (val >> 8) & 0xFF
	var stream := AudioStreamWAV.new()
	stream.data = data
	stream.format = AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate = mix_rate
	stream.stereo = false
	stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
	stream.loop_begin = 0
	stream.loop_end = sample_count
	return stream


func _make_dark_drone() -> AudioStreamWAV:
	return _make_pad_stream(65.0, [1.0, 1.5, 2.0, 3.0], 0.25, 12.0)


func _make_dawn_pad() -> AudioStreamWAV:
	return _make_pad_stream(220.0, [1.0, 1.25, 1.5, 2.0], 0.18, 10.0)


func _make_day_pad() -> AudioStreamWAV:
	return _make_pad_stream(261.0, [1.0, 1.33, 1.5, 2.0], 0.15, 8.0)


func _make_dusk_pad() -> AudioStreamWAV:
	return _make_pad_stream(196.0, [1.0, 1.19, 1.5, 2.5], 0.20, 10.0)


func _make_night_pad() -> AudioStreamWAV:
	return _make_pad_stream(55.0, [1.0, 1.5, 2.0, 4.0], 0.22, 14.0)


func _make_ending_pad() -> AudioStreamWAV:
	return _make_pad_stream(174.0, [1.0, 1.2, 1.5, 2.0], 0.18, 12.0)


func _make_server_hum() -> AudioStreamWAV:
	# Low-frequency hum with a subtle fan whir
	return _make_pad_stream(60.0, [1.0, 2.0, 3.0, 5.0], 0.15, 10.0)


func _make_hospital_ambience() -> AudioStreamWAV:
	# Sterile, slightly tense — mid-range with subtle high-frequency
	return _make_pad_stream(180.0, [1.0, 1.5, 2.5, 4.0], 0.10, 8.0)


func _make_bar_ambience() -> AudioStreamWAV:
	# Warm, low-end rumble with subtle chatter feel
	return _make_pad_stream(90.0, [1.0, 1.3, 2.0, 3.0], 0.14, 10.0)


func _get_music_stream(mood: String) -> AudioStreamWAV:
	# Cached: regenerating a 8-14 s pad costs hundreds of thousands of sin()
	# calls, and a cached instance lets the crossfade spot "same music".
	if _music_stream_cache.has(mood):
		return _music_stream_cache[mood]
	var stream: AudioStreamWAV = _build_music_stream(mood)
	_music_stream_cache[mood] = stream
	return stream


func _build_music_stream(mood: String) -> AudioStreamWAV:
	match mood:
		"dawn":
			return _make_dawn_pad()
		"day":
			return _make_day_pad()
		"dusk":
			return _make_dusk_pad()
		"night":
			return _make_night_pad()
		"ending":
			return _make_ending_pad()
		_:
			return _make_day_pad()


# ---------------------------------------------------------------------------
# Ambience streams
# ---------------------------------------------------------------------------

## Real looping ambience assets delivered by the "Chimera Audio Pass". They are
## preferred over the generated pads; the pads stay as a fallback so the game
## still has ambience if an asset is missing from a build.
const AMBIENT_LOOP_PATHS := {
	"ambience_dorm": "res://assets/audio/ambient_dorm_loop.wav",
	"ambience_outside": "res://assets/audio/ambient_outdoor_loop.wav",
	"ambience_server": "res://assets/audio/ambient_server_loop.wav",
}
## Older dorm bed, kept as a fallback for the dorm profile.
const AMBIENT_DORM_FALLBACK_PATH := "res://assets/audio/ambient_dorm.ogg"


func _get_ambience_stream(key: String) -> AudioStream:
	# Cached so the same profile always yields the SAME resource: that is how
	# the crossfade can tell "same loop, keep playing" from "new loop, fade".
	if _ambience_stream_cache.has(key):
		return _ambience_stream_cache[key]
	var stream := _build_ambience_stream(key)
	_ambience_stream_cache[key] = stream
	return stream


func _build_ambience_stream(key: String) -> AudioStream:
	var loop_path: String = str(AMBIENT_LOOP_PATHS.get(key, ""))
	if loop_path != "":
		var loop := _load_looping_stream(loop_path)
		if loop != null:
			return loop
	match key:
		"ambience_dorm":
			var ogg := _load_looping_stream(AMBIENT_DORM_FALLBACK_PATH)
			if ogg != null:
				return ogg
			return _make_pad_stream(80.0, [1.0, 1.5, 2.0], 0.12, 10.0)
		"ambience_room":
			return _make_pad_stream(120.0, [1.0, 2.0], 0.08, 6.0)
		"ambience_outside":
			return _make_pad_stream(100.0, [1.0, 1.5, 3.0], 0.10, 8.0)
		"ambience_server":
			return _make_server_hum()
		"ambience_quiet":
			return _make_pad_stream(200.0, [1.0, 1.5], 0.05, 12.0)
		"ambience_hospital":
			return _make_hospital_ambience()
		"ambience_bar":
			return _make_bar_ambience()
		_:
			return _make_pad_stream(100.0, [1.0, 2.0], 0.08, 6.0)


## Loads an audio asset and switches it into seamless loop mode.
## AudioStreamWAV only wraps when loop_end > 0, so the end frame is derived
## from the stream length (get_length() handles PCM, IMA ADPCM and QOA).
func _load_looping_stream(path: String) -> AudioStream:
	if path.is_empty() or not ResourceLoader.exists(path):
		return null
	var res: Resource = load(path)
	if res == null or not (res is AudioStream):
		return null
	var stream: AudioStream = res
	if stream is AudioStreamWAV:
		var wav := stream as AudioStreamWAV
		wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
		wav.loop_begin = 0
		var frames := int(round(wav.get_length() * float(wav.mix_rate)))
		wav.loop_end = maxi(frames, 1)
	elif stream is AudioStreamOggVorbis:
		(stream as AudioStreamOggVorbis).loop = true
	return stream


# ---------------------------------------------------------------------------
# Crossfade
# ---------------------------------------------------------------------------

func _crossfade_to(player: AudioStreamPlayer, stream: AudioStream) -> void:
	if player == null or stream == null:
		return
	# Same loop already playing: leave it running untouched. This is what keeps
	# an ambience bed from restarting audibly when the location changes.
	if player.stream == stream and player.playing:
		return

	var is_music: bool = player == _music_player
	var tween: Tween = _music_crossfade if is_music else _ambience_crossfade
	if tween != null and tween.is_valid():
		tween.kill()

	if is_music:
		_music_crossfading = true
		_music_crossfade = create_tween()
		tween = _music_crossfade
	else:
		_ambience_crossfading = true
		_ambience_crossfade = create_tween()
		tween = _ambience_crossfade

	# Fade down to near-silence, swap, then fade back up. Never fade UP to the
	# silence point, so a very low user volume is not turned into a jump.
	var fade_down_db: float = minf(-40.0, player.volume_db)
	tween.tween_property(player, "volume_db", fade_down_db, CROSSFADE_SECONDS * 0.4)
	tween.tween_callback(_swap_stream.bind(player, stream))
	# The ramp reads the LIVE user volume, so a slider change during the
	# crossfade still ends on the value the player picked.
	tween.tween_method(_ramp_volume.bind(player, fade_down_db), 0.0, 1.0, CROSSFADE_SECONDS * 0.6)
	tween.tween_callback(_finish_crossfade.bind(is_music))


func _swap_stream(player: AudioStreamPlayer, stream: AudioStream) -> void:
	player.stream = stream
	player.play()


func _ramp_volume(f: float, player: AudioStreamPlayer, from_db: float) -> void:
	player.volume_db = lerpf(from_db, _volume_for(player), f)


func _volume_for(player: AudioStreamPlayer) -> float:
	return _music_volume_db if player == _music_player else _ambience_volume_db


func _finish_crossfade(is_music: bool) -> void:
	if is_music:
		_music_crossfading = false
	else:
		_ambience_crossfading = false


# ---------------------------------------------------------------------------
# Signal handlers
# ---------------------------------------------------------------------------

func _on_time_changed(hour: float, _minute: int, _day: int) -> void:
	var mood: String = str(HOUR_MOOD.get(int(hour) % 24, "day"))
	if _game_flow != null and _game_flow.phase == _game_flow.Phase.ENDING:
		mood = "ending"
	var key: String = "music_%s" % mood
	if key != _current_music_key:
		_current_music_key = key
		_crossfade_to(_music_player, _get_music_stream(mood))


func _on_location_changed(dest_id: String) -> void:
	_update_ambience_for_location(dest_id)


## The ambience profile a location plays. Public so the UI and the tests can ask
## "what would this room sound like" without reaching into the map.
func get_ambience_key_for_location(loc_id: String) -> String:
	return str(LOCATION_AMBIENCE.get(loc_id, "ambience_room"))


func _update_ambience_for_location(loc_id: String) -> void:
	var key: String = get_ambience_key_for_location(loc_id)
	if key == _current_ambience_key:
		# Same ambience profile (dorm -> bedroom_1, campus -> courtyard, ...):
		# the loop keeps playing, it must not restart on every location change.
		return
	_current_ambience_key = key
	_crossfade_to(_ambience_player, _get_ambience_stream(key))


func _on_phase_changed(phase: int) -> void:
	if _game_flow == null:
		return
	if phase == _game_flow.Phase.ENDING:
		_current_music_key = "music_ending"
		_crossfade_to(_music_player, _get_music_stream("ending"))
	elif phase == _game_flow.Phase.CHOICE:
		_current_music_key = "music_dawn"
		_crossfade_to(_music_player, _get_music_stream("dawn"))


# ---------------------------------------------------------------------------
# Public API - volume
# ---------------------------------------------------------------------------

func set_music_volume(db: float) -> void:
	var value := clampf(db, MIN_DB, MAX_DB)
	var changed := not is_equal_approx(_music_volume_db, value)
	_music_volume_db = value
	_apply_music_volume()
	music_volume_changed.emit(value)
	if changed:
		_mark_settings_dirty()


func get_music_volume() -> float:
	return _music_volume_db


func set_ambience_volume(db: float) -> void:
	var value := clampf(db, MIN_DB, MAX_DB)
	var changed := not is_equal_approx(_ambience_volume_db, value)
	_ambience_volume_db = value
	_apply_ambience_volume()
	ambience_volume_changed.emit(value)
	if changed:
		_mark_settings_dirty()


func get_ambience_volume() -> float:
	return _ambience_volume_db


## SFX bus volume (dB). The settings screen has no SFX slider yet - this is the
## API it can call when that lands. The bus is used (not the per-player volume)
## so every SFX source, including the pool and future asset players, follows it.
func set_sfx_volume(db: float) -> void:
	var value := clampf(db, MIN_DB, MAX_DB)
	var changed := not is_equal_approx(_sfx_volume_db, value)
	_sfx_volume_db = value
	_apply_sfx_volume()
	sfx_volume_changed.emit(value)
	if changed:
		_mark_settings_dirty()


func get_sfx_volume() -> float:
	return _sfx_volume_db


# ---------------------------------------------------------------------------
# Public API - mute
# ---------------------------------------------------------------------------

func set_music_muted(muted: bool) -> void:
	_set_muted("music", muted)


func is_music_muted() -> bool:
	return bool(_muted.get("music", false))


func set_ambience_muted(muted: bool) -> void:
	_set_muted("ambience", muted)


func is_ambience_muted() -> bool:
	return bool(_muted.get("ambience", false))


func set_sfx_muted(muted: bool) -> void:
	_set_muted("sfx", muted)


func is_sfx_muted() -> bool:
	return bool(_muted.get("sfx", false))


func _set_muted(channel: String, muted: bool) -> void:
	if bool(_muted.get(channel, false)) == muted:
		return
	_muted[channel] = muted
	_apply_mutes()
	audio_mute_changed.emit(channel, muted)
	_mark_settings_dirty()


# ---------------------------------------------------------------------------
# Public API - persistence
# ---------------------------------------------------------------------------

## Current preferences (same shape as the file on disk).
func get_audio_settings() -> Dictionary:
	var data := _default_settings()
	data["music_db"] = _music_volume_db
	data["ambience_db"] = _ambience_volume_db
	data["sfx_db"] = _sfx_volume_db
	data["music_muted"] = is_music_muted()
	data["ambience_muted"] = is_ambience_muted()
	data["sfx_muted"] = is_sfx_muted()
	return data


## Applies a settings dictionary (same shape as get_audio_settings()).
func apply_audio_settings(data: Dictionary) -> void:
	if data.is_empty():
		return
	_music_volume_db = clampf(_to_float(data.get("music_db", _music_volume_db), _music_volume_db), MIN_DB, MAX_DB)
	_ambience_volume_db = clampf(_to_float(data.get("ambience_db", _ambience_volume_db), _ambience_volume_db), MIN_DB, MAX_DB)
	_sfx_volume_db = clampf(_to_float(data.get("sfx_db", _sfx_volume_db), _sfx_volume_db), MIN_DB, MAX_DB)
	_muted["music"] = _to_bool(data.get("music_muted", is_music_muted()), is_music_muted())
	_muted["ambience"] = _to_bool(data.get("ambience_muted", is_ambience_muted()), is_ambience_muted())
	_muted["sfx"] = _to_bool(data.get("sfx_muted", is_sfx_muted()), is_sfx_muted())
	_apply_music_volume()
	_apply_ambience_volume()
	_apply_sfx_volume()
	_apply_mutes()


## Writes the settings file right now (the debounce normally does it).
func flush_audio_settings() -> void:
	_save_delay = 0.0
	_save_frames = 0
	_write_settings()


# ---------------------------------------------------------------------------
# Internals - volume application
# ---------------------------------------------------------------------------

func _apply_music_volume() -> void:
	if _music_player == null or _music_crossfading:
		# A running crossfade ramps to the live value, so leave it alone.
		return
	_music_player.volume_db = _music_volume_db


func _apply_ambience_volume() -> void:
	if _ambience_player == null or _ambience_crossfading:
		return
	_ambience_player.volume_db = _ambience_volume_db


func _apply_sfx_volume() -> void:
	var idx := AudioServer.get_bus_index("SFX")
	if idx != -1:
		AudioServer.set_bus_volume_db(idx, _sfx_volume_db)


func _apply_mutes() -> void:
	_set_bus_mute("Music", is_music_muted())
	_set_bus_mute("Ambience", is_ambience_muted())
	_set_bus_mute("SFX", is_sfx_muted())


func _set_bus_mute(bus: String, muted: bool) -> void:
	var idx := AudioServer.get_bus_index(bus)
	if idx != -1:
		AudioServer.set_bus_mute(idx, muted)


# ---------------------------------------------------------------------------
# Internals - persistence
# ---------------------------------------------------------------------------

func _default_settings() -> Dictionary:
	return {
		"music_db": DEFAULT_MUSIC_DB,
		"ambience_db": DEFAULT_AMBIENCE_DB,
		"sfx_db": DEFAULT_SFX_DB,
		"music_muted": false,
		"ambience_muted": false,
		"sfx_muted": false,
	}


func _load_settings() -> void:
	apply_audio_settings(_read_settings())


func _read_settings() -> Dictionary:
	var data := _default_settings()
	if not FileAccess.file_exists(_settings_path):
		return data
	var file := FileAccess.open(_settings_path, FileAccess.READ)
	if file == null:
		return data
	var text := file.get_as_text()
	file.close()
	var parsed: Variant = JSON.parse_string(text)
	if not (parsed is Dictionary):
		return data
	for key in data.keys():
		if parsed.has(key):
			data[key] = parsed[key]
	return data


func _mark_settings_dirty() -> void:
	_save_delay = SAVE_DEBOUNCE_SECONDS
	_save_frames = 0


func _process(delta: float) -> void:
	if _save_delay <= 0.0:
		return
	_save_frames += 1
	if _save_frames < SAVE_SETTLE_FRAMES:
		return
	_save_delay -= delta
	if _save_delay <= 0.0:
		_save_delay = 0.0
		_write_settings()


## The debounced write never fires if the game is closed right after a slider
## move, so a pending write is flushed on the way out.
func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST or what == NOTIFICATION_EXIT_TREE:
		if _save_delay > 0.0:
			flush_audio_settings()


func _write_settings() -> void:
	var file := FileAccess.open(_settings_path, FileAccess.WRITE)
	if file == null:
		push_warning("MusicManager: could not write %s" % _settings_path)
		return
	file.store_string(JSON.stringify(get_audio_settings(), "\t"))
	file.close()


static func _to_float(value: Variant, fallback: float) -> float:
	if value is float or value is int:
		return float(value)
	return fallback


static func _to_bool(value: Variant, fallback: bool) -> bool:
	if value is bool:
		return value
	return fallback


# ---------------------------------------------------------------------------
# Public API - playback
# ---------------------------------------------------------------------------

func play_sfx(stream: AudioStream, volume_db: float = 0.0) -> void:
	for p in _sfx_players:
		if not p.playing:
			p.stream = stream
			p.volume_db = volume_db
			p.play()
			return
	_sfx_players[0].stream = stream
	_sfx_players[0].volume_db = volume_db
	_sfx_players[0].play()


func stop_all() -> void:
	if _music_player != null:
		_music_player.stop()
	if _ambience_player != null:
		_ambience_player.stop()
	for p in _sfx_players:
		p.stop()
	_current_music_key = ""
	_current_ambience_key = ""
