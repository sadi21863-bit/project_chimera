extends SceneTree

## Splits PIPOYA sprite sheets into individual frames and builds SpriteFrames.
## Run: godot --headless --path godot -s res://tools/build_pipoya_sprite_frames.gd

const CHAR_IDS := ["detective", "alex", "jordan", "sam", "riley", "morgan", "casey"]

# PIPOYA layout: 96x128 sheet, 32x32 frames
# Rows: down(0), left(1), right(2), up(3)
# Each row: 3 walk frames
const FRAME_SIZE := 32
const COLS := 3
const ROW_NAMES := ["walk_down", "walk_left", "walk_right", "walk_up"]

const ANIM_DEFS := [
	{"name": "idle_down", "row": 0, "frame": 0, "fps": 5.0, "loop": true},
	{"name": "walk_down", "row": 0, "fps": 8.0, "loop": true},
	{"name": "walk_left", "row": 1, "fps": 8.0, "loop": true},
	{"name": "walk_right", "row": 2, "fps": 8.0, "loop": true},
	{"name": "walk_up", "row": 3, "fps": 8.0, "loop": true},
]


func _initialize() -> void:
	DirAccess.make_dir_recursive_absolute("res://resources/sprite_frames")
	for char_id in CHAR_IDS:
		_process_character(char_id)
	print("BUILD_PIFOYA_SPRITE_FRAMES_DONE")
	quit()


func _process_character(char_id: String) -> void:
	var sheet_path := "res://assets/characters/%s/sheet.png" % char_id
	if not ResourceLoader.exists(sheet_path):
		printerr("Sheet not found: %s" % sheet_path)
		return

	var sheet: Texture2D = load(sheet_path)
	var sheet_size := sheet.get_size()
	var cols := int(sheet_size.x / FRAME_SIZE)
	var rows := int(sheet_size.y / FRAME_SIZE)

	print("\n[%s] Sheet: %dx%d (%dx%d frames)" % [char_id, int(sheet_size.x), int(sheet_size.y), cols, rows])

	# Split sheet into individual frame PNGs
	for row_idx in range(rows):
		if row_idx >= ROW_NAMES.size():
			break
		var dir_name: String = ROW_NAMES[row_idx]
		var anim_dir: String = "res://assets/characters/%s/%s" % [char_id, dir_name]
		DirAccess.make_dir_recursive_absolute(anim_dir)

		for col_idx in range(cols):
			var frame_path := "%s/frame_%d.png" % [anim_dir, col_idx]
			# Extract sub-region from sheet
			var frame_img := sheet.get_image()
			var region := Rect2i(col_idx * FRAME_SIZE, row_idx * FRAME_SIZE, FRAME_SIZE, FRAME_SIZE)
			var frame_img_clipped := frame_img.get_region(region)
			var frame_tex := ImageTexture.create_from_image(frame_img_clipped)
			ResourceSaver.save(frame_tex, frame_path)

		print("  Split row '%s': %d frames" % [dir_name, cols])

	# Build SpriteFrames from split frames
	_build_sprite_frames(char_id)


func _build_sprite_frames(char_id: String) -> void:
	var frames := SpriteFrames.new()
	frames.remove_animation("default")

	for anim_def in ANIM_DEFS:
		var anim_name: String = str(anim_def["name"])
		var row_idx: int = int(anim_def["row"])
		var fps: float = float(anim_def["fps"])
		var should_loop: bool = bool(anim_def["loop"])

		var anim_row: String = ROW_NAMES[row_idx]
		var dir_path := "res://assets/characters/%s/%s" % [char_id, anim_row]
		if not DirAccess.dir_exists_absolute(dir_path):
			printerr("  Missing animation folder: %s" % dir_path)
			continue

		var frame_files := _sorted_frame_files(dir_path)
		if frame_files.is_empty():
			printerr("  No frames in: %s" % dir_path)
			continue

		frames.add_animation(anim_name)
		frames.set_animation_speed(anim_name, fps)
		frames.set_animation_loop(anim_name, should_loop)

		for f in frame_files:
			var abs_path := ProjectSettings.globalize_path("%s/%s" % [dir_path, f])
			var img := Image.load_from_file(abs_path)
			if img == null:
				printerr("    Failed to load: %s" % abs_path)
				continue
			var tex := ImageTexture.create_from_image(img)
			frames.add_frame(anim_name, tex)

		print("  Animation '%s': %d frames" % [anim_name, frame_files.size()])

	# Add idle_down as the first frame of walk_down (if not already separate)
	# idle_down is already handled in ANIM_DEFS

	var out_path := "res://resources/sprite_frames/%s.tres" % char_id
	var err := ResourceSaver.save(frames, out_path)
	if err != OK:
		printerr("  Failed to save: %s (error %d)" % [out_path, err])
	else:
		print("  Saved: %s (%d animations)" % [out_path, frames.get_animation_names().size()])


func _sorted_frame_files(dir_path: String) -> Array:
	var result: Array = []
	var d := DirAccess.open(dir_path)
	if d == null:
		return result
	d.list_dir_begin()
	var f := d.get_next()
	while f != "":
		if f.ends_with(".png"):
			result.append(f)
		f = d.get_next()
	d.list_dir_end()
	result.sort_custom(func(a, b): return _frame_index(a) < _frame_index(b))
	return result


func _frame_index(filename: String) -> int:
	var digits := filename.replace("frame_", "").replace(".png", "")
	return digits.to_int()
