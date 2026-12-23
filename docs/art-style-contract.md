# Project Chimera — Art Style Contract & Color Bible

**Status:** locked 2026-12-22 (Job 01). Every new asset must comply; deviations need a note here.

## 0. Working method (budget-adjusted hybrid pipeline)

1. **One job per session** (see `docs/production-jobs.md`). Each job is small, isolated, and ends with a
   **test gate** (numeric check + screenshot review). A failure redoes only that job.
2. **References first:** curated references per asset/room (Wikimedia via `tools/ref_fetch.py`,
   curated environment galleries, NLT environment study `docs/nlt-media-reference-research.md`).
   No paid image/video generation: use local Blender + Python + free references.
3. **Math before pixels:** dimensions in metres, camera projection formulas, room coordinates,
   palette hex values. Models are generated procedurally by scripts (reproducible).
4. **Iterate on renders, review at game scale and in-engine.**
5. **Locked invariants** below (camera, light, palette, anchors, naming) are the "color bible".

## 1. Camera contract

| Use | Projection | Azimuth | Elevation | Notes |
|---|---|---|---|---|
| Rooms / props / characters / map dioramas | Orthographic | 45° (front-right) | 35.264° | Blender `prop_factory.py` convention; `screen_x=(x+y)/√2`, `screen_y=(x−y)/√6−2z/√6`, depth `(x−y+z)/√3` |
| Building overview (Crestwood Hall, campus) | Orthographic | 45° | 50° | Wider plan view; same axes, floors readable behind low cutaway walls |
| Room plates | Render at the room's own wall-rect aspect ratio | — | — | `ArchivalBackdrop` cover-fits 1:1; no pillarbox |
| Character sprites | Same orthographic camera as rooms | 45° | 35.264° | J21 `character_factory.py`: 96×96 true-iso rendered cells, 4 cardinal directions banked (8-direction source supported), idle/walk/talk animations, 96 px apparent height in-game |

No flat top-down 90° views, no front-view sprites in rooms.

### 1a. Cutaway room plate recipe (J07+, implemented)
- **Standard room:** 4.8 × 4.0 m floor, two full back walls cut to **2.12 m** with a wood
  cut-cap, open front edges, and a 0.20 m plinth. Between them the walls carry the two-tone
  sky window (crimson/teal curtains on a brass rod) and one real door (0.95 × 2.02 m opening,
  frame/lintel/threshold, wood leaf swung into the room, brass room plaque); either back wall
  may take the door (J06 Crestwood Hall Lobby: right-wall front double glass EXIT
  doors to campus + left-wall closed ROOMS door to the corridor, reception counter,
  pigeonhole key rack, grandfather clock, bench, noticeboard, runner/checker floor;
  J06b Corridor: 10.6 × 4.0 m with four widely spaced back-wall doors — LOBBY,
  COMMON, KITCHEN, BATH — plus ALEX on the end wall, the lit SNACKS vending
  machine, cork noticeboard + radiator, two framed pictures, deep-wood wainscot,
  ascending staircase in the front-right corner — now a real DoorToLanding up to the
  J06c Upper Landing — and a teal bench + plants) — J06c Upper Landing: 12.8 × 4.2 m,
  six back-wall doors spaced 2.0 m apart (JORDAN, SAM, RILEY, MORGAN, CASEY, DANIEL)
  with five framed gallery pictures in the 0.91 m wall gaps, a right-wall STAIRS door
  back down to the corridor, a curtained window above a teal window seat, two plants
  and three amber pendant globes.
  J07 Alex: right-wall wood door; J08 Jordan: left wall, hinged far jamb, 85° open;
  J09 Sam: cool grey planks/navy wainscot, left-wall window with blue curtains,
  right-wall 70° door with cyan smart-lock LED, 3-monitor code/CCTV desk with
  glowing PC tower + cyan LED strip, navy channel-tufted bed, tech bookshelf with
  NAS/rubber duck/energy cans, hoodie office chair, mini-fridge and pixel-motif rug).
  Every room varies floor direction, furniture silhouettes and palette per the color bible;
  long rooms use their own `ROOM_FRAMES` entry (same 192 × 160 logical plate, different
  `PX_M`/`CX`/`CY` — corridor: 62.96 px/m, CX 213.08, CY 545.0; upper landing: 54.07 px/m,
  CX 195.59, CY 538.0; both 2.42 m walls).
  Single-room interiors show only their own room plus the residents whose schedule puts
  them there (`scripts/world/room_npc_presence.gd`); the whole-floor Crestwood plate is the
  map/overview, not the playable entry. Rooms not directly on the corridor are picked from
  the in-game travel map (NLT-style one room at a time); every room exit returns to the
  corridor hub.
  The whole diorama floats on charcoal `#1a1816` → soft vignette (the plate border and the
  in-engine `CutawayVoid` surround are both `#1a1816`, so no plate rectangle is ever visible).
- **Camera:** orthographic **az 45° / el 35.264°** (true isometric), plate design space
  **720 × 600** delivered at **1440 × 1200** (`*_day.png`, `*_night.png`) plus a north-up
  `*_overhead.png` plan (1080 × 900) from the same model.
- **Mapping (floor metres → plate px):**
  `px = CX + PX_M·(x−y)/√2`, `py = CY − PX_M·(x+y)/√6 − PX_M·2z/√6` with
  `PX_M = 104.459`, `CX = 330.455`, `CY = 582.0`; logical gameplay coords = plate / 3.75
  (192 × 160 rect, `ArchivalBackdrop` cover-fits the plate 1:1). Floor diamond corners:
  near (88.1, 155.2), right (182.7, 100.6), far (103.9, 55.1), left (9.3, 109.7).
- **Scene wiring:** `Walls` = four rotated `RectangleShape2D` colliders along the floor-diamond
  edges (back walls + cut front edges) so the body cannot walk onto walls/charcoal; furniture
  colliders are `ConvexPolygonShape2D` footprints projected from the same metres; `ExitDoor`
  sits at the drawn door threshold; `PlayerSpawn` and search points come from the layout JSON.
  `ArchivalBackdrop.ROOM_PLATES[key]` carries `"cutaway": true`; `PropVisuals` adds no sprite
  props on cutaway rooms (furniture is baked into the plate).
- **Files:** builder `tools/blender/room_factory.py <room> [draft|final]` → raw RGBA renders +
  `docs/room_layouts/<room>.json`; compositor `tools/finish_room_plate.py <room> [draft|final]`;
  scene applier `tools/apply_room_layout.py <room>`. Provenance: `docs/room-assets-provenance.json`.

## 2. Scale contract (metres → world pixels)

- Floor grid unit 1 m. Character height 1.72 m → **96 px apparent** in-game (`CHARACTER_APPARENT_PX`).
- Door opening **0.95 × 2.05 m**; double entrance **1.9 × 2.2 m**; wall height 2.6 m; interior
  partitions in overview renders are cut to **1.05 m** (dollhouse cutaway) with door frames.
- Corridor width 2.5 m. Bedroom bay ~4.2 × 7.5 m (Crestwood Hall). Kitchen ~6 × 7 m. Common room ~9–13 × 7 m.
- Props: 320×320 RGBA sprite, content bottom anchored at **y = 0.87 × 320**, width ≤ 0.94×320.
- Typical prop world scales (metres): bed 2.0 × 0.95, desk 1.6 × 0.78, bookshelf 1.2 × 0.34, door 0.95 × 2.05.

## 3. Lighting contract

- **Key:** warm sun/area from upper-left of screen (`#fff2d2`), energy ~2.2–2.6 (Blender sun).
- **Fill:** cool sun from right (`#b8d4ff` at ~0.5–0.7), ambient world `(0.70, 0.77, 0.86)` strength 0.45–0.55.
- **Practical lights:** warm lamps/chandeliers/sconces/window glow; emissive materials for shades, screens, LEDs.
- **Night:** world strength ~0.18–0.25, blue tint (0.45, 0.52, 0.75); windows dark blue with moon glow;
  practical lights stronger; room lamps stay warm.
- **Background:** cutaway dioramas float on dark charcoal `#1e1c19` → soft vignette. No kitchen plate, no
  photo backgrounds.
- Shading: soft bevels (1–2 segments), Principled BSDF roughness 0.78, metallic only on brass/steel.

## 4. Color Bible

### 4.1 Shared environment palette (sRGB, sampled from the archival plate)
| Role | Hex | Use |
|---|---|---|
| Wood | `#b5896a` | table tops, doors, frames |
| Wood light | `#c9a37a` | caps, shelves, trims |
| Wood dark | `#7e5a3e` | furniture bodies, baseboards |
| Wood deep | `#584032` | back panels, inlays, dark furniture |
| Leg/deep | `#2f2a24` | legs, ironwork, outlines |
| Teal | `#4e7470` | wainscot, upholstery, accents |
| Teal light | `#6f948c` | highlights |
| Teal dark | `#30585e` | cabinet sides |
| Cream | `#ded4bc` | walls, sheets, blinds |
| Paper | `#eae2ce` | notes, pages |
| Cork | `#8a6244` | boards |
| Red / Crimson | `#a6584c` / `#8f3b3f` | accents, theatre, danger |
| Navy / Blue | `#3b5266` / `#688488` | tech, water, cool accents |
| Slate | `#66727a` / dark `#3e4a52` / light `#8c989e` | metal, tech, lamps |
| Amber / Brass | `#c68e4e` / `#c4a460` | throw blankets, handles, light fixtures |
| Olive | `#6f7a4d` | Daniel, courtyard |
| Charcoal | `#4f5357` | Morgan, cast iron |
| Green / Leaf | `#5e8a5c` / `#5c8a5a` | plants, courtyard |
| Night ambient | `#2b3340` | night vignette |
| Charcoal void | `#1e1c19` | diorama background |

### 4.2 Room color identities (floor / wall / wainscot / accent / rug)
| Location | Floor | Wall | Wainscot | Accent | Rug |
|---|---|---|---|---|---|
| Alex's Room | honey planks `#b58a63` | cream `#d9cdb6` | teal `#4e7470` | amber `#c68e4e` | red/amber |
| Jordan's Room | dark wood `#8f6a4c` | warm `#d6c6ae` | crimson `#7a3b3c` | crimson curtains | teal |
| Sam's Room | cool grey planks `#858a8a` | `#d3d6d2` | navy `#3b5266` | light blue | navy |
| Riley's Room | pale tile `#cfd2cb` | `#e2e5df` | mint `#7fa6a0` | pale blue `#a9c0c8` | pale blue |
| Morgan's Room | mid wood `#a07c5a` | `#d3c4aa` | charcoal `#55574f` | mustard `#b8924a` | charcoal/mustard |
| Casey's Room | warm planks `#b78c5c` | `#dcd0b6` | deep teal `#5d8680` | ochre `#b07a3e` | teal/ochre |
| Daniel's Room | dark planks `#70573f` | `#94856c` | `#4a3a34` | oxblood curtains | olive |
| Lobby / Corridor | checkered marble or runner on wood | cream | dark wood `#584032` | amber sconces / red runner | runner |
| Kitchen | checker cream/sage tile | cream | teal | copper/amber | small mat |
| Common Room | warm planks + area rug | cream | sage `#808e85` | teal sofas | large patterned |
| Bathroom | pale blue-white tile | white-tile | teal | chrome | bath mat |
| Library | dark wood + green carpet | `#b7a98f` | `#6b4a33` | brass lamps | green/teal |
| Bar (Rusty Anchor) | dark planks | `#8a6f5c` | `#4a2f2a` | crimson/amber | worn red |
| Hospital | pale clinical tile `#cfd6d4` | `#e2e8e5` | `#7fa9a4` | pale blue | none |
| Server Room | dark tile `#4e565c` | slate `#5c666e` | `#2e3a44` | cyan/teal LEDs | dark mat |
| Police Station | grey tile `#9aa0a4` | `#c9c4b8` | navy `#3f5368` | brass | navy |
| University | wood `#9c7b5b` | `#d8ccb4` | `#7a6446` | amber | amber/red |
| Your Room | wood `#a37e5c` | `#d2c4ab` | charcoal `#5a4a3a` | teal | teal/amber |
| Campus/Courtyard | grass `#5e8a5c` + stone paths | — | — | autumn trees, fountain stone | — |

### 4.3 Character accents
Detective `#3e4a52`/amber; Alex teal `#4e7470`; Jordan crimson `#8f3b3f`; Sam navy `#3b5266`;
Riley pale blue `#a9c0c8`; Morgan charcoal + mustard; Casey teal + ochre; Daniel olive `#6f7a4d`.

## 5. Presentation contract

- **Dioramas:** rooms = cutaway with two back walls + floor, floating on charcoal; buildings/campus = aerial
  dioramas with tiny characters (6–8 % frame height).
- **Doors:** visible, drawn in the render; `DoorTrigger` sits at the drawn threshold; the destination view
  shows the matching door. No invisible circles, no chevron floor mats.
- **UI:** amber `#f2d27a` + cream `#e6dcc4` on charcoal `#12100e`; gold hairline borders; serif/display font
  (bundled face) for headings; flat code-native controls. Map screens = floor-plan dashboard
  (orange/current rooms, red/other, yellow door markers, roster + clues side panels).
- **Interaction:** interactables are separate bright sprite objects; clue reveal = centred item render
  + "You found something!" + name; search titles never spoil counts.

## 6. Naming & paths

- Room plates: `godot/assets/2d/rooms/<location>_day.png`, `..._night.png`, `..._overhead.png`, `..._plan.png`.
- Building dioramas: `godot/assets/2d/world/<building>_day.png`, `..._night.png`.
- Props: `godot/assets/2d/dorm_props/<family>_<variant>.png` (or `assets/2d/props/<family>_<variant>.png` for
  new families) — 320×320, anchor 0.87.
- Characters: `godot/assets/characters_rendered/<id>_<dir>.png` sheet + `portraits/<id>_<expr>.png`.
- Blender builders: `tools/blender/prop_factory.py`, `room_factory.py`, `crestwood_hall_factory.py`, ...
- Provenance: `docs/prop-assets-provenance.json` (extend per family).

## 7. Budget-adjusted tool stack (vs CanItCode)

| CanItCode layer | Paid tool | Our local substitute |
|---|---|---|
| Concept/planning | Claude Fable/Opus | this session + docs/production-jobs.md |
| 3D models | Tripo + GPT + Blender | **procedural Blender scripts** (prop/room/building factories) + references |
| Shapes/detail source | Paid asset stores | free reference boards (Wikimedia, curated guides) + procedural builders |
| Textures/2D art | Nano Banana / GPT image | **Pillow/SVG icon & UI work, Blender renders** (live image-gen credits currently empty) |
| Motion reference | Seedance / Kimodo | Godot `AnimationPlayer`/Tweens + procedural camera/shake; short cycles keyed by code |
| Engine automation | Claude scripts for Niagara | GDScript tooling + headless Godot commands + Blender CLI (`blender -b --python`) |
| Render/engine | Unreal 5.8 | Blender 5.3.1 headless Cycles/EEVEE draft→final; Godot 4.7.2 |

## 8. Definition of done for any asset job
- [ ] Reference boards reviewed (no paid generation).
- [ ] Dimensions/camera/palette from this contract used.
- [ ] Script in `tools/` reproduces the asset; output path follows §6.
- [ ] Render reviewed at 100 % and at game scale / in-engine capture.
- [ ] Automated check passes (asset exists, dimensions/alpha/anchor; or scene test).
- [ ] Provenance entry updated.
