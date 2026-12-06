extends Node

const FURNITURE_DIR := "res://assets/2d/furniture_spritesheets/"
const OUTPUT_DIR := "res://scenes/dorm/"

var furniture_sprites := {
	"bed_single": "bedSingle_spritesheet.png",
	"bed_double": "bedDouble_spritesheet.png",
	"bed_bunk": "bedBunk_spritesheet.png",
	"chair_desk": "chairDesk_spritesheet.png",
	"chair_cushion": "chairCushion_spritesheet.png",
	"chair_rounded": "chairRounded_spritesheet.png",
	"bookcase_closed": "bookcaseClosed_spritesheet.png",
	"bookcase_open": "bookcaseOpen_spritesheet.png",
	"tv_cabinet": "cabinetTelevision_spritesheet.png",
	"box_closed": "cardboardBoxClosed_spritesheet.png",
	"box_open": "cardboardBoxOpen_spritesheet.png",
	"ceiling_fan": "ceilingFan_spritesheet.png"
}

func _ready():
	print("=== Dorm Room Generator ===")
	generate_common_room()
	generate_bedroom("alex_bedroom", "Alex's Room", Vector2(8, 6))
	generate_bedroom("jordan_bedroom", "Jordan's Room", Vector2(8, 6))
	generate_kitchen()
	print("=== Generation Complete ===")

func generate_common_room():
	var scene = PackedScene.new()
	var root = Node2D.new()
	root.name = "CommonRoom"
	
	var floor = create_floor(Vector2i(16, 8))
	root.add_child(floor)
	floor.owner = root
	
	var walls = create_walls(Vector2(16, 8))
	for wall in walls:
		root.add_child(wall)
		wall.owner = root
	
	var furniture = []
	
	var couch = create_furniture("couch", Vector2(100, 100), Vector2(2, 1), Color(0.5, 0.3, 0.2))
	furniture.append(couch)
	
	var coffee_table = create_furniture("coffee_table", Vector2(100, 160), Vector2(1.5, 0.8), Color(0.4, 0.35, 0.3))
	furniture.append(coffee_table)
	
	var tv = create_furniture("tv", Vector2(300, 100), Vector2(1.5, 1), Color(0.2, 0.2, 0.2))
	furniture.append(tv)
	
	var bookcase = create_furniture("bookcase", Vector2(400, 100), Vector2(1, 1.5), Color(0.45, 0.35, 0.25))
	furniture.append(bookcase)
	
	var lamp = create_furniture("lamp", Vector2(50, 100), Vector2(0.5, 1), Color(0.8, 0.7, 0.3))
	furniture.append(lamp)
	
	for item in furniture:
		root.add_child(item)
		item.owner = root
	
	var search_points = create_search_points([
		{"name": "Couch", "pos": Vector2(120, 120)},
		{"name": "Coffee Table", "pos": Vector2(120, 180)},
		{"name": "Bookcase", "pos": Vector2(420, 120)},
		{"name": "Under Cushions", "pos": Vector2(80, 120)}
	])
	
	for point in search_points:
		root.add_child(point)
		point.owner = root
	
	var spawn = Marker2D.new()
	spawn.name = "PlayerSpawn"
	spawn.position = Vector2(256, 192)
	root.add_child(spawn)
	spawn.owner = root
	
	scene.pack(root)
	
	var error = ResourceSaver.save(scene, OUTPUT_DIR + "common_room_new.tscn")
	if error == OK:
		print("Generated: common_room_new.tscn")
	else:
		print("ERROR: Failed to save common_room_new.tscn")

func generate_bedroom(room_id: String, room_name: String, size: Vector2i):
	var scene = PackedScene.new()
	var root = Node2D.new()
	root.name = room_name
	
	var floor = create_floor(size)
	root.add_child(floor)
	floor.owner = root
	
	var walls = create_walls(size)
	for wall in walls:
		root.add_child(wall)
		wall.owner = root
	
	var furniture = []
	
	var bed = create_furniture("bed", Vector2(40, 40), Vector2(1.5, 1), Color(0.6, 0.4, 0.3))
	furniture.append(bed)
	
	var desk = create_furniture("desk", Vector2(150, 40), Vector2(1.2, 0.8), Color(0.5, 0.4, 0.3))
	furniture.append(desk)
	
	var chair = create_furniture("chair", Vector2(170, 80), Vector2(0.6, 0.6), Color(0.4, 0.3, 0.2))
	furniture.append(chair)
	
	var bookcase = create_furniture("bookcase", Vector2(250, 40), Vector2(1, 1.5), Color(0.45, 0.35, 0.25))
	furniture.append(bookcase)
	
	var dresser = create_furniture("dresser", Vector2(350, 40), Vector2(1.2, 1), Color(0.5, 0.45, 0.4))
	furniture.append(dresser)
	
	for item in furniture:
		root.add_child(item)
		item.owner = root
	
	var search_points = create_search_points([
		{"name": "Bed", "pos": Vector2(60, 60)},
		{"name": "Desk", "pos": Vector2(170, 60)},
		{"name": "Bookcase", "pos": Vector2(270, 60)},
		{"name": "Dresser", "pos": Vector2(370, 60)},
		{"name": "Under Bed", "pos": Vector2(60, 100)}
	])
	
	for point in search_points:
		root.add_child(point)
		point.owner = root
	
	var spawn = Marker2D.new()
	spawn.name = "PlayerSpawn"
	spawn.position = Vector2(200, 150)
	root.add_child(spawn)
	spawn.owner = root
	
	scene.pack(root)
	
	var error = ResourceSaver.save(scene, OUTPUT_DIR + room_id + "_new.tscn")
	if error == OK:
		print("Generated: %s_new.tscn" % room_id)
	else:
		print("ERROR: Failed to save %s_new.tscn" % room_id)

func generate_kitchen():
	var scene = PackedScene.new()
	var root = Node2D.new()
	root.name = "Kitchen"
	
	var floor = create_floor(Vector2i(8, 6))
	root.add_child(floor)
	floor.owner = root
	
	var walls = create_walls(Vector2(8, 6))
	for wall in walls:
		root.add_child(wall)
		wall.owner = root
	
	var furniture = []
	
	var counter = create_furniture("counter", Vector2(40, 40), Vector2(2, 0.8), Color(0.6, 0.6, 0.6))
	furniture.append(counter)
	
	var stove = create_furniture("stove", Vector2(120, 40), Vector2(1, 1), Color(0.3, 0.3, 0.3))
	furniture.append(stove)
	
	var fridge = create_furniture("fridge", Vector2(200, 40), Vector2(1, 1.5), Color(0.8, 0.8, 0.8))
	furniture.append(fridge)
	
	var table = create_furniture("table", Vector2(40, 120), Vector2(1.5, 1), Color(0.5, 0.4, 0.3))
	furniture.append(table)
	
	var chairs = create_furniture("chairs", Vector2(60, 140), Vector2(0.5, 0.5), Color(0.4, 0.3, 0.2))
	furniture.append(chairs)
	
	for item in furniture:
		root.add_child(item)
		item.owner = root
	
	var search_points = create_search_points([
		{"name": "Counter", "pos": Vector2(60, 60)},
		{"name": "Fridge", "pos": Vector2(220, 60)},
		{"name": "Under Sink", "pos": Vector2(40, 80)},
		{"name": "Cabinet", "pos": Vector2(140, 60)}
	])
	
	for point in search_points:
		root.add_child(point)
		point.owner = root
	
	var spawn = Marker2D.new()
	spawn.name = "PlayerSpawn"
	spawn.position = Vector2(128, 120)
	root.add_child(spawn)
	spawn.owner = root
	
	scene.pack(root)
	
	var error = ResourceSaver.save(scene, OUTPUT_DIR + "kitchen_new.tscn")
	if error == OK:
		print("Generated: kitchen_new.tscn")
	else:
		print("ERROR: Failed to save kitchen_new.tscn")

func create_floor(size: Vector2i) -> TileMapLayer:
	var floor = TileMapLayer.new()
	floor.name = "Floor"
	floor.tile_set = preload("res://resources/tilesets/kenney_indoor.tres")
	
	for x in range(size.x):
		for y in range(size.y):
			floor.set_cell(Vector2i(x, y), 0, Vector2i(0, 0))
	
	return floor

func create_walls(room_size: Vector2) -> Array:
	var walls = []
	var wall_color = Color(0.4, 0.35, 0.3)
	
	var top = StaticBody2D.new()
	top.name = "TopWall"
	top.position = Vector2(room_size.x * 8, 10)
	var top_shape = CollisionShape2D.new()
	var top_rect = RectangleShape2D.new()
	top_rect.size = Vector2(room_size.x * 16, 20)
	top_shape.shape = top_rect
	top.add_child(top_shape)
	var top_visual = ColorRect.new()
	top_visual.offset_left = -room_size.x * 8
	top_visual.offset_top = -10
	top_visual.offset_right = room_size.x * 8
	top_visual.offset_bottom = 10
	top_visual.color = wall_color
	top.add_child(top_visual)
	walls.append(top)
	
	var bottom = StaticBody2D.new()
	bottom.name = "BottomWall"
	bottom.position = Vector2(room_size.x * 8, room_size.y * 16 - 10)
	var bottom_shape = CollisionShape2D.new()
	var bottom_rect = RectangleShape2D.new()
	bottom_rect.size = Vector2(room_size.x * 16, 20)
	bottom_shape.shape = bottom_rect
	bottom.add_child(bottom_shape)
	var bottom_visual = ColorRect.new()
	bottom_visual.offset_left = -room_size.x * 8
	bottom_visual.offset_top = -10
	bottom_visual.offset_right = room_size.x * 8
	bottom_visual.offset_bottom = 10
	bottom_visual.color = wall_color
	bottom.add_child(bottom_visual)
	walls.append(bottom)
	
	var left = StaticBody2D.new()
	left.name = "LeftWall"
	left.position = Vector2(10, room_size.y * 8)
	var left_shape = CollisionShape2D.new()
	var left_rect = RectangleShape2D.new()
	left_rect.size = Vector2(20, room_size.y * 16)
	left_shape.shape = left_rect
	left.add_child(left_shape)
	var left_visual = ColorRect.new()
	left_visual.offset_left = -10
	left_visual.offset_top = -room_size.y * 8
	left_visual.offset_right = 10
	left_visual.offset_bottom = room_size.y * 8
	left_visual.color = wall_color
	left.add_child(left_visual)
	walls.append(left)
	
	var right = StaticBody2D.new()
	right.name = "RightWall"
	right.position = Vector2(room_size.x * 16 - 10, room_size.y * 8)
	var right_shape = CollisionShape2D.new()
	var right_rect = RectangleShape2D.new()
	right_rect.size = Vector2(20, room_size.y * 16)
	right_shape.shape = right_rect
	right.add_child(right_shape)
	var right_visual = ColorRect.new()
	right_visual.offset_left = -10
	right_visual.offset_top = -room_size.y * 8
	right_visual.offset_right = 10
	right_visual.offset_bottom = room_size.y * 8
	right_visual.color = wall_color
	right.add_child(right_visual)
	walls.append(right)
	
	return walls

func create_furniture(furniture_name: String, position: Vector2, scale: Vector2, color: Color) -> StaticBody2D:
	var item = StaticBody2D.new()
	item.name = furniture_name.capitalize()
	item.position = position
	
	var sprite = ColorRect.new()
	sprite.name = "Visual"
	sprite.offset_left = -8 * scale.x
	sprite.offset_top = -8 * scale.y
	sprite.offset_right = 8 * scale.x
	sprite.offset_bottom = 8 * scale.y
	sprite.color = color
	item.add_child(sprite)
	
	var shape = CollisionShape2D.new()
	shape.name = "Shape"
	var rectangle = RectangleShape2D.new()
	rectangle.size = Vector2(16 * scale.x, 16 * scale.y)
	shape.shape = rectangle
	item.add_child(shape)
	
	return item

func create_search_points(points: Array) -> Array:
	var search_points = []
	
	for point_data in points:
		var point = Area2D.new()
		point.name = point_data["name"].replace(" ", "") + "Search"
		point.position = point_data["pos"]
		
		var collision = CollisionShape2D.new()
		var circle = CircleShape2D.new()
		circle.radius = 16.0
		collision.shape = circle
		point.add_child(collision)
		
		var label = Label.new()
		label.name = "Label"
		label.text = point_data["name"]
		label.position = Vector2(-20, -20)
		label.visible = false
		point.add_child(label)
		
		search_points.append(point)
	
	return search_points
