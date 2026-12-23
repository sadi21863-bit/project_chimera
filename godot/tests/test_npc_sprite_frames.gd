extends SceneTree

## Verifies every dorm NPC profile gets a SpriteFrames resource with the animations the
## movement/idle wiring in npc.gd and detective.gd expects.

## Requires the full J21 four-direction sheet: idle/walk/talk for each cardinal
## direction (96x96 cells; walk is a 4-frame cycle, idle/talk 2 frames).
const REQUIRED_ANIMS := [
	"idle_down", "idle_left", "idle_right", "idle_up",
	"walk_down", "walk_up", "walk_left", "walk_right",
	"talk_down", "talk_left", "talk_right", "talk_up",
]

func _initialize() -> void:
	var factory := preload("res://resources/npc_profiles/npc_profile_factory.gd")
	var profiles = factory.create_all_profiles()
	var failures := 0

	if profiles.is_empty():
		print("FAIL: no profiles created")
		failures += 1

	for p in profiles:
		if p.sprite_frames == null:
			print("FAIL: %s has no sprite_frames" % p.npc_id)
			failures += 1
			continue
		for anim in REQUIRED_ANIMS:
			if not p.sprite_frames.has_animation(anim):
				print("FAIL: %s sprite_frames missing animation '%s'" % [p.npc_id, anim])
				failures += 1
		if p.sprite_frames.has_animation("idle_down"):
			var tex: Texture2D = p.sprite_frames.get_frame_texture("idle_down", 0)
			if tex == null or tex.get_size() != Vector2(96, 96):
				print("FAIL: %s sprite cell should be 96x96 (got %s)" % [p.npc_id, str(tex.get_size()) if tex != null else "null"])
				failures += 1

	var detective_frames = load("res://resources/sprite_frames/detective.tres")
	if detective_frames == null:
		print("FAIL: detective sprite_frames resource missing")
		failures += 1
	else:
		for anim in REQUIRED_ANIMS:
			if not detective_frames.has_animation(anim):
				print("FAIL: detective sprite_frames missing animation '%s'" % anim)
				failures += 1
		if detective_frames.has_animation("idle_down"):
			var dtex: Texture2D = detective_frames.get_frame_texture("idle_down", 0)
			if dtex == null or dtex.get_size() != Vector2(96, 96):
				print("FAIL: detective sprite cell should be 96x96 (got %s)" % (str(dtex.get_size()) if dtex != null else "null"))
				failures += 1

	if failures == 0:
		print("PASS: test_npc_sprite_frames — all profiles + detective have full sprite_frames")
	quit(failures)
