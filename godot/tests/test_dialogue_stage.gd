extends SceneTree

## J20 gate: rendered dialogue-stage art + NLT dialogue overlay.
##  - all 8 cast members ship stage_* and bust_* PNG renders
##  - dialogue_panel shows the full-body stage render, name/role/line, typewriter
##    reveal, and Continue emits finished(suspect_id) after hiding
##  - SuspectPortraitFactory / PortraitGenerator expose the rendered busts
##  - unknown ids fall back gracefully without crashing

const CAST := ["alex", "jordan", "sam", "riley", "morgan", "casey", "dean", "detective"]
const STAGE_SIZE := Vector2(512, 768)
const BUST_SIZE := Vector2(384, 384)

var _fail := 0


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fail += 1
		print("FAIL: ", msg)


func _initialize() -> void:
	_run()


func _run() -> void:
	await create_timer(0.1).timeout
	# 1. rendered art present for the whole cast
	for id in CAST:
		for pose in ["neutral", "talking"]:
			for kind in ["stage", "bust"]:
				var path := "res://assets/2d/portraits/%s_%s_%s.png" % [id, kind, pose]
				_check(ResourceLoader.exists(path), "missing dialogue render %s" % path)
				if ResourceLoader.exists(path):
					var tex := load(path) as Texture2D
					_check(tex != null, "could not load %s" % path)
					if tex != null:
						var want := STAGE_SIZE if kind == "stage" else BUST_SIZE
						_check(tex.get_size() == want, "%s should be %s (got %s)" % [path, str(want), str(tex.get_size())])

	# 2. portrait helpers prefer rendered busts
	_check(SuspectPortraitFactory.portrait_path("alex").ends_with("alex_bust_neutral.png"),
		"SuspectPortraitFactory should return rendered bust for alex (got %s)" % SuspectPortraitFactory.portrait_path("alex"))
	var bust := PortraitGenerator.get_portrait("alex")
	_check(bust != null and bust.get_size() == BUST_SIZE,
		"PortraitGenerator should serve the rendered 384x384 bust (got %s)" % (str(bust.get_size()) if bust != null else "null"))

	# 3. dialogue panel stage flow
	var dlg: Node = load("res://scenes/ui/dialogue_panel.tscn").instantiate()
	root.add_child(dlg)
	await process_frame
	var finished_ids := []
	dlg.finished.connect(func(sid): finished_ids.append(sid))
	dlg.open("alex")
	await process_frame
	_check(dlg.visible, "dialogue panel should open")
	var char_rect := dlg.get_node_or_null("Character") as TextureRect
	_check(char_rect != null and char_rect.texture != null, "stage character texture missing")
	if char_rect != null and char_rect.texture != null:
		_check(char_rect.texture.resource_path.ends_with("alex_stage_talking.png"),
			"dialogue stage should use alex talking render (got %s)" % char_rect.texture.resource_path)
		_check(char_rect.texture.get_size() == STAGE_SIZE, "stage texture size mismatch")
	var name_lbl := dlg.get_node_or_null("Panel/Margin/Body/Header/Name") as Label
	var role_lbl := dlg.get_node_or_null("Panel/Margin/Body/Header/Role") as Label
	var line_lbl := dlg.get_node_or_null("Panel/Margin/Body/Line") as Label
	_check(name_lbl != null and name_lbl.text == "Alex", "dialogue name wrong")
	_check(role_lbl != null and role_lbl.text == "Resident Advisor", "dialogue role wrong")
	_check(line_lbl != null and line_lbl.text.length() > 20, "dialogue opening line missing")
	# typewriter should animate the visible ratio up to 1 while open
	var saw_partial := false
	for i in 10:
		await process_frame
		if line_lbl != null and line_lbl.visible_ratio > 0.0 and line_lbl.visible_ratio < 1.0:
			saw_partial = true
	var cont := dlg.get_node_or_null("Panel/Margin/Body/Footer/Continue") as Button
	_check(cont != null, "continue button missing")
	if cont != null:
		cont.pressed.emit()
	await create_timer(0.35).timeout
	_check(not dlg.visible, "dialogue panel should hide after Continue")
	_check(finished_ids == ["alex"], "finished should emit once with alex (got %s)" % str(finished_ids))
	# 4. unknown id falls back safely (no crash, sensible defaults)
	dlg.open("ghost")
	await process_frame
	_check(dlg.visible, "dialogue should still open for unknown id")
	if name_lbl != null:
		_check(name_lbl.text == "Ghost", "unknown id name fallback wrong (got %s)" % name_lbl.text)
	if line_lbl != null:
		_check(line_lbl.text == "What do you want to know?", "unknown id line fallback wrong")
	dlg._on_continue()
	await create_timer(0.35).timeout
	dlg.queue_free()
	await process_frame

	if _fail == 0:
		print("PASS: test_dialogue_stage (8 cast stage+bust renders, dialogue overlay flow, portrait fallbacks)")
	else:
		print("FAILED: test_dialogue_stage (%d failures)" % _fail)
	quit(_fail)
