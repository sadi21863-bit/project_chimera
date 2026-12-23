extends SceneTree

## J30 gate: Detective's Notebook + Evidence Board polish.
##  - Notebook opens on all four tabs without errors; tab pills track active tab.
##  - Clues tab shows title / room / source / evidence quality / timestamp / notes.
##  - Suspects tab shows rendered bust PNGs (SVG/initial fallback) + non-spoiling info.
##  - Notes + timeline tabs still work (filter included) and stay styled.
##  - Evidence Board builds suspect + clue cards under Cards with rendered busts,
##    red-string Line2D connections under Connections, theory save/reload through
##    Notebook, card-position persistence and close_requested.

var _fail := 0
var _done := false


func _check(ok: bool, msg: String) -> void:
	if not ok:
		_fail += 1
		print("FAIL: ", msg)


func _initialize() -> void:
	create_timer(25.0).timeout.connect(func():
		if not _done:
			print("FAIL: test_notebook_polish timed out")
			quit(1)
	)
	_run()


func _run() -> void:
	await create_timer(0.1).timeout
	var notebook = root.get_node("Notebook")
	var inv = root.get_node("Investigation")
	var eq = root.get_node("EvidenceQuality")
	var standing = root.get_node("Standing")

	# Snapshot live user state so the test leaves saves untouched.
	var saved_notebook: Dictionary = notebook.get_save_data().duplicate(true)
	var notebook_had_save := FileAccess.file_exists(notebook.SAVE_PATH)
	var had_conn_meta: bool = notebook.has_meta("evidence_connections")
	var had_pos_meta: bool = notebook.has_meta("evidence_card_positions")
	var saved_conn_meta = notebook.get_meta("evidence_connections") if had_conn_meta else null
	var saved_pos_meta = notebook.get_meta("evidence_card_positions") if had_pos_meta else null
	var saved_inv_persist: bool = inv.persist_enabled
	var saved_inv_discovered: Dictionary = inv._discovered.duplicate(true)
	var saved_stand_persist: bool = standing.persist_enabled
	var saved_standing: Dictionary = standing._standing.duplicate(true)
	var saved_eq: Dictionary = eq.get_save_data().duplicate(true)

	inv.persist_enabled = false
	standing.persist_enabled = false
	inv._discovered.clear()
	eq.reset()
	standing._standing.clear()
	notebook.clues.clear()
	notebook.notes.clear()
	notebook.timeline.clear()

	# Real discovery flow: Investigation -> Notebook.add_clue via signal.
	inv.discover_clue("clue_keys")
	inv.discover_clue("clue_camera")
	_check(notebook.clues.size() == 2, "clue discovery should populate Notebook.clues (got %d)" % notebook.clues.size())
	eq.record("clue_keys", eq.EvidenceQuality.STRONG, eq.EvidenceSource.FOUND)
	eq.record("clue_camera", eq.EvidenceQuality.MODERATE, eq.EvidenceSource.TESTIMONIAL)
	notebook.update_clue_notes("clue_keys", "Dropped near the stairwell.")
	notebook.add_note("Check the west hallway timeline.")
	standing.adjust("alex", 0.4)

	# ── NOTEBOOK ──────────────────────────────────────────────────────────────
	var nb_scene: PackedScene = load("res://scenes/ui/notebook_panel.tscn")
	_check(nb_scene != null, "notebook_panel.tscn should load")
	if nb_scene == null:
		_finish(notebook, inv, eq, standing, saved_notebook, notebook_had_save,
			had_conn_meta, had_pos_meta, saved_conn_meta, saved_pos_meta,
			saved_inv_persist, saved_inv_discovered, saved_stand_persist, saved_standing, saved_eq)
		return
	var nb = nb_scene.instantiate()
	root.add_child(nb)
	await process_frame
	_check(not nb.visible, "notebook should start hidden")
	_check(nb.get_node_or_null("Panel/VBox/Content/VBox") != null, "notebook content VBox path missing")
	var nb_closed := [0]
	nb.close_requested.connect(func(): nb_closed[0] += 1)

	nb.open(0)  # CLUES
	_check(nb.visible, "notebook.open() should show panel")
	var tab_bar = nb.get_node("Panel/VBox/TabBar")
	_check(tab_bar.get_child_count() == 4, "notebook should have 4 tab buttons (got %d)" % tab_bar.get_child_count())
	var tab_texts := []
	for child in tab_bar.get_children():
		tab_texts.append(child.text)
	_check(tab_texts == ["Clues", "Suspects", "Notes", "Timeline"], "notebook tab labels changed: %s" % str(tab_texts))
	if tab_bar.get_child_count() == 4:
		_check(tab_bar.get_child(0).button_pressed and not tab_bar.get_child(1).button_pressed,
			"active tab pill should follow selected tab")
	var title_lbl = nb.get_node("Panel/VBox/Title")
	_check(title_lbl.text.contains("NOTEBOOK") and title_lbl.text.contains("2 clues"),
		"clues title should show clue count (got %s)" % title_lbl.text)
	var content = nb.get_node("Panel/VBox/Content/VBox")
	var clue_card = content.get_node_or_null("ClueCard_clue_keys")
	_check(clue_card != null, "clue card for clue_keys missing")
	if clue_card != null:
		var t = clue_card.find_child("TitleLabel", true, false)
		_check(t != null and t.text == "Scuffed master-key fob", "clue title wrong")
		var q = clue_card.find_child("QualityLabel", true, false)
		_check(q != null and q.text == "STRONG", "clue_keys quality badge should be STRONG (got %s)" % (q.text if q != null else "null"))
		var meta = clue_card.find_child("MetaLabel", true, false)
		_check(meta != null and meta.text.contains("Hallway") and meta.text.contains("Found") and meta.text.contains("Day"),
			"clue meta should show room/source/timestamp (got %s)" % (meta.text if meta != null else "null"))
		var impl = clue_card.find_child("ImplicatesLabel", true, false)
		_check(impl != null and impl.text.contains("Alex"), "clue implicates label should name Alex")
		var cnotes = clue_card.find_child("ClueNotesLabel", true, false)
		_check(cnotes != null and cnotes.text.contains("Dropped near the stairwell."), "clue notes line missing")
		_check(clue_card.find_child("AddNoteButton", true, false) != null, "clue Add Note button missing")
	var clue_card2 = content.get_node_or_null("ClueCard_clue_camera")
	_check(clue_card2 != null, "clue card for clue_camera missing")
	if clue_card2 != null:
		var q2 = clue_card2.find_child("QualityLabel", true, false)
		_check(q2 != null and q2.text == "MODERATE", "clue_camera quality badge should be MODERATE")
		var meta2 = clue_card2.find_child("MetaLabel", true, false)
		_check(meta2 != null and meta2.text.contains("Testimonial"), "clue_camera meta should show Testimonial source")

	# Suspects tab: bust portraits + non-spoiling dossier info.
	nb.open(1)  # SUSPECTS
	_check(tab_bar.get_child_count() == 4 and tab_bar.get_child(1).button_pressed, "Suspects tab pill should be active")
	_check(content.get_child_count() == CaseData.SUSPECTS.size(),
		"suspects tab should render one card per suspect (got %d)" % content.get_child_count())
	for sid in CaseData.SUSPECTS:
		var info: Dictionary = CaseData.SUSPECTS[sid]
		var card = content.get_node_or_null("SuspectCard_%s" % sid)
		_check(card != null, "suspect card missing for %s" % sid)
		if card == null:
			continue
		var portrait = card.find_child("Portrait", true, false)
		_check(portrait is TextureRect, "suspect %s portrait should be a TextureRect" % sid)
		if portrait is TextureRect:
			_check(portrait.texture != null, "suspect %s portrait texture missing" % sid)
			if portrait.texture != null:
				_check(portrait.texture.resource_path.ends_with("%s_bust_neutral.png" % sid),
					"suspect %s should use rendered bust (got %s)" % [sid, portrait.texture.resource_path])
		var name_lbl = card.find_child("NameLabel", true, false)
		_check(name_lbl != null and name_lbl.text == info["name"], "suspect %s name wrong" % sid)
		var role_lbl = card.find_child("RoleLabel", true, false)
		_check(role_lbl != null and not role_lbl.text.is_empty(), "suspect %s role missing" % sid)
		var ev_lbl = card.find_child("EvidenceLabel", true, false)
		_check(ev_lbl != null and ev_lbl.text.contains("Evidence:"), "suspect %s evidence line missing" % sid)
		var st_lbl = card.find_child("StandingLabel", true, false)
		_check(st_lbl != null and st_lbl.text.contains("Standing:"), "suspect %s standing line missing" % sid)
		var rel_lbl = card.find_child("RelationsLabel", true, false)
		_check(rel_lbl != null and rel_lbl.text.contains("Trust") and rel_lbl.text.contains("Suspicion"),
			"suspect %s NPC relationship line missing" % sid)
		var secret_lbl = card.find_child("SecretLabel", true, false)
		_check(secret_lbl != null and secret_lbl.text.contains(str(info.get("secret", ""))),
			"suspect %s known secret missing" % sid)
		var motive_lbl = card.find_child("MotiveLabel", true, false)
		_check(motive_lbl != null and motive_lbl.text.contains(str(info.get("false_motive", ""))),
			"suspect %s apparent motive missing" % sid)
		# Non-spoiling: innocent explanation must never appear in the dossier.
		var innocent: String = str(info.get("innocent_act", ""))
		if not innocent.is_empty():
			for lbl in card.find_children("*", "Label", true, false):
				_check(not lbl.text.contains(innocent),
					"suspect %s card leaks innocent explanation (%s)" % [sid, lbl.name])
	_check(content.get_node_or_null("SuspectCard_alex").find_child("KnownEvidence_clue_keys", true, false) != null,
		"alex card should list known clue_keys evidence")
	# Fallback when a suspect has no render or SVG.
	_check(nb._load_portrait_texture("ghost") == null, "unknown suspect should have no portrait texture")
	var fallback = nb._make_portrait("ghost")
	_check(fallback != null and fallback.name == "Portrait", "fallback portrait control missing")
	_check(fallback != null and fallback.find_child("InitialLabel", true, false) != null,
		"fallback portrait should be a grayscale initial monogram")
	if fallback != null:
		fallback.free()

	# Notes tab.
	nb.open(2)  # NOTES
	var new_note_btn = content.find_child("NewNoteButton", true, false)
	_check(new_note_btn != null, "New Note button missing")
	var note_text = content.find_child("NoteText", true, false)
	_check(note_text != null and note_text.text == "Check the west hallway timeline.",
		"notes tab should show the notebook note")
	var note_meta = content.find_child("NoteMeta", true, false)
	_check(note_meta != null and note_meta.text.contains("Day"), "note meta line missing")
	_check(content.find_child("EditButton", true, false) != null and content.find_child("DeleteButton", true, false) != null,
		"note edit/delete buttons missing")

	# Timeline tab + filters.
	nb.open(3)  # TIMELINE
	var filter_row = content.get_node_or_null("TimelineFilterRow")
	_check(filter_row != null, "timeline filter row missing")
	_check(content.find_child("FilterAll", true, false) != null
		and content.find_child("FilterClues", true, false) != null
		and content.find_child("FilterNotes", true, false) != null, "timeline filter buttons missing")
	var all_rows := _count_timeline_rows(content)
	_check(all_rows == notebook.timeline.size(), "timeline should list all %d events (got %d)" % [notebook.timeline.size(), all_rows])
	nb._render_timeline_filtered("note")
	_check(_count_timeline_rows(content) == 1, "timeline note filter should show 1 event (got %d)" % _count_timeline_rows(content))
	var note_filter_btn = content.find_child("FilterNotes", true, false)
	_check(note_filter_btn != null and note_filter_btn.button_pressed, "Notes filter pill should be active")
	nb._render_timeline_filtered("clue")
	_check(_count_timeline_rows(content) == 2, "timeline clue filter should show 2 events (got %d)" % _count_timeline_rows(content))
	nb._render_timeline_filtered("")
	_check(_count_timeline_rows(content) == all_rows, "timeline All filter should restore every event")

	nb.set_open(false)
	_check(not nb.visible, "set_open(false) should hide notebook")
	nb.set_open(true)
	_check(nb.visible, "set_open(true) should show notebook")
	nb.get_node("Panel/VBox/CloseButton").pressed.emit()
	_check(not nb.visible and nb_closed[0] == 1, "notebook close button should hide and emit close_requested once")

	# ── EVIDENCE BOARD ────────────────────────────────────────────────────────
	var eb_scene: PackedScene = load("res://scenes/ui/evidence_board.tscn")
	_check(eb_scene != null, "evidence_board.tscn should load")
	if eb_scene != null:
		var eb = eb_scene.instantiate()
		root.add_child(eb)
		await process_frame
		_check(not eb.visible, "evidence board should start hidden")
		var eb_closed := [0]
		eb.close_requested.connect(func(): eb_closed[0] += 1)
		eb.open()
		_check(eb.visible, "evidence board open() should show panel")

		var board_tex = eb.get_node_or_null("Panel/VBox/BoardScroll/Board/BoardTexture")
		_check(board_tex != null and board_tex is TextureRect and board_tex.texture != null,
			"pinboard cork texture should be generated")
		if board_tex != null and board_tex.texture != null:
			_check(board_tex.texture.get_size() == Vector2(64, 64), "cork texture should be 64x64 tile")

		var cards_container = eb.get_node_or_null("Panel/VBox/BoardScroll/Board/Cards")
		var connections_node = eb.get_node_or_null("Panel/VBox/BoardScroll/Board/Connections")
		_check(cards_container != null and connections_node != null, "board Cards/Connections node paths missing")
		_check(eb._cards.size() == CaseData.SUSPECTS.size() + notebook.clues.size(),
			"board should build one card per suspect + clue (got %d)" % eb._cards.size())
		if cards_container != null:
			_check(cards_container.get_child_count() == eb._cards.size(),
				"all cards should be children of Board/Cards")
		for sid in CaseData.SUSPECTS:
			var key := "suspect_%s" % sid
			var card = eb._cards.get(key, null)
			_check(card != null, "board card %s missing" % key)
			if card == null:
				continue
			_check(card.get_parent() == cards_container, "%s should live under Board/Cards" % key)
			var portrait = card.find_child("Portrait", true, false)
			_check(portrait is TextureRect, "board %s portrait should be a TextureRect" % key)
			if portrait is TextureRect and portrait.texture != null:
				_check(portrait.texture.resource_path.ends_with("%s_bust_neutral.png" % sid),
					"board %s should use rendered bust (got %s)" % [key, portrait.texture.resource_path])
			var n = card.find_child("NameLabel", true, false)
			_check(n != null and n.text == CaseData.SUSPECTS[sid]["name"], "board %s name wrong" % key)
			var r = card.find_child("RoleLabel", true, false)
			_check(r != null and not r.text.is_empty(), "board %s role missing" % key)
			var e = card.find_child("EvidenceLabel", true, false)
			_check(e != null and e.text.contains("evidence"), "board %s evidence line missing" % key)
			var t = card.find_child("TrustLabel", true, false)
			_check(t != null and t.text.contains("Trust:"), "board %s trust line missing" % key)
		for cid in ["clue_keys", "clue_camera"]:
			var key2 := "clue_%s" % cid
			var ccard = eb._cards.get(key2, null)
			_check(ccard != null, "board card %s missing" % key2)
			if ccard == null:
				continue
			_check(ccard.get_parent() == cards_container, "%s should live under Board/Cards" % key2)
			var ct = ccard.find_child("TitleLabel", true, false)
			_check(ct != null and ct.text == CaseData.CLUES[cid]["title"], "board %s title wrong" % key2)
			var cr = ccard.find_child("RoomLabel", true, false)
			_check(cr != null and cr.text == str(CaseData.CLUES[cid]["room"]).replace("_", " ").capitalize(),
				"board %s room/category wrong" % key2)
			var cq = ccard.find_child("QualityLabel", true, false)
			_check(cq != null and cq.text == ("STRONG" if cid == "clue_keys" else "MODERATE"),
				"board %s quality pill wrong" % key2)
			var ci = ccard.find_child("ImplicatesLabel", true, false)
			_check(ci != null and not ci.text.is_empty(), "board %s implicates missing" % key2)

		_check(eb._load_portrait_texture("ghost") == null, "board unknown portrait should fall back")
		var bfb = eb._make_card_portrait("ghost")
		_check(bfb != null and bfb.name == "Portrait" and bfb is Label and bfb.text == "G",
			"board fallback portrait should be a grayscale initial")
		if bfb != null:
			bfb.free()

		# Red-string connections, duplicate guard, styles and highlight.
		eb._add_connection("suspect_alex", "clue_clue_keys")
		eb._add_connection("suspect_alex", "clue_clue_keys")
		eb._add_connection("suspect_sam", "clue_clue_camera")
		_check(eb._connections_data.size() == 2, "duplicate connection should not be added (got %d)" % eb._connections_data.size())
		eb._draw_all_connections()
		_check(connections_node.get_child_count() == 2,
			"red-string connections should be drawn under Connections (got %d)" % connections_node.get_child_count())
		for line in connections_node.get_children():
			_check(line is Line2D, "connection should be a Line2D red string")
			if line is Line2D:
				_check(line.get_point_count() >= 3, "red string should follow a sagging curve")
				_check(line.default_color.r > line.default_color.g * 2.0 and line.default_color.r > line.default_color.b * 2.0,
					"string should be red")
		_check(eb._card_label("suspect_alex") == "Alex", "_card_label suspect wrong")
		_check(eb._card_label("clue_clue_keys") == "Scuffed master-key fob", "_card_label clue wrong")
		eb._highlight_card("suspect_alex", true)
		var alex_style: StyleBoxFlat = eb._cards["suspect_alex"].get_theme_stylebox("panel") as StyleBoxFlat
		_check(alex_style != null and alex_style.border_color == Color(1.0, 0.32, 0.24, 1.0),
			"highlighted card should use bright red border")
		eb._highlight_card("suspect_alex", false)
		_check(alex_style != null and alex_style.border_color == Color(0.84, 0.58, 0.32, 0.9),
			"card border should restore after connecting")

		# Theory + positions + connections persist through Notebook on close.
		eb._theory_input.text = "Alex had the fob, but Sam disabled the camera."
		eb._cards["suspect_alex"].position = Vector2(321, 234)
		eb._card_positions["suspect_alex"] = Vector2(321, 234)
		eb._on_close()
		_check(not eb.visible and eb_closed[0] == 1, "board close should hide and emit close_requested once")
		var saved_theory := ""
		for n in notebook.notes:
			if str(n.get("id", "")).begins_with("theory_"):
				saved_theory = n["text"]
		_check(saved_theory == "Alex had the fob, but Sam disabled the camera.",
			"theory should be saved into Notebook.notes (got %s)" % saved_theory)
		var meta_conns = notebook.get_meta("evidence_connections", [])
		_check(meta_conns is Array and meta_conns.size() == 2, "connections should persist on Notebook meta")
		var meta_pos = notebook.get_meta("evidence_card_positions", {})
		_check(meta_pos is Dictionary and meta_pos.get("suspect_alex", Vector2.ZERO).is_equal_approx(Vector2(321, 234)),
			"card positions should persist on Notebook meta")

		# Fresh board instance reloads theory, connections and card position.
		var eb2 = eb_scene.instantiate()
		root.add_child(eb2)
		await process_frame
		var eb2_closed := [0]
		eb2.close_requested.connect(func(): eb2_closed[0] += 1)
		eb2.open()
		_check(eb2.visible, "second board should open")
		_check(eb2._theory_input.text == "Alex had the fob, but Sam disabled the camera.",
			"theory should reload from Notebook (got %s)" % eb2._theory_input.text)
		_check(eb2._connections_data.size() == 2, "connections should reload from Notebook meta")
		_check(eb2._connections.get_child_count() == 2, "reloaded board should redraw both red strings")
		var alex2 = eb2._cards.get("suspect_alex", null)
		_check(alex2 != null and alex2.position.is_equal_approx(Vector2(321, 234)),
			"card position should reload from Notebook meta")
		# Updating the theory replaces the old theory note instead of stacking.
		eb2._theory_input.text = "Sam acted alone."
		eb2._save_theory()
		var theory_count := 0
		var theory_text := ""
		for n in notebook.notes:
			if str(n.get("id", "")).begins_with("theory_"):
				theory_count += 1
				theory_text = n["text"]
		_check(theory_count == 1 and theory_text == "Sam acted alone.",
			"theory update should keep exactly one theory note (count %d, text %s)" % [theory_count, theory_text])
		eb2._remove_connection("suspect_sam", "clue_clue_camera")
		_check(eb2._connections_data.size() == 1 and eb2._connections.get_child_count() == 1,
			"removing a connection should update data and redraw")
		eb2._on_close()
		_check(not eb2.visible and eb2_closed[0] == 1, "second board close should emit close_requested once")
		eb2.queue_free()
		eb.queue_free()
		await process_frame

	nb.queue_free()
	await process_frame
	_finish(notebook, inv, eq, standing, saved_notebook, notebook_had_save,
		had_conn_meta, had_pos_meta, saved_conn_meta, saved_pos_meta,
		saved_inv_persist, saved_inv_discovered, saved_stand_persist, saved_standing, saved_eq)


func _count_timeline_rows(content: Node) -> int:
	var count := 0
	for child in content.get_children():
		if String(child.name).begins_with("TimelineRow_"):
			count += 1
	return count


func _finish(notebook, inv, eq, standing, saved_notebook: Dictionary, notebook_had_save: bool,
		had_conn_meta: bool, had_pos_meta: bool, saved_conn_meta, saved_pos_meta,
		saved_inv_persist: bool, saved_inv_discovered: Dictionary,
		saved_stand_persist: bool, saved_standing: Dictionary, saved_eq: Dictionary) -> void:
	# Restore live autoload state exactly as it was before the test.
	if had_conn_meta:
		notebook.set_meta("evidence_connections", saved_conn_meta)
	else:
		notebook.remove_meta("evidence_connections")
	if had_pos_meta:
		notebook.set_meta("evidence_card_positions", saved_pos_meta)
	else:
		notebook.remove_meta("evidence_card_positions")
	notebook.load_save_data(saved_notebook)
	if notebook_had_save:
		notebook._save()
	else:
		var abs_path := ProjectSettings.globalize_path(notebook.SAVE_PATH)
		if FileAccess.file_exists(notebook.SAVE_PATH):
			DirAccess.remove_absolute(abs_path)
	inv._discovered = saved_inv_discovered
	inv.persist_enabled = saved_inv_persist
	standing._standing = saved_standing
	standing.persist_enabled = saved_stand_persist
	eq.load_save_data(saved_eq)
	_done = true
	if _fail == 0:
		print("PASS: test_notebook_polish (notebook tabs/busts/clues/notes/timeline + evidence board cards/strings/theory persistence)")
	else:
		print("FAILED: test_notebook_polish (%d failures)" % _fail)
	quit(_fail)
