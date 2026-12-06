# 2D Assets Directory

## Directory Structure
```
2d/
├── detective_items/     # Evidence items, clues, detective tools
├── interior/            # Interior tilesets, furniture sprites
├── characters/          # Character sprites (move to existing characters/ if needed)
└── ui/                  # UI elements, icons, buttons
```

## Import Guidelines

### Supported Formats
- **PNG** (preferred): Best quality, transparency support
- **JPG**: For photos, no transparency
- **WebP**: Good compression, transparency support

### Import Settings
1. **Filter**: 
   - Pixel art: Nearest neighbor (no smoothing)
   - High-res art: Linear filtering
2. **Mipmaps**: OFF for pixel art, ON for 3D textures
3. **Repeat**: Disabled for sprites, enabled for tilesets
4. **Animation**: Import as spritesheet if applicable

### Naming Convention
```
[type]_[name]_[variant].[format]
Examples:
- evidence_bloodstain_01.png
- furniture_desk_wood_01.png
- character_detective_walk_down_01.png
```

### Tileset Import
1. Import tileset image
2. Create `TileSet` resource
3. Set tile size (32x32 for pixel art)
4. Configure autotile if needed
5. Create `TileMapLayer` nodes for placement

### Spritesheet Import
1. Import spritesheet image
2. Create `SpriteFrames` resource
3. Add animations with frame ranges
4. Use `AnimatedSprite2D` for playback

### Placement in Godot
1. Use `Sprite2D` for single images
2. Use `AnimatedSprite2D` for animations
3. Use `TileMapLayer` for tile-based levels
4. Use `CanvasGroup` for layered UI

## Sources
- itch.io: https://itch.io (free game assets)
- Kenney: https://kenney.nl (CC0)
- OpenGameArt: https://opengameart.org
- Game-icons.net: https://game-icons.net (CC-BY)
