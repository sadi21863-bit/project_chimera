extends SceneTree

## Offline navmesh baker for CrestwoodHall.
##
## The shipped NavigationPolygon is authored flush against the wall faces (zero agent
## radius). A 20 px-radius CharacterBody2D following such a path runs its centre onto
## the wall and wedges on the wall's corner, which is the navigation wedge defect.
##
## This bakes a replacement polygon from the scene's own StaticBody2D colliders with
## NavigationPolygon.agent_radius set, so the resulting navmesh is inset from every
## wall by at least the body radius. Output is printed in .tscn syntax.
##
## Run:
##   godot --headless --path godot --script res://tests/_bake_navmesh.gd

const SCENE_PATH := "res://scenes/dorm/crestwood_hall.tscn"
## Body radius is 20 (see npc.tscn CircleShape2D). 28 leaves 8 px of slack so a path
## that hugs the navmesh boundary still clears the wall instead of grazing it.
const AGENT_RADIUS := 28.0
const COLLISION_MASK := 1  # physics layer 1 = "world", the walls


func _initialize() -> void:
	_run()


func _run() -> void:
	await create_timer(0.2).timeout

	var scene: Node2D = load(SCENE_PATH).instantiate()
	root.add_child(scene)
	await create_timer(0.3).timeout

	var region := scene.get_node_or_null("NavigationRegion2D") as NavigationRegion2D
	if region == null:
		print("FAIL: no NavigationRegion2D in %s" % SCENE_PATH)
		quit(1)
		return

	var old: NavigationPolygon = region.navigation_polygon
	print("=== old polygon ===")
	print("  vertices=%d polygons=%d outlines=%d" % [
		old.vertices.size(), old.polygons.size(), old.outlines.size()])

	var baked := NavigationPolygon.new()
	baked.agent_radius = AGENT_RADIUS
	baked.cell_size = 1.0
	baked.parsed_geometry_type = NavigationPolygon.PARSED_GEOMETRY_STATIC_COLLIDERS
	baked.parsed_collision_mask = COLLISION_MASK
	baked.source_geometry_mode = NavigationPolygon.SOURCE_GEOMETRY_ROOT_NODE_CHILDREN

	# The walkable floor is one open plan; the dividing walls are carved out as
	# obstructions below. Bake needs this traversable outline to have any area at all.
	var interior := _interior_rect(scene)
	print("=== traversable outline ===")
	print("  interior floor rect: %s" % str(interior))
	baked.add_outline(PackedVector2Array([
		interior.position,
		Vector2(interior.end.x, interior.position.y),
		interior.end,
		Vector2(interior.position.x, interior.end.y),
	]))

	var src := NavigationMeshSourceGeometryData2D.new()
	NavigationServer2D.parse_source_geometry_data(baked, src, scene)
	print("=== parsed source geometry ===")
	print("  has_data=%s traversable=%d obstruction=%d" % [
		src.has_data(),
		src.get_traversable_outlines().size(),
		src.get_obstruction_outlines().size()])

	NavigationServer2D.bake_from_source_geometry_data(baked, src)

	print("=== baked polygon ===")
	print("  vertices=%d polygons=%d outlines=%d" % [
		baked.vertices.size(), baked.polygons.size(), baked.outlines.size()])
	if baked.polygons.is_empty():
		print("FAIL: bake produced no polygons")
		quit(1)
		return

	# --- sanity: is the baked boundary actually inset from every wall? ---
	var walls := _wall_rects(scene)
	var worst := INF
	var worst_at := Vector2.ZERO
	var wall_name := ""
	for poly in baked.polygons:
		for i in poly.size():
			var a: Vector2 = baked.vertices[poly[i]]
			var b: Vector2 = baked.vertices[poly[(i + 1) % poly.size()]]
			for k in 24:
				var p := a.lerp(b, float(k) / 24.0)
				for w in walls:
					var r: Rect2 = w["rect"]
					var d := _dist_to_rect(p, r)
					if d < worst:
						worst = d
						worst_at = p
						wall_name = w["name"]
	print("  min distance from navmesh boundary to any wall face: %.2f px (at %s, near %s)" % [
		worst, str(worst_at), wall_name])
	if worst < 20.0:
		print("  WARNING: boundary is closer than the 20 px body radius")

	# --- emit .tscn syntax ---
	print("")
	print("=== .tscn replacement (paste over the NavigationPolygon sub_resource) ===")
	print("[sub_resource type=\"NavigationPolygon\" id=\"NavigationPolygon_8csuf\"]")
	print("vertices = PackedVector2Array(%s)" % _floats(baked.vertices))
	print("polygons = Array[PackedInt32Array]([%s])" % _polys(baked.polygons))

	quit(0)


## Bottom-left positions + sizes of the three wall bodies, as world Rect2s.
func _wall_rects(scene: Node) -> Array:
	var out := []
	for body_name in ["Walls", "CorridorWalls", "InteriorWalls"]:
		var body := scene.get_node_or_null(body_name)
		if body == null:
			continue
		for child in body.get_children():
			if child is CollisionShape2D:
				var cs := child as CollisionShape2D
				var shape := cs.shape
				if shape is RectangleShape2D:
					var size: Vector2 = (shape as RectangleShape2D).size
					var centre: Vector2 = cs.global_position
					out.append({
						"name": "%s/%s" % [body_name, cs.name],
						"rect": Rect2(centre - size * 0.5, size),
					})
	return out


## Inner faces of the four outer walls, which bound the walkable floor.
func _interior_rect(scene: Node) -> Rect2:
	var inner_left := 0.0
	var inner_top := 0.0
	var inner_right := 0.0
	var inner_bottom := 0.0
	for w in _wall_rects(scene):
		var nm: String = w["name"]
		var r: Rect2 = w["rect"]
		if not nm.begins_with("Walls/"):
			continue
		match nm.get_file():
			"North":
				inner_top = r.end.y
			"South":
				inner_bottom = r.position.y
			"West":
				inner_left = r.end.x
			"East":
				inner_right = r.position.x
	return Rect2(inner_left, inner_top, inner_right - inner_left, inner_bottom - inner_top)


func _dist_to_rect(p: Vector2, r: Rect2) -> float:
	var closest := Vector2(
		clampf(p.x, r.position.x, r.position.x + r.size.x),
		clampf(p.y, r.position.y, r.position.y + r.size.y))
	return p.distance_to(closest)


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


## Print whole numbers without a trailing ".0" so the .tscn stays readable.
func _num(v: float) -> String:
	if is_equal_approx(v, roundf(v)):
		return str(int(roundf(v)))
	return String.num(v, 4)
