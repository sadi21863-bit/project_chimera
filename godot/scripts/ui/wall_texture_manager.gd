extends RefCounted
class_name WallTextureManager

## Manages wall textures for rooms.
## Applies textures to wall ColorRect nodes.

const WALL_ATLAS := "res://assets/furniture/living_kitchen/floorswalls_LRK.png"

const WALL_TEXTURES := {
	"cream": Rect2(0, 0, 64, 64),
	"blue": Rect2(64, 0, 64, 64),
	"white": Rect2(128, 0, 64, 64),
	"wood_light": Rect2(0, 64, 64, 64),
	"wood_medium": Rect2(64, 64, 64, 64),
	"wood_dark": Rect2(128, 64, 64, 64),
	"pink": Rect2(0, 128, 64, 64),
	"sage": Rect2(64, 128, 64, 64),
	"gray": Rect2(128, 128, 64, 64),
	"dark_gray": Rect2(192, 128, 64, 64),
}

const ROOM_WALL_STYLES := {
	"kitchen": "cream",
	"common_room": "wood_light",
	"hallway": "wood_medium",
	"bathroom": "white",
	"bedroom_1": "pink",     # Alex
	"bedroom_2": "sage",     # Jordan
	"bedroom_3": "blue",     # Sam
	"bedroom_4": "cream",    # Riley
	"bedroom_5": "wood_light", # Morgan
	"bedroom_6": "wood_medium", # Casey
	"daniel_room": "gray",
}

static var _texture_cache: Dictionary = {}

static func get_wall_texture(wall_style: String) -> Texture2D:
	if _texture_cache.has(wall_style):
		return _texture_cache[wall_style]
	
	if not WALL_TEXTURES.has(wall_style):
		return null
	
	var region: Rect2 = WALL_TEXTURES[wall_style]
	
	if not ResourceLoader.exists(WALL_ATLAS):
		return null
	
	var atlas := load(WALL_ATLAS) as Texture2D
	if not atlas:
		return null
	
	var atlas_image := atlas.get_image()
	if atlas_image.is_empty():
		return null
	
	var frame_image := atlas_image.get_region(Rect2i(
		int(region.position.x),
		int(region.position.y),
		int(region.size.x),
		int(region.size.y)
	))
	
	# Create tiled texture (repeat horizontally)
	var tiled_image := Image.create(256, 64, false, Image.FORMAT_RGBA8)
	for x in range(0, 256, 64):
		tiled_image.blit_rect(frame_image, Rect2i(0, 0, 64, 64), Vector2i(x, 0))
	
	var texture := ImageTexture.create_from_image(tiled_image)
	_texture_cache[wall_style] = texture
	return texture

static func get_room_wall_texture(room_id: String) -> Texture2D:
	var style: String = ROOM_WALL_STYLES.get(room_id, "white")
	return get_wall_texture(style)

static func apply_walls_to_room(walls_node: Node2D, room_id: String) -> void:
	var texture := get_room_wall_texture(room_id)
	if not texture:
		return
	
	for child in walls_node.get_children():
		if child is ColorRect:
			# Create a TextureRect to replace the ColorRect visual
			var tex_rect := TextureRect.new()
			tex_rect.texture = texture
			tex_rect.stretch_mode = TextureRect.STRETCH_TILE
			tex_rect.anchors_preset = child.anchors_preset
			tex_rect.offset_left = child.offset_left
			tex_rect.offset_top = child.offset_top
			tex_rect.offset_right = child.offset_right
			tex_rect.offset_bottom = child.offset_bottom
			tex_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
			tex_rect.name = child.name + "Texture"
			
			# Keep original color as tint
			tex_rect.modulate = child.color
			
			walls_node.add_child(tex_rect)
			tex_rect.owner = walls_node.owner

static func clear_cache() -> void:
	_texture_cache.clear()
