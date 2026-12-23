extends Node

## Single-room (NLT) runtime wiring for suspicion moments and eavesdrop conversations.
##
## Attach to any single-room scene node that exposes `npcs: Array` + `detective`
## (lobby.gd, bedroom.gd, ...). Runs the same pure SuspicionWatcher / EavesdropWatcher
## checks the legacy whole-floor CrestwoodHall hub uses, against the NPCs currently
## present in THIS room only.
##
## Parity with crestwood_hall.gd:
##  - suspicion: discover_clue -> "You witnessed: ..." EventLog -> EvidenceQuality
##    MODERATE/FOUND, catch_range 56.0
##  - eavesdrop: SFXHelper.suspicion -> discover_clue STRONG/TESTIMONIAL -> EventLog
##    overheard lines + 2.5 s dialogue sequence -> Standing -0.05 for both speakers,
##    pair_range 90.0, hear_range 120.0

const SUSPICION_WATCHER := preload("res://scenes/suspicion_watcher.gd")
const EAVESDROP_WATCHER := preload("res://scenes/eavesdrop_watcher.gd")
const SUSPICION_RANGE := 56.0
const EAVESDROP_PAIR_RANGE := 90.0
const EAVESDROP_HEAR_RANGE := 120.0
const LINE_DELAY_SEC := 2.5

var host: Node2D = null
var _suspicion_fired: Dictionary = {}
var _conversation_fired: Dictionary = {}
var _evidence_quality: Node = null


func setup(host_node: Node2D) -> void:
	host = host_node


func _ready() -> void:
	if host == null:
		host = get_parent() as Node2D
	_evidence_quality = get_node_or_null("/root/EvidenceQuality")


func reset_fired() -> void:
	_suspicion_fired.clear()
	_conversation_fired.clear()


func suspicion_fired() -> Dictionary:
	return _suspicion_fired.duplicate()


func conversation_fired() -> Dictionary:
	return _conversation_fired.duplicate()


func _process(_delta: float) -> void:
	if host == null or not is_instance_valid(host):
		return
	var detective := host.get("detective") as Node2D
	if detective == null or not is_instance_valid(detective):
		return
	var npc_list = host.get("npcs")
	if not (npc_list is Array) or npc_list.is_empty():
		return
	var npc_positions: Dictionary = {}
	for npc in npc_list:
		if npc == null or not is_instance_valid(npc) or not (npc is Node2D):
			continue
		var npc_id: String = str((npc as Node2D).get("npc_id"))
		if npc_id == "" or npc_id == "<null>":
			continue
		npc_positions[npc_id] = (npc as Node2D).global_position
	if npc_positions.is_empty():
		return
	if _evidence_quality == null and is_inside_tree():
		_evidence_quality = get_node_or_null("/root/EvidenceQuality")
	_check_suspicion(detective.global_position, npc_positions)
	_check_eavesdrop(detective.global_position, npc_positions)


func _check_suspicion(detective_pos: Vector2, npc_positions: Dictionary) -> void:
	var caught: Array = SUSPICION_WATCHER.check(
		SuspicionData.moments(), Scheduler.get_hour(), detective_pos,
		npc_positions, _suspicion_fired, SUSPICION_RANGE)
	for mid in caught:
		_suspicion_fired[str(mid)] = true
		for m in SuspicionData.moments():
			if str(m["id"]) == str(mid):
				var clue_id: String = str(m["reveal_clue"])
				if Investigation.discover_clue(clue_id):
					EventLog.log_action("You witnessed: %s" % str(m["description"]), "witness")
					if _evidence_quality != null:
						_evidence_quality.record(clue_id,
							_evidence_quality.EvidenceQuality.MODERATE,
							_evidence_quality.EvidenceSource.FOUND)


func _check_eavesdrop(detective_pos: Vector2, npc_positions: Dictionary) -> void:
	var heard: Array = EAVESDROP_WATCHER.check(
		GossipData.conversations(), npc_positions, detective_pos,
		_conversation_fired, EAVESDROP_PAIR_RANGE, EAVESDROP_HEAR_RANGE)
	for cid in heard:
		_conversation_fired[str(cid)] = true
		for convo in GossipData.conversations():
			if str(convo["id"]) == str(cid):
				_play_sfx("suspicion")
				var clue: String = str(convo["reveal_clue"])
				if clue != "" and Investigation.discover_clue(clue):
					EventLog.log_action("You overheard something revealing...", "overheard")
					if _evidence_quality != null:
						_evidence_quality.record(clue,
							_evidence_quality.EvidenceQuality.STRONG,
							_evidence_quality.EvidenceSource.TESTIMONIAL)
					_play_conversation(convo)
					Standing.adjust(str(convo["npc_a"]), -0.05)
					Standing.adjust(str(convo["npc_b"]), -0.05)


func _play_conversation(convo: Dictionary) -> void:
	_play_sfx("interrogation_start")
	var lines = convo.get("lines", [])
	if not (lines is Array):
		return
	for line in lines:
		if not is_inside_tree():
			return
		var speaker_id: String = str(line["speaker"])
		var speaker_name: String = _npc_display_name(speaker_id)
		var dialog := get_node_or_null("/root/DialogSystem")
		if dialog != null and dialog.has_method("show_dialogue"):
			dialog.show_dialogue(speaker_name, str(line["text"]))
		EventLog.log_action("[Overheard] %s: %s" % [speaker_name, str(line["text"])], "overheard")
		var tree := get_tree()
		if tree == null:
			return
		await tree.create_timer(LINE_DELAY_SEC).timeout
		if not is_instance_valid(self) or not is_inside_tree():
			return


func _play_sfx(method_name: String) -> void:
	var sfx := get_node_or_null("/root/SFXHelper")
	if sfx != null and sfx.has_method(method_name):
		sfx.call(method_name)


func _npc_display_name(npc_id: String) -> String:
	if host != null and is_instance_valid(host):
		var npc_list = host.get("npcs")
		if npc_list is Array:
			for npc in npc_list:
				if npc != null and is_instance_valid(npc) and str(npc.get("npc_id")) == npc_id:
					var display_name = npc.get("display_name")
					if display_name != null and str(display_name) != "":
						return str(display_name)
	return npc_id
