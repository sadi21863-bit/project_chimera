# 3D Assets Directory

## Directory Structure
```
3d/
├── detective_office/    # Detective office furniture, props, evidence boards
├── crime_scene/         # Crime scene markers, tape, forensic props
├── dormitory/           # Dorm room furniture, hallway items
└── furniture/           # General furniture (desks, chairs, shelves)
```

## Import Guidelines

### Supported Formats
- **GLTF/GLB** (preferred): Best compatibility, PBR materials, animations
- **FBX**: Good support, may need conversion
- **OBJ**: Static meshes only, no animations
- **Blend**: Requires Blender installed

### Import Settings
1. **Meshes**: Generate meshes = ON
2. **Materials**: Generate materials = ON
3. **Textures**: Import textures = ON
4. **Animations**: Import animations = ON (if applicable)

### Naming Convention
```
[category]_[name]_[variant].[format]
Examples:
- detective_desk_01.glb
- crime_marker_red_01.fbx
- dorm_bed_single_01.obj
```

### Placement in Godot
1. Place imported scenes in appropriate subdirectory
2. Create `.tscn` wrapper scenes for gameplay use
3. Use `MeshInstance3D` for static props
4. Use `RigidBody3D` or `StaticBody3D` for collidable objects

### Performance Notes
- Use LOD (Level of Detail) for complex meshes
- Merge static meshes where possible
- Use `MeshLibrary` for grid-based placement
- Consider `GridMap` for tile-based 3D levels

## Sources
- CGTrader: https://www.cgtrader.com
- Sketchfab: https://sketchfab.com
- itch.io: https://itch.io
- Kenney: https://kenney.nl (CC0)
