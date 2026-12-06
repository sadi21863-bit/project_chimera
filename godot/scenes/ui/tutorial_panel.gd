extends CanvasLayer

## Tutorial hint overlay: shows one hint at a time with a title, body text, and dismiss button.
## Fades in/out smoothly.

@onready var _panel: PanelContainer = $Panel
@onready var _title: Label = $Panel/VBox/Title
@onready var _body: RichTextLabel = $Panel/VBox/Body
@onready var _dismiss: Button = $Panel/VBox/DismissButton
@onready var _dim: ColorRect = $Dim

var _tween: Tween = null


func _ready() -> void:
	_dismiss.pressed.connect(_on_dismiss)
	_panel.visible = false
	_dim.visible = false
	var tut := get_node_or_null("/root/Tutorial")
	if tut != null:
		tut.hint_shown.connect(_on_hint_shown)


func _on_hint_shown(hint_id: String) -> void:
	var tut := get_node_or_null("/root/Tutorial")
	if tut == null:
		return
	var hint: Dictionary = tut.get_hint(hint_id)
	if hint.is_empty():
		return
	_title.text = str(hint.get("title", ""))
	_body.text = str(hint.get("text", ""))
	_panel.visible = true
	_dim.visible = true
	# Fade in
	if _tween != null:
		_tween.kill()
	_tween = create_tween()
	_panel.modulate.a = 0.0
	_dim.modulate.a = 0.0
	_tween.parallel().tween_property(_panel, "modulate:a", 1.0, 0.3)
	_tween.parallel().tween_property(_dim, "modulate:a", 0.5, 0.3)


func _on_dismiss() -> void:
	if _tween != null:
		_tween.kill()
	_tween = create_tween()
	_tween.parallel().tween_property(_panel, "modulate:a", 0.0, 0.2)
	_tween.parallel().tween_property(_dim, "modulate:a", 0.0, 0.2)
	_tween.tween_callback(func():
		_panel.visible = false
		_dim.visible = false
	)
