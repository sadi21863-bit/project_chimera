extends RefCounted
class_name SuspectPortraitFactory

static func portrait_path(suspect_id: String) -> String:
	return "res://assets/ui/portraits/%s.svg" % suspect_id
