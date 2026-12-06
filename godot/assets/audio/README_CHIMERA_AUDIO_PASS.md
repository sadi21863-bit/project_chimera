# Chimera Audio Pass

This pass adds three small seamless ambient loops generated for the project:

- `ambient_dorm_loop.wav` — soft indoor hum for dorm/interior spaces
- `ambient_server_loop.wav` — deeper machine hum for the server room
- `ambient_outdoor_loop.wav` — quiet wind/noise bed for outdoor spaces

`autoload/music_manager.gd` chooses the ambience profile when the player changes locations.

Short interaction stingers and footsteps remain handled by `scripts/audio/sfx_helper.gd` so the game has a procedural fallback even if an imported audio asset is unavailable.
