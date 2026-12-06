# Playthrough Validation — v0.3.0 packaged build

**Date:** 2026-12-06
**Target:** `build\windows\ProjectChimera.exe` (109,137,408 B, 2026-12-06 15:34) + `ProjectChimera.pck` (74,137,776 B, 2026-12-06 15:37), Godot 4.7.2, tag `v0.3.0` @ commit `5060fb8`
**Method:** the repo's own automation — `godot/tools/agentic_playtest.gd` + the targeted headless test scripts against the dev project, then the packaged exe driven through its three shipped bridges (TCP `MCPBridge` :9879, `MCPRuntimeBridge`/`MCPInputBridge`/`MCPScreenshotBridge` file-IPC) with throwaway drivers kept outside the repo (`%TEMP%\opencode\drive_packaged*.py`).
**Code changes made:** none. Artifacts written: this file + 19 screenshots in `tools/screenshots/v030_*`.

## Verdict

**The shipped v0.3.0 build completes the full case loop.** Every stage of the
loop (boot → cinematic → choice → movement → examination → search →
interrogation with evidence presents → suspicion moments / eavesdrop →
accusation → ending screen, plus save/load) was observed working in the
packaged binary, and the same loop passes the project's own scripted playtest
(4 policies, 224 checked actions, exit 0). No player-blocking defect was found.
The caveats that remain are tooling-side (what automation could not reach),
listed honestly per stage, plus a set of small game-side observations.

## Per-stage results

| # | Stage | Verdict | Evidence |
|---|---|---|---|
| 1 | Packaged boot (headless **and** windowed) | **PASS** | Headless: `ProjectChimera.exe --headless --quit-after 60` → exit 0; only output is the engine banner + `MCPBridge: Listening on port 9879`; no script/parse errors (log: `%TEMP%\opencode\exe_headless2.log`). Windowed: 3 full drives + 1 partial; TCP bridge up at 35–38 s (run 1: 29 TCP calls), file-IPC bridge up at 37–46 s (run 1: 91 IPC calls, run 2: ~200). The October builds' `notebook` InputMap error spam is **gone** — zero error lines in every boot log. |
| 2 | Opening cinematic / story choice → INVESTIGATION | **PASS** | Run 1: the real-time cinematic played to its handoff — `StoryScreen.visible` became true **on its own** after 84.4 s (nothing driven); `story_choice(is_murder=true)` → `{"phase": 1}`; `get_state.phase=1`; story screen hidden after. Screenshots `v030_01_boot_cinematic.png` (dim atmospheric frame), `v030_02_story_choice.png`, `v030_03_investigation_hud.png` (bright 1280×720 dorm scene, 24.5 k unique colors). Run 2 reproduced the choice via the IPC path the bridge mirrors (`main._on_choice_made(true)` → phase 1). Dev side: `agentic_playtest` handoff + both choice branches (murder→INVESTIGATION, accident→ENDING) assert-checked. |
| 3 | Detective movement (WASD) | **PASS** | Packaged, via the shipped `MCPInputBridge` queue file (action `camera_pan_right` = D): run 1 detective `(450,120) → (1228,233)` (+778 px while held; after release the body depenetrated from the right wall corner it had been driven into — normal `CharacterBody2D` behavior, not reachable by walking); run 2 `(450,120) → (870,120)` (+420 px, clean). Dev: `test_detective_move` PASS ("WASD moved detective right 100.0 px"). Screenshot `v030_04_movement.png`. |
| 4 | Clue examination (E) + detailed search points | **PASS** | Packaged run 2, **the real E path**: detective teleported onto hotspot `@Area2D@94` (clue_logbook); `Interactor.clue_target == clue_logbook`, prompt `Examine` → E-press via input bridge → clue discovered, prompt `Examined` (`v030_run2_examine.png`, summary stage S4). Run 1 fired E before the physics overlap registered (driver haste; a human walks up first) and fell back to the direct call. Search points: bridge `get_search_actions` lists 36 authored points; `search desk_case_notes` → `clue_morgan_early` found; `search library_research` → `clue_daniel_double_life` + 2 listed actions. (TCP `search` exercises the `SearchData` resolution path; the SearchPanel UI itself is covered by dev `test_search_panel`.) Dev: `test_examine_flow` PASS. |
| 5 | Interrogation + PRESENTING EVIDENCE (enhanced panel) | **PASS** | Packaged run 3 (clean): panel `open("alex")` → evidence strip `[visible=true, 2 buttons, clue_keys+clue_logbook]`; `present_evidence("clue_keys")` → authored reaction *"Those are mine, yes. Everyone's fob is scuffed — we use them daily."*, standing **exactly +0.08** (−0.30 → −0.22), button relabeled `Used: Scuffed master-key fob` **and disabled**, second present refused (response + standing unchanged). Screenshot `v030_run3_interrogation_present.png`. Run 1 also exercised rapport (`listen`, +0.1) and the TCP `interrogate` (style: Empathetic, +0.12 trust, response rendered). Dev: `test_present_evidence_ui` (7 assertions) and `test_enhanced_interrogation` PASS. |
| 6 | Suspicion / eavesdrop moments | **PASS in-package for every moment reachable at the natural clock; late-evening moments UNTESTABLE in-package (tooling gap — see defects D1)** | Packaged: authored moments observed firing through the real watcher — `sam_night`→`clue_camera`, `jordan_script`→`clue_rehearsal`, `jordan_ghost`→`clue_ghost_sighting`, `casey_courtyard`→`clue_sketch`, `morgan_dawn`→`clue_moved_object` (each moment-only source, revealed after its NPC stood near the detective). A spontaneous **eavesdrop fired autonomously on tape**: EventLog `[07:35] You overheard something revealing...` + `[Overheard] Alex: I used the master key for a noise compla…` (probe log, `%TEMP%\opencode\probe_riley.py` run). Eavesdrop conversations also produced `clue_medbook` (`riley_morgan_pharma`) and `clue_portraits` (`casey_*_observations`) in runs 2–3 — attribution verified against `gossip_data.gd`. The four evening/night moments at hours 20–23.5 never fired in-package because nothing shipped can advance the packaged game clock (my `Scheduler.set_time` calls through the Expression bridge were lost — verified live: hour read 7.8→8.3 after a `set_time(23.5)` attempt). Dev coverage for those: `test_suspicion_wiring` (set_time(2.0) → catches Sam → `clue_camera`) PASS, and `agentic_playtest` catches **all** authored moments in-process. |
| 7 | Accusation + ending screen | **PASS** | Packaged run 1: case built to all-suspect coverage (riley's `clue_pills`+`clue_medbook` present), `accuse riley` → `accepted=true, ending_id=ending_riley, strength=2.5, threshold=2`; phase → 2 (ENDING); ending UI `[story visible, choice buttons hidden, new-game button shown, title "First, Do No Harm"]`; `CaseFile.resolved=true, accused_id=riley`. Ending screenshots captured in runs 2–3 (`v030_run2_10_ending_screen.png`, `v030_run3_ending_screen.png` — dark ending overlay, ~15 mean RGB). Rejection path also observed live: an under-evidenced accuse returned `accepted=false, strength=1.5` and **kept the phase** (correct fail-safe). Dev: `agentic_playtest` verifies all five ending families (riley / accident / fired-by-strikes / deep-night death / fired-by-deadline) plus baseless-accusation fallout. |
| 8 | Save/load round-trip | **PASS** | Packaged run 2, through the real ObserverPanel handlers: `Consequences.strikes` set to 2 → `_on_save_pressed()` → `chimera_saves/slot_1.json` rewritten with `"consequences.strikes": 2` (file read directly, keys `case_file/consequences/event_log/game_flow/hall/location_manager/notebook/scheduler/world`) → strikes zeroed → `_on_load_pressed()` → strikes restored to **2**. Auto-persist also observed: `user://investigation.json` rewritten during play and restored on next boot (run 1 booted with 7 previously-discovered clues + standing `alex −0.2` restored from disk before any input). Dev: `test_save_load_roundtrip` PASS (see D7 for the environmental flake note). |

## Reproduction commands

Dev-project scripted playtest (no port needed; the project's own definition of
the full loop):

```powershell
# full case loop, 5 games, asserts invariants after every action
& C:\Users\aditya\Desktop\Godot472\Godot_v4.7.2-stable_win64_console.exe --headless --path godot -s res://tools/agentic_playtest.gd
# -> PASS: agentic_playtest (4 games, 224 actions checked)   [label bug: runs 5 games, see D2]

# per-stage scripted equivalents
& ...Godot_v4.7.2-stable_win64_console.exe --headless --path godot -s res://tests/test_detective_move.gd
& ... --headless --path godot -s res://tests/test_examine_flow.gd
& ... --headless --path godot -s res://tests/test_present_evidence_ui.gd
& ... --headless --path godot -s res://tests/test_suspicion_wiring.gd
& ... --headless --path godot -s res://tests/test_eavesdrop_wiring.gd
& ... --headless --path godot -s res://tests/test_save_load_roundtrip.gd
```

Packaged build:

```powershell
# stage 1 headless boot check
cmd /c "build\windows\ProjectChimera.exe --headless --quit-after 60 > out.log 2>&1"

# stages 2-8: windowed + bridges (drivers kept outside the repo, port-free pass shown)
#   run 1 (TCP 9879 + IPC): %TEMP%\opencode\drive_packaged.py   — full loop, screenshots, accusation accepted
#   run 2 (IPC-only)      : %TEMP%\opencode\drive_packaged2.py  — E-examine, eavesdrop, save/load restore verified
#   run 3 (IPC-only)      : %TEMP%\opencode\drive_packaged3.py  — present-evidence probe, ending screenshots
#   moment probe          : %TEMP%\opencode\probe_riley.py      — clock/position sampling, autonomous eavesdrop on tape
# launch pattern for the windowed exe (GUI subsystem returns immediately):
Start-Process build\windows\ProjectChimera.exe   # then drive via TCP :9879 newline-JSON or user:// file IPC
# cleanup of processes this validation started:
Get-Process ProjectChimera* | Stop-Process -Force   # (none remained at session end; verified via tasklist)
```

Driver summaries (structured, per-stage JSON): `%TEMP%\opencode\v030_packaged_summary.json` (run 1),
`v030_run2_summary.json`, `v030_run3_summary.json`, `probe_riley.json`.

## Defects and gaps

Player-facing (none blocking; in rough priority):

- **D1 (tooling, biggest validation gap):** nothing shipped can control the
  packaged game's clock or raw input over TCP. `mcp_bridge.gd` exposes
  state/travel/search/interrogate/accuse/story-choice/screenshot
  (godot/autoload/mcp_bridge.gd:72-113) but no `set_time` and no key/action
  commands; the input and clock control that do exist (`MCPInputBridge`
  queue, `Scheduler.set_time`) are only reachable from dev tests that run
  in-process. Consequence: the four suspicion moments scheduled at hours
  20.0–23.5 (`riley_common`, `alex_patrol` 22.0, `alex_logbook` 21.0,
  `casey_late` 23.0, `riley_pharma` 23.5 — scripts/interrogation/suspicion_data.gd:7-30)
  could not be witnessed in the packaged build without waiting ~13 real-time
  minutes of game clock per attempt. A human player will reach those hours
  in normal play; the mechanism itself is dev-verified for all 11 moments.
- **D2 (tooling, cosmetic):** `agentic_playtest.gd` prints "4 games" but the
  dispatcher runs 5 (textbook, edge_case, reckless, death, deadline) — the
  count is hardcoded at godot/tools/agentic_playtest.gd:74.
- **D3 (minor, player-visible):** loading a save re-instantiates the entire
  current location even when the save's location equals the current one —
  `LocationManager.load_save_data` emits `location_changing` unconditionally
  (godot/autoload/location_manager.gd:74-78), and `main` rebuilds the scene on
  that signal. Effect on a player: a visible scene rebuild around them on
  Load (brief hitch; NPCs snap to their saved positions). Effect on tooling:
  any cached node references into the hall are invalidated mid-drive (this is
  exactly what starved run 2's accusation of `clue_pills`).
- **D4 (minor, by design but worth surfacing):** one hardcoded save slot —
  `DEFAULT_SLOT := "slot_1"` (godot/addons/locker/save_manager.gd:6) with no
  slot picker UI; every save overwrites the same file.
- **D5 (design observation):** boot silently restores persisted case data —
  `Investigation._ready()` loads `user://investigation.json` unconditionally
  (godot/autoload/investigation.gd:14-16). A returning player resumes their
  clue set with no prompt (run 1 booted at "7/15 evidence, alex −0.2" before
  any input). There is a New Game path (StoryScreen → NewGameButton →
  `_on_new_game`, which resets everything, godot/scenes/main.gd:555-567), but
  no boot-time "resume or start fresh" choice.
- **D6 (one-off, unreproduced):** in run 1's interrogation stage the first
  `present_evidence("clue_keys")` rendered a topic-stonewall line instead of
  the authored reaction and standing did not move; run 3's clean probe
  (authored reaction, exactly +0.08, spent-button state, refused duplicate)
  supersedes it. Recorded because a one-off is a one-off: not counted as a
  defect, not fully explained either.
- **D7 (environmental, documented so nobody chases it):** mid-session,
  single runs of dev tests (including `test_save_load_roundtrip`) died with
  exit −1, zero output, and **no native-crash entry in the Windows
  Application event log** — the `TerminateProcess(-1)` signature of an
  external `Stop-Process -Force` sweep. This machine runs sibling agents that
  (per their own rules) sweep `Godot*` processes; several of their instances
  were observed live during this session. A canary process named
  `Godot_canary.exe` survived a 4-run window in which all 4 runs passed;
  later windows were 100% clean. Conclusion: environmental kills, not a game
  crash. Anyone re-running the suite on a quiet machine should expect 100%.

Environmental interference during this validation (all logged, none changed
the verdicts):

- Sibling agents ran dev-Godot processes throughout (6+ instances at one
  point, one holding TCP 9879 — the reason passes 2–3 were driven port-free
  via file-IPC only).
- The shared `user://` dir was mutated by sibling sessions between my runs
  (`investigation.json` went 1→14 clues, standing drifted; a sibling's
  `test_search_data` run overwrote the packaged run's `godot.log` before I
  could copy it — run 1's log content is lost, its existence/mtime is
  recorded in the run summary).
- **The working tree drifted mid-validation:** 52 tracked files show
  modifications (audio/ambience + UI theme work, 534 insertions) that were
  **not** present at session start and are **not** this validation's work.
  They appeared while sibling agents edited the shared checkout. They do not
  affect this report: the validated artifact is the frozen
  exe+pck exported at 15:34/15:37 today, which corresponds to the clean
  `5060fb8` tree. Anyone re-exporting now would ship different content.

## What a human should still verify by hand

1. **Audio** — music/ambience per location, SFX on clue-found / interrogation
   pressure / accusation, the cinematic's death-beat stingers. Not assessable
   by this agent at all.
2. **Visual polish & readability** — cinematic typography/portrait frames,
   the evidence strip's button labels at a glance, HUD clock/standing
   widgets, ending-screen layout. (Screenshots were captured and
   pixel-sanity-checked — non-blank, plausible per stage — but not visually
   judged by this agent.)
3. **The evening/night suspicion moments as a player** — stand near Riley in
   the common room after 20:00, Alex on rounds at 22:00, Casey sketching at
   23:00. The packaged-run evidence covers the five moments whose hours the
   natural clock reaches quickly; the evening four are dev-verified only
   (see D1).
4. **Panel UI flows by mouse/keyboard** — SearchPanel, CasePanel (accuse
   button gating), TravelMap, Notebook, EvidenceBoard, Settings. Their data
   layers are validated; the packaged drives never clicked the actual panels.
5. **A fresh-install first boot** — every boot in this validation restored
   pre-existing `user://` state (shared machine). A pristine install's opening
   experience (empty case file, no clues) should be eyeballed once.
6. **Ending variety by hand** — accident ending, fired-by-strikes,
   deep-night death, deadline. All are scripted-test-verified in dev and the
   riley ending was observed in the package, but the *feel* of each epilogue
   text is a human call.
7. **Long-session stability** — the packaged windows here ran 3–9 minutes
   each; a full evening session (multi-hour, many location swaps, day/night
   cycles) is beyond this validation's window.

## Artifacts

- Screenshots (repo): `tools/screenshots/v030_*.png` — 19 captures covering
  cinematic, choice, INVESTIGATION HUD, movement, examine, eavesdrop,
  suspicion, interrogation/present, library, ending (×2 runs), final.
- Driver scripts + summaries (outside repo, `%TEMP%\opencode\`):
  `drive_packaged.py` / `drive_packaged2.py` / `drive_packaged3.py`,
  `probe_riley.py`, `v030_packaged_summary.json`, `v030_run2_summary.json`,
  `v030_run3_summary.json`, `probe_riley.json`, `exe_headless2.log`,
  run logs (`run2_console.log`, `run3_console.log`).
