extends Node2D
class_name SearchGlint

## NLT-style sparkle marker shown on searchable hotspots inside baked cutaway
## rooms so interactive props read on the rendered plate instead of being purely
## invisible hotspots. Pure _draw() diamond star with a soft glow and pulse.

var _t := 0.0


func _process(delta: float) -> void:
	_t += delta
	queue_redraw()


func _draw() -> void:
	var wave := sin(_t * 2.4)
	var pulse := 0.65 + 0.35 * wave
	var r := 4.6 + 1.0 * wave
	# soft halo
	draw_circle(Vector2.ZERO, 8.0, Color(0.80, 0.67, 0.38, 0.12 * pulse))
	# four-point sparkle (diamond star)
	var pts := PackedVector2Array([
		Vector2(0.0, -r * 1.65), Vector2(r * 0.36, -r * 0.36),
		Vector2(r * 1.65, 0.0), Vector2(r * 0.36, r * 0.36),
		Vector2(0.0, r * 1.65), Vector2(-r * 0.36, r * 0.36),
		Vector2(-r * 1.65, 0.0), Vector2(-r * 0.36, -r * 0.36),
	])
	draw_colored_polygon(pts, Color(0.98, 0.90, 0.68, 0.92 * pulse))
	draw_circle(Vector2.ZERO, 1.7, Color(1.0, 0.97, 0.86, pulse))
