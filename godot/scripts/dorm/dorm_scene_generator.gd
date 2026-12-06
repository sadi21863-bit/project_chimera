extends SceneTree

const OUTPUT_DIR := "res://scenes/dorm/new/"

var room_configs := {
	"bedroom_1": {
		"type": DormRoomBuilder.RoomType.BEDROOM,
		"name": "Bedroom 1",
		"npcs": ["alex"],
		"description": "Alex's bedroom - messy with clothes everywhere"
	},
	"bedroom_2": {
		"type": DormRoomBuilder.RoomType.BEDROOM,
		"name": "Bedroom 2",
		"npcs": ["jordan"],
		"description": "Jordan's bedroom - organized with books"
	},
	"bedroom_3": {
		"type": DormRoomBuilder.RoomType.BEDROOM,
		"name": "Bedroom 3",
		"npcs": ["taylor"],
		"description": "Taylor's bedroom - music posters on walls"
	},
	"bedroom_4": {
		"type": DormRoomBuilder.RoomType.BEDROOM,
		"name": "Bedroom 4",
		"npcs": ["casey"],
		"description": "Casey's bedroom - art supplies everywhere"
	},
	"bedroom_5": {
		"type": DormRoomBuilder.RoomType.BEDROOM,
		"name": "Bedroom 5",
		"npcs": ["riley"],
		"description": "Riley's bedroom - sports equipment"
	},
	"bedroom_6": {
		"type": DormRoomBuilder.RoomType.BEDROOM,
		"name": "Bedroom 6",
		"npcs": ["morgan"],
		"description": "Morgan's bedroom - tech gadgets"
	},
	"common_room": {
		"type": DormRoomBuilder.RoomType.COMMON_ROOM,
		"name": "Common Room",
		"npcs": [],
		"description": "Shared living space with couches and TV"
	},
	"kitchen": {
		"type": DormRoomBuilder.RoomType.KITCHEN,
		"name": "Kitchen",
		"npcs": [],
		"description": "Small dorm kitchen with appliances"
	},
	"hallway": {
		"type": DormRoomBuilder.RoomType.HALLWAY,
		"name": "Hallway",
		"npcs": [],
		"description": "Main hallway connecting all rooms"
	}
}

func _init():
	print("=== Dorm Scene Generator ===")
	generate_all_rooms()
	print("=== Generation Complete ===")

func generate_all_rooms():
	for room_id in room_configs:
		var config = room_configs[room_id]
		print("Generating: %s" % config["name"])
		
		var scene = DormRoomBuilder.create_room_scene(config["type"], config["name"])
		var output_path = OUTPUT_DIR + room_id + ".tscn"
		
		var error = ResourceSaver.save(scene, output_path)
		if error == OK:
			print("  Saved: %s" % output_path)
		else:
			print("  ERROR saving %s: %d" % [output_path, error])

func _notification(what):
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		quit()
