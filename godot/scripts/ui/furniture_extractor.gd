extends RefCounted
class_name FurnitureExtractor

## Extracts individual furniture items from spritesheets.
## Provides ready-to-use textures for placement in scenes.

const FURNITURE_ATLASES := {
	"livingroom": "res://assets/furniture/living_kitchen/livingroom_LRK.png",
	"kitchen": "res://assets/furniture/living_kitchen/kitchen_LRK.png",
	"bedroom": "res://assets/furniture/bedroom/decorations_BR.png",
	"bathroom": "res://assets/furniture/bathroom/fixtures_BA.png",
}

# Extracted furniture regions (x, y, width, height) in pixels
const FURNITURE_REGIONS := {
	# Living Room
	"sofa_brown": {"atlas": "livingroom", "rect": Rect2(0, 0, 64, 40)},
	"sofa_gray": {"atlas": "livingroom", "rect": Rect2(64, 0, 64, 40)},
	"armchair_beige": {"atlas": "livingroom", "rect": Rect2(128, 0, 48, 40)},
	"armchair_blue": {"atlas": "livingroom", "rect": Rect2(176, 0, 48, 40)},
	"fireplace_1": {"atlas": "livingroom", "rect": Rect2(224, 0, 48, 56)},
	"fireplace_2": {"atlas": "livingroom", "rect": Rect2(272, 0, 48, 56)},
	"coffee_table_1": {"atlas": "livingroom", "rect": Rect2(0, 80, 48, 24)},
	"coffee_table_2": {"atlas": "livingroom", "rect": Rect2(48, 80, 48, 24)},
	"dining_table": {"atlas": "livingroom", "rect": Rect2(96, 80, 64, 32)},
	"chair_1": {"atlas": "livingroom", "rect": Rect2(160, 80, 24, 24)},
	"chair_2": {"atlas": "livingroom", "rect": Rect2(184, 80, 24, 24)},
	"rug_1": {"atlas": "livingroom", "rect": Rect2(0, 128, 64, 40)},
	"rug_2": {"atlas": "livingroom", "rect": Rect2(64, 128, 64, 40)},
	"lamp_1": {"atlas": "livingroom", "rect": Rect2(224, 80, 16, 32)},
	"curtain": {"atlas": "livingroom", "rect": Rect2(128, 128, 32, 48)},
	
	# Kitchen
	"counter_sink": {"atlas": "kitchen", "rect": Rect2(0, 0, 80, 32)},
	"stove": {"atlas": "kitchen", "rect": Rect2(80, 16, 32, 32)},
	"fridge_white": {"atlas": "kitchen", "rect": Rect2(208, 0, 32, 48)},
	"fridge_stainless": {"atlas": "kitchen", "rect": Rect2(208, 48, 32, 48)},
	"cabinet_upper": {"atlas": "kitchen", "rect": Rect2(112, 0, 64, 24)},
	"cabinet_lower": {"atlas": "kitchen", "rect": Rect2(112, 24, 64, 24)},
}

static var _texture_cache: Dictionary = {}

static func get_furniture(furniture_id: String, scale: float = 1.0) -> Texture2D:
	var cache_key := "%s_%.1f" % [furniture_id, scale]
	if _texture_cache.has(cache_key):
		return _texture_cache[cache_key]
	
	if not FURNITURE_REGIONS.has(furniture_id):
		return null
	
	var data: Dictionary = FURNITURE_REGIONS[furniture_id]
	var atlas_path: String = FURNITURE_ATLASES[data["atlas"]]
	var region: Rect2 = data["rect"]
	
	if not ResourceLoader.exists(atlas_path):
		return null
	
	var atlas := load(atlas_path) as Texture2D
	if not atlas:
		return null
	
	var atlas_image := atlas.get_image()
	if atlas_image.is_empty():
		return null
	
	# Extract region
	var frame_image := atlas_image.get_region(Rect2i(
		int(region.position.x),
		int(region.position.y),
		int(region.size.x),
		int(region.size.y)
	))
	
	# Scale if needed
	if not is_equal_approx(scale, 1.0):
		var new_size := Vector2i(
			int(frame_image.get_width() * scale),
			int(frame_image.get_height() * scale)
		)
		frame_image.resize(new_size.x, new_size.y, Image.INTERPOLATE_NEAREST)
	
	var texture := ImageTexture.create_from_image(frame_image)
	_texture_cache[cache_key] = texture
	return texture

static func get_furniture_by_category(category: String) -> Array[String]:
	var items: Array[String] = []
	for id in FURNITURE_REGIONS:
		if id.begins_with(category):
			items.append(id)
	return items

static func clear_cache() -> void:
	_texture_cache.clear()
