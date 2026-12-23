extends RefCounted
class_name PortraitGenerator

## Generates character portraits from sprite sheets.
## Extracts the center frame and creates enlarged portraits for dialogue/interrogation.

const PORTRAIT_SIZE := Vector2i(128, 128)
const SPRITE_FRAME_SIZE := Vector2i(32, 32)

static var _portrait_cache: Dictionary = {}

static func get_portrait(npc_id: String) -> Texture2D:
	if _portrait_cache.has(npc_id):
		return _portrait_cache[npc_id]

	# J20: prefer the rendered dialogue bust (384x384) from character_factory.
	var bust_path := "res://assets/2d/portraits/%s_bust_neutral.png" % npc_id
	if ResourceLoader.exists(bust_path):
		var bust := load(bust_path) as Texture2D
		if bust != null:
			_portrait_cache[npc_id] = bust
			return bust

	var sprite_path := "res://assets/characters/%s/sheet.png" % npc_id
	if not ResourceLoader.exists(sprite_path):
		return _generate_placeholder(npc_id)
	
	var sheet := load(sprite_path) as Texture2D
	if not sheet:
		return _generate_placeholder(npc_id)
	
	# Extract the idle_down frame (first frame, top-left)
	var image := sheet.get_image()
	if image.is_empty():
		return _generate_placeholder(npc_id)
	
	# Get the center frame (row 0, col 0 for idle_down)
	var frame_rect := Rect2i(0, 0, SPRITE_FRAME_SIZE.x, SPRITE_FRAME_SIZE.y)
	var frame_image := image.get_region(frame_rect)
	
	# Scale up to portrait size
	frame_image.resize(PORTRAIT_SIZE.x, PORTRAIT_SIZE.y, Image.INTERPOLATE_NEAREST)
	
	# Create texture
	var texture := ImageTexture.create_from_image(frame_image)
	_portrait_cache[npc_id] = texture
	return texture

static func _generate_placeholder(npc_id: String) -> Texture2D:
	# Generate a colored placeholder based on NPC ID
	var colors := {
		"alex": Color(0.31, 0.80, 0.77),
		"jordan": Color(1.0, 0.42, 0.42),
		"sam": Color(0.27, 0.67, 0.95),
		"riley": Color(0.65, 0.37, 0.93),
		"morgan": Color(0.15, 0.87, 0.51),
		"casey": Color(0.99, 0.59, 0.27),
		"dean": Color(0.5, 0.5, 0.5),
		"daniel": Color(0.4, 0.4, 0.4),
	}
	
	var color: Color = colors.get(npc_id, Color(0.6, 0.6, 0.6))
	
	# Create placeholder image
	var image := Image.create(PORTRAIT_SIZE.x, PORTRAIT_SIZE.y, false, Image.FORMAT_RGBA8)
	image.fill(color)
	
	# Add a simple silhouette
	var center_x := PORTRAIT_SIZE.x / 2
	var center_y := PORTRAIT_SIZE.y / 2
	
	# Head circle
	for x in range(center_x - 20, center_x + 20):
		for y in range(center_y - 30, center_y - 10):
			if x >= 0 and x < PORTRAIT_SIZE.x and y >= 0 and y < PORTRAIT_SIZE.y:
				var dist := Vector2(x - center_x, y - (center_y - 20)).length()
				if dist < 18:
					image.set_pixel(x, y, color.darkened(0.3))
	
	# Body
	for x in range(center_x - 25, center_x + 25):
		for y in range(center_y - 10, center_y + 40):
			if x >= 0 and x < PORTRAIT_SIZE.x and y >= 0 and y < PORTRAIT_SIZE.y:
				image.set_pixel(x, y, color.darkened(0.2))
	
	# Add initial letter
	var font := ThemeDB.fallback_font
	var texture := ImageTexture.create_from_image(image)
	_portrait_cache[npc_id] = texture
	return texture

static func clear_cache() -> void:
	_portrait_cache.clear()
