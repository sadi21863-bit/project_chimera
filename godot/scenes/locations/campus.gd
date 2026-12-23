extends Node2D

## The outdoor campus hub — 3D-diorama presentation.
##
## The ground is a top-down orthographic Blender render of the low-poly campus
## (plate: res://assets/2d/outdoor/campus_ground.png, 1400x900 px = world px 1:1)
## showing the University, Library, Computing Annex, Police Station and
## Crestwood Hall under one continuous lawn/quad with the fountain, paths, trees
## and bench rendered into the plate. Interactive anchors stay at their exact
## plan coordinates: BuildingPortals on the three built doors, SearchPoints +
## SearchGlint sparkles on the searchable fountain and bench.
##
## Mirrors the "exposes detective + npcs" contract every location scene follows
## (see detective_room.gd's comment).

const DETECTIVE_SCENE := preload("res://scenes/player/detective.tscn")
const GLINT_HALO_TEXTURE := preload("res://assets/2d/outdoor/glint_halo.png")

const SPAWN_POSITION := Vector2(700, 750)

## SearchPoint anchors (world px) — match docs/world-map-plan.json exterior_search_points
## and the rendered fountain / bench in Props.
const SPOT_OFFSETS := {
	"campus_fountain": Vector2(700, 430),
	"campus_bench": Vector2(342, 320),
}
const PROP_NODES := {
	"campus_fountain": "Props/Prop_Fountain",
	"campus_bench": "Props/Prop_Bench",
}
const GLINT_OFFSETS := {
	"campus_fountain": Vector2(0, -4),
	"campus_bench": Vector2(0, -4),
}

var detective: CharacterBody2D = null
var npcs: Array = []


func _ready() -> void:
	_spawn_search_points()
	detective = DETECTIVE_SCENE.instantiate() as CharacterBody2D
	add_child(detective)
	detective.global_position = SPAWN_POSITION


func _spawn_search_points() -> void:
	for pid in SearchData.point_ids():
		var data: Dictionary = SearchData.point(pid)
		if str(data.get("room", "")) != "campus":
			continue
		var at: Vector2 = SPOT_OFFSETS.get(pid, Vector2.ZERO)
		var sp := SearchPoint.new()
		sp.name = "SearchPoint_%s" % pid
		sp.point_id = pid
		sp.label = str(data.get("label", pid))
		sp.prompt_text = "Search"
		sp.position = at
		sp.z_index = 4
		var shape := CollisionShape2D.new()
		var circle := CircleShape2D.new()
		circle.radius = 20.0
		shape.shape = circle
		sp.add_child(shape)
		var prop_path := str(PROP_NODES.get(pid, ""))
		if prop_path != "":
			var prop := get_node_or_null(prop_path) as Node2D
			if prop != null:
				prop.position = at
		_add_search_glint(sp, pid)
		add_child(sp)


func _add_search_glint(sp: SearchPoint, pid: String) -> void:
	var offset: Vector2 = GLINT_OFFSETS.get(pid, Vector2(0, -4))
	var halo := Sprite2D.new()
	halo.name = "GlintHalo"
	halo.texture = GLINT_HALO_TEXTURE
	halo.position = offset
	halo.z_index = 5
	halo.z_as_relative = false
	halo.scale = Vector2(0.74, 0.50) if pid == "campus_fountain" else Vector2(0.58, 0.42)
	sp.add_child(halo)
	var glint := SearchGlint.new()
	glint.name = "SearchGlint"
	glint.position = offset
	glint.z_index = 6
	glint.z_as_relative = false
	glint.scale = Vector2(1.1, 1.1)
	sp.add_child(glint)
