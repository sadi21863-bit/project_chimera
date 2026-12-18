# Playthrough Validation — v0.3.1 packaged build (rebuilt, `a551452`)

**Date:** 2026-12-18
**Target:** `build\windows\ProjectChimera.exe` (109,137,408 B, 2026-12-18 15:23,
SHA-256 `82E7BFE6…C02D49`) + `ProjectChimera.pck` (74,143,440 B, 15:27:49,
SHA-256 `8E9ACD2A…E6C0A7E`), commit **`a551452`**, Godot 4.7.2. This is the
rebuild after the two blockers in the first v0.3.1 candidate were fixed
(`9dfcc98` Settings scroll, `0b7d61c` four location detectives, `a551452` QA
baseline refresh).
**Method:** same as before — packaged headless IPC driver for the loop, B1 and
B2 geometry; packaged windowed run (IPC only) for the real cinematic and
screenshots; dev tests on a clean `a551452` archive. No game files were edited.

**Result:** the 8-stage loop passes; **B1 and B2 are fixed and verified in the
packaged binary**; no new player-blocking regression was found.

## Per-stage results

| # | Stage | Result | Evidence |
|---|---|---|---|
| 1 | Packaged boot (headless + windowed) | **PASS** | `--headless --quit-after 60` → EXIT=0, log only banner + `MCPBridge: Listening on port 9879`; windowed IPC up in 7.3 s |
| 2 | Cinematic → story choice → INVESTIGATION | **PASS** | Real-time `StoryScreen.visible` at **80.2 s** (nothing driven); choice → phase 1, story hidden; `v031_01_boot_cinematic`, `v031_02_story_choice`, `v031_03_investigation_hud` |
| 3 | Detective movement (WASD) | **PASS** | Packaged headless via input bridge: dorm `(450,120) → (653.3,120)` held D, release 663.3 (**+203.3 px**). In B1: +160.0 / +156.7 / +160.0 / +166.7 px (below) |
| 4 | E-examine + detailed search | **PASS** | Real E path: target `@Area2D@122`, prompt **Examine → Examined**, `Investigation` count **0 → 1** (`clue_ghost_sighting`). Search: the four B1 points open the real `SearchPanel` (2 actions each) and reveal their clues; dev `test_examine_flow` PASS |
| 5 | Interrogation + present evidence | **PASS** | Strip visible, 2 buttons; `present_evidence("clue_keys")`: authored reaction, standing **0.22 → 0.30 (+0.08)**, button **"Used: Scuffed master-key fob" disabled**, second present refused (response/standing unchanged). Dev `test_present_evidence_ui` PASS |
| 6 | Suspicion / eavesdrop | **PASS (observed moments; late set via dev, D1)** | `clue_moved_object` and `clue_sketch` true; `set_time(22.0)` → hour **22.0**, `clue_keys` + `clue_logbook` true. `agentic_playtest` (clean `a551452`) covers all authored moments; the 20.0/23.0/23.5 moments were not individually waited for |
| 7 | Accusation → ending | **PASS** | Headless: unlocked true, strength **3.0**, `accuse("riley")` accepted → `ending_riley`, phase **2**, resolved, title **"First, Do No Harm"**. Windowed: strength 2.0 accepted → ending; `v031_10_ending_screen` |
| 8 | Save/load round-trip | **PASS** | strikes 2 → slot **2** → zero 0 → load **2**; dev `test_save_load_roundtrip` PASS |

Clean-`a551452` `agentic_playtest`: **PASS — 4 games, 224 actions checked**.

## B1 re-check — four previously broken interiors (PACKAGED)

Each now has a local detective under its own location root; WASD moves it; E on
the SearchPoint opens the real `SearchPanel`; the action reveals the clue.

| Location | Local detective path | D move | E prompt | Panel / action | Clue |
|---|---|---|---|---|---|
| library | `/root/Main/LocationHost/Library/Detective` | +160.0 px | "Search the research terminal" | `library_research` / `search_daniel` | `clue_daniel_double_life` ✓ |
| bar | `/root/Main/LocationHost/Bar/Detective` | +156.7 px | "Search the corner booth" | `bar_booth` / `check_table` | `clue_ghost_note` ✓ |
| hospital | `/root/Main/LocationHost/Hospital/Detective` | +160.0 px | "Search Riley's locker" | `hospital_lockers` / `open` | `clue_medbook` ✓ |
| server_room | `/root/Main/LocationHost/ServerRoom/Detective` | +166.7 px | "Search Sam's workstation" | `server_workstation` / `check_screen` | `clue_camera` ✓ |

Windowed captures: `v031_pres_loc_library/bar/hospital/server_room.png` (each
shows the detective, the `[E] Search …` prompt and the room plate);
`v031_09_library.png` refreshed to the fixed library. Dev
`test_location_detectives`: **29 checks, 0 failures**; `test_all_locations_load`
PASS.

## B2 re-check — Settings panel / ScrollContainer (PACKAGED)

- Panel is a plain `Panel` at `320,90` size `640×600` (**bottom 690** < 720;
  top 90 is below the 80 px HUD). Scroll rect `334,102 612×576`; VBox `604×749`.
  Title at `y=102`; Back at `y=411`; 4 presets (Easy/Medium/Hard/Extreme);
  Music −12 dB / Ambience −18 dB rows; Local AI status/choice/download/runtime
  attribution all exist.
- `vscroll max 749 / page 576`; setting `scroll_vertical=100000` clamps to
  **173**; the last child (runtime attribution) lands at `y=618..678`, inside
  the scroll bottom `678`. Scroll back to 0 restores the title. Back hides the
  panel. `v031_pres_panel_settings.png` (top) and
  `v031_pres_panel_settings_scrolled.png` (bottom) are the packaged captures.
- Typography audit of all 9 panels on this binary: **215 controls, 0 clipping
  issues**; font sizes 20 px ×10, 16 px ×110, 13 px ×95; Settings alone 20
  controls, 0 issues. Refreshed QA baseline `settings.png` matches the fixed
  layout and `diff_report.json` PASS.
- Dev tests: `test_settings_screen`, `test_model_download_ui`,
  `test_audio_settings`, `test_settings_wiring` all PASS.
- **Minor regression to note:** `ScrollContainer.follow_focus` is `false`;
  focusing `LocalDownload` (below the fold) leaves `scroll_vertical` at 0, so
  keyboard/gamepad focus can move to an off-screen control without scrolling
  it into view. Not blocking; setting `follow_focus = true` is the one-line fix.

Characters/plates unchanged and re-audited: apparent height **96.0 px**, feet
offset 0.000 (dorm, bedroom_1/5, kitchen, common_room, university,
police_station, campus, and now library/hospital local detectives); all
interior plates `z=-100`, texture loaded, cover-fitted.

## Environment note — working tree drifted after the export

During this session the working tree gained **uncommitted edits at 15:30–15:34**
(after the 15:27 pck export), not made by this validation:
`autoload/ai_client.gd`, `autoload/case_file.gd`, `scenes/main.gd`,
`scenes/npcs/npc.gd`, `scenes/player/detective.gd`,
`scenes/ui/enhanced_interrogation_panel.gd`, `scripts/behavior/move_to_marker.gd`,
`tests/test_accuse.gd`. Against that dirty tree, dev `agentic_playtest` fails
the textbook assertion (actual `ending_tabloid` vs expected `ending_riley`;
average standing 0.2367, 11/15 clues) because the uncommitted `case_file.gd`
routes `accuse()` through `_determine_ending()`. On a **clean `a551452` archive**
and in the **packaged pck** (frozen 15:27) the same test passes. Do not rebuild
from the current dirty tree without deciding those edits.

Remaining pre-existing minor items (not from these fixes): the
`npc_relationship_panel.gd` `"notebook"` vs `"toggle_notebook"` InputMap
mismatch; HUD prompt vs bottom controls-hint overlap; world-space room labels
over the HUD.

## Artifacts

- Fresh screenshots: `v031_01_boot_cinematic`, `v031_02_story_choice`,
  `v031_03_investigation_hud`, `v031_10_ending_screen`,
  `v031_pres_panel_settings`, `v031_pres_panel_settings_scrolled`,
  `v031_pres_loc_library/bar/hospital/server_room`, and refreshed
  `v031_09_library`.
- Summaries (`%TEMP%\opencode\`): `v031b_headless_summary.json`,
  `v031b_windowed_summary.json`, `v031_typography_b.json`,
  `v031_char_summary.json`, `v031b_headless_boot2.log`.

**PUBLISH: yes** — the rebuilt packaged binary completes the full loop, both fixed blockers (four location detectives + working search, and the on-screen scrollable Settings panel) are verified in the packaged build, and the only remaining findings are a non-blocking Settings focus-follow nit and pre-existing cosmetic/InputMap issues.
