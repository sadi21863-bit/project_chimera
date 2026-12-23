extends CanvasLayer

## NLT-style opening dialogue stage (J20).
##
## Shows the rendered full-body cast member over the dimmed live room with a
## name/role header, typewriter line and Continue button; continuing opens the
## interrogation panel via main._on_dialogue_finished. Stage renders live in
## assets/2d/portraits/<id>_stage_<pose>.png (bust/SVG portraits are the fallback).

signal finished(suspect_id: String)

const STAGE_TALKING := "res://assets/2d/portraits/%s_stage_talking.png"
const STAGE_NEUTRAL := "res://assets/2d/portraits/%s_stage_neutral.png"
const SVG_FALLBACK := "res://assets/ui/portraits/%s.svg"

@onready var _dim: ColorRect = $Dim
@onready var _character: TextureRect = $Character
@onready var _panel: Panel = $Panel
@onready var _name: Label = $Panel/Margin/Body/Header/Name
@onready var _role: Label = $Panel/Margin/Body/Header/Role
@onready var _line: Label = $Panel/Margin/Body/Line
@onready var _continue: Button = $Panel/Margin/Body/Footer/Continue

var _suspect_id := ""
var _char_home := Vector2(86.0, 14.0)
var _tween: Tween = null
var _bob: Tween = null
var _typer: Tween = null

var _roles := {
	"alex": "Resident Advisor",
	"jordan": "Theatre Student",
	"sam": "Computer Science Student",
	"riley": "Pre-Med Student",
	"morgan": "Resident & Friend",
	"casey": "Art Student",
	"dean": "Campus Security",
}
var _opening_lines := {
	"alex": "You're looking into Daniel's death? Then start with the timeline. Everyone remembers something different.",
	"jordan": "I've already answered questions. But if you found something new, show me.",
	"sam": "I can tell you what the logs say. I can't tell you what people want them to say.",
	"riley": "Daniel didn't look well that night. That doesn't mean I knew what would happen.",
	"morgan": "I found him. I keep replaying that moment. Ask me what you need.",
	"casey": "People think watching means knowing. It doesn't. It just means you notice too much.",
	"dean": "I've got keys, cameras, and a building full of blind spots. Pick one.",
}


func _ready() -> void:
	_char_home = _character.position
	_continue.pressed.connect(_on_continue)
	visible = false
	_panel.modulate.a = 0.0
	_character.modulate.a = 0.0


func open(suspect_id: String) -> void:
	_suspect_id = suspect_id
	_kill_tweens()
	var display_name := str(CaseData.SUSPECTS.get(suspect_id, {}).get("name", suspect_id)).capitalize()
	_name.text = display_name
	_role.text = str(_roles.get(suspect_id, "Crestwood Hall Resident"))
	_line.text = str(_opening_lines.get(suspect_id, "What do you want to know?"))
	_line.visible_ratio = 0.0
	_character.texture = _stage_texture(suspect_id)
	if _character.texture == null:
		# Fallback for cast ids without stage renders (e.g. test stubs).
		var svg_path := SVG_FALLBACK % suspect_id
		if ResourceLoader.exists(svg_path):
			_character.texture = load(svg_path)
	visible = true
	_panel.modulate.a = 0.0
	_character.modulate.a = 0.0
	_character.position = _char_home + Vector2(-18.0, 0.0)
	_tween = create_tween().set_parallel(true)
	_tween.set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_tween.tween_property(_panel, "modulate:a", 1.0, 0.20)
	_tween.tween_property(_character, "modulate:a", 1.0, 0.24)
	_tween.tween_property(_character, "position", _char_home, 0.24)
	# gentle speaking motion + typewriter line
	_bob = create_tween().set_loops()
	_bob.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_bob.tween_property(_character, "position:y", _char_home.y - 3.0, 0.9).from(_char_home.y)
	_bob.tween_property(_character, "position:y", _char_home.y, 0.9)
	_typer = create_tween()
	_typer.tween_property(_line, "visible_ratio", 1.0, clampf(_line.text.length() / 55.0, 0.35, 1.4))
	SFXHelper.interrogation_start()


func _stage_texture(suspect_id: String) -> Texture2D:
	for path in [STAGE_TALKING % suspect_id, STAGE_NEUTRAL % suspect_id]:
		if ResourceLoader.exists(path):
			var tex := load(path)
			if tex is Texture2D:
				return tex
	return null


func _kill_tweens() -> void:
	for tw in [_tween, _bob, _typer]:
		if tw != null and tw.is_valid():
			tw.kill()
	_tween = null
	_bob = null
	_typer = null


func _on_continue() -> void:
	_kill_tweens()
	_line.visible_ratio = 1.0
	_character.position = _char_home
	_tween = create_tween().set_parallel(true)
	_tween.set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
	_tween.tween_property(_panel, "modulate:a", 0.0, 0.12)
	_tween.tween_property(_character, "modulate:a", 0.0, 0.12)
	_tween.finished.connect(func():
		visible = false
		finished.emit(_suspect_id)
	)
