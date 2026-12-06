extends Node2D

const DETECTIVE_SCENE := preload("res://scenes/player/detective.tscn")

@export var location_id := ""
@export var display_name := "Location"
@export var return_destination := "campus"

var detective: CharacterBody2D = null
var npcs: Array = []

func _ready() -> void:
	PropVisuals.decorate_generic(self, location_id)
	_spawn_search_points()
	_spawn_detective()

func _spawn_detective() -> void:
	detective = DETECTIVE_SCENE.instantiate() as CharacterBody2D
	add_child(detective)
	detective.global_position = Vector2(400, 300)

func _spawn_search_points() -> void:
	var index := 0
	for pid in SearchData.point_ids():
		var data: Dictionary = SearchData.point(pid)
		if str(data.get("room", "")) != location_id:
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
		sp.position = Vector2(220 + (index % 4) * 120, 200 + (index / 4) * 120)
		add_child(sp)
		index += 1
