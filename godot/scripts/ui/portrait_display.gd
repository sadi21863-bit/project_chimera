extends PanelContainer

## Portrait display for dialogue and interrogation scenes.
## Shows character portrait, name, dialogue text, and emotion indicators.

@onready var portrait: TextureRect = %Portrait
@onready var speaker_name: Label = %SpeakerName
@onready var dialogue_text: RichTextLabel = %DialogueText
@onready var emotion_indicator: Label = %EmotionIndicator

var _tween: Tween

## Type-on cadence - same reveal rate as the opening cinematic (~45 chars/s).
const TYPEWRITER_CHARS_PER_SECOND := 45.0

func show_dialogue(npc_id: String, text: String, emotion: String = "", speaker: String = "") -> void:
	# Set portrait
	var portrait_texture := PortraitGenerator.get_portrait(npc_id)
	if portrait_texture:
		portrait.texture = portrait_texture

	# Set speaker name
	speaker_name.text = speaker if not speaker.is_empty() else npc_id.capitalize()

	# Set dialogue text with typewriter effect
	dialogue_text.text = ""
	_typewriter_text(text)

	# Set emotion
	if not emotion.is_empty():
		emotion_indicator.text = _get_emotion_emoji(emotion)
	else:
		emotion_indicator.text = ""

	# Animate in
	visible = true
	modulate.a = 0.0
	var tween := create_tween()
	tween.tween_property(self, "modulate:a", 1.0, 0.2)

func show_portrait_only(npc_id: String) -> void:
	var portrait_texture := PortraitGenerator.get_portrait(npc_id)
	if portrait_texture:
		portrait.texture = portrait_texture
	speaker_name.text = npc_id.capitalize()
	dialogue_text.text = ""
	dialogue_text.visible_ratio = 1.0
	emotion_indicator.text = ""
	visible = true

func hide_portrait() -> void:
	var tween := create_tween()
	tween.tween_property(self, "modulate:a", 0.0, 0.2)
	tween.tween_callback(func(): visible = false)

## Type-on reveal. The full line is set once and then revealed through
## visible_ratio, which is cheaper than rebuilding the text every character.
func _typewriter_text(text: String) -> void:
	_stop_typewriter()
	dialogue_text.text = text
	dialogue_text.visible_ratio = 0.0
	if text.is_empty():
		dialogue_text.visible_ratio = 1.0
		return
	var duration: float = maxf(0.05, float(text.length()) / TYPEWRITER_CHARS_PER_SECOND)
	_tween = create_tween()
	_tween.tween_property(dialogue_text, "visible_ratio", 1.0, duration)

## Reveal the whole line at once (skip / instant-complete path).
func complete_typing() -> void:
	_stop_typewriter()
	dialogue_text.visible_ratio = 1.0

func _stop_typewriter() -> void:
	if _tween and _tween.is_valid():
		_tween.kill()
	_tween = null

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
	}
	return emotions.get(emotion, "")

func set_emotion(emotion: String) -> void:
	emotion_indicator.text = _get_emotion_emoji(emotion)
