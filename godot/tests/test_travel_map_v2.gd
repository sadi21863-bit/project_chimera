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
		_map.get_tab_button("world").pressed.emit()
		_frames_waited = 0
		_phase = 4
		return false
	if _phase == 4:
		_frames_waited += 1
		if _frames_waited < 2:
			return false
		_phase = 5
		return false
	if _phase == 5:
		_run_world_layout_checks()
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
	_run_world_logic_checks()


# --- Campus & Town world tab (J19+) --------------------------------------------

func _run_world_logic_checks() -> void:
	# --- tab bar -----------------------------------------------------------
	_check(_map.get_view_tab() == "floor", "default view tab is the floor plan ('floor')")
	var floor_tab: Button = _map.get_tab_button("floor")
	var world_tab: Button = _map.get_tab_button("world")
	_check(floor_tab is Button and world_tab is Button, "both view tab buttons exist")
	if floor_tab != null:
		_check(floor_tab.text == "Crestwood Hall", "floor tab labelled Crestwood Hall (got '%s')" % floor_tab.text)
		_check(floor_tab.focus_mode != Control.FOCUS_NONE, "floor tab is keyboard/gamepad focusable")
		_check(floor_tab.toggle_mode and floor_tab.button_pressed, "floor tab is the pressed toggle by default")
	if world_tab != null:
		_check(world_tab.text == "Campus & Town", "world tab labelled Campus & Town (got '%s')" % world_tab.text)
		_check(world_tab.focus_mode != Control.FOCUS_NONE, "world tab is keyboard/gamepad focusable")
		_check(world_tab.toggle_mode and not world_tab.button_pressed, "world tab starts unpressed")
		if floor_tab != null:
			_check(world_tab.focus_neighbor_left == world_tab.get_path_to(floor_tab),
				"world tab focus neighbour left points at floor tab")
			_check(floor_tab.focus_neighbor_right == floor_tab.get_path_to(world_tab),
				"floor tab focus neighbour right points at world tab")
	# --- switch to Campus & Town ------------------------------------------
	var floor_tex: Texture2D = _map.get_plan_texture()
	world_tab.pressed.emit()
	_check(_map.get_view_tab() == "world", "pressing Campus & Town switches to the world tab")
	_check(world_tab.button_pressed and not floor_tab.button_pressed, "tab toggles reflect the active world tab")
	var world_tex: Texture2D = _map.get_plan_texture()
	_check(world_tex != null and world_tex != floor_tex, "switching to world tab swaps the plate texture")
	if world_tex != null:
		_check(world_tex.get_width() == 1400 and world_tex.get_height() == 800,
			"world inset texture is 1400x800 (got %dx%d)" % [world_tex.get_width(), world_tex.get_height()])
		_check(world_tex.resource_path.ends_with("world_plan_inset.png"),
			"world inset texture comes from assets/2d/ui/world_plan_inset.png (got %s)" % world_tex.resource_path)
	var plan_tex_rect: TextureRect = _map.get_node("Panel/Root/Body/MapColumn/MapFrame/MapStage/PlanTexture")
	_check(plan_tex_rect.texture == world_tex, "map rect displays the world inset texture")
	var title_lbl: Label = _map.get_node("Panel/Root/Header/Heading/Title")
	var sub_lbl: Label = _map.get_node("Panel/Root/Header/Heading/Subtitle")
	var cap_lbl: Label = _map.get_node("Panel/Root/Body/MapColumn/ViewTabs/ViewCaption")
	_check(title_lbl.text == "Campus & Town", "header title follows world tab (got '%s')" % title_lbl.text)
	_check(sub_lbl.text.contains("WORLD INSET"), "header subtitle describes the world inset (got '%s')" % sub_lbl.text)
	_check(cap_lbl.text.contains("PLATE 02"), "view caption shows plate 02 on world tab (got '%s')" % cap_lbl.text)
	var npc_layer: Control = _map.get_node("Panel/Root/Body/MapColumn/MapFrame/MapStage/NpcLayer")
	var legend_residents: Control = _map.get_node("Panel/Root/Body/MapColumn/Footer/Legend/Residents")
	_check(not npc_layer.visible, "NPC dot layer is hidden on the world tab")
	_check(not legend_residents.visible, "Residents legend item hidden on the world tab")

	# --- world hotspots ----------------------------------------------------
	var world_ids := ["campus", "courtyard", "university", "library", "police_station",
		"server_room", "hospital", "bar", "detective_room", "lobby"]
	var hotspots: Array = _map.get_hotspot_ids()
	_check(hotspots.size() == world_ids.size(),
		"world tab has %d hotspots (got %d: %s)" % [world_ids.size(), hotspots.size(), str(hotspots)])
	for id in world_ids:
		_check(_map.has_hotspot(id), "world hotspot exists: %s" % id)
		var hb: Button = _map.get_hotspot_button(id)
		_check(hb is Button, "world hotspot is a Button: %s" % id)
		if hb != null:
			_check(hb.pressed.get_connections().size() > 0, "world hotspot click wired: %s" % id)
			_check(hb.get_meta("location_id", "") == id, "world hotspot carries location_id meta: %s" % id)
		_check(_lm.LOCATIONS.has(id), "world hotspot id exists in LocationManager.LOCATIONS: %s" % id)
	for id in ["kitchen", "hallway", "common_room", "bathroom", "bedroom_1", "bedroom_2",
			"bedroom_3", "bedroom_4", "bedroom_5", "bedroom_6", "daniel_room", "landing", "dorm"]:
		_check(not _map.has_hotspot(id), "floor-only id is not a world hotspot: %s" % id)

	# --- world sidebar: remaining LocationManager destinations -------------
	var remaining_probe := ["dorm", "kitchen", "hallway", "common_room", "bathroom",
		"bedroom_1", "bedroom_2", "bedroom_3", "bedroom_4", "bedroom_5", "bedroom_6",
		"daniel_room", "landing"]
	for id in remaining_probe:
		if _lm.LOCATIONS.has(id):
			_check(_map.get_sidebar_button(id) is Button, "world sidebar lists remaining location: %s" % id)
	for id in _lm.LOCATIONS:
		var on_map: bool = _map.has_hotspot(id)
		var in_sidebar: bool = _map.get_sidebar_button(id) != null
		_check(on_map != in_sidebar, "location reachable exactly once (world hotspot XOR sidebar): %s" % id)
	var sidebar_ids: Array = _map.get_sidebar_ids()
	_check(sidebar_ids.size() > 0, "world sidebar has destinations (got %d)" % sidebar_ids.size())
	_check(sidebar_ids.size() == _lm.LOCATIONS.size() - hotspots.size(),
		"world sidebar holds every location not on the inset (%d of %d)" % [sidebar_ids.size(), _lm.LOCATIONS.size()])
	var side_title: Label = _map.get_node("Panel/Root/Body/Sidebar/SideVBox/SideTitle")
	var side_hint: Label = _map.get_node("Panel/Root/Body/Sidebar/SideVBox/SideHint")
	_check(side_title.text.contains("HALL"), "world sidebar title labels hall interiors (got '%s')" % side_title.text)
	_check(side_hint.text.contains("HALL"), "world sidebar hint labels hall interiors (got '%s')" % side_hint.text)
	var dorm_btn: Button = _map.get_sidebar_button("dorm")
	_check(dorm_btn != null and dorm_btn.text.contains("Whole Hall"),
		"world sidebar distinguishes whole-hall dorm view (got '%s')" % (dorm_btn.text if dorm_btn != null else "null"))

	# --- status styling / HERE badge on the world tab ----------------------
	_lm.current_id = "campus"
	_lm.visited["library"] = true
	_map.open()
	_check(_map.get_view_tab() == "floor", "open() resets to the floor-plan tab")
	_map.get_tab_button("world").pressed.emit()
	_check(_map.get_current_location_id() == "campus", "world tab reports current location campus")
	_check(_map.get_location_status("campus") == "current", "campus world hotspot is current")
	_check(_map.get_location_status("library") == "visited", "library world hotspot is visited")
	_check(_map.get_location_status("lobby") == "visited", "lobby world hotspot is visited when not current")
	_check(_map.get_location_status("hospital") == "unvisited", "hospital world hotspot is unvisited")
	_check(_map.get_hotspot_button("campus").get_node_or_null("Badge/HerePill") != null,
		"current world hotspot carries a HERE pill")
	_check(_map.get_hotspot_button("hospital").get_node_or_null("Badge/HerePill") == null,
		"non-current world hotspot has no HERE pill")
	var cur_box: StyleBoxFlat = _map.get_hotspot_button("campus").get_theme_stylebox("normal") as StyleBoxFlat
	_check(cur_box != null and cur_box.border_color.g > cur_box.border_color.r,
		"current world hotspot normal style is green")
	var vis_box: StyleBoxFlat = _map.get_hotspot_button("library").get_theme_stylebox("normal") as StyleBoxFlat
	_check(vis_box != null and vis_box.border_color.b > vis_box.border_color.r,
		"visited world hotspot normal style is blue")
	var un_box: StyleBoxFlat = _map.get_hotspot_button("hospital").get_theme_stylebox("normal") as StyleBoxFlat
	_check(un_box != null and un_box.border_color.r >= un_box.border_color.g,
		"unvisited world hotspot normal style is grey")
	_check(_map.get_hotspot_button("campus").tooltip_text.contains(_lm.location_name("campus")),
		"world hotspot tooltip_text built from _build_tooltip")
	_check(_map.get_hotspot_button("hospital").tooltip_text.contains("2h travel"),
		"world hotspot tooltip_text carries travel hours (got '%s')" % _map.get_hotspot_button("hospital").tooltip_text)

	# --- tooltips on the world tab ----------------------------------------
	_map.get_hotspot_button("campus").mouse_entered.emit()
	var tip_campus: String = _map.get_tooltip_text()
	_check(tip_campus.contains(_lm.location_name("campus")), "world tooltip names campus ('%s')" % tip_campus)
	_check(tip_campus.contains("[HERE]"), "world tooltip marks campus [HERE] ('%s')" % tip_campus)
	_map.get_hotspot_button("hospital").mouse_entered.emit()
	var tip_hosp: String = _map.get_tooltip_text()
	_check(tip_hosp.contains(_lm.location_name("hospital")), "world tooltip names hospital ('%s')" % tip_hosp)
	_check(tip_hosp.contains("[Undiscovered]") and tip_hosp.contains("2h travel"),
		"world tooltip marks hospital undiscovered with travel time ('%s')" % tip_hosp)
	_map.get_hotspot_button("hospital").mouse_exited.emit()
	_check(not _map.get_tooltip_text().contains(_lm.location_name("hospital")), "world tooltip resets after mouse exit")

	# --- current world hotspot does nothing --------------------------------
	_captured.clear()
	_map.get_hotspot_button("campus").pressed.emit()
	_check(_captured.is_empty(), "clicking the current world hotspot emits nothing")
	_check(_map.visible, "clicking the current world hotspot leaves the map open")

	# --- pressing University emits travel_requested('university') ---------
	_captured.clear()
	_map.get_hotspot_button("university").pressed.emit()
	_check(_captured == ["university"], "clicking world University emits travel_requested('university') (got %s)" % str(_captured))
	_check(not _map.visible, "map closes after choosing a world hotspot")

	# --- reopening defaults back to the floor plan -------------------------
	_map.open()
	_check(_map.get_view_tab() == "floor", "reopening after a world choice opens on the floor-plan tab")
	_check(_map.get_plan_texture() == floor_tex, "reopening restores the floor-plan texture")
	_check(_map.has_hotspot("kitchen") and not _map.has_hotspot("campus"),
		"reopening restores floor-plan hotspots only")

	# --- Crestwood Hall exterior -> lobby ----------------------------------
	_lm.current_id = "campus"
	_map.open()
	_map.get_tab_button("world").pressed.emit()
	_captured.clear()
	var crest_btn: Button = _map.get_hotspot_button("lobby")
	_check(crest_btn != null, "Crestwood Hall exterior hotspot present while at campus")
	if crest_btn != null:
		crest_btn.pressed.emit()
	_check(_captured == ["lobby"], "clicking Crestwood Hall exterior emits travel_requested('lobby') (got %s)" % str(_captured))
	_check(not _map.visible, "map closes after choosing Crestwood Hall exterior")

	# --- switching back restores the floor-plan view + NPC dots ------------
	_lm.reset()
	_map.open()
	var floor_ids_before: Array = _map.get_hotspot_ids()
	_map.get_tab_button("world").pressed.emit()
	_map.get_tab_button("floor").pressed.emit()
	_check(_map.get_view_tab() == "floor", "pressing Crestwood Hall returns to the floor tab")
	_check(floor_tab.button_pressed and not world_tab.button_pressed, "tab toggles restore floor pressed")
	var restored_tex: Texture2D = _map.get_plan_texture()
	_check(restored_tex == floor_tex and restored_tex.resource_path.ends_with("crestwood_floor_plan.png"),
		"switching back restores the floor plan texture")
	var restored_ids: Array = _map.get_hotspot_ids()
	_check(restored_ids.size() == floor_ids_before.size(), "switching back restores the floor-plan hotspot count")
	for id in floor_ids_before:
		_check(_map.has_hotspot(id), "floor-plan hotspot restored: %s" % id)
	_check(not _map.has_hotspot("campus") and _map.get_sidebar_button("campus") is Button,
		"world ids return to the floor-plan sidebar after switching back")
	_check(npc_layer.visible and legend_residents.visible, "NPC layer + Residents legend restored on floor tab")
	_check(title_lbl.text == "Crestwood Hall", "header title restored to Crestwood Hall (got '%s')" % title_lbl.text)
	# tooltip resets when switching tabs
	_map.get_tab_button("world").pressed.emit()
	_map.get_hotspot_button("campus").mouse_entered.emit()
	_check(_map.get_tooltip_text().contains(_lm.location_name("campus")), "world tooltip follows hover before tab switch")
	_map.get_tab_button("floor").pressed.emit()
	_check(not _map.get_tooltip_text().contains(_lm.location_name("campus")), "switching tabs resets the tooltip")
	# NPC dots survive a world round-trip
	var fake_loc := FakeLocation.new()
	var npc_sam := FakeNpc.new()
	npc_sam.current_room = "kitchen"
	npc_sam.npc_id = "sam"
	npc_sam.display_name = "Sam"
	fake_loc.npcs = [npc_sam]
	_map.npc_location_override = fake_loc
	_map.open()
	_check(_map.get_npc_dot_count() == 1, "floor-plan NPC dots present before world switch")
	_map.get_tab_button("world").pressed.emit()
	_check(not npc_layer.visible, "NPC dots hidden on the world tab")
	_map.get_tab_button("floor").pressed.emit()
	_check(_map.get_npc_dot_count() == 1 and npc_layer.visible,
		"NPC dots preserved on return to the floor-plan tab")
	_check(_map.has_hotspot("kitchen") and _map.get_hotspot_rect("kitchen").size.x > 0.0,
		"floor hotspot rect available after NPC round trip")
	_map.npc_location_override = null
	fake_loc.queue_free()
	_lm.reset()
	_map.open()


func _run_layout_checks() -> void:
	if _map == null or not is_instance_valid(_map):
		return
	var stage: Control = _map.get_node("Panel/Root/Body/MapColumn/MapFrame/MapStage")
	_check(stage.size.x > 200.0 and stage.size.y > 150.0,
		"map stage laid out to %s" % str(stage.size))
	_check_tabs_geometry()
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


func _check_tabs_geometry() -> void:
	# Tab bar sits inside the map column above the map frame, clear of the
	# header, footer and sidebar.
	var tabs_node: Control = _map.get_node("Panel/Root/Body/MapColumn/ViewTabs")
	var map_frame: Control = _map.get_node("Panel/Root/Body/MapColumn/MapFrame")
	var footer: Control = _map.get_node("Panel/Root/Body/MapColumn/Footer")
	var sidebar: Control = _map.get_node("Panel/Root/Body/Sidebar")
	var header: Control = _map.get_node("Panel/Root/Header")
	var tabs_rect: Rect2 = tabs_node.get_global_rect()
	var frame_rect: Rect2 = map_frame.get_global_rect()
	var footer_rect: Rect2 = footer.get_global_rect()
	var side_rect: Rect2 = sidebar.get_global_rect()
	var header_rect: Rect2 = header.get_global_rect()
	_check(tabs_rect.size.x > 200.0 and tabs_rect.size.y > 20.0, "tab bar laid out at usable size (%s)" % str(tabs_rect.size))
	_check(tabs_rect.end.y <= frame_rect.position.y + 1.0,
		"tab bar sits above the map frame (tabs bottom %.1f, frame top %.1f)" % [tabs_rect.end.y, frame_rect.position.y])
	_check(tabs_rect.position.y >= header_rect.end.y - 1.0, "tab bar sits below the header")
	_check(tabs_rect.end.x <= side_rect.position.x + 1.0, "tab bar stays left of the sidebar")
	_check(frame_rect.end.y <= footer_rect.position.y + 1.0, "map frame sits above the footer")
	var floor_tab_rect: Rect2 = _map.get_tab_button("floor").get_global_rect()
	var world_tab_rect: Rect2 = _map.get_tab_button("world").get_global_rect()
	_check(floor_tab_rect.size.x >= 120.0 and world_tab_rect.size.x >= 120.0,
		"both tab buttons have usable hit areas (%s, %s)" % [str(floor_tab_rect.size), str(world_tab_rect.size)])
	_check(not floor_tab_rect.intersects(world_tab_rect), "tab buttons do not overlap")
	_check(tabs_rect.encloses(floor_tab_rect) and tabs_rect.encloses(world_tab_rect), "tab buttons stay inside the tab bar")


func _run_world_layout_checks() -> void:
	if _map == null or not is_instance_valid(_map):
		return
	_check(_map.get_view_tab() == "world", "world tab active for the world layout phase")
	var stage: Control = _map.get_node("Panel/Root/Body/MapColumn/MapFrame/MapStage")
	_check(stage.size.x > 200.0 and stage.size.y > 150.0, "world map stage laid out to %s" % str(stage.size))
	_check_tabs_geometry()
	var stage_rect := Rect2(Vector2.ZERO, stage.size)
	var world_ids := ["campus", "courtyard", "lobby", "university", "library", "server_room",
		"police_station", "hospital", "bar", "detective_room"]
	var rects := {}
	for id in world_ids:
		var rr: Rect2 = _map.get_hotspot_rect(id)
		rects[id] = rr
		_check(rr.size.x > 16.0 and rr.size.y > 12.0, "world hotspot has clickable size: %s %s" % [id, str(rr.size)])
		_check(stage_rect.encloses(rr), "world hotspot lies inside map stage: %s %s" % [id, str(rr)])
		var btn: Button = _map.get_hotspot_button(id)
		_check(btn != null and btn.size == rr.size and btn.position == rr.position,
			"world hotspot button matches reported rect: %s" % id)
	# no world hotspot overlaps another
	var keys: Array = rects.keys()
	for i in range(keys.size()):
		for j in range(i + 1, keys.size()):
			var a: Rect2 = rects[keys[i]]
			var b: Rect2 = rects[keys[j]]
			_check(not a.intersects(b), "world hotspots do not overlap: %s vs %s" % [keys[i], keys[j]])
	# relative geography matches docs/world-map-plan.json
	_check(rects["university"].position.x < rects["lobby"].position.x, "university west of Crestwood Hall")
	_check(rects["university"].end.y <= rects["campus"].position.y, "university north of the campus quad hotspot")
	_check(rects["library"].position.x < rects["university"].position.x, "library west of university")
	_check(rects["library"].position.y > rects["university"].position.y, "library south of university")
	_check(rects["server_room"].position.x > rects["university"].position.x and rects["server_room"].position.x < rects["lobby"].position.x,
		"computing annex sits between university and Crestwood Hall in x")
	_check(rects["server_room"].end.y <= rects["campus"].position.y, "computing annex north of the quad hotspot")
	_check(rects["police_station"].position.y > rects["library"].position.y, "police station south of library")
	_check(rects["campus"].position.x > rects["police_station"].end.x, "campus quad hotspot east of police station")
	_check(rects["campus"].end.x <= rects["lobby"].position.x, "campus quad hotspot west of Crestwood Hall")
	_check(rects["courtyard"].position.x > rects["lobby"].end.x, "courtyard east of every campus building")
	_check(rects["lobby"].position.y >= rects["university"].end.y, "Crestwood Hall south of university")
	_check(rects["hospital"].position.x > rects["courtyard"].end.x, "hospital east of courtyard")
	_check(rects["hospital"].position.x < rects["bar"].position.x and rects["bar"].position.x < rects["detective_room"].position.x,
		"Old Town plots run hospital -> bar -> Ivy Court west to east")
	_check(absf(rects["hospital"].position.y - rects["bar"].position.y) < rects["bar"].size.y
		and absf(rects["bar"].position.y - rects["detective_room"].position.y) < rects["detective_room"].size.y,
		"Old Town plots share the north row along Wharf Street")
	_check(rects["courtyard"].size.x > rects["courtyard"].size.y, "courtyard hotspot is a wide garden rect")
	_check(rects["campus"].size.x > 20.0 and rects["campus"].size.y > 20.0, "campus quad hotspot is comfortably clickable")
	# geometry contract: world px -> plate px -> fitted stage px
	var plate_scale: float = 1320.0 / 3800.0
	var stage_k: float = minf(stage.size.x / 1400.0, stage.size.y / 800.0)
	var fitted := Rect2((stage.size - Vector2(1400.0, 800.0) * stage_k) * 0.5, Vector2(1400.0, 800.0) * stage_k)
	_check(_map.world_to_plate(Vector2(800.0, 444.0)).distance_to(Vector2(40.0, 172.0) + Vector2(800.0, 444.0) * plate_scale) < 0.001,
		"world_to_plate implements the shared origin+scale contract")
	_check(_map.world_rect_to_plate(Rect2(800, 444, 324, 134)).size.is_equal_approx(Vector2(324.0, 134.0) * plate_scale),
		"world_rect_to_plate scales footprints by the shared contract")
	var expected_tl: Vector2 = fitted.position + (Vector2(40.0, 172.0) + Vector2(800.0, 444.0) * plate_scale) * stage_k
	var lobby_rect: Rect2 = rects["lobby"]
	_check(lobby_rect.position.distance_to(expected_tl + Vector2(1.5, 1.5)) < 2.0,
		"Crestwood Hall hotspot follows the world->plate contract (got %s, expected ~%s)" % [
			str(lobby_rect.position), str(expected_tl + Vector2(1.5, 1.5))])
	var exp_w: float = 324.0 * plate_scale * stage_k
	var exp_h: float = 134.0 * plate_scale * stage_k
	_check(absf(lobby_rect.size.x - (exp_w - 3.0)) < 1.0 and absf(lobby_rect.size.y - (exp_h - 3.0)) < 1.0,
		"Crestwood Hall hotspot size matches mapped footprint (%s vs %.1fx%.1f)" % [str(lobby_rect.size), exp_w - 3.0, exp_h - 3.0])
	# every world hotspot's centre maps back to its plan rect centre in world px
	var spots: Dictionary = _map.get_script().get_script_constant_map()["WORLD_SPOTS"]
	for id in world_ids:
		var rr: Rect2 = rects[id]
		var center_stage: Vector2 = rr.position + rr.size * 0.5
		var center_plate: Vector2 = (center_stage - fitted.position) / stage_k
		var world_rect: Rect2 = spots[id]["rect"]
		var expected_plate: Vector2 = Vector2(40.0, 172.0) + world_rect.get_center() * plate_scale
		_check(center_plate.distance_to(expected_plate) < 1.5,
			"world hotspot centre maps back to its plan rect: %s (%.1f,%.1f vs %.1f,%.1f)" % [
				id, center_plate.x, center_plate.y, expected_plate.x, expected_plate.y])
	# sidebar chips laid out at usable width on the world tab
	var side_btn: Button = _map.get_sidebar_button("dorm")
	_check(side_btn != null and side_btn.size.x > 100.0 and side_btn.size.y >= 36.0,
		"world sidebar chip laid out (%s)" % (str(side_btn.size) if side_btn != null else "null"))
	var plan_tex_rect: TextureRect = _map.get_node("Panel/Root/Body/MapColumn/MapFrame/MapStage/PlanTexture")
	_check(plan_tex_rect.texture != null and plan_tex_rect.size.x > 200.0, "world plate texture rect laid out")
	var hs_layer: Control = _map.get_node("Panel/Root/Body/MapColumn/MapFrame/MapStage/HotspotLayer")
	var uni_center_global: Vector2 = hs_layer.get_global_rect().position + rects["university"].get_center()
	_check(_map.get_hotspot_button("university").get_global_rect().has_point(uni_center_global),
		"university button rect matches laid-out hotspot rect")
