extends SceneTree

## J19+ Campus & Town inset gate: pins the generated plate
## (godot/assets/2d/ui/world_plan_inset.png, 1400x800) to the shared geometry
## contract and docs/world-map-plan.json.
##
## Verifies:
##   * the PNG exists at 1400x800 and is actually rendered (map band, header,
##     legend and every clickable plot carry non-flat pixel content);
##   * tools/make_world_inset.py, travel_map_v2.gd and the plan JSON agree on
##     the world px -> inset px mapping (origin + scale);
##   * every world-tab hotspot rect matches its building footprint in
##     docs/world-map-plan.json (plus the quad / courtyard garden districts),
##     is reachable in LocationManager and stays inside the map band, clear of
##     the header/legend/footer;
##   * built / reserved / planned plots read differently in the rendered pixels.

const PLAN_REL := "../docs/world-map-plan.json"
const GENERATOR_REL := "../tools/make_world_inset.py"
const MAP_SCRIPT := "res://scenes/ui/travel_map_v2.gd"
const INSET_PNG := "res://assets/2d/ui/world_plan_inset.png"

const SAMPLE_STEP := 2

var _failures := 0
var _checks := 0
var _phase := 0


func _check(cond: bool, what: String) -> bool:
	_checks += 1
	if not cond:
		_failures += 1
		print("FAIL: %s" % what)
	return cond


func _process(_delta: float) -> bool:
	if _phase == 0:
		_phase = 1
		_run()
		if _failures == 0:
			print("PASS: test_world_inset (%d checks)" % _checks)
		else:
			print("FAIL: test_world_inset (%d/%d checks failed)" % [_failures, _checks])
		quit(_failures)
		return true
	return false


func _read_json(rel: String) -> Dictionary:
	var abs_path := ProjectSettings.globalize_path("res://").path_join(rel)
	if not FileAccess.file_exists(abs_path):
		return {}
	var f := FileAccess.open(abs_path, FileAccess.READ)
	if f == null:
		return {}
	var parsed = JSON.parse_string(f.get_as_text())
	return parsed if parsed is Dictionary else {}


func _read_text(rel: String) -> String:
	var abs_path := ProjectSettings.globalize_path("res://").path_join(rel)
	if not FileAccess.file_exists(abs_path):
		return ""
	return FileAccess.get_file_as_string(abs_path)


func _rect_xywh(a) -> Rect2:
	return Rect2(float(a[0]), float(a[1]), float(a[2]), float(a[3]))


func _luminance(img: Image, r: Rect2) -> Dictionary:
	var x0: int = maxi(0, int(floor(r.position.x)))
	var y0: int = maxi(0, int(floor(r.position.y)))
	var x1: int = mini(img.get_width(), int(ceil(r.end.x)))
	var y1: int = mini(img.get_height(), int(ceil(r.end.y)))
	var n := 0
	var total := 0.0
	var total_sq := 0.0
	var min_l := 1e9
	var max_l := -1e9
	for y in range(y0, y1, SAMPLE_STEP):
		for x in range(x0, x1, SAMPLE_STEP):
			var c: Color = img.get_pixel(x, y)
			var l: float = 0.299 * c.r + 0.587 * c.g + 0.114 * c.b
			total += l
			total_sq += l * l
			min_l = minf(min_l, l)
			max_l = maxf(max_l, l)
			n += 1
	if n == 0:
		return {"n": 0, "mean": 0.0, "std": 0.0, "min": 0.0, "max": 0.0}
	var mean: float = total / float(n)
	var variance: float = maxf(0.0, total_sq / float(n) - mean * mean)
	return {"n": n, "mean": mean, "std": sqrt(variance), "min": min_l, "max": max_l}


func _run() -> void:
	var plan := _read_json(PLAN_REL)
	if not _check(not plan.is_empty(), "docs/world-map-plan.json loads"):
		return
	var world: Dictionary = plan.get("world", {})
	var canvas: Array = world.get("canvas_px", [])
	_check(canvas.size() == 2 and int(canvas[0]) == 3800 and int(canvas[1]) == 900,
		"plan JSON world canvas is 3800x900 (got %s)" % str(canvas))

	# --- PNG presence + size -------------------------------------------------
	var png_abs := ProjectSettings.globalize_path(INSET_PNG)
	_check(FileAccess.file_exists(png_abs), "world inset PNG exists at %s" % INSET_PNG)
	var img := Image.new()
	var load_err := img.load(png_abs)
	_check(load_err == OK, "world inset PNG loads as an Image (err %d)" % load_err)
	if load_err != OK:
		return
	_check(img.get_width() == 1400 and img.get_height() == 800,
		"world inset PNG is 1400x800 (got %dx%d)" % [img.get_width(), img.get_height()])

	# --- travel map script: constants + world->plate contract ---------------
	var map: CanvasLayer = load("res://scenes/ui/travel_map_v2.tscn").instantiate()
	root.add_child(map)
	var consts: Dictionary = map.get_script().get_script_constant_map()
	_check(consts.has("WORLD_SIZE") and consts.has("WORLD_PLATE_ORIGIN") and consts.has("WORLD_PLATE_SCALE"),
		"travel_map_v2.gd exposes WORLD_SIZE / WORLD_PLATE_ORIGIN / WORLD_PLATE_SCALE")
	var gd_world_size: Vector2 = consts.get("WORLD_SIZE", Vector2.ZERO)
	var gd_origin: Vector2 = consts.get("WORLD_PLATE_ORIGIN", Vector2.ZERO)
	var gd_scale: float = float(consts.get("WORLD_PLATE_SCALE", 0.0))
	_check(gd_world_size.is_equal_approx(Vector2(3800.0, 900.0)),
		"gd WORLD_SIZE matches plan canvas (%s)" % str(gd_world_size))
	_check(not consts.is_empty() and consts.has("WORLD_SPOTS"), "gd WORLD_SPOTS table present")
	var gd_spots: Dictionary = consts.get("WORLD_SPOTS", {})

	# --- generator source: shared geometry contract --------------------------
	var gen_src := _read_text(GENERATOR_REL)
	_check(gen_src != "", "tools/make_world_inset.py is readable")
	_check(gen_src.contains("world_plan_inset.png"), "generator targets world_plan_inset.png")
	var py_size := _regex_nums(gen_src, "W,\\s*H\\s*=\\s*([0-9.]+),\\s*([0-9.]+)")
	_check(py_size.size() == 2 and int(float(py_size[0])) == img.get_width() and int(float(py_size[1])) == img.get_height(),
		"generator plate size matches PNG (%s)" % str(py_size))
	var py_world := _regex_nums(gen_src, "WORLD_W,\\s*WORLD_H\\s*=\\s*([0-9.]+),\\s*([0-9.]+)")
	_check(py_world.size() == 2 and is_equal_approx(float(py_world[0]), gd_world_size.x) and is_equal_approx(float(py_world[1]), gd_world_size.y),
		"generator WORLD_W/WORLD_H matches gd WORLD_SIZE (%s)" % str(py_world))
	var py_origin := _regex_nums(gen_src, "INSET_OX,\\s*INSET_OY\\s*=\\s*([0-9.]+),\\s*([0-9.]+)")
	_check(py_origin.size() == 2 and is_equal_approx(float(py_origin[0]), gd_origin.x) and is_equal_approx(float(py_origin[1]), gd_origin.y),
		"generator INSET_OX/INSET_OY matches gd WORLD_PLATE_ORIGIN (%s)" % str(py_origin))
	_check(gen_src.contains("INSET_W = W - 2.0 * INSET_OX") and gen_src.contains("INSET_SCALE = INSET_W / WORLD_W"),
		"generator derives INSET_SCALE from the plate width minus margins")
	var plate_w := float(py_size[0]) if py_size.size() == 2 else 1400.0
	var expected_scale: float = (plate_w - 2.0 * gd_origin.x) / gd_world_size.x if gd_world_size.x > 0.0 else 0.0
	_check(is_equal_approx(gd_scale, expected_scale) and expected_scale > 0.3 and expected_scale < 0.4,
		"gd WORLD_PLATE_SCALE equals (plate_w - 2*origin_x)/world_w (%.8f vs %.8f)" % [gd_scale, expected_scale])
	_check(gd_origin.x >= 0.0 and gd_origin.x + gd_world_size.x * gd_scale <= plate_w + 0.01,
		"world canvas fits horizontally inside the plate with margins")
	var band_y0: float = gd_origin.y
	var band_y1: float = gd_origin.y + gd_world_size.y * gd_scale
	_check(band_y0 > 120.0 and band_y1 < 540.0,
		"map band sits between the header and the legend card (y %.1f..%.1f)" % [band_y0, band_y1])
	# gd helper methods agree with the constants
	var probe_world := Rect2(800, 444, 324, 134)
	var probe_plate: Rect2 = map.world_rect_to_plate(probe_world)
	var probe_expected := Rect2(gd_origin + probe_world.position * gd_scale, probe_world.size * gd_scale)
	_check(probe_plate.position.is_equal_approx(probe_expected.position) and probe_plate.size.is_equal_approx(probe_expected.size),
		"world_rect_to_plate matches origin + scale contract")
	var probe_point: Vector2 = map.world_to_plate(Vector2(700.0, 430.0))
	_check(probe_point.is_equal_approx(gd_origin + Vector2(700.0, 430.0) * gd_scale),
		"world_to_plate matches origin + scale contract")

	# --- WORLD_SPOTS vs docs/world-map-plan.json -----------------------------
	var lm := root.get_node_or_null("LocationManager")
	_check(lm != null, "LocationManager autoload present")
	var expected_ids := ["campus", "courtyard", "lobby", "university", "library", "server_room",
		"police_station", "hospital", "bar", "detective_room"]
	_check(gd_spots.size() == expected_ids.size(), "WORLD_SPOTS holds %d plots (got %d)" % [expected_ids.size(), gd_spots.size()])
	for id in expected_ids:
		_check(gd_spots.has(id), "WORLD_SPOTS has plot %s" % id)
		if lm != null:
			_check(lm.LOCATIONS.has(id), "WORLD_SPOTS id %s exists in LocationManager.LOCATIONS" % id)
	for id in gd_spots:
		_check(expected_ids.has(id), "WORLD_SPOTS has no stray plot id: %s" % str(id))

	var buildings: Array = plan.get("buildings", [])
	_check(buildings.size() == 8, "plan lists 8 buildings (got %d)" % buildings.size())
	var building_rects := {}
	var building_status := {}
	for b in buildings:
		var bid := str(b.get("id", ""))
		building_rects[bid] = _rect_xywh(b.get("footprint", [0, 0, 0, 0]))
		building_status[bid] = str(b.get("exterior_status", ""))
		_check(gd_spots.has(bid), "plan building %s has a world hotspot" % bid)
		if not gd_spots.has(bid):
			continue
		var spot_rect: Rect2 = gd_spots[bid]["rect"]
		var plan_rect: Rect2 = building_rects[bid]
		_check(spot_rect.position.is_equal_approx(plan_rect.position) and spot_rect.size.is_equal_approx(plan_rect.size),
			"world hotspot %s matches plan footprint exactly (%s vs %s)" % [bid, str(spot_rect), str(plan_rect)])
		# Door sits on the south face / doorstep apron of the footprint.
		var door: Array = b.get("door", [0, 0])
		var dx := float(door[0])
		var dy := float(door[1])
		_check(dx >= plan_rect.position.x - 2.0 and dx <= plan_rect.end.x + 2.0,
			"%s door lies inside the footprint x span" % bid)
		_check(dy >= plan_rect.end.y - 1.5 and dy <= plan_rect.end.y + 24.0,
			"%s door sits on the south face / apron (door y %.0f, footprint bottom %.0f)" % [bid, dy, plan_rect.end.y])

	var districts: Dictionary = world.get("districts", {})
	_check(districts.has("campus") and districts.has("courtyard") and districts.has("town"),
		"plan JSON defines the three districts")
	var campus_rect := _district_rect(districts, "campus")
	var courtyard_rect := _district_rect(districts, "courtyard")
	var town_rect := _district_rect(districts, "town")

	var campus_spot: Rect2 = gd_spots.get("campus", {}).get("rect", Rect2())
	var courtyard_spot: Rect2 = gd_spots.get("courtyard", {}).get("rect", Rect2())
	_check(_rect_contains_rect(campus_rect, campus_spot), "campus quad hotspot lies inside the campus district")
	_check(_rect_contains_rect(courtyard_rect, courtyard_spot), "courtyard garden hotspot lies inside the courtyard district")
	# Quad hotspot covers the fountain / plaza; courtyard covers the walled garden bench + spawn.
	var fountain := Vector2(700, 430)
	for sp in plan.get("exterior_search_points", []):
		if str(sp.get("id", "")) == "campus_fountain":
			fountain = Vector2(float(sp["pos"][0]), float(sp["pos"][1]))
	_check(campus_spot.has_point(fountain), "campus hotspot covers the fountain plaza (fountain %s)" % str(fountain))
	var cy_spawn: Array = districts.get("courtyard", {}).get("spawn", [0, 0])
	_check(courtyard_spot.has_point(Vector2(float(cy_spawn[0]), float(cy_spawn[1]))), "courtyard hotspot covers the courtyard spawn")
	_check(courtyard_spot.has_point(Vector2(1746, 288)), "courtyard hotspot covers the courtyard bench")
	# Quad hotspot keeps clear of every building plot.
	for bid in building_rects:
		_check(not campus_spot.intersects(building_rects[bid]), "campus hotspot does not overlap building plot %s" % bid)
		_check(not courtyard_spot.intersects(building_rects[bid]), "courtyard hotspot does not overlap building plot %s" % bid)
	# World plots are pairwise disjoint and inside the world canvas.
	var all_world_ids: Array = expected_ids
	for i in range(all_world_ids.size()):
		var id_a: String = all_world_ids[i]
		if not gd_spots.has(id_a):
			continue
		var ra: Rect2 = gd_spots[id_a]["rect"]
		_check(_rect_contains_rect(Rect2(0, 0, 3800, 900), ra), "world rect %s lies inside the 3800x900 canvas" % id_a)
		for j in range(i + 1, all_world_ids.size()):
			var id_b: String = all_world_ids[j]
			if not gd_spots.has(id_b):
				continue
			_check(not ra.intersects(gd_spots[id_b]["rect"]), "world rects do not overlap: %s vs %s" % [id_a, id_b])
	# Old Town building hotspots live in the town district.
	for bid in ["hospital", "bar", "detective_room"]:
		if gd_spots.has(bid):
			_check(_rect_contains_rect(town_rect, gd_spots[bid]["rect"]), "Old Town plot %s lies inside the town district" % bid)

	# --- plate placement, margins and rendered pixels ------------------------
	var band_rect := Rect2(gd_origin, Vector2(3800.0, 900.0) * gd_scale)
	var legend_band := Rect2(40.0, 540.0, 1320.0, 204.0)
	var header_band := Rect2(0.0, 0.0, 1400.0, 120.0)
	var footer_band := Rect2(0.0, 748.0, 1400.0, 52.0)
	for id in expected_ids:
		if not gd_spots.has(id):
			continue
		var r_plate: Rect2 = map.world_rect_to_plate(gd_spots[id]["rect"])
		_check(_rect_contains_rect(band_rect, r_plate), "hotspot %s maps inside the map band (%s vs %s)" % [id, str(r_plate), str(band_rect)])
		_check(not r_plate.intersects(legend_band), "hotspot %s stays clear of the legend card" % id)
		_check(not r_plate.intersects(header_band), "hotspot %s stays clear of the header" % id)
		_check(not r_plate.intersects(footer_band), "hotspot %s stays clear of the footer" % id)
		_check(r_plate.size.x >= 30.0 and r_plate.size.y >= 28.0,
			"hotspot %s is large enough to read on the plate (%s)" % [id, str(r_plate.size)])
		var inner := r_plate.grow(-2.0)
		var stats := _luminance(img, inner)
		_check(int(stats["n"]) > 20 and float(stats["std"]) > 0.025,
			"hotspot %s area has rendered detail (std %.3f, mean %.3f, n %d)" % [id, float(stats["std"]), float(stats["mean"]), int(stats["n"])])
		_check(float(stats["max"]) - float(stats["min"]) > 0.12,
			"hotspot %s area has readable contrast (range %.2f..%.2f)" % [id, float(stats["min"]), float(stats["max"])])

	# Map band, header and legend are all drawn (not flat charcoal).
	var map_stats := _luminance(img, band_rect)
	_check(float(map_stats["std"]) > 0.06, "map band has rendered map content (std %.3f)" % float(map_stats["std"]))
	var head_stats := _luminance(img, Rect2(24.0, 20.0, 1352.0, 104.0))
	_check(float(head_stats["std"]) > 0.08, "header band has rendered title/graphics (std %.3f)" % float(head_stats["std"]))
	var legend_stats := _luminance(img, legend_band.grow(-6.0))
	_check(float(legend_stats["std"]) > 0.06, "legend card has rendered legend content (std %.3f)" % float(legend_stats["std"]))
	var footer_stats := _luminance(img, Rect2(40.0, 752.0, 1320.0, 24.0))
	_check(float(footer_stats["std"]) > 0.02, "footer band has rendered annotations (std %.3f)" % float(footer_stats["std"]))

	# --- built / reserved / planned read as distinct styles ------------------
	var built_ids: Array = []
	var reserved_ids: Array = []
	var planned_ids: Array = []
	for bid in building_status:
		match str(building_status[bid]):
			"built":
				built_ids.append(bid)
			"reserved":
				reserved_ids.append(bid)
			"planned":
				planned_ids.append(bid)
	_check(built_ids.size() == 3 and reserved_ids.size() == 2 and planned_ids.size() == 3,
		"plan partitions 8 buildings into 3 built / 2 reserved / 3 planned (got %d/%d/%d)" % [
			built_ids.size(), reserved_ids.size(), planned_ids.size()])
	var built_means: Array = []
	var dark_means: Array = []
	for bid in built_ids:
		if gd_spots.has(bid):
			var st := _luminance(img, map.world_rect_to_plate(gd_spots[bid]["rect"]).grow(-2.0))
			built_means.append(float(st["mean"]))
			_check(float(st["mean"]) > 0.45, "built plot %s is parchment-light (mean %.2f)" % [bid, float(st["mean"])])
	for bid in reserved_ids + planned_ids:
		if gd_spots.has(bid):
			var st2 := _luminance(img, map.world_rect_to_plate(gd_spots[bid]["rect"]).grow(-2.0))
			dark_means.append(float(st2["mean"]))
			_check(float(st2["mean"]) < 0.35, "unbuilt plot %s is dark with a drawn frame (mean %.2f)" % [bid, float(st2["mean"])])
	if not built_means.is_empty() and not dark_means.is_empty():
		var b_min: float = 1.0
		for v in built_means:
			b_min = minf(b_min, float(v))
		var d_max: float = 0.0
		for v in dark_means:
			d_max = maxf(d_max, float(v))
		_check(b_min - d_max > 0.25,
			"built plots read clearly lighter than reserved/planned plots (built min %.2f vs unbuilt max %.2f)" % [b_min, d_max])
	# Reserved (brass frame) and planned (rose frame) both use dashed frames on
	# dark plots; the brass frame is yellower (higher g/r) than the rose frame.
	if gd_spots.has("library") and gd_spots.has("hospital"):
		var lib_rect: Rect2 = map.world_rect_to_plate(gd_spots["library"]["rect"])
		var hosp_rect: Rect2 = map.world_rect_to_plate(gd_spots["hospital"]["rect"])
		var lib_edge := _edge_color(img, lib_rect)
		var hosp_edge := _edge_color(img, hosp_rect)
		var lib_gr: float = float(lib_edge["g"]) / maxf(0.001, float(lib_edge["r"]))
		var hosp_gr: float = float(hosp_edge["g"]) / maxf(0.001, float(hosp_edge["r"]))
		_check(lib_gr > hosp_gr + 0.03,
			"reserved plot frame reads yellower brass than planned rose frame (g/r %.3f vs %.3f)" % [lib_gr, hosp_gr])

	map.queue_free()


func _district_rect(districts: Dictionary, did: String) -> Rect2:
	if not districts.has(did):
		return Rect2()
	var r: Array = districts[did].get("rect", [0, 0, 0, 0])
	return Rect2(float(r[0]), float(r[1]), float(r[2]) - float(r[0]), float(r[3]) - float(r[1]))


func _rect_contains_rect(outer: Rect2, inner: Rect2) -> bool:
	return inner.position.x >= outer.position.x - 0.01 and inner.position.y >= outer.position.y - 0.01 \
		and inner.end.x <= outer.end.x + 0.01 and inner.end.y <= outer.end.y + 0.01


func _regex_nums(text: String, pattern: String) -> Array:
	var re := RegEx.new()
	if re.compile(pattern) != OK:
		return []
	var m := re.search(text)
	if m == null:
		return []
	var out: Array = []
	for i in range(1, m.get_group_count() + 1):
		out.append(m.get_string(i))
	return out


## Average colour along the top+bottom+left+right border pixels of a plate rect
## (inset 1 px) — used to distinguish dashed frame palettes.
func _edge_color(img: Image, r: Rect2) -> Dictionary:
	var x0: int = int(round(r.position.x)) + 1
	var y0: int = int(round(r.position.y)) + 1
	var x1: int = int(round(r.end.x)) - 2
	var y1: int = int(round(r.end.y)) - 2
	var n := 0
	var sr := 0.0
	var sg := 0.0
	var sb := 0.0
	for x in range(x0, x1 + 1):
		for y in [y0, y1]:
			if y >= 0 and y < img.get_height() and x >= 0 and x < img.get_width():
				var c: Color = img.get_pixel(x, y)
				sr += c.r
				sg += c.g
				sb += c.b
				n += 1
	for y in range(y0, y1 + 1):
		for x in [x0, x1]:
			if y >= 0 and y < img.get_height() and x >= 0 and x < img.get_width():
				var c2: Color = img.get_pixel(x, y)
				sr += c2.r
				sg += c2.g
				sb += c2.b
				n += 1
	if n == 0:
		return {"r": 0.0, "g": 0.0, "b": 0.0}
	return {"r": sr / n, "g": sg / n, "b": sb / n}
