# Project Chimera — Consolidated Build

This archive is the canonical cumulative snapshot of the work completed in this session.

## Included work

### Foundation / repair
- Restored missing project autoloads and fallback UI/location dependencies.
- Restored missing location scenes and optional resources needed by the project snapshot.
- Added `SFXHelper` and other runtime-safe fallback systems.

### Blender / assets
- Reusable low-poly GLB dorm/environment props.
- Blender source generator at `tools/blender/generate_chimera_assets.py`.
- Isometric 2D renders used by the current 2D game presentation.
- Room-specific prop dressing and environmental storytelling.

### Investigation presentation
- Visible investigation hotspots.
- Evidence-state markers after discovery.
- Investigation HUD with location, clock, evidence count, case-ready state and controls.
- Suspect identity badges, activity labels, shadows and accent colors.

### Character / dialogue
- Suspect portrait assets for all named suspects.
- Authored dialogue card before interrogation.
- Existing interrogation system remains the underlying interaction system.
- Subtle stationary NPC idle presentation.

### Interrogation / accusation
- Enhanced interrogation presentation.
- Evidence drawer for presenting clues.
- Evidence response/rapport feedback.
- Accusation reveal step before committing the accusation.

### Audio / cinematic feel
- Location ambience profiles.
- Footstep assets and cues.
- Evidence/interrogation/accusation/ending cues.
- Fade transitions, camera movement/zoom polish and visual feedback.

## Validation
The build was statically audited for project resource references. Only optional development/tooling references and optional local-model paths remain unresolved (`export_presets.cfg`, MCP default shader/theme templates, `qa/captures/`, and optional GGUF files).

A live Godot runtime test was not possible in this environment because the Godot executable is unavailable here. The project should therefore be opened in Godot 4.7 for the runtime pass described in the QA checklist.

## Runtime QA checklist
1. Import/open `godot/project.godot` in Godot 4.7.
2. Run the main scene.
3. Start a new case and confirm opening cinematic/title flow.
4. Move between dorm locations and confirm fade + ambience transitions.
5. Search several visible hotspots and verify clue toast/markers.
6. Talk to each suspect and verify portrait card -> interrogation.
7. Present evidence and verify rapport/response UI.
8. Unlock accusations, enter the accusation reveal screen, confirm/cancel it.
9. Trigger at least one accepted and one rejected accusation.
10. Test save/load and restart the case.
