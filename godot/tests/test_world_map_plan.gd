extends SceneTree

## World master-plan gate: docs/world-map-plan.json + docs/world-map-plan.png.
##
## The plan is the inside-out single source of truth: Crestwood Hall room graph ->
## building plots on the continuous outdoor canvas -> walkable gates -> Old Town.
## Built elements are cross-checked against the real scenes (outdoor_world bounds,
## AREA_SPAWNS, BuildingPortals, prop SearchPoints + SearchGlints, cutaway layout
## JSONs, LocationManager locations). Reserved/planned plots (Library + Computing
## Annex pads on campus, Old Town district / Hospital / Rusty Anchor / Your Room)
## are validated geometrically and must not have live portals until implemented.

const PLAN_REL := "../docs/world-map-plan.json"
const PLAN_PNG_REL := "docs/world-map-plan.png"
const CRESTWOOD_LAYOUT_REL := "../docs/crestwood_layout.json"

var _failures := 0
var _checks := 0


func _initialize() -> void:
	_run()


func _check(cond: bool, what: String) -> bool:
	_checks += 1
	if not cond:
		_failures += 1
		print("FAIL: %s" % what)
	return cond


func _vec(a) -> Vector2:
	return Vector2(float(a[0]), float(a[1]))


func _rect_xywh(a) -> Rect2:
	return Rect2(float(a[0]), float(a[1]), float(a[2]), float(a[3]))


func _rect_xyxy(a) -> Rect2:
	return Rect2(float(a[0]), float(a[1]), float(a[2]) - float(a[0]), float(a[3]) - float(a[1]))


func _read_json(rel: String) -> Dictionary:
	var abs_path := ProjectSettings.globalize_path("res://").path_join(rel)
	if not FileAccess.file_exists(abs_path):
		return {}
	var f := FileAccess.open(abs_path, FileAccess.READ)
	if f == null:
		return {}
	var parsed = JSON.parse_string(f.get_as_text())
	return parsed if parsed is Dictionary else {}


func _has_door_to(room: Dictionary, target: String) -> bool:
	for d in room.get("doors", []):
		if str(d[0]) == target:
			return true
	return false


func _dist_point_segment(p: Vector2, a: Vector2, b: Vector2) -> float:
	var ab := b - a
	var len_sq := ab.length_squared()
	if len_sq <= 0.000001:
		return p.distance_to(a)
	var t: float = clampf((p - a).dot(ab) / len_sq, 0.0, 1.0)
	return p.distance_to(a + ab * t)


func _dist_to_paths(p: Vector2, paths: Array) -> float:
	var best := INF
	for path in paths:
		var pts: Array = path.get("points", [])
		for i in range(pts.size()):
			if i + 1 < pts.size():
				best = minf(best, _dist_point_segment(p, _vec(pts[i]), _vec(pts[i + 1])))
			else:
				best = minf(best, p.distance_to(_vec(pts[i])))
	return best


func _finish() -> void:
	if _failures == 0:
		print("PASS: test_world_map_plan (%d checks)" % _checks)
	else:
		print("FAIL: test_world_map_plan (%d/%d checks failed)" % [_failures, _checks])
	quit(_failures)


func _run() -> void:
	var plan := _read_json(PLAN_REL)
	if not _check(not plan.is_empty(), "docs/world-map-plan.json loads"):
		_finish()
		return

	var world_plan: Dictionary = plan["world"]
	var canvas := _vec(world_plan["canvas_px"])
	var current_canvas := _vec(world_plan["current_canvas_px"])
	_check(canvas == Vector2(3800.0, 900.0), "plan canvas is 3800x900 (got %s)" % str(canvas))
	_check(current_canvas == Vector2(2600.0, 900.0), "current canvas is 2600x900 (got %s)" % str(current_canvas))
	_check(_vec(world_plan["viewport_px"]) == Vector2(1280.0, 720.0), "viewport is 1280x720")
	_check(is_equal_approx(float(world_plan["camera_zoom"]), 1.0), "outdoor camera zoom is 1.0")
	_check(int(world_plan["character_px"]) == 96, "outdoor character is 96 px")
	_check(canvas.y == current_canvas.y and canvas.x > current_canvas.x, "target canvas extends current canvas east")

	# ---- districts -----------------------------------------------------------
	var districts: Dictionary = world_plan["districts"]
	_check(districts.keys().size() == 3 and districts.has("campus") and districts.has("courtyard") and districts.has("town"),
		"three districts: campus, courtyard, town")
	var rects := {}
	for did in ["campus", "courtyard", "town"]:
		if not districts.has(did):
			continue
		var d: Dictionary = districts[did]
		var r := _rect_xyxy(d["rect"])
		rects[did] = r
		_check(is_equal_approx(r.position.y, 0.0) and is_equal_approx(r.end.y, 900.0),
			"%s spans the full 900 px height (got %s)" % [did, str(r)])
		_check(r.has_point(_vec(d["spawn"])), "%s spawn %s lies inside its district" % [did, str(d["spawn"])])
		var expected_status := "planned" if did == "town" else "built"
		_check(str(d["status"]) == expected_status, "%s status is %s" % [did, expected_status])
		_check(not str(d["scene"]).is_empty() and not str(d["ground_asset"]).is_empty() and not str(d["job"]).is_empty(),
			"%s declares scene/ground asset/job" % did)
		if expected_status == "built":
			_check(ResourceLoader.exists(str(d["scene"])), "%s scene exists: %s" % [did, d["scene"]])
			# the ground plate wiring is asserted in the live-world section below once the
			# illustrated outdoor presentation (assets/2d/outdoor/*) is active.

	_check(rects.has("campus") and rects.has("courtyard") and is_equal_approx(rects["campus"].end.x, rects["courtyard"].position.x),
		"campus ends exactly where courtyard begins (x=1400)")
	_check(rects.has("courtyard") and rects.has("town") and is_equal_approx(rects["courtyard"].end.x, rects["town"].position.x),
		"courtyard ends where Old Town begins (x=2600)")
	_check(rects.has("town") and is_equal_approx(rects["town"].end.x, canvas.x), "districts cover the full target canvas east edge")

	# ---- buildings: geometry + coverage -------------------------------------
	var buildings: Array = plan["buildings"]
	var by_id := {}
	for b in buildings:
		by_id[str(b["id"])] = b
	var expected_ids := ["lobby", "university", "library", "server_room", "police_station", "hospital", "bar", "detective_room"]
	_check(buildings.size() == expected_ids.size(), "8 building plots recorded (got %d)" % buildings.size())
	for bid in expected_ids:
		_check(by_id.has(bid), "building '%s' has a plan plot" % bid)

	var search_data := preload("res://scripts/interrogation/search_data.gd")
	var street_rects: Dictionary = world_plan.get("street_rects", {})
	var plan_paths: Dictionary = world_plan["plan_paths"]
	var footprints := {}
	for b in buildings:
		var bid := str(b["id"])
		var did := str(b["district"])
		_check(districts.has(did), "%s district '%s' exists" % [bid, did])
		var dist_rect: Rect2 = rects.get(did, Rect2())
		var fp := _rect_xywh(b["footprint"])
		var door := _vec(b["door"])
		footprints[bid] = fp
		_check(fp.size.x > 0.0 and fp.size.y > 0.0, "%s footprint is positive" % bid)
		_check(dist_rect.encloses(fp), "%s footprint %s lies inside %s" % [bid, str(fp), did])
		_check(dist_rect.has_point(door), "%s door %s lies inside %s" % [bid, str(door), did])
		_check(str(b["door_side"]) == "south", "%s door faces south" % bid)
		# the footprint is the drawn building body; the portal sits on the south wall
		# or on the doorstep apron directly below it (max 16 px).
		_check(door.y >= fp.end.y - 0.01 and door.y <= fp.end.y + 16.0 and door.x >= fp.position.x and door.x <= fp.end.x,
			"%s door %s sits on the south face / doorstep apron of %s" % [bid, str(door), str(fp)])
		_check(str(b["return_area"]) == did, "%s returns to its own district" % bid)
		_check(_vec(b["return_pos"]).distance_to(door) <= 12.0, "%s return_pos is at its doorstep" % bid)
		_check(str(b["exterior_status"]) in ["built", "reserved", "planned"], "%s exterior_status valid" % bid)
		_check(str(b["interior_status"]) in ["cutaway", "legacy", "in_progress"], "%s interior_status valid" % bid)
		_check(not str(b["portal_node"]).is_empty() and not str(b["dest_id"]).is_empty() and not str(b["job"]).is_empty(),
			"%s declares portal_node/dest_id/job" % bid)
		_check((b["search_points"] as Array).size() > 0, "%s lists interior search points" % bid)

		# door reachable from a plan path (or inside a planned street band)
		var district_paths: Array = plan_paths.get(did, [])
		var on_path := _dist_to_paths(door, district_paths) <= 48.0
		var on_street := false
		for sr in street_rects.get(did, []):
			if _rect_xywh(sr).grow(4.0).has_point(door):
				on_street = true
		_check(on_path or on_street, "%s door %s connects to a planned path/street" % [bid, str(door)])

		# search data wiring for the interior (room must be the building's dest/alias)
		var allowed_rooms: Array = [str(b["dest_id"])]
		for a in b["aliases"]:
			allowed_rooms.append(str(a))
		for spid in b["search_points"]:
			var pdata: Dictionary = search_data.point(str(spid))
			_check(not pdata.is_empty(), "%s search point '%s' exists in SearchData" % [bid, spid])
			if not pdata.is_empty():
				_check(str(pdata.get("room", "")) in allowed_rooms,
					"%s search point '%s' room '%s' matches dest %s" % [bid, spid, str(pdata.get("room", "")), str(b["dest_id"])])

		# aliases (lobby/dorm) exist in LocationManager
		var lm := root.get_node_or_null("LocationManager")
		var lm_locations: Dictionary = {}
		if lm != null:
			lm_locations = lm.get_script().get_script_constant_map().get("LOCATIONS", {})
		if not lm_locations.is_empty():
			_check(lm_locations.has(str(b["dest_id"])), "%s dest_id '%s' exists in LocationManager" % [bid, b["dest_id"]])
			for a in b["aliases"]:
				_check(lm_locations.has(str(a)), "%s alias '%s' exists in LocationManager" % [bid, a])

	var ids: Array = footprints.keys()
	for i in range(ids.size()):
		for j in range(i + 1, ids.size()):
			_check(not (footprints[ids[i]] as Rect2).intersects(footprints[ids[j]] as Rect2),
				"footprints %s and %s do not overlap" % [ids[i], ids[j]])

	# ---- paths & seam gates geometry ----------------------------------------
	for did in ["campus", "courtyard", "town"]:
		if not districts.has(did) or not rects.has(did):
			continue
		var r: Rect2 = rects[did]
		var paths: Array = plan_paths.get(did, [])
		_check(paths.size() > 0, "%s has planned paths" % did)
		for path in paths:
			for pt in path["points"]:
				_check(r.grow(2.0).has_point(_vec(pt)), "%s path '%s' point %s stays in district" % [did, path["id"], str(pt)])

	var seams: Array = world_plan["seam_gates"]
	_check(seams.size() == 2, "two seam gates recorded")
	var seam_by_id := {}
	for sg in seams:
		seam_by_id[str(sg["id"])] = sg
		_check(float(sg["opening_y"][0]) < float(sg["opening_y"][1]), "seam %s opening_y ordered" % sg["id"])
	_check(seam_by_id.has("campus_to_courtyard") and seam_by_id.has("courtyard_to_town"), "seam gate ids campus_to_courtyard + courtyard_to_town")
	if seam_by_id.has("campus_to_courtyard"):
		var cc: Dictionary = seam_by_id["campus_to_courtyard"]
		_check(float(cc["x"]) == 1400.0 and str(cc["status"]) == "built", "campus/courtyard seam built at x=1400")
	if seam_by_id.has("courtyard_to_town"):
		var ct: Dictionary = seam_by_id["courtyard_to_town"]
		_check(float(ct["x"]) == 2600.0 and str(ct["status"]) == "planned", "courtyard/town seam planned at x=2600")
	# planned town street band sits under the town doors
	_check(street_rects.has("town") and (street_rects["town"] as Array).size() == 1, "town has one street band")

	# ---- Crestwood Hall room graph ------------------------------------------
	var ch: Dictionary = plan["crestwood_hall"]
	_check(str(ch["entry"]) == "lobby", "Crestwood Hall entry is the lobby")
	_check(str(ch["front_door"]["dest_id"]) == "lobby" and _vec(ch["front_door"]["pos"]) == _vec(by_id["lobby"]["door"]),
		"Crestwood Hall front door matches the lobby building plot door")
	_check(str(ch["front_door"]["district"]) == "campus", "Crestwood Hall front door lives on campus")
	_check(ResourceLoader.exists(str(ch["plan_plate"])), "Crestwood Hall floor-plan plate exists")
	var cl := _read_json(CRESTWOOD_LAYOUT_REL)
	_check(not cl.is_empty() and _vec(cl["building_m"]) == _vec(ch["floor_plan_metres"]),
		"Crestwood Hall floor plan is 32x18 m per docs/crestwood_layout.json")

	var rooms: Dictionary = ch["rooms"]
	var expected_rooms := ["lobby", "hallway", "common_room", "kitchen", "bathroom", "bedroom_1",
		"landing", "bedroom_2", "bedroom_3", "bedroom_4", "bedroom_5", "bedroom_6", "daniel_room"]
	_check(rooms.size() == expected_rooms.size(), "13 Crestwood Hall rooms recorded (got %d)" % rooms.size())
	for rid in expected_rooms:
		_check(rooms.has(rid), "room '%s' recorded" % rid)

	var floor_members := {}
	for fl in ch["floors"]:
		floor_members[str(fl["id"])] = fl["rooms"]
	_check(floor_members.has("ground") and floor_members.has("upper"), "ground + upper floors declared")
	_check((floor_members.get("ground", []) as Array).size() + (floor_members.get("upper", []) as Array).size() == expected_rooms.size(),
		"every room listed in exactly one floor")
	for fl_id in floor_members.keys():
		for rid in floor_members[fl_id]:
			_check(rooms.has(str(rid)), "floor %s room '%s' exists" % [fl_id, rid])
	for rid in expected_rooms:
		if not rooms.has(rid):
			continue
		var room: Dictionary = rooms[rid]
		var floor_id := str(room["floor"])
		_check((floor_members.get(floor_id, []) as Array).has(rid), "%s is listed on its %s floor" % [rid, floor_id])

	var lm_node := root.get_node_or_null("LocationManager")
	var lm_locs: Dictionary = {}
	if lm_node != null:
		lm_locs = lm_node.get_script().get_script_constant_map().get("LOCATIONS", {})
	_check(not lm_locs.is_empty(), "LocationManager.LOCATIONS readable")
	for rid in expected_rooms:
		_check(lm_locs.has(rid), "LocationManager has Crestwood Hall room '%s'" % rid)

	var known_targets: Array = expected_rooms.duplicate()
	known_targets.append("campus")
	var cutaways := 0
	for rid in expected_rooms:
		if not rooms.has(rid):
			continue
		var room: Dictionary = rooms[rid]
		for t in room["exit_to"]:
			var target := str(t)
			_check(known_targets.has(target), "%s exit_to '%s' is a known place" % [rid, target])
			if rooms.has(target):
				var back: Dictionary = rooms[target]
				_check((back["exit_to"] as Array).has(rid) or _has_door_to(back, rid),
					"%s exit_to %s has a matching return connection" % [rid, target])
		for d in room["doors"]:
			var dt := str(d[0])
			_check(rooms.has(dt), "%s door target '%s' exists" % [rid, dt])
			_check(not str(d[1]).is_empty(), "%s door has a node name" % rid)
			if rooms.has(dt):
				var back2: Dictionary = rooms[dt]
				_check((back2["exit_to"] as Array).has(rid) or _has_door_to(back2, rid),
					"%s door → %s is bidirectional" % [rid, dt])
		var cstatus := str(room["cutaway_status"])
		_check(cstatus in ["cutaway", "legacy"], "%s cutaway_status valid" % rid)
		if cstatus != "cutaway":
			continue
		cutaways += 1
		var layout := _read_json(str(room.get("layout", "")))
		_check(not layout.is_empty(), "%s cutaway layout JSON loads" % rid)
		if layout.is_empty():
			continue
		_check(str(layout["room_id"]) == rid, "%s layout room_id matches" % rid)
		var lexit: Dictionary = layout["exit"]
		_check(str(lexit["dest_id"]) == str((room["exit_to"] as Array)[0]),
			"%s layout ExitDoor → %s matches plan" % [rid, str(lexit["dest_id"])])
		var layout_doors: Array = []
		for ed in layout.get("extra_doors", []):
			layout_doors.append(str(ed["dest_id"]))
		var plan_doors: Array = []
		for d in room["doors"]:
			plan_doors.append(str(d[0]))
		layout_doors.sort()
		plan_doors.sort()
		_check(layout_doors == plan_doors, "%s layout extra doors %s match plan %s" % [rid, str(layout_doors), str(plan_doors)])
		if room.has("metres"):
			var met: Dictionary = layout["metres"]
			_check(is_equal_approx(float(met["w"]), float(room["metres"][0])) and is_equal_approx(float(met["d"]), float(room["metres"][1])),
				"%s layout metres %sx%s match plan %s" % [rid, str(met["w"]), str(met["d"]), str(room["metres"])])
	_check(cutaways == 6, "6 cutaway rooms recorded (got %d)" % cutaways)

	# ---- LocationManager coverage -------------------------------------------
	var covered := {}
	for did in districts.keys():
		covered[str(did)] = true
	for b in buildings:
		covered[str(b["dest_id"])] = true
		for a in b["aliases"]:
			covered[str(a)] = true
	for rid in expected_rooms:
		covered[rid] = true
	for loc_id in lm_locs.keys():
		_check(covered.has(loc_id), "LocationManager location '%s' is placed on the master plan" % loc_id)

	# ---- diagram ------------------------------------------------------------
	_check(str(plan["diagram"]["file"]) == PLAN_PNG_REL, "diagram file path is docs/world-map-plan.png")
	var abs_png := ProjectSettings.globalize_path("res://").path_join("../" + PLAN_PNG_REL)
	var img := Image.new()
	var err := img.load(abs_png)
	_check(err == OK, "world-map-plan.png exists and loads (%s)" % abs_png)
	if err == OK:
		_check(img.get_width() == int(plan["diagram"]["width"]) and img.get_height() == int(plan["diagram"]["height"]),
			"diagram is %dx%d (got %dx%d)" % [int(plan["diagram"]["width"]), int(plan["diagram"]["height"]), img.get_width(), img.get_height()])

	var phase_ids: Array = []
	for ph in plan["phasing"]:
		phase_ids.append(str(ph["id"]))
	for expected_job in ["J18", "J33", "J34"]:
		_check(expected_job in phase_ids, "phasing lists %s" % expected_job)
	var has_cutaway_jobs := false
	for pid in phase_ids:
		if pid.begins_with("J22"):
			has_cutaway_jobs = true
	_check(has_cutaway_jobs, "phasing lists the J22+ interior cutaways")

	# ---- live outdoor world cross-checks ------------------------------------
	var scene: PackedScene = load("res://scenes/locations/outdoor_world.tscn")
	var world: Node2D = scene.instantiate() if scene != null else null
	if _check(world != null, "outdoor_world.tscn instantiates"):
		root.add_child(world)
		await process_frame
		await process_frame
		await physics_frame
		await process_frame
		_check(world.get_world_bounds() == Rect2(Vector2.ZERO, current_canvas),
			"outdoor world bounds %s match current canvas %s" % [str(world.get_world_bounds()), str(current_canvas)])
		var consts: Dictionary = world.get_script().get_script_constant_map()
		var area_spawns: Dictionary = consts.get("AREA_SPAWNS", {})
		if districts.has("campus"):
			_check(area_spawns.get("campus") == _vec(districts["campus"]["spawn"]), "campus spawn matches outdoor_world AREA_SPAWNS")
		if districts.has("courtyard"):
			_check(area_spawns.get("courtyard") == _vec(districts["courtyard"]["spawn"]), "courtyard spawn matches outdoor_world AREA_SPAWNS")
		var campus := world.get_node_or_null("Campus") as Node2D
		var courtyard := world.get_node_or_null("Courtyard") as Node2D
		_check(campus != null and courtyard != null, "outdoor world has Campus and Courtyard children")
		if campus != null and courtyard != null:
			_check(campus.position.is_equal_approx(Vector2.ZERO), "Campus sits at origin")
			_check(is_equal_approx(courtyard.position.x, 1400.0) and is_equal_approx(courtyard.position.y, 0.0),
				"Courtyard offset matches the plan seam x=1400 (got %s)" % str(courtyard.position))
			# built seam opens the boundary, planned town seam stays closed for now
			var east_wall := campus.get_node_or_null("Walls/East") as CollisionShape2D
			var west_wall := courtyard.get_node_or_null("Walls/West") as CollisionShape2D
			_check(east_wall != null and east_wall.disabled, "built seam opens Campus/Walls/East")
			_check(west_wall != null and west_wall.disabled, "built seam opens Courtyard/Walls/West")
			var court_east := courtyard.get_node_or_null("Walls/East") as CollisionShape2D
			if court_east != null:
				_check(not court_east.disabled, "planned Old Town gate is still closed on the courtyard east wall")

			# ground plates: once the illustrated outdoor presentation is in the tree
			# (Backdrop/Ground pointing at assets/2d/outdoor/*), it must be the plan asset.
			for did in ["campus", "courtyard"]:
				if not districts.has(did):
					continue
				var host_node := campus if did == "campus" else courtyard
				var bg: Sprite2D = null
				if did == "campus":
					bg = host_node.get_node_or_null("Backdrop") as Sprite2D
				else:
					bg = host_node.get_node_or_null("Ground") as Sprite2D
				if bg != null and bg.texture != null:
					var tex_path := bg.texture.resource_path
					if tex_path.contains("assets/2d/outdoor/"):
						var want_plate := str(districts[did]["ground_asset"])
						_check(tex_path == want_plate and ResourceLoader.exists(want_plate),
							"%s ground plate uses plan asset %s (got %s)" % [did, want_plate, tex_path])

			# portals: built buildings have a portal on their exact doorstep; unbuilt ones do not yet
			for b in buildings:
				var bid := str(b["id"])
				var portal := campus.get_node_or_null(str(b["portal_node"]))
				var door := _vec(b["door"])
				if str(b["exterior_status"]) == "built":
					if _check(portal is BuildingPortal, "%s portal '%s' exists on campus" % [bid, b["portal_node"]]):
						_check((portal as Node2D).position.is_equal_approx(door), "%s portal sits on planned door %s (got %s)" % [bid, str(door), str((portal as Node2D).position)])
						_check(str(portal.get("dest_id")) == str(b["dest_id"]), "%s portal dest_id matches plan" % bid)
						_check(str(portal.get("building_id")) == str(b["dest_id"]), "%s portal building_id matches dest" % bid)
						_check(str(portal.get("return_area_id")) == str(b["return_area"]), "%s portal return_area_id matches plan" % bid)
				else:
					_check(portal == null, "%s (%s) has no live portal until its job lands" % [bid, b["exterior_status"]])

			# exterior search points sit on their props with SearchGlints
			for sp in plan["exterior_search_points"]:
				var sid := str(sp["id"])
				var pdata: Dictionary = search_data.point(sid)
				_check(not pdata.is_empty(), "outdoor search point '%s' exists in SearchData" % sid)
				if not pdata.is_empty():
					_check(str(pdata.get("room", "")) == str(sp["district"]), "outdoor search point '%s' belongs to %s" % [sid, sp["district"]])
				if str(sp["status"]) != "built":
					continue
				var host := campus if str(sp["district"]) == "campus" else courtyard
				var offset := Vector2.ZERO if str(sp["district"]) == "campus" else Vector2(1400.0, 0.0)
				var prop := host.get_node_or_null(str(sp["prop"])) as Node2D
				if prop != null:
					# Illustrated presentation active: the prop, SearchPoint and glint must
					# all sit on the exact planned anchor.
					_check(bool(sp.get("glint", false)), "outdoor search point '%s' declares glint" % sid)
					_check((prop.position + offset).is_equal_approx(_vec(sp["pos"])),
						"'%s' prop sits at planned world pos %s (got %s)" % [sid, str(_vec(sp["pos"])), str(prop.position + offset)])
					if sp.has("local_pos"):
						_check(prop.position.is_equal_approx(_vec(sp["local_pos"])), "'%s' prop local pos matches" % sid)
					var search_node := host.get_node_or_null("SearchPoint_%s" % sid) as Node2D
					if _check(search_node != null, "outdoor SearchPoint node for '%s' spawned" % sid):
						_check(search_node.get_node_or_null("SearchGlint") != null, "SearchPoint '%s' carries a SearchGlint child" % sid)
						_check((search_node.position + offset).is_equal_approx(_vec(sp["pos"])),
							"SearchPoint '%s' sits on the planned spot" % sid)
				else:
					# Pre-J18 legacy scenes have no prop sprite yet; the anchor is enforced
					# positionally as soon as the illustrated prop exists.
					_check(_dist_to_paths(_vec(sp["pos"]), plan_paths.get(str(sp["district"]), [])) <= 90.0,
						"legacy '%s' plan anchor still sits near a planned path" % sid)
		world.queue_free()
		await process_frame

	_finish()
