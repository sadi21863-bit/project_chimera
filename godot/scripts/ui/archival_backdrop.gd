extends Node2D
class_name ArchivalBackdrop

## Paints a pre-rendered Archival Cutaway floor plan behind a room and hides the
## legacy tilemap and wall ColorRects. Collision, navigation, doors, markers and
## NPCs are untouched, so the room keeps behaving exactly as before.
##
## plate_set picks the art pair: "dorm" is the whole-floor Crestwood Hall plan
## (the default, so that scene renders exactly as before), "room" is the
## approved-for-prototype single-room cutaway plate used by every other interior.
## The plate is cover-fitted onto the room's walled enclosure (the same rect
## main.gd uses to fit the camera), so smaller rooms crop the 1280x720 art
## instead of showing only its top-left corner.

@export_enum("dorm", "room") var plate_set := "dorm"
## Optional per-room plate key (see ROOM_PLATES). Wins over plate_set; rooms
## without an entry keep the shared prototype plate.
@export var plate_key := ""

const ROOM_PLATES := {
	"bedroom_1": {
		"day": "res://assets/2d/rooms/bedroom_1_day.png",
		"night": "res://assets/2d/rooms/bedroom_1_night.png",
		"flip_v": false,
		"cutaway": true,
	},
	"bedroom_2": {
		"day": "res://assets/2d/rooms/bedroom_2_day.png",
		"night": "res://assets/2d/rooms/bedroom_2_night.png",
		"flip_v": false,
		"cutaway": true,
	},
	"bedroom_3": {
		"day": "res://assets/2d/rooms/bedroom_3_day.png",
		"night": "res://assets/2d/rooms/bedroom_3_night.png",
		"flip_v": false,
		"cutaway": true,
	},
	"bedroom_4": {
		"day": "res://assets/2d/room_plates/bedroom_4_day.png",
		"night": "res://assets/2d/room_plates/bedroom_4_night.png",
		"flip_v": false,
	},
	"bedroom_5": {
		"day": "res://assets/2d/room_plates/bedroom_5_day.png",
		"night": "res://assets/2d/room_plates/bedroom_5_night.png",
		"flip_v": false,
	},
	"bedroom_6": {
		"day": "res://assets/2d/room_plates/bedroom_6_day.png",
		"night": "res://assets/2d/room_plates/bedroom_6_night.png",
		"flip_v": false,
	},
	"daniel_room": {
		"day": "res://assets/2d/room_plates/daniel_room_day.png",
		"night": "res://assets/2d/room_plates/daniel_room_night.png",
		"flip_v": false,
	},
	"lobby": {
		"day": "res://assets/2d/rooms/lobby_day.png",
		"night": "res://assets/2d/rooms/lobby_night.png",
		"flip_v": false,
		"cutaway": true,
	},
	"hallway": {
		"day": "res://assets/2d/rooms/hallway_day.png",
		"night": "res://assets/2d/rooms/hallway_night.png",
		"flip_v": false,
		"cutaway": true,
	},
	"landing": {
		"day": "res://assets/2d/rooms/landing_day.png",
		"night": "res://assets/2d/rooms/landing_night.png",
		"flip_v": false,
		"cutaway": true,
	},
	"crestwood_hall": {
		"day": "res://assets/2d/world/crestwood_hall_day.png",
		"night": "res://assets/2d/world/crestwood_hall_night.png",
		"flip_v": false,
	},
}

const PLATE_SETS := {
	"dorm": {
		"day": "res://assets/prototypes/archival_dorm_backdrop_day_inked.png",
		"night": "res://assets/prototypes/archival_dorm_backdrop_night_inked.png",
		"flip_v": true,
	},
	"room": {
		"day": "res://assets/prototypes/archival_cutaway_room_day_inked.png",
		"night": "res://assets/prototypes/archival_cutaway_room_night_inked.png",
		"flip_v": false,
	},
}

## Extra per-location cutaway plates (J22-J28) live in their own registry file so
## location interiors can be wired without touching the dorm ROOM_PLATES table.
const EXTRA_PLATES := preload("res://scripts/ui/room_plates_locations.gd")


## Merged lookup across ROOM_PLATES and the location-interior registry. Returns {}
## when the key is not a known baked plate.
static func room_plate(key: String) -> Dictionary:
	if key == "":
		return {}
	if ROOM_PLATES.has(key):
		return ROOM_PLATES[key]
	if EXTRA_PLATES.ROOM_PLATES.has(key):
		return EXTRA_PLATES.ROOM_PLATES[key]
	return {}


const DAY_START := 6.0
const DAY_END := 19.0

const LEGACY_VISUALS := [
	"Floor/TileBase",
	"Floor/RoomLabels",
	"Walls/NorthVisual",
	"Walls/SouthVisual",
	"Walls/WestVisual",
	"Walls/EastVisual",
	"CorridorWalls/WestVisual",
	"CorridorWalls/EastVisual",
	"InteriorWalls/UpperCommon_WestVisual",
	"InteriorWalls/UpperCommon_EastVisual",
]

var _day_sprite: Sprite2D
var _night_sprite: Sprite2D
var _night := false


func _ready() -> void:
	z_index = -100
	var plate := _plate()
	# Baked cutaway dioramas (J07+) float on charcoal. Fill the whole view
	# behind the plate with the exact charcoal the plate border fades to
	# (#1a1816, see tools/finish_room_plate.py) so the 720x600 plate never
	# shows a rectangular edge against the engine clear colour at any zoom.
	if bool(plate.get("cutaway", false)):
		var void_bg := ColorRect.new()
		void_bg.name = "CutawayVoid"
		void_bg.color = Color8(26, 24, 22)
		void_bg.position = Vector2(-2400, -2400)
		void_bg.size = Vector2(5000, 5000)
		void_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(void_bg)
	_day_sprite = _make_sprite(str(plate["day"]), bool(plate["flip_v"]))
	_night_sprite = _make_sprite(str(plate["night"]), bool(plate["flip_v"]))
	_hide_legacy_visuals()
	_fit_to_room()
	_night = is_night(_current_hour())
	set_night(_night)
	var scheduler := _scheduler()
	if scheduler != null and not scheduler.time_changed.is_connected(_on_time_changed):
		scheduler.time_changed.connect(_on_time_changed)


func _plate() -> Dictionary:
	if plate_key != "":
		var known := room_plate(plate_key)
		if not known.is_empty():
			return known
	var plate: Dictionary = PLATE_SETS.get(plate_set, {})
	if plate.is_empty():
		push_warning("ArchivalBackdrop unknown plate_set '%s'; using dorm plates" % plate_set)
		plate = PLATE_SETS["dorm"]
	return plate


func _make_sprite(path: String, flip_v: bool) -> Sprite2D:
	var sprite := Sprite2D.new()
	sprite.name = path.get_file().get_basename().to_pascal_case()
	sprite.centered = false
	sprite.flip_v = flip_v
	sprite.position = Vector2.ZERO
	if ResourceLoader.exists(path):
		sprite.texture = load(path)
	else:
		push_warning("ArchivalBackdrop missing texture: %s" % path)
	add_child(sprite)
	return sprite


func _fit_to_room() -> void:
	var rect := _room_rect()
	if rect.size.x < 1.0 or rect.size.y < 1.0:
		return
	# Fit each plate from its own texture size so a day/night pair with
	# different resolutions still cover-fits the room rect 1:1.
	for sprite in [_day_sprite, _night_sprite]:
		var sp: Sprite2D = sprite
		if sp == null or sp.texture == null:
			continue
		var size: Vector2 = sp.texture.get_size()
		if size.x < 1.0 or size.y < 1.0:
			continue
		var cover := maxf(rect.size.x / size.x, rect.size.y / size.y)
		var drawn := size * cover
		sp.position = rect.position + (rect.size - drawn) * 0.5
		sp.scale = Vector2(cover, cover)


func _room_rect() -> Rect2:
	var room := get_parent()
	if room == null:
		return Rect2()
	var walls := room.get_node_or_null("Walls")
	if walls == null:
		return Rect2()
	var rect := Rect2()
	var first := true
	for child in walls.get_children():
		if child is Control:
			var r := (child as Control).get_global_rect()
			rect = r if first else rect.merge(r)
			first = false
	return rect


func _hide_legacy_visuals() -> void:
	for path in LEGACY_VISUALS:
		var node := get_node_or_null(NodePath(".." + "/" + path))
		if node is CanvasItem:
			(node as CanvasItem).visible = false
	var room := get_parent()
	if room == null:
		return
	# Root-level "Floor" is the tilemap everywhere except Crestwood Hall, whose
	# Floor is a Node2D container handled by the path list above (its room labels
	# stay visible).
	var floor_node := room.get_node_or_null("Floor")
	if floor_node is TileMapLayer:
		(floor_node as TileMapLayer).visible = false
	# Flat ColorRect walls under any root-level StaticBody2D (Walls, CorridorWalls,
	# InteriorWalls). CollisionShape2D siblings are not CanvasItems and stay.
	for body in room.get_children():
		if body is StaticBody2D:
			for child in body.get_children():
				if child is ColorRect:
					(child as ColorRect).visible = false
	# The HUD top bar already names the current location; the in-world NameLabel
	# scales with camera zoom (22px to 88px) and collides with prompts/controls.
	var name_label := room.get_node_or_null("NameLabel")
	if name_label is CanvasItem:
		(name_label as CanvasItem).visible = false
	# Legacy flat-rect furniture (Furniture/<item>/Visual) and the authored Kenney
	# furniture sprites in location scenes. Props that PropVisuals adds later run
	# from the room script's _ready, which fires after this node's, so the styled
	# sprites are never touched by this pass.
	var furniture := room.get_node_or_null("Furniture")
	if furniture != null:
		for item in furniture.get_children():
			if item is Sprite2D:
				(item as Sprite2D).visible = false
			elif item is StaticBody2D:
				for child in item.get_children():
					if child is ColorRect:
						(child as ColorRect).visible = false


func _scheduler() -> Node:
	return get_node_or_null("/root/Scheduler")


func _current_hour() -> float:
	var scheduler := _scheduler()
	if scheduler == null:
		return 12.0
	return float(scheduler.get_hour())


func _on_time_changed(hour: float, _minute: int, _day: int) -> void:
	set_night(is_night(hour))


static func is_night(hour: float) -> bool:
	var wrapped := fmod(hour, 24.0)
	return wrapped < DAY_START or wrapped >= DAY_END


func set_night(night: bool) -> void:
	_night = night
	if _day_sprite:
		_day_sprite.visible = not night
	if _night_sprite:
		_night_sprite.visible = night


func is_night_visible() -> bool:
	return _night


func has_texture() -> bool:
	return _day_sprite != null and _day_sprite.texture != null


func covers_room() -> bool:
	if _day_sprite == null or _day_sprite.texture == null:
		return false
	var size := _day_sprite.texture.get_size()
	return size.x >= 1280.0 and size.y >= 720.0
