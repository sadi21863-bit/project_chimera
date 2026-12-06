extends SceneTree

## Visual regression diff tool (headless-safe).
##
## Compares the screenshots in res://qa/captures/ against the baselines in
## res://qa/baseline/ and writes:
##   - res://qa/diff_report.json   machine-readable verdicts
##   - res://qa/diffs/<name>.png   overlay images (changed pixels in red)
##
## Usage:
##   Godot_v4.7-stable_win64_console.exe --headless --path godot \
##       -s res://tools/visual_diff.gd -- --tolerance 0.5 --init
##
##   --tolerance <pct>  max % of changed pixels for a PASS (default 0.5)
##   --init             copy captures with no baseline into qa/baseline

const CAPTURE_DIR := "res://qa/captures/"
const BASELINE_DIR := "res://qa/baseline/"
const DIFF_DIR := "res://qa/diffs/"
const REPORT_PATH := "res://qa/diff_report.json"
const PIXEL_TOLERANCE := 24.0 / 255.0  # per-channel max abs diff (0..1 floats) before a pixel counts as changed

var _tolerance := 0.5
var _init_baselines := false
var _failures := 0


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	for i in range(args.size()):
		if args[i] == "--tolerance" and i + 1 < args.size():
			_tolerance = float(args[i + 1])
		elif args[i] == "--init":
			_init_baselines = true
	DirAccess.make_dir_recursive_absolute(DIFF_DIR)
	if _init_baselines:
		DirAccess.make_dir_recursive_absolute(BASELINE_DIR)


func _process(_delta: float) -> bool:
	_run()
	# Gate: exit non-zero when any shot fails, so CI/pipelines can enforce it
	# (mirrors Claude-of-Duty's imagediff.mjs contract).
	quit(_failures)
	return true


func _run() -> void:
	var results: Array = []
	var captures := _list_pngs(CAPTURE_DIR)
	if captures.is_empty():
		print("VISUAL_DIFF: no captures found in %s — run visual_qa.gd first (non-headless)" % CAPTURE_DIR)
		return

	for name in captures:
		var capture_path: String = CAPTURE_DIR + name
		var baseline_path: String = BASELINE_DIR + name
		var entry := {"name": name, "status": "", "changed_pct": 0.0, "changed_bbox": [], "baseline": false}
		if not FileAccess.file_exists(baseline_path):
			if _init_baselines:
				DirAccess.copy_absolute(capture_path, baseline_path)
				entry["status"] = "BASELINE_CREATED"
				entry["baseline"] = true
				print("VISUAL_DIFF: baseline created for %s" % name)
			else:
				entry["status"] = "NO_BASELINE"
				_failures += 1
				print("VISUAL_DIFF: no baseline for %s — rerun with --init to create one" % name)
			results.append(entry)
			continue

		var verdict := _diff_one(capture_path, baseline_path, DIFF_DIR + name)
		if verdict["status"] != "PASS":
			_failures += 1
		entry.merge(verdict, true)
		results.append(entry)

	var summary := {
		"tool": "visual_diff",
		"tolerance_pct": _tolerance,
		"pixel_tolerance": PIXEL_TOLERANCE,
		"results": results,
	}
	var file := FileAccess.open(REPORT_PATH, FileAccess.WRITE)
	if file != null:
		file.store_string(JSON.stringify(summary, "\t"))
	print("VISUAL_DIFF: report written to %s" % REPORT_PATH)


func _diff_one(capture_path: String, baseline_path: String, diff_out: String) -> Dictionary:
	var a: Image = Image.load_from_file(capture_path)
	var b: Image = Image.load_from_file(baseline_path)
	var entry := {"name": capture_path.get_file(), "status": "", "changed_pct": 0.0, "changed_bbox": [],
		"brightness": 0.0}
	if a == null or a.is_empty() or b == null or b.is_empty():
		entry["status"] = "LOAD_FAILED"
		print("VISUAL_DIFF: %s — LOAD_FAILED (%s vs %s)" % [capture_path.get_file(), capture_path, baseline_path])
		return entry
	if a.get_width() != b.get_width() or a.get_height() != b.get_height():
		entry["status"] = "SIZE_MISMATCH"
		entry["changed_pct"] = 100.0
		return entry

	var w := a.get_width()
	var h := a.get_height()
	entry["width"] = w
	entry["height"] = h
	a.convert(Image.FORMAT_RGB8)
	b.convert(Image.FORMAT_RGB8)
	var overlay := a.duplicate()

	var changed := 0
	var min_x := w
	var min_y := h
	var max_x := -1
	var max_y := -1
	var brightness_sum := 0.0
	var sampled := 0

	for y in range(h):
		for x in range(w):
			var ca: Color = a.get_pixel(x, y)
			var cb: Color = b.get_pixel(x, y)
			if absf(ca.r - cb.r) > PIXEL_TOLERANCE or absf(ca.g - cb.g) > PIXEL_TOLERANCE \
					or absf(ca.b - cb.b) > PIXEL_TOLERANCE:
				changed += 1
				overlay.set_pixel(x, y, Color(1.0, 0.0, 0.0))
				if x < min_x: min_x = x
				if y < min_y: min_y = y
				if x > max_x: max_x = x
				if y > max_y: max_y = y
			if sampled % 16 == 0:
				brightness_sum += (ca.r + ca.g + ca.b) / 3.0
			sampled += 1

	var total := w * h
	var pct := float(changed) / float(total) * 100.0
	entry["changed_pct"] = pct
	entry["brightness"] = brightness_sum / maxf(1.0, float(sampled) / 16.0)
	if changed > 0:
		entry["changed_bbox"] = [min_x, min_y, max_x - min_x + 1, max_y - min_y + 1]
	entry["status"] = "PASS" if pct <= _tolerance else "FAIL"
	overlay.save_png(diff_out)
	print("VISUAL_DIFF: %s — %s (%.3f%% changed, brightness %.2f)" % [entry["name"], entry["status"], pct, entry["brightness"]])
	return entry


func _list_pngs(dir_path: String) -> Array:
	var names: Array = []
	var dir := DirAccess.open(dir_path)
	if dir == null:
		return names
	dir.list_dir_begin()
	var fname := dir.get_next()
	while fname != "":
		if fname.ends_with(".png") and not dir.current_is_dir():
			names.append(fname)
		fname = dir.get_next()
	names.sort()
	return names
