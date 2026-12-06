# Blender Godot MCP Setup Guide

## Overview

The Blender Godot MCP addon connects Blender to an MCP client (like Claude Code) via a TCP socket, enabling programmatic control of Blender for Godot game development workflows.

## Prerequisites

- **Blender** 3.0 or later
- **Python** 3.10+ (same Python that ships with Blender or your system Python)
- **MCP package** for the server

## 1. Install the MCP Python Package

```bash
pip install mcp
```

## 2. Install the Blender Addon

1. Open Blender
2. Go to **Edit > Preferences > Add-ons**
3. Click **Install from Disk...**
4. Navigate to and select:
   ```
   C:\Users\aditya\Desktop\project-chimera\tools\mcp\blender_godot_addon.py
   ```
5. Click **Install Add-on**
6. In the Add-ons list, search for **"Godot Pipeline MCP"**
7. Check the checkbox to enable it

## 3. Start the MCP Server in Blender

1. In Blender, open the **Sidebar** in the 3D Viewport (press `N`)
2. Click the **"Godot MCP"** tab
3. Click **"Start MCP Server"**
4. The status should show **"Running"** on port **9877**

## 4. Add to .mcp.json

Add this entry to your `.mcp.json` (already done for this project):

```json
{
  "blender-godot": {
    "command": "python",
    "args": ["tools/mcp/blender_godot_server.py"],
    "env": {}
  }
}
```

## 5. Available Tools

| Tool | Description |
|------|-------------|
| `blender_check_connection` | Check if Blender is reachable |
| `blender_get_scene_info` | Get full scene overview |
| `blender_list_objects` | List objects (optional type filter) |
| `blender_get_object_info` | Get detailed object info |
| `blender_create_object` | Create primitive (CUBE, SPHERE, etc.) |
| `blender_delete_object` | Delete an object |
| `blender_set_transform` | Set location/rotation/scale |
| `blender_set_name` | Rename an object |
| `blender_list_materials` | List all materials |
| `blender_create_material` | Create a new material |
| `blender_assign_material` | Assign material to object |
| `blender_set_material_color` | Set base color on Principled BSDF |
| `blender_set_material_pbr` | Set PBR properties (metallic, roughness, etc.) |
| `blender_create_armature` | Create armature/skeleton |
| `blender_list_actions` | List animation actions |
| `blender_set_keyframe` | Insert a keyframe |
| `blender_export_gltf` | Export scene as GLB/GLTF for Godot |
| `blender_export_selected_gltf` | Export selection as GLB/GLTF |
| `blender_set_godot_custom_properties` | Set Godot node metadata |
| `blender_execute_python` | Execute arbitrary Python in Blender |
| `blender_set_render_settings` | Configure render settings |

## Troubleshooting

### Connection refused errors
- Ensure the Blender addon is enabled and the MCP server is started (click "Start MCP Server" in the sidebar panel)
- Check that port 9877 is not blocked by a firewall
- Verify no other process is using port 9877

### Addon not appearing in Blender
- Make sure you're using Blender 3.0+
- Check Blender's console for import errors
- Try restarting Blender after installation

### MCP server crashes
- Check that the `mcp` package is installed: `pip install mcp`
- Ensure Python version is 3.10+
- Check the server terminal output for error messages

### Commands timeout
- Complex operations may take time; the default timeout is 30 seconds
- The `execute_python` tool can run long scripts - be patient
- For very large scenes, try exporting selected objects instead of the full scene

### Port conflicts
- The addon uses port 9877 by default. If you need a different port, edit `PORT` in both `blender_godot_addon.py` and `blender_godot_server.py`
