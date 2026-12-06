extends Node

## TCP server that exposes game state for MCP integration.
## Listens on port 9879 for newline-delimited JSON commands from the MCP server.

const ENHANCED_INTERROGATION = preload("res://scripts/interrogation/enhanced_interrogation_data.gd")

const PORT := 9879

var _server := TCPServer.new()
var _connections: Array[StreamPeerTCP] = []
var _buffers: Array[String] = []


func _ready() -> void:
	var err := _server.listen(PORT)
	if err != OK:
		push_error("MCPBridge: Failed to listen on port %d" % PORT)
		return
	set_process(true)
	print("MCPBridge: Listening on port %d" % PORT)


func _process(_delta: float) -> void:
	if _server.is_connection_available():
		var conn := _server.take_connection()
		if conn != null:
			conn.set_no_delay(true)
			_connections.append(conn)
			_buffers.append("")
			print("MCPBridge: Client connected")
	var to_remove: Array[int] = []
	for i in _connections.size():
		var conn: StreamPeerTCP = _connections[i]
		var status: int = conn.get_status()
		if status != StreamPeerTCP.STATUS_CONNECTED:
			to_remove.append(i)
			continue
		var available: int = conn.get_available_bytes()
		if available > 0:
			var result := conn.get_data(available)
			if result is Array and result.size() == 2:
				var err_code: int = result[0]
				var bytes: PackedByteArray = result[1]
				if err_code == OK and bytes.size() > 0:
					_buffers[i] += bytes.get_string_from_utf8()
					while _buffers[i].contains("\n"):
						var idx := _buffers[i].find("\n")
						var line := _buffers[i].substr(0, idx).strip_edges()
						_buffers[i] = _buffers[i].substr(idx + 1)
						if line.is_empty():
							continue
						_handle_command.call_deferred(conn, line)
	for i in range(to_remove.size() - 1, -1, -1):
		var idx: int = to_remove[i]
		_connections.remove_at(idx)
		_buffers.remove_at(idx)
		print("MCPBridge: Client disconnected")


func _handle_command(conn: StreamPeerTCP, line: String) -> void:
	var parsed = JSON.parse_string(line)
	if parsed == null or not parsed is Dictionary:
		_send_response(conn, {"error": "Invalid JSON"})
		return
	var cmd: String = str(parsed.get("command", ""))
	var args: Dictionary = parsed.get("args", {})
	var response = await _execute_command(cmd, args)
	_send_response(conn, response)


func _execute_command(cmd: String, args: Dictionary) -> Dictionary:
	match cmd:
		"get_state":
			return _get_game_state()
		"travel":
			return _travel(args)
		"talk":
			return _talk(args)
		"search":
			return _search(args)
		"accuse":
			return _accuse(args)
		"interrogate":
			return _interrogate(args)
		"get_npcs":
			return _get_npcs()
		"get_clues":
			return _get_clues()
		"get_endings":
			return _get_endings()
		"get_relationships":
			return _get_relationships()
		"adjust_standing":
			return _adjust_standing(args)
		"get_time":
			return _get_time()
		"get_scheduled_events":
			return _get_scheduled_events(args)
		"get_evidence_quality":
			return _get_evidence_quality()
		"get_search_actions":
			return _get_search_actions(args)
		"rapport":
			return _rapport(args)
		"story_choice":
			return _story_choice(args)
		"examine":
			return _examine(args)
		"screenshot":
			return await _screenshot(args)
		_:
			return {"error": "Unknown command: %s" % cmd}


func _get_game_state() -> Dictionary:
	var state := {}
	state["location"] = LocationManager.current_id if LocationManager else "unknown"
	state["day"] = Scheduler.game_day if Scheduler else 1
	state["hour"] = Scheduler.get_hour() if Scheduler else 7.0
	state["phase"] = GameFlow.phase if GameFlow else 0
	state["standing"] = {}
	if Standing:
		for suspect in CaseData.SUSPECTS:
			state["standing"][suspect] = Standing.get_standing(suspect)
	state["evidence_count"] = Investigation.discovered_count() if Investigation else 0
	state["discovered_clues"] = []
	if Investigation:
		for clue_id in CaseData.CLUES:
			if Investigation.is_discovered(clue_id):
				state["discovered_clues"].append(clue_id)
	return state


func _travel(args: Dictionary) -> Dictionary:
	var dest: String = str(args.get("destination", ""))
	if dest.is_empty():
		return {"error": "No destination specified"}
	if LocationManager:
		LocationManager.travel(dest)
		return {"ok": true, "location": dest}
	return {"error": "LocationManager not available"}


func _talk(args: Dictionary) -> Dictionary:
	var npc_id: String = str(args.get("npc_id", ""))
	if npc_id.is_empty():
		return {"error": "No npc_id specified"}
	var topics := InterrogationData.topics_for(npc_id)
	var response := {"npc_id": npc_id, "topics": []}
	for topic in topics:
		var standing_val: float = Standing.get_standing(npc_id) if Standing else 0.0
		var result: Dictionary = InterrogationData.respond_to_topic(npc_id, str(topic["id"]), standing_val)
		response["topics"].append({
			"id": topic["id"],
			"label": topic["label"],
			"response": result["text"],
			"reveal_clue": result["reveal_clue"],
		})
	return response


func _search(args: Dictionary) -> Dictionary:
	var point_id: String = str(args.get("point_id", ""))
	var action_id: String = str(args.get("action_id", ""))
	if point_id.is_empty():
		return {"error": "No point_id specified"}
	var point_data: Dictionary = SearchData.point(point_id)
	if point_data.is_empty():
		return {"error": "Unknown search point: %s" % point_id}
	var clues_found: Array = []
	var actions_result: Array = []
	var flavor_text: String = ""
	var actions: Array = point_data.get("actions", [])
	if action_id != "":
		for action in actions:
			if str(action.get("id", "")) == action_id:
				var res: Dictionary = SearchData.resolve(point_id, action_id)
				flavor_text = str(res.get("flavor", ""))
				var reveal: String = str(res.get("reveal_clue", ""))
				if reveal != "" and Investigation and Investigation.discover_clue(reveal):
					clues_found.append(reveal)
					if EvidenceQuality:
						var risk: String = str(action.get("risk", "safe"))
						var quality: int = EvidenceQuality.EvidenceQuality.MODERATE
						match risk:
							"dangerous", "risky":
								quality = EvidenceQuality.EvidenceQuality.DEFINITIVE
							"medium":
								quality = EvidenceQuality.EvidenceQuality.STRONG
						EvidenceQuality.record(reveal, quality, EvidenceQuality.EvidenceSource.FOUND)
				break
	else:
		for action in actions:
			var act_id: String = str(action.get("id", ""))
			var res: Dictionary = SearchData.resolve(point_id, act_id)
			var reveal: String = str(res.get("reveal_clue", ""))
			var has_clue: bool = reveal != ""
			actions_result.append({
				"id": act_id,
				"label": action.get("label", act_id),
				"risk": action.get("risk", "safe"),
				"has_clue": has_clue,
			})
			if has_clue and Investigation and Investigation.discover_clue(reveal):
				clues_found.append(reveal)
				if EvidenceQuality:
					var risk: String = str(action.get("risk", "safe"))
					var quality: int = EvidenceQuality.EvidenceQuality.MODERATE
					match risk:
						"dangerous", "risky":
							quality = EvidenceQuality.EvidenceQuality.DEFINITIVE
						"medium":
							quality = EvidenceQuality.EvidenceQuality.STRONG
					EvidenceQuality.record(reveal, quality, EvidenceQuality.EvidenceSource.FOUND)
	return {
		"point_id": point_id,
		"label": point_data.get("label", point_id),
		"room": point_data.get("room", ""),
		"clues_found": clues_found,
		"flavor": flavor_text,
		"actions": actions_result,
	}


func _accuse(args: Dictionary) -> Dictionary:
	var suspect_id: String = str(args.get("suspect_id", ""))
	if suspect_id.is_empty():
		return {"error": "No suspect_id specified"}
	var case_file := get_node_or_null("/root/CaseFile")
	if case_file:
		var result: Dictionary = case_file.accuse(suspect_id)
		# Mirror the UI path: an accepted accusation ends the run via GameFlow.
		if bool(result.get("accepted", false)) and GameFlow != null:
			GameFlow.trigger_ending(str(result.get("ending_id", "")))
		return {
			"ok": true,
			"suspect_id": suspect_id,
			"accepted": result.get("accepted", false),
			"ending_id": result.get("ending_id", ""),
			"strength": result.get("strength", 0.0),
			"threshold": result.get("threshold", 0),
		}
	return {"error": "CaseFile not available"}


func _interrogate(args: Dictionary) -> Dictionary:
	var npc_id: String = str(args.get("npc_id", ""))
	var topic_id: String = str(args.get("topic_id", ""))
	var style: int = int(args.get("style", 0))
	if npc_id.is_empty() or topic_id.is_empty():
		return {"error": "npc_id and topic_id required"}
	var standing_val: float = Standing.get_standing(npc_id) if Standing else 0.0
	var old_standing: float = standing_val
	var result: Dictionary = ENHANCED_INTERROGATION.get_branching_response(npc_id, topic_id, style, standing_val)
	var follow_up: String = str(result.get("follow_up", ""))
	var reveal: String = str(result.get("reveal_clue", ""))
	if reveal != "" and Investigation:
		Investigation.discover_clue(reveal)
		if EvidenceQuality:
			EvidenceQuality.record(reveal, EvidenceQuality.EvidenceQuality.STRONG, EvidenceQuality.EvidenceSource.TESTIMONIAL)
		if Standing:
			Standing.adjust(npc_id, 0.05)
	var modifier: Dictionary = ENHANCED_INTERROGATION.get_style_modifier(style)
	if Standing and modifier.trust_delta != 0.0:
		Standing.adjust(npc_id, modifier.trust_delta)
	if NPCRelationships:
		if modifier.trust_delta > 0:
			NPCRelationships.modify_trust(npc_id, modifier.trust_delta * 2.0)
		if modifier.suspicion_delta != 0:
			NPCRelationships.modify_suspicion(npc_id, modifier.suspicion_delta)
		var resistance_inc: float = float(result.get("resistance_increase", 0.0))
		if resistance_inc > 0:
			NPCRelationships.adjust_resistance(npc_id, resistance_inc)
	var new_standing: float = Standing.get_standing(npc_id) if Standing else 0.0
	var standing_change: String = ""
	if new_standing > old_standing:
		standing_change = " (+%.2f trust)" % (new_standing - old_standing)
	elif new_standing < old_standing:
		standing_change = " (%.2f trust)" % (new_standing - old_standing)
	return {
		"npc_id": npc_id,
		"topic_id": topic_id,
		"response": result["text"],
		"reveal_clue": reveal,
		"follow_up": follow_up,
		"standing": new_standing,
		"standing_change": standing_change,
		"style": ENHANCED_INTERROGATION.STYLE_NAMES.get(style, "Direct"),
	}


func _get_npcs() -> Dictionary:
	var npcs := {}
	for suspect_id in CaseData.SUSPECTS:
		var data: Dictionary = CaseData.SUSPECTS[suspect_id]
		npcs[suspect_id] = {
			"name": data.get("name", suspect_id),
			"role": data.get("role", ""),
			"standing": Standing.get_standing(suspect_id) if Standing else 0.0,
		}
	return {"npcs": npcs}


func _get_clues() -> Dictionary:
	var clues := {}
	for clue_id in CaseData.CLUES:
		var data: Dictionary = CaseData.CLUES[clue_id]
		clues[clue_id] = {
			"title": data.get("title", clue_id),
			"room": data.get("room", ""),
			"discovered": Investigation.is_discovered(clue_id) if Investigation else false,
		}
	return {"clues": clues}


func _get_endings() -> Dictionary:
	var endings := {}
	if CaseFile and CaseFile.ALL_ENDINGS:
		for ending_id in CaseFile.ALL_ENDINGS:
			var data: Dictionary = CaseFile.ALL_ENDINGS[ending_id]
			endings[ending_id] = {
				"title": data.get("title", ending_id),
				"description": data.get("description", ""),
			}
	return {"endings": endings}


func _get_relationships() -> Dictionary:
	if NPCRelationships:
		return NPCRelationships.get_save_data()
	return {}


func _adjust_standing(args: Dictionary) -> Dictionary:
	var npc_id: String = str(args.get("npc_id", ""))
	var delta: float = float(args.get("delta", 0.0))
	if npc_id.is_empty():
		return {"error": "npc_id required"}
	if Standing:
		var new_val := Standing.adjust(npc_id, delta)
		return {"npc_id": npc_id, "standing": new_val}
	return {"error": "Standing not available"}


func _get_time() -> Dictionary:
	return {
		"day": Scheduler.game_day if Scheduler else 1,
		"hour": Scheduler.get_hour() if Scheduler else 7.0,
	}


func _get_scheduled_events(args: Dictionary) -> Dictionary:
	var day: int = int(args.get("day", Scheduler.game_day if Scheduler else 1))
	var hour: int = int(args.get("hour", int(Scheduler.get_hour() if Scheduler else 7.0)))
	var lookahead: int = int(args.get("lookahead_hours", 168))
	if ScheduledEvents:
		var upcoming: Array = ScheduledEvents.get_upcoming_events(day, hour, lookahead)
		var triggered: Array = []
		for event_id in ScheduledEvents._triggered_events:
			triggered.append(event_id)
		return {"upcoming": upcoming, "triggered": triggered}
	return {"error": "ScheduledEvents not available"}


func _get_evidence_quality() -> Dictionary:
	if EvidenceQuality:
		var data: Dictionary = EvidenceQuality.get_save_data()
		var summary := {}
		for clue_id in data.get("evidence", {}):
			var entry: Dictionary = data["evidence"][clue_id]
			summary[clue_id] = {
				"quality": EvidenceQuality.EvidenceQuality.keys()[entry.get("quality", 0)],
				"source": EvidenceQuality.EvidenceSource.keys()[entry.get("source", 0)],
			}
		return {"evidence": summary}
	return {"error": "EvidenceQuality not available"}


func _get_search_actions(args: Dictionary) -> Dictionary:
	var point_id: String = str(args.get("point_id", ""))
	if point_id.is_empty():
		var all_points := {}
		for pid in SearchData.point_ids():
			var data: Dictionary = SearchData.point(pid)
			all_points[pid] = {
				"label": data.get("label", pid),
				"room": data.get("room", ""),
				"actions": data.get("actions", []).size(),
			}
		return {"points": all_points}
	var data: Dictionary = SearchData.point(point_id)
	if data.is_empty():
		return {"error": "Unknown search point: %s" % point_id}
	return {"point_id": point_id, "data": data}


## Dev/agent driver: pick a First-Choice path exactly as the StoryScreen does.
func _story_choice(args: Dictionary) -> Dictionary:
	var main := get_node_or_null("/root/Main")
	if main == null:
		return {"error": "Main scene not loaded"}
	if GameFlow.phase != GameFlow.Phase.CHOICE:
		return {"error": "Game already past CHOICE (phase=%d)" % GameFlow.phase}
	var is_murder: bool = bool(args.get("is_murder", true))
	main._on_choice_made(is_murder)
	return {"phase": GameFlow.phase}


## Dev/agent driver: examine a world clue hotspot (equivalent of pressing E on it).
func _examine(args: Dictionary) -> Dictionary:
	var clue_id: String = str(args.get("clue_id", ""))
	if clue_id.is_empty() or not CaseData.CLUES.has(clue_id):
		return {"error": "Unknown clue_id: %s" % clue_id}
	if not Investigation.is_discovered(clue_id):
		Investigation.discover_clue(clue_id)
		if EvidenceQuality:
			EvidenceQuality.record(clue_id, EvidenceQuality.EvidenceQuality.MODERATE, EvidenceQuality.EvidenceSource.FOUND)
	return {"clue_id": clue_id, "discovered": Investigation.is_discovered(clue_id)}


func _rapport(args: Dictionary) -> Dictionary:
	var npc_id: String = str(args.get("npc_id", ""))
	var approach: String = str(args.get("approach", "small_talk"))
	if npc_id.is_empty():
		return {"error": "npc_id required"}
	if Standing == null:
		return {"error": "Standing not available"}
	var old_val: float = Standing.get_standing(npc_id)
	var delta := 0.0
	var response := ""
	match approach:
		"small_talk":
			delta = 0.08
			response = "You share a casual conversation. %s seems more at ease." % npc_id
		"compliment":
			delta = 0.05
			response = "You pay %s a genuine compliment. They seem appreciative." % npc_id
		"listen":
			delta = 0.1
			response = "You listen without judgment. %s opens up a little." % npc_id
		"share":
			delta = 0.12
			response = "You share something personal. %s reciprocates with a small gesture of trust." % npc_id
		_:
			delta = 0.05
			response = "You spend some time with %s." % npc_id
	var new_val: float = Standing.adjust(npc_id, delta)
	return {
		"npc_id": npc_id,
		"approach": approach,
		"standing_before": old_val,
		"standing_after": new_val,
		"delta": delta,
		"response": response,
	}


func _screenshot(args: Dictionary) -> Dictionary:
	if DisplayServer.get_name() == "headless":
		return {"error": "Screenshots not available in headless mode"}
	var format: String = str(args.get("format", "png"))
	var max_width: int = int(args.get("max_width", 0))
	await RenderingServer.frame_post_draw
	var viewport := get_viewport()
	if not viewport:
		return {"error": "No viewport available"}
	var img: Image = viewport.get_texture().get_image()
	if not img:
		return {"error": "Failed to capture viewport"}
	if max_width > 0 and img.get_width() > max_width:
		var ratio: float = float(max_width) / float(img.get_width())
		img.resize(max_width, int(img.get_height() * ratio))
	var buffer: PackedByteArray
	var mime: String
	if format == "jpg" or format == "jpeg":
		buffer = img.save_jpg_to_buffer(0.85)
		mime = "image/jpeg"
	else:
		buffer = img.save_png_to_buffer()
		mime = "image/png"
	if buffer.is_empty():
		return {"error": "Failed to encode image"}
	var base64: String = Marshalls.raw_to_base64(buffer)
	return {
		"ok": true,
		"data": base64,
		"mime": mime,
		"width": img.get_width(),
		"height": img.get_height(),
		"size_bytes": buffer.size(),
	}


func _send_response(conn: StreamPeerTCP, data: Dictionary) -> void:
	var json := JSON.stringify(data) + "\n"
	conn.put_data(json.to_utf8_buffer())
