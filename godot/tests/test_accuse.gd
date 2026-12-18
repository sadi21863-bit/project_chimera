extends SceneTree

func _initialize() -> void:
	var inv = preload("res://autoload/investigation.gd").new()
	inv.set("persist_enabled", false)
	var st = preload("res://autoload/standing.gd").new()
	st.set("persist_enabled", false)
	var cf = preload("res://autoload/case_file.gd").new()
	cf.set("_investigation", inv)
	cf.set("_standing", st)
	var failures := 0

	var r1: Dictionary = cf.accuse("riley")
	if r1["accepted"] != false:
		failures += 1; print("FAIL: should reject with no evidence")
	if absf(st.get_standing("riley") - (-0.15)) > 0.001:
		failures += 1; print("FAIL: rejected accusation should drop suspect standing by 0.15")
	if cf.resolved != false:
		failures += 1; print("FAIL: rejected accusation should not resolve the case")

	inv.discover_clue("clue_pills")
	inv.discover_clue("clue_medbook")
	var r2: Dictionary = cf.accuse("riley")
	if r2["accepted"] != true:
		failures += 1; print("FAIL: should accept once case is built")
	# accuse() now resolves the ending the same way the preview does (_determine_ending).
	# With average standing below 0.3, accusing anyone other than sam is the tabloid story.
	if r2["ending_id"] != "ending_tabloid":
		failures += 1; print("FAIL: low-standing riley accusation should yield ending_tabloid, got %s" % r2["ending_id"])
	if cf.resolved != true or cf.accused_id != "riley":
		failures += 1; print("FAIL: case should be resolved against riley")
	if absf(st.get_standing("riley") - (-0.65)) > 0.001:
		failures += 1; print("FAIL: accused standing wrong: %f" % st.get_standing("riley"))
	if absf(st.get_standing("casey") - (-0.3)) > 0.001:
		failures += 1; print("FAIL: friend standing should drop 0.3, got %f" % st.get_standing("casey"))

	# With standing high enough, the same accusation keeps the suspect-specific ending.
	var st2 = preload("res://autoload/standing.gd").new()
	st2.set("persist_enabled", false)
	for id in ["alex", "jordan", "sam", "riley", "morgan", "casey"]:
		st2.adjust(id, 1.0)
	var cf2 = preload("res://autoload/case_file.gd").new()
	cf2.set("_investigation", inv)
	cf2.set("_standing", st2)
	var r3: Dictionary = cf2.accuse("riley")
	if r3["accepted"] != true or r3["ending_id"] != "ending_riley":
		failures += 1; print("FAIL: high-standing riley accusation should be ending_riley, got %s" % r3["ending_id"])
	cf2.free(); st2.free()

	inv.free(); st.free(); cf.free()
	if failures == 0:
		print("PASS: test_accuse")
	quit(failures)
