extends CanvasLayer

## Brief on-screen feedback when a clue is found: its title and who it implicates.
## (The innocent truth is withheld — it's only revealed in the ending flashback.)
## The banner fades in, holds, then fades out gracefully instead of vanishing.
## Visuals: charcoal/brass card with a "NEW CLUE" capsule, a small hand-drawn lens glyph,
## and a prominent parchment clue line.

@onready var _label: Label = $Label
@onready var _card: Panel = $Card
@onready var _glyph: Control = $Card/Glyph

## How long the banner stays up before it starts fading out.
const HOLD_SECONDS := 4.0
const FADE_IN_SECONDS := 0.18
const FADE_OUT_SECONDS := 0.35

const BRASS := Color(0.77, 0.64, 0.376, 0.95)
const GLINT := Color(1.0, 0.93, 0.72, 1.0)

var _timer := 0.0
var _tween: Tween = null


func _ready() -> void:
	var inv := get_node_or_null("/root/Investigation")
	if inv != null:
		inv.clue_discovered.connect(_on_clue_discovered)
	_label.visible = false
	_label.modulate.a = 0.0
	_card.visible = false
	_card.modulate.a = 0.0
	_glyph.draw.connect(_draw_clue_glyph.bind(_glyph, GLINT))
	_glyph.queue_redraw()


func _on_clue_discovered(clue_id: String) -> void:
	if not CaseData.CLUES.has(clue_id):
		return
	var data: Dictionary = CaseData.CLUES[clue_id]
	var names: Array = []
	for sid in data.get("implicates", []):
		names.append(str(CaseData.SUSPECTS[sid]["name"]) if CaseData.SUSPECTS.has(sid) else str(sid))
	_label.text = "🔎 Found: %s — points to %s    (C: case file | N: notebook)" % [
		str(data["title"]), ", ".join(names)]
	if not _label.visible:
		_label.visible = true
		_label.modulate.a = 0.0
		_card.modulate.a = 0.0
	_card.visible = true
	_kill_tween()
	_tween = create_tween()
	_tween.set_parallel(true)
	_tween.tween_property(_label, "modulate:a", 1.0, FADE_IN_SECONDS)
	_tween.tween_property(_card, "modulate:a", 1.0, FADE_IN_SECONDS)
	_timer = HOLD_SECONDS
	var sfx := get_node_or_null("/root/SFXHelper")
	if sfx != null:
		sfx.clue_found()
	var effects := get_node_or_null("/root/Effects")
	if effects != null:
		effects.sparkle(Vector2(640, 360), Color(1.0, 0.95, 0.4))


func _process(delta: float) -> void:
	if _timer > 0.0:
		_timer -= delta
		if _timer <= 0.0:
			_fade_out()


## Graceful exit: fade the banner out over a short tween, then hide it.
## (It used to be hidden instantly, which read as a glitch.)
func _fade_out() -> void:
	_kill_tween()
	_tween = create_tween()
	_tween.set_parallel(true)
	_tween.tween_property(_label, "modulate:a", 0.0, FADE_OUT_SECONDS)
	_tween.tween_property(_card, "modulate:a", 0.0, FADE_OUT_SECONDS)
	_tween.chain().tween_callback(_hide_banner)


func _hide_banner() -> void:
	_label.visible = false
	_card.visible = false


func _draw_clue_glyph(node: Control, glint: Color) -> void:
	# Subtle hand-drawn magnifying lens with a glint: baked in code, no external asset.
	var size: Vector2 = node.size
	var lens_center := Vector2(size.x * 0.42, size.y * 0.42)
	var radius: float = minf(size.x, size.y) * 0.30
	node.draw_arc(lens_center, radius, 0.0, TAU, 24, BRASS, 2.0, true)
	var handle_dir := Vector2(0.7071, 0.7071)
	node.draw_line(lens_center + handle_dir * radius, size * Vector2(0.9, 0.9), BRASS, 2.5, true)
	node.draw_circle(lens_center + Vector2(-radius * 0.28, -radius * 0.22), 1.5, glint)


func _kill_tween() -> void:
	if _tween != null and _tween.is_valid():
		_tween.kill()
	_tween = null
