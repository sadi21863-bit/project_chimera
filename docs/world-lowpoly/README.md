# World Low-Poly Massing — Blockout

**Status: BLOCKOUT · polish one by one.** This folder holds the code-generated low-poly massing
models for Project Chimera's whole world master plan (`docs/world-map-plan.json`): 8 building
exteriors, 3 district grounds, the Crestwood Hall ground-floor cutaway interior, the composed
380 × 90 m world master, Workbench previews, `manifest.json`, and the survey contact sheet.

> These are **low-poly massing models / blockouts** (boxes, prisms, cylinders, icospheres, flat
> shaded palette materials) used to lock silhouette, scale, door/footprint placement and
> composition. They are **not final in-game art** — each place is meant to be polished one by one
> through the builder → preview → review loop below.

## Files

| Path | What |
|---|---|
| `tools/blender/world_lowpoly_factory.py` | Single procedural builder (Blender 5.3.1 headless): places, master, previews, manifest |
| `godot/assets/3d/lowpoly_world/places/<id>.blend` + `.glb` | 12 standalone places (8 buildings, 3 grounds, 1 interior) |
| `godot/assets/3d/lowpoly_world/world_master.blend` + `.glb` | Composed 380 × 90 m world: 3 grounds + 8 buildings at plan coordinates + seam gates |
| `docs/world-lowpoly/previews/<id>.png` | 960×720 orthographic 3/4 previews of the 12 places |
| `docs/world-lowpoly/previews/world_overview.png` | 2000×760 overview of the whole master (ortho az 30° / el 30°) |
| `docs/world-lowpoly/previews/district_{campus,courtyard,town}.png` | 1200×640 district previews with that district's buildings placed |
| `docs/world-lowpoly/manifest.json` | Generated manifest: convention, palette, per-place files/counts/size/polish notes, master placements, overviews |
| `docs/world-lowpoly/contact_sheet.png` | 2200 px-wide charcoal survey sheet (Pillow, reads manifest + previews) |
| `tools/world_lowpoly_contact.py` | Pure Python/PIL contact-sheet generator |
| `godot/tests/test_world_lowpoly.gd` | Headless SceneTree contract test over plan + manifest + files + previews |
| `tools/blender/outdoor_diorama.py` | Top-down orthographic plate renderer for the in-game outdoor world (2x → 1x LANCZOS + grade, halo) |
| `godot/assets/2d/outdoor/campus_ground.png` + `courtyard_ground.png` | Shipped in-game 3D diorama plates: 1400×900 (world 0..1400 × 0..900) and 1200×900 (world 1400..2600 × 0..900), 1 world px = 1 plate px |
| `godot/assets/2d/outdoor/glint_halo.png` | 128×128 soft amber halo behind outdoor SearchGlint sparkles |
| `docs/world-lowpoly/previews/ingame_{campus,courtyard}_2x.png` | Raw 2x plate renders (2800×1800 / 2400×1800) |
| `docs/world-lowpoly/shots/campus_*.png` + `courtyard_*.png` | Windowed in-game screenshots (campus spawn/doors/fountain, courtyard) |

## Commands (from the repo root, PowerShell)

Always redirect Blender output to a log file and read the log afterwards (never pipe Blender
output through `Select-Object`). Runs are deterministic and typically finish in a few minutes.

```powershell
$blender = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"

# Rebuild EVERYTHING: 12 places + master + all previews + manifest
& $blender -b --factory-startup --python tools/blender/world_lowpoly_factory.py -- all *> "$env:TEMP\wlf_all.log"

# Rebuild ONE place only (its .blend/.glb/preview) and update its manifest entry
& $blender -b --factory-startup --python tools/blender/world_lowpoly_factory.py -- place library *> "$env:TEMP\wlf_library.log"

# Rebuild world_master.blend/.glb + world_overview.png + district previews + manifest.master/overviews
& $blender -b --factory-startup --python tools/blender/world_lowpoly_factory.py -- master *> "$env:TEMP\wlf_master.log"

# Geometry/export only, skip PNG renders (append to any of the above)
& $blender -b --factory-startup --python tools/blender/world_lowpoly_factory.py -- all no-render *> "$env:TEMP\wlf_all_norender.log"

# Contact sheet (pure Python/Pillow; run after previews exist)
python tools/world_lowpoly_contact.py

# Godot import once after assets change, then the contract test
& "C:\Users\aditya\Desktop\Godot472\Godot_v4.7.2-stable_win64_console.exe" --headless --path godot --import
& "C:\Users\aditya\Desktop\Godot472\Godot_v4.7.2-stable_win64_console.exe" --headless --path godot --script res://tests/test_world_lowpoly.gd
```

`-- place <id>` works stand-alone: it rebuilds only that place's `.blend`, `.glb` and
`previews/<id>.png` and updates only its entry in `manifest.json` (master/overviews untouched).
If a polish pass changes a building's exterior massing, re-run `-- master` so the master .blend/.glb, world_overview.png and district_*.png pick it up.

## Coordinate convention (locked; single source of truth = `docs/world-map-plan.json`)

Plan pixels: canvas 3800 × 900, origin top-left, y down, **10 px = 1 m**.

```
X_m = px_x / 10.0
Y_m = (900.0 - px_y) / 10.0          # map top/north = +Y, map bottom/south = -Y, Z up in metres
```

World spans **X 0..380 m, Y 0..90 m**. Districts: campus X 0..140, courtyard X 140..260,
town X 260..380. All building doors are on the **south (−Y) face**.

* **Standalone buildings** (`places/<building>.blend|glb`): origin (0,0,0) = **doorstep threshold**
  on the ground. Front facade faces **−Y**; the massing extends into **+Y**. Relative to the plan
  door `[dx, dy]` and footprint `[fx, fy, fw, fh]`:
  `X ∈ [-(dx-fx)/10, +(fx+fw-dx)/10]`, `Y ∈ [(dy-(fy+fh))/10, (dy-fy)/10]` (depth = `fh/10`).
  Lobby and Police Station have a 1.2 m plan gap between door line and footprint south face; their
  entrance porch/steps fill that gap. University's 0.4 m gap holds its entrance steps.
* **Standalone grounds** (`campus_ground`, `courtyard_garden`, `town_street`): origin (0,0,0) at
  the district's **south-west map corner**; local frame spans `X 0..width_m` (east; 140 or 120 m)
  and `Y 0..90 m` (north), with a raised dark base slab `z -1.25..0`.
* **Interior** (`crestwood_hall_interior`): metres straight from `docs/crestwood_layout.json`,
  origin at the Crestwood Hall plan south-west corner, 32 × 18 m, north = +Y. Standalone cutaway;
  it is **not** placed in the outdoor master (Crestwood Hall's exterior is placed as `lobby`).
* **Master composition** (`world_master`): grounds at `(0,0)`, `(140,0)`, `(260,0)` m; buildings at
  `(door_x/10, (900-door_y)/10)` m; seams stay at plan positions:
  * campus ↔ courtyard: world X = 140 m, clear opening **Y 36.8..53.2 m** (plan y 368..532) — open
    wrought-iron arch with hanging lantern (`SeamGates` collection), flanked by lantern gate pillars
    from both ground files.
  * courtyard ↔ town: world X = 260 m, clear opening **Y 31.0..47.0 m** (plan y 430..590) — closed
    iron double gate with lantern + brass scroll in `SeamGates` (planned gate), flanked by pillars.

Seam gate pillars in the ground files are centred just outside the clear opening (`offset =
pillar_size/2`) so the walkable gap matches the plan opening exactly. The master composes one
collection per place (`Place_<id>`) plus `SeamGates`; every standalone place has one collection per
room/root (`Place_<id>`, or `Hall_Shell` + `Room_<room>` for the interior).

All previews use an orthographic 3/4 camera matching `docs/art-style-contract.md` (`az 45°`,
`el 35.264°`, camera offset `(1,-1,1)/√3`, `screen_x=(x+y)/√2`, `screen_y=(-x+y+2z)/√6`), rendered
with `BLENDER_WORKBENCH` (`paint.sl` studio light, `MATERIAL` color, shadows + cavity, `Standard`
view transform) on a `#1a1816` background; the world overview uses `az 30° / el 30°` so the long
canvas fills a 2000×760 frame. Every preview is fitted to that place's actual mesh bounds.

## Current status (all blockout)

Counts are measured from mesh loop triangles at generation time (authoritative live values are in
`manifest.json` and on `contact_sheet.png`).

| # | Place id | Kind | District | Job | Tris | Size W×D×H (m) | Status |
|---|---|---|---|---|---|---|---|
| 01 | `lobby` — Crestwood Hall | building | campus | J06–J16 | 4,128 | 33.2 × 15.1 × 17.7 | BLOCKOUT |
| 02 | `university` — Crestwood University | building | campus | J22 | 2,868 | 34.3 × 14.1 × 15.5 | BLOCKOUT |
| 03 | `library` — University Library | building | campus | J23 | 3,632 | 26.0 × 14.5 × 18.5 | BLOCKOUT |
| 04 | `server_room` — Computing Annex | building | campus | J27 | 1,828 | 15.7 × 12.5 × 11.4 | BLOCKOUT |
| 05 | `police_station` — Police Station | building | campus | J24 | 4,426 | 30.8 × 14.4 × 11.6 | BLOCKOUT |
| 06 | `hospital` — St. Mercy Hospital | building | town | J25 | 4,824 | 39.4 × 18.3 × 19.6 | BLOCKOUT |
| 07 | `bar` — The Rusty Anchor | building | town | J26 | 3,212 | 32.5 × 16.0 × 12.2 | BLOCKOUT |
| 08 | `detective_room` — Ivy Court Apartments | building | town | J28 | 4,980 | 26.3 × 17.2 × 17.7 | BLOCKOUT |
| 09 | `campus_ground` — Crestwood Campus Grounds | ground | campus | J18 | 9,406 | 140.4 × 90.1 × 7.1 | BLOCKOUT |
| 10 | `courtyard_garden` — Walled Courtyard Garden | ground | courtyard | J18 | 12,578 | 120.8 × 90.2 × 7.1 | BLOCKOUT |
| 11 | `town_street` — Old Town · Wharf Street | ground | town | J34 | 5,954 | 120.5 × 90.1 × 6.9 | BLOCKOUT |
| 12 | `crestwood_hall_interior` — Crestwood Hall Ground Floor Cutaway | interior | campus | J02 | 7,084 | 32.3 × 18.3 × 3.1 | BLOCKOUT |
| — | **`world_master`** (11 outdoor places + `SeamGates`) | master | all | — | 58,988 | 380.1 × 90.2 × 20.9 | BLOCKOUT |

## Polishing one place (the loop)

1. Open `tools/blender/world_lowpoly_factory.py` and find the `build_<place>()` function (built from
   small documented helpers: `box/boxm`, `extrude_poly`, `gable_x/gable_y`, `frustum`, `pyramid`,
   `cylinder`, `lathe`, `ico`, `ribbon`, `stairs`, `win_plain/win_frame/win_gothic`, `oculus`,
   `plaque`, `buttress`, trees/lamps/benches/gates etc.). Shared palette lives in `PALETTE` (keys are
   palette names; add a key if a polish pass truly needs a new colour, and note it in the README /
   art contract if it becomes a shared convention).
2. Edit only that place's builder (keep the frame conventions: building door at X=0 facing −Y, body
   in +Y; ground plan paths/pads/search points/gate openings fixed; interior rooms fixed to
   `docs/crestwood_layout.json`). Keep `POLISH_NOTES[<id>]` and `blend_anchor_for()` accurate if the
   massing intent changes. Use `set_collection(...)` if you add new parts that belong to a room/zone.
3. Run `-- place <id>` (append `no-render` while iterating on geometry only). It rewrites
   `places/<id>.blend`, `places/<id>.glb`, `previews/<id>.png` and the place's manifest entry
   (counts, `size_m`).
4. Review `docs/world-lowpoly/previews/<id>.png` at full size (and compare against
   `previews/world_overview.png` scale). Iterate until the silhouette/details read as intentional
   low-poly architecture in our palette.
5. If exterior massing changed (not just detail), run `-- master` to re-compose
   `world_master.blend/.glb` + `world_overview.png` + `district_*.png` and refresh manifest
   `master`/`overviews`; then `python tools/world_lowpoly_contact.py`.
6. Run the Godot test (`test_world_lowpoly.gd`) before handing off. Nothing here is committed; the
   repo is left clean of build outputs outside `godot/assets/3d/lowpoly_world/` and
   `docs/world-lowpoly/`.

## In-game outdoor diorama (Godot 2D world)

The in-game outdoor world (2600×900 world px: Campus 0..1400, Courtyard 1400..2600) now
presents the same low-poly world as **top-down orthographic Blender renders**, not 2D painted
plates or tiles:

* `tools/blender/outdoor_diorama.py` builds the 3D world master subset (3 grounds + 8 buildings
  + `SeamGates`) at exact plan metres, adds plate-only dressing in a `PlateDressing` collection
  (seam-rim lawn/path fill at X=140 m so the campus/courtyard seam has no gap, subtle mown lawn
  bands, extra autumn trees, flower drifts, shrubs, rose beds in verified free lawn — never saved
  into the low-poly master/places), and renders with Workbench (`paint.sl` rotated -25°,
  `MATERIAL`, shadows + cavity, `light_direction=(0.55,0.42,0.72)`) from straight above:
  * campus camera: world centre `(70, 45)` m, `ortho_scale 140 m`, **2800×1800** → LANCZOS
    downsample + gentle grade → `godot/assets/2d/outdoor/campus_ground.png` **1400×900**
    (`world px = plate px`: `X_m = px/10`, `Y_m = (900 - py)/10`).
  * courtyard camera: world centre `(200, 45)` m, `ortho_scale 120 m`, **2400×1800** →
    `courtyard_ground.png` **1200×900** (local 0..1200 × 0..900).
  * raw 2x renders are kept in `docs/world-lowpoly/previews/ingame_*_2x.png`; the same post step
    writes `glint_halo.png`.
* Re-render plates: `& $blender -b --factory-startup --python tools/blender/outdoor_diorama.py *> "$env:TEMP\wlf_diorama.log"` (append `-- campus` or `-- courtyard` to render one plate; ~65 s total).
* Godot wiring: `godot/scenes/locations/campus.tscn|gd` (`Campus/Backdrop` = campus plate at
  (700,450), z -10; `Props/Prop_Fountain` (700,430) + `Props/Prop_Bench` (342,320) as bare
  anchors; runtime `SearchPoint_campus_fountain`/`SearchPoint_campus_bench` with `SearchGlint` +
  `GlintHalo`; `BuildingPortal`s `DoorToUniversity` (437,200), `DoorToPoliceStation` (437,590),
  `DoorToDorm` (962,590) — no portals on reserved Library/Annex plots; in-world plaque labels
  for all 5 plots below the top HUD band; building/fountain/bench `Solids`), and
  `courtyard.tscn|gd` (`Courtyard/Ground` = courtyard plate at local (600,450); `Props/Prop_Bench`
  + `SearchPoint_courtyard_bench` + glint at local (346,288) = world (1746,288); in-world
  `NameLabel` plaque; parterre + bench `Solids`). `outdoor_world.tscn` keeps `NavigationBridge`
  but drops the old flat `BridgeVisual`; `outdoor_world.gd` unchanged (opens `Campus/Walls/East`
  + `Courtyard/Walls/West`, leaves `Courtyard/Walls/East` closed, camera 0..2600 × 0..900).
* Contract test: `godot --headless --path godot --script res://tests/test_outdoor_polish.gd`
  (`PASS: test_outdoor_polish (392 checks)`) locks plate paths/sizes/coverage, seam pixel
  continuity (no void line), no legacy TileMapLayer/GrassLayer/ColorRect/BridgeVisual/prop
  sprites, portal + prop + SearchPoint + SearchGlint anchors, label/HUD-safe plaque rects,
  spawns, camera limits and standalone scenes. Committed `test_world_map_plan.gd` (505 checks)
  cross-checks the same plan anchors.
* Windowed screenshots (1280×720, HUD visible) live in `docs/world-lowpoly/shots/`:
  `campus_spawn`, `campus_university`, `campus_dorm`, `campus_library_bench`, `campus_fountain`,
  `campus_annex`, `courtyard_spawn`, `courtyard_bench`, `courtyard_south`.

## Budgets & automation

| Scope | Target | Hard gate (test) |
|---|---|---|
| Building exterior massings | ~1,000–5,000 tris (server_room/detective_room/docs may run lean or near 5k) | ≥ 1,000 and < 8,000 tris |
| District grounds | < 20,000 tris each | not explicitly gated beyond > 0; keep < 20k |
| Interior cutaway | low-poly blockout (~7k tris) | > 0 |
| `world_master` total | ~59k tris | < 100,000 tris |
| Preview PNGs | 960×720 places, 1200×640 districts, 2000×760 world | decodable, places exactly 960×720, overviews match manifest dims |

`godot/tests/test_world_lowpoly.gd` checks: manifest place keys exactly cover the 8 plan buildings
+ 3 grounds + 1 interior; every place has existing `.blend`/`.glb`/preview files; counts > 0;
building tri budgets (≥ 1,000, < 8,000); `size_m`, `blend_anchor` and `polish_notes` present; preview
PNG dimensions decode (960×720 places, manifest dims for world/district overviews); master files +
counts (< 100k) exist; `master.placements` matches plan footprints, door pixels and the px→m mapping
(`pos_m = [door_x/10, (900-door_y)/10, 0]`, grounds at district `x0/10`); `SeamGates`/master
collection data present; `contact_sheet.png` (2200 px wide) and this README exist.

Also run `godot --headless --path godot --import` once after assets change so Godot registers the
new `.glb` resources.
