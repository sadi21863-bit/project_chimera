extends SceneTree

## J19 floor-plan dashboard test for res://scenes/ui/travel_map_v2.tscn.
## Drives open/close, hotspots, sidebar reachability, status styling,
## tooltips, NPC dots (through the override seam) and layout geometry.

var _phase := 0
var _failures := 0
var _checks := 0
var _map: CanvasLayer = null
var _lm: Node = null
var _captured: Array = []
var _frames_waited := 0


class FakeProfile:
	extends RefCounted
	var color: Color = Color.WHITE


class FakeNpc:
	extends RefCounted
	var current_room := ""
	var npc_id := ""
	var display_name := ""
	var profile: FakeProfile = FakeProfile.new()


class FakeLocation:
	extends Node
	var npcs: Array = []


func _check(cond: bool, what: String) -> void:
	_checks += 1
	if not cond:
		_failures += 1
		print("FAIL: %s" % what)


func _process(_delta: float) -> bool:
	if _phase == 0:
		_phase = 1
		_run_logic_checks()
		return false
	if _phase == 1:
		_phase = 2
		_frames_waited += 1
		return false
	if _phase == 2:
		_phase = 3
		_frames_waited += 1
		return false
	if _phase == 3:
		_run_layout_checks()
		if _failures == 0:
			print("PASS: test_travel_map_v2 (%d checks)" % _checks)
		else:
			print("FAIL: test_travel_map_v2 (%d/%d checks failed)" % [_failures, _checks])
		quit(_failures)
		return true
	return false


func _run_logic_checks() -> void:
	_lm = root.get_node_or_null("LocationManager")
	_check(_lm != null, "LocationManager autoload present")
	if _lm == null:
		return
	_lm.reset()

	_map = load("res://scenes/ui/travel_map_v2.tscn").instantiate()
	root.add_child(_map)
	_map.travel_requested.connect(func(dest): _captured.append(dest))
	_check(not _map.visible, "map starts hidden")
	# let the stage lay out before the first open()
	_map.open()
	_check(_map.visible, "open() makes the map visible")

	# --- floor plan texture ------------------------------------------------
	var tex: Texture2D = _map.get_plan_texture()
	_check(tex != null, "floor plan texture is loaded")
	if tex != null:
		_check(tex.get_width() == 1400 and tex.get_height() == 800,
			"floor plan texture is 1400x800 (got %dx%d)" % [tex.get_width(), tex.get_height()])
		_check(tex.resource_path.ends_with("crestwood_floor_plan.png"),
			"floor plan texture comes from assets/2d/ui/crestwood_floor_plan.png")

	# --- on-plan hotspots --------------------------------------------------
	var plan_ids := ["lobby", "hallway", "kitchen", "common_room", "bathroom",
		"bedroom_1", "bedroom_2", "bedroom_3", "bedroom_4", "bedroom_5", "bedroom_6", "daniel_room"]
	for id in plan_ids:
		_check(_map.has_hotspot(id), "on-plan hotspot exists: %s" % id)
		var hb: Button = _map.get_hotspot_button(id)
		_check(hb is Button, "on-plan hotspot is a Button: %s" % id)
		if hb != null:
			_check(hb.pressed.get_connections().size() > 0, "hotspot click wired: %s" % id)
			_check(hb.get_meta("location_id", "") == id, "hotspot carries location_id meta: %s" % id)
	_check(_map.has_hotspot("landing") == _lm.LOCATIONS.has("landing"),
		"landing hotspot is shown iff LOCATIONS has landing (has=%s, LOCATIONS=%s)" % [
			str(_map.has_hotspot("landing")), str(_lm.LOCATIONS.has("landing"))])
	_check(_map.has_hotspot("landing") or _map.get_sidebar_button("landing") == null,
		"landing never leaks into the sidebar")
	_check(not _map.has_hotspot("campus"), "campus is not a plan hotspot")
	var off_plan_probe := ["campus", "courtyard", "library", "hospital", "bar", "server_room",
		"police_station", "university", "detective_room", "dorm"]
	for id in off_plan_probe:
		_check(not _map.has_hotspot(id), "off-plan id is not a plan hotspot: %s" % id)

	# --- every LOCATIONS entry is reachable, exactly once ------------------
	for id in _lm.LOCATIONS:
		var on_plan: bool = _map.has_hotspot(id)
		var in_sidebar: bool = _map.get_sidebar_button(id) != null
		_check(on_plan != in_sidebar, "location reachable exactly once (plan XOR sidebar): %s" % id)
	for id in off_plan_probe:
		var sb: Button = _map.get_sidebar_button(id)
		_check(sb is Button, "sidebar button exists for off-plan location: %s" % id)
		if sb != null:
			_check(sb.text == _lm.location_name(id),
				"sidebar uses location_name(%s) (got '%s')" % [id, sb.text])

	# --- current / visited / unvisited indications -------------------------
	_check(_map.get_current_location_id() == "lobby", "current location reported as lobby")
	_check(_map.get_location_status("lobby") == "current", "lobby hotspot status is current")
	_check(_map.get_location_status("kitchen") == "unvisited", "kitchen hotspot starts unvisited")
	_check(_map.get_location_status("campus") == "unvisited", "campus sidebar chip starts unvisited")
	var here_label: Label = _map.get_node("Panel/Root/Header/HereBadge/HereRow/HereLabel")
	_check(here_label.text.contains("HERE") and here_label.text.contains(_lm.location_name("lobby")),
		"header HERE badge names current location (got '%s')" % here_label.text)
	_check(_map.get_hotspot_button("lobby").get_node_or_null("Badge/HerePill") != null,
		"current hotspot carries a HERE pill")
	_check(_map.get_hotspot_button("kitchen").get_node_or_null("Badge/HerePill") == null,
		"non-current hotspot has no HERE pill")
	var cur_box: StyleBoxFlat = _map.get_hotspot_button("lobby").get_theme_stylebox("normal") as StyleBoxFlat
	_check(cur_box != null and cur_box.border_color.g > cur_box.border_color.r,
		"current hotspot normal style is green")
	var un_box: StyleBoxFlat = _map.get_hotspot_button("kitchen").get_theme_stylebox("normal") as StyleBoxFlat
	_check(un_box != null and un_box.border_color.r >= un_box.border_color.g,
		"unvisited hotspot normal style is grey")
	# visited styling (blue) on plan + sidebar
	_lm.visited["kitchen"] = true
	_lm.visited["campus"] = true
	_map.open()
	_check(_map.get_location_status("kitchen") == "visited", "kitchen status becomes visited")
	_check(_map.get_location_status("campus") == "visited", "campus status becomes visited")
	var vis_box: StyleBoxFlat = _map.get_hotspot_button("kitchen").get_theme_stylebox("normal") as StyleBoxFlat
	_check(vis_box != null and vis_box.border_color.b > vis_box.border_color.r,
		"visited hotspot normal style is blue")
	var camp_box: StyleBoxFlat = _map.get_sidebar_button("campus").get_theme_stylebox("normal") as StyleBoxFlat
	_check(camp_box != null and camp_box.border_color.b > camp_box.border_color.r,
		"visited sidebar chip normal style is blue")
	_check(_map.get_hotspot_button("kitchen").get_node_or_null("Badge/HerePill") == null,
		"visited hotspot has no HERE pill")

	# --- clicking a hotspot emits travel_requested and closes --------------
	_captured.clear()
	_map.get_hotspot_button("kitchen").pressed.emit()
	_check(_captured == ["kitchen"], "clicking kitchen emits travel_requested('kitchen') (got %s)" % str(_captured))
	_check(not _map.visible, "map closes after choosing a hotspot")

	# --- current hotspot does nothing --------------------------------------
	_map.open()
	_captured.clear()
	_map.get_hotspot_button("lobby").pressed.emit()
	_check(_captured.is_empty(), "clicking the current hotspot emits nothing")
	_check(_map.visible, "clicking the current hotspot leaves the map open")

	# --- sidebar reaches off-plan locations --------------------------------
	_captured.clear()
	_map.get_sidebar_button("campus").pressed.emit()
	_check(_captured == ["campus"], "sidebar campus emits travel_requested('campus') (got %s)" % str(_captured))
	_check(not _map.visible, "map closes after choosing a sidebar destination")
	_map.open()
	_captured.clear()
	_map.get_sidebar_button("dorm").pressed.emit()
	_check(_captured == ["dorm"], "sidebar dorm (whole-hall overview) is reachable from lobby")
	_check(_lm.LOCATIONS.has("campus") and _lm.LOCATIONS.has("dorm"), "expected locations exist")
	if _map.has_hotspot("landing"):
		_map.open()
		_captured.clear()
		_map.get_hotspot_button("landing").pressed.emit()
		_check(_captured == ["landing"], "clicking landing hotspot emits travel_requested('landing') (got %s)" % str(_captured))
		_check(not _map.visible, "map closes after choosing landing")

	# --- tooltips ----------------------------------------------------------
	_map.open()
	_map.get_hotspot_button("lobby").mouse_entered.emit()
	var tip_here: String = _map.get_tooltip_text()
	_check(tip_here.contains(_lm.location_name("lobby")), "tooltip names hovered lobby ('%s')" % tip_here)
	_check(tip_here.contains("[HERE]"), "tooltip marks current location [HERE] ('%s')" % tip_here)
	_map.get_hotspot_button("kitchen").mouse_entered.emit()
	var tip_kitchen: String = _map.get_tooltip_text()
	_check(tip_kitchen.contains(_lm.location_name("kitchen")), "tooltip uses location_name for kitchen ('%s')" % tip_kitchen)
	_check(tip_kitchen.contains("[Visited]"), "tooltip marks visited kitchen ('%s')" % tip_kitchen)
	var lib_btn: Button = _map.get_sidebar_button("library")
	lib_btn.mouse_entered.emit()
	var tip_lib: String = _map.get_tooltip_text()
	_check(tip_lib.contains(_lm.location_name("library")), "tooltip uses location_name for library ('%s')" % tip_lib)
	_check(tip_lib.contains("1h travel"), "tooltip shows known travel time for library ('%s')" % tip_lib)
	_check(tip_lib.contains("[Undiscovered]"), "tooltip marks library undiscovered ('%s')" % tip_lib)
	lib_btn.mouse_exited.emit()
	_check(not _map.get_tooltip_text().contains(_lm.location_name("library")), "tooltip resets after mouse exit")

	# --- off-plan current location -----------------------------------------
	_lm.current_id = "campus"
	_map.open()
	_check(_map.get_location_status("campus") == "current", "campus chip becomes current when current_id is campus")
	_check(_map.get_location_status("lobby") == "visited", "lobby hotspot is not current while at campus")
	var side_here: Label = _map.get_sidebar_button("campus").get_node_or_null("TravelTag") as Label
	_check(side_here != null and side_here.text == "HERE", "current sidebar chip carries HERE tag")
	_check(_map.get_node("Panel/Root/Header/HereBadge/HereRow/HereLabel").text.contains(_lm.location_name("campus")),
		"header HERE badge follows off-plan current location")
	_captured.clear()
	_map.get_sidebar_button("campus").pressed.emit()
	_check(_captured.is_empty() and _map.visible, "clicking current sidebar chip does nothing")
	_lm.reset()

	# --- NPC dots ----------------------------------------------------------
	_map.open()
	_check(_map.get_npc_dot_count() == 0, "no NPC dots when no location is active")
	var fake_loc := FakeLocation.new()
	var npc_sam := FakeNpc.new()
	npc_sam.current_room = "kitchen"
	npc_sam.npc_id = "sam"
	npc_sam.display_name = "Sam"
	npc_sam.profile.color = Color(0.3, 0.7, 0.95)
	var npc_alex := FakeNpc.new()
	npc_alex.current_room = "alex"  # short alias -> bedroom_1
	npc_alex.npc_id = "alex"
	npc_alex.display_name = "Alex"
	npc_alex.profile.color = Color(0.3, 0.9, 0.7)
	var npc_riley := FakeNpc.new()
	npc_riley.current_room = "common_room"
	npc_riley.npc_id = "riley"
	npc_riley.display_name = "Riley"
	fake_loc.npcs = [npc_sam, npc_alex, npc_riley]
	_map.npc_location_override = fake_loc
	_map.open()
	_check(_map.get_npc_dot_count() == 3, "three NPC dots on the plan (got %d)" % _map.get_npc_dot_count())
	var by_loc: Dictionary = _map.get_npcs_by_location()
	_check(Array(by_loc.get("kitchen", [])).has("Sam"), "Sam's dot maps to kitchen")
	_check(Array(by_loc.get("bedroom_1", [])).has("Alex"), "short room alias 'alex' maps to bedroom_1")
	_check(Array(by_loc.get("common_room", [])).has("Riley"), "Riley's dot maps to common_room")
	_map.get_hotspot_button("kitchen").mouse_entered.emit()
	_check(_map.get_tooltip_text().contains("Residents here: Sam"),
		"tooltip lists residents present ('%s')" % _map.get_tooltip_text())
	_map.npc_location_override = null
	fake_loc.queue_free()
	_map.open()
	_check(_map.get_npc_dot_count() == 0, "NPC dots clear when the source is gone")

	# --- close + rebuild hygiene -------------------------------------------
	_check(_map.visible, "map visible before close test")
	_map.get_close_button().pressed.emit()
	_check(not _map.visible, "Close Map button closes the dashboard")
	_map.open()
	_map.close()
	_check(not _map.visible, "close() hides the dashboard")
	_map.open()
	_map.open()
	_check(_map.get_hotspot_ids().size() == plan_ids.size() + (1 if _lm.LOCATIONS.has("landing") else 0),
		"reopening keeps one hotspot per available plan room (got %s)" % str(_map.get_hotspot_ids().size()))
	var hotspot_layer: Node = _map.get_node("Panel/Root/Body/MapColumn/MapFrame/MapStage/HotspotLayer")
	_check(hotspot_layer.get_child_count() == _map.get_hotspot_ids().size(),
		"no duplicate hotspot nodes after repeated open()")
	var sidebar_count: int = _map.get_sidebar_ids().size()
	_check(sidebar_count == _lm.LOCATIONS.size() - _map.get_hotspot_ids().size(),
		"sidebar holds every off-plan LOCATIONS entry (%d of %d, hotspots %d)" % [
			sidebar_count, _lm.LOCATIONS.size(), _map.get_hotspot_ids().size()])
	var side_list: Node = _map.get_node("Panel/Root/Body/Sidebar/SideVBox/SideScroll/SideList")
	_check(side_list.get_child_count() == sidebar_count, "no duplicate sidebar nodes after repeated open()")
	# leave the map open for the layout phase
	_map.close()
	_map.open()


func _run_layout_checks() -> void:
	if _map == null or not is_instance_valid(_map):
		return
	var stage: Control = _map.get_node("Panel/Root/Body/MapColumn/MapFrame/MapStage")
	_check(stage.size.x > 200.0 and stage.size.y > 150.0,
		"map stage laid out to %s" % str(stage.size))
	var stage_rect := Rect2(Vector2.ZERO, stage.size)
	var r_kitchen: Rect2 = _map.get_hotspot_rect("kitchen")
	var r_hall: Rect2 = _map.get_hotspot_rect("hallway")
	var r_bed1: Rect2 = _map.get_hotspot_rect("bedroom_1")
	var r_lobby: Rect2 = _map.get_hotspot_rect("lobby")
	var r_common: Rect2 = _map.get_hotspot_rect("common_room")
	for pair in [["kitchen", r_kitchen], ["hallway", r_hall], ["bedroom_1", r_bed1],
			["lobby", r_lobby], ["common_room", r_common], ["daniel_room", _map.get_hotspot_rect("daniel_room")],
			["bedroom_6", _map.get_hotspot_rect("bedroom_6")]]:
		var rid: String = str(pair[0])
		var rr: Rect2 = pair[1]
		_check(rr.size.x > 20.0 and rr.size.y > 20.0, "hotspot has clickable size: %s %s" % [rid, str(rr.size)])
		_check(stage_rect.encloses(rr), "hotspot lies inside map stage: %s %s" % [rid, str(rr)])
	# plan ordering: north rooms above corridor above south rooms
	_check(r_kitchen.position.y < r_hall.position.y, "kitchen sits north of corridor")
	_check(r_hall.position.y < r_bed1.position.y, "bedrooms sit south of corridor")
	_check(absf(r_hall.position.y - r_kitchen.end.y) < 6.0, "corridor directly abuts kitchen")
	_check(not r_kitchen.intersects(r_common), "kitchen and common room hotspots do not overlap")
	_check(not r_bed1.intersects(r_lobby), "bedroom_1 and lobby hotspots do not overlap")
	_check(r_hall.size.x > r_hall.size.y * 3.0, "corridor hotspot is a wide band (%s)" % str(r_hall.size))
	if _map.has_hotspot("landing"):
		var r_landing: Rect2 = _map.get_hotspot_rect("landing")
		_check(r_landing.size.x > 20.0 and r_landing.size.y > 20.0, "landing hotspot has clickable size")
		_check(stage_rect.encloses(r_landing), "landing hotspot lies inside map stage")
		_check(r_landing.position.x > r_common.position.x and r_landing.position.y < r_hall.position.y,
			"landing sits on the stairs block (north-east of the plan)")
	# sidebar chips laid out at usable width
	var sb: Button = _map.get_sidebar_button("campus")
	_check(sb != null and sb.size.x > 100.0 and sb.size.y >= 36.0,
		"sidebar chip laid out (%s)" % (str(sb.size) if sb != null else "null"))
	var plan_tex: TextureRect = _map.get_node("Panel/Root/Body/MapColumn/MapFrame/MapStage/PlanTexture")
	_check(plan_tex.texture != null and plan_tex.size.x > 200.0, "plan texture rect laid out")
	var hs_layer: Control = _map.get_node("Panel/Root/Body/MapColumn/MapFrame/MapStage/HotspotLayer")
	var kitchen_center_global: Vector2 = hs_layer.get_global_rect().position + r_kitchen.get_center()
	_check(_map.get_hotspot_button("kitchen").get_global_rect().has_point(kitchen_center_global),
		"kitchen button rect matches laid-out hotspot rect")
