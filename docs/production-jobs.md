# Production Jobs — modular pipeline (one job per session)

Rules: each job is isolated, uses only local tools/references, and **ends with a test gate**.
A failed gate redoes only that job. Jobs are listed in execution order.

| Job | Title | Inputs | Outputs | Test gate |
|---|---|---|---|---|
| **J01** | Style contract + color bible | NLT research, plate palette, audit | `docs/art-style-contract.md`, this file | Document committed; render preset numbers recorded |
| **J02** | Crestwood Hall master blockout | Style contract §1–4 | `tools/blender/crestwood_hall_factory.py`, draft overview render (day) | Script runs headless, PNG exists, layout matches 12 spaces + doors + stairs; visual review |
| **J03** | Crestwood Hall final overview plate | J02 model | `assets/2d/world/crestwood_hall_day/night.png` (aerial diorama), `crestwood_hall_plan.png` (map image) | 1280×720+, day/night differ, plan shows every room/door; in-engine screenshot |
| **J04** | Door & doorway system | J02 door coordinates | `DoorTrigger` at thresholds, spawn/facing/return data, prompt copy; remove mats | `test_door_system`: each door reachable, prompt correct, transition lands at matching door; no invisible doors |
| **J05** | Crestwood Hall exploration scene | J03, J04 | Dorm scene on new plate, lobby spawn, markers/NPCs/nav aligned, map hooks | `test_nav_reachability` 7 rooms both ways; windowed capture of lobby + 3 doors |
| **J06** | Lobby cutaway room scene | J02 shell | `scenes/dorm/lobby.tscn` + `room_plates`/3D render, front double doors to campus | Enter lobby from dorm, exit button opens campus, screenshot |
| **J07** | Alex's Room — full 3D cutaway | room math + bed_alex/bookshelf_alex | `rooms/bedroom_1_day/night/overhead.png`, layout, search/door positions | `test_prop_visuals`, captured room, door-out to corridor |
| **J08** | Jordan's Room full cutaway | same template | room render + layout | tests + capture |
| **J09** | Sam's Room full cutaway | same | room render + layout | tests + capture |
| **J10** | Riley's Room full cutaway | same | room render + layout | tests + capture |
| **J11** | Morgan's Room full cutaway | same | room render + layout | tests + capture |
| **J12** | Casey's Room full cutaway | same | room render + layout | tests + capture |
| **J13** | Daniel's Room full cutaway | same, antique palette | room render + layout | tests + capture |
| **J14** | Bathroom cutaway + fixtures | fixture family | room render, toilet/sink/shower/tub/mirror props | tests + capture |
| **J15** | Kitchen cutaway + props | counter/fridge/stove family | room render + props | tests + capture |
| **J16** | Common Room cutaway + props | sofa/TV/table family | room render + props | tests + capture |
| **J17** | Desk / chair / lamp / storage families | Wikimedia + NLT refs | Blender variants per suspect + locations | family sheet + in-room captures |
| **J18** | Campus diorama + courtyard | Style contract | `assets/2d/world/campus_day/night.png`, courtyard park render, building doors | walk dorm→campus→courtyard physically and by map; capture |
| **J19** | Map dashboard (campus map + floor plans + roster + clues) | J03/J05 plan image, roster data | new `ui/map_dashboard.tscn` replacing travel_map_v2 | click-travel works everywhere incl. courtyard; labels don't overlap; capture |
| **J20** | Dialogue stage (full-body renders, Hide/Skip) | character_factory | `ui/dialogue_panel` rework + renders | dialogue test + capture |
| **J21** | Character sprite sheets (8 chars × 8 directions) | character_factory | `assets/characters_rendered/*` | in-game walk capture + `test_prop_visuals`-style load test |
| **J22–J28** | University, Library, Police Station, Hospital, Bar, Server Room, Your Room | J02 templates | each: cutaway plate, props, door to campus, floor plan | per-location tests + captures |
| **J29** | Clue reveal splash + search panel de-spoiler | item renders | UI + tests | test + capture |
| **J30** | Notebook / Evidence Board redesign + fonts + transitions | map dashboard UI kit | UI scenes, bundled font, fade shader | UI tests + captures |
| **J31** | Observer mode + settings/pause cleanup | audit list | UI fixes | tests + captures |
| **J32** | Save/load completion + full QA/release | audit leftovers | save model, full test run, CI, tag | full gate + CI green + tour reviewed |
| **J33** | Campus infill exteriors: Library + Computing Annex | `docs/world-map-plan.json` | Reserved plots `[40,224,256,142]` and `[626,118,150,122]` painted into campus plate; `DoorToLibrary` / `DoorToServerRoom` portals; solids/nav holes; return anchors | `test_outdoor_polish` + `test_world_map_plan` updated; screenshots |
| **J34** | Old Town - Wharf Street district | `docs/world-map-plan.json` | 3800x900 outdoor world, `town` strip ground plate, Hospital / Rusty Anchor / Ivy Court plots + portals, courtyard east gate, `town` outdoor id | `test_outdoor_world` / `test_outdoor_transitions` / `test_world_map_plan`; screenshots |
| **J35** | Low-poly world master models | plan JSON, `docs/crestwood_layout.json` | `tools/blender/world_lowpoly_factory.py`, 12 per-place `.blend`/`.glb` + previews, `world_master`, manifest, contact sheet | `test_world_lowpoly` + visual review; polish places one by one |
