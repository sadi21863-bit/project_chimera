extends Node
## Visual effects: screen shake, flash, particles, fade transitions.

var _camera: Camera2D = null
var _shake_offset := Vector2.ZERO
var _shake_intensity := 0.0
var _shake_duration := 0.0
var _shake_timer := 0.0
var _canvas: CanvasLayer = null
var _fade_overlay: ColorRect = null

func set_camera(cam: Camera2D) -> void:
	_camera = cam

func set_canvas(canvas: CanvasLayer) -> void:
	_canvas = canvas

func _get_canvas() -> CanvasLayer:
	if _canvas != null and is_instance_valid(_canvas):
		return _canvas
	_canvas = _find_canvas()
	return _canvas

func _find_canvas() -> CanvasLayer:
	var loop := Engine.get_main_loop()
	if loop is SceneTree:
		var root := (loop as SceneTree).root
		var node := root.get_node_or_null("Main/UI/ParticleCanvas")
		if node is CanvasLayer:
			return node as CanvasLayer
	return null

func _add_to_canvas(node: Node) -> void:
	var canvas := _get_canvas()
	if canvas != null:
		if canvas.has_method("add_particle"):
			canvas.add_particle(node)
		else:
			canvas.add_child(node)
	else:
		var loop := Engine.get_main_loop()
		if loop is SceneTree:
			(loop as SceneTree).root.add_child(node)

func shake(intensity: float = 4.0, duration: float = 0.2) -> void:
	_shake_intensity = intensity
	_shake_duration = duration
	_shake_timer = duration


## Dramatic shake for big moments (accusation, ending).
func shake_dramatic() -> void:
	shake(8.0, 0.4)


## Subtle shake for minor events (clue found, gossip).
func shake_subtle() -> void:
	shake(2.0, 0.1)

func flash(color: Color = Color.WHITE, duration: float = 0.1) -> void:
	if _camera == null:
		return
	var flash_rect := ColorRect.new()
	flash_rect.color = color
	flash_rect.size = Vector2(1280, 720)
	flash_rect.position = _camera.get_viewport_rect().position
	flash_rect.z_index = 100
	_add_to_canvas(flash_rect)
	var tween := create_tween()
	tween.tween_property(flash_rect, "color:a", 0.0, duration)
	tween.tween_callback(flash_rect.queue_free)


## Fade the screen to black over `duration` seconds, then call `callback`.
func fade_out(duration: float = 0.5, callback: Callable = Callable()) -> void:
	_ensure_fade_overlay()
	var tween := create_tween()
	tween.tween_property(_fade_overlay, "color:a", 1.0, duration)
	if callback.is_valid():
		tween.tween_callback(callback)


## Fade the screen from black to transparent over `duration` seconds.
func fade_in(duration: float = 0.5) -> void:
	_ensure_fade_overlay()
	var tween := create_tween()
	tween.tween_property(_fade_overlay, "color:a", 0.0, duration)
	tween.tween_callback(_hide_fade_overlay)


## Fade out, run callback (e.g. change scene), then fade in.
func fade_transition(callback: Callable, fade_out_dur: float = 0.4, fade_in_dur: float = 0.4) -> void:
	fade_out(fade_out_dur, func(): callback.call(); fade_in(fade_in_dur))


func _ensure_fade_overlay() -> void:
	if _fade_overlay != null and is_instance_valid(_fade_overlay):
		_fade_overlay.visible = true
		_fade_overlay.color.a = 0.0
		return
	_fade_overlay = ColorRect.new()
	_fade_overlay.color = Color.BLACK
	_fade_overlay.size = Vector2(1280, 720)
	_fade_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_fade_overlay.z_index = 200
	_fade_overlay.visible = false
	var loop := Engine.get_main_loop()
	if loop is SceneTree:
		var root := (loop as SceneTree).root
		root.add_child(_fade_overlay)


func _hide_fade_overlay() -> void:
	if _fade_overlay != null and is_instance_valid(_fade_overlay):
		_fade_overlay.visible = false

func spawn_particles(pos: Vector2, color: Color = Color.WHITE, count: int = 8) -> void:
	for i in count:
		var particle := ColorRect.new()
		particle.color = color
		particle.size = Vector2(4, 4)
		particle.position = pos
		particle.z_index = 50
		_add_to_canvas(particle)
		var angle := randf() * TAU
		var speed := randf_range(50.0, 150.0)
		var target := pos + Vector2(cos(angle), sin(angle)) * speed
		var tween := create_tween()
		tween.set_parallel(true)
		tween.tween_property(particle, "position", target, 0.5)
		tween.tween_property(particle, "color:a", 0.0, 0.5)
		tween.chain().tween_callback(particle.queue_free)

func sparkle(pos: Vector2, color: Color = Color(1.0, 0.95, 0.4)) -> void:
	for i in 12:
		var particle := ColorRect.new()
		particle.color = color
		particle.size = Vector2(randf_range(2.0, 5.0), randf_range(2.0, 5.0))
		particle.position = pos + Vector2(randf_range(-8.0, 8.0), randf_range(-8.0, 8.0))
		particle.z_index = 55
		_add_to_canvas(particle)
		var angle := randf() * TAU
		var dist := randf_range(15.0, 40.0)
		var target := pos + Vector2(cos(angle), sin(angle)) * dist
		var delay := randf_range(0.0, 0.15)
		var dur := randf_range(0.25, 0.5)
		var tween := create_tween()
		tween.set_parallel(true)
		tween.tween_property(particle, "position", target, dur).set_delay(delay)
		tween.tween_property(particle, "color:a", 0.0, dur * 0.7).set_delay(delay + dur * 0.3)
		tween.tween_property(particle, "scale", Vector2(randf_range(0.3, 1.5), randf_range(0.3, 1.5)), dur * 0.3).set_delay(delay)
		tween.chain().tween_callback(particle.queue_free)

func dust(pos: Vector2) -> void:
	for i in 10:
		var particle := ColorRect.new()
		particle.color = Color(0.75, 0.7, 0.6, 0.6)
		particle.size = Vector2(randf_range(3.0, 8.0), randf_range(3.0, 8.0))
		particle.position = pos + Vector2(randf_range(-6.0, 6.0), randf_range(-6.0, 6.0))
		particle.z_index = 45
		_add_to_canvas(particle)
		var angle := randf() * TAU
		var dist := randf_range(20.0, 50.0)
		var target := pos + Vector2(cos(angle), sin(angle)) * dist
		var dur := randf_range(0.4, 0.8)
		var delay := randf_range(0.0, 0.1)
		var tween := create_tween()
		tween.set_parallel(true)
		tween.tween_property(particle, "position", target, dur).set_delay(delay)
		tween.tween_property(particle, "color:a", 0.0, dur).set_delay(delay)
		tween.tween_property(particle, "scale", Vector2(randf_range(1.5, 3.0), randf_range(1.5, 3.0)), dur * 0.5).set_delay(delay)
		tween.chain().tween_callback(particle.queue_free)

func glow(pos: Vector2, color: Color = Color(0.4, 0.8, 1.0)) -> void:
	var ring := ColorRect.new()
	ring.color = Color(color.r, color.g, color.b, 0.0)
	ring.size = Vector2(32, 32)
	ring.position = pos - Vector2(16, 16)
	ring.z_index = 40
	_add_to_canvas(ring)
	var pulse_dur := 0.6
	var total_dur := 3.0
	var elapsed := 0.0
	var tween := create_tween().set_loops(int(total_dur / pulse_dur))
	tween.tween_property(ring, "color:a", 0.5, pulse_dur * 0.5)
	tween.tween_property(ring, "color:a", 0.0, pulse_dur * 0.5)
	tween.chain().tween_callback(ring.queue_free)

func trail(start: Vector2, end: Vector2, color: Color = Color(0.5, 0.7, 1.0)) -> void:
	var steps := 8
	var dir := end - start
	for i in steps:
		var t := float(i) / float(steps)
		var point := start + dir * t
		var particle := ColorRect.new()
		particle.color = Color(color.r, color.g, color.b, 0.0)
		particle.size = Vector2(3, 3)
		particle.position = point + Vector2(randf_range(-2.0, 2.0), randf_range(-2.0, 2.0))
		particle.z_index = 48
		_add_to_canvas(particle)
		var delay := t * 0.3
		var dur := 0.4
		var tween := create_tween()
		tween.set_parallel(true)
		tween.tween_property(particle, "color:a", 0.7, 0.05).set_delay(delay)
		tween.tween_property(particle, "color:a", 0.0, dur).set_delay(delay + 0.05)
		tween.chain().tween_callback(particle.queue_free)

func burst(pos: Vector2, color: Color = Color(1.0, 0.6, 0.2), count: int = 16) -> void:
	for i in count:
		var particle := ColorRect.new()
		particle.color = color
		var sz := randf_range(3.0, 7.0)
		particle.size = Vector2(sz, sz)
		particle.position = pos
		particle.z_index = 60
		_add_to_canvas(particle)
		var angle := (float(i) / float(count)) * TAU + randf_range(-0.15, 0.15)
		var speed := randf_range(80.0, 200.0)
		var target := pos + Vector2(cos(angle), sin(angle)) * speed
		var dur := randf_range(0.3, 0.6)
		var delay := randf_range(0.0, 0.05)
		var tween := create_tween()
		tween.set_parallel(true)
		tween.tween_property(particle, "position", target, dur).set_delay(delay)
		tween.tween_property(particle, "color:a", 0.0, dur * 0.6).set_delay(delay + dur * 0.4)
		tween.tween_property(particle, "scale", Vector2.ZERO, dur * 0.8).set_delay(delay + dur * 0.2)
		tween.chain().tween_callback(particle.queue_free)
	shake(3.0, 0.1)

func _process(delta: float) -> void:
	if _shake_timer > 0.0:
		_shake_timer -= delta
		var t := _shake_timer / _shake_duration
		var current_intensity := _shake_intensity * t
		_shake_offset = Vector2(randf_range(-1, 1), randf_range(-1, 1)) * current_intensity
		if _camera:
			_camera.offset = _shake_offset
	else:
		_shake_offset = Vector2.ZERO
		if _camera:
			_camera.offset = Vector2.ZERO

func reset() -> void:
	_shake_timer = 0.0
	_shake_offset = Vector2.ZERO
	_shake_intensity = 0.0
	if _camera:
		_camera.offset = Vector2.ZERO


## Vignette overlay — darkens edges for dramatic emphasis (e.g. interrogation).
var _vignette: ColorRect = null

func show_vignette(intensity: float = 0.4, duration: float = 0.3) -> void:
	_ensure_vignette()
	_vignette.visible = true
	_vignette.color.a = 0.0
	var tween := create_tween()
	tween.tween_property(_vignette, "color:a", intensity, duration)


func hide_vignette(duration: float = 0.3) -> void:
	if _vignette == null or not is_instance_valid(_vignette):
		return
	var tween := create_tween()
	tween.tween_property(_vignette, "color:a", 0.0, duration)
	tween.tween_callback(func(): _vignette.visible = false)


func _ensure_vignette() -> void:
	if _vignette != null and is_instance_valid(_vignette):
		return
	_vignette = ColorRect.new()
	_vignette.color = Color(0.0, 0.0, 0.0, 0.0)
	_vignette.size = Vector2(1280, 720)
	_vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_vignette.z_index = 150
	_vignette.visible = false
	var loop := Engine.get_main_loop()
	if loop is SceneTree:
		(loop as SceneTree).root.add_child(_vignette)


## Screen freeze — brief pause for dramatic impact (e.g. big clue reveal).
func freeze(duration: float = 0.1) -> void:
	Engine.time_scale = 0.0
	await get_tree().create_timer(duration, true, false, true).timeout
	Engine.time_scale = 1.0
