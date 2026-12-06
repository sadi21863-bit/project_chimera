class_name DormRoomBuilder
extends RefCounted

const TILE_SIZE := Vector2(16, 16)

enum RoomType {
	BEDROOM,
	COMMON_ROOM,
	KITCHEN,
	HALLWAY,
	BATHROOM
}

const ROOM_CONFIGS := {
	RoomType.BEDROOM: {
		"size": Vector2i(8, 6),
		"furniture": ["bed", "desk", "chair", "bookcase", "dresser"],
		"search_points": ["bed", "desk", "bookcase", "dresser", "under_bed"]
	},
	RoomType.COMMON_ROOM: {
		"size": Vector2i(12, 8),
		"furniture": ["couch", "coffee_table", "tv_stand", "bookcase", "lamp"],
		"search_points": ["couch", "coffee_table", "bookcase", "under_cushions"]
	},
	RoomType.KITCHEN: {
		"size": Vector2i(8, 6),
		"furniture": ["counter", "stove", "fridge", "table", "chairs"],
		"search_points": ["counter", "fridge", "under_sink", "cabinet"]
	},
	RoomType.HALLWAY: {
		"size": Vector2i(16, 4),
		"furniture": ["lockers", "bulletin_board", "plants"],
		"search_points": ["lockers", "bulletin_board", "under_mat"]
	},
	RoomType.BATHROOM: {
		"size": Vector2i(6, 5),
		"furniture": ["sink", "mirror", "toilet", "shower"],
		"search_points": ["under_sink", "cabinet", "medicine_cabinet"]
	}
}

static func create_room_scene(room_type: RoomType, room_name: String) -> PackedScene:
	var config = ROOM_CONFIGS[room_type]
	var room_size = config["size"]
	
	var scene = PackedScene.new()
	var root = Node2D.new()
	root.name = room_name
	
	var floor_layer = TileMapLayer.new()
	floor_layer.name = "Floor"
	floor_layer.tile_set = preload("res://resources/tilesets/kenney_indoor.tres")
	
	for x in range(room_size.x):
		for y in range(room_size.y):
			floor_layer.set_cell(Vector2i(x, y), 0, Vector2i(0, 0))
	
	root.add_child(floor_layer)
	floor_layer.owner = root
	
	var walls = create_walls(room_size)
	root.add_child(walls)
	walls.owner = root
	
	var furniture = place_furniture(config["furniture"], room_size)
	for item in furniture:
		root.add_child(item)
		item.owner = root
	
	var search_points = create_search_points(config["search_points"], room_size)
	for point in search_points:
		root.add_child(point)
		point.owner = root
	
	scene.pack(root)
	return scene

static func create_walls(room_size: Vector2i) -> Node2D:
	var walls = Node2D.new()
	walls.name = "Walls"
	
	var wall_color = Color(0.4, 0.35, 0.3)
	
	var top_wall = ColorRect.new()
	top_wall.name = "TopWall"
	top_wall.color = wall_color
	top_wall.position = Vector2(0, -20)
	top_wall.size = Vector2(room_size.x * TILE_SIZE.x, 20)
	walls.add_child(top_wall)
	
	var bottom_wall = ColorRect.new()
	bottom_wall.name = "BottomWall"
	bottom_wall.color = wall_color
	bottom_wall.position = Vector2(0, room_size.y * TILE_SIZE.y)
	bottom_wall.size = Vector2(room_size.x * TILE_SIZE.x, 20)
	walls.add_child(bottom_wall)
	
	var left_wall = ColorRect.new()
	left_wall.name = "LeftWall"
	left_wall.color = wall_color
	left_wall.position = Vector2(-20, 0)
	left_wall.size = Vector2(20, room_size.y * TILE_SIZE.y)
	walls.add_child(left_wall)
	
	var right_wall = ColorRect.new()
	right_wall.name = "RightWall"
	right_wall.color = wall_color
	right_wall.position = Vector2(room_size.x * TILE_SIZE.x, 0)
	right_wall.size = Vector2(20, room_size.y * TILE_SIZE.y)
	walls.add_child(right_wall)
	
	return walls

static func place_furniture(furniture_list: Array, room_size: Vector2i) -> Array:
	var items = []
	var x_offset = 1
	var y_offset = 1
	
	for furniture_name in furniture_list:
		var item = create_furniture_item(furniture_name, Vector2(x_offset * TILE_SIZE.x, y_offset * TILE_SIZE.y))
		items.append(item)
		
		x_offset += 2
		if x_offset >= room_size.x - 1:
			x_offset = 1
			y_offset += 2
	
	return items

static func create_furniture_item(item_name: String, position: Vector2) -> Node2D:
	var item = Node2D.new()
	item.name = item_name.capitalize()
	item.position = position
	
	var sprite = Sprite2D.new()
	sprite.name = "Sprite"
	
	match item_name:
		"bed":
			sprite.modulate = Color(0.6, 0.4, 0.3)
			sprite.scale = Vector2(1.5, 1)
		"desk":
			sprite.modulate = Color(0.5, 0.4, 0.3)
			sprite.scale = Vector2(1.2, 0.8)
		"chair":
			sprite.modulate = Color(0.4, 0.3, 0.2)
			sprite.scale = Vector2(0.6, 0.6)
		"bookcase":
			sprite.modulate = Color(0.45, 0.35, 0.25)
			sprite.scale = Vector2(1, 1.5)
		"couch":
			sprite.modulate = Color(0.5, 0.3, 0.2)
			sprite.scale = Vector2(2, 1)
		"coffee_table":
			sprite.modulate = Color(0.4, 0.35, 0.3)
			sprite.scale = Vector2(1, 0.6)
		"counter":
			sprite.modulate = Color(0.6, 0.6, 0.6)
			sprite.scale = Vector2(2, 0.8)
		"fridge":
			sprite.modulate = Color(0.8, 0.8, 0.8)
			sprite.scale = Vector2(1, 1.5)
		_:
			sprite.modulate = Color(0.5, 0.5, 0.5)
			sprite.scale = Vector2(1, 1)
	
	item.add_child(sprite)
	
	var collision = StaticBody2D.new()
	collision.name = "Collision"
	
	var shape = CollisionShape2D.new()
	var rectangle = RectangleShape2D.new()
	rectangle.size = Vector2(TILE_SIZE.x * sprite.scale.x, TILE_SIZE.y * sprite.scale.y)
	shape.shape = rectangle
	collision.add_child(shape)
	
	item.add_child(collision)
	
	return item

static func create_search_points(point_names: Array, room_size: Vector2i) -> Array:
	var points = []
	var x_offset = 2
	var y_offset = 2
	
	for point_name in point_names:
		var point = Area2D.new()
		point.name = point_name.capitalize().replace("_", " ")
		point.position = Vector2(x_offset * TILE_SIZE.x, y_offset * TILE_SIZE.y)
		
		var collision = CollisionShape2D.new()
		var circle = CircleShape2D.new()
		circle.radius = 16.0
		collision.shape = circle
		point.add_child(collision)
		
		var label = Label.new()
		label.name = "Label"
		label.text = point_name.capitalize().replace("_", " ")
		label.position = Vector2(-20, -20)
		label.visible = false
		point.add_child(label)
		
		points.append(point)
		
		x_offset += 3
		if x_offset >= room_size.x - 1:
			x_offset = 2
			y_offset += 3
	
	return points
