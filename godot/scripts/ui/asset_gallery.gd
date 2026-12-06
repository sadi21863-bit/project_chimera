extends Node2D

const ASSETS := [
	"bed", "desk", "chair", "bookshelf", "locker", "lamp",
	"trash_bin", "evidence_board", "suitcase", "security_camera"
]

func _ready() -> void:
	for i in ASSETS.size():
		var s := Sprite2D.new()
		s.texture = load("res://assets/2d/dorm_props/%s.png" % ASSETS[i])
		s.position = Vector2(180 + (i % 5) * 250, 170 + (i / 5) * 280)
		s.scale = Vector2.ONE * 0.5
		s.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		add_child(s)
		var label := Label.new()
		label.text = ASSETS[i].replace("_", " ").capitalize()
		label.position = s.position + Vector2(-70, 105)
		add_child(label)
	var title := Label.new()
	title.text = "Project Chimera — Blender Asset Gallery"
	title.position = Vector2(40, 35)
	title.add_theme_font_size_override("font_size", 28)
	add_child(title)
