extends CanvasLayer

## HUD clock showing game time and upcoming event warnings.
## Displays at top of screen during gameplay.

@onready var _time_label: Label = $Panel/Margin/VBox/TimeLabel
@onready var _event_label: Label = $Panel/Margin/VBox/EventLabel
@onready var _panel: PanelContainer = $Panel

var _warning_active := false


func _ready() -> void:
	Scheduler.time_changed.connect(_on_time_changed)
	ScheduledEvents.event_triggered.connect(_on_event_triggered)
	ScheduledEvents.deadline_warning.connect(_on_deadline_warning)
	_update_display(Scheduler.get_hour(), Scheduler.get_minute_int(), Scheduler.game_day)
	_panel.visible = false


func _on_time_changed(hour: float, _minute: int, day: int) -> void:
	_update_display(hour, _minute, day)
	_check_upcoming_events(day, int(hour))


func _update_display(hour: float, _minute: int, day: int) -> void:
	var h := int(hour)
	# Use the signal-provided minute (single source of truth from Scheduler).
	# Recomputing via int((hour - h) * 60) loses a minute to float error
	# (e.g. 7.0666h -> 3 instead of 4) and disagrees with InvestigationHUD.
	var m := _minute
	var period := "AM" if h < 12 else "PM"
	var display_h := h % 12
	if display_h == 0:
		display_h = 12
	_time_label.text = "Day %d - %d:%02d %s" % [day, display_h, m, period]


func _check_upcoming_events(day: int, hour: int) -> void:
	var upcoming: Array = ScheduledEvents.get_upcoming_events(day, hour, 24)
	if upcoming.is_empty():
		_event_label.text = ""
		_event_label.visible = false
		_panel.visible = false
		return
	var nearest: Dictionary = upcoming[0]
	var hours_left: float = nearest.get("hours_left", 0.0)
	var event_name: String = nearest.get("name", "")
	_panel.visible = true
	if hours_left <= 2.0:
		_event_label.text = "WARNING: %s in %d hours!" % [event_name, int(ceil(hours_left))]
		_event_label.visible = true
		_warning_active = true
	elif hours_left <= 6.0:
		_event_label.text = "Upcoming: %s in %d hours" % [event_name, int(ceil(hours_left))]
		_event_label.visible = true
		_warning_active = false
	else:
		_event_label.text = ""
		_event_label.visible = false
		_warning_active = false
		_panel.visible = false


func _on_event_triggered(event_id: String) -> void:
	var events: Dictionary = ScheduledEvents.EVENTS
	if events.has(event_id):
		var event: Dictionary = events[event_id]
		_event_label.text = "EVENT: %s" % str(event.get("name", event_id))
		_event_label.visible = true
		_panel.visible = true
		Effects.flash(Color(1.0, 0.8, 0.2), 0.3)


func _on_deadline_warning(remaining_hours: float) -> void:
	if remaining_hours <= 1.0:
		_event_label.text = "DEADLINE: Less than 1 hour remaining!"
		_event_label.visible = true
		_panel.visible = true
		Effects.shake_dramatic()
	elif remaining_hours <= 3.0:
		_event_label.text = "DEADLINE: %d hours remaining" % int(ceil(remaining_hours))
		_event_label.visible = true
		_panel.visible = true
