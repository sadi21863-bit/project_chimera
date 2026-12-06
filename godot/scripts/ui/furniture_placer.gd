extends Node2D
class_name FurniturePlacer

## Helper node for placing furniture in scenes.
## Use this to easily add and manage furniture placement.

@export var furniture_id: String = "":
	set(value):
		furniture_id = value
		_update_furniture()

@export var furniture_scale: float = 1.0:
	set(value):
		furniture_scale = value
		_update_furniture()

@export var flip_h: bool = false:
	set(value):
		flip_h = value
		_update_furniture()

@export var tint: Color = Color.WHITE:
	set(value):
		tint = value
		_update_furniture()

func _ready() -> void:
	_update_furniture()

func _update_furniture() -> void:
	if not is_inside_tree():
		return
	
	var sprite: Sprite2D = get_node_or_null("Sprite2D") as Sprite2D
	if sprite == null:
		sprite = Sprite2D.new()
		sprite.name = "Sprite2D"
		add_child(sprite)
		sprite.position = Vector2.ZERO
	
	if furniture_id.is_empty():
		sprite.texture = null
		return
	
	var texture := FurnitureExtractor.get_furniture(furniture_id, furniture_scale)
	if texture:
		sprite.texture = texture
		sprite.flip_h = flip_h
		sprite.modulate = tint
		sprite.position = Vector2.ZERO

func set_furniture(id: String, scale: float = 1.0, flip: bool = false) -> void:
	furniture_id = id
	furniture_scale = scale
	flip_h = flip
	_update_furniture()
