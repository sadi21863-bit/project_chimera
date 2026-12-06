extends CanvasLayer
## Manages particle rendering above all game content.
## Handles lifecycle and z-ordering for particle effects.

var _container: Control

func _ready() -> void:
	layer = 100
	_container = Control.new()
	_container.name = "Control"
	_container.set_anchors_preset(Control.PRESET_FULL_RECT)
	_container.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_container)
	Effects.set_canvas(self)


func add_particle(node: Node) -> void:
	_container.add_child(node)


func clear_particles() -> void:
	for child in _container.get_children():
		child.queue_free()


func get_particle_count() -> int:
	return _container.get_child_count()
