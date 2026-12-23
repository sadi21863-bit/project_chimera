extends "res://scripts/player/interactable.gd"
class_name SearchPoint

## An examinable object with detailed actions. Examining (E) opens the SearchPanel for its point.

signal search_requested(point_id: String)

@export var point_id := ""
@export var label := "something"


func _ready() -> void:
	maybe_add_cutaway_glint()


## In baked cutaway rooms the searchable props are painted into the plate, so
## lay an NLT-style sparkle over each hotspot. Legacy rooms keep their visible
## sprite props and get no marker.
func maybe_add_cutaway_glint() -> void:
	if get_node_or_null("SearchGlint") != null:
		return
	var node: Node = get_parent()
	while node != null:
		var backdrop := node.get_node_or_null("Backdrop")
		if backdrop != null:
			var key := str(backdrop.get("plate_key"))
			var plates = ArchivalBackdrop.ROOM_PLATES
			if key != "" and plates.has(key) and bool(plates[key].get("cutaway", false)):
				var glint := SearchGlint.new()
				glint.name = "SearchGlint"
				glint.position = Vector2(0.0, -5.0)
				glint.z_index = 6
				add_child(glint)
			return
		node = node.get_parent()


func get_prompt() -> String:
	return "Search %s" % label


func interact() -> void:
	search_requested.emit(point_id)
