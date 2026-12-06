# Project Chimera — Tool Suite

## System Requirements

### Your PC Specs
- **CPU**: AMD A9-9420 (2 cores)
- **RAM**: 7.5 GB
- **GPU**: AMD Radeon R5 M330 (2GB VRAM) + R5 Graphics (integrated)
- **OS**: Windows 10 Home
- **Disk**: 662 GB free

### Tool Compatibility

| Tool | Status | Notes |
|------|--------|-------|
| **Godot 4.7** | ✅ Works | Game engine, runs fine |
| **Tiled** 1.12.2 | ✅ Works | Level design, CPU only |
| **Audacity** 3.7.8 | ✅ Works | Audio editing, CPU only |
| **Blender** 5.1 | ✅ Works | 3D modeling (CPU render, use SheepIt for GPU render) |
| **Summer Engine** | ⚠️ Slow | Local LLM on CPU, usable but slow |
| **Pixelorama** | ✅ Works | Pixel art |
| **Chimera Hub** | ✅ Works | All native tools |
| **ComfyUI** | ❌ Skip | Needs 6GB+ VRAM GPU |
| **Modly** | ❌ Skip | Needs 6GB+ VRAM GPU |

## Installed Tools

### Level Design
- **Tiled** 1.12.2 — `C:\Program Files\Tiled\tiled.exe`
- **tiled-mcp** — MCP server for Tiled maps

### Audio
- **Audacity** 3.7.8 — `C:\Program Files\Audacity\audacity.exe`
- **audacity-mcp** — 144 tools via named pipes (mod-script-pipe enabled)

### 3D Modeling
- **Blender** 5.1 — `C:\Program Files\Blender Foundation\Blender 5.1\blender.exe`
- **blender-mcp** — Official Blender MCP (port 9876)
- **SheepIt** — Free distributed render farm (see below)

### Pixel Art
- **Pixelorama** — `C:\Users\aditya\Desktop\pixelorama\Pixelorama.exe`

### AI (CPU)
- **Summer Engine** — `C:\Users\aditya\AppData\Local\SummerEngine\current\Summer.exe`
  - Local Llama 3.1 8B, slow on CPU but works

### Game Engine
- **Godot 4.7** — `C:\Users\aditya\Desktop\Godot_v4.7-stable_win64_console.exe`
- **godot-mcp** — Editor integration (port 6505)

## Free Render Farm — SheepIt

**Website**: https://www.sheepit-renderfarm.com

SheepIt is a free, community-driven distributed render farm. You render other people's frames to earn points, then use points to have the community render your project.

### How to Use
1. Go to https://www.sheepit-renderfarm.com
2. Create a free account
3. Upload your .blend file
4. Choose render settings (resolution, frames, etc.)
5. Submit — community computers render your frames
6. Download the finished animation/video

### Earning Points
- Run the SheepIt client on your PC to render others' frames
- Earn points based on render time contributed
- Spend points to queue your own renders
- More points = faster priority

### Limits (Free Tier)
- Max 1000 frames per project
- Max 4GB upload size
- Max 20 concurrent projects in the farm
- No commercial use

## Google Colab (Alternative)

Run Blender in the cloud for free via Google Colab:

### Setup
1. Go to https://colab.research.google.com
2. Create a new notebook
3. Run these commands in a cell:

```python
!pip install bpy
import bpy
bpy.ops.wm.open_mainfile(filepath="/content/your_file.blend")
bpy.ops.render.render(write_still=True)
```

### Limits
- Free tier: T4 GPU (16GB VRAM), 12GB RAM
- Runtime: 12 hours max
- Sessions disconnect after inactivity
- Not ideal for large projects

## MCP Server Configuration

### .mcp.json
```json
{
  "mcpServers": {
    "chimera-hub": {
      "command": "node",
      "args": ["tools/mcp/chimera-hub/index.js"]
    },
    "godot-mcp": {
      "command": "node",
      "args": ["tools/godot-mcp/server/build/index.js"]
    },
    "audacity-mcp": {
      "command": "python",
      "args": ["-m", "audacity_mcp"]
    },
    "tiled-mcp": {
      "command": "node",
      "args": ["tools/mcp/node_modules/tiled-mcp/dist/index.js"]
    },
    "blender-godot": {
      "command": "python",
      "args": ["tools/mcp/blender_godot_server.py"]
    }
  }
}
```

### Chimera Hub (30 tools)
- 16 native game data tools
- 5 Summer Engine proxy tools
- 5 proxied MCP servers (godot, blender, tiled, audacity, pixelorama)
- 3 pipeline workflows

## Adding New Tools

To add a new tool to the hub:
1. Install the tool
2. If it has an MCP server, add it to `PROXIES` in `tools/mcp/chimera-hub/tools/proxy.js`
3. If it needs a pipeline, add to `registerProxyTools()`
4. Update `.mcp.json` if it's a standalone server

## GPU Upgrade Path

If you upgrade to a better GPU later:
- **Minimum**: NVIDIA GTX 1660 (6GB) or AMD RX 5600 XT (6GB)
- **Recommended**: NVIDIA RTX 3060 (12GB) or AMD RX 6700 XT (12GB)
- **Best**: NVIDIA RTX 4070+ (12GB+)

With a better GPU you can add:
- ComfyUI (AI image/3D generation)
- Modly (AI image-to-3D)
- Blender GPU rendering
