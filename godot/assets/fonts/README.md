# Fonts Directory

## Import Guidelines

### Supported Formats
- **TTF** (TrueType): Most common, good compatibility
- **OTF** (OpenType): Advanced features, good compatibility
- **WOFF** (Web Open Font Format): Web-optimized, good for HTML5 exports

### Import Settings
1. **Pixel Fonts**:
   - Antialiasing: None
   - Hinting: None
   - Subpixel positioning: OFF
   - Filter: Nearest

2. **UI Fonts**:
   - Antialiasing: Grayscale
   - Hinting: Auto
   - Subpixel positioning: ON
   - Filter: Linear

3. **Body Text Fonts**:
   - Antialiasing: Grayscale
   - Hinting: Full
   - Subpixel positioning: ON
   - Filter: Linear

### Naming Convention
```
[category]_[name]_[weight].[format]
Examples:
- ui_pixel_bookxel_regular.ttf
- ui_clean_inter_regular.otf
- body_serif_lora_regular.woff
```

### Font Variants
Create font variants for different weights:
```
- Regular (400)
- Medium (500)
- Bold (700)
- Italic (400i)
- Bold Italic (700i)
```

### Placement in Godot
1. Import font file
2. Create `FontFile` resource
3. Set font sizes and variations
4. Use in `Label`, `RichTextLabel`, `Button`, etc.

### Theme Integration
1. Create `Theme` resource
2. Set default font
3. Configure font sizes for different node types
4. Apply theme to root node or specific containers

## Recommended Fonts for Project Chimera

### Pixel Fonts (Detective Mystery)
- **Bookxel**: https://howyoudoing.itch.io/bookxel (free)
- **Kenney Pixel**: https://kenney.nl (CC0)
- **Press Start 2P**: https://fonts.google.com/specimen/Press+Start+2P (free)

### UI Fonts (Clean, Readable)
- **Inter**: https://fonts.google.com/specimen/Inter (free)
- **Roboto**: https://fonts.google.com/specimen/Roboto (free)
- **Open Sans**: https://fonts.google.com/specimen/Open+Sans (free)

### Body Text Fonts (Serif for Documents)
- **Lora**: https://fonts.google.com/specimen/Lora (free)
- **Merriweather**: https://fonts.google.com/specimen/Merriweather (free)
- **Source Serif Pro**: https://fonts.google.com/specimen/Source+Serif+Pro (free)

## Status and next step (2026-12-06)

**No font file exists anywhere in this repo** (full-tree scan for
.ttf/.otf/.fnt/.woff/.woff2 — the Kenney packs present under `assets/2d/` are
sprite packs; the Kenney *UI* pack that ships fonts was never downloaded, see
`tools/build_ui_theme.gd`'s header comment). Until one is added, the UI runs on
the engine's default font with a deliberate type scale built into
`resources/theme/detective_theme.tres` (body 16 / Header 20 / Small 13 /
Button 16, documented in `resources/theme/README.md`). A font file is the one
remaining piece of the typography work — it cannot be fabricated in-repo.

### Candidates (open-licensed, 1920s archival-detective look)

1. **EB Garamond** (SIL OFL, Georg Duffner — fonts.google.com/specimen/EB+Garamond)
   classical book serif, highly readable at 16 px; the natural body/dialogue face.
2. **Special Elite** (OFL, Brian Kent — fonts.google.com/specimen/Special+Elite)
   typewriter texture; ideal for case-file accents (evidence board, notebook cards).
3. **IM Fell English** (SIL OFL, Igino Marini — fonts.google.com/specimen/IM+Fell+English)
   digitized 17th-century type; maximum old-document character for headings.

The **Kenney UI Pack** (CC0, kenney.nl) is also a consistent option since this
repo already draws on Kenney packs — it ships `kenvector_future.ttf` and
`Kenney Mini.ttf` for a game-UI look rather than an archival one.

### Exact integration once a font is in this folder

1. Drop the file here following the naming convention above, e.g.
   `body_serif_ebgaramond_regular.ttf`.
2. In `godot/resources/theme/detective_theme.tres`, add one line after the
   `[gd_resource]` header:

   ```
   [ext_resource type="FontFile" path="res://assets/fonts/body_serif_ebgaramond_regular.ttf" id="1"]
   ```

   and one line at the top of the `[resource]` section:

   ```
   default_font = ExtResource("1")
   ```

   Godot imports the .ttf automatically on next editor open; the whole scale
   (16/20/13) then renders in the new face with no per-scene changes. Optional
   refinement: a second FontFile for `Header`-type items via
   `Header/fonts/font = ExtResource("2")`.

## Sources
- Google Fonts: https://fonts.google.com (OFL)
- Kenney: https://kenney.nl (CC0)
- itch.io: https://itch.io (various licenses)
