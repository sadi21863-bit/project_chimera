# Project Chimera — World Map Master Plan

> **Inside-out.** We started with the rooms: single-room 3D cutaways for Crestwood Hall
> (`lobby`, `bedroom_1..3`, `hallway`, `landing`) wired by real doors. This plan zooms out
> one layer at a time: **room cutaways → building floor graph → building plots on one
> continuous outdoor canvas → walkable gates → Old Town street**. Every front door has
> exactly one exterior doorstep, and the travel-map dashboard stays an optional shortcut.

| Artifact | Purpose |
|---|---|
| `docs/world-map-plan.json` | Single source of truth (districts, plots, doors, paths, gates, search points, room graph, phasing). |
| `docs/world-map-plan.png` | Survey sheet rendered from the JSON (2200×1340): map, room graph, place registry. |
| `tools/make_world_map_plan.py` | Deterministic PIL/numpy renderer for the sheet. |
| `godot/tests/test_world_map_plan.gd` | Gate (~500 checks): keeps the JSON/PNG in sync with `outdoor_world`, `BuildingPortal`s, search points + glints, cutaway layouts and `LocationManager`. |
| `godot/assets/3d/lowpoly_world/` + `docs/world-lowpoly/` | Low-poly 3D massing of the whole plan (12 per-place `.blend`/`.glb` + `world_master` + previews + manifest), built by `tools/blender/world_lowpoly_factory.py` so each place can be polished one by one. See `docs/world-lowpoly/README.md`. |

Regenerate the survey sheet with `python tools/make_world_map_plan.py`; gate with
`godot --headless --path godot --script res://tests/test_world_map_plan.gd`.

---

## 1. The world at a glance

The outdoor world is **one continuous 2D canvas** (no travel transitions between
districts). Built today: 2600×900 (Campus + Courtyard). The master canvas extends east to
**3800×900** with the Old Town street strip:

```
  x=0                   1400                     2600                     3800
  +---------------------+------------------------+------------------------+  y=0 (north)
  | 01 CRESTWOOD CAMPUS | 02 WALLED COURTYARD    | 03 OLD TOWN (planned)  |
  |  University  Annex  |                        |  Hospital  Bar  IvyCt  |
  |  Library   [quad]   |    garden paths        |  ===== Wharf Street ===|
  |  Police    Crestwood|    planter + bench     |      promenade/park    |
  +-------------GATE----+--------GATE (planned)--+------------------------+  y=900 (south)
    built seam x=1400          planned seam x=2600
```

| # | District | Rect (world px) | Spawn | Status | Scene / plate | Job |
|---|---|---|---|---|---|---|
| 01 | Crestwood Campus | `[0, 0, 1400, 900]` | `(700, 750)` | built | `campus.tscn` / `assets/2d/outdoor/campus_ground.png` | J18 |
| 02 | Walled Courtyard | `[1400, 0, 2600, 900]` | `(1800, 360)` | built | `courtyard.tscn` / `assets/2d/outdoor/courtyard_ground.png` | J18 |
| 03 | Old Town — Wharf Street | `[2600, 0, 3800, 900]` | `(2680, 500)` | planned | `town.tscn` / `assets/2d/outdoor/town_ground.png` | J34 |

- **Viewport / scale**: 1280×720, outdoor camera zoom 1.0, panning camera limited to the
  world bounds; character sprite 96 px. District rects are `[x0, y0, x1, y1]`, building
  footprints are `[x, y, w, h]`, doors/paths are `[x, y]` — all in world pixels, origin
  top-left, y down.
- **Gates (seams)**:
  - `campus_to_courtyard` — **built**: x=1400, opening y 368..532. Campus `Walls/East`
    and courtyard `Walls/West` are opened at runtime; the hedges already leave this gap.
  - `courtyard_to_town` — **planned (J34)**: x=2600, opening y 430..590 (courtyard east
    wall, local x=1200). The courtyard east wall stays solid until J34.
- **Why one canvas**: assets, lighting tint, camera limits and navigation stay resident;
  campus ↔ courtyard ↔ town are walked without a load or fade, and the map dashboard
  reflects the same coordinates.

---

## 2. Inside-out: Crestwood Hall first

Crestwood Hall is the only multi-room building and the template for the room graph.
Its exterior plot is the brick gothic dorm on campus at `[800, 444, 324, 134]`, portal
`DoorToDorm` at `(962, 590)` → `lobby`, return `(962, 590)`.

**Floor graph** (every edge is a real door; `test_world_map_plan` verifies bidirectional
links against the room layouts):

```
CAMPUS ──front double doors──▶ LOBBY (ground)
                                 │ ROOMS door (DoorToCorridor)
                                 ▼
                       CORRIDOR (ground) ──▶ Common Room  (J16)
                                 │       ──▶ Kitchen      (J15)
                                 │       ──▶ Bathroom     (J14)
                                 │       ──▶ Alex's Room  (J07, cutaway)
                                 │ STAIRS (DoorToLanding)
                                 ▼
                       UPPER LANDING ─────▶ Jordan  (J08, cutaway)
                                 │       ──▶ Sam     (J09, cutaway)
                                 │       ──▶ Riley   (J10)
                                 │       ──▶ Morgan  (J11)
                                 │       ──▶ Casey   (J12)
                                 └───────▶ Daniel  (J13)
```

| Room id | Name | Floor | Size (m) | Exit to | Doors | Status | Job |
|---|---|---|---|---|---|---|---|
| `lobby` | Lobby | ground | 4.8 × 4.0 | campus | Corridor | cutaway | J06 |
| `hallway` | Corridor | ground | 10.6 × 4.0 | lobby | Common, Kitchen, Bathroom, Alex, Landing | cutaway | J06b |
| `landing` | Upper Landing | upper | 12.8 × 4.2 | hallway | Jordan, Sam, Riley, Morgan, Casey, Daniel | cutaway | J06c |
| `bedroom_1` | Alex's Room | ground | 4.8 × 4.0 | hallway | — | cutaway | J07 |
| `bedroom_2` | Jordan's Room | upper | 4.8 × 4.0 | landing | — | cutaway | J08 |
| `bedroom_3` | Sam's Room | upper | 4.8 × 4.0 | landing | — | cutaway | J09 |
| `bedroom_4` | Riley's Room | upper | 4.8 × 4.0 | landing | — | legacy | J10 |
| `bedroom_5` | Morgan's Room | upper | 4.8 × 4.0 | landing | — | legacy | J11 |
| `bedroom_6` | Casey's Room | upper | 4.8 × 4.0 | landing | — | legacy | J12 |
| `daniel_room` | Daniel's Room | upper | 4.8 × 4.0 | landing | — | legacy | J13 |
| `bathroom` | Bathroom | ground | — | hallway | — | legacy | J14 |
| `kitchen` | Kitchen | ground | — | hallway | — | legacy | J15 |
| `common_room` | Common Room | ground | — | hallway | — | legacy | J16 |

- **6 / 13 rooms are full 3D cutaways** (`lobby`, `hallway`, `landing`, `bedroom_1`,
  `bedroom_2`, `bedroom_3`), each with its own `docs/room_layouts/<id>.json`, 1440×1200
  day/night plates and baked diamond-wall colliders.
- The J19 floor-plan dashboard (`assets/2d/ui/crestwood_floor_plan.png`, 32×18 m) remains
  the in-game map for the building; the room graph above is the movement truth.
- Legacy rooms keep working as single-room scenes until their cutaway job lands. New
  cutaway builders live in `tools/blender/room_factory.py` — one editor at a time.
- `crestwood_hall_interior` in the low-poly world models is the 3D massing of the
  `docs/crestwood_layout.json` 32×18 m floor plate, the inside-out counterpart of the
  exterior blockout.

---

## 3. Place registry — where every place lives

| # | Building | Sign | District | Footprint `[x,y,w,h]` | Door px | Portal node | Dest id | Exterior | Interior | Job |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Crestwood Hall | CRESTWOOD HALL | campus | `[800, 444, 324, 134]` | `(962, 590)` | `DoorToDorm` | `lobby` (alias `dorm`) | built | 13-room graph, 6 cutaways | J06–J16 |
| 02 | Crestwood University | UNIVERSITY | campus | `[270, 66, 334, 130]` | `(437, 200)` | `DoorToUniversity` | `university` | built | legacy → cutaway | J22 |
| 03 | University Library | LIBRARY | campus | `[40, 224, 256, 142]` | `(168, 366)` | `DoorToLibrary` | `library` | **plot reserved** | legacy → cutaway | J23 |
| 04 | Computing Annex | SERVER ROOM | campus | `[626, 118, 150, 122]` | `(701, 240)` | `DoorToServerRoom` | `server_room` | **plot reserved** | legacy → cutaway | J27 |
| 05 | Police Station | POLICE STATION | campus | `[286, 450, 302, 128]` | `(437, 590)` | `DoorToPoliceStation` | `police_station` | built | legacy → cutaway | J24 |
| 06 | St. Mercy Hospital | ST. MERCY HOSPITAL | town | `[2660, 220, 390, 180]` | `(2855, 400)` | `DoorToHospital` | `hospital` | planned | legacy → cutaway | J25 |
| 07 | The Rusty Anchor | THE RUSTY ANCHOR | town | `[3090, 250, 320, 150]` | `(3250, 400)` | `DoorToBar` | `bar` | planned | legacy → cutaway | J26 |
| 08 | Ivy Court Apartments | IVY COURT | town | `[3460, 230, 260, 170]` | `(3590, 400)` | `DoorToYourRoom` | `detective_room` | planned | legacy → cutaway | J28 |
| 09 | Walled Courtyard | (garden) | courtyard | district | bench `(1746, 288)` | — | `courtyard` | built | — | J18 |

Notes:

- **Doors sit on the south face** (or its doorstep apron, as with the three already-drawn
  campus buildings: the drawn body ends a few pixels above the portal). Every door lies
  on a planned path or inside the Wharf Street band, so a walkable route exists from the
  spawn to every doorstep.
- `return_pos` equals the door px: when exiting an interior, the detective returns to the
  same doorstep (`OUTDOOR_ENTRY_POSITIONS` in `main.gd` for campus buildings; a per-door
  return table or `_outdoor_return_positions` for Old Town).
- Reserved/planned plots have **no live `BuildingPortal` yet** — `test_world_map_plan`
  enforces that built plots have a portal at the exact plan door with matching `dest_id`
  / `building_id` / `return_area_id`, and unbuilt plots do not.
- Interior search points are already defined in `SearchData` and mapped in the plan JSON
  (`university_noticeboard`, `library_research`, `server_workstation`, `case_board`,
  `hospital_lockers`, `bar_booth`, `desk_case_notes`, …). Single-room cutaways should
  place the visible props and sparkles on those anchors.

### Exterior search points

| Point id | District | World pos | Prop node | Notes |
|---|---|---|---|---|
| `campus_fountain` | campus | `(700, 430)` | `Campus/Props/Prop_Fountain` | quad centrepiece; plaza ring r≈78 solid |
| `campus_bench` | campus | `(342, 320)` | `Campus/Props/Prop_Bench` | label "a bench near the library" — right outside the reserved Library plot |
| `courtyard_bench` | courtyard | `(1746, 288)` | `Courtyard/Props/Prop_Bench` local `(346, 288)` | walled-garden bench near the west gate path |

All three carry a `SearchGlint` sparkle child in the live scenes.

---

## 4. District plans

### 4.1 Crestwood Campus (x 0–1400) — built, with two reserved infill plots (J33)

- **North-west**: Crestwood University `[270..604, 66..196]`, door `(437, 200)`.
- **West-middle (reserved J33)**: University Library `[40..296, 224..366]`, door
  `(168, 366)` on the south face. Sits just west of the existing bench `(342, 320)` so the
  bench label stays honest. Tree at `(146, 168)` sits north of the plot; the tree near
  `(134, 408)` frames its west flank.
- **North-centre (reserved J33)**: Computing Annex `[626..776, 118..240]`, door
  `(701, 240)` on the south face, on the axis down to the quad fountain `(700, 430)`.
  The trees at `(638, 264)` / `(762, 264)` currently baked near that doorstep must be
  moved aside in J33 to keep the walkway clear.
- **South-west**: Police Station `[286..588, 450..578]`, door `(437, 590)`.
- **Centre-east / south**: Crestwood Hall `[800..1124, 444..578]`, door `(962, 590)`.
- **Quad**: fountain + plaza at `(700, 430)`; bench near the library at `(342, 320)`.
- **Spawn** `(700, 750)` on the south walkway; walkways fan from spawn to the dorm,
  fountain, quad → University / Police / Library / Annex, and east to the courtyard gate
  at `(1400, 450)`. Exact polylines are in `world.plan_paths.campus`.
- **East edge**: hedge gap `y 368..532` = walkable gate to the courtyard
  (`Walls/East` opened at runtime; nav bridge spans x 1280..1520, y 260..640).

**J33 deliverables**: repaint the Library and Annex plots into `campus_ground.png` (+
`tools/outdoor_polish.py` functions), add `DoorToLibrary` / `DoorToServerRoom` portals
at the plan doors, add collision solids + navigation holes for the two footprints, move
the conflicting trees, add `library` / `server_room` entries to `OUTDOOR_ENTRY_POSITIONS`
and update `test_outdoor_polish` + `test_world_map_plan` expectations.

### 4.2 Walled Courtyard (x 1400–2600) — built

- 1200×900 world-local plate (`assets/2d/outdoor/courtyard_ground.png`), offset
  `(1400, 0)` in `outdoor_world.tscn`.
- Walled garden: west gate at world `(1400, 450)` (shared with campus), central planter /
  oak at world `(2060, 360)` (solid r≈50), searchable bench at world `(1746, 288)`, paths
  from the west gate to spawn `(1800, 360)` → bench spur → garden walk → east gate
  `(2600, 510)` (planned).
- **J34**: open the east wall/hedge at local y 430..590 for the Old Town gate.

### 4.3 Old Town — Wharf Street (x 2600–3800) — planned J34

A compact 1200×900 harbour-town strip east of the courtyard, all buildings facing south
onto Wharf Street:

- **Wharf Street** (walkable cobbles): world `[2620, 400, 1160, 200]` → y 400..600,
  from x 2620 to 3780. Spawn `(2680, 500)` just inside the west gate `(2600, 510)`.
- **South promenade** (y 610..868): railed riverside walk with trees, lamps, benches —
  no building doors here, it is the scenic/ambient band.
- **North row (front doors on y=400)**:
  - St. Mercy Hospital `[2660..3050, 220..400]`, door `(2855, 400)`, portal
    `DoorToHospital` → `hospital`.
  - The Rusty Anchor `[3090..3410, 250..400]`, door `(3250, 400)`, portal `DoorToBar` →
    `bar`.
  - Ivy Court Apartments `[3460..3720, 230..400]`, door `(3590, 400)`, portal
    `DoorToYourRoom` → `detective_room` ("Your Room").
- **Ground plate**: `assets/2d/outdoor/town_ground.png` (1200×900), drawn by an extension
  of `tools/outdoor_polish.py` in the same palette; night tint via the shared outdoor
  modulate.
- **J34 deliverables**: extend `outdoor_world.tscn` with a `Town` child at `(2600, 0)`,
  raise `WORLD_SIZE` to `(3800, 900)` and `LocationManager.OUTDOOR_IDS` to include
  `"town"`, add the courtyard east gate + collisions/nav, the three portals, per-door
  return positions, update `test_outdoor_world` camera limits (3800), `test_outdoor_polish`,
  `test_outdoor_transitions` and `test_world_map_plan` (`current_canvas_px`, built gates).

---

## 5. Door & travel contract

1. **Exterior (outdoor world)**: `BuildingPortal` (extends `DoorTrigger`) sits at the plan
   door px, with `dest_id`, `dest_label`, `building_id = dest_id`, `interior_entry_id`,
   `return_area_id = building.district`. Walking into it (or pressing interact) triggers
   `LocationManager.travel(dest_id)`.
2. **Interior**: a single-room cutaway has one `ExitDoor` back to its exterior area;
   Crestwood Hall rooms use the room graph above. The interior spawn never overlaps a
   collider; `test_room_cutaway` pins clearance and prompt winners.
3. **Return**: leaving an interior returns to the same outdoor doorstep
   (`OUTDOOR_ENTRY_POSITIONS[prev_id]` / saved outdoor position), keeping the player on
   the path they entered from.
4. **Travel map (M)** stays an optional shortcut: Crestwood Hall floor plan + resident
   dots + off-plan sidebar for campus/courtyard/town places; travel hours come from
   `LocationManager.LOCATIONS` (campus ↔ courtyard ↔ town need none once outdoor).
5. **Fail-closed guards**: `test_world_map_plan` fails if a plan door / portal / prop /
   search point / layout drifts from the JSON. When a planned plot is implemented, flip
   its status in the JSON in the same commit.

---

## 6. Low-poly world models — polish one by one

Alongside the survey sheet, the whole plan is generated as **low-poly 3D massing** so
each place can be polished individually (procedural blockout + visual iteration loop):

- **Factory**: `tools/blender/world_lowpoly_factory.py` (Blender 5.3.1 headless).
  - `-- all` builds every place + master + previews + manifest.
  - `-- place <id>` rebuilds one place (`.blend`, `.glb`, preview) for fast iteration.
  - `-- master` rebuilds the composed world (380×90 m) + overview previews.
  - `-- no-render` skips PNG renders.
- **Scale/space**: `10 world px = 1 m`; plan X east, plan Y mapped to Blender `(900 - y)/10`
  so the map's top is north. Doorsteps are the local origin of standalone building
  models with the facade facing south (-Y).
- **Places (12)**: 8 buildings (`lobby`, `university`, `library`, `server_room`,
  `police_station`, `hospital`, `bar`, `detective_room`), 3 grounds (`campus_ground`,
  `courtyard_garden`, `town_street`), and `crestwood_hall_interior` (32×18 m cutaway from
  `docs/crestwood_layout.json` with per-room collections). `world_master.blend` composes
  everything at exact plan coordinates.
- **Artifacts**: `godot/assets/3d/lowpoly_world/places/<id>.blend/.glb`,
  `godot/assets/3d/lowpoly_world/world_master.blend/.glb`,
  `docs/world-lowpoly/previews/*.png`, `docs/world-lowpoly/contact_sheet.png`,
  `docs/world-lowpoly/manifest.json` (tri counts, bounds, files, status `blockout`),
  `docs/world-lowpoly/README.md`.
- **Polish loop**: edit the place's builder in the factory → run `-- place <id>` → read
  `docs/world-lowpoly/previews/<id>.png` → iterate. Status in the manifest starts at
  `blockout`; promote a place as it is polished. `godot/tests/test_world_lowpoly.gd`
  gates file presence, tri budgets and plan-coordinate alignment.

---

## 7. Phasing

| Job | Scope | Depends on | Status |
|---|---|---|---|
| **J18** | Campus + courtyard illustrated plates, gates, portals, props + glints | — | in progress |
| **J19+** | Map dashboard districts (campus/Old Town inset from plan JSON) | J18, J33/J34 | planned |
| **J33** | Campus infill exteriors: Library + Computing Annex plots, portals, solids/nav | J18 | planned |
| **J22–J28** | Remaining interior cutaways: University (J22), Library (J23), Police Station (J24), Hospital (J25), Rusty Anchor (J26), Server Room (J27), Your Room (J28) | plot + door of each place | planned |
| **J34** | Old Town — Wharf Street district, 3800×900 world, Hospital/Bar/Ivy Court portals, courtyard east gate | J18, J33 | planned |
| **J35** | Low-poly world master models (per-place polish loop) | plan JSON | blockout generated alongside this plan |
| **J10–J16** | Remaining Crestwood Hall cutaways: Riley, Morgan, Casey, Daniel, Bathroom, Kitchen, Common Room | J09 templates | in progress |

Order rationale: finish the campus foundations (J18) → paint the two reserved campus
plots (J33) → build the Old Town strip and its three front doors (J34) → cutaway each
building interior (J22–J28) in parallel with the room cutaways (J10–J16), using the
low-poly place models as the blockout/polish base.
