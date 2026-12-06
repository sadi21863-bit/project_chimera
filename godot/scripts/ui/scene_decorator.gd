extends Node2D
class_name SceneDecorator

## Automatically decorates scenes with furniture and props.
## Call decorate() to add furniture based on the room type.

@export var room_type: String = ""

const COMMON_ROOM_FURNITURE := [
	{"id": "sofa_brown", "pos": Vector2(100, 80), "scale": 1.5, "flip": false},
	{"id": "sofa_gray", "pos": Vector2(250, 80), "scale": 1.5, "flip": true},
	{"id": "armchair_beige", "pos": Vector2(180, 120), "scale": 1.2, "flip": false},
	{"id": "coffee_table_1", "pos": Vector2(175, 100), "scale": 1.0, "flip": false},
	{"id": "rug_1", "pos": Vector2(175, 100), "scale": 2.0, "flip": false},
	{"id": "lamp_1", "pos": Vector2(50, 60), "scale": 1.0, "flip": false},
	{"id": "lamp_1", "pos": Vector2(300, 60), "scale": 1.0, "flip": true},
]

const KITCHEN_FURNITURE := [
	{"id": "counter_sink", "pos": Vector2(50, 30), "scale": 1.0, "flip": false},
	{"id": "stove", "pos": Vector2(150, 30), "scale": 1.0, "flip": false},
	{"id": "fridge_white", "pos": Vector2(250, 30), "scale": 1.0, "flip": false},
	{"id": "cabinet_upper", "pos": Vector2(100, 10), "scale": 1.0, "flip": false},
	{"id": "cabinet_lower", "pos": Vector2(100, 50), "scale": 1.0, "flip": false},
]

const BEDROOM_FURNITURE := {
	"alex": [
		{"id": "sofa_brown", "pos": Vector2(50, 60), "scale": 0.8, "flip": false},
		{"id": "coffee_table_2", "pos": Vector2(80, 70), "scale": 0.8, "flip": false},
	],
	"jordan": [
		{"id": "armchair_blue", "pos": Vector2(60, 60), "scale": 1.0, "flip": false},
		{"id": "rug_2", "pos": Vector2(80, 80), "scale": 1.5, "flip": false},
	],
	"sam": [
		{"id": "coffee_table_1", "pos": Vector2(70, 60), "scale": 0.9, "flip": false},
	],
	"riley": [
		{"id": "armchair_beige", "pos": Vector2(50, 60), "scale": 0.9, "flip": false},
		{"id": "lamp_1", "pos": Vector2(100, 40), "scale": 0.8, "flip": false},
	],
	"morgan": [
		{"id": "coffee_table_2", "pos": Vector2(60, 70), "scale": 0.8, "flip": false},
	],
	"casey": [
		{"id": "sofa_gray", "pos": Vector2(50, 60), "scale": 0.8, "flip": false},
		{"id": "rug_1", "pos": Vector2(80, 80), "scale": 1.2, "flip": false},
	],
}

func decorate() -> void:
	# Clear existing furniture
	for child in get_children():
		if child is FurniturePlacer:
			child.queue_free()
	
	var furniture_list := _get_furniture_for_room()
	
	for item_data in furniture_list:
		var placer := FurniturePlacer.new()
		placer.furniture_id = item_data["id"]
		placer.furniture_scale = item_data.get("scale", 1.0)
		placer.flip_h = item_data.get("flip", false)
		placer.position = item_data["pos"]
		placer.name = "Furniture_%s" % item_data["id"]
		add_child(placer)

func _get_furniture_for_room() -> Array:
	match room_type:
		"common_room":
			return COMMON_ROOM_FURNITURE
		"kitchen":
			return KITCHEN_FURNITURE
		_:
			# Check if it's a bedroom
			if room_type.begins_with("bedroom_"):
				var npc_id := room_type.replace("bedroom_", "")
				return BEDROOM_FURNITURE.get(npc_id, [])
			return []
