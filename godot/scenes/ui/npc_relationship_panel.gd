extends CanvasLayer

## Displays NPC relationship levels: trust, suspicion, cooperation.
## Press R to toggle.

@onready var _panel: PanelContainer = $PanelContainer
@onready var _vbox: VBoxContainer = $PanelContainer/VBoxContainer
@onready var _title: Label = $PanelContainer/VBoxContainer/Title

const ROW_SCENE := preload("res://scenes/ui/npc_relationship_row.tscn")

var _rows := {}  # { npc_id: row_node }
var _open := false


func _ready() -> void:
	_panel.visible = false
	_build_rows()


func _build_rows() -> void:
	for npc_id in NPCRelationships.NPC_IDS:
		var row = ROW_SCENE.instantiate()
		_vbox.add_child(row)
		_rows[npc_id] = row
		_update_row(npc_id)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("notebook"):
		toggle()


func toggle() -> void:
	_open = not _open
	_panel.visible = _open
	if _open:
		_refresh_all()


func _refresh_all() -> void:
	for npc_id in NPCRelationships.NPC_IDS:
		_update_row(npc_id)


func _update_row(npc_id: String) -> void:
	if npc_id not in _rows:
		return
	var row = _rows[npc_id]
	var trust := NPCRelationships.get_trust(npc_id)
	var suspicion := NPCRelationships.get_suspicion(npc_id)
	var cooperation := NPCRelationships.get_cooperation(npc_id)
	var summary := NPCRelationships.get_relationship_summary(npc_id)
	var color := NPCRelationships.get_relationship_color(npc_id)
	
	row.get_node("Name").text = str(CaseData.SUSPECTS.get(npc_id, {}).get("name", npc_id))
	row.get_node("Trust").text = "T: %.0f%%" % (trust * 100)
	row.get_node("Suspicion").text = "S: %.0f%%" % (suspicion * 100)
	row.get_node("Cooperation").text = "C: %.0f%%" % (cooperation * 100)
	row.get_node("Status").text = summary
	row.get_node("Status").add_theme_color_override("font_color", color)
