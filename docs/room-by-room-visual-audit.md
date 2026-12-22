# Room-by-Room Visual & Interaction Audit — 2026-12-21

Deep pass over **every room, every prop, every label, every search point, every UI feature**.
Two evidence sources:

1. **Windowed visual tour** (`--fixed-fps 30`, fresh engine per capture batch): all 21
   `LocationManager.LOCATIONS` entries plus 14 staged feature screens
   (`ui_cinematic`, `ui_story_choice`, `ui_investigation_hud`, `ui_travel_map`,
   `ui_notebook`, `ui_evidence_board`, `ui_case_panel`, `ui_interrogation`, `ui_dialogue`,
   `ui_search_panel`, `ui_settings`, `ui_observer_mode`, `ui_accusation_reveal`, `ui_ending`).
2. **Runtime room census** – every scene instantiated with all autoloads and its tree dumped:
   walls/room rect, backdrop plate + fit rect, every visible `Sprite2D` (texture, world pos,
   scale, drawn size, z, inside-room), every `Label`, every search point, NPCs, detective spawn,
   navigation polygon bounds, tilemaps. Plus a second windowed probe for courtyard + night.
3. Static source inspection of `archival_backdrop.gd`, `prop_visuals.gd`,
   `tools/render_glb_sprites.py`, `travel_map_v2.gd`, `investigation_hud.tscn`,
   `hud_clock.tscn`, `evidence_board.gd`, `observer_panel.tscn`, campus/courtyard scenes.

---

## 1. Root causes — why the game "does not look right"

### 1.1 Every interior is the same kitchen/break-room plate
`ArchivalBackdrop.PLATE_SETS["room"]` is a single 1280×720 pre-render
(`assets/prototypes/archival_cutaway_room_day_inked.png` / `..._night_inked.png`) — a teal
kitchen counter, beige cabinets, fridge-like white cabinet, cork bulletin board, brown table
and white side table. All 19 interior scenes set `plate_set = "room"` and cover-fit that one
image into their walls. **Verified identical plate filename in all 19 census rows** (dorm
excluded; it uses the whole-floor `archival_dorm_backdrop_*_inked.png`).

Consequences the screenshots show:
- **Bathroom** shows a kitchen counter, table and coffee cup.
- **Alex's / Jordan's / Sam's / Riley's / Morgan's / Casey's rooms**, **Daniel's Room**,
  **Your Room**, **Police Station**, **University**, **Server Room**, **Library**,
  **St. Mercy Hospital**, **The Rusty Anchor** — all show the same kitchen.
- Night is only a darker duplicate of the same room (`..._night_inked.png`).

### 1.2 The "wireframe origami" props are broken renders, not models
`godot/assets/2d/dorm_props/*.png` (bed, bookshelf, chair, desk, evidence_board, lamp, locker,
security_camera, suitcase, trash_bin) are produced by `tools/render_glb_sprites.py` from
`assets/3d/dorm/*.glb` (10 tiny GLBs with `COLOR_0` vertex colours). The script:
- sorts faces by **mean projected Y** instead of depth → triangles overdraw in wrong order;
- draws a **white line around every triangle** (`d.line(q+[q[0]], fill=(255,255,255,38))`)
  → visible white wireframe mesh;
- fills each face with the **mean of its vertex colours** and applies no lighting/shading.

The result is the mud-brown wireframe objects in every room (see `loc_bedroom_1.png`,
`night_bedroom_after_22.png`). The GLB geometry itself is fine; only the sprite renderer is
wrong. Also note `trimesh` is not installed in the current Python, so the committed PNGs
cannot even be regenerated as-is.

### 1.3 Three clashing art styles layered together
1. Painterly 3D pre-render plate (1280×720).
2. Flat vector `location_props/*.svg` (couch, counter, server_rack, terminal, bar_booth,
   hospital_cart, courtyard_tree, noticeboard, vending, lab_easel) at world sizes 42–112 px.
3. Mud-brown wireframe GLB renders (`dorm_props/*.png`) at 35–115 px.
4. Pixel-art chibi characters (8 characters × 5 frames, 32 px source) scaled to a constant
   apparent 96 px (`main.gd CHARACTER_APPARENT_PX`).

The existing prototype mock-up (`assets/prototypes/archival_cutaway_hero_capture.png`)
shows the intended look: tall inked characters, warm amber UI, readable case-file/dialogue
panels. The shipped game only implemented the plate + UI palette, not the coherent prop art.

### 1.4 Room titles are world-space labels, so their size/position varies wildly
Each interior has a root `NameLabel` at hand-placed world coords. Because the camera fits the
room with zoom = clamp(min(1280/w, 720/h) × 0.85, 0.5, 6.0), the label's apparent size scales
with zoom:

| Room | zoom | Apparent title box | Screen pos |
|---|---|---|---|
| bathroom | 3.82 | 306×88 px | (487, 590) bottom, overlaps floor/controls strip |
| Morgan's Room | 3.82 | **463×88 px** | bottom |
| Kitchen | 3.82 | 306×88 px | bottom |
| Common Room | 2.73 | 328×63 px | bottom |
| Hallway | 2.83 | 227×65 px | (527, 439) middle of the corridor |
| Your Room / Police Station / University | 1.61 | ~139–171×37 px | (205, 83) — directly under the HUD bar |
| Library / Server Room / Bar / Hospital | 0.95 | 94–134×22 px | (115, 100) |
| Daniel's Room | 1.53 | 170×35 px | (579, 635) |

Note in screenshots some titles ("Bathroom") are rendered over the bottom controls hint.

### 1.5 Duplicate HUD layers collide
- `InvestigationHUD` (CanvasLayer, default layer 1): TopBar 0..1280 × 0..74 with
  LocationPanel (18..355 × 8..68), TimePanel (505..775 × 4..70) — both dark 92 % panels with
  low-contrast label pairs — plus `QuitCaseButton` at top-right, `EvidencePanel`
  (bottom-right), `Controls` (bottom-right strip).
- `HUDClock` (CanvasLayer **layer = 10**, `hud_clock.tscn`): full-width `Panel` 10..1270 ×
  10..82 with its own `TimeLabel` ("Day 1 - 7:00 AM") and a hidden `EventLabel`.
Because layer 10 > every modal (TravelMap is layer 2!), HUDClock's dark slab is painted on
top of the game, **on top of the LocationPanel/TimePanel labels** (making them unreadable),
and **on top of the Travel Map title / modal headers**. Every screenshot shows
"Day 1 - 7:07 AM" plus ghosted "INVESTIGATION"/"7:07 AM" underneath.

### 1.6 Search points are not where their objects are — or objects have no prop at all
`SearchData.POINTS` gives each search point a room + label, but scenes hardcode positions in
generic `SPOT_OFFSETS` arrays. Measured on the census:

| Room | Search point | World pos | Matching prop | Distance / note |
|---|---|---|---|---|
| common_room | the common room couch | (56, 40) | couch.svg at (170, 110) | **133 px**; actually sits on bookshelf (60, 50) |
| library | the research terminal | (400, 300) | terminal.svg at (420, 200) | **102 px** away |
| server_room | Sam's workstation | (400, 300) | terminal.svg at (550, 190) | **187 px** away |
| hospital | Riley's locker | (400, 300) | locker.png at (455, 145) | **164 px** away |
| bar | the corner booth | (400, 300) | bar_booth.svg at (275, 230) | **145 px** away |
| detective_room | your case notes on the desk | (200, 200) | desk.png at (250, 160) | 64 px |
| detective_room | the case file in your closet | (400, 200) | **no closet prop exists** | floating |
| bedroom_5 | Morgan's desk | (48, 104) | desk.png is at (120, 24); (48,104) is by the bookshelf | **93 px** wrong |
| bedroom_5 | Morgan's window | (140, 40) | sits on the desk/chair at (120, 24)/(136, 56) | no window prop |
| bedroom_6 | Casey's easel | (140, 40) | sits on desk/chair | no easel prop |
| bedroom_3 | Sam's nightstand | (48, 72) | by bookshelf (24, 80) | no nightstand prop |
| bedroom_1 | Alex's desk | (140, 40) | desk at (120, 24) / chair (136, 56) | close but on chair |
| bathroom | the medicine cabinet | (150, 125) | none (trash_bin 180,110 / chair 105,115) | floating on floor |
| hallway | the noticeboard | (264, 24) | noticeboard.svg at (150, 32) | **114 px**; (120,24) entrance noticeboard also 30 px from prop |
| police_station | case board / memo / evidence log | (220,200)/(580,200)/(400,420) | only lamp (390,140) + suitcase (585,445) props | 3 interactive objects with **no prop** |
| university | filing cabinet / noticeboard | (220, 300)/(300, 220) | only trees (250,180),(560,350) + suitcase (350,400) | 2 interactive objects with **no prop** |
| campus | fountain / bench | (400, 200)/(800, 200) | no fountain prop; no bench at (800,200) (bench is courtyard) | floating |
| kitchen | the kitchen counter | (56, 40) | counter.svg at (70, 50) | 17 px, acceptable |

"Missing prop" vs "object": the UI says "the case board", "Riley's locker", "the research
terminal", etc., but the plate/props at that location are unrelated kitchen furniture.

### 1.7 Outdoor world
- `campus.tscn`: `Backdrop` = `assets/buildings/campus_backdrop.png` (1400×875) at scale
  0.875, pos (700, 450), plus a `GrassLayer` (pipoya 32 px tileset) and `DoorToUniversity`,
  `DoorToPoliceStation`, `DoorToCrestwoodHall` portals, labels drawn in world at fixed offsets
  (e.g. "University" at 377,90; "Police Station" at 377,480). Screenshot `loc_campus.png`
  looks like a flat map with roads/trees/buildings; acceptable but pixelated at 0.875 scale
  and the backdrop's own dark-grey border forms a visible frame.
- **Travel bug**: `main.gd::_activate_outdoor()` returns early when `was_outdoor` is true
  (travelling campus↔courtyard) without moving the detective. Probe output:
  `AFTER_TRAVEL_CAMPUS_TO_COURTYARD logical=courtyard detective_pos=(962.0, 590.0)` — still
  on campus. The "Courtyard" screenshot is pixel-identical to campus.
- **Courtyard art**: `courtyard.tscn` has NO backdrop. Its `Floor` uses the interior
  `floor.tres` 20 px tile at 45° brown/tan — it renders as a huge bare beige grid
  (`out_courtyard_forced_spawn.png`), with 2 benches, a "bear" sprite (actually a tiny orange
  desk chair from `bear_SE.png` scale mismatch), 2 small trees, and a suitcase; a flat green
  `BridgeVisual` polygon and grey gap join it to campus. 4 sprites on a 1280×720 grid.

### 1.8 UI screens
- **Travel Map** (`travel_map_v2.tscn/gd`): node diagram, not a map. 17 nodes crammed into a
  700×400 `MapContainer` top-left corner of a full-screen panel (empty right/bottom); node
  containers are 80×60 VBox boxes, so labels wider than 80 px ("Morgan's Room", "Daniel's
  Room", "Riley's Room", "Crestwood Hall") **overlap** in the central cluster; nodes in the
  top-left cluster overlap each other (dorm/bedrooms/daniel_room within 0.15 normalized
  units). **`courtyard` is skipped by `_build_nodes` and `_build_connections`** (lines 98–99,
  120–121) and **`bar` has no connections** at all (isolated node). Node circles are 24×24
  `ColorRect`s with no border/icon. Title hidden under HUDClock layer 10. Hover tooltip exists
  but empty by default. Clicking outdoor nodes is disabled (`_on_node_clicked` returns for
  `is_outdoor`).
- **Evidence Board**: works structurally, but title/hint label uses a dark-blue colour on
  the dark HUD area ("Evidence Board — drag cards…" barely readable); bottom `Close Board`
  button (y 670..704) overlaps the persistent controls strip; horizontal scrollbar is
  visible; in the tour it showed **all 15 clues and suspect strengths** because the capture
  reset didn't include `Notebook` and `user://` notebook data persisted from an earlier run
  (`Notebook._load()` loads stale clue list independent of `Investigation.reset()`).
- **Notebook**: title "NOTEBOOK" sits at y≈80, partly under the HUD top bar; tab buttons use
  a blue default focus accent inconsistent with the amber palette; content area empty at 0
  clues (expected); panel is 400..1280 wide × 80..650 — asymmetric (left edge at x=400 because
  the panel is centered in the 1280 width? actually 570..1010? measured screenshot: x 400..1040
  (640 wide) — fine but its top cuts under the HUD).
- **Search panel**: title spoils the clue count — "Searching the noticeboard (1 clue
  available)" (`search_panel.gd:36`). Should be neutral until discovered.
- **Observer mode** (`observer_panel.tscn/gd`): overlay covers the whole screen: top HBox
  row (TimeLabel, StatusLabel, Play, Pause, Save, Load, Settings, SpeedSlider) sits inside the
  HUD top bar, so HUD text overlaps buttons ("Settin…" clipped, Time/Status/Play/Pause
  colliding with top bar); left side shows ~20 lines of EventLog overlapping the room; bottom
  half (from x=420, y=400) is a large black HSplit panel mostly empty with "Click an NPC to
  inspect."; relationship graph nodes are painted over the game view. It's a dev/spectator
  mode, not polished.
- **Dialogue panel**: the earlier wrap bug was fixed in the working tree by adding
  `size_flags_horizontal = 3` to `Body` (text now wraps into 2 lines, see `ui_dialogue.png`);
  still unstyled default font and the panel (497..690 y) sits over the map.
- **Settings**: scroll fix verified earlier; header "Difficulty" + rows read fine with
  default font; Settings panel (x 320..960) is covered at top by HUDClock bar during tour
  (fixed by HUDClock change); no locale/theme/font options; "Local AI" section shows
  "Not installed. Downloading needs ~770 MB free." and a model dropdown.
- **Accusation reveal / Ending / Interrogation / Case panel / Story choice / Cinematic**:
  readable and on-theme (amber-on-dark). Accusation reveal's evidence count "02 / 02" while
  HUD shows 04/15 (different counters, can confuse). Ending text overlays a dim dorm map.
  Interrogation panel still shows the live room behind at ~85 % dim and buttons contrast okay.
- **Top-left "Quit Case" button**: near-black text on dark background, unreadable in every
  screenshot.
- **Bottom prompt & controls**: `[E] Examine / Search ...` prompt at y≈670 and the controls
  strip at y≈684 overlap each other for clinics/rooms whose prompt is long (e.g.
  `[E] Search the research terminal` over `E INTERACT N NOTES...`).

### 1.9 Camera framing / margins
Because fit zoom = `min(vp.x/w, vp.y/h) * 0.85`, rooms whose aspect ≠ 16:9 show the scene
background as dark bars:
- bedrooms 192×160 → 734×612 on screen, **273 px pillarbox each side**;
- common_room 320×224 → 874×612, 203 px pillarbox;
- hallway 384×96 → 1088×272, **224 px letterbox top & bottom**;
- large locations 1140×580 → 1088×554, 96 px left/right, 83 px top/bottom (room top sits
  under the 74 px HUD bar, leaving only ~9 px).
CanvasModulate day/night tinting tints the plate and sprites, but the dark bars stay
untinted and look like letterboxing.

### 1.10 Character scale / presentation
- Constant apparent 96 px is applied to the 32 px frame; the actual drawn character occupies
  ~55 % of the frame, so characters render ~55 px tall in dorm (zoom 0.85), ~96 px in
  bedroom (zoom 3.82), while room plate furniture is at fixed world scale. In bedrooms the
  character (96 px) is about the same height as the 220 px bed prop on screen (props are also
  oversized on screen).
- 8 characters share the same silhouette (hair/body colour swap only): detective, Alex,
  Jordan, Sam, Riley, Morgan, Casey, Dean. Could use `archival_characters_preview` targets.

### 1.11 Model / asset inventory gaps
- `assets/3d/house_interior` ships **93 FBX** models (Bathroom_Bathtub/Toilet/Shower/Mirror,
  kitchen, living room etc.) — unused.
- `assets/3d/ultimate_characters` (52 characters with 52 animations) — unused.
- `assets/2d/kenney_furniture` (112 isometric sprites in 4 orientations) — mostly hidden by
  `ArchivalBackdrop._hide_legacy_visuals()`.
- `assets/2d/furniture_spritesheets` (12 sheets: bedBunk, bedDouble, bedSingle, bookcase…)
  — unused.
- `assets/furniture/{bathroom,bedroom,living_kitchen}` top-down tilesets — unused.
- `assets/2d/pipoya_tileset` (143 files, 32 px tiles + sample maps) — only outdoor grass used.
- No `assets/fonts/*.ttf|otf` — all UI uses the engine default sans-serif.
- No `.ogg/.wav` music tracks? (assets/audio only 29 files; check later.)

---

## 2. Room-by-room census

Legend: *zoom* = camera fit; *props* = `BlenderProps` (or bedroom `Furniture` additions);
*SP* = search points; positions are world coordinates; descriptions of drawn sizes are
world pixels; plate is `archival_cutaway_room_day_inked.png` for every row unless stated.

### dorm — Crestwood Hall
- Scene rect 1280×720, zoom 0.85, screen 1088×612 (96 px side / 54 px top-bottom bars).
- Plate: `archival_dorm_backdrop_day_inked.png` / night equivalent — whole-floor plan
  (6 bedrooms top, kitchen/common room middle-left, hallway, bathroom right, etc.). Only
  scene with a truly distinct plate.
- Labels: 6 NPC names (Alex 91,469 → screen 173,452; Jordan; Sam; Riley; Morgan; Casey) +
  "Bedrooms 1-6" (world 80,500 → box 527×26) + Kitchen / Hallway / Common Room / Bathroom.
- NPCs: all 6 spawn along the bottom edge world y≈569–580 → screen y≈538–547; labels at
  y≈444–454; sprites sit over the "Bedrooms 1-6" label and are partly hidden behind the
  bottom prompt/controls/evidence panel. Labels overlap each other when NPCs bunch in the
  hallway.
- SP: none in dorm (search points are in sub-scenes).
- Nav bounds 68,68 → 1144×584, 20 verts.
- Full-floor plan's own tiny room drawings vs HUD: fine, but NPCs on the bottom row collide
  with the controls strip/evidence panel.

### detective_room — Your Room
- Rect (110,110) 580×380, zoom 1.61, screen 934×612 (173 px pillarbox each side).
- Plate: shared kitchen. Title `Your Room` (130,128) → screen (205,83) 139×37, under HUD bar.
- Props: `Prop_desk_0` desk.png (250,160) screen (398,135) 149 px; `Prop_bookshelf_1`
  (620,145) screen (994,110) 165 px; `Prop_lamp_2` (430,110) screen (688,54) **behind/above
  the HUD bar** 82 px. All wireframe.
- SP: `closet_case_file` "the case file in your closet" (400,200) — **no closet prop**;
  `desk_case_notes` "your case notes on the desk" (200,200) — desk is at (250,160), 64 px.
- Detective spawn (400,300); nav 120,120 560×360.

### police_station — Police Station
- Rect (110,110) 580×380, zoom 1.61. Plate: shared kitchen. Title at (205,83) 171×37 under
  HUD. Props: lamp (390,140) 72 px screen, suitcase (585,445) screen (938,594) — **on the dark
  monitor rectangle of the plate at the room's lower-right**; lamp sits at screen y=102 right
  under HUD. **No props at all for the 3 search points**: case_board (220,200), detective_memo
  (580,200), evidence_log (400,420).

### university — University (Dean's office)
- Rect (110,110) 580×380, zoom 1.61. Plate: shared kitchen.
- Props: **two outdoor `courtyard_tree.svg` trees inside the room** at (250,180) screen
  (398,167) 168×131 and (560,350) screen (898,441) 133×104; suitcase at (350,400).
- NPC `dean` "Dean Whitfield" at (560,400) screen (898,521) — standing inside/next to the
  second tree (560,350); his label at world (520,290) → screen (833,344) (139×32).
- Title "University" at (205,83) under HUD. SP: noticeboard (300,220), filing cabinet
  (220,300) — **no matching props**.

### bar — The Rusty Anchor
- Rect (70,70) 1140×580, zoom 0.95, screen 1088×554 (96 px sides, 83 top/bottom).
- Plate: shared kitchen. Title (115,100) 130×22.
- Props: bar_booth.svg (275,230) screen (292,236) **floating purple booth in the middle of
  the plate's kitchen floor**; counter.svg (560,125) screen (564,136) over the plate's own
  teal counter; wireframe chair (585,220), wireframe lamp (690,150).
- SP: `bar_booth` (400,300) screen (411,303) — 145 px from the booth prop, and the detective
  spawns on it.
- Note: "corner booth" prompt and tour screenshot shows the booth detached from any wall.

### hospital — St. Mercy Hospital
- Rect (70,70) 1140×580, zoom 0.95. Plate: shared kitchen. Title "St. Mercy Hospital"
  (115,100) 134×22.
- Props: hospital_cart.svg (220,160) screen (239,169); wireframe locker (455,145) screen
  (463,155) 86 px; hospital_cart.svg (650,365) screen (650,365); wireframe lamp (530,105)
  screen (535,117) under HUD. All sit on the plate's kitchen counter/floor.
- SP: `hospital_lockers` "Riley's locker" (400,300) screen (411,303) — 164 px from the
  locker prop. No hospital bed/curtain/IV props.

### library — University Library
- Rect (70,70) 1140×580, zoom 0.95. Plate: shared kitchen. Title "University Library"
  (115,100) 132×22.
- Props: wireframe bookshelf (150,140) screen (172,150) 110 px; wireframe bookshelf
  (690,140) screen (688,150); terminal.svg (420,200) screen (430,207) 86×67; wireframe desk
  (560,430) screen (564,427) 76 px; wireframe chair (595,480) 52 px. None of the bookshelves
  are on walls; they sit on open floor.
- SP: `library_research` "the research terminal" (400,300) — 102 px from the terminal prop
  and at the detective spawn.

### server_room — Server Room
- Rect (70,70) 1140×580, zoom 0.95. Plate: shared kitchen. Title (115,100) 94×22.
- Props: server_rack.svg ×2 at (190,155)/(360,155) screen (211,164)/(373,164) 96×75;
  terminal.svg (550,190) screen (554,198); wireframe security_camera (690,75) screen
  (688,88) 40 px under the HUD bar. Racks stand on the plate's kitchen cabinets.
- SP: `server_workstation` "Sam's workstation" (400,300) — 187 px from the terminal prop.

### hallway — Hallway
- Rect (0,0) 384×96, zoom 2.83, screen 1088×272 (**224 px letterbox top and bottom**);
  the 1280×720 plate is cover-fitted to 384×216 world → a 2.25× taller slice is cropped:
  only a horizontal band of the kitchen floor/cabinets is visible.
- Title "Hallway" (152,76) → screen (527,439) **227×65 px**, mid-screen over the corridor.
- Props: noticeboard.svg (150,32) screen (521,315) 280×218; vending.svg (310,48) screen
  (974,360) 245×190; wireframe locker (60,45) 199 px; wireframe locker (250,45) 199 px;
  wireframe lamp (200,25); wireframe security_camera (200,12) 118 px. Props are ~200 px tall
  on a 272 px tall room slice; they overhang the corridor and floor.
- SP: `dorm_entrance` "the entrance noticeboard" (120,24); `hallway_stairs` "the staircase"
  (200,80) — no stairs prop; `hallway_vending` "the vending machine" (328,32) — 22 px from
  the vending prop; `hall_board` "the noticeboard" (264,24) — 114 px from noticeboard prop
  (and 120 px from entrance point, both labelled noticeboard).

### kitchen — Kitchen
- Rect 224×160, zoom 3.82, screen 857×612 (212 px pillarbox each side).
- Plate: shared kitchen (this is the one room where the plate is on-theme).
- Title "Kitchen" screen (487,590) 306×88 px. Props: counter.svg (70,50) screen 413×321
  huge flat cutout over the plate's own counter; wireframe locker (160,45) 282 px;
  wireframe trash_bin (190,118) 208 px; wireframe chair (110,100) 196 px; wireframe lamp
  (185,30) 171 px.
- SP `kitchen_counter` (56,40) — 17 px from prop, good.

### common_room — Common Room
- Rect 320×224, zoom 2.73, screen 874×612 (203 px pillarbox). Plate shared kitchen.
- Title at screen (531,611) 328×63 px. Props: wireframe bookshelf (60,50) 219 px; couch.svg
  (170,110) 246×191; wireframe desk (250,60) 201 px; wireframe chair (268,105) 149 px;
  wireframe lamp (295,35) 140 px; wireframe suitcase (160,180) 131 px.
- SP `common_room_couch` (56,40) — **133 px from couch**, sits on the bookshelf.

### bathroom — Bathroom
- Rect 224×160, zoom 3.82. Plate shared kitchen (bathroom uses kitchen art).
- Title screen (487,590) 306×88. Props: wireframe locker (80,65) 220 px; wireframe
  trash_bin (180,110) 184 px; wireframe lamp (150,30) 159 px; wireframe chair (105,115)
  171 px. **No toilet, sink, shower, mirror or cabinet prop.**
- SP `bathroom_cabinet` "the medicine cabinet" (150,125) screen (785,532) — nothing there.

### bedroom_1 … bedroom_6 — suspect bedrooms (identical layout for all six)
- Rect 192×160, zoom 3.82, screen 734×612 (**273 px pillarbox each side**). Plate shared
  kitchen (cropped; the counter/bulletin board are visible behind the bed at 3.82× zoom).
- Title screen (487,590) 360–463×88 px.
- Props (identical in every room, wireframe PNGs): bed (24,24) 58 px world → 220 px screen;
  desk (120,24) 54 → 207 px; chair (136,56) 38 → 146; bookshelf (24,80) 51 → 195; locker
  (120,100) 51 → 195; lamp (154,72) 35 → 135; suitcase (74,116) 38 → 146. **Six rooms, same
  7 props, same spots** — no identity differentiation (no Alex's books, Sam's electronics,
  Casey's easel, Riley's lab coat etc.).
- SP per room (from static scene nodes): 
  - bedroom_1 (Alex): `bedroom_1_desk` (140,40) → on/near desk/chair.
  - bedroom_2 (Jordan): `bedroom_2_mirror` (140,40) on desk/chair; `jordan_costume_trunk`
    (48,72) near bookshelf; `jordan_dresser` (120,100) **on the locker prop**.
  - bedroom_3 (Sam): `bedroom_3_desk` (140,40); `sam_nightstand` (48,72) by bookshelf, no
    nightstand prop.
  - bedroom_4 (Riley): `riley_closet` (140,104); `bedroom_4_bed` (48,40).
  - bedroom_5 (Morgan): `bedroom_5_window` (140,40) on desk/chair, no window; `morgan_desk`
    (48,104) by bookshelf — desk is at (120,24).
  - bedroom_6 (Casey): `bedroom_6_easel` (140,40) on desk/chair, no easel; `casey_shelf`
    (40,104) near bookshelf.
- Detective spawn (91.5, 75.5) center. Nav 20-vert region.

### daniel_room — Daniel's Room
- Rect 496×400, zoom 1.53, screen 759×612 (261 px pillarbox each side). Plate shared
  kitchen, cropped horizontally.
- Title "Daniel's Room" screen (579,635) 170×35.
- Props (wireframe, larger scales): bed (92,95) 96 px world → 146 px screen; desk (350,95)
  90 → 137; chair (375,150) 61 → 94; bookshelf (95,250) 86 → 131; locker (350,255) 80 → 122;
  evidence_board (255,74) 70 → 107 (floating on wall/board); lamp (435,185) 54 → 82;
  suitcase (250,300) 54 → 82.
- SP: `daniel_desk` (360,110) near desk; `daniel_ledger` (120,125) near bed; `daniel_nightstand`
  (60,185) — no nightstand prop.

### campus / courtyard (outdoor world)
- World 2600×900, `Campus` 0..1400 × 0..900, `Courtyard` child at x=1400 (1280×720 tiles).
- Main camera in outdoor mode: zoom 1.0, limits 0..2600 × 0..900, detective camera smoothing
  8.0. Character apparent 96 px.
- **Campus** (`campus.tscn`): Backdrop `campus_backdrop.png` at (700,450) scale 0.875 →
  drawn 1225×766; image itself has dark grey margins. Labels: University (377,90),
  Police Station (377,480), Crestwood Hall (902,480); doors at (437,200), (437,590),
  (962,590); search points `campus_fountain` (400,200) and `campus_bench` (800,200) — no
  fountain prop, nearest bench is in courtyard.
- **Courtyard** (`courtyard.tscn`): no backdrop; tan interior tile floor grid; props
  courtyard_tree ×2 at global (2050,150)/(2140,430), suitcase (1750,500), Kenney bench
  (1800,360) 46×67, benchCushion (2100,250), bear (2350,450) 38×39; search `courtyard_bench`
  (1800,300). Ground bridge: flat green `Polygon2D` 1280..1520 × 260..640 + wide grey gap.
- **Travel campus→courtyard does nothing to position** (see §1.7). `OUTDOOR_ENTRY_POSITIONS`
  has entries for dorm/university/police_station → campus; `AREA_SPAWNS` = campus (700,750),
  courtyard (1800,360). Travel from interior → courtyard would move there (via AREA_SPAWNS),
  but arriving from campus does not.
- `outdoor_world.set_active()` hides/shows whole world; `NavigationBridge` nav region
  1280..1520 × 260..640 overlaps both areas.

---

## 3. What is actually good / keep
- Archival Cutaway palette and `detective_theme.tres` (amber-on-charcoal) reads well on the
  screens that are laid out properly: accusation reveal, ending, story choice, cinematic,
  interrogation, case panel.
- `archival_dorm_backdrop_*_inked.png` whole-floor plan is legible and has 6 bedroom bays.
- `campus_backdrop.png` and the door/label coordinates align with it.
- The camera-fit + constant-apparent-character-scale system works (movement/nav/tests green).
- Dialogue panel wraps correctly after the `size_flags_horizontal = 3` fix.
- Settings scroll panel works (verified in v0.3.1).

## 4. Recommended fix order (with impact)
1. **Prop sprites**: replace `render_glb_sprites.py` with a proper z-buffered, lit renderer
   and regenerate `dorm_props/*.png`; also stop placing courtyard trees indoors.
2. **Outdoor travel**: move detective on campus↔courtyard; give the courtyard real art
   (own backdrop/grass or reuse campus backdrop area) and align decoration scale.
3. **HUD dedupe**: demote HUDClock to an event-notification toast below the top bar
   (remove the layer-10 full-width slab + duplicate clock); ensure top bar text contrast;
   fix Quit Case button contrast; move bottom prompt above the controls strip.
4. **Travel map**: real layout without label collisions, include courtyard + bar links,
   fill the panel, draw circle nodes with border, title visible.
5. **Room titles**: hide world-space `NameLabel` (HUD already shows the location), or
   counter-scale them to a constant 22–24 px at a safe position.
6. **Search point alignment**: move search points onto their matching props; add missing
   props for interactive objects (case board, evidence log, filing cabinet, noticeboard,
   closet, window, easel, nightstand, medicine cabinet, fountain, bench) or rename points to
   match what is actually drawn.
7. **Per-room identity**: at minimum different prop sets per bedroom/suspect and remove
   outdoor trees from university; ideally purpose-made plates (bathroom = toilet/sink/tub;
   server room = racks/lights; bar = booth/counter; hospital = beds; library = shelves).
   Existing unused assets that can help: `assets/3d/house_interior/*.fbx` (bathroom/kitchen
   props), `assets/2d/kenney_furniture/*` (112 isometric sprites), `furniture_spritesheets`,
   `assets/furniture/*` tile sheets.
8. **UI polish**: neutral search-panel title (no clue-count spoiler), evidence-board title
   colour, observer panel layout, default-font replacement (Font Pack / EB Garamond per
   `assets/fonts/README.md`), transition shader on travel, Whumpkit Lite shake/hit-stop.
9. **Courtyard/travel**: fix `_activate_outdoor` early return and add a regression test.
