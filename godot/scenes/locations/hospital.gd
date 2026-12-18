extends Node2D

## Hospital — Riley's clinical rotation, medical records, pharmacy.

var npcs: Array = []
var detective: CharacterBody2D = null

const PROP_VISUALS := preload("res://scripts/ui/prop_visuals.gd")
const DETECTIVE_SCENE := preload("res://scenes/player/detective.tscn")

## The first search offset is walkable floor in every one of these rooms.
const SPAWN_POINT := Vector2(400, 300)

const SPOT_OFFSETS := [
	Vector2(400, 300),
	Vector2(300, 400),
	Vector2(500, 400),
	Vector2(400, 450),
]


func _ready() -> void:
	_spawn_search_points()
	PROP_VISUALS.decorate_generic(self, "hospital")
	_spawn_detective()


## Every location owns its own detective instance: main.gd fits the camera to
## loc.detective and binds the interaction prompt to its Interactor. This scene
## shipped without one, so the player could travel here but not move or search.
func _spawn_detective() -> void:
	detective = DETECTIVE_SCENE.instantiate() as CharacterBody2D
	add_child(detective)
	detective.global_position = SPAWN_POINT


func _spawn_search_points() -> void:
	var index := 0
	for pid in SearchData.point_ids():
		var data: Dictionary = SearchData.point(pid)
		if str(data.get("room", "")) != "hospital":
			continue
		var sp := SearchPoint.new()
		sp.point_id = pid
		sp.label = str(data.get("label", pid))
		sp.prompt_text = "Search"
		var shape := CollisionShape2D.new()
		var circle := CircleShape2D.new()
		circle.radius = 20.0
		shape.shape = circle
		sp.add_child(shape)
		sp.position = SPOT_OFFSETS[index % SPOT_OFFSETS.size()]
		index += 1
		add_child(sp)
