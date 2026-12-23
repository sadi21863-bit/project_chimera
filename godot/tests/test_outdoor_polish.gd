extends SceneTree

## Outdoor 3D-diorama presentation contract (headless SceneTree).
##
## The outdoor world shows top-down orthographic Blender renders of the low-poly
## world (campus_ground.png 1400x900, courtyard_ground.png 1200x900; 1 world px =
## 1 plate px) on Campus/Backdrop and Courtyard/Ground, with interactive anchors
## kept at their exact plan coordinates:
##  - plates cover world 0..1400 and 1400..2600 x 0..900 with no gap at the seam
##    and no legacy 2D tiles / flat ColorRect bars / painted prop sprites;
##  - BuildingPortals sit on the three built campus doors (and nowhere else);
##  - Props anchors + runtime SearchPoint nodes + SearchGlint + GlintHalo sit on
##    the rendered fountain and benches;
##  - in-world plaque labels never collide with the top HUD band (world y >= 258)
##    or with building art, and the courtyard label is tucked in-world;
##  - spawns (campus 700,750 / courtyard 1800,360), seam walls (campus East +
##    courtyard West disabled, courtyard East present + closed), nav regions and
##    the 0..2600 x 0..900 camera limits stay intact.
##
## Run: godot --headless --path godot --script res://tests/test_outdoor_polish.gd

const CAMPUS_RECT := Rect2(0, 0, 1400, 900)
const COURTYARD_RECT_LOCAL := Rect2(0, 0, 1200, 900)
const COURTYARD_RECT_WORLD := Rect2(1400, 0, 1200, 900)
const WORLD_RECT := Rect2(0, 0, 2600, 900)

const PLATE_CAMPUS := "res://assets/2d/outdoor/campus_ground.png"
const PLATE_COURTYARD := "res://assets/2d/outdoor/courtyard_ground.png"
const PLATE_HALO := "res://assets/2d/outdoor/glint_halo.png"

const TOP_HUD_SCREEN_RECTS := [
	Rect2(0, 0, 368, 78),      # LocationPanel (top-left)
	Rect2(492, 0, 296, 78),    # TimePanel (top-centre)
	Rect2(1108, 0, 172, 78),   # Quit Case button (top-right)
]
const CAMPUS_SPAWN := Vector2(700, 750)
const COURTYARD_SPAWN_LOCAL := Vector2(400, 360)
const COURTYARD_SPAWN_WORLD := Vector2(1800, 360)

const PORTAL_SPECS := {
	"DoorToUniversity": {"pos": Vector2(437, 200), "dest_id": "university", "building_id": "university", "label": "University"},
	"DoorToPoliceStation": {"pos": Vector2(437, 590), "dest_id": "police_station", "building_id": "police_station", "label": "Police Station"},
	"DoorToDorm": {"pos": Vector2(962, 590), "dest_id": "lobby", "building_id": "lobby", "label": "Crestwood Hall"},
}
const CAMPUS_LABELS := {
	"Label_university": "University",
	"Label_police_station": "Police Station",
	"Label_dorm": "Crestwood Hall",
	"Label_library": "University Library",
	"Label_server_room": "Computing Annex",
}

var _failures := 0
var _checks := 0
var _plan: Dictionary = {}


func _check(cond: bool, what: String) -> bool:
	_checks += 1
	if not cond:
		_failures += 1
		print("FAIL: %s" % what)
	return cond


func _read_json(abs_path: String) -> Dictionary:
	if not FileAccess.file_exists(abs_path):
		return {}
	var f := FileAccess.open(abs_path, FileAccess.READ)
	if f == null:
		return {}
	var parsed: Variant = JSON.parse_string(f.get_as_text())
	f.close()
	return parsed if parsed is Dictionary else {}


func _repo_path(rel: String) -> String:
	return ProjectSettings.globalize_path("res://").path_join(rel).simplify_path()


func _vec(a: Variant) -> Vector2:
	return Vector2(float(a[0]), float(a[1]))


func _rect_xywh(a: Array) -> Rect2:
	return Rect2(float(a[0]), float(a[1]), float(a[2]), float(a[3]))


func _initialize() -> void:
	_run()


func _run() -> void:
	_plan = _read_json(_repo_path("../docs/world-map-plan.json"))
	if not _check(not _plan.is_empty(), "docs/world-map-plan.json loads"):
		_finish()
		return
	var scene: PackedScene = load("res://scenes/locations/outdoor_world.tscn")
	if not _check(scene != null, "outdoor_world.tscn loads"):
		_finish()
		return
	var world: Node2D = scene.instantiate() as Node2D
	if not _check(world != null, "outdoor_world.tscn instantiates"):
		_finish()
		return
	root.add_child(world)
	await process_frame
	await process_frame
	await physics_frame
	await process_frame

	var campus := world.get_node_or_null("Campus") as Node2D
	var courtyard := world.get_node_or_null("Courtyard") as Node2D
	if not _check(campus != null and courtyard != null, "OutdoorWorld has Campus and Courtyard children"):
		world.queue_free()
		_finish()
		return

	_check_plates(campus, courtyard)
	_check_no_legacy(campus, courtyard, world)
	_check_seams_and_world(world, campus, courtyard)
	_check_portals(campus)
	await _check_search_props(campus, courtyard)
	_check_labels(campus, courtyard)
	await _check_spawns_and_standalone(world, campus, courtyard)

	world.queue_free()
	await process_frame
	_finish()


func _finish() -> void:
	if _failures == 0:
		print("PASS: test_outdoor_polish (%d checks)" % _checks)
	else:
		print("FAIL: test_outdoor_polish (%d/%d checks failed)" % [_failures, _checks])
	quit(_failures)


# --------------------------------------------------------------------------- plates
func _sprite_world_rect(sprite: Sprite2D) -> Rect2:
	var size: Vector2 = sprite.texture.get_size() * sprite.scale
	var top_left := sprite.global_position - size * 0.5 if sprite.centered else sprite.global_position
	return Rect2(top_left, size)


func _close(a: float, b: float, eps: float = 0.01) -> bool:
	return absf(a - b) <= eps


func _check_plates(campus: Node2D, courtyard: Node2D) -> void:
	var districts: Dictionary = _plan["world"]["districts"]
	var backdrop := campus.get_node_or_null("Backdrop") as Sprite2D
	_check(backdrop != null and backdrop.texture != null, "Campus/Backdrop 3D diorama plate exists")
	if backdrop != null and backdrop.texture != null:
		_check(backdrop.texture.resource_path == PLATE_CAMPUS, "Campus/Backdrop uses %s (got %s)" % [PLATE_CAMPUS, backdrop.texture.resource_path])
		_check(backdrop.texture.resource_path == str(districts["campus"]["ground_asset"]), "campus plate matches plan ground_asset")
		_check(backdrop.texture.get_size() == Vector2(1400, 900), "campus plate texture is 1400x900 (got %s)" % str(backdrop.texture.get_size()))
		_check(backdrop.centered and backdrop.scale.is_equal_approx(Vector2.ONE) and backdrop.position.is_equal_approx(Vector2(700, 450)),
			"Campus/Backdrop centred at (700,450) at 1:1 scale (got pos %s scale %s)" % [str(backdrop.position), str(backdrop.scale)])
		_check(backdrop.z_index < 0, "Campus/Backdrop draws behind props (%d)" % backdrop.z_index)
		_check(backdrop.visible, "Campus/Backdrop visible")
		var cr := _sprite_world_rect(backdrop)
		_check(cr.position.is_equal_approx(CAMPUS_RECT.position) and cr.size.is_equal_approx(CAMPUS_RECT.size),
			"campus plate covers world 0..1400 x 0..900 exactly (got %s)" % str(cr))

	var ground := courtyard.get_node_or_null("Ground") as Sprite2D
	_check(ground != null and ground.texture != null, "Courtyard/Ground 3D diorama plate exists")
	if ground != null and ground.texture != null:
		_check(ground.texture.resource_path == PLATE_COURTYARD, "Courtyard/Ground uses %s (got %s)" % [PLATE_COURTYARD, ground.texture.resource_path])
		_check(ground.texture.resource_path == str(districts["courtyard"]["ground_asset"]), "courtyard plate matches plan ground_asset")
		_check(ground.texture.get_size() == Vector2(1200, 900), "courtyard plate texture is 1200x900 (got %s)" % str(ground.texture.get_size()))
		_check(ground.centered and ground.scale.is_equal_approx(Vector2.ONE) and ground.position.is_equal_approx(Vector2(600, 450)),
			"Courtyard/Ground centred at local (600,450) at 1:1 scale (got pos %s scale %s)" % [str(ground.position), str(ground.scale)])
		_check(ground.z_index < 0, "Courtyard/Ground draws behind props (%d)" % ground.z_index)
		_check(ground.visible, "Courtyard/Ground visible")
		var yr := _sprite_world_rect(ground)
		_check(yr.position.is_equal_approx(COURTYARD_RECT_WORLD.position) and yr.size.is_equal_approx(COURTYARD_RECT_WORLD.size),
			"courtyard plate covers world 1400..2600 x 0..900 exactly (got %s)" % str(yr))

	# seamless coverage: campus ends exactly where courtyard begins; union = full world
	if backdrop != null and ground != null and backdrop.texture != null and ground.texture != null:
		var cr2 := _sprite_world_rect(backdrop)
		var yr2 := _sprite_world_rect(ground)
		_check(_close(cr2.end.x, yr2.position.x, 0.01) and _close(cr2.position.y, yr2.position.y, 0.01) and _close(cr2.end.y, yr2.end.y, 0.01),
			"plates meet exactly at the x=1400 seam with no gap/overlap (campus end %s, courtyard start %s)" % [str(cr2.end), str(yr2.position)])
		_check(cr2.merge(yr2).is_equal_approx(WORLD_RECT), "campus + courtyard plates cover the full 0..2600 x 0..900 world")

	# files on disk: real 3D-rendered plates with content right up to the edges + matching seam pixels
	var campus_abs := ProjectSettings.globalize_path(PLATE_CAMPUS)
	var yard_abs := ProjectSettings.globalize_path(PLATE_COURTYARD)
	_check(FileAccess.file_exists(campus_abs), "campus_ground.png exists on disk")
	_check(FileAccess.file_exists(yard_abs), "courtyard_ground.png exists on disk")
	var halo_abs := ProjectSettings.globalize_path(PLATE_HALO)
	_check(FileAccess.file_exists(halo_abs), "glint_halo.png exists on disk")
	if FileAccess.file_exists(halo_abs):
		var halo := Image.load_from_file(halo_abs)
		_check(halo != null and halo.get_width() == 128 and halo.get_height() == 128, "glint_halo.png is a 128x128 halo texture")
	var ci: Image = Image.load_from_file(campus_abs) if FileAccess.file_exists(campus_abs) else null
	var yi: Image = Image.load_from_file(yard_abs) if FileAccess.file_exists(yard_abs) else null
	_check(ci != null and ci.get_width() == 1400 and ci.get_height() == 900, "campus_ground.png decodes as 1400x900")
	_check(yi != null and yi.get_width() == 1200 and yi.get_height() == 900, "courtyard_ground.png decodes as 1200x900")
	if ci != null and yi != null:
		# the seam column across the gate opening (arch/lantern/path) matches on both plates -> no void line
		var worst := 0.0
		for sy in [372, 390, 420, 450, 470, 500, 524]:
			var a := ci.get_pixel(1399, sy)
			var b := yi.get_pixel(0, sy)
			worst = maxf(worst, maxf(absf(a.r - b.r), maxf(absf(a.g - b.g), absf(a.b - b.b))))
		_check(worst <= 0.06, "seam pixels at x=1400 line up across both plates through the gate opening (worst channel delta %.2f)" % worst)
		# no empty void band: edges at the outer world boundary are drawn diorama art (walls/lawn), not #1a1816 void
		for pt in [Vector2i(6, 450), Vector2i(700, 6), Vector2i(1396, 120), Vector2i(60, 880)]:
			var col := ci.get_pixel(pt.x, pt.y)
			_check(col.r + col.g + col.b > 0.22, "campus plate edge %s is drawn art, not void (rgb %.2f %.2f %.2f)" % [str(pt), col.r, col.g, col.b])
		for pt in [Vector2i(6, 450), Vector2i(600, 894), Vector2i(1194, 150), Vector2i(1100, 6)]:
			var col2 := yi.get_pixel(pt.x, pt.y)
			_check(col2.r + col2.g + col2.b > 0.22, "courtyard plate edge %s is drawn art, not void (rgb %.2f %.2f %.2f)" % [str(pt), col2.r, col2.g, col2.b])
		# the rendered anchors are real multi-colour artwork (fountain brass + water / wooden bench), not flat blanks
		var fcol := ci.get_pixel(700, 430)
		var wcol := ci.get_pixel(700, 420)
		_check(fcol.r > fcol.g and fcol.g > fcol.b, "fountain anchor pixel (700,430) shows the rendered brass finial")
		_check(wcol.b > wcol.r * 1.4 and wcol.b > 0.3, "fountain basin pixel (700,420) shows rendered teal water")
		var bcol := ci.get_pixel(342, 320)
		var ycol := yi.get_pixel(346, 288)
		_check(bcol.r > bcol.g and bcol.r > bcol.b, "campus bench anchor pixel (342,320) shows warm rendered wood")
		_check(ycol.r > ycol.g and ycol.r > ycol.b, "courtyard bench anchor pixel (346,288) shows warm rendered wood")


# --------------------------------------------------------------------------- legacy presentation removed
func _has_node_of_type(node: Node, type_name: String) -> bool:
	if node.is_class(type_name):
		return true
	for ch in node.get_children():
		if _has_node_of_type(ch, type_name):
			return true
	return false


func _has_visible_color_rect(node: Node) -> bool:
	if node is ColorRect and (node as ColorRect).visible:
		return true
	for ch in node.get_children():
		if _has_visible_color_rect(ch):
			return true
	return false


func _check_no_legacy(campus: Node2D, courtyard: Node2D, world: Node2D) -> void:
	_check(campus.get_node_or_null("GrassLayer") == null, "campus no longer has the legacy tiled GrassLayer")
	_check(courtyard.get_node_or_null("Floor") == null, "courtyard no longer has the legacy grid Floor")
	_check(not _has_node_of_type(campus, "TileMapLayer") and not _has_node_of_type(campus, "TileMap"), "campus uses no 2D tile grid")
	_check(not _has_node_of_type(courtyard, "TileMapLayer") and not _has_node_of_type(courtyard, "TileMap"), "courtyard uses no 2D tile grid")
	_check(not _has_visible_color_rect(campus), "campus has no flat ColorRect wall bars")
	_check(not _has_visible_color_rect(courtyard), "courtyard has no flat ColorRect wall bars")
	_check(courtyard.get_node_or_null("Furniture") == null, "old mismatched courtyard Furniture sprites are gone")
	_check(world.get_node_or_null("BridgeVisual") == null, "no flat BridgeVisual polygon pasted over the 3D seam")
	_check(world.get_node_or_null("NavigationBridge") is NavigationRegion2D, "NavigationBridge region remains for seam pathing")
	_check(campus.get_node_or_null("NavigationRegion2D") is NavigationRegion2D, "campus NavigationRegion2D intact")
	_check(courtyard.get_node_or_null("NavigationRegion2D") is NavigationRegion2D, "courtyard NavigationRegion2D intact")
	# decorative props are rendered into the plate; only the two searchable prop anchors remain as scene nodes
	var props := campus.get_node_or_null("Props")
	if _check(props != null, "Campus/Props anchor container exists"):
		var names: Array = []
		for ch in props.get_children():
			names.append(String(ch.name))
		names.sort()
		_check(names == ["Prop_Bench", "Prop_Fountain"], "Campus/Props holds only the searchable fountain + bench anchors (got %s)" % str(names))
		for ch in props.get_children():
			_check(ch is Node2D and not (ch is Sprite2D), "Campus/Props/%s is a bare anchor (no flat 2D prop sprite)" % String(ch.name))
	var cy_props := courtyard.get_node_or_null("Props")
	if _check(cy_props != null, "Courtyard/Props anchor container exists"):
		_check(cy_props.get_child_count() == 1 and cy_props.get_child(0).name == "Prop_Bench",
			"Courtyard/Props holds only the searchable bench anchor")


# --------------------------------------------------------------------------- seams / world
func _check_seams_and_world(world: Node2D, campus: Node2D, courtyard: Node2D) -> void:
	_check(world.get_world_bounds() == WORLD_RECT, "outdoor world bounds are Rect2(0,0,2600,900) (got %s)" % str(world.get_world_bounds()))
	_check(campus.position.is_equal_approx(Vector2.ZERO), "Campus at world origin (got %s)" % str(campus.position))
	_check(courtyard.position.is_equal_approx(Vector2(1400, 0)), "Courtyard offset at (1400,0) (got %s)" % str(courtyard.position))
	var c_east := campus.get_node_or_null("Walls/East") as CollisionShape2D
	var c_west := campus.get_node_or_null("Walls/West") as CollisionShape2D
	var c_north := campus.get_node_or_null("Walls/North") as CollisionShape2D
	var c_south := campus.get_node_or_null("Walls/South") as CollisionShape2D
	var y_west := courtyard.get_node_or_null("Walls/West") as CollisionShape2D
	var y_east := courtyard.get_node_or_null("Walls/East") as CollisionShape2D
	_check(c_east != null and c_west != null and c_north != null and c_south != null, "campus wall colliders present")
	_check(y_west != null and y_east != null, "courtyard wall colliders present")
	if c_east != null:
		_check(c_east.disabled, "Campus/Walls/East is open (disabled) for the built seam")
	if y_west != null:
		_check(y_west.disabled, "Courtyard/Walls/West is open (disabled) for the built seam")
	if y_east != null:
		_check(not y_east.disabled, "Courtyard/Walls/East stays present and closed (Old Town is not wired yet)")
	if c_west != null:
		_check(not c_west.disabled, "Campus/Walls/West stays closed")
	_check(campus.get_node_or_null("Backdrop") != null and (campus.get_node("Backdrop") as CanvasItem).visible, "seam opening leaves the campus plate visible")
	_check(courtyard.get_node_or_null("Ground") != null and (courtyard.get_node("Ground") as CanvasItem).visible, "seam opening leaves the courtyard plate visible")
	_check(campus.get_node_or_null("Solids") is StaticBody2D, "campus building/fountain Solids colliders exist")
	_check(courtyard.get_node_or_null("Solids") is StaticBody2D, "courtyard parterre/bench Solids colliders exist")


# --------------------------------------------------------------------------- portals
func _check_portals(campus: Node2D) -> void:
	var buildings: Array = _plan.get("buildings", [])
	var by_portal := {}
	for b in buildings:
		by_portal[str(b["portal_node"])] = b
	for portal_name in PORTAL_SPECS.keys():
		var spec: Dictionary = PORTAL_SPECS[portal_name]
		var portal := campus.get_node_or_null(String(portal_name)) as BuildingPortal
		if not _check(portal != null, "%s BuildingPortal exists" % portal_name):
			continue
		_check(portal is BuildingPortal, "%s is a BuildingPortal" % portal_name)
		_check(portal.position.is_equal_approx(spec["pos"]), "%s sits on its door %s (got %s)" % [portal_name, str(spec["pos"]), str(portal.position)])
		_check(str(portal.dest_id) == str(spec["dest_id"]), "%s dest_id == %s (got %s)" % [portal_name, spec["dest_id"], portal.dest_id])
		_check(str(portal.building_id) == str(spec["building_id"]), "%s building_id == %s (got %s)" % [portal_name, spec["building_id"], portal.building_id])
		_check(str(portal.dest_label) == str(spec["label"]), "%s dest_label == %s (got %s)" % [portal_name, spec["label"], portal.dest_label])
		_check(str(portal.return_area_id) == "campus", "%s returns to campus" % portal_name)
		_check(str(portal.interior_entry_id) == "main", "%s keeps interior_entry_id main" % portal_name)
		_check(portal.get_prompt() == "Go to %s" % str(spec["label"]), "%s prompt reads 'Go to %s'" % [portal_name, spec["label"]])
		var has_shape := false
		for ch in portal.get_children():
			if ch is CollisionShape2D and (ch as CollisionShape2D).shape != null:
				has_shape = true
		_check(has_shape, "%s keeps a trigger CollisionShape2D" % portal_name)
		# cross-check against the plan building entry
		if by_portal.has(String(portal_name)):
			var b: Dictionary = by_portal[String(portal_name)]
			_check(_vec(b["door"]).is_equal_approx(portal.position), "%s position matches plan door %s" % [portal_name, str(b["door"])])
			_check(str(b["dest_id"]) == str(portal.dest_id), "%s dest matches plan building %s" % [portal_name, str(b["dest_id"])])
			_check(str(b["exterior_status"]) == "built", "%s belongs to a built exterior" % portal_name)
	# reserved / planned plots must not have live portals yet
	for b in buildings:
		if str(b["district"]) != "campus":
			continue
		if str(b["exterior_status"]) != "built":
			var pnode := str(b["portal_node"])
			_check(campus.get_node_or_null(pnode) == null, "%s (%s) has no live portal until its job lands" % [pnode, str(b["exterior_status"])])


# --------------------------------------------------------------------------- props + search points
func _direct_search_points(area: Node) -> Array:
	var out: Array = []
	for ch in area.get_children():
		if ch is SearchPoint:
			out.append(ch)
	return out


func _check_search_props(campus: Node2D, courtyard: Node2D) -> void:
	var sps: Array = _plan.get("exterior_search_points", [])
	var c_points := _direct_search_points(campus)
	var y_points := _direct_search_points(courtyard)
	_check(c_points.size() == 2, "campus spawns exactly its 2 exterior SearchPoints (got %d)" % c_points.size())
	_check(y_points.size() == 1, "courtyard spawns exactly its 1 exterior SearchPoint (got %d)" % y_points.size())
	for spd in sps:
		var sid := str(spd["id"])
		var district := str(spd["district"])
		var host: Node2D = campus if district == "campus" else courtyard
		var host_world := Vector2.ZERO if district == "campus" else Vector2(1400, 0)
		var world_pos := _vec(spd["pos"])
		var local_pos := world_pos - host_world
		if spd.has("local_pos"):
			local_pos = _vec(spd["local_pos"])
		_check(local_pos + host_world == world_pos, "%s local+host matches its world plan pos" % sid)
		# prop anchor node at exact plan position (no painted sprite; the render is in the plate)
		var prop := host.get_node_or_null(str(spd["prop"])) as Node2D
		if _check(prop != null, "%s prop anchor %s exists" % [sid, str(spd["prop"])]):
			_check(prop.position.is_equal_approx(local_pos), "%s prop anchor sits at local %s (got %s)" % [sid, str(local_pos), str(prop.position)])
			_check((prop.position + host_world).is_equal_approx(world_pos), "%s prop anchor sits at world plan pos %s" % [sid, str(world_pos)])
			_check(prop.visible, "%s prop anchor visible" % sid)
		# SearchPoint spawned under its host with the exact contract name/position
		var sp := host.get_node_or_null("SearchPoint_%s" % sid) as SearchPoint
		if not _check(sp != null, "SearchPoint_%s spawned under %s" % [sid, host.name]):
			continue
		_check(sp is SearchPoint, "SearchPoint_%s is a SearchPoint" % sid)
		_check(str(sp.point_id) == sid, "SearchPoint_%s point_id matches" % sid)
		_check(sp.position.is_equal_approx(local_pos), "SearchPoint_%s sits at local %s (got %s)" % [sid, str(local_pos), str(sp.position)])
		_check((sp.position + host_world).is_equal_approx(world_pos), "SearchPoint_%s sits at world plan pos %s (got %s)" % [sid, str(world_pos), str(sp.position + host_world)])
		_check(sp.get_prompt().contains(sp.label), "SearchPoint_%s prompt names its label ('%s')" % [sid, sp.label])
		var inward := Rect2(24, 24, 1352, 852) if district == "campus" else Rect2(24, 24, 1152, 852)
		_check(inward.has_point(local_pos), "SearchPoint_%s lies inside the walkable %s lawn" % [sid, district])
		# pulsing SearchGlint + soft halo
		var glint := sp.get_node_or_null("SearchGlint") as Node2D
		if _check(glint != null, "SearchPoint_%s carries a SearchGlint child" % sid):
			_check(glint is SearchGlint, "SearchPoint_%s SearchGlint uses search_glint.gd" % sid)
			_check(glint.visible, "SearchPoint_%s SearchGlint visible" % sid)
			_check(glint.z_index > sp.z_index, "SearchPoint_%s SearchGlint draws above its prop anchor (%d > %d)" % [sid, glint.z_index, sp.z_index])
			_check(glint.position.y <= 0.0, "SearchPoint_%s SearchGlint floats on/above the anchor (y=%.1f)" % [sid, glint.position.y])
		var halo := sp.get_node_or_null("GlintHalo") as Sprite2D
		if _check(halo != null, "SearchPoint_%s carries a GlintHalo child" % sid):
			_check(halo.texture != null and halo.texture.resource_path == PLATE_HALO, "SearchPoint_%s GlintHalo uses %s" % [sid, PLATE_HALO])
			_check(halo.visible, "SearchPoint_%s GlintHalo visible" % sid)
			_check(halo.z_index > sp.z_index, "SearchPoint_%s GlintHalo draws above its prop anchor" % sid)
	# courtyard spawn is not on top of the searchable bench
	var spawn_local := COURTYARD_SPAWN_WORLD - Vector2(1400, 0)
	_check(Vector2(346, 288).distance_to(spawn_local) > 60.0, "courtyard spawn does not overlap the searchable bench")
	await process_frame


# --------------------------------------------------------------------------- labels
func _hud_overlap(world_rect: Rect2, camera_origin: Vector2) -> bool:
	var screen_rect := Rect2(world_rect.position - camera_origin, world_rect.size)
	for hud in TOP_HUD_SCREEN_RECTS:
		if screen_rect.intersects(hud):
			return true
	return false


func _check_labels(campus: Node2D, courtyard: Node2D) -> void:
	var districts: Dictionary = _plan["world"]["districts"]
	var all_rects: Array = []
	var campus_building_rects: Array = []
	for b in _plan.get("buildings", []):
		if str(b["district"]) == "campus":
			campus_building_rects.append([str(b["id"]), _rect_xywh(b["footprint"])])
	# camera origin sweeps at zoom 1.0 over the 2600x900 world (viewport 1280x720)
	var campus_origins: Array = []
	for x in [0.0, 60.0, 240.0, 480.0, 720.0, 960.0, 1200.0, 1320.0]:
		for y in [0.0, 180.0]:
			campus_origins.append(Vector2(x, y))
	var yard_origins: Array = []
	for x in [840.0, 1000.0, 1160.0, 1320.0]:
		for y in [0.0, 180.0]:
			yard_origins.append(Vector2(x, y))

	for lname in CAMPUS_LABELS.keys():
		var label := campus.get_node_or_null(String(lname)) as Label
		if not _check(label != null, "%s exists on campus" % lname):
			continue
		_check(label.text == str(CAMPUS_LABELS[lname]), "%s text == '%s' (got '%s')" % [lname, str(CAMPUS_LABELS[lname]), label.text])
		_check(label.visible, "%s visible" % lname)
		_check(label.mouse_filter == Control.MOUSE_FILTER_IGNORE, "%s ignores mouse input" % lname)
		_check(label.get_theme_stylebox("normal") is StyleBoxFlat, "%s uses an in-world plaque style" % lname)
		var rect := label.get_rect()
		_check(rect.size.x >= 80.0 and rect.size.y >= 20.0, "%s has a readable plaque rect %s" % [lname, str(rect)])
		# plaque sits on the ground below the snow-globe top HUD band at every camera height (world y >= 258)
		_check(rect.position.y >= 258.0, "%s stays below the top HUD band at every camera height (world y=%.0f)" % [lname, rect.position.y])
		for origin in campus_origins:
			_check(not _hud_overlap(rect, origin), "%s never collides with the top HUD at camera origin %s" % [lname, str(origin)])
		_check(CAMPUS_RECT.encloses(rect), "%s stays inside the campus plate %s" % [lname, str(rect)])
		for pair in campus_building_rects:
			_check(not rect.intersects(pair[1]), "%s does not overlap the %s building art" % [lname, str(pair[0])])
		all_rects.append([lname, rect])

	var y_label := courtyard.get_node_or_null("NameLabel") as Label
	if _check(y_label != null, "Courtyard/NameLabel exists (in-world plaque)"):
		_check(y_label.text == "Courtyard", "Courtyard NameLabel text intact (got '%s')" % y_label.text)
		_check(y_label.visible, "Courtyard NameLabel visible")
		_check(y_label.mouse_filter == Control.MOUSE_FILTER_IGNORE, "Courtyard NameLabel ignores mouse input")
		_check(y_label.get_theme_stylebox("normal") is StyleBoxFlat, "Courtyard NameLabel uses an in-world plaque style")
		_check(y_label.position.x >= 80.0 and y_label.position.y >= 450.0, "Courtyard NameLabel tucked in-world near the west entrance (got %s)" % str(y_label.position))
		_check(y_label.position.distance_to(Vector2(90, 88)) > 40.0, "old stray top-left Courtyard label position is gone")
		var local_rect := y_label.get_rect()
		_check(COURTYARD_RECT_LOCAL.encloses(local_rect), "Courtyard NameLabel stays inside the courtyard plate %s" % str(local_rect))
		var world_rect := Rect2(local_rect.position + Vector2(1400, 0), local_rect.size)
		_check(world_rect.position.y >= 258.0, "Courtyard NameLabel stays below the top HUD band at every camera height (world y=%.0f)" % world_rect.position.y)
		for origin in yard_origins:
			_check(not _hud_overlap(world_rect, origin), "Courtyard NameLabel never collides with the top HUD at camera origin %s" % str(origin))
		_check(not world_rect.has_point(Vector2(1400, 0) + Vector2(346, 288)), "Courtyard NameLabel does not sit on the searchable bench")
		all_rects.append(["NameLabel", world_rect])

	for i in range(all_rects.size()):
		for j in range(i + 1, all_rects.size()):
			_check(not (all_rects[i][1] as Rect2).intersects(all_rects[j][1] as Rect2),
				"%s and %s plaques do not overlap" % [all_rects[i][0], all_rects[j][0]])

	# all in-world plaques are on screen in the spawn views
	var spawn_view := Rect2(Vector2(60, 180), Vector2(1280, 720))
	for pair in all_rects:
		if (pair[1] as Rect2).position.x < 1400.0:
			_check(spawn_view.encloses(pair[1]), "%s plaque is visible in the campus spawn view" % str(pair[0]))
	# the courtyard spawn view (camera clamped to world bottom: origin (1160,180)) shows NameLabel
	var yard_spawn_view := Rect2(Vector2(1160, 180), Vector2(1280, 720))
	for pair in all_rects:
		if (pair[1] as Rect2).position.x >= 1400.0:
			_check(yard_spawn_view.intersects(pair[1]), "%s plaque is visible in the courtyard spawn view" % str(pair[0]))


# --------------------------------------------------------------------------- spawns, camera, standalone
func _check_spawns_and_standalone(world: Node2D, campus: Node2D, courtyard: Node2D) -> void:
	var districts: Dictionary = _plan["world"]["districts"]
	var detective := world.get("detective") as CharacterBody2D
	if not _check(detective != null, "outdoor world exposes detective"):
		return
	_check(world.get("npcs") is Array, "outdoor world exposes npcs array")
	_check(campus.get("npcs") is Array, "campus exposes npcs array")
	_check(detective.global_position.is_equal_approx(CAMPUS_SPAWN), "detective spawns at campus (700,750) (got %s)" % str(detective.global_position))
	_check(CAMPUS_SPAWN.is_equal_approx(_vec(districts["campus"]["spawn"])), "campus spawn matches plan")
	_check(COURTYARD_SPAWN_WORLD.is_equal_approx(_vec(districts["courtyard"]["spawn"])), "courtyard spawn matches plan")
	var consts: Dictionary = world.get_script().get_script_constant_map()
	var spawns: Dictionary = consts.get("AREA_SPAWNS", {})
	_check(spawns.get("campus") == CAMPUS_SPAWN, "AREA_SPAWNS campus == (700,750)")
	_check(spawns.get("courtyard") == COURTYARD_SPAWN_WORLD, "AREA_SPAWNS courtyard == (1800,360)")
	var camera := detective.get_node_or_null("Camera2D") as Camera2D
	if _check(camera != null, "detective has a Camera2D"):
		_check(camera.limit_left == 0 and camera.limit_top == 0 and camera.limit_right == 2600 and camera.limit_bottom == 900,
			"camera limits cover 0..2600 x 0..900 (got %d,%d..%d,%d)" % [camera.limit_left, camera.limit_top, camera.limit_right, camera.limit_bottom])
		_check(camera.zoom.is_equal_approx(Vector2.ONE), "camera zoom is 1.0 for the 1:1 diorama plate (got %s)" % str(camera.zoom))
		_check(camera.enabled, "camera enabled")
		_check(camera.limit_smoothed == false, "camera limits are not smoothed (plate edges stay clamped to the world)")
		_check(camera.position_smoothing_enabled, "camera keeps smoothing for gentle panning")
	# world move helper honours both area spawns
	world.move_detective_to_area("courtyard")
	_check(detective.global_position.is_equal_approx(COURTYARD_SPAWN_WORLD), "move_detective_to_area('courtyard') lands at world (1800,360) (got %s)" % str(detective.global_position))
	_check(detective.global_position.is_equal_approx(courtyard.position + COURTYARD_SPAWN_LOCAL), "courtyard spawn is local (400,360) inside the walled garden")
	await process_frame
	world.move_detective_to_area("campus")
	_check(detective.global_position.is_equal_approx(CAMPUS_SPAWN), "move_detective_to_area('campus') returns to (700,750)")
	await process_frame

	# camera at spawn clamps to the world bottom edge so the full spawn view is inside the plates
	var spawn_cam_origin := Vector2(
		clampf(detective.global_position.x - 640.0, 0.0, 2600.0 - 1280.0),
		clampf(detective.global_position.y - 360.0, 0.0, 900.0 - 720.0))
	_check(spawn_cam_origin.is_equal_approx(Vector2(60, 180)), "campus spawn camera origin is (60,180) (got %s)" % str(spawn_cam_origin))
	_check(CAMPUS_RECT.encloses(Rect2(spawn_cam_origin, Vector2(1280, 720))), "campus spawn view lies entirely inside the 1400x900 diorama plate")

	# standalone campus.tscn keeps its own contract (used directly by some flows)
	var solo_scene: PackedScene = load("res://scenes/locations/campus.tscn")
	var solo: Node2D = solo_scene.instantiate() as Node2D if solo_scene != null else null
	if _check(solo != null, "campus.tscn instantiates standalone"):
		root.add_child(solo)
		await process_frame
		await physics_frame
		await process_frame
		var solo_det := solo.get("detective") as CharacterBody2D
		_check(solo_det != null and solo_det.global_position.is_equal_approx(CAMPUS_SPAWN), "standalone campus detective spawns at (700,750)")
		_check(solo.get("npcs") is Array, "standalone campus exposes npcs array")
		var solo_bg := solo.get_node_or_null("Backdrop") as Sprite2D
		_check(solo_bg != null and solo_bg.texture != null and solo_bg.texture.resource_path == PLATE_CAMPUS, "standalone campus shows the 3D diorama plate")
		var solo_wall := solo.get_node_or_null("Walls/East") as CollisionShape2D
		_check(solo_wall != null and not solo_wall.disabled, "standalone campus keeps its east boundary closed")
		var solo_points := _direct_search_points(solo)
		_check(solo_points.size() == 2, "standalone campus spawns its 2 SearchPoints")
		for sp in solo_points:
			_check(sp.get_node_or_null("SearchGlint") != null and sp.get_node_or_null("GlintHalo") != null, "standalone %s carries SearchGlint + GlintHalo" % str(sp.point_id))
		solo.queue_free()
		await process_frame

	# standalone courtyard.tscn sanity
	var yard_scene: PackedScene = load("res://scenes/locations/courtyard.tscn")
	var ysol: Node2D = yard_scene.instantiate() as Node2D if yard_scene != null else null
	if _check(ysol != null, "courtyard.tscn instantiates standalone"):
		root.add_child(ysol)
		await process_frame
		await process_frame
		var yg := ysol.get_node_or_null("Ground") as Sprite2D
		_check(yg != null and yg.texture != null and yg.texture.resource_path == PLATE_COURTYARD, "standalone courtyard shows the 3D diorama plate")
		_check(_direct_search_points(ysol).size() == 1, "standalone courtyard spawns its 1 SearchPoint")
		ysol.queue_free()
		await process_frame
