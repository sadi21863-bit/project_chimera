extends SceneTree

## Low-poly world massing factory contract test (headless SceneTree).
##
## Verifies the code-generated blockout deliverables under godot/assets/3d/lowpoly_world
## and docs/world-lowpoly against the single source of truth docs/world-map-plan.json:
##  - manifest place keys exactly cover the 8 plan buildings + 3 grounds + 1 interior;
##  - every place has existing .blend / .glb / preview .png files, positive counts and
##    a non-empty blend_anchor + polish_notes;
##  - buildings stay under the 8,000-tri budget (and above 1,000), grounds under
##    20,000, the master under 100,000;
##  - master placements match plan door / footprint coordinates and pixel->metre mapping;
##  - master + world/district overviews + contact sheet exist and preview PNGs decode
##    with positive dimensions.
##
## Run: godot --headless --path godot --script res://tests/test_world_lowpoly.gd

const LOWPOLY_ROOT := "res://assets/3d/lowpoly_world"
const PLACES_DIR := "res://assets/3d/lowpoly_world/places"
const DOCS_DIR := "res://docs/world-lowpoly"
const PREVIEWS_DIR := "res://docs/world-lowpoly/previews"

const TRI_MIN_BUILDING := 1000
const TRI_BUDGET_BUILDING := 8000
const TRI_BUDGET_GROUND := 20000
const TRI_BUDGET_MASTER := 100000

const GROUND_FOR_DISTRICT := {
	"campus": "campus_ground",
	"courtyard": "courtyard_garden",
	"town": "town_street",
}
const OVERVIEW_IDS := ["world_overview", "district_campus", "district_courtyard", "district_town"]
const PX_PER_M := 10.0
const CANVAS_H_PX := 900.0

var failures := 0
var checks := 0


func _check(cond: bool, msg: String) -> void:
	checks += 1
	if not cond:
		failures += 1
		print("FAIL: test_world_lowpoly: " + msg)


func _repo_root() -> String:
	return ProjectSettings.globalize_path("res://").path_join("..").simplify_path()


func _read_json(abs_path: String) -> Variant:
	if not FileAccess.file_exists(abs_path):
		return null
	var f := FileAccess.open(abs_path, FileAccess.READ)
	if f == null:
		return null
	var txt := f.get_as_text()
	f.close()
	return JSON.parse_string(txt)


func _file_exists_abs(abs_path: String) -> bool:
	return FileAccess.file_exists(abs_path) and FileAccess.open(abs_path, FileAccess.READ) != null


func _img_dims(abs_path: String) -> Vector2i:
	if not FileAccess.file_exists(abs_path):
		return Vector2i.ZERO
	var img := Image.load_from_file(abs_path)
	if img == null:
		return Vector2i.ZERO
	return img.get_size()


func _num(v: Variant) -> float:
	return float(v)


func _initialize() -> void:
	var repo := _repo_root()
	var plan: Variant = _read_json(repo.path_join("docs/world-map-plan.json"))
	var manifest: Variant = _read_json(repo.path_join("docs/world-lowpoly/manifest.json"))
	_check(plan is Dictionary, "docs/world-map-plan.json missing or invalid")
	_check(manifest is Dictionary, "docs/world-lowpoly/manifest.json missing or invalid")
	if not (plan is Dictionary) or not (manifest is Dictionary):
		print("FAIL: test_world_lowpoly (%d checks, %d failures)" % [checks, failures])
		quit(failures)
		return
	var P: Dictionary = plan
	var M: Dictionary = manifest

	# ------------------------------------------------------------- expected place set
	var expected_kinds := {}
	var buildings: Array = P.get("buildings", [])
	for b in buildings:
		expected_kinds[String(b["id"])] = "building"
	var districts: Dictionary = P.get("world", {}).get("districts", {})
	for dname in districts.keys():
		expected_kinds[String(GROUND_FOR_DISTRICT.get(String(dname), String(dname) + "_ground"))] = "ground"
	expected_kinds["crestwood_hall_interior"] = "interior"
	_check(expected_kinds.size() == 12, "expected 12 places (8 buildings + 3 grounds + 1 interior), got %d" % expected_kinds.size())

	var places: Variant = M.get("places", null)
	_check(places is Dictionary, "manifest.places missing")
	if not (places is Dictionary):
		print("FAIL: test_world_lowpoly (%d checks, %d failures)" % [checks, failures])
		quit(failures)
		return
	var PL: Dictionary = places
	_check(PL.keys().size() == expected_kinds.size(),
		"manifest.places has %d keys, expected exactly %d" % [PL.keys().size(), expected_kinds.size()])
	for pid in expected_kinds.keys():
		_check(PL.has(pid), "manifest.places missing place '%s'" % pid)
	for pid in PL.keys():
		_check(expected_kinds.has(String(pid)), "manifest.places has unexpected place '%s'" % String(pid))

	# ------------------------------------------------------------- per-place checks
	var total_place_tris := 0
	for pid in expected_kinds.keys():
		if not PL.has(pid):
			continue
		var entry: Dictionary = PL[pid]
		var kind := String(expected_kinds[pid])
		_check(String(entry.get("kind", "")) == kind, "%s: kind should be '%s'" % [pid, kind])
		_check(String(entry.get("status", "")) == "blockout", "%s: status should be 'blockout'" % pid)
		_check(String(entry.get("name", "")) != "", "%s: missing name" % pid)
		_check(String(entry.get("district", "")) in districts.keys(), "%s: district '%s' not in plan" % [pid, entry.get("district", "")])
		_check(String(entry.get("job", "")) != "", "%s: missing job" % pid)
		_check(entry.get("blend_anchor", "") is String and String(entry.get("blend_anchor", "")) != "", "%s: missing blend_anchor" % pid)
		var notes: Variant = entry.get("polish_notes", [])
		_check(notes is Array and (notes as Array).size() > 0, "%s: polish_notes empty" % pid)
		var files: Dictionary = entry.get("files", {})
		for fk in ["blend", "glb", "preview"]:
			var relp := String(files.get(fk, ""))
			_check(relp != "" and not relp.begins_with("/") and not relp.contains("\\"), "%s: files.%s must be a repo-relative forward-slash path" % [pid, fk])
			_check(_file_exists_abs(repo.path_join(relp)), "%s: files.%s missing on disk (%s)" % [pid, fk, relp])
		var counts: Dictionary = entry.get("counts", {})
		var objs := int(counts.get("objects", 0))
		var verts := int(counts.get("verts", 0))
		var tris := int(counts.get("tris", 0))
		var mats := int(counts.get("materials", 0))
		_check(objs > 0, "%s: objects count must be > 0" % pid)
		_check(verts > 0, "%s: verts count must be > 0" % pid)
		_check(tris > 0, "%s: tris count must be > 0" % pid)
		_check(mats > 0, "%s: materials count must be > 0" % pid)
		total_place_tris += tris
		if kind == "building":
			_check(tris >= TRI_MIN_BUILDING, "%s: building has %d tris (< %d low-poly minimum)" % [pid, tris, TRI_MIN_BUILDING])
			_check(tris < TRI_BUDGET_BUILDING, "%s: building has %d tris (>= %d hard budget)" % [pid, tris, TRI_BUDGET_BUILDING])
		elif kind == "ground":
			_check(tris < TRI_BUDGET_GROUND, "%s: ground has %d tris (>= %d budget)" % [pid, tris, TRI_BUDGET_GROUND])
		var size: Variant = entry.get("size_m", null)
		_check(size is Array and (size as Array).size() == 3, "%s: size_m must be [w, d, h]" % pid)
		if size is Array and (size as Array).size() == 3:
			for i in 3:
				_check(float(size[i]) > 0.0, "%s: size_m[%d] must be > 0" % [pid, i])
		# preview PNG decodes with positive dimensions
		var prev_abs := repo.path_join(String(files.get("preview", "")))
		var dims := _img_dims(prev_abs)
		_check(dims.x > 0 and dims.y > 0, "%s: preview PNG missing or undecodable (%s)" % [pid, files.get("preview", "")])
		_check(dims.x == 960 and dims.y == 720, "%s: preview should be 960x720, got %dx%d" % [pid, dims.x, dims.y])
		# glb is a non-trivial binary
		var glb_abs := repo.path_join(String(files.get("glb", "")))
		if FileAccess.file_exists(glb_abs):
			var gf := FileAccess.open(glb_abs, FileAccess.READ)
			if gf != null:
				var glen := gf.get_length()
				gf.close()
				_check(glen > 1000, "%s: glb file too small (%d bytes)" % [pid, glen])

	# ------------------------------------------------------------- master + overviews
	var master_tris := 0
	var master: Variant = M.get("master", null)
	_check(master is Dictionary, "manifest.master missing")
	var overviews: Variant = M.get("overviews", null)
	_check(overviews is Dictionary, "manifest.overviews missing")
	if master is Dictionary:
		var MS: Dictionary = master
		var mfiles: Dictionary = MS.get("files", {})
		for fk in ["blend", "glb", "preview"]:
			var relp := String(mfiles.get(fk, ""))
			_check(relp != "" and _file_exists_abs(repo.path_join(relp)), "master: files.%s missing (%s)" % [fk, relp])
		var mcounts: Dictionary = MS.get("counts", {})
		var mtris := int(mcounts.get("tris", 0))
		master_tris = mtris
		_check(int(mcounts.get("objects", 0)) > 0, "master: objects count must be > 0")
		_check(mtris > 0, "master: tris count must be > 0")
		_check(mtris < TRI_BUDGET_MASTER, "master: %d tris (>= %d budget)" % [mtris, TRI_BUDGET_MASTER])
		_check(mtris > total_place_tris / 2, "master: tri count (%d) implausibly small vs places (%d)" % [mtris, total_place_tris])
		# placements: grounds
		var placements: Dictionary = MS.get("placements", {})
		var expected_outdoor := {}
		for dname in districts.keys():
			expected_outdoor[String(GROUND_FOR_DISTRICT.get(String(dname), ""))] = "ground"
		for b in buildings:
			expected_outdoor[String(b["id"])] = "building"
		_check(placements.keys().size() == expected_outdoor.size(),
			"master.placements has %d keys, expected %d outdoor places" % [placements.keys().size(), expected_outdoor.size()])
		for dname in districts.keys():
			var gid := String(GROUND_FOR_DISTRICT.get(String(dname), ""))
			_check(placements.has(gid), "master.placements missing ground '%s'" % gid)
			if not placements.has(gid):
				continue
			var pl: Dictionary = placements[gid]
			var rect: Array = districts[dname]["rect"]
			var fpx: Array = pl.get("footprint_px", [])
			_check(fpx.size() == 4, "%s placement: footprint_px must have 4 values" % gid)
			if fpx.size() == 4:
				for i in 4:
					_check(is_equal_approx(float(fpx[i]), float(rect[i])), "%s placement: footprint_px[%d] %s != district rect %s" % [gid, i, str(fpx), str(rect)])
			var pos: Array = pl.get("pos_m", [])
			_check(pos.size() == 3, "%s placement: pos_m must be [x, y, z]" % gid)
			if pos.size() == 3:
				_check(absf(float(pos[0]) - float(rect[0]) / PX_PER_M) < 0.001, "%s placement: pos_m.x %s != district x0_m %s" % [gid, str(pos[0]), str(float(rect[0]) / PX_PER_M)])
				_check(absf(float(pos[1])) < 0.001, "%s placement: ground pos_m.y must be 0" % gid)
				_check(absf(float(pos[2])) < 0.001, "%s placement: pos_m.z must be 0" % gid)
		# placements: buildings vs plan door + footprint
		for b in buildings:
			var bid := String(b["id"])
			_check(placements.has(bid), "master.placements missing building '%s'" % bid)
			if not placements.has(bid):
				continue
			var pb: Dictionary = placements[bid]
			var fp: Array = b["footprint"]
			var door: Array = b["door"]
			var pfp: Array = pb.get("footprint_px", [])
			var pdoor: Array = pb.get("door_px", [])
			_check(pfp.size() == 4 and pdoor.size() == 2, "%s placement: footprint_px/door_px malformed" % bid)
			if pfp.size() == 4:
				for i in 4:
					_check(is_equal_approx(float(pfp[i]), float(fp[i])), "%s placement: footprint_px %s != plan %s" % [bid, str(pfp), str(fp)])
			if pdoor.size() == 2:
				_check(is_equal_approx(float(pdoor[0]), float(door[0])) and is_equal_approx(float(pdoor[1]), float(door[1])),
					"%s placement: door_px %s != plan door %s" % [bid, str(pdoor), str(door)])
			var posb: Array = pb.get("pos_m", [])
			_check(posb.size() == 3, "%s placement: pos_m must be [x, y, z]" % bid)
			if posb.size() == 3:
				var exp_x := float(door[0]) / PX_PER_M
				var exp_y := (CANVAS_H_PX - float(door[1])) / PX_PER_M
				_check(absf(float(posb[0]) - exp_x) < 0.001, "%s placement: pos_m.x %s != door_x/10 %s" % [bid, str(posb[0]), str(exp_x)])
				_check(absf(float(posb[1]) - exp_y) < 0.001, "%s placement: pos_m.y %s != (900-door_y)/10 %s" % [bid, str(posb[1]), str(exp_y)])
				_check(absf(float(posb[2])) < 0.001, "%s placement: pos_m.z must be 0" % bid)
			# local footprint relative to door + composed world footprint
			if posb.size() == 3 and pfp.size() == 4:
				var ox := float(posb[0])
				var oy := float(posb[1])
				var lf: Array = pb.get("local_footprint_m", [])
				if lf.size() == 4:
					_check(absf((ox + float(lf[0])) - float(fp[0]) / PX_PER_M) < 0.005, "%s: local footprint min x does not map back to plan footprint" % bid)
					_check(absf((ox + float(lf[2])) - (float(fp[0]) + float(fp[2])) / PX_PER_M) < 0.005, "%s: local footprint max x does not map back to plan footprint" % bid)
					_check(absf((oy + float(lf[1])) - (CANVAS_H_PX - (float(fp[1]) + float(fp[3]))) / PX_PER_M) < 0.005, "%s: local footprint min y does not map back to plan footprint" % bid)
					_check(absf((oy + float(lf[3])) - (CANVAS_H_PX - float(fp[1])) / PX_PER_M) < 0.005, "%s: local footprint max y does not map back to plan footprint" % bid)
				if lf.size() == 4:
					_check(float(lf[0]) < 0.0 and float(lf[3]) > 0.0,
						"%s: front facade should sit at/behind Y=0 with body extending into +Y" % bid)
		for k in placements.keys():
			_check(expected_outdoor.has(String(k)), "master.placements has unexpected key '%s'" % String(k))

	# ------------------------------------------------------------- overviews + contact sheet
	if overviews is Dictionary:
		var OV: Dictionary = overviews
		for oid in OVERVIEW_IDS:
			_check(OV.has(oid), "manifest.overviews missing '%s'" % oid)
			if not OV.has(oid):
				continue
			var o: Dictionary = OV[oid]
			var relf := String(o.get("file", ""))
			_check(relf != "" and _file_exists_abs(repo.path_join(relf)), "overview %s: file missing (%s)" % [oid, relf])
			var dims := _img_dims(repo.path_join(relf))
			_check(dims.x > 0 and dims.y > 0, "overview %s: PNG undecodable" % oid)
			_check(dims.x == int(o.get("width", -1)) and dims.y == int(o.get("height", -1)),
				"overview %s: PNG is %dx%d, manifest says %sx%s" % [oid, dims.x, dims.y, str(o.get("width", "?")), str(o.get("height", "?"))])
		_check(OV.has("district_campus") and OV.has("district_courtyard") and OV.has("district_town"), "all 3 district overviews required")

	var sheet_abs := repo.path_join("docs/world-lowpoly/contact_sheet.png")
	_check(FileAccess.file_exists(sheet_abs), "docs/world-lowpoly/contact_sheet.png missing (run tools/world_lowpoly_contact.py)")
	if FileAccess.file_exists(sheet_abs):
		var sdims := _img_dims(sheet_abs)
		_check(sdims.x > 0 and sdims.y > 0, "contact_sheet.png undecodable")
		_check(sdims.x >= 2000 and sdims.y >= 1200, "contact_sheet.png too small (%dx%d)" % [sdims.x, sdims.y])

	var readme_abs := repo.path_join("docs/world-lowpoly/README.md")
	_check(FileAccess.file_exists(readme_abs), "docs/world-lowpoly/README.md missing")

	# ------------------------------------------------------------- verdict
	if failures == 0:
		print("PASS: test_world_lowpoly (%d places, %d buildings, %d grounds, master %d tris, %.0f checks)" % [
			PL.keys().size(), buildings.size(), districts.keys().size(), master_tris, float(checks)])
	else:
		print("FAIL: test_world_lowpoly (%d checks, %d failures)" % [checks, failures])
	quit(failures)
