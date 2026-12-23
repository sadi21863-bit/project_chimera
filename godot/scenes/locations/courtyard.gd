extends Node2D

## Walled Courtyard — 3D-diorama presentation.
##
## The ground is a top-down orthographic Blender render of the walled garden
## (plate: res://assets/2d/outdoor/courtyard_ground.png, 1200x900 local px =
## world px 1:1) with its perimeter walls, west gate opening, rose parterre,
## paths, trees, planter and the searchable bench rendered into the plate.
## The searchable bench keeps its SearchPoint + SearchGlint at local (346, 288)
## (world 1746, 288) on the rendered bench.

const GLINT_HALO_TEXTURE := preload("res://assets/2d/outdoor/glint_halo.png")

const SPOT_OFFSETS := {
	"courtyard_bench": Vector2(346, 288),
}
const PROP_NODES := {
	"courtyard_bench": "Props/Prop_Bench",
}
const GLINT_OFFSETS := {
	"courtyard_bench": Vector2(0, -4),
}

var npcs: Array = []
var detective: CharacterBody2D = null


func _ready() -> void:
	_spawn_search_points()


func _spawn_search_points() -> void:
	for pid in SearchData.point_ids():
		var data: Dictionary = SearchData.point(pid)
		if str(data.get("room", "")) != "courtyard":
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
	halo.scale = Vector2(0.58, 0.42)
	sp.add_child(halo)
	var glint := SearchGlint.new()
	glint.name = "SearchGlint"
	glint.position = offset
	glint.z_index = 6
	glint.z_as_relative = false
	glint.scale = Vector2(1.1, 1.1)
	sp.add_child(glint)
