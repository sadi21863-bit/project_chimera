extends RefCounted
class_name SuspectPortraitFactory

## Rendered J20 cast art (character_factory dialogue renders) with graceful
## fallbacks to the legacy SVG bust portraits.

const RENDER_DIR := "res://assets/2d/portraits/"
const SVG_DIR := "res://assets/ui/portraits/"


static func stage_path(suspect_id: String, pose: String = "talking") -> String:
	var rendered := RENDER_DIR + "%s_stage_%s.png" % [suspect_id, pose]
	if ResourceLoader.exists(rendered):
		return rendered
	return portrait_path(suspect_id)


static func bust_path(suspect_id: String, pose: String = "neutral") -> String:
	var rendered := RENDER_DIR + "%s_bust_%s.png" % [suspect_id, pose]
	if ResourceLoader.exists(rendered):
		return rendered
	var neutral := RENDER_DIR + "%s_bust_neutral.png" % suspect_id
	if ResourceLoader.exists(neutral):
		return neutral
	return SVG_DIR + "%s.svg" % suspect_id


static func portrait_path(suspect_id: String) -> String:
	return bust_path(suspect_id, "neutral")


static func bust_texture(suspect_id: String, pose: String = "neutral") -> Texture2D:
	var path := bust_path(suspect_id, pose)
	if not ResourceLoader.exists(path):
		return null
	var tex := load(path)
	return tex if tex is Texture2D else null
