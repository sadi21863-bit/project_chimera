extends Node

## Shared, mutable state for the world objects NPCs act on.
##
## The catalogue already exists: SearchData.POINTS maps a stable id to a room, a label and
## the actions that can be taken on it. This autoload adds the two things that catalogue
## cannot hold by itself - who is currently using an object, and which actions have already
## been performed this run - so two NPCs cannot manipulate the same object at once and an
## action is not repeated forever.

var _reserved: Dictionary = {}  # object_id -> npc_id
var _used: Dictionary = {}      # "object_id/action_id" -> true


func has_object(object_id: String) -> bool:
	return SearchData.POINTS.has(object_id)


func room_of(object_id: String) -> String:
	return str(SearchData.POINTS.get(object_id, {}).get("room", ""))


func label_of(object_id: String) -> String:
	return str(SearchData.POINTS.get(object_id, {}).get("label", object_id))


func actions_of(object_id: String) -> Array:
	return SearchData.POINTS.get(object_id, {}).get("actions", [])


## The first action that has not been performed yet, or "" when the object is exhausted.
func first_unused_action(object_id: String) -> String:
	for action in actions_of(object_id):
		var action_id := str(action.get("id", ""))
		if action_id != "" and not was_action_used(object_id, action_id):
			return action_id
	return ""


## The objects an NPC could act on right now: in that room, not held by someone else,
## and with at least one action left. This is what the AI context advertises, so the
## model can only choose ids that _perform_interaction will accept.
func available_in_room(room: String, npc_id: String) -> Array:
	var result: Array = []
	for object_id in SearchData.POINTS.keys():
		if room_of(object_id) != room:
			continue
		if is_reserved(object_id) and reserved_by(object_id) != npc_id:
			continue
		var action_id := first_unused_action(object_id)
		if action_id == "":
			continue
		result.append({
			"id": object_id,
			"label": label_of(object_id),
			"action": action_id,
		})
	return result


func is_reserved(object_id: String) -> bool:
	return _reserved.has(object_id)


func reserved_by(object_id: String) -> String:
	return str(_reserved.get(object_id, ""))


## Claim an object for one NPC. False when the object is unknown or already held by
## someone else. Re-reserving an object this NPC already holds is a no-op success.
func reserve(object_id: String, npc_id: String) -> bool:
	if npc_id == "" or not has_object(object_id):
		return false
	var holder := reserved_by(object_id)
	if holder != "" and holder != npc_id:
		return false
	_reserved[object_id] = npc_id
	return true


## Release a claim. With an npc_id, only that NPC's own claim is released.
func release(object_id: String, npc_id: String = "") -> void:
	if npc_id != "" and reserved_by(object_id) != npc_id:
		return
	_reserved.erase(object_id)


func mark_action_used(object_id: String, action_id: String) -> void:
	if object_id == "" or action_id == "":
		return
	_used[_key(object_id, action_id)] = true


func was_action_used(object_id: String, action_id: String) -> bool:
	return _used.has(_key(object_id, action_id))


## Save/load: used object actions are durable progress; live reservations are transient
## claims tied to NPCs in the running scene, so they are dropped on load.
func get_save_data() -> Dictionary:
	return {"used": _used.duplicate(true)}


func load_save_data(data: Dictionary) -> void:
	_reserved.clear()
	_used.clear()
	var raw: Variant = data.get("used", {})
	if raw is Dictionary:
		for key in raw:
			if bool(raw[key]):
				_used[str(key)] = true


## Drop all reservations and used-action state. Used by tests and when a case restarts.
func reset() -> void:
	_reserved.clear()
	_used.clear()


func _key(object_id: String, action_id: String) -> String:
	return "%s/%s" % [object_id, action_id]
