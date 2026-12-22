# NLT Media — Design & Production Research (reference study)

**Date:** 2026-12-22
**Purpose:** Study NLT Media's 3D-to-2D design architecture across *Lust Epidemic*,
*Treasure of Nadia*, *The Genesis Order* and *Symphony of the Serpent* and translate it into
concrete direction for Project Chimera. **No game files were changed for this study.**

> **Content note.** NLT's titles are adult (18+) games. The official Steam store screenshot
> sets include explicit scenes. This study only uses the **environment, camera, map, UI and
> presentation** evidence from those screenshots; nothing explicit is described, and no NLT
> image is copied into this repository (copyright + NSFW). Reference images live in a local
> temp folder only.

---

## 1. Sources used

### Primary / developer statements
- **NLT Media on Steam forums (19 Jan 2020)** — developer reply "Both Lust Epidemic and my
  current game Treasure of Nadia use a heavily modified RPGMV engine… The 3d character models
  are based off G2 in Lust Epidemic, and G8 in Treasure of Nadia… custom shaders. Rendering is
  all iray." (`steamcommunity.com/app/1008020/discussions/0/3345546435396061325/`)
- **The Love Potion Podcast EP7 — "NLT Returns" (29 Jan 2026, transcript)** — render times
  (≈90 s/frame on RTX 4090, ≈120 s/frame on 3090, 200 s+ for heavy lighting), deliberate
  lighting-over-denoise trade-off, Daz Store kitbashing for content speed, batch morph-stripping
  to keep Daz responsive, "lighting, camera angle, depth of focus … just as important as the
  content", Unity tried first and abandoned for RPG Maker's reliability/community, heavy engine
  modification ("if someone says it's a game made in RPG Maker, you're instantly going to have a
  certain thought… we're staying away from that look").
- **NLT Media dev blog** — *A New Chapter in the Saga Comes in 2021* (Genesis Order: "improvements
  in animation quality, overworld detail, interface design, and NPC interaction");
  *The Love Potion Podcast EP3* (Sumatra3D set designer: rooms authored in Daz Studio "from every
  angle, even if certain parts of the room are never shown to the player"); *Important Update
  From NLT Media* (NLT moves to director; team of animator/environment artists).
- **NLT Media official site / Steam store pages** — game scope: Symphony of the Serpent:
  10 main girls + 6 side girls, "7+ interactable environments", 2,000+ animations, 30+ voice
  actors, 500+ voiced lines, 12 weapons, dynamic combat; Genesis: 13 women, North Santiva;
  Nadia: 12 women, Cape Vedra; Lust Epidemic: Saint Dame University campus.
- **PCGamingWiki / Steam** — engines: RPG Maker MV (Lust Epidemic, Treasure of Nadia),
  RPG Maker (Genesis Order); Windows/macOS/Linux; 1280×720 display baseline.

### Visual evidence (official Steam store screenshot sets, 2026-12-22)
181 screenshots downloaded to a local temp reference folder and reviewed as contact sheets
(3×4 pages):

| Title | Release (Steam) | Store shots | Pages reviewed |
|---|---|---|---|
| Lust Epidemic | 9 Jan 2020 | 21 | p0–p1 (all) |
| Treasure of Nadia | 15 Feb 2022 | 66 | p0–p3, p5 |
| The Genesis Order | 2 Apr 2024 | 76 | p0–p2 |
| Symphony of the Serpent | Coming soon (in dev) | 18 | p0–p1 (all) |

Additional text sources: NLT Media news posts, Steam appdetails metadata, Heaven Studios
review (player perspective on parallax quality and map density).

---

## 2. The production pipeline (what is actually confirmed)

The community description — "full 3D worlds in Daz Studio (plus Blender/Photoshop/GIMP)
pre-rendered into 2D perspectives for RPG Maker via parallax mapping" — matches NLT's own
statements, with these specifics:

1. **Engine: heavily modified RPG Maker (MV → newer).** NLT tried Unity, dropped it because
   RPG Maker is "polished over decades", has a huge community and is reliable; the RPG Maker
   *look* is escaped by replacing tiles with parallax background images, custom menus/plugins
   and custom code. Fixed 1280×720 baseline keeps Windows/Android requirements low.
2. **3D scene assembly by kitbashing (Daz Studio + Iray).** Daz Store assets + custom meshes
   are assembled scene by scene; speed of production is the stated reason (buy a mug, a plate,
   a café rather than model them). Custom characters use Genesis 2 (2018) → Genesis 8 (2019+)
   with sculpted morphs, layered outfits and custom skin shaders. Batch scripts strip unused
   morphs per character so Daz stays fast.
3. **Rendering: Iray path-tracing, slow by design.** Average ≈90 s per frame on an RTX 4090 /
   ≈120 s on a 3090 for animation frames; heavy-lighting scenes 200 s+. Lighting is prioritised
   over noise; the resulting grain is treated as "film" texture; noise reduction techniques
   were added for Symphony. Star grounding, camera placement and depth of focus are treated as
   equal to the subject itself.
4. **Fixed elevated camera per scene.** Not flat 90° top-down: an elevated 45–60° perspective
   with adjusted focal length so floor geometry reads cleanly and lines up with the invisible
   movement grid. Each room/area is framed as its own composed shot.
5. **Pre-rendered 2D backgrounds with layered parallax.** Ground/base layer plus overhead
   layers (tree canopies, rafters, archways, tall furniture tops) so the small character sprites
   can walk behind foreground elements. Invisible tile blockers/collision; interactive objects
   are separate transparent-background sprites placed as events/pickups so they can disappear,
   open or sparkle.
6. **Same-scene spatial continuity.** Large buildings (Wilkes Mansion, libraries, temples) are
   modelled once as one continuous floor plan; cameras are placed inside that single model so
   windows, doorways and rugs line up when the player moves from screen to screen. Doors are
   real drawn openings; leaving through a door loads the next framed view.
7. **State variants from the same camera.** Time-of-day renders (day / golden hour / blue night
   with warm lamps), and "progressive renovation" (same camera coordinates, assets swapped:
   broken boards/tatty curtains → luxury furniture/marble) across story stages.
8. **Characters as both sprites and stage actors.**
   - **Exploration sprites:** 3D hero/cast models rendered from the *same elevated camera* with
     walk-cycle frames, downscaled into 2D sprite sheets that share the background's lighting/
     shading (not pixel art). In Symphony-era night city shots the characters are tiny figures
     inside the rendered block.
   - **Dialogue/cutscene renders:** full-body high-resolution renders composited over the room
     or a cinematic backdrop, lit to match, with a floating name tag and dialogue text
     (Hide/Skip controls). Story beats use full-screen still/video renders ("#Animated!").
9. **2D post-production in Photoshop/GIMP.** Cropping, layer slicing, cleanup, UI skins,
   portraits/busts with expression swaps, item icons rendered from the same 3D assets.

---

## 3. Evolution across the four titles

| | Lust Epidemic (2018/2020) | Treasure of Nadia (2019/2022) | The Genesis Order (2021/2024) | Symphony of the Serpent (in dev) |
|---|---|---|---|---|
| **Setting** | Saint Dame University campus | Cape Vedra coast, jungles, ruins | North Santiva city | Escovia, city over ancient ruins |
| **Scale** | Small, tight campus; room-by-room doors | Hub-and-spoke region: mansion, canyon, cave, pier, temple, state park | City districts + **80+ screen Wilkes Mansion** + catacombs | Multiple districts + Heaven/Hell realms; 7+ interactable environments |
| **Map screens** | "Seminary Building — Floor 1" **floor-plan** grid with icons + item legend | Satellite-style **region map** (#39) + "Explore State Park" grid map screen + area-map overlay | Aerial **North Santiva city map** with labelled districts + **Wilkes Mansion floor-plan with inventory/roster** screen | Sepia aerial **Escovia map** + "Anrh Hospital" blueprint-style floor map in HUD |
| **Exploration view** | RPG Maker top-down rooms with dark-red dialogue boxes; bottom portrait+heart strip | Pre-rendered top-down rooms (bar, shop, kitchen) + aerial exterior dioramas; gold-framed HUD | Same, plus dialogue renders standing over live exploration interiors; aerial estate/industrial renders | True isometric/3D neon night city blocks; cutaway interiors; tiny figures |
| **UI skin** | Burgundy/dark-red, gothic serif; heart meters | Ornate gold/parchment frames, scrolls, star-stat bios | Dark navy/teal with neon red/blue; dossiers, org charts, shops, upgrades | Dark teal/gold modern RPG HUD: roster slots, area map, health/mind gauges |
| **Rewards** | Heart Containers, scene player gallery | Clue toast "You found something!", 3D artifact showcases (talismans) | "You found something! Essence of Intelligence" over dim scene; Copper Idol display | 3D key/item center-screen over aerial scene; gift shop overlays |
| **Systems added** | Relationship hearts, item gates, scene player | Artifacts/talismans, house renovation, character bios, shrines | Renovation shop with priced upgrades, factions/leaders dossier, vehicles, city shops | Crafting (blueprint scroll), gifts, combat (12 weapons), 30+ VAs, 2,000+ animations |

### Title-by-title visual observations (from the screenshots)

**Lust Epidemic (shots 00–20)**
- Exploration: top-down 3D-rendered rooms (kitchen, library/study) that are *one composed
  picture* rather than tile art; NPCs stand as small sprites; interaction prompts appear as
  centred dark-red boxes ("Kiss / Heart Container on Amanda").
- Persistent bottom HUD: four character portraits in a rounded film-strip, each with heart
  meters and tiny stat text.
- Dialogue scenes push the room to a framed inset behind a full-body character render.
- Map screen: dark blueprint-neon floor plan with room rectangles, door/object icons and an
  item legend; character hearts docked under the map.
- Large story moments are stand-alone cinematic renders (car in storm, parchment site sketch).

**Treasure of Nadia (shots 00–65)**
- Exteriors are **aerial dioramas**: mansion with parking lot and cars, canyon paths, cave
  chambers, temple stairs, beach pier — each one a contained navigation screen with the player
  as a tiny figure; a minimap grid overlay appears on puzzle maps.
- The region map screen is a satellite-style illustrated map with small gold labels and roads.
- HUD/menus are the biggest leap: a combined inventory / "Explore State Park" map / character
  roster screen in an ornate gold frame; 3D item icons in the inventory; star-rated character
  bio scrolls (age, height, birthday, personality, social/sexual energy, willpower, charisma…).
- Clue discovery is announced with a magnifying-glass illustration + "You found something!" +
  blue item name, centred over the scene.
- Dialogue: full-body rendered characters (Dana in a library, Caleb in a cave) with magenta
  name tag, white text, Hide/Skip, and scene-appropriate lighting; shops (bar "Supplements")
  use a rendered item card + price list.

**The Genesis Order (shots 00–35)**
- The map/UI matures into a dark-blue neon system: the **Wilkes Mansion floor plan** sits beside
  the inventory list, with stats across the top (photos/extras/critters/body count/%) and a
  two-row character roster with name plates beneath — one screen serves as map + inventory +
  cast. Rooms are colour-coded with door/transition markers.
- The city overworld is a rendered aerial map of North Santiva with labelled districts
  (Wilkes Mansion, The Cathedral, Forest, Gas Station, Motel, Store, Warehouse, Heather's Home,
  Smith's Home, Police Station, Apartments, Pier, Quinn's …), used for fast travel.
- Aerial renders sell scale: the red-roofed Wilkes estate with fountain courtyard, an
  industrial yard with trucks/containers and a walking character, a dark storage room.
- Non-combat "dossier" screens: "Eclipse Guild — Leaders" org list + portrait + bio + aliases.
- Commerce/progression overlays live inside rendered locations: "Home Renovations" lists
  upgrades with prices over a workshop photo; "X-Rated" is a neon-styled video store menu.
- Dialogue overlays now sit directly on the exploration screen (angel render over the street
  scene, Heather in the living room, Hannah outside the house) — character render + tag +
  text over the live world, not just full-screen cutscenes.

**Symphony of the Serpent (shots 00–17)**
- Night city blocks rendered at a real isometric elevation, full of neon signage, signage
  typography ("ARCADES", "Theater", "MODERN ZONE"), lit shopfronts and tiny wandering figures
  — closer to a rendered 3D diorama than RPG Maker tiles.
- Overworld: sepia aerial city map of Escovia with district tags (Temple, Hospital, downtown).
- HUD: roster grid of 10 character slots (names / "?"), area title "ANRH HOSPITAL" over a
  teal blueprint floor map with red markers, inventory categories (Phone, Crafting Scrolls,
  Combat Aid, Gifts, Quest Items, Treasures, Shield Juice) and status buttons (Health, Mind…).
- Crafting/reward panels use skeuomorphic props: a blue scroll "WICK" listing required
  ingredients (Rope, Tar, Plant Fibers, Fire Sand) with "missing items" note; a giant 3D key
  over an aerial scene for "You found something! Chest Key"; a 3D chocolate heart in a shop
  window with Buy/Cancel prompts.

---

## 4. Design language summary (what creates the impression)

### Camera, framing and light
- **One consistent elevated 3/4 camera** (roughly 45–60° pitch) for every exploration screen
  and every character sprite, so characters always "belong" in the room.
- **Dollhouse cutaways**: interiors show two back walls and the floor with the fourth wall
  removed; ceilings are omitted or dropped so the whole room is visible at once.
- **Composition first**: rooms are framed as individual shots with deliberate focal points,
  foreground occlusion (overhead parallax layer), doorway sightlines and depth cues.
- **Lighting is the product**: warm practical lamps against cool ambient, strong pools of
  light guiding the eye, rim lighting on characters, bloom around neon or lanterns; noise is
  accepted to keep the light quality.
- **Time-of-day states** and **world-state variants** from the identical camera make the world
  feel continuous.

### Architecture & level flow
- **Doors, stairs and openings are visible and physical**: transitions happen at drawn doors,
  stairs and map edges; the matching door/opening appears on the next screen because both
  views are cameras inside the same 3D floor plan.
- **Screen-sized zones** (rooms, courtyards, street blocks) connected by hub maps or map
  screens; large buildings are sequences of framed views that align spatially.
- **Two-tier map UX**: an illustrated overworld/aerial map with labelled locations for
  fast travel, plus a precise **floor-plan screen** for buildings (room outlines, colour-coded
  zones, transition markers) that doubles as an inventory/cast dashboard.
- Interiors are **densely dressed** but interactable items are deliberately rendered as
  separate, brighter, highlighted sprites; reward moments call attention explicitly so objects
  are not lost in the clutter (community feedback: Nadia's map was so detailed some players
  needed a walkthrough; later titles added more toasts/map tools).

### Characters
- 3D-rendered sprites sharing the scene's camera/light, with **separate high-res dialogue
  renders** that act as "stage actors" standing in or over the scene; expression swaps for
  portraits.
- Character identity is carried by silhouette, palette and costuming; bios/dossiers give
  numeric stats (star bars) and personal text — reinforcing the relationship-sim layer.

### UI and feedback
- **Themed diegetic skins**: burgundy wood → gold parchment → neon navy → teal/gold scroll.
- **Persistent small HUD** during exploration (portrait hearts / inventory counts / currency)
  and **full-screen panels** for maps, inventory, rosters, dossiers, shops, crafting.
- **Reward/reveal moments**: centred item render with eyebrow text ("You found something!"),
  showcase plates for artifacts, toasts for clues.
- **Assistant overlays**: dialogue renders, Hide/Skip corner buttons, purchase lists with
  prices, crafting requirement grids.

### Production economics
- Speed from **kitbashing + fixed pipeline**: Daz assets, batch scripts, fixed cameras,
  template screens; a 2–3 person core team (director/story, animator, environment artist)
  shipping ~15-day content updates; NLT moved from doing everything to directing.
- One scene serves many assets: background, overhead layer, night version, items, UI icons.
- Cross-platform low-spec friendly (RPG Maker runtime, 1280×720).

---

## 5. Critical comparison — where Project Chimera stands

| Dimension | NLT Media | Project Chimera today (audit 2026-12-21) |
|---|---|---|
| Background | Continuous 3D floor plans pre-rendered with lighting; unique per location | One shared kitchen prototype plate for 19 interiors (being replaced room-by-room with flat vector shell plates) |
| Camera | Fixed elevated 3/4 (≈45–60°), consistent for rooms + sprites | Rooms: flat top-down-ish iso shell plates; Dorm: orthographic top-down plan; sprites: front-view small pixel characters; mixing projections |
| Characters | 3D-rendered sprites from same camera + large dialogue renders | Pixel-art chibi sprites (same silhouette, colour swaps) + small SVG busts in dialogue |
| Doors/transitions | Actual drawn doors/stairs; matching view on next screen | Invisible Area2D circles at room centres; exit mats just added as stopgap; library/bar/etc. have no doors |
| Maps | Illustrated overworld + floor-plan/inventory dashboard | Broken node-graph travel map (overlapping labels, no courtyard); no floor plan |
| Dialogue | Full-body render over dimmed scene; name tag; Hide/Skip | Small box at bottom with tiny portrait; room visible around |
| Rewards | "You found something!" 3D item reveal, artifact plates | Plain toast/search panel text |
| UI skin | Strong per-era themed skins; roster + hearts persistent | Amber-on-charcoal theme (good), duplicated HUD (fixed), dense overlapping panels elsewhere |
| Assets | Kitbashed realistic 3D props, batched from one scene | Blender prop variants now started (beds/bookshelves); old generic lamp/locker/suitcase remain |

---

## 6. What to adopt for Project Chimera (concrete)

### 6.1 Art & camera contract (lock once, apply everywhere)
1. **One camera for everything:** orthographic elevation ≈35–45° (our Blender factory already
   uses 45° azimuth / 35.264° elevation) for room renders, props **and character sprites**.
2. **Dollhouse interiors** rendered from a single master 3D scene per building (walls, floor,
   door openings, stairs, plinth) instead of flat vector plates. We have Blender 5.3.1 — build
   rooms parametrically like `prop_factory.py`, with a shared palette and lighting rig.
3. **Same-scene layer passes:** base floor/walls, overhead/walk-behind layer (door frames,
   tall furniture, arches), day/night variants, and separate transparent interactive-item
   renders.
4. **Characters rendered from the same camera** (8-direction idle/walk cycles) for the map;
   keep one or two dialogue busts per suspect rendered in the same light.

### 6.2 Building 1 — Crestwood Hall redesign "one building, one room at a time"
1. Model the whole dorm floor as **one continuous 3D plan** in Blender:
   - Front entrance lobby with **double doors to campus** on the outer wall (visible!).
   - Corridor with **stairwell** (leading to upper floors / university side exit).
   - Kitchen, common room, bathroom, Daniel's room and six bedrooms, each with a **real
     doorway** at its bay opening.
2. Render from that single model:
   - Building view (top-down/aerial diorama used for exploration in the dorm)
   - Each bedroom/room view for door transitions (door positions aligned across screens)
   - A clean **floor-plan image for the map/inventory screen** (blueprint style)
3. Place `DoorTrigger`s at the drawn door thresholds (not room centres); walking through or
   pressing E at the door transitions; landing position faces the matching door on the other
   side. Room centres stay as NPC/wander markers.
4. Then finish rooms **one at a time**: Alex's Room (done as shell → upgrade to 3D render),
   Jordan, Sam, Riley, Morgan, Casey, Daniel, bathroom, kitchen, common room, corridor/lobby.
   Each gets: base render + overhead + night + item sprites + collision/nav bound to the art.

### 6.3 Map & HUD UX (NLT-style)
- **Map screen v2 = illustrated campus overview** (rendered aerial diorama with labelled
  buildings) for fast travel between buildings + a **floor-plan tab** for the current building
  with room outlines, doors and NPC pins. Replace the overlapping node graph.
- **Inventory/roster dashboard** like Wilkes Mansion screen: clues/items on one side, floor
  plan centre, suspect portraits with trust/evidence meters underneath.
- **Dialogue staging**: full-body suspect render on one side over a dimmed, vignetted room;
  name tag + text; Hide/Skip; keep our interrogation mechanics.
- **Clue reveal splash**: centred item render + "You found something!" + clue name, then a
  short card with where it points.
- **Suspect dossiers**: parchment/dossier panel with portrait, role, trust, schedule notes,
  evidence links.
- **Location title card & reward typography**: keep amber palette; add consistent eyebrow/serif
  hierarchy.

### 6.4 Outside world
- Build the campus as an **aerial diorama** (police station, university/library, bar, hospital,
  server room, detective room, dorm) with labelled building entrances; walk to a door or use
  the map; return at the same door. Fix remaining locations that currently have no doors.

### 6.5 Scope discipline / what not to copy
- Do not copy explicit content, huge casts, or the "80+ screens" sprawl; keep the
  detective-mystery identity and our stronger evidence/interrogation loop.
- Do not let detail hide interactables: NLT later added toasts/maps precisely because dense
  renders hid items. Keep our clue highlight + search markers.
- Rendering cost: NLT spends ≈90–200 s/frame on a GPU for Iray; our CPU Cycles is ~1.5–2.5 min
  at 480–640 px for props. For room plates we should use EEVEE (Blender 5.3) or lower-sample
  Cycles with denoise, or pre-render once and ship PNGs.

---

## 7. Suggested order of work (when we resume making changes)
1. **Style contract file** (camera, light, palette, door convention, UI tokens) — no art yet.
2. **Crestwood Hall master model** in Blender: plan + door openings + stairs + entrance; render
   building plate, floor-plan map image, and one door-to-door pair to prove matching views.
3. **Campus diorama**: master scene with the six other buildings as visible exteriors and doors.
4. **Room-by-room 3D renders** (Alex → Casey → Daniel → bathroom → kitchen → common room →
   hallway/lobby), swapping the current vector shells for unified renders; then each remaining
   location (library, bar, hospital, server room, police station, university, your room).
5. **Character sprite + dialogue render pass** (one pipeline for all 8 characters).
6. **UI rebuild**: map/inventory/roster screen, dialogue stage, clue reveal, dossiers.

---

## 8. Environment-only reference library (maps, rooms, buildings, props)

Added after the first pass, in response to "we only want maps, rooms, assets, buildings — not scenes".
All files stay in the local temp folder (copyright/NSFW; not in repo).

### 8.1 Sources that worked (and what didn't)
- **GameGoon "Treasure of Nadia: Locations" Parts 1–5 + Game Concepts** (gamegoon.net,
  2022) — **163 environment screenshots** downloaded: every named location's exterior
  aerial/diorama, interior cutaways and the in-game map screen for that location.
- **GamePretty "The Genesis Order Guide"** — 529 guide image URLs; **168 downloaded** as
  environment/room/quest-marker references (map, town districts, cutaway rooms).
- **NLT Media official media library** (`nlt-media.com/wp-json/wp/v2/media`) — Symphony
  environment renders: *Anya Living Room 1/2/3* (three cameras of one Daz scene), shootout
  set, etc.
- **Steam store screenshot sets** — 181 official shots, filtered to environment/UI only.
- **Google/Bing/DDG scripted image search did not work** from this network: Bing served
  unrelated trending content (cars/recipes/excavators), Google's HTML contained no image
  URLs, DuckDuckGo `i.js` returned a bot challenge. Curated guides above replaced it.

### 8.2 Treasure of Nadia — environment evidence
- **Cape Vedra region map** (#39, concepts #05/#08): satellite-style illustrated overhead of
  coast/forest/roads with small gold labels; doubles as the fast-travel menu with title art
  and roster slots.
- **Location map screens** (Church, Cemetery, Library, Explore State Park, Sofia's Mansion,
  Doctor's Office, Full Mast Bar, Squallmart, Estero Key, Cape Vedra): dark UI with
  **orange/red room outlines** (orange = accessible/current, red = other), **yellow door /
  transition markers**, small icon markers, inventory list at the top, character roster
  columns left & right with heart meters, title ribbon under the plan. Floor plans are
  hand-drawn room boxes matching the actual playable rooms.
- **Explorable exterior dioramas** (top-down 3D renders): Sofia's Mansion façade with
  yellow stucco, red tile roof, wide steps, balustrades, courtyard and palms; Cape Vedra
  Library & Museum neoclassical portico; Full Mast Bar with sign and parking lot; Squallmart
  with parking bays and cars; beach with red umbrellas; pier with boats; jungle paths and
  cave mouths with dig markers; cemetery with tombstones and mausoleum; temple exterior and
  interior pillared halls. Characters are small figures walking on the rendered ground;
  red outline boxes mark quest spots; a **door prompt** appears at entrances ("To go inside,
  select the front door").
- **Interior cutaway dioramas** (floating on pure black, no walls facing camera, 2 back
  walls + floor): Home rooms (entrance, bedroom, extra room; later renovated), Janet's
  Home floors and rooms, Doctor's Office (reception cross-lobby, corridor, exam rooms,
  scanner room, break room), Mansion rooms (lobby, hallways, guest bedrooms, ceremony
  room, meeting room, scenic room, Sofia's room, treasure room, pool deck, inner courtyard),
  Full Mast Bar, tackle shop, beach shack, Squallmart store floor.
- **Architectural details seen**: warm sconces and chandeliers as light anchors; patterned
  marble/checker floors, parquet, carpet runners; arches, columns, wall panels, paintings,
  plants; furniture arranged to leave clear walk lanes; room shapes often L/T/cross
  corridors; doors at wall breaks; sex/decoration zones separate from walk path.
- **Style variants**: humble player home (broken porch, sandy yard) vs renovated version;
  night/dusk exterior render (window glow).

### 8.3 The Genesis Order — environment evidence
- **North Santiva town map** (guide 003–005): aerial satellite-style town with labelled
  districts (Wilkes Mansion, Eve Cathedral, Forest, Shop, Condos, Channel 4, Ray's Farm,
  Warehouse, Heather's Home, Strip Center, Apartments, Police Station, Dick's Grill,
  Andrea's Home, Dock, USA) and **green "!" story markers**.
- **District/aerial 3D scenes**: Ray's Farm (barn, farmhouse, trucks, dirt paths, coop);
  Dick's Grill storefront with neon sign, parking bays and cars; apartment block with
  red-brick façades, stoops, hydrant, street parking; Channel 4 glass office block with
  steps, pavilion and bus stop; warehouse yard with containers and gates; Eve Cathedral
  gothic exterior with twin spires and path; **Wilkes Mansion** exterior front at day,
  dusk and night (stone tower, grand steps, fountain roundabout, warm lit windows).
- **Interior cutaways on black** (top-down 3/4, warm rugs/wood, red box quest markers):
  Shop (long counter + rows of item pedestals on the floor), Gym (machines, treadmill rows,
  mats, counter, wall posters), Eve Cathedral nave (pew rows, central red-carpet aisle,
  altar, columns, hanging lamps) and chapel/ceremony hall (white marble + seats + angel
  statue), Police Station bullpen (open-plan desks, counter, lockers, cells), condo and
  apartment interiors (bedroom, kitchen, bath), office rooms, attics/storage rooms,
  swimming pool lane/backyard, **Wilkes Mansion** dining hall, grand hall, chapel, study
  rooms (long tables, chandeliers, portraits, statues, red carpets, checkered marble).
- **HUD/map screen** (guide 023): dark navy UI with the cathedral floor plan centre
  (orange-red room outlines, yellow markers), item list left, **roster strip** along the
  bottom with portraits, names, HP bar; crafting **blueprint/recipe scrolls** over rendered
  workbench scenes (Rigging Cable, Machete) showing required parts with checkmarks.

### 8.4 Lust Epidemic / Symphony of the Serpent — environment evidence
- Lust Epidemic: top-down 3D-rendered kitchen/study/library rooms on dark surround;
  burgundy dialogue box; bottom portrait + heart strip; "Seminary Building — Floor 1"
  blueprint map with icon legend.
- Symphony: Anya Living Room 1–3 — one Daz interior (herringbone wood floor, chandelier,
  dark brick + plaster walls, built-in shelves, black sofa, bar counter with stools,
  staircase with red runner, wall art, plants) rendered from three angles; Escovia sepia
  aerial map; neon isometric night street blocks with storefronts; "Anrh Hospital" teal
  blueprint map inside the HUD; aerial fountain plaza and ancient ruins; blue scroll
  crafting UI.

### 8.5 Environment design rules distilled from the reference set
1. **Two presentation modes only:** (a) exterior = aerial 3D diorama filling the frame
   with tiny characters; (b) interior = **cutaway room floating on black** with the top/roof
   removed and no camera-side wall, two back walls + floor, soft vignette fading to black.
2. **Room silhouette drives function:** each room is a distinct shape (rectangle, L, T,
   cross corridor) with a clear floor colour/material; corridors and doorways are part of
   the floor plan and visible.
3. **Lighting:** dark surroundings, warm pools from lamps/chandeliers/sconces, cool shadow
   fill, bright accent at focal furniture/doors. Time-of-day exterior variants.
4. **Density:** props fill walls (shelves, cabinets, portraits, pillars, curtains) while
   the walk lane stays clear; interactive/quest items sit on open floor with red box
   markers rather than being buried.
5. **Map screens** are colour-coded floor-plan dashboards: accessible rooms outlined
   orange/teal, other rooms red, yellow door markers, icons for quests, item list and
   character roster hugging the sides — same visual language as the rooms.
6. **Scale:** characters ~6–8 % of frame height; furniture ~0.5–1.2 character heights;
   rooms read at a glance from the floor pattern and the back-wall silhouette.
7. **Reusable prop families per environment:** kitchen counters/appliances; bedroom sets
   (bed colours, dressers, desks); bathroom fixtures; bar counters + stools + bottles;
   office desks + filing; gym machines; shop shelves/counters; library shelves/tables;
   cathedral pews/altar/statues; mansion chandeliers/tables/portraits/red carpet.
8. **Asset economy:** same 3D asset kit produces day/dusk/night exteriors, repaired vs
   degraded states, and map minimap icons.

### 8.6 Local reference folders (temp only)
- `%TEMP%/opencode/nlt_env/gg_ton_*` — 163 ToN environment screenshots + sheets
- `%TEMP%/opencode/nlt_env/go_guide/` + `go_guide_p*.png` — Genesis Order environment set
- `%TEMP%/opencode/nlt_env/nlt_official_env*` — NLT official Symphony environment renders
- `%TEMP%/opencode/nlt_refs/<title>/` — official Steam sets (181, mixture; use env/UI only)
- `%TEMP%/opencode/nlt_env_search/` — the failed search-engine batch (ignore)

## 9. Links
- NLT Media: https://nlt-media.com/ · games: https://nlt-media.com/nlt-games/
- Lust Epidemic on Steam: https://store.steampowered.com/app/1008020/
- Treasure of Nadia on Steam: https://store.steampowered.com/app/1737100/
- The Genesis Order on Steam: https://store.steampowered.com/app/2553870/
- Symphony of the Serpent on Steam: https://store.steampowered.com/app/4436160/
- NLT Steam forum reply (engine/Iray/G2→G8): https://steamcommunity.com/app/1008020/discussions/0/3345546435396061325/
- The Love Potion Podcast EP7 transcript: https://www.youtube.com/watch?v=JSD7IeV6Ruw
- NLT dev blog (podcast ep3 / new chapter / update): https://nlt-media.com/love-potion-podcast-ep3/ · https://nlt-media.com/new-chapter-saga-comes-2021/
- PCGamingWiki company page: https://www.pcgamingwiki.com/wiki/Company:NLT_Media
- Local reference screenshots: `%TEMP%/opencode/nlt_refs/` (temp only; not in repo)
