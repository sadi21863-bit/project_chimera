extends CanvasLayer

## Detective's Notebook — clues, notes, suspect profiles, and timeline.

signal close_requested

enum Tab { CLUES, SUSPECTS, NOTES, TIMELINE }

var _active_tab: Tab = Tab.CLUES
var _selected_clue_id: String = ""
var _selected_suspect_id: String = ""

@onready var _panel: PanelContainer = $Panel
@onready var _title: Label = $Panel/VBox/Title
@onready var _tab_bar: HBoxContainer = $Panel/VBox/TabBar
@onready var _content: ScrollContainer = $Panel/VBox/Content
@onready var _content_vbox: VBoxContainer = $Panel/VBox/Content/VBox
@onready var _close_btn: Button = $Panel/VBox/CloseButton

var _tab_buttons: Dictionary = {}


func _ready() -> void:
	_build_tab_bar()
	_close_btn.pressed.connect(_on_close)
	visible = false


func _build_tab_bar() -> void:
	for child in _tab_bar.get_children():
		child.queue_free()
	var tab_names := ["Clues", "Suspects", "Notes", "Timeline"]
	var tab_ids := [Tab.CLUES, Tab.SUSPECTS, Tab.NOTES, Tab.TIMELINE]
	for i in range(tab_names.size()):
		var btn := Button.new()
		btn.text = tab_names[i]
		btn.toggle_mode = true
		btn.pressed.connect(_on_tab_pressed.bind(tab_ids[i]))
		_tab_bar.add_child(btn)
		_tab_buttons[tab_ids[i]] = btn


func open(tab: Tab = Tab.CLUES) -> void:
	visible = true
	_active_tab = tab
	_refresh()


func set_open(open: bool) -> void:
	visible = open


func _on_close() -> void:
	visible = false
	close_requested.emit()


func _on_tab_pressed(tab: Tab) -> void:
	_active_tab = tab
	_refresh()


func _refresh() -> void:
	_update_tab_buttons()
	_title.text = _get_tab_title()
	_clear_content()
	match _active_tab:
		Tab.CLUES:
			_render_clues_tab()
		Tab.SUSPECTS:
			_render_suspects_tab()
		Tab.NOTES:
			_render_notes_tab()
		Tab.TIMELINE:
			_render_timeline_tab()


func _update_tab_buttons() -> void:
	for tab_id in _tab_buttons:
		var btn: Button = _tab_buttons[tab_id]
		btn.button_pressed = tab_id == _active_tab


func _get_tab_title() -> String:
	match _active_tab:
		Tab.CLUES:
			return "NOTEBOOK — Evidence (%d clues found)" % Notebook.clues.size()
		Tab.SUSPECTS:
			return "NOTEBOOK — Suspect Profiles"
		Tab.NOTES:
			return "NOTEBOOK — My Notes (%d)" % Notebook.notes.size()
		Tab.TIMELINE:
			return "NOTEBOOK — Investigation Timeline"
	return "NOTEBOOK"


func _clear_content() -> void:
	for child in _content_vbox.get_children():
		child.queue_free()


# ─── CLUES TAB ────────────────────────────────────────────────────────────────

func _render_clues_tab() -> void:
	if Notebook.clues.is_empty():
		_add_placeholder("No clues discovered yet. Explore the dorm to find evidence.")
		return
	for clue in Notebook.clues:
		var card := _make_card()
		var title_lbl := Label.new()
		title_lbl.text = clue["title"]
		title_lbl.add_theme_font_size_override("font_size", 16)
		title_lbl.add_theme_color_override("font_color", Color(0.92, 0.88, 0.8))
		card.add_child(title_lbl)

		var meta_lbl := Label.new()
		meta_lbl.text = "Room: %s | Found: Day %s, %s" % [
			clue["room"].replace("_", " ").capitalize(),
			str(clue.get("discovered_day", "?")),
			clue.get("discovered_at", "?"),
		]
		meta_lbl.add_theme_font_size_override("font_size", 12)
		meta_lbl.add_theme_color_override("font_color", Color(0.7, 0.65, 0.55))
		card.add_child(meta_lbl)

		var impl_lbl := Label.new()
		var impl_names: Array[String] = []
		for sid in clue["implicates"]:
			if CaseData.SUSPECTS.has(sid):
				impl_names.append(CaseData.SUSPECTS[sid]["name"])
		impl_lbl.text = "Implicates: %s" % (", ".join(impl_names) if impl_names.size() > 0 else "Unknown")
		impl_lbl.add_theme_font_size_override("font_size", 12)
		impl_lbl.add_theme_color_override("font_color", Color(0.8, 0.6, 0.4))
		card.add_child(impl_lbl)

		if not clue.get("notes", "").is_empty():
			var notes_lbl := Label.new()
			notes_lbl.text = "Your notes: %s" % clue["notes"]
			notes_lbl.add_theme_font_size_override("font_size", 12)
			notes_lbl.add_theme_color_override("font_color", Color(0.6, 0.8, 0.6))
			notes_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			card.add_child(notes_lbl)

		var note_btn := Button.new()
		note_btn.text = "Add Note"
		note_btn.pressed.connect(_on_add_note_for_clue.bind(clue["clue_id"]))
		card.add_child(note_btn)

		_content_vbox.add_child(card)


func _on_add_note_for_clue(clue_id: String) -> void:
	_selected_clue_id = clue_id
	_show_note_inputDialog("Add a note for this clue:", "")


# ─── SUSPECTS TAB ─────────────────────────────────────────────────────────────

func _render_suspects_tab() -> void:
	for suspect_id in CaseData.SUSPECTS:
		var info: Dictionary = CaseData.SUSPECTS[suspect_id]
		var card := _make_card()

		var name_lbl := Label.new()
		name_lbl.text = info["name"]
		name_lbl.add_theme_font_size_override("font_size", 18)
		name_lbl.add_theme_color_override("font_color", Color(0.92, 0.88, 0.8))
		card.add_child(name_lbl)

		var strength: int = CaseFile.case_strength(suspect_id)
		var threshold: int = info["threshold"]
		var status_lbl := Label.new()
		status_lbl.text = "Evidence: %d/%d | %s" % [
			strength, threshold,
			"Sufficient" if CaseFile.can_accuse(suspect_id) else "Needs more evidence"
		]
		status_lbl.add_theme_font_size_override("font_size", 13)
		var status_color := Color(0.6, 0.8, 0.6) if CaseFile.can_accuse(suspect_id) else Color(0.8, 0.6, 0.4)
		status_lbl.add_theme_color_override("font_color", status_color)
		card.add_child(status_lbl)

		var standing_val: float = Standing.get_standing(suspect_id)
		var standing_lbl := Label.new()
		standing_lbl.text = "Standing: %s (%.2f)" % [_standing_label(standing_val), standing_val]
		standing_lbl.add_theme_font_size_override("font_size", 12)
		standing_lbl.add_theme_color_override("font_color", Color(0.7, 0.65, 0.55))
		card.add_child(standing_lbl)

		var suspect_clues: Array[Dictionary] = Notebook.get_clues_for_suspect(suspect_id)
		if suspect_clues.size() > 0:
			var clues_header := Label.new()
			clues_header.text = "Known evidence:"
			clues_header.add_theme_font_size_override("font_size", 12)
			clues_header.add_theme_color_override("font_color", Color(0.7, 0.65, 0.55))
			card.add_child(clues_header)
			for c in suspect_clues:
				var clue_lbl := Label.new()
				clue_lbl.text = "  • %s (%s)" % [c["title"], c["room"].replace("_", " ").capitalize()]
				clue_lbl.add_theme_font_size_override("font_size", 12)
				clue_lbl.add_theme_color_override("font_color", Color(0.8, 0.8, 0.6))
				card.add_child(clue_lbl)

		var note_btn := Button.new()
		note_btn.text = "Add Note"
		note_btn.pressed.connect(_on_add_note_for_suspect.bind(suspect_id))
		card.add_child(note_btn)

		_content_vbox.add_child(card)


func _on_add_note_for_suspect(suspect_id: String) -> void:
	_selected_suspect_id = suspect_id
	_show_note_inputDialog("Add a note about %s:" % CaseData.SUSPECTS[suspect_id]["name"], "")


func _standing_label(val: float) -> String:
	if val >= 0.3:
		return "Friendly"
	elif val >= 0.0:
		return "Neutral"
	elif val >= -0.3:
		return "Wary"
	else:
		return "Hostile"


# ─── NOTES TAB ────────────────────────────────────────────────────────────────

func _render_notes_tab() -> void:
	var add_btn := Button.new()
	add_btn.text = "+ New Note"
	add_btn.pressed.connect(_on_add_general_note)
	_content_vbox.add_child(add_btn)

	if Notebook.notes.is_empty():
		_add_placeholder("No notes yet. Use 'Add Note' on clues and suspects, or create general notes here.")
		return

	for note in Notebook.notes:
		var card := _make_card()
		var text_lbl := Label.new()
		text_lbl.text = note["text"]
		text_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		text_lbl.add_theme_font_size_override("font_size", 14)
		text_lbl.add_theme_color_override("font_color", Color(0.92, 0.88, 0.8))
		card.add_child(text_lbl)

		var meta_lbl := Label.new()
		var source := ""
		if not note.get("clue_id", "").is_empty():
			for c in Notebook.clues:
				if c["clue_id"] == note["clue_id"]:
					source = " | About: %s" % c["title"]
					break
		meta_lbl.text = "Day %s, %s%s" % [str(note.get("created_day", "?")), note.get("created_at", "?"), source]
		meta_lbl.add_theme_font_size_override("font_size", 11)
		meta_lbl.add_theme_color_override("font_color", Color(0.6, 0.55, 0.45))
		card.add_child(meta_lbl)

		var row := HBoxContainer.new()
		var edit_btn := Button.new()
		edit_btn.text = "Edit"
		edit_btn.pressed.connect(_on_edit_note.bind(note["id"], note["text"]))
		row.add_child(edit_btn)
		var del_btn := Button.new()
		del_btn.text = "Delete"
		del_btn.pressed.connect(_on_delete_note.bind(note["id"]))
		row.add_child(del_btn)
		card.add_child(row)

		_content_vbox.add_child(card)


func _on_add_general_note() -> void:
	_selected_clue_id = ""
	_selected_suspect_id = ""
	_show_note_inputDialog("New note:", "")


func _on_edit_note(note_id: String, current_text: String) -> void:
	_selected_clue_id = ""
	_selected_suspect_id = ""
	_show_note_inputDialog("Edit note:", current_text, func(text: String): Notebook.update_note(note_id, text))


func _on_delete_note(note_id: String) -> void:
	Notebook.remove_note(note_id)
	_refresh()


# ─── TIMELINE TAB ─────────────────────────────────────────────────────────────

func _render_timeline_tab() -> void:
	if Notebook.timeline.is_empty():
		_add_placeholder("No events recorded yet. Your investigation timeline will appear here.")
		return

	var filter_row := HBoxContainer.new()
	var all_btn := Button.new()
	all_btn.text = "All"
	all_btn.pressed.connect(func(): _render_timeline_filtered(""))
	filter_row.add_child(all_btn)
	var clue_btn := Button.new()
	clue_btn.text = "Clues"
	clue_btn.pressed.connect(func(): _render_timeline_filtered("clue"))
	filter_row.add_child(clue_btn)
	var note_btn := Button.new()
	note_btn.text = "Notes"
	note_btn.pressed.connect(func(): _render_timeline_filtered("note"))
	filter_row.add_child(note_btn)
	_content_vbox.add_child(filter_row)

	_render_timeline_filtered("")


func _render_timeline_filtered(category: String) -> void:
	for child in _content_vbox.get_children():
		if child is HBoxContainer:
			continue  # keep filter row
		child.queue_free()

	var events := Notebook.get_timeline_filtered(category)
	events.reverse()  # newest first
	for entry in events:
		var row := HBoxContainer.new()

		var time_lbl := Label.new()
		time_lbl.text = "Day %s %s" % [str(entry.get("day", "?")), entry.get("time", "")]
		time_lbl.add_theme_font_size_override("font_size", 12)
		time_lbl.add_theme_color_override("font_color", Color(0.6, 0.55, 0.45))
		time_lbl.custom_minimum_size.x = 140
		row.add_child(time_lbl)

		var event_lbl := Label.new()
		event_lbl.text = entry.get("event", "")
		event_lbl.add_theme_font_size_override("font_size", 13)
		var event_color := Color(0.8, 0.8, 0.6)
		if entry.get("category", "") == "clue":
			event_color = Color(0.9, 0.75, 0.4)
		elif entry.get("category", "") == "note":
			event_color = Color(0.6, 0.8, 0.6)
		event_lbl.add_theme_color_override("font_color", event_color)
		event_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(event_lbl)

		_content_vbox.add_child(row)


# ─── HELPERS ──────────────────────────────────────────────────────────────────

func _make_card() -> VBoxContainer:
	var card := PanelContainer.new()
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.16, 0.14, 0.12, 0.9)
	style.border_color = Color(0.4, 0.32, 0.2, 0.6)
	style.set_border_width_all(1)
	style.set_corner_radius_all(4)
	style.set_content_margin_all(10)
	card.add_theme_stylebox_override("panel", style)
	var vbox := VBoxContainer.new()
	vbox.name = "CardVBox"
	vbox.add_theme_constant_override("separation", 4)
	card.add_child(vbox)
	_content_vbox.add_child(card)
	return vbox


func _add_placeholder(text: String) -> void:
	var lbl := Label.new()
	lbl.text = text
	lbl.add_theme_font_size_override("font_size", 14)
	lbl.add_theme_color_override("font_color", Color(0.6, 0.55, 0.45))
	lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	lbl.horizontal_alignment = 1
	_content_vbox.add_child(lbl)


func _show_note_inputDialog(hint: String, prefill: String, callback: Callable = Callable()) -> void:
	var dialog := AcceptDialog.new()
	dialog.title = "Detective's Notebook"
	dialog.size = Vector2i(400, 150)
	var input := LineEdit.new()
	input.text = prefill
	input.placeholder_text = hint
	input.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	dialog.add_child(input)
	add_child(dialog)
	dialog.confirmed.connect(func():
		var text: String = input.text.strip_edges()
		if text.is_empty():
			return
		if callback.is_valid():
			callback.call(text)
		elif not _selected_clue_id.is_empty():
			Notebook.add_note(text, _selected_clue_id)
		elif not _selected_suspect_id.is_empty():
			Notebook.add_note(text)
		else:
			Notebook.add_note(text)
		_refresh()
		dialog.queue_free()
	)
	dialog.canceled.connect(func(): dialog.queue_free())
	dialog.popup_centered()
