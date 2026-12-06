# Project Chimera — Asset Pass

The project now contains a low-poly Blender-oriented environmental asset set integrated into the existing 2D isometric game.

## Source assets

`godot/assets/3d/dorm/`

- bed
- desk
- chair
- bookshelf
- locker
- lamp
- trash_bin
- evidence_board
- suitcase
- security_camera

The editable Blender source generator is:

`tools/blender/generate_chimera_assets.py`

## Game assets

`godot/assets/2d/dorm_props/`

These PNGs are deterministic isometric renders of the source GLBs and are what the current 2D Godot scenes display.

## Integration

`godot/scripts/ui/prop_visuals.gd` handles common placement. Bedrooms, generic locations, and the main dorm hall call it automatically.

`godot/scenes/debug/asset_gallery.tscn` is provided as a quick visual verification scene.
