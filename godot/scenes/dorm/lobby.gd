extends Node2D

## Crestwood Hall Lobby — single-room cutaway hub (J06, NLT-style interior).
##
## Entering Crestwood Hall from campus loads this one room (not the whole-floor
## cutaway). Front double glass doors return to campus; the interior ROOMS door
## leads to the corridor scene. Residents whose schedule currently targets the
## corridor/lobby hang out here (per-room presence), instead of roaming a shared
## whole-floor navmesh.

const DETECTIVE_SCENE := preload("res://scenes/player/detective.tscn")
const PRESENCE := preload("res://scripts/world/room_npc_presence.gd")
const WATCHER := preload("res://scripts/world/room_scene_watcher.gd")

@export var room_id := "lobby"
@export var display_name := "Crestwood Hall Lobby"

var detective: CharacterBody2D = null
var npcs: Array = []

var _presence: Node = null


func _ready() -> void:
	_spawn_detective()
	_attach_presence()
	_attach_watcher()


func _spawn_detective() -> void:
	detective = DETECTIVE_SCENE.instantiate() as CharacterBody2D
	add_child(detective)
	var spawn := Vector2(102, 118)
	var marker := get_node_or_null("PlayerSpawn") as Marker2D
	if marker != null:
		spawn = marker.position
	detective.global_position = spawn


func _attach_presence() -> void:
	# "hallway" is the schedule room used for residents hanging around the
	# corridor/entrance (Alex's RA rounds, Jordan rehearsing, etc.).
	_presence = PRESENCE.new()
	_presence.setup(self, ["hallway"], [
		Vector2(84.2, 90.5),    # in front of the reception desk
		Vector2(99.9, 102.9),   # on the runner
		Vector2(144.2, 105.7),  # by the noticeboard / bench
	])
	add_child(_presence)


func _attach_watcher() -> void:
	var watcher: Node = WATCHER.new()
	watcher.name = "RoomSceneWatcher"
	watcher.setup(self)
	add_child(watcher)
