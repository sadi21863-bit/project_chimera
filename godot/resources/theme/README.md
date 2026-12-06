# detective_theme — UI type system

Applied project-wide via `gui/theme/custom` in `project.godot`, so every Control
resolves against it without per-scene wiring. Hand-edited; **do not re-run
`tools/build_ui_theme.gd`** — that generator predates this system and would
overwrite it with the old 14px default.

## Type scale

| Role | Size | Where it comes from | Color |
|---|---|---|---|
| Body | 16 px | `default_font_size` + explicit `Label/Button/LineEdit/TextEdit` items; RichTextLabel via `normal_font_size` | ink `Color(0.93, 0.9, 0.81)` |
| Header | 20 px | Label type variation `Header` | aged gold `Color(0.96, 0.91, 0.78)` |
| Small | 13 px | Label type variation `Small` | muted `Color(0.67, 0.62, 0.52)` |
| Button | 16 px | `Button` type | ink; hover/pressed accent `Color(0.85, 0.6, 0.3)` |

Panel headings, speaker names, screen titles, and the HUD location/time use
**Header**. Secondary chrome (role lines, hints, metadata, card sub-labels,
fine print) uses **Small**. Everything else is body.

### Using a role in a scene (.tscn)

```
[node name="Title" type="Label" parent="Panel/VBox"]
theme_type_variation = &"Header"
```

### Using a role from code (.gd)

```gdscript
lbl.theme_type_variation = "Small"
```

Colors: only *semantic* colors (status green/amber, trust red, evidence gold)
stay as per-node overrides. Structural text colors (ink, muted, gold) come from
the theme — do not re-hardcode them per label.

## Margins

On a 4 px grid: button styleboxes 12/8, panel styleboxes 14/12 (unchanged).
Fixed-offset HUD panels were re-measured for the 16 px body size
(`investigation_hud.tscn`, `hud_clock.tscn`, `dialogue_panel.tscn`).

## Engine gotchas discovered while building this

- Theme type variations serialize as `Header/base_type = &"Label"` per type in
  the `[resource]` section — a `type_variations = {...}` dictionary is silently
  ignored on load.
- A `get_theme_*` lookup made in the same frame as `add_child()` returns stale
  pre-variation values; wait one frame before asserting on them.
- `Label.get_combined_minimum_size()` is the reliable "what will this render
  as" value; an autowrapped label's minimum height is width-dependent and is
  stale until layout has a width.

## Font face

The scale is currently faceless: no .ttf/.otf/.fnt/.woff exists anywhere in the
repo (full-tree scan, 2026-12-06), so sizes/colors/margins are the deliberate
treatment and the engine's default font is the face. Adding a licensed font
completes the system — see `godot/assets/fonts/README.md` ("Status and next
step") for candidates, the drop location, and the exact theme lines to add.
