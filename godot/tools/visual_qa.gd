extends SceneTree

## Visual QA capture tool (NON-headless — needs a real rendering context).
##
## Loads the real main scene, drives it through the key UI states, and saves a
## screenshot of each to res://qa/captures/<name>.png. A companion headless tool
## (visual_diff.gd) compares these captures against res://qa/baseline/ and an
## optional LLM layer (scripts/qa/visual_verify.py) reasons about any changes.
##
## Usage:
##   Godot_v4.7-stable_win64.exe --path godot -s res://tools/visual_qa.gd

const CAPTURE_DIR := "res://qa/captures/"
const MAIN_SCENE := "res://scenes/main.tscn"

enum Step {
	LOAD_MAIN,
	WAIT_MAIN,
	CINEMATIC,
	CHOICE,
	INVESTIGATE,
	DORM,
	CASE_PANEL,
	INTERROGATION,
	TRAVEL_MAP,
	SETTINGS,
	DONE,
}

var _phase: int = Step.LOAD_MAIN
var _wait := 0
var _capture_pending := false

var _story: CanvasLayer = null
var _case_panel: CanvasLayer = null
var _interrogation: CanvasLayer = null
var _travel_map: CanvasLayer = null
var _settings: CanvasLayer = null
var _cinematic: CanvasLayer = null

var _captured_count := 0


func _process(_delta: float) -> bool:
	_wait += 1
	if _capture_pending:
		return false
	match _phase:
		Step.LOAD_MAIN:
			DirAccess.make_dir_recursive_absolute(CAPTURE_DIR)
			var main: Node = load(MAIN_SCENE).instantiate()
			root.add_child(main)
			_wait = 0
			_phase = Step.WAIT_MAIN
		Step.WAIT_MAIN:
			if _wait < 15:
				return false
			_story = root.get_node("Main/UI/StoryScreen")
			_case_panel = root.get_node("Main/UI/CasePanel")
			_interrogation = root.get_node("Main/UI/InterrogationPanel")
			_travel_map = root.get_node("Main/UI/TravelMap")
			_settings = root.get_node("Main/UI/SettingsScreen")
			_cinematic = root.get_node("Main/UI/OpeningCinematic")
			_wait = 0
			_phase = Step.CINEMATIC
		Step.CINEMATIC:
			if _wait < 5:
				return false
			# Freeze the auto-playing cinematic and set a known dialog beat deterministically
			# (the running step timer would otherwise advance/overwrite the frame mid-capture).
			if _cinematic._timer.timeout.is_connected(_cinematic._on_step_done):
				_cinematic._timer.timeout.disconnect(_cinematic._on_step_done)
			_cinematic._timer.stop()
			_cinematic.visible = true
			_cinematic._speaker.text = "Daniel"
			_cinematic._body.text = "Great party, Jordan. You really outdid yourself."
			_start_capture("cinematic", Step.CHOICE)
		Step.CHOICE:
			if _wait < 5:
				return false
			# Let the real flow show the First Choice the way it does after the cinematic
			_cinematic.cinematic_finished.emit()
			_start_capture("story_choice", Step.INVESTIGATE)
		Step.INVESTIGATE:
			if _wait < 30:
				return false
			root.get_node("GameFlow").choose_murder()
			_wait = 0
			_phase = Step.DORM
		Step.DORM:
			if _wait < 20:
				return false
			_start_capture("dorm", Step.CASE_PANEL)
		Step.CASE_PANEL:
			if _wait < 5:
				return false
			# populate a little evidence so the panel is non-trivial
			root.get_node("Investigation").discover_clue("clue_keys")
			root.get_node("Investigation").discover_clue("clue_rehearsal")
			_case_panel.refresh(root.get_node("CaseFile"))
			_case_panel.set_open(true)
			_start_capture("case_panel", Step.INTERROGATION)
		Step.INTERROGATION:
			if _wait < 5:
				return false
			_case_panel.set_open(false)
			_interrogation.open("alex", root.get_node("Investigation"), root.get_node("Standing"))
			_start_capture("interrogation", Step.TRAVEL_MAP)
		Step.TRAVEL_MAP:
			if _wait < 5:
				return false
			_interrogation.close()
			_travel_map.open()
			_start_capture("travel_map", Step.SETTINGS)
		Step.SETTINGS:
			if _wait < 5:
				return false
			_travel_map.hide()
			_settings.open()
			_start_capture("settings", Step.DONE)
		Step.DONE:
			print("VISUAL_QA: captured %d screens to %s" % [_captured_count, CAPTURE_DIR])
			quit(0)
	return false


## Fires off an independent capture coroutine and advances the state machine only
## when it completes — _process itself never suspends (awaiting inside the engine's
## process callback orphans the main loop and kills the run).
func _start_capture(name: String, next_phase: int) -> void:
	_capture_pending = true
	_capture_async(name, next_phase)


func _capture_async(name: String, next_phase: int) -> void:
	await RenderingServer.frame_post_draw
	var image: Image = root.get_viewport().get_texture().get_image()
	var path := CAPTURE_DIR + name + ".png"
	var err := image.save_png(path)
	if err == OK:
		_captured_count += 1
		print("VISUAL_QA: captured %s" % path)
	else:
		push_error("VISUAL_QA: failed to save %s (err %d)" % [path, err])
	if _phase == Step.DONE and next_phase == Step.DONE:
		_phase = Step.DONE
	else:
		_phase = next_phase
	_wait = 0
	_capture_pending = false
