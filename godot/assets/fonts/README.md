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

## Sources
- Google Fonts: https://fonts.google.com (OFL)
- Kenney: https://kenney.nl (CC0)
- itch.io: https://itch.io (various licenses)
