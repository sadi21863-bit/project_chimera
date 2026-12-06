# Textures Directory

## Directory Structure
```
textures/
├── floors/              # Floor textures (wood, carpet, tile)
├── walls/               # Wall textures (paint, brick, wallpaper)
└── props/               # Prop textures (furniture, items)
```

## Import Guidelines

### Supported Formats
- **PNG** (preferred): Best quality, transparency support
- **JPG**: Good for photos, no transparency
- **EXR/HDR**: For environment maps (PBR)

### Import Settings
1. **Tileable Textures**:
   - Repeat: Enabled
   - Filter: Linear (smooth) or Nearest (pixel art)
   - Mipmaps: ON for 3D, OFF for 2D
   - Size: Power of 2 (256x256, 512x512, 1024x1024)

2. **PBR Textures**:
   - Albedo: sRGB color space
   - Normal: Linear color space
   - Roughness: Linear color space
   - Metallic: Linear color space
   - AO: Linear color space

### Naming Convention
```
[category]_[name]_[type].[format]
Examples:
- floor_wood_oak_albedo.png
- floor_wood_oak_normal.png
- floor_wood_oak_roughness.png
- wall_paint_white_albedo.png
```

### PBR Workflow
1. Import albedo (color) texture
2. Import normal map
3. Import roughness map
4. Import metallic map (if applicable)
5. Create `StandardMaterial3D` resource
6. Assign textures to material slots

### Tilemap Integration
1. Import tileset image
2. Create `TileSet` resource
3. Set tile size (32x32, 64x64, etc.)
4. Configure physics layers for collision
5. Add navigation layers for pathfinding

### Placement in Godot
1. Use `MeshInstance3D` with `StandardMaterial3D` for 3D
2. Use `TileMapLayer` for 2D tilemaps
3. Use `Sprite2D` for textured sprites
4. Use `CSGBox3D` with materials for prototyping

## Sources
- Kenney: https://kenney.nl (CC0)
- Polyhaven: https://polyhaven.com (CC0)
- ambientCG: https://ambientcg.com (CC0)
- TextureCan: https://texturecan.com (free)
