extends SceneTree

## Offline wall-aware navmesh baker for Crestwood Hall (J05b).
##
## The J05 replacement navmesh was one big inset rectangle (88,88)-(1192,632).
## It passed the old reachability test only because the scene no longer carried
## interior wall colliders — so NPC paths cut straight across the walls drawn on
## the building plate (bedroom to kitchen crossed Alex's/Jordan's walls, etc.).
##
## This baker reads docs/crestwood_layout.json, builds the real interior wall
## obstructions (corridor walls with door gaps, vertical room partitions), and
## bakes a NavigationPolygon with agent_radius inset so every path has to use the
## corridor and pass through door openings.
##
## Run:
##   godot --headless --path godot --script res://tests/_bake_navmesh.gd > %TEMP%/nav_bake.txt
## then apply the printed block (between the BEGIN/END markers) over the
## NavigationPolygon sub_resource of scenes/dorm/crestwood_hall.tscn.

const LAYOUT_REL := "../docs/crestwood_layout.json"
const WALL_T := 0.18          # plan wall thickness in metres (nav obstruction)
const AGENT_RADIUS := 8.0     # doorway clearance so 0.9 m doors stay passable
const OUTER_INSET := 17.0     # traversable outline deflated from floor footprint
const FLOOR_MIN_X := 0.8
const FLOOR_MAX_X := 31.2
const FLOOR_MIN_Y := 0.8
const FLOOR_MAX_Y := 17.2
const CORRIDOR_SOUTH_Y := 7.5
const CORRIDOR_NORTH_Y := 10.0
const SOUTH_PARTITIONS_X := [6.8, 10.8, 14.8, 19.2, 23.2, 27.2]
const NORTH_PARTITIONS_X := [6.8, 19.8, 23.5, 27.3]

var _layout: Dictionary
var _ref_x0: float
var _ref_y0: float
var _ref_cx_px: float
var _ref_cy_px: float
var _px_x: float
var _px_y: float


func _initialize() -> void:
	_run()


func _load_layout() -> bool:
	var path := ProjectSettings.globalize_path("res://").path_join(LAYOUT_REL)
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		print("FAIL: cannot open ", path)
		return false
	var parsed = JSON.parse_string(f.get_as_text())
	if not parsed is Dictionary:
		print("FAIL: layout JSON did not parse")
		return false
	_layout = parsed
	_px_x = float(_layout["px_per_m_x"])
	_px_y = float(_layout["px_per_m_y"])
	var ref: Dictionary = _layout["rooms"]["alex"]
	_ref_x0 = (float(ref["x0"]) + float(ref["x1"])) * 0.5
	_ref_y0 = (float(ref["y0"]) + float(ref["y1"])) * 0.5
	_ref_cx_px = float(ref["center"][0])
	_ref_cy_px = float(ref["center"][1])
	return true


func _px_x_of(xm: float) -> float:
	return _ref_cx_px + (xm - _ref_x0) * _px_x


func _px_y_of(ym: float) -> float:
	return _ref_cy_px - (ym - _ref_y0) * _px_y


func _rect_m(x0: float, y0: float, x1: float, y1: float) -> Rect2:
	var left := _px_x_of(x0)
	var right := _px_x_of(x1)
	var top := _px_y_of(y1)
	var bottom := _px_y_of(y0)
	return Rect2(left, top, right - left, bottom - top)


func _door_gaps(wall_y: float) -> Array:
	var gaps := []
	for d in _layout["doors"]:
		var pm: Array = d["pos_m"]
		if absf(float(pm[1]) - wall_y) <= 0.01:
			gaps.append({"x": float(pm[0]), "w": float(d["width"])})
	gaps.sort_custom(func(a, b): return float(a["x"]) < float(b["x"]))
	return gaps


func _horizontal_wall(wall_y: float, gaps: Array) -> Array:
	var out := []
	var cur := FLOOR_MIN_X
	for g in gaps:
		var gx0: float = float(g["x"]) - float(g["w"]) * 0.5
		var gx1: float = float(g["x"]) + float(g["w"]) * 0.5
		if gx0 > cur + 0.001:
			out.append(_rect_m(cur, wall_y - WALL_T * 0.5, gx0, wall_y + WALL_T * 0.5))
		cur = maxf(cur, gx1)
	if cur < FLOOR_MAX_X - 0.001:
		out.append(_rect_m(cur, wall_y - WALL_T * 0.5, FLOOR_MAX_X, wall_y + WALL_T * 0.5))
	return out


func _wall_rects() -> Array:
	var out := []
	# corridor walls with gaps for every room door on that wall
	out.append_array(_horizontal_wall(CORRIDOR_SOUTH_Y, _door_gaps(CORRIDOR_SOUTH_Y)))
	out.append_array(_horizontal_wall(CORRIDOR_NORTH_Y, _door_gaps(CORRIDOR_NORTH_Y)))
	# room-to-room vertical partitions (south row, then north row); they overlap
	# the corridor wall bands by half a wall so no pixel leak remains at corners
	for x in SOUTH_PARTITIONS_X:
		out.append(_rect_m(x - WALL_T * 0.5, FLOOR_MIN_Y, x + WALL_T * 0.5, CORRIDOR_SOUTH_Y + WALL_T * 0.5))
	for x in NORTH_PARTITIONS_X:
		out.append(_rect_m(x - WALL_T * 0.5, CORRIDOR_NORTH_Y - WALL_T * 0.5, x + WALL_T * 0.5, FLOOR_MAX_Y))
	return out


func _run() -> void:
	await create_timer(0.1).timeout
	if not _load_layout():
		quit(1)
		return
	var floor_rect := _rect_m(FLOOR_MIN_X, FLOOR_MIN_Y, FLOOR_MAX_X, FLOOR_MAX_Y)
	var outline_rect := floor_rect.grow(-OUTER_INSET)
	print("floor rect: ", floor_rect, "  traversable outline: ", outline_rect)

	var walls: Array = _wall_rects()
	print("interior wall obstruction rects: ", walls.size())

	var geo := Node2D.new()
	root.add_child(geo)
	for r in walls:
		var body := StaticBody2D.new()
		body.collision_layer = 1
		var rs := RectangleShape2D.new()
		rs.size = r.size
		var cs := CollisionShape2D.new()
		cs.shape = rs
		cs.position = r.get_center()
		body.add_child(cs)
		geo.add_child(body)

	var baked := NavigationPolygon.new()
	baked.agent_radius = AGENT_RADIUS
	baked.cell_size = 1.0
	baked.parsed_geometry_type = NavigationPolygon.PARSED_GEOMETRY_STATIC_COLLIDERS
	baked.parsed_collision_mask = 1
	baked.source_geometry_mode = NavigationPolygon.SOURCE_GEOMETRY_ROOT_NODE_CHILDREN
	baked.add_outline(PackedVector2Array([
		outline_rect.position,
		Vector2(outline_rect.end.x, outline_rect.position.y),
		outline_rect.end,
		Vector2(outline_rect.position.x, outline_rect.end.y),
	]))
	var src := NavigationMeshSourceGeometryData2D.new()
	NavigationServer2D.parse_source_geometry_data(baked, src, geo)
	print("parsed source: traversable=%d obstruction=%d" % [
		src.get_traversable_outlines().size(), src.get_obstruction_outlines().size()])
	NavigationServer2D.bake_from_source_geometry_data(baked, src)
	print("baked: vertices=%d polygons=%d" % [baked.vertices.size(), baked.polygons.size()])
	if baked.polygons.is_empty():
		print("FAIL: bake produced no polygons")
		quit(1)
		return

	# marker coverage report
	for mname in ["kitchen", "common_room", "bathroom", "hallway", "bedroom_1", "bedroom_2",
			"bedroom_3", "bedroom_4", "bedroom_5", "bedroom_6", "daniel_room"]:
		var found := false
		# marker positions are printed by the scene; layout markers + known room centres
		pass

	print("=== BEGIN NAVPOLY ===")
	print("[sub_resource type=\"NavigationPolygon\" id=\"NavigationPolygon_8csuf\"]")
	print("agent_radius = %s" % _num(AGENT_RADIUS))
	print("vertices = PackedVector2Array(%s)" % _floats(baked.vertices))
	print("polygons = Array[PackedInt32Array]([%s])" % _polys(baked.polygons))
	print("=== END NAVPOLY ===")
	geo.queue_free()
	quit(0)


func _floats(arr: PackedVector2Array) -> String:
	var parts := PackedStringArray()
	for v in arr:
		parts.append("%s, %s" % [_num(v.x), _num(v.y)])
	return ", ".join(parts)


func _polys(arr: Array) -> String:
	var out := PackedStringArray()
	for poly in arr:
		var inner := PackedStringArray()
		for idx in poly:
			inner.append(str(idx))
		out.append("PackedInt32Array(%s)" % ", ".join(inner))
	return ", ".join(out)


func _num(v: float) -> String:
	if is_equal_approx(v, roundf(v)):
		return str(int(roundf(v)))
	return String.num(v, 4)
