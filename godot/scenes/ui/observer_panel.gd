extends Control

## Observer dashboard: speed/playback controls, event log, world-event injection,
## relationship graph and NPC inspector. Laid out as a spectator dashboard: the
## control bar sits below the HUD top bar, the log lives in a bounded card on the
## left and the graph/inspector in a side column on the right, leaving the room
## visible in the middle. Everything sits above the bottom HUD evidence strip.

const EMPTY_LOG_TEXT := "[color=#9c9482]No events yet. Actions, movements and overheard lines will appear here as the simulation runs.[/color]"
const EMPTY_INSPECTOR_TEXT := "No NPC selected.\nClick a character in the room or a node on the relationship graph to inspect their room, activity and secrets."

@onready var _time_label: Label = $Margin/VBox/TopBar/TimeLabel
@onready var _status_label: Label = $Margin/VBox/TopBar/StatusLabel
@onready var _play_btn: Button = $Margin/VBox/TopBar/PlayBtn
@onready var _pause_btn: Button = $Margin/VBox/TopBar/PauseBtn
@onready var _speed_slider: HSlider = $Margin/VBox/TopBar/SpeedSlider
@onready var _log_scroll: ScrollContainer = $Margin/VBox/Body/LeftPanel/Pad/LeftBox/LogScroll
@onready var _log: RichTextLabel = $Margin/VBox/Body/LeftPanel/Pad/LeftBox/LogScroll/LogText
@onready var _filter: OptionButton = $Margin/VBox/Body/LeftPanel/Pad/LeftBox/HeaderRow/FilterOption
@onready var _inject_input: LineEdit = $Margin/VBox/Body/LeftPanel/Pad/LeftBox/InjectRow/InjectInput
@onready var _relationship_graph: Control = $Margin/VBox/Body/RightPanel/GraphCard/GraphPad/GraphBox/RelationshipGraph
@onready var _npc_info: RichTextLabel = $Margin/VBox/Body/RightPanel/InspectorCard/InspectorPad/InspectorBox/InfoText

var _npcs: Array = []
var _selected_npc: DormNpc = null
var _relationship_refresh := 0.0


func _ready() -> void:
	_filter.add_item("All", 0)
	_speed_slider.min_value = 0.5
	_speed_slider.max_value = 8.0
	_speed_slider.value = 1.0
	_speed_slider.step = 0.5

	Scheduler.time_changed.connect(_on_time_changed)
	Scheduler.paused_changed.connect(_on_paused_changed)
	Scheduler.speed_changed.connect(_on_speed_changed)
	EventLog.entry_added.connect(_refresh_log)
	AIClient.server_status_changed.connect(_on_server_status)
	AIClient.local_ready_changed.connect(_on_local_ready)
	EventBus.subscribe("relationship_changed", _on_relationship_changed)
	_relationship_graph.node_clicked.connect(select_npc)

	_on_time_changed(Scheduler.get_hour(), Scheduler.get_minute_int(), Scheduler.game_day)
	_refresh_log("", "", "")
	_show_npc_info(null)
	_update_status()


func bind_npcs(npcs: Array) -> void:
	_npcs = npcs
	_filter.clear()
	_filter.add_item("All", 0)
	for npc in npcs:
		_filter.add_item(npc.display_name)
	_relationship_graph.setup(npcs)
	if _selected_npc != null and not npcs.has(_selected_npc):
		select_npc(null)


func _process(delta: float) -> void:
	_relationship_refresh -= delta
	if _relationship_refresh <= 0.0:
		_relationship_refresh = 10.0
		_fetch_relationships()


func _on_time_changed(hour: float, minute: int, day: int) -> void:
	_time_label.text = "%02d:%02d  •  DAY %d" % [int(hour), minute, day]


func _on_paused_changed(_paused: bool) -> void:
	_update_status()


func _on_speed_changed(mult: float) -> void:
	_speed_slider.value = mult
	_update_status()


func _on_server_status(_online: bool) -> void:
	_update_status()


func _on_local_ready(_ready: bool) -> void:
	_update_status()


func _on_settings_pressed() -> void:
	var settings := get_node_or_null("../SettingsScreen")
	if settings != null:
		settings.open()


func _update_status() -> void:
	var paused: bool = Scheduler.is_paused
	var pause_text := "PAUSED" if paused else "RUNNING"
	# Report the effective AI mode (resolve_mode), not server reachability alone: previously
	# a working LOCAL model and the rule-based fallback both rendered as "AI OFF", so the
	# player could not tell a healthy local model from a degraded one. Short labels keep the
	# HBoxContainer top bar inside 1280x720.
	_status_label.text = "%s | AI: %s | %.1fx" % [
		pause_text, AIClient.get_mode_short_label(), Scheduler.speed_multiplier,
	]
	if _play_btn != null:
		_play_btn.disabled = not paused
	if _pause_btn != null:
		_pause_btn.disabled = paused


func _refresh_log(_text: String, _cat: String, _id: String) -> void:
	var filter_idx := _filter.selected
	var filter_id := ""
	if filter_idx > 0 and filter_idx - 1 < _npcs.size():
		filter_id = _npcs[filter_idx - 1].npc_id
	var lines := EventLog.get_filtered(filter_id if filter_idx > 0 else "all")
	if lines.is_empty():
		_log.text = EMPTY_LOG_TEXT
	else:
		_log.text = "\n".join(lines)
	call_deferred("_scroll_log_to_bottom")


func _scroll_log_to_bottom() -> void:
	if not is_instance_valid(_log_scroll):
		return
	var bar := _log_scroll.get_v_scroll_bar()
	if bar != null:
		_log_scroll.scroll_vertical = int(bar.max_value)


func _on_play_pressed() -> void:
	Scheduler.play()


func _on_pause_pressed() -> void:
	Scheduler.pause()


func _on_speed_slider_changed(value: float) -> void:
	Scheduler.set_speed(value)


func _on_inject_pressed() -> void:
	var text := _inject_input.text.strip_edges()
	if text.is_empty():
		return
	AIClient.inject_event(text)
	_inject_input.text = ""
	_inject_input.grab_focus()


func _on_inject_submitted(_text: String) -> void:
	_on_inject_pressed()


func _on_save_pressed() -> void:
	var hall := get_tree().root.get_node_or_null("Main/LocationHost/CrestwoodHall")
	var main := get_tree().root.get_node_or_null("Main")
	var data := {
		"save_version": 2,
		"scheduler": Scheduler.get_save_data(),
		"event_log": EventLog.get_save_data(),
		"game_flow": GameFlow.get_save_data(),
		"consequences": Consequences.get_save_data(),
		"location_manager": LocationManager.get_save_data(),
		"case_file": CaseFile.get_save_data(),
		"notebook": Notebook.get_save_data(),
		"investigation": Investigation.get_save_data(),
		"standing": Standing.get_save_data(),
		"scheduled_events": ScheduledEvents.get_save_data(),
		"evidence_quality": EvidenceQuality.get_save_data(),
		"npc_relationships": NPCRelationships.get_save_data(),
		"world_objects": WorldObjects.get_save_data(),
		"tutorial": Tutorial.get_save_data(),
	}
	if main != null and main.has_method("get_world_save_data"):
		data["world"] = main.get_world_save_data()
	if hall:
		data["hall"] = hall.get_save_data()
	SaveManager.save_game(SaveManager.DEFAULT_SLOT, data)


func _on_load_pressed() -> void:
	var data := SaveManager.load_game(SaveManager.DEFAULT_SLOT)
	if data.is_empty():
		return
	Scheduler.load_save_data(data.get("scheduler", {}))
	EventLog.load_save_data(data.get("event_log", {}))
	GameFlow.load_save_data(data.get("game_flow", {}))
	Consequences.load_save_data(data.get("consequences", {}))
	# Case-progress autoloads that used to be missing from slot saves. Guarded with
	# has() so older slot files still load with sensible defaults.
	if data.has("investigation"):
		Investigation.load_save_data(data["investigation"])
	if data.has("standing"):
		Standing.load_save_data(data["standing"])
	if data.has("scheduled_events"):
		ScheduledEvents.load_save_data(data["scheduled_events"])
	if data.has("evidence_quality"):
		EvidenceQuality.load_save_data(data["evidence_quality"])
	if data.has("npc_relationships"):
		NPCRelationships.load_save_data(data["npc_relationships"])
	if data.has("world_objects"):
		WorldObjects.load_save_data(data["world_objects"])
	if data.has("tutorial"):
		Tutorial.load_save_data(data["tutorial"])
	LocationManager.load_save_data(data.get("location_manager", {}))
	var main := get_tree().root.get_node_or_null("Main")
	if main != null and main.has_method("load_world_save_data"):
		main.load_world_save_data(data.get("world", {}))
	CaseFile.load_save_data(data.get("case_file", {}))
	Notebook.load_save_data(data.get("notebook", {}))
	var hall := get_tree().root.get_node_or_null("Main/LocationHost/CrestwoodHall")
	if hall and data.has("hall"):
		hall.load_save_data(data["hall"])
	_on_time_changed(Scheduler.get_hour(), Scheduler.get_minute_int(), Scheduler.game_day)
	_refresh_log("", "", "")
	_update_status()


func _on_filter_changed(_idx: int) -> void:
	_refresh_log("", "", "")


func _on_relationship_changed(_data: Variant) -> void:
	_fetch_relationships()


func _fetch_relationships() -> void:
	AIClient.fetch_relationships(func(rels):
		_relationship_graph.update_relationships(rels)
	)


func select_npc(npc: DormNpc) -> void:
	_selected_npc = npc
	_relationship_graph.set_selected(npc.npc_id if npc != null else "")
	_show_npc_info(npc)


func _show_npc_info(npc: DormNpc) -> void:
	if npc == null:
		_npc_info.text = EMPTY_INSPECTOR_TEXT
		return
	var info := "[b]%s[/b]\n%s\n\nRoom: %s\nActivity: %s\n\nSecrets: %s" % [
		npc.display_name,
		npc.profile.personality if npc.profile else "",
		npc.current_room,
		npc.current_activity,
		", ".join(npc.profile.secrets) if npc.profile else "",
	]
	_npc_info.text = info
	if _npc_info.has_method("scroll_to_line"):
		_npc_info.scroll_to_line(0)
	AIClient.recall_memory(npc.npc_id, npc.current_activity, func(memories):
		if npc == _selected_npc and memories.size() > 0:
			_npc_info.text += "\n\n[b]Recent memories:[/b]\n- " + "\n- ".join(memories)
	)
