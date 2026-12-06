extends CanvasLayer

signal finished(suspect_id: String)

@onready var _panel: Panel = $Panel
@onready var _portrait: TextureRect = $Panel/Margin/Row/Portrait
@onready var _name: Label = $Panel/Margin/Row/Body/Name
@onready var _role: Label = $Panel/Margin/Row/Body/Role
@onready var _line: Label = $Panel/Margin/Row/Body/Line
@onready var _button: Button = $Panel/Margin/Row/Body/Continue

var _suspect_id := ""
var _portraits := {
	"alex": "Alex",
	"jordan": "Jordan",
	"sam": "Sam",
	"riley": "Riley",
	"morgan": "Morgan",
	"casey": "Casey",
	"dean": "Dean",
}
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
	"alex": "You’re looking into Daniel’s death? Then start with the timeline. Everyone remembers something different.",
	"jordan": "I’ve already answered questions. But if you found something new, show me.",
	"sam": "I can tell you what the logs say. I can’t tell you what people want them to say.",
	"riley": "Daniel didn’t look well that night. That doesn’t mean I knew what would happen.",
	"morgan": "I found him. I keep replaying that moment. Ask me what you need.",
	"casey": "People think watching means knowing. It doesn’t. It just means you notice too much.",
	"dean": "I’ve got keys, cameras, and a building full of blind spots. Pick one.",
}

func _ready() -> void:
	_button.pressed.connect(_on_continue)
	visible = false
	_panel.modulate.a = 0.0

func open(suspect_id: String) -> void:
	_suspect_id = suspect_id
	var display_name := str(CaseData.SUSPECTS.get(suspect_id, {}).get("name", suspect_id)).capitalize()
	_name.text = display_name
	_role.text = str(_roles.get(suspect_id, "Crestwood Hall Resident"))
	_line.text = str(_opening_lines.get(suspect_id, "What do you want to know?"))
	_portrait.texture = load("res://assets/ui/portraits/%s.svg" % suspect_id)
	visible = true
	_panel.modulate.a = 0.0
	var tween := create_tween()
	tween.set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tween.tween_property(_panel, "modulate:a", 1.0, 0.20)
	SFXHelper.interrogation_start()

func _on_continue() -> void:
	var tween := create_tween()
	tween.set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
	tween.tween_property(_panel, "modulate:a", 0.0, 0.12)
	tween.finished.connect(func():
		visible = false
		finished.emit(_suspect_id)
	)
