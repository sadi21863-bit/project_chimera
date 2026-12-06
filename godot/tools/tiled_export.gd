extends SceneTree

## Tiled TMX parser — converts a .tmx to a summary for Godot to consume at runtime.
## Run: godot --headless --script res://tools/tiled_export.gd -- tmx_path output_json_path

var _map_width := 0
var _map_height := 0
var _tile_width := 0
var _tile_height := 0
var _tilesets: Array = []
var _layers: Array = []


func _init() -> void:
	var args := OS.get_cmdline_args()
	# Arguments after --script are: <script_path> <arg1> <arg2>
	# We need args[2] and args[3]
	if args.size() < 4:
		print("Usage: godot --headless --script res://tools/tiled_export.gd <tmx_path> <output.json>")
		quit(1)
		return

	var tmx_path: String = args[2]
	var output_path: String = args[3]

	print("Parsing %s ..." % tmx_path)

	var error := _parse_tmx(tmx_path)
	if error != OK:
		print("ERROR: Failed to parse TMX")
		quit(1)
		return

	var result := {
		"map_width": _map_width,
		"map_height": _map_height,
		"tile_width": _tile_width,
		"tile_height": _tile_height,
		"tilesets": _tilesets,
		"layers": _layers,
	}

	var file := FileAccess.open(output_path, FileAccess.WRITE)
	if file == null:
		print("ERROR: Cannot write to %s" % output_path)
		quit(1)
		return
	file.store_string(JSON.stringify(result, "\t"))
	file.close()
	print("OK: Wrote %s (%d layers)" % [output_path, _layers.size()])
	quit(0)


func _parse_tmx(path: String) -> int:
	var xml := XMLParser.new()
	var err := xml.open(path)
	if err != OK:
		return err

	while xml.read() == OK:
		if xml.get_node_type() != XMLParser.NODE_ELEMENT:
			continue
		match xml.get_node_name():
			"map":
				_map_width = _attr_int(xml, "width")
				_map_height = _attr_int(xml, "height")
				_tile_width = _attr_int(xml, "tilewidth", 32)
				_tile_height = _attr_int(xml, "tileheight", 32)
				print("  Map: %dx%d tiles, %dx%d px" % [_map_width, _map_height, _tile_width, _tile_height])
			"tileset":
				_parse_tileset(xml)
			"layer":
				_parse_layer(xml)
			"objectgroup":
				_parse_object_group(xml)
	return OK


func _parse_tileset(xml: XMLParser) -> void:
	var first_gid := _attr_int(xml, "firstgid", 1)
	var source := _attr_str(xml, "source")
	if source != "":
		_tilesets.append({"firstgid": first_gid, "source": source})
	else:
		var ts_name := _attr_str(xml, "name", "tileset")
		var tile_count := _attr_int(xml, "tilecount")
		_tilesets.append({"firstgid": first_gid, "name": ts_name, "tilecount": tile_count})


func _parse_layer(xml: XMLParser) -> void:
	var name := _attr_str(xml, "name", "layer")
	var w := _attr_int(xml, "width", _map_width)
	var h := _attr_int(xml, "height", _map_height)

	# Consume until </layer>
	var data_str := ""
	while xml.read() == OK:
		if xml.get_node_type() == XMLParser.NODE_ELEMENT and xml.get_node_name() == "data":
			while xml.read() == OK:
				if xml.get_node_type() == XMLParser.NODE_TEXT:
					data_str = xml.get_node_data().strip_edges()
					break
				elif xml.get_node_type() == XMLParser.NODE_ELEMENT_END and xml.get_node_name() == "data":
					break
			break
		elif xml.get_node_type() == XMLParser.NODE_ELEMENT_END and xml.get_node_name() == "layer":
			break

	var tiles: Array = []
	if data_str != "":
		for s in data_str.split(",", false):
			tiles.append(int(s))

	_layers.append({
		"type": "tile",
		"name": name,
		"width": w,
		"height": h,
		"tiles": tiles,
	})
	print("  Layer: %s (%d tiles)" % [name, tiles.size()])


func _parse_object_group(xml: XMLParser) -> void:
	var name := _attr_str(xml, "name", "objects")
	var objects: Array = []

	while xml.read() == OK:
		if xml.get_node_type() == XMLParser.NODE_ELEMENT and xml.get_node_name() == "object":
			objects.append({
				"id": _attr_int(xml, "id"),
				"name": _attr_str(xml, "name"),
				"type": _attr_str(xml, "type"),
				"x": _attr_float(xml, "x"),
				"y": _attr_float(xml, "y"),
				"width": _attr_float(xml, "width"),
				"height": _attr_float(xml, "height"),
			})
		elif xml.get_node_type() == XMLParser.NODE_ELEMENT_END and xml.get_node_name() == "objectgroup":
			break

	_layers.append({
		"type": "objects",
		"name": name,
		"objects": objects,
	})
	print("  Objects: %s (%d)" % [name, objects.size()])


func _attr_str(xml: XMLParser, attr_name: String, default: String = "") -> String:
	if not xml.has_attribute(attr_name):
		return default
	return xml.get_named_attribute_value(attr_name)


func _attr_int(xml: XMLParser, attr_name: String, default: int = 0) -> int:
	if not xml.has_attribute(attr_name):
		return default
	return int(xml.get_named_attribute_value(attr_name))


func _attr_float(xml: XMLParser, attr_name: String, default: float = 0.0) -> float:
	if not xml.has_attribute(attr_name):
		return default
	return float(xml.get_named_attribute_value(attr_name))
