# NPC models & interaction design — comparison with NLT Media

**Date:** 2026-12-23
**Scope:** how our characters/models compare with NLT Media's games (Lust Epidemic,
Treasure of Nadia, The Genesis Order, Symphony of the Serpent) and how they interact with
the map, rooms, props and items. NLT observations come from
`docs/nlt-media-reference-research.md` (sections 1–2, 8, title-by-title notes); our side
is measured from the current repo code/assets. No NLT assets are used.

## 1. Side-by-side

| Aspect | NLT Media | Project Chimera today | Verdict |
|---|---|---|---|
| **Cast source** | 3D characters (Daz Genesis 2 -> 8/9, sculpted morphs, layered outfits, custom skin shaders), kitbashed scenes rendered in Daz/Iray (~90–200 s/frame) | Hand-authored procedural 32x32 RGBA pixel sprites embedded as `Image` resources in `godot/resources/sprite_frames/{alex,jordan,sam,riley,morgan,casey,dean,detective}.tres`; 4 directions x 3 walk frames + idle | **Major gap** — ours are low-res 2D sprites, not rendered 3D cast |
| **Exploration sprite look** | Character models rendered from the **same elevated scene camera** with walk cycles, downscaled into sprite sheets that **share the background's lighting/shading** (explicitly *not* pixel art); in large night-city shots they become tiny figures | Pixel-art sprites scaled up 2.4x in Crestwood Hall (apparent ~64 px) or fit to 96 px apparent in rooms. Line art/solid fills, no scene lighting, visibly softer than the 1440x1200 rendered room plates | **Major gap** — style mismatch next to the new 3D cutaway rooms |
| **Scale in room** | Full-height character sprites sized to the rendered room (~1/3 to 1/2 room height), grounded at feet, occluded by foreground parallax layers | Detective fixed at 96 px apparent at the fitted room zoom (matches 2.0 m door at ~60%, 2.1 m bed at ~59%). Per-room NPCs are set to the same 96 px apparent and hidden labels | Scale is now reasonable in room cutaways; silhouettes still read as chunky pixel dolls |
| **Idle / animation** | Walk-cycle frames, idle states; dialogue is often a large full-body render | NPCs in the whole-floor hub play 4-dir `walk_*` + `idle_*` (3-frame loops). Per-room presence NPCs stand on `idle_down` only; the detective has walk cycles | Hub matches baseline; room NPCs need idle variety and facing/turn-to-player |
| **Dialogue / portraits** | Full-body high-resolution renders composited over the room or cinematic, lit to match, name tag + Hide/Skip; portraits/busts with expression swaps in dossiers/roster | `dialogue_panel.gd` shows an SVG portrait (`assets/ui/portraits/<id>.svg`) + name/role/opening line, then opens the interrogation panel. No rendered expressions, no full-body stage over the live room | **Gap** — planned in J20/J21 (character_factory renders, dossiers) |
| **Item icons / clue reveals** | 3D item icons rendered from the same assets; clue toast over the dimmed scene; artifact showcases | Search points use SVG/vector icons and text panels; clue discovery toast is styled UI; cutaways bake furniture/search items into the plate | Partial — functional, not rendered-object consistent |
| **Map** | Building floor-plan screen + region map: rooms colour-coded, door/transition icons, roster and inventory on one screen; click to travel | `travel_map_v2` node diagram of locations ("dorm" node covers the building; `lobby` aliases to it), click any node to `LocationManager.travel()` (0–2 h travel time), small NPC colour dots | Functional; J19 dashboard will replace it |
| **Room-to-room movement** | Real drawn doors; exiting loads the next framed room; same 3D model guarantees continuity (windows/rugs line up) | J06 pivot: entering Crestwood Hall from campus loads the single-room **Lobby** cutaway (front double glass doors -> campus; ROOMS door -> corridor); bedrooms exit back to Lobby; corridor <-> common/kitchen; other rooms via map click. Whole-floor `crestwood_hall.tscn` stays as overview/simulation, no longer the entry | **Now NLT-style one room at a time** (room graph still being expanded) |
| **NPC placement / schedules** | Characters stand as authored actors in the current room; story/time-gated; they don't all exist in every view | New `room_npc_presence.gd`: for the room you are in, spawns only residents whose schedule currently targets that room (lobby/corridor uses the "hallway" routine block), idle at room spots, remove them when the schedule moves on. Whole-floor hub still simulates all 6 via navmesh + BehaviorTree | **Baseline implemented** this turn (Lobby + all `bedroom.gd` rooms, incl. owner-home in bedrooms) |
| **NPC vs map collision/path** | 2D tile blockers / invisible collision in the pre-rendered room; sprites never cross drawn walls | Whole-floor hub: baked door-aware navmesh (4099791) routes NPCs through corridor/doors. Single-room scenes: no cross-room pathing at all; presence NPCs are stationary inside the room | Wall-crossing defect fixed in both modes |
| **NPC AI & world items** | Schedules + story triggers; characters react to player progress, give quests/items, shops use rendered item cards | Whole-floor `DormNpc` BehaviorTree: schedule -> navmesh move -> idle -> AI branch (`AIClient` local/server/rule-based) that can `move`, `speak`, `interact` with `WorldObjects` catalogue (reserved so two NPCs can't use one object). Per-room presence NPCs currently idle + talk only (no AI actions in room scenes) | Ahead on autonomous AI simulation, behind on visible authoring/animation |
| **Item interaction** | Separate transparent interactive sprites over the plate (can sparkle, disappear, open); same object art as the 3D scene | Search points (`SearchData` actions, labels, risk/flavor) are invisible Area2Ds; `bedroom.gd` derives them; new Lobby noticeboard reuses `dorm_entrance`. Risky-search witness/owner checks already read `_location.npcs`, so room presence NPCs now feed the witness/owner logic in rooms. Baked cutaway props cannot yet highlight/change state | **Gap** — add highlight/state prop sprites from layout JSON (J17/J29) |
| **Sneak / witness systems** | Story-scripted; no generic catch meter documented in our references | Bedrooms keep `CatchModel` sneaking driven by schedule owner presence (now with the owner visible in the room). Suspicion moments and eavesdrop conversations still run only inside whole-floor `crestwood_hall.gd` — they do not fire in single-room scenes yet | Known post-pivot gap |

## 2. How NLT characters touch the map, assets and items (from research)

- **Map = floor plan**, rooms colour-coded with door/transition markers, plus roster and
  inventory; the map is also how players jump between rooms (The Genesis Order).
- **Scenes are single 3D sets**: large buildings are modelled once and each screen is a
  camera inside that model, so doors, windows and rugs stay continuous. Exiting a room
  goes through a drawn door to the next framed view.
- **Characters are stage actors**: exploration sprites (rendered cast) walk inside the
  framed room; dialogue overlays a full-body render directly on the live scene; story
  beats/gates move or replace actors.
- **Items are scene actors too**: interactive objects are separate transparent sprites
  above the background plate so they can sparkle, be picked up, open, or be swapped
  (renovation states use the same camera coordinates).
- **NPC interaction is conversation-first**: talking opens dialogue/renders; shops,
  dossiers and quests hang off characters rather than generic use-prompts.

## 3. How our NPCs interact with the map/assets/items right now

- **Entry / map**: campus Crestwood Hall door -> `lobby` location (single-room cutaway);
  `travel_map_v2` still lists `dorm` as the building node and treats `lobby` as that node.
- **Doors**: Lobby ExitDoor -> `campus`; DoorToCorridor -> `hallway`. The corridor
  cutaway is deliberately roomy instead of a packed row: five doors (ExitDoor -> `lobby`,
  DoorToCommon -> `common_room`, DoorToKitchen -> `kitchen`, DoorToBathroom -> `bathroom`,
  DoorToBedroom1 (Alex) on the end wall -> `bedroom_1`) spaced ~2.1–3.3 m apart with the
  vending machine, noticeboard + radiator, framed pictures and bench between them, plus a
  sixth doorway at the front-right staircase: DoorToLanding -> `landing` ("the upper
  landing"). The J06c **Upper Landing** (12.8 × 4.2 m) carries six back-wall doors spaced
  2.0 m apart (JORDAN, SAM, RILEY, MORGAN, CASEY, DANIEL) with gallery pictures between,
  a right-wall STAIRS ExitDoor -> `hallway`, a window + window seat and the
  `hallway_stairs` staircase search point. So the whole dorm is walkable: Campus <->
  Lobby <-> Corridor <-> Common/Kitchen/Bath/Alex and Corridor <-> Upper Landing <->
  Jordan/Sam/Riley/Morgan/Casey/Daniel, one room at a time (the travel map remains an
  optional shortcut). Every room exit matches the walkable graph (bedroom_2..6 and
  daniel_room exit to `landing`; bedroom_1 and bathroom exit to `hallway`; lobby and
  corridor link both ways). Bookings in `docs/room_layouts/<room>.json`; door triggers
  sit near the walkable threshold so every door prompt wins in front of its own door.
- **Per-room presence** (`scripts/world/room_npc_presence.gd`): reads
  `NpcProfileFactory` schedules each hour; spawns matching NPCs at spots in the room,
  hides labels, matches sprite apparent height to the room camera, adds an
  `NpcInteractable` (F Talk to X) and removes them on schedule change. Attached by
  `lobby.gd` (room key "hallway") and `bedroom.gd` (own `room_id`, covers bedrooms,
  kitchen, common room, bathroom and the hallway cutaway).
- **Talk flow**: `Interactor` picks the nearest `NpcInteractable` (F) -> `dialogue_panel`
  (SVG portrait) -> interrogation panel; free-text AI is available there.
- **Search / clues**: Lobby has the searchable `dorm_entrance` noticeboard; bedroom
  search points untouched; risky-search consequences read the room's `npcs` array so the
  owner/witness logic works with presence NPCs.
- **Whole-floor scene** (`dorm`): still used for the simulation tests, suspicion /
  eavesdrop watchers and the door-aware navmesh regression tests.

## 4. Priority fixes (proposed jobs)

**Landed since this comparison:** J19 floor-plan travel-map dashboard
(`travel_map_v2` now renders the 1400×800 Crestwood Hall survey plate from
`tools/make_floor_plan.py`, with interactive room hotspots, here/visited/
undiscovered states, resident dots from the active location and an off-plan
sidebar for campus/town/future ids; `test_travel_map_v2` 188 checks), the J06b
Corridor + J06c Upper Landing walkable room graph (all rooms reachable via
doors one room at a time), per-room suspicion/eavesdrop watchers, and the J21
character factory: `tools/blender/character_factory.py` renders all 8 cast
members (detective + Alex/Jordan/Sam/Riley/Morgan/Casey/dean) as 96×96
true-iso 3D sprites (idle/walk/talk, 4 cardinals banked; 8-direction source
available), packed by `tools/character_frames_to_godot.py` into
`godot/resources/sprite_frames/*.tres` and now used in-game by the detective
and all NPCs (scale/feet anchor updated in `main.gd`, `detective.tscn`,
`npc.tscn`, `room_npc_presence.gd`). **J20 dialogue stage landed:**
`tools/blender/dialogue_stage_factory.py` renders 512×768 full-body stage PNGs
(neutral + talking) and 384×384 busts for all 8 cast into
`godot/assets/2d/portraits/`; `dialogue_panel` is now an NLT-style stage
(dimmed live room, full-body render on the left, name/role header, typewriter
line, Continue), `SuspectPortraitFactory`, `PortraitGenerator` and
`accusation_reveal` prefer the rendered busts (SVG fallback kept). Searchable
hotspots in baked cutaway rooms show a pulsing `SearchGlint` sparkle
(`scripts/world/search_glint.gd`). **J09 Sam's Room landed:** `bedroom_3` is now
a full 3D cutaway plate (cool grey planks/navy wainscot, blue-curtained window,
3-monitor code/CCTV desk with glowing tower, navy tufted bed, tech bookshelf,
hoodie chair, mini-fridge, pixel rug; door → landing, night LED/lamp glow) with
layout `docs/room_layouts/bedroom_3.json`, cutaway scene + colliders, and
`test_room_cutaway` coverage; remaining bedrooms 4–6 / Daniel and the shared
bath/kitchen/common room are still legacy scenes (J10–J16). Talk frames/pose
remain banked for in-world gesture hookup.

1. **J21 character_factory (P0)** — procedural Blender cast: 8 characters (detective +
   6 residents + dean) in the palette accent outfits, true-iso camera, 8 directions,
   idle + walk cycle + talk pose, rendered at 4x and downscaled (not pixel art), same rim
   light as rooms; 160 px source frames shown at 96 px apparent. Drop-in replacement for
   `sprite_frames/*.tres` + `main._scale_detective_to_view` and presence styling.
2. **J20 dialogue stage (P0)** — full-body rendered renders per suspect/expression over
   the live room (dimmed) with name tag + Hide/Skip; replace SVG portraits in
   `dialogue_panel` and dossiers. Use the same character models for item/clue icons.
3. **Room-state props (P1)** — emit interactive prop sprites/markers from
   `docs/room_layouts/<room>.json` (searchable item positions, glints, open/close
   variants) so cutaway plates stop being static for search points.
4. **Per-room systems migration (P1)** — move suspicion moments / eavesdrop
   conversations (and their clue reveals) into single-room scenes (or a shared watcher
   driven by room presence) so those clues remain reachable now that normal play no
   longer loads the whole-floor hub; give presence NPCs a small in-room idle/wander and
   face-the-player turn.
5. **Map dashboard (J19, P1)** — replace node map with the Crestwood Hall floor plan
   (`crestwood_hall_plan.png`), Lobby/room markers, door links and per-room NPC dots
   driven by the same schedule lookup as presence.
6. **Corridor/room graph (P2)** — J06b Corridor + J06c Upper Landing now connect every
   room by walking (Lobby <-> Corridor <-> Common/Kitchen/Bath/Alex and Corridor <->
   Landing <-> Jordan/Sam/Riley/Morgan/Casey/Daniel), one room at a time; the travel map
   is an optional shortcut. Next open-world step: replace the placeholder node map with
   the floor-plan dashboard (J19) and expand outdoor/campus walkability while keeping
   the whole-floor plate as overview/simulation only.
