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


## Drop all reservations and used-action state. Used by tests and when a case restarts.
func reset() -> void:
	_reserved.clear()
	_used.clear()


func _key(object_id: String, action_id: String) -> String:
	return "%s/%s" % [object_id, action_id]
