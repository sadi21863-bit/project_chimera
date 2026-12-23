extends Node2D

enum Mode { PLAY, OBSERVER }

var mode: Mode = Mode.PLAY

@onready var _host: Node2D = $LocationHost
@onready var _outdoor_host: Node2D = $OutdoorWorldHost
@onready var _camera: Camera2D = $Camera2D
@onready var _observer: Control = $UI/ObserverPanel
@onready var _day_night: CanvasModulate = $DayNightModulate
@onready var _prompt: CanvasLayer = $UI/InteractionPrompt
@onready var _story: CanvasLayer = $UI/StoryScreen
@onready var _case_panel: CanvasLayer = $UI/CasePanel
@onready var _interrogation = $UI/InterrogationPanel
@onready var _settings: CanvasLayer = $UI/SettingsScreen
@onready var _search_panel: CanvasLayer = $UI/SearchPanel
@onready var _travel_map: CanvasLayer = $UI/TravelMap
@onready var _cinematic: CanvasLayer = $UI/OpeningCinematic
@onready var _notebook: CanvasLayer = $UI/NotebookPanel
@onready var _evidence_board: CanvasLayer = $UI/EvidenceBoard
@onready var _npc_relationships: CanvasLayer = $UI/NPCRelationshipPanel
@onready var _quit_case_btn: CanvasLayer = $UI/QuitCaseButton
@onready var _investigation_hud: CanvasLayer = $UI/InvestigationHUD
@onready var _dialogue: CanvasLayer = $UI/DialoguePanel
@onready var _accuse_reveal: CanvasLayer = $UI/AccusationReveal

const CAMERA_SPEED := 300.0
const ZOOM_MIN := 0.5
# Cap high enough that a ~190x160 bedroom can auto-fit the viewport (old 2.0 cap
# left small rooms filling only ~1/3 of the screen).
const ZOOM_MAX := 6.0
const ZOOM_FIT_PADDING := 0.85
## Target on-screen character height from the research notes ("characters display
## around 96 px high"). Cast sprites are Blender-rendered 96 px true-iso cells
## (J21 character_factory) with the feet ~40 px below cell centre, scaled per
## location against the fitted zoom so every room reads at this apparent size.
const CHARACTER_APPARENT_PX := 96.0
const CHARACTER_SOURCE_PX := 96.0
const CHARACTER_FEET_OFFSET_PX := 40.0
const OUTDOOR_WORLD_SCENE := preload("res://scenes/locations/outdoor_world.tscn")
const FreeTextRouter = preload("res://scripts/interrogation/free_text_router.gd")
const OUTDOOR_ENTRY_POSITIONS := {
	"dorm": Vector2(962.0, 590.0),
	"lobby": Vector2(962.0, 590.0),
	"university": Vector2(437.0, 200.0),
	"police_station": Vector2(437.0, 590.0),
}

var _dragging := false
var _drag_start := Vector2.ZERO
var _location = null
var _outdoor_world: Node2D = null
var _active_location_id := ""
var _outdoor_return_positions: Dictionary = {}

## Test seam for the free-text path: when set, the AI client used by `_on_free_text` is this
## node instead of the AIClient autoload. It only has to expose the public
## `request_decision(npc_id, context, callback)` contract, so tests can observe the routing
## without a server, a model, or the NobodyWho extension.
var ai_client_override: Node = null


func _ready() -> void:
	Scheduler.time_changed.connect(_update_day_night)
	_update_day_night(Scheduler.get_hour(), 0, Scheduler.game_day)
	LocationManager.location_changing.connect(_on_location_changing)
	_load_location(LocationManager.current_id)
	EventLog.log_action("Crestwood Hall simulation started", "system")
	_story.choice_made.connect(_on_choice_made)
	_story.settings_requested.connect(_settings.open)
	_story.new_game_requested.connect(_on_new_game)
	_story.quit_case_requested.connect(_on_quit_case_requested)
	_case_panel.accuse_requested.connect(_on_accuse_requested)
	GameFlow.phase_changed.connect(_on_phase_changed)
	_case_panel.set_open(false)
	_interrogation.free_text_submitted.connect(_on_free_text)
	_interrogation.confess_triggered.connect(_on_confess_triggered)
	_travel_map.travel_requested.connect(func(d):
		Effects.fade_transition(func(): LocationManager.travel(d))
	)
	_search_panel.action_selected.connect(_on_search_action_selected)
	_dialogue.finished.connect(_on_dialogue_finished)
	_accuse_reveal.confirmed.connect(_on_accuse_confirmed)
	_accuse_reveal.cancelled.connect(_on_accuse_cancelled)
	_cinematic.cinematic_finished.connect(_on_cinematic_finished)
	Investigation.clue_discovered.connect(func(_c): Tutorial.on_clue_found())
	Investigation.clue_discovered.connect(_on_clue_discovered)
	Scheduler.time_changed.connect(func(_h, _m, _d): Tutorial.on_day_passed())
	Effects.set_camera(_camera)
	_quit_case_btn.get_node("Panel/Button").pressed.connect(_on_quit_case_pressed)
	if GameFlow.phase == GameFlow.Phase.CHOICE:
		_cinematic.start_cinematic()
	else:
		_on_phase_changed(GameFlow.phase)


func _on_location_changing(id: String) -> void:
	var previous_id := _active_location_id
	_active_location_id = id
	_activate_location(id, previous_id)


func _load_location(id: String) -> void:
	_active_location_id = id
	_activate_location(id, "")


func _activate_location(id: String, previous_id: String) -> void:
	if LocationManager.is_outdoor(id):
		_activate_outdoor(id, previous_id)
	else:
		_activate_interior(id)


func _activate_outdoor(id: String, previous_id: String) -> void:
	var was_outdoor: bool = _outdoor_world != null and _location == _outdoor_world
	var restore_position: Variant = _outdoor_return_positions.get(previous_id, null)
	if restore_position == null:
		restore_position = OUTDOOR_ENTRY_POSITIONS.get(previous_id, null)
	if _outdoor_world == null:
		_outdoor_world = OUTDOOR_WORLD_SCENE.instantiate()
		_outdoor_host.add_child(_outdoor_world)
	else:
		_outdoor_world.set_active(true)
	_outdoor_world.set_logical_area(id)
	if was_outdoor:
		# Moving campus <-> courtyard via travel must actually move the detective
		# to that area's spawn; previously the early return left them on campus.
		if previous_id != id:
			_outdoor_world.move_detective_to_area(id)
		return
	# The saved door position / OUTDOOR_ENTRY_POSITIONS are campus-space
	# coordinates, so only restore a saved outdoor position when it actually
	# lies inside the destination area; otherwise land at the door that leads
	# to the interior we just left (or the area's own spawn for the courtyard).
	var area_bounds := Rect2(0, 0, 1400, 900) if id == "campus" else Rect2(1400, 0, 1280, 720)
	if restore_position is Vector2 and area_bounds.has_point(restore_position):
		_outdoor_world.set_detective_position(restore_position)
	else:
		var entry: Variant = OUTDOOR_ENTRY_POSITIONS.get(previous_id, null)
		if id == "campus" and entry is Vector2:
			_outdoor_world.set_detective_position(entry)
		else:
			_outdoor_world.move_detective_to_area(id)
	if _location != null and _location != _outdoor_world:
		SFXHelper.travel()
		_location.queue_free()
		_location = null
	_location = _outdoor_world
	_bind_location(_location)
	_configure_outdoor_camera()
	set_mode(Mode.PLAY)


func _activate_interior(id: String) -> void:
	if _outdoor_world != null:
		_outdoor_world.set_active(false)
		if _location == _outdoor_world:
			_outdoor_return_positions[id] = _outdoor_world.get_detective_position()
			_location = null
	if _location != null:
		SFXHelper.travel()
		_location.queue_free()
		_location = null
	var scene: PackedScene = load(LocationManager.location_scene(id))
	if scene == null:
		push_error("Could not load location scene: %s" % id)
		return
	_location = scene.instantiate()
	_host.add_child(_location)
	_bind_location(_location)
	_fit_camera_to_location(_location)


func _configure_outdoor_camera() -> void:
	if _outdoor_world == null:
		return
	var bounds: Rect2 = _outdoor_world.get_world_bounds()
	_camera.limit_left = int(bounds.position.x)
	_camera.limit_top = int(bounds.position.y)
	_camera.limit_right = int(bounds.end.x)
	_camera.limit_bottom = int(bounds.end.y)
	_camera.zoom = Vector2.ONE
	# The outdoor world always plays at zoom 1.0, so this keeps the character at the
	# same apparent height as every fitted interior instead of inheriting whatever the
	# previous room set on a different detective instance.
	_scale_detective_to_view(_outdoor_world, 1.0)


## Zoom both cameras so the room's floor fills most of the viewport. Small dorm
## bedrooms (~190x160) otherwise read as tiny islands of floor on a 1152x648 screen.
func _fit_camera_to_location(loc: Node2D) -> void:
	var rect := _location_floor_rect(loc)
	if rect.size.x < 1.0 or rect.size.y < 1.0:
		return
	var vp := get_viewport().get_visible_rect().size
	var fit := minf(vp.x / rect.size.x, vp.y / rect.size.y) * ZOOM_FIT_PADDING
	fit = clampf(fit, ZOOM_MIN, ZOOM_MAX)
	var z := Vector2(fit, fit)
	if loc.detective != null:
		var cam := loc.detective.get_node_or_null("Camera2D") as Camera2D
		if cam != null:
			cam.zoom = z
	_scale_detective_to_view(loc, fit)
	_camera.zoom = z
	_camera.position = rect.get_center()


## One baked sprite size cannot be right for every room: the same 32 px frame is
## ~82 px apparent in the hall (zoom 0.85) but ~367 px in a bedroom (zoom 3.8),
## where it would stand taller than the furniture. The research notes call for a
## constant APPARENT height — "characters display around 96 px high"
## (docs/visual_redesign_research.md) — so the sprite is scaled against the fitted
## zoom instead. Collision is untouched: this only sets the visual node's scale.
func _scale_detective_to_view(loc: Node2D, zoom: float) -> void:
	if loc.detective == null:
		return
	var sprite: Node2D = loc.detective.get_node_or_null("Sprite") as Node2D
	if sprite == null:
		return
	# The Crestwood Hall building plate is drawn at ~38 px per metre (a 1.7 m
	# character is ~60 px there), unlike the zoomed room views which use 96 px.
	var apparent := CHARACTER_APPARENT_PX
	if _active_location_id == "dorm":
		apparent = 64.0
	var s := apparent / (CHARACTER_SOURCE_PX * maxf(zoom, 0.01))
	sprite.scale = Vector2(s, s)
	# Centered sprite: keep the frame's feet (40 px below cell centre) on the body
	# origin whatever the scale.
	sprite.position = Vector2(0.0, -CHARACTER_FEET_OFFSET_PX * s)


func _location_floor_rect(loc: Node2D) -> Rect2:
	# Prefer the walled enclosure when present: Floor/Grass tilemaps often spill
	# past the walls (stray tiles), which under-zooms small rooms.
	var walls := loc.get_node_or_null("Walls")
	if walls != null:
		var rect := Rect2()
		var first := true
		for child in walls.get_children():
			if child is Control:
				var r := (child as Control).get_global_rect()
				rect = r if first else rect.merge(r)
				first = false
		if not first:
			return rect
	for node_name in ["Floor", "GrassLayer", "TileBase"]:
		var floor_node := loc.get_node_or_null(node_name)
		if floor_node is TileMapLayer:
			var layer := floor_node as TileMapLayer
			var used := layer.get_used_rect()
			if used.size.x > 0 and used.size.y > 0:
				var tile := Vector2i(16, 16)
				if layer.tile_set != null:
					tile = layer.tile_set.tile_size
				var local_rect := Rect2(
					Vector2(used.position * tile),
					Vector2(used.size * tile)
				)
				return layer.get_global_transform() * local_rect
		elif floor_node != null:
			# crestwood_hall: Floor is a Node2D wrapping TileBase.
			var nested := floor_node.get_node_or_null("TileBase")
			if nested is TileMapLayer:
				var layer2 := nested as TileMapLayer
				var used2 := layer2.get_used_rect()
				if used2.size.x > 0 and used2.size.y > 0:
					var tile2 := Vector2i(16, 16)
					if layer2.tile_set != null:
						tile2 = layer2.tile_set.tile_size
					return layer2.get_global_transform() * Rect2(
						Vector2(used2.position * tile2),
						Vector2(used2.size * tile2)
					)
	return Rect2()


func _bind_location(loc: Node2D) -> void:
	if loc.detective != null:
		_prompt.bind(loc.detective.get_node("Interactor"))
	set_mode(Mode.PLAY)
	_observer.bind_npcs(loc.npcs)
	for npc in loc.npcs:
		var area: Area2D = npc.get_node("ClickArea")
		area.input_pickable = true
		if not area.input_event.is_connected(_on_npc_input):
			area.input_event.connect(_on_npc_input.bind(npc))
		for ch in npc.get_children():
			if ch is NpcInteractable:
				if not ch.talk_requested.is_connected(_on_talk_requested):
					ch.talk_requested.connect(_on_talk_requested)
				if not ch.talk_requested.is_connected(_on_npc_approached):
					ch.talk_requested.connect(_on_npc_approached)
	for node in _walk_nodes(loc):
		if node is SearchPoint:
			if not node.search_requested.is_connected(_on_search_requested):
				node.search_requested.connect(_on_search_requested)
		elif node is RestPoint:
			if not node.rest_requested.is_connected(_on_rest_requested):
				node.rest_requested.connect(_on_rest_requested)
		elif node is DoorTrigger:
			if not node.door_triggered.is_connected(_on_door_triggered):
				node.door_triggered.connect(_on_door_triggered)


func _walk_nodes(root: Node) -> Array[Node]:
	var nodes: Array[Node] = []
	for child in root.get_children():
		nodes.append(child)
		nodes.append_array(_walk_nodes(child))
	return nodes


func _on_npc_approached(_suspect_id: String) -> void:
	Tutorial.on_npc_approached()


func _on_door_triggered(dest_id: String) -> void:
	Effects.fade_transition(func(): LocationManager.travel(dest_id))


func _process(delta: float) -> void:
	if mode == Mode.OBSERVER:
		_pan_camera(delta)


func _pan_camera(delta: float) -> void:
	var dir := Vector2.ZERO
	if Input.is_action_pressed("camera_pan_up"):
		dir.y -= 1
	if Input.is_action_pressed("camera_pan_down"):
		dir.y += 1
	if Input.is_action_pressed("camera_pan_left"):
		dir.x -= 1
	if Input.is_action_pressed("camera_pan_right"):
		dir.x += 1
	if dir != Vector2.ZERO:
		_camera.position += dir.normalized() * CAMERA_SPEED * delta


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("toggle_mode"):
		set_mode(_next_mode(mode) as Mode)
		return
	if event.is_action_pressed("toggle_case") and GameFlow.phase == GameFlow.Phase.INVESTIGATION:
		_case_panel.refresh(CaseFile)
		_case_panel.set_open(not _case_panel.visible)
		return
	if event.is_action_pressed("toggle_map") and GameFlow.phase == GameFlow.Phase.INVESTIGATION:
		_travel_map.open()
		return
	if event.is_action_pressed("toggle_notebook") and GameFlow.phase == GameFlow.Phase.INVESTIGATION:
		_notebook.set_open(not _notebook.visible)
		return
	if event.is_action_pressed("toggle_board") and GameFlow.phase == GameFlow.Phase.INVESTIGATION:
		_evidence_board.set_open(not _evidence_board.visible)
		return
	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP and event.pressed:
			_zoom_active_camera(1.1)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN and event.pressed:
			_zoom_active_camera(1.0 / 1.1)
		elif event.button_index == MOUSE_BUTTON_MIDDLE:
			_dragging = event.pressed
			_drag_start = event.position


func _zoom_active_camera(factor: float) -> void:
	# Zooms whichever Camera2D the viewport is actually showing — the detective's own camera in
	# PLAY mode, or this scene's free-fly Camera2D in OBSERVER mode — not always the latter, so
	# zoom works during normal play, not just the separate spectator mode.
	var cam := get_viewport().get_camera_2d()
	if cam == null:
		return
	cam.zoom = (cam.zoom * factor).clamp(Vector2(ZOOM_MIN, ZOOM_MIN), Vector2(ZOOM_MAX, ZOOM_MAX))


func _input(event: InputEvent) -> void:
	if _dragging and event is InputEventMouseMotion:
		_camera.position -= event.relative / _camera.zoom


func _update_day_night(hour: float, _m: int, _d: int) -> void:
	var phase := hour / 24.0
	var day_color := Color(1.0, 1.0, 1.0)
	var night_color := Color(0.35, 0.4, 0.65)
	var dawn_dusk := Color(1.0, 0.75, 0.55)
	var t := phase
	var color: Color
	if t < 0.25:
		color = night_color.lerp(dawn_dusk, t / 0.25)
	elif t < 0.5:
		color = dawn_dusk.lerp(day_color, (t - 0.25) / 0.25)
	elif t < 0.75:
		color = day_color.lerp(dawn_dusk, (t - 0.5) / 0.25)
	else:
		color = dawn_dusk.lerp(night_color, (t - 0.75) / 0.25)

	# Reduce day/night effect for indoor locations (they have artificial lighting)
	if _is_indoor(LocationManager.current_id):
		color = Color(1.0, 1.0, 1.0).lerp(color, 0.3)

	_day_night.color = color


func _is_indoor(loc_id: String) -> bool:
	match loc_id:
		"lobby", "dorm", "hallway", "landing", "kitchen", "common_room", "bathroom":
			return true
		"bedroom_1", "bedroom_2", "bedroom_3", "bedroom_4", "bedroom_5", "bedroom_6":
			return true
		"daniel_room", "detective_room", "police_station", "university":
			return true
		"server_room", "library", "hospital", "bar":
			return true
		_:
			return false


static func _next_mode(m: int) -> int:
	return Mode.OBSERVER if m == Mode.PLAY else Mode.PLAY


func set_mode(m: Mode) -> void:
	mode = m
	var playing := m == Mode.PLAY
	if _location != null and _location.detective != null:
		_location.detective.set_control_enabled(playing)  # makes the detective camera current in PLAY
	_camera.enabled = not playing  # the free observer camera is only active in OBSERVER mode
	if not playing:
		_camera.make_current()
	_observer.visible = not playing
	EventLog.log_action("Mode: %s" % ("PLAY (detective)" if playing else "OBSERVER"), "system")


func _on_npc_input(_viewport: Node, event: InputEvent, _shape_idx: int, npc: DormNpc) -> void:
	if mode != Mode.OBSERVER:
		return
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		_observer.select_npc(npc)


func _on_choice_made(is_murder: bool) -> void:
	if is_murder:
		GameFlow.choose_murder()
	else:
		GameFlow.choose_accident()


func _on_accuse_requested(suspect_id: String) -> void:
	# Asset-pass flow: preview the case on the reveal screen first; nothing is
	# committed until the player confirms there (confirmed signal).
	var preview := _preview_accusation(suspect_id)
	_accuse_reveal.open(suspect_id, preview)


## Read-only preview of what accuse() would decide — no standing fallout,
## no resolution, safe to show before the player commits.
func _preview_accusation(suspect_id: String) -> Dictionary:
	if not CaseData.SUSPECTS.has(suspect_id):
		return {"accepted": false, "ending_id": "", "strength": 0.0, "threshold": 0}
	var threshold: int = int(CaseData.SUSPECTS[suspect_id]["threshold"])
	var strength: float = CaseFile.quality_strength(suspect_id)
	var accepted: bool = CaseFile.can_accuse(suspect_id)
	var ending_id := ""
	if accepted:
		ending_id = CaseFile._determine_ending(suspect_id)
	return {"accepted": accepted, "ending_id": ending_id,
		"strength": strength, "threshold": threshold}


func _on_accuse_confirmed(suspect_id: String, _ending_id: String) -> void:
	SFXHelper.accuse()
	Effects.shake_dramatic()
	var result: Dictionary = CaseFile.accuse(suspect_id)
	if result["accepted"]:
		_case_panel.set_open(false)
		SFXHelper.ending()
		GameFlow.trigger_ending(result["ending_id"])
	else:
		EventLog.log_action("Not enough evidence to accuse %s (%d/%d)" % [
			suspect_id, result["strength"], result["threshold"]], "case")


func _on_accuse_cancelled() -> void:
	_accuse_reveal.hide()


func _on_phase_changed(phase: int) -> void:
	match phase:
		GameFlow.Phase.CHOICE:
			_story.show_choice()
			_quit_case_btn.visible = false
		GameFlow.Phase.INVESTIGATION:
			_story.hide_screen()
			_quit_case_btn.visible = true
			Tutorial.start()
		GameFlow.Phase.ENDING:
			_quit_case_btn.visible = false
			_story.show_ending(GameFlow.current_ending_id, _collect_discovered_clue_ids())


func _collect_discovered_clue_ids() -> Array:
	var ids: Array = []
	for clue_id in CaseData.CLUES:
		if Investigation.is_discovered(clue_id):
			ids.append(clue_id)
	return ids


func _on_clue_discovered(_clue_id: String) -> void:
	Effects.shake_subtle()
	Effects.flash(Color(0.2, 0.4, 0.8, 0.3), 0.2)


func _on_talk_requested(suspect_id: String) -> void:
	# Asset-pass flow: authored dialogue card first; the interrogation opens
	# when the player continues past it (finished signal).
	_dialogue.open(suspect_id)


func _on_dialogue_finished(suspect_id: String) -> void:
	_interrogation.open(suspect_id, Investigation, Standing)
	Tutorial.on_interrogation_started()
	EventLog.log_action("Interrogating %s" % str(CaseData.SUSPECTS.get(suspect_id, {}).get("name", suspect_id)), "interrogation")


func _on_search_requested(point_id: String) -> void:
	_search_panel.open(point_id, Investigation)
	if _location != null and _location.detective != null:
		Effects.glow(_location.detective.global_position, Color(0.4, 0.8, 1.0))


func _on_rest_requested() -> void:
	Scheduler.advance_days(1)
	EventLog.log_action("Rested — a day passed", "system")


func _on_search_action_selected(point_id: String, _action_id: String, risk: String) -> void:
	if risk != "risky" or _location == null or _location.detective == null:
		return
	var room_id: String = str(SearchData.point(point_id).get("room", ""))
	var area: Dictionary = AccessData.area(room_id)
	var owner_id: String = str(area.get("owner", ""))
	var owner_present := false
	var witnessed := false
	var det_pos: Vector2 = _location.detective.global_position
	for npc in _location.npcs:
		if npc.npc_id == owner_id and npc.current_room == room_id:
			owner_present = true
		if det_pos.distance_to(npc.global_position) <= 100.0:
			witnessed = true
	var restricted: bool = AccessData.is_restricted(room_id, Scheduler.get_hour(), owner_present)
	Consequences.record_risky_search(restricted, witnessed)


func _on_free_text(suspect_id: String, text: String) -> void:
	# Mode-aware routing: the PUBLIC AIClient.request_decision() honours the effective mode
	# (SERVER -> LOCAL -> RULE_BASED). This used to call the PRIVATE AIClient._local_decide(),
	# so a SERVER-backed game answered free-text questions locally (or not at all) while the HUD
	# reported SERVER - and the action's `reason` (e.g. "schedule fallback") could be rendered
	# as a suspect's spoken line. The router only ever speaks `action.text` and falls back to
	# an authored per-persona deflection for every other outcome.
	_interrogation.show_response(FreeTextRouter.PENDING_LINE)
	FreeTextRouter.request_line(_ai_client(), suspect_id, text, func(line: String) -> void:
		_interrogation.show_response(line)
	)


## The AI client used by the free-text path: the AIClient autoload unless a test injects one.
func _ai_client() -> Node:
	return ai_client_override if ai_client_override != null else AIClient


func get_world_save_data() -> Dictionary:
	var data := {
		"outdoor_active": _outdoor_world != null and _location == _outdoor_world,
		"return_positions": {},
	}
	for key in _outdoor_return_positions:
		var pos: Vector2 = _outdoor_return_positions[key]
		data["return_positions"][key] = {"x": pos.x, "y": pos.y}
	if _outdoor_world != null:
		var detective_position: Vector2 = _outdoor_world.get_detective_position()
		data["detective_position"] = {"x": detective_position.x, "y": detective_position.y}
	return data


func load_world_save_data(data: Dictionary) -> void:
	if data.is_empty():
		return
	var return_positions: Dictionary = data.get("return_positions", {})
	for key in return_positions:
		var raw_position: Variant = return_positions[key]
		if raw_position is Dictionary:
			_outdoor_return_positions[str(key)] = Vector2(
				float(raw_position.get("x", 0.0)), float(raw_position.get("y", 0.0)))
	if _outdoor_world == null or not bool(data.get("outdoor_active", false)):
		return
	var raw_position: Variant = data.get("detective_position", {})
	if raw_position is Dictionary:
		_outdoor_world.set_detective_position(Vector2(
			float(raw_position.get("x", 0.0)), float(raw_position.get("y", 0.0))))


func _on_new_game() -> void:
	Scheduler.reset()
	GameFlow.reset()
	Investigation.reset()
	Standing.reset()
	CaseFile.reset()
	Consequences.reset()
	LocalMemory.clear()
	EventLog.clear_log()
	Notebook.reset()
	LocationManager.reset()
	Tutorial.reset()
	# Without these, used object actions and triggered deadlines survived a New Game.
	WorldObjects.reset()
	ScheduledEvents.reset()
	NPCRelationships.reset()
	get_tree().reload_current_scene()


func _on_quit_case_requested() -> void:
	Consequences.trigger_walk_away()


func _on_quit_case_pressed() -> void:
	_story.show_quit_case()


func _on_confess_triggered() -> void:
	Consequences.trigger_sacrifice()


func _on_cinematic_finished() -> void:
	_story.show_choice()
