extends SceneTree

## Every location the player can travel to must give them a controllable detective.
##
## Regression: library, bar, hospital and server_room shipped without a detective —
## the player could travel there but not move or search (found by the v0.3.1
## packaged-build validation). The scene must be added to the tree so _ready runs,
## because the spawn happens in code rather than in the .tscn.

func _check(cond: bool, msg: String) -> void:
	if not cond:
		failures += 1
		print("FAIL: ", msg)
	else:
		checks += 1

var failures := 0
var checks := 0


func _initialize() -> void:
	_run()


func _run() -> void:
	await create_timer(0.2).timeout
	var lm := preload("res://autoload/location_manager.gd").new()
	var failures_before := failures

	for id in lm.LOCATIONS:
		# The courtyard scene has no script of its own spawn; it is served through the
		# outdoor world, which borrows the campus detective (main.gd routes outdoors there).
		if id == "courtyard":
			continue
		var scene_path: String = str(lm.LOCATIONS[id]["scene"])
		var ps: PackedScene = load(scene_path)
		if ps == null:
			_check(false, "%s: could not load %s" % [id, scene_path])
			continue
		var inst: Node = ps.instantiate()
		root.add_child(inst)
		await process_frame
		# The navigation server syncs a new region on physics frames; querying before
		# that returned the map origin (offset ~500 px) on CI for a varying location.
		await physics_frame
		await physics_frame
		await create_timer(0.05).timeout
		var det = inst.get("detective")
		_check(det != null, "%s (%s) spawned no detective" % [id, scene_path.get_file()])
		# Rooms without an authored navmesh (dorm bedrooms) are fine: the player moves
		# by direct input. Only rooms that ship a navmesh must spawn the detective on it.
		var region := inst.get_node_or_null("NavigationRegion2D") as NavigationRegion2D
		var has_mesh: bool = region != null and region.navigation_polygon != null \
			and not region.navigation_polygon.polygons.is_empty()
		if det != null and det is Node2D and has_mesh:
			var map: RID = (det as Node2D).get_world_2d().navigation_map
			# The server only knows regions it has synced; force a sync before querying.
			NavigationServer2D.map_force_update(map)
			var pos: Vector2 = (det as Node2D).global_position
			var off: float = pos.distance_to(NavigationServer2D.map_get_closest_point(map, pos))
			_check(off <= 4.0, "%s: detective spawns %.1f px off the navmesh" % [id, off])
		root.remove_child(inst)
		inst.free()
		await process_frame

	print("--- location detectives: %d checks, %d failures ---" % [checks, failures])
	quit(failures)
