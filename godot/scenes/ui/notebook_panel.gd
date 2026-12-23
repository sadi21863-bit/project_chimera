extends CanvasLayer

## Detective's Notebook — clues, notes, suspect profiles, and timeline.
## NLT-style case dashboard: charcoal/brass panel, pill tabs, dossier cards and
## rendered bust portraits on the Suspects tab.

signal close_requested

enum Tab { CLUES, SUSPECTS, NOTES, TIMELINE }

const PORTRAIT_DIR := "res://assets/2d/portraits/"
const SVG_PORTRAIT_DIR := "res://assets/ui/portraits/"

const ROLE_BY_SUSPECT := {
	"alex": "Resident Advisor",
	"jordan": "Theatre Student",
	"sam": "Computer Science Student",
	"riley": "Pre-Med Student",
	"morgan": "Track Athlete",
	"casey": "Art Student",
	"dean": "Campus Security",
}

# Palette shared with the NLT dialogue stage: charcoal, brass, parchment, crimson.
const COL_PARCHMENT := Color(0.93, 0.9, 0.81)
const COL_BRASS := Color(0.77, 0.64, 0.376)
const COL_BRASS_BRIGHT := Color(0.95, 0.86, 0.62)
const COL_MUTED := Color(0.67, 0.62, 0.52)
const COL_CRIMSON := Color(0.56, 0.23, 0.25)
const COL_CARD_BG := Color(0.11, 0.095, 0.08, 0.94)
const COL_GOOD := Color(0.62, 0.8, 0.58)
const COL_WARN := Color(0.85, 0.68, 0.42)

var _active_tab: Tab = Tab.CLUES
var _selected_clue_id: String = ""
var _selected_suspect_id: String = ""
var _timeline_filter: String = ""
var _timeline_filter_buttons: Dictionary = {}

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
		_tab_bar.remove_child(child)
		child.queue_free()
	_tab_buttons.clear()
	var tab_names := ["Clues", "Suspects", "Notes", "Timeline"]
	var tab_ids := [Tab.CLUES, Tab.SUSPECTS, Tab.NOTES, Tab.TIMELINE]
	for i in range(tab_names.size()):
		var btn := Button.new()
		btn.name = "Tab_%s" % tab_names[i]
		btn.text = tab_names[i]
		btn.toggle_mode = true
		btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		btn.custom_minimum_size = Vector2(0, 38)
		btn.add_theme_font_size_override("font_size", 15)
		btn.add_theme_color_override("font_color", COL_PARCHMENT)
		btn.add_theme_color_override("font_hover_color", COL_BRASS_BRIGHT)
		btn.add_theme_color_override("font_focus_color", COL_PARCHMENT)
		btn.add_theme_color_override("font_pressed_color", Color(0.07, 0.055, 0.04))
		btn.add_theme_color_override("font_hover_pressed_color", Color(0.07, 0.055, 0.04))
		btn.add_theme_stylebox_override("normal", _make_tab_style(false, false))
		btn.add_theme_stylebox_override("hover", _make_tab_style(false, true))
		btn.add_theme_stylebox_override("pressed", _make_tab_style(true, false))
		btn.add_theme_stylebox_override("hover_pressed", _make_tab_style(true, false))
		btn.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
		btn.pressed.connect(_on_tab_pressed.bind(tab_ids[i]))
		_tab_bar.add_child(btn)
		_tab_buttons[tab_ids[i]] = btn


func _make_tab_style(active: bool, hover: bool) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.set_corner_radius_all(16)
	style.content_margin_left = 12.0
	style.content_margin_top = 7.0
	style.content_margin_right = 12.0
	style.content_margin_bottom = 7.0
	style.set_border_width_all(1)
	if active:
		style.bg_color = Color(0.78, 0.62, 0.34, 0.97)
		style.border_color = Color(0.95, 0.86, 0.62, 1.0)
	elif hover:
		style.bg_color = Color(0.17, 0.14, 0.11, 0.98)
		style.border_color = Color(0.77, 0.64, 0.376, 0.85)
	else:
		style.bg_color = Color(0.09, 0.08, 0.07, 0.9)
		style.border_color = Color(0.33, 0.28, 0.2, 0.8)
	return style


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
		_content_vbox.remove_child(child)
		child.queue_free()
	_timeline_filter_buttons.clear()


# ─── CLUES TAB ────────────────────────────────────────────────────────────────

func _render_clues_tab() -> void:
	if Notebook.clues.is_empty():
		_add_placeholder("No clues discovered yet. Explore the dorm to find evidence.")
		return
	for clue in Notebook.clues:
		var clue_id: String = str(clue.get("clue_id", ""))
		var card := _make_card("ClueCard_%s" % clue_id)

		var head := HBoxContainer.new()
		head.name = "HeaderRow"
		head.add_theme_constant_override("separation", 8)
		var title_lbl := Label.new()
		title_lbl.name = "TitleLabel"
		title_lbl.text = str(clue.get("title", clue_id))
		title_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		title_lbl.add_theme_font_size_override("font_size", 18)
		title_lbl.add_theme_color_override("font_color", COL_PARCHMENT)
		title_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		head.add_child(title_lbl)
		var quality_name := _clue_quality_name(clue_id)
		var quality_lbl := _make_pill_label(quality_name.to_upper(), _quality_color(quality_name))
		quality_lbl.name = "QualityLabel"
		head.add_child(quality_lbl)
		card.add_child(head)

		var meta_lbl := Label.new()
		meta_lbl.name = "MetaLabel"
		meta_lbl.text = "Room: %s  •  Source: %s  •  Found: Day %s, %s" % [
			str(clue.get("room", "")).replace("_", " ").capitalize(),
			_clue_source_name(clue_id),
			str(clue.get("discovered_day", "?")),
			str(clue.get("discovered_at", "?")),
		]
		meta_lbl.theme_type_variation = "Small"
		meta_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		card.add_child(meta_lbl)

		var impl_lbl := Label.new()
		impl_lbl.name = "ImplicatesLabel"
		var impl_names: Array[String] = []
		for sid in clue.get("implicates", []):
			if CaseData.SUSPECTS.has(sid):
				impl_names.append(CaseData.SUSPECTS[sid]["name"])
		impl_lbl.text = "Implicates: %s" % (", ".join(impl_names) if impl_names.size() > 0 else "Unknown")
		impl_lbl.theme_type_variation = "Small"
		impl_lbl.add_theme_color_override("font_color", Color(0.84, 0.64, 0.42))
		card.add_child(impl_lbl)

		if not str(clue.get("notes", "")).is_empty():
			var notes_lbl := Label.new()
			notes_lbl.name = "ClueNotesLabel"
			notes_lbl.text = "Your notes: %s" % clue["notes"]
			notes_lbl.theme_type_variation = "Small"
			notes_lbl.add_theme_color_override("font_color", Color(0.66, 0.82, 0.64))
			notes_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			card.add_child(notes_lbl)

		var note_btn := Button.new()
		note_btn.name = "AddNoteButton"
		note_btn.text = "Add Note"
		note_btn.size_flags_horizontal = Control.SIZE_SHRINK_END
		note_btn.add_theme_font_size_override("font_size", 14)
		note_btn.pressed.connect(_on_add_note_for_clue.bind(clue_id))
		card.add_child(note_btn)


func _clue_quality_name(clue_id: String) -> String:
	var eq := get_node_or_null("/root/EvidenceQuality")
	if eq != null and eq.has_method("get_quality_name"):
		return str(eq.get_quality_name(clue_id))
	return "Moderate"


func _clue_source_name(clue_id: String) -> String:
	var eq := get_node_or_null("/root/EvidenceQuality")
	if eq != null and eq.has_method("get_source_name"):
		return str(eq.get_source_name(clue_id))
	return "Found"


func _quality_color(quality_name: String) -> Color:
	match quality_name.to_lower():
		"weak":
			return Color(0.62, 0.58, 0.52)
		"strong":
			return Color(0.86, 0.56, 0.30)
		"definitive":
			return Color(0.86, 0.35, 0.32)
		_:
			return COL_BRASS


func _on_add_note_for_clue(clue_id: String) -> void:
	_selected_clue_id = clue_id
	_show_note_inputDialog("Add a note for this clue:", "")


# ─── SUSPECTS TAB ─────────────────────────────────────────────────────────────

func _render_suspects_tab() -> void:
	var npc_rel := get_node_or_null("/root/NPCRelationships")
	for suspect_id in CaseData.SUSPECTS:
		var info: Dictionary = CaseData.SUSPECTS[suspect_id]
		var card := _make_card("SuspectCard_%s" % suspect_id, Color(0.84, 0.58, 0.32))

		var top := HBoxContainer.new()
		top.name = "TopRow"
		top.add_theme_constant_override("separation", 12)

		var portrait_frame := PanelContainer.new()
		portrait_frame.name = "PortraitFrame"
		portrait_frame.custom_minimum_size = Vector2(104, 104)
		portrait_frame.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
		portrait_frame.add_theme_stylebox_override("panel", _make_portrait_frame_style())
		portrait_frame.add_child(_make_portrait(suspect_id))
		top.add_child(portrait_frame)

		var info_vbox := VBoxContainer.new()
		info_vbox.name = "InfoVBox"
		info_vbox.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		info_vbox.add_theme_constant_override("separation", 3)

		var name_lbl := Label.new()
		name_lbl.name = "NameLabel"
		name_lbl.text = str(info.get("name", suspect_id))
		name_lbl.theme_type_variation = "Header"
		info_vbox.add_child(name_lbl)

		var role_lbl := Label.new()
		role_lbl.name = "RoleLabel"
		role_lbl.text = str(ROLE_BY_SUSPECT.get(suspect_id, "Crestwood Hall Resident"))
		role_lbl.theme_type_variation = "Small"
		role_lbl.add_theme_color_override("font_color", COL_BRASS)
		info_vbox.add_child(role_lbl)

		var strength: int = CaseFile.case_strength(suspect_id)
		var threshold: int = info["threshold"]
		var status_lbl := Label.new()
		status_lbl.name = "EvidenceLabel"
		status_lbl.text = "Evidence: %d/%d | %s" % [
			strength, threshold,
			"Sufficient" if CaseFile.can_accuse(suspect_id) else "Needs more evidence"
		]
		status_lbl.theme_type_variation = "Small"
		var status_color := COL_GOOD if CaseFile.can_accuse(suspect_id) else COL_WARN
		status_lbl.add_theme_color_override("font_color", status_color)
		info_vbox.add_child(status_lbl)

		var standing_val: float = Standing.get_standing(suspect_id)
		var standing_lbl := Label.new()
		standing_lbl.name = "StandingLabel"
		standing_lbl.text = "Standing: %s (%.2f)" % [_standing_label(standing_val), standing_val]
		standing_lbl.theme_type_variation = "Small"
		info_vbox.add_child(standing_lbl)

		if npc_rel != null and npc_rel.has_method("get_trust"):
			var rel_lbl := Label.new()
			rel_lbl.name = "RelationsLabel"
			rel_lbl.text = "Trust %d%%  •  Suspicion %d%%  •  Cooperation %d%%" % [
				roundi(float(npc_rel.get_trust(suspect_id)) * 100.0),
				roundi(float(npc_rel.get_suspicion(suspect_id)) * 100.0),
				roundi(float(npc_rel.get_cooperation(suspect_id)) * 100.0),
			]
			rel_lbl.theme_type_variation = "Small"
			rel_lbl.add_theme_color_override("font_color", COL_MUTED)
			info_vbox.add_child(rel_lbl)

		top.add_child(info_vbox)
		card.add_child(top)

		# Profile notes stay non-spoiling: surface secret + apparent motive only,
		# never the clue "truth" or a suspect's innocent explanation.
		var secret := str(info.get("secret", ""))
		if not secret.is_empty():
			var secret_lbl := Label.new()
			secret_lbl.name = "SecretLabel"
			secret_lbl.text = "Known secret: %s" % secret
			secret_lbl.theme_type_variation = "Small"
			secret_lbl.add_theme_color_override("font_color", Color(0.82, 0.78, 0.68))
			secret_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			card.add_child(secret_lbl)

		var motive := str(info.get("false_motive", ""))
		if not motive.is_empty():
			var motive_lbl := Label.new()
			motive_lbl.name = "MotiveLabel"
			motive_lbl.text = "Apparent motive: %s" % motive
			motive_lbl.theme_type_variation = "Small"
			motive_lbl.add_theme_color_override("font_color", Color(0.84, 0.62, 0.42))
			motive_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			card.add_child(motive_lbl)

		var suspect_clues: Array[Dictionary] = Notebook.get_clues_for_suspect(suspect_id)
		if suspect_clues.size() > 0:
			var clues_header := Label.new()
			clues_header.name = "KnownEvidenceHeader"
			clues_header.text = "Known evidence:"
			clues_header.theme_type_variation = "Small"
			clues_header.add_theme_color_override("font_color", COL_BRASS)
			card.add_child(clues_header)
			for c in suspect_clues:
				var clue_lbl := Label.new()
				clue_lbl.name = "KnownEvidence_%s" % str(c.get("clue_id", ""))
				clue_lbl.text = "  • %s (%s)" % [c["title"], str(c["room"]).replace("_", " ").capitalize()]
				clue_lbl.theme_type_variation = "Small"
				clue_lbl.add_theme_color_override("font_color", Color(0.82, 0.8, 0.66))
				clue_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
				card.add_child(clue_lbl)

		var note_btn := Button.new()
		note_btn.name = "AddNoteButton"
		note_btn.text = "Add Note"
		note_btn.size_flags_horizontal = Control.SIZE_SHRINK_END
		note_btn.add_theme_font_size_override("font_size", 14)
		note_btn.pressed.connect(_on_add_note_for_suspect.bind(suspect_id))
		card.add_child(note_btn)


func _make_portrait(suspect_id: String) -> Control:
	var tex := _load_portrait_texture(suspect_id)
	if tex != null:
		var rect := TextureRect.new()
		rect.name = "Portrait"
		rect.texture = tex
		rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		rect.custom_minimum_size = Vector2(96, 96)
		rect.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
		return rect
	# No render or SVG available: grayscale monogram fallback.
	var fallback := PanelContainer.new()
	fallback.name = "Portrait"
	fallback.custom_minimum_size = Vector2(96, 96)
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.2, 0.2, 0.2, 0.95)
	style.border_color = Color(0.42, 0.42, 0.42, 0.9)
	style.set_border_width_all(1)
	style.set_corner_radius_all(4)
	fallback.add_theme_stylebox_override("panel", style)
	var initial := Label.new()
	initial.name = "InitialLabel"
	initial.text = suspect_id.left(1).to_upper() if not suspect_id.is_empty() else "?"
	initial.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	initial.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	initial.add_theme_font_size_override("font_size", 36)
	initial.add_theme_color_override("font_color", Color(0.72, 0.72, 0.72))
	fallback.add_child(initial)
	return fallback


func _load_portrait_texture(suspect_id: String) -> Texture2D:
	if suspect_id.is_empty():
		return null
	var bust_path := PORTRAIT_DIR + suspect_id + "_bust_neutral.png"
	if ResourceLoader.exists(bust_path):
		var bust := load(bust_path)
		if bust is Texture2D:
			return bust
	var svg_path := SVG_PORTRAIT_DIR + suspect_id + ".svg"
	if ResourceLoader.exists(svg_path):
		var svg := load(svg_path)
		if svg is Texture2D:
			return svg
	return null


func _make_portrait_frame_style() -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.07, 0.06, 0.05, 0.96)
	style.border_color = Color(0.77, 0.64, 0.376, 0.8)
	style.set_border_width_all(2)
	style.set_corner_radius_all(6)
	style.set_content_margin_all(3)
	style.shadow_color = Color(0, 0, 0, 0.4)
	style.shadow_size = 4
	return style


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
	var add_row := HBoxContainer.new()
	add_row.name = "NoteActionsRow"
	var add_btn := Button.new()
	add_btn.name = "NewNoteButton"
	add_btn.text = "+ New Note"
	add_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_style_accent_button(add_btn)
	add_btn.pressed.connect(_on_add_general_note)
	add_row.add_child(add_btn)
	_content_vbox.add_child(add_row)

	if Notebook.notes.is_empty():
		_add_placeholder("No notes yet. Use 'Add Note' on clues and suspects, or create general notes here.")
		return

	for note in Notebook.notes:
		var card := _make_card("NoteCard_%s" % str(note.get("id", "")))
		var text_lbl := Label.new()
		text_lbl.name = "NoteText"
		text_lbl.text = note["text"]
		text_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		text_lbl.add_theme_color_override("font_color", COL_PARCHMENT)
		card.add_child(text_lbl)

		var meta_lbl := Label.new()
		meta_lbl.name = "NoteMeta"
		var source := ""
		if not note.get("clue_id", "").is_empty():
			for c in Notebook.clues:
				if c["clue_id"] == note["clue_id"]:
					source = " | About: %s" % c["title"]
					break
		meta_lbl.text = "Day %s, %s%s" % [str(note.get("created_day", "?")), note.get("created_at", "?"), source]
		meta_lbl.theme_type_variation = "Small"
		card.add_child(meta_lbl)

		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 8)
		var edit_btn := Button.new()
		edit_btn.name = "EditButton"
		edit_btn.text = "Edit"
		edit_btn.add_theme_font_size_override("font_size", 14)
		edit_btn.pressed.connect(_on_edit_note.bind(note["id"], note["text"]))
		row.add_child(edit_btn)
		var del_btn := Button.new()
		del_btn.name = "DeleteButton"
		del_btn.text = "Delete"
		del_btn.add_theme_font_size_override("font_size", 14)
		del_btn.pressed.connect(_on_delete_note.bind(note["id"]))
		row.add_child(del_btn)
		card.add_child(row)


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
	_timeline_filter = ""
	if Notebook.timeline.is_empty():
		_add_placeholder("No events recorded yet. Your investigation timeline will appear here.")
		return

	var filter_row := HBoxContainer.new()
	filter_row.name = "TimelineFilterRow"
	filter_row.add_theme_constant_override("separation", 6)
	var filters := [["All", ""], ["Clues", "clue"], ["Notes", "note"]]
	for f in filters:
		var btn := Button.new()
		btn.name = "Filter%s" % f[0]
		btn.text = f[0]
		btn.toggle_mode = true
		btn.custom_minimum_size = Vector2(84, 30)
		btn.add_theme_font_size_override("font_size", 13)
		btn.pressed.connect(_render_timeline_filtered.bind(f[1]))
		filter_row.add_child(btn)
		_timeline_filter_buttons[f[1]] = btn
	_content_vbox.add_child(filter_row)

	_render_timeline_filtered("")


func _render_timeline_filtered(category: String) -> void:
	_timeline_filter = category
	for tab_filter in _timeline_filter_buttons:
		var btn: Button = _timeline_filter_buttons[tab_filter]
		btn.button_pressed = tab_filter == category
	for child in _content_vbox.get_children():
		if child is HBoxContainer:
			continue  # keep filter row
		_content_vbox.remove_child(child)
		child.queue_free()

	var events := Notebook.get_timeline_filtered(category)
	if events.is_empty():
		_add_placeholder("No events in this category yet.")
		return
	events.reverse()  # newest first
	for i in range(events.size()):
		var entry: Dictionary = events[i]
		var card := PanelContainer.new()
		card.name = "TimelineRow_%d" % i
		card.add_theme_stylebox_override("panel", _make_timeline_row_style())
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 12)

		var time_lbl := Label.new()
		time_lbl.name = "TimeLabel"
		time_lbl.text = "Day %s  %s" % [str(entry.get("day", "?")), entry.get("time", "")]
		time_lbl.theme_type_variation = "Small"
		time_lbl.add_theme_color_override("font_color", COL_BRASS)
		time_lbl.custom_minimum_size.x = 140
		time_lbl.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
		row.add_child(time_lbl)

		var event_lbl := Label.new()
		event_lbl.name = "EventLabel"
		event_lbl.text = str(entry.get("event", ""))
		event_lbl.theme_type_variation = "Small"
		event_lbl.add_theme_font_size_override("font_size", 14)
		var event_color := Color(0.82, 0.8, 0.7)
		match str(entry.get("category", "")):
			"clue":
				event_color = Color(0.92, 0.78, 0.46)
			"note":
				event_color = Color(0.68, 0.84, 0.66)
			"connection":
				event_color = Color(0.88, 0.52, 0.44)
		event_lbl.add_theme_color_override("font_color", event_color)
		event_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		event_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		row.add_child(event_lbl)

		card.add_child(row)
		_content_vbox.add_child(card)


func _make_timeline_row_style() -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.095, 0.082, 0.07, 0.9)
	style.border_color = Color(0.34, 0.28, 0.19, 0.65)
	style.set_border_width_all(1)
	style.border_width_left = 3
	style.set_corner_radius_all(5)
	style.set_content_margin_all(9)
	return style


# ─── HELPERS ──────────────────────────────────────────────────────────────────

func _make_card(node_name: String = "", accent: Color = COL_BRASS) -> VBoxContainer:
	var card := PanelContainer.new()
	if not node_name.is_empty():
		card.name = node_name
	var style := StyleBoxFlat.new()
	style.bg_color = COL_CARD_BG
	style.border_color = Color(accent.r, accent.g, accent.b, 0.55)
	style.set_border_width_all(1)
	style.border_width_left = 3
	style.set_corner_radius_all(6)
	style.set_content_margin_all(10)
	style.shadow_color = Color(0, 0, 0, 0.3)
	style.shadow_size = 3
	card.add_theme_stylebox_override("panel", style)
	var vbox := VBoxContainer.new()
	vbox.name = "CardVBox"
	vbox.add_theme_constant_override("separation", 4)
	card.add_child(vbox)
	_content_vbox.add_child(card)
	return vbox


func _make_pill_label(text: String, color: Color) -> Label:
	var lbl := Label.new()
	lbl.text = text
	lbl.add_theme_font_size_override("font_size", 11)
	lbl.add_theme_color_override("font_color", color.lightened(0.35))
	var style := StyleBoxFlat.new()
	style.bg_color = Color(color.r, color.g, color.b, 0.22)
	style.border_color = Color(color.r, color.g, color.b, 0.85)
	style.set_border_width_all(1)
	style.set_corner_radius_all(9)
	style.content_margin_left = 8.0
	style.content_margin_right = 8.0
	style.content_margin_top = 2.0
	style.content_margin_bottom = 2.0
	lbl.add_theme_stylebox_override("normal", style)
	lbl.size_flags_horizontal = Control.SIZE_SHRINK_END
	lbl.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	return lbl


func _style_accent_button(btn: Button) -> void:
	var normal := StyleBoxFlat.new()
	normal.bg_color = Color(0.72, 0.57, 0.32, 0.95)
	normal.border_color = Color(0.9, 0.8, 0.56, 0.95)
	normal.set_border_width_all(1)
	normal.set_corner_radius_all(4)
	normal.set_content_margin_all(8)
	var hover := normal.duplicate() as StyleBoxFlat
	hover.bg_color = Color(0.82, 0.66, 0.39, 0.98)
	var pressed := normal.duplicate() as StyleBoxFlat
	pressed.bg_color = Color(0.6, 0.46, 0.25, 1.0)
	btn.add_theme_stylebox_override("normal", normal)
	btn.add_theme_stylebox_override("hover", hover)
	btn.add_theme_stylebox_override("pressed", pressed)
	btn.add_theme_color_override("font_color", Color(0.08, 0.06, 0.04))
	btn.add_theme_color_override("font_hover_color", Color(0.05, 0.04, 0.03))
	btn.add_theme_color_override("font_pressed_color", Color(0.05, 0.04, 0.03))


func _add_placeholder(text: String) -> void:
	var lbl := Label.new()
	lbl.name = "Placeholder"
	lbl.text = text
	lbl.add_theme_color_override("font_color", Color(0.64, 0.59, 0.49))
	lbl.add_theme_font_size_override("font_size", 15)
	lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl.custom_minimum_size = Vector2(0, 70)
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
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
