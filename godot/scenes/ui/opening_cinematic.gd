extends CanvasLayer

## Opening cinematic: The Last Night at Crestwood
## Shows the party, key character moments, and Daniel's death (implied).
## Now with character portraits, visual effects, atmospheric transitions, a
## type-on reveal for the dialogue, and sound on the death beats.

signal cinematic_finished()
signal skip_requested()

@onready var _body: Label = $Panel/VBox/Body
@onready var _speaker: Label = $Panel/VBox/Speaker
@onready var _skip_button: Button = $Panel/VBox/SkipButton
@onready var _dim: ColorRect = $Dim
@onready var _portrait_frame: TextureRect = $PortraitFrame
@onready var _emotion_label: Label = $PortraitFrame/EmotionLabel
@onready var _atmosphere_overlay: ColorRect = $AtmosphereOverlay

var _current_step := 0
var _timer: Timer = null
var _typing := false
var _full_text := ""
var _last_typed_text := ""

# Three independent tweens: the atmosphere wash, the death-beat impact
# (shake / flash) and the type-on reveal must not cancel each other. They used
# to share one slot, so the atmosphere wipe killed the shake before it played.
var _atmosphere_tween: Tween = null
var _fx_tween: Tween = null
var _type_tween: Tween = null

## Type-on cadence. A readable reveal sits around 40-60 characters/second.
const TYPEWRITER_CHARS_PER_SECOND := 45.0
const TYPEWRITER_CHAR_DELAY := 1.0 / TYPEWRITER_CHARS_PER_SECOND
## How long a finished line stays up before the step advances. Keeps the
## reveal from being cut off mid-sentence.
const TYPEWRITER_TAIL_SECONDS := 0.35

## The procedural SFX catalogue (scripts/audio/sfx_helper.gd, scripts/audio/sfx_data.gd)
## has eight categories - clue_found, interrogation_start, pressure_increase,
## suspicion, travel, search, accuse, ending - and NO "thud" or "scream".
##   thud   -> low sine body-thump through SFXHelper.play_raw(), the documented
##             raw call shape. 70 Hz over 0.5 s is a whole number of cycles, so
##             the tone starts and ends at zero amplitude (no click at either end).
##   scream -> the closest existing category: ACCUSE (harsh descending saw stab
##             with a real envelope), which is already the game's dramatic beat.
const THUD_FREQ_HZ := 70.0
const THUD_AMP := 0.85
const THUD_DURATION := 0.5
const THUD_VOLUME_DB := -3.0

const PARTY_SCRIPT := [
	{"type": "narration", "text": "Three days ago...", "atmosphere": "dim"},
	{"type": "narration", "text": "Crestwood Hall was alive with music and laughter.", "atmosphere": "warm"},
	{"type": "narration", "text": "The end-of-semester party was in full swing.", "atmosphere": "party"},
	{"type": "dialog", "speaker": "Alex", "text": "Everyone having a good time? Remember, noise complaints after midnight.", "emotion": "stern"},
	{"type": "dialog", "speaker": "Jordan", "text": "Relax, Alex. It's a party, not a crime scene.", "emotion": "happy"},
	{"type": "narration", "text": "Jordan laughed, but there was tension behind the smile.", "atmosphere": "tense"},
	{"type": "dialog", "speaker": "Daniel", "text": "Great party, Jordan. You really outdid yourself.", "emotion": "happy"},
	{"type": "dialog", "speaker": "Jordan", "text": "Thanks, Daniel. That means a lot coming from you.", "emotion": "grateful"},
	{"type": "narration", "text": "Sam lingered near the hallway, checking his phone.", "atmosphere": "neutral"},
	{"type": "dialog", "speaker": "Sam", "text": "I need to check something. Be right back.", "emotion": "nervous"},
	{"type": "narration", "text": "Riley sat quietly in the corner, watching everyone.", "atmosphere": "calm"},
	{"type": "dialog", "speaker": "Riley", "text": "Daniel, you look exhausted. Are you sleeping okay?", "emotion": "worried"},
	{"type": "dialog", "speaker": "Daniel", "text": "Just... a lot on my mind. Don't worry about it.", "emotion": "tired"},
	{"type": "narration", "text": "Morgan passed through, early as always.", "atmosphere": "neutral"},
	{"type": "dialog", "speaker": "Morgan", "text": "I'm heading out. Early run tomorrow. Night, everyone.", "emotion": "neutral"},
	{"type": "narration", "text": "Casey watched from the shadows, sketching something.", "atmosphere": "mysterious"},
	{"type": "dialog", "speaker": "Casey", "text": "Everyone looks so alive tonight.", "emotion": "thoughtful"},
	{"type": "narration", "text": "As the night wore on, the party thinned.", "atmosphere": "dim"},
	{"type": "narration", "text": "Daniel was last seen heading toward his room...", "atmosphere": "dark"},
	{"type": "narration", "text": "Alone.", "atmosphere": "dark"},
	{"type": "sfx", "sound": "thud"},
	{"type": "narration", "text": "Then, silence.", "atmosphere": "dark"},
	{"type": "sfx", "sound": "scream"},
	{"type": "narration", "text": "Morgan's scream cut through the quiet.", "atmosphere": "red"},
	{"type": "narration", "text": "They found him at the bottom of the stairs.", "atmosphere": "red"},
	{"type": "narration", "text": "The police called it an accident.", "atmosphere": "dim"},
	{"type": "narration", "text": "The dorm began to move on.", "atmosphere": "dim"},
	{"type": "narration", "text": "But the Crestwood family wanted answers.", "atmosphere": "neutral"},
	{"type": "narration", "text": "And so, they brought in you.", "atmosphere": "focus"},
	{"type": "narration", "text": "A detective with more questions than answers.", "atmosphere": "focus"},
]

const ATMOSPHERE_COLORS := {
	"dim": Color(0, 0, 0, 0.7),
	"warm": Color(0.2, 0.1, 0, 0.3),
	"party": Color(0.1, 0.05, 0, 0.2),
	"tense": Color(0.1, 0, 0, 0.4),
	"neutral": Color(0, 0, 0, 0.5),
	"calm": Color(0, 0, 0.1, 0.3),
	"mysterious": Color(0.05, 0, 0.1, 0.5),
	"dark": Color(0, 0, 0, 0.85),
	"red": Color(0.3, 0, 0, 0.7),
	"focus": Color(0, 0, 0, 0.6),
}


func _ready() -> void:
	_skip_button.pressed.connect(_on_skip)
	_timer = Timer.new()
	_timer.one_shot = true
	add_child(_timer)
	visible = false

	# Initialize portrait frame
	if _portrait_frame:
		_portrait_frame.visible = false
	if _emotion_label:
		_emotion_label.text = ""
	if _atmosphere_overlay:
		_atmosphere_overlay.color = Color(0, 0, 0, 0)


func start_cinematic() -> void:
	visible = true
	_current_step = 0
	_stop_typewriter()
	_full_text = ""
	_play_step()


func _play_step() -> void:
	if _current_step >= PARTY_SCRIPT.size():
		_finish()
		return

	var step: Dictionary = PARTY_SCRIPT[_current_step]

	# Apply atmosphere
	if step.has("atmosphere"):
		_apply_atmosphere(str(step["atmosphere"]))

	match step.get("type", ""):
		"narration":
			_show_narration(str(step["text"]))
		"dialog":
			_show_dialog(str(step["speaker"]), str(step["text"]), str(step.get("emotion", "")))
		"sfx":
			_play_sfx(str(step["sound"]))
			_current_step += 1
			_play_step()
			return

	_current_step += 1


func _show_narration(text: String) -> void:
	# Hide portrait during narration
	if _portrait_frame:
		_portrait_frame.visible = false
	if _emotion_label:
		_emotion_label.text = ""

	_speaker.text = ""
	_body.visible = true

	# Typewriter effect
	_typewriter_text(text)

	if not _timer.timeout.is_connected(_on_step_done):
		_timer.timeout.connect(_on_step_done, CONNECT_ONE_SHOT)
	_timer.start(_step_seconds(2.5, text))


func _show_dialog(speaker: String, text: String, emotion: String = "") -> void:
	# Show portrait
	if _portrait_frame:
		_portrait_frame.visible = true
		var portrait_texture := PortraitGenerator.get_portrait(speaker.to_lower())
		if portrait_texture:
			_portrait_frame.texture = portrait_texture

	# Set emotion
	if _emotion_label:
		_emotion_label.text = _get_emotion_emoji(emotion)

	_speaker.text = speaker
	_body.visible = true

	# Typewriter effect
	_typewriter_text(text)

	if not _timer.timeout.is_connected(_on_step_done):
		_timer.timeout.connect(_on_step_done, CONNECT_ONE_SHOT)
	_timer.start(_step_seconds(3.5, text))


func _play_sfx(sound_name: String) -> void:
	match sound_name:
		"thud":
			_apply_atmosphere("dark")
			_play_thud_sfx()
			# Screen shake effect
			_kill_tween(_fx_tween)
			_fx_tween = create_tween()
			for i in range(5):
				_fx_tween.tween_property(self, "offset:x", randf_range(-5, 5), 0.05)
				_fx_tween.tween_property(self, "offset:x", 0, 0.05)
			_show_narration("...")
		"scream":
			_apply_atmosphere("red")
			_play_scream_sfx()
			# Flash effect
			_kill_tween(_fx_tween)
			_fx_tween = create_tween()
			_fx_tween.tween_property(_dim, "color:a", 1.0, 0.1)
			_fx_tween.tween_property(_dim, "color:a", 0.7, 0.1)
			_fx_tween.tween_property(_dim, "color:a", 1.0, 0.1)
			_show_narration("")


## Low body-thump for the fall down the stairs. The catalogue has no impact
## category, so this uses the helper's raw tone generator.
func _play_thud_sfx() -> void:
	var helper := _get_sfx_helper()
	if helper == null:
		return
	helper.play_raw(THUD_FREQ_HZ, THUD_AMP, THUD_DURATION, "sine", THUD_VOLUME_DB)


## The catalogue has no scream category; ACCUSE is the closest existing sound
## (harsh descending saw stab with an envelope) and already reads as the
## game's dramatic beat.
func _play_scream_sfx() -> void:
	var helper := _get_sfx_helper()
	if helper == null:
		return
	helper.accuse()


func _get_sfx_helper() -> Node:
	return get_node_or_null("/root/SFXHelper")


func _apply_atmosphere(atmosphere: String) -> void:
	if not _atmosphere_overlay:
		return

	var target_color: Color = ATMOSPHERE_COLORS.get(atmosphere, Color(0, 0, 0, 0.5))

	_kill_tween(_atmosphere_tween)
	_atmosphere_tween = create_tween()
	_atmosphere_tween.tween_property(_atmosphere_overlay, "color", target_color, 0.5)


## How long a step stays on screen: the authored beat, but never shorter than
## the time the line needs to type out (plus a short tail), so a long line is
## never cut off mid-reveal.
func _step_seconds(base: float, text: String) -> float:
	if text.is_empty():
		return base
	var typing_seconds := float(text.length()) / TYPEWRITER_CHARS_PER_SECOND
	return maxf(base, typing_seconds + TYPEWRITER_TAIL_SECONDS)


## Type-on reveal: the line is written out progressively at a fixed cadence.
func _typewriter_text(text: String) -> void:
	_stop_typewriter()
	_full_text = text
	_typing = text.length() > 0
	_body.text = ""
	_last_typed_text = ""
	if not _typing:
		return
	_type_tween = create_tween()
	var duration := TYPEWRITER_CHAR_DELAY * float(text.length())
	_type_tween.tween_method(_apply_typing_progress.bind(text), 0.0, float(text.length()), duration)


func _apply_typing_progress(value: float, text: String) -> void:
	# Something else wrote to the label (the visual-QA capture freezes the
	# cinematic by setting _body.text directly) - stand down and leave the
	# external text alone.
	if _body.text != _last_typed_text:
		_stop_typewriter()
		_typing = false
		return
	var count := clampi(int(round(value)), 0, text.length())
	_body.text = text.substr(0, count)
	_last_typed_text = _body.text
	if count >= text.length():
		_typing = false


## Reveal the current line at once. Used by the skip path so the cinematic
## never leaves a half-typed line behind.
func complete_typing() -> void:
	_stop_typewriter()
	_body.text = _full_text
	_last_typed_text = _body.text
	_typing = false


func _stop_typewriter() -> void:
	_kill_tween(_type_tween)
	_type_tween = null


func _kill_tween(tween: Tween) -> void:
	if tween != null and tween.is_valid():
		tween.kill()


func _get_emotion_emoji(emotion: String) -> String:
	var emotions := {
		"neutral": "😐",
		"happy": "😊",
		"sad": "😢",
		"angry": "😠",
		"surprised": "😲",
		"suspicious": "🤨",
		"nervous": "😰",
		"confident": "😎",
		"tired": "😴",
		"excited": "🤩",
		"worried": "😟",
		"disgusted": "🤢",
		"scared": "😱",
		"stern": "😤",
		"grateful": "🥰",
		"thoughtful": "🤔",
	}
	return emotions.get(emotion, "")


func _on_step_done() -> void:
	_play_step()


func _finish() -> void:
	_stop_typewriter()
	_kill_tween(_atmosphere_tween)
	_kill_tween(_fx_tween)
	_fx_tween = create_tween()
	_fx_tween.tween_property(_dim, "color:a", 1.0, 0.5)
	_fx_tween.tween_callback(func():
		visible = false
		_dim.color.a = 0.0
		cinematic_finished.emit()
	)


func _on_skip() -> void:
	_timer.stop()
	complete_typing()
	_kill_tween(_atmosphere_tween)
	_kill_tween(_fx_tween)
	visible = false
	_dim.color.a = 0.0
	skip_requested.emit()
	cinematic_finished.emit()
