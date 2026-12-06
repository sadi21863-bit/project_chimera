# Chimera Hub MCP Server

Unified gateway to all Project Chimera tools via a single MCP connection.

## Architecture

```
Chimera Hub MCP Server (port 8888)
│
├── Chimera-native tools (locations, NPCs, clues, endings, SFX)
├── Summer Engine proxy (local LLM, no API keys)
│
├── Proxied MCPs:
│   ├── godot-mcp (port 6505) — Godot editor
│   ├── blender-mcp (port 9876) — Blender 3D
│   ├── tiled-mcp (port 8080) — Tiled maps
│   ├── audacity-mcp (port 8000) — Audacity audio
│   ├── blockbench-mcp (port 3000) — Blockbench models
│   └── pixelorama-mcp (port 9877) — Pixelorama pixel art
│
└── Pipeline tools (multi-step workflows)
```

## Quick Start

```bash
cd tools/mcp/chimera-hub
npm install
npm start          # stdio mode (for Claude/Cursor)
npm run dev        # watch mode for development
```

## Available Tools

### Chimera-Native (always available)
| Tool | Description |
|------|-------------|
| `chimera_get_locations` | List all game locations |
| `chimera_add_search_point` | Add search point to location |
| `chimera_get_search_points` | List search points (filterable) |
| `chimera_get_npcs` | List all NPCs with roles |
| `chimera_get_relationships` | Get NPC relationship data |
| `chimera_get_clues` | List clues and evidence |
| `chimera_get_endings` | List all endings |
| `chimera_get_gossip` | List gossip conversations |
| `chimera_get_suspicion_moments` | List suspicion triggers |
| `chimera_project_info` | Project overview |
| `chimera_get_sfx_data` | Get SFX configurations |
| `chimera_add_sfx` | Add new SFX |
| `chimera_read_file` | Read any project file |
| `chimera_write_file` | Write any project file |
| `chimera_list_files` | List files in directory |

### Summer Engine (needs running)
| Tool | Description |
|------|-------------|
| `summer_generate_scene` | Generate scene from description |
| `summer_generate_script` | Generate GDScript from description |
| `summer_generate_texture` | Generate texture from description |
| `summer_chat` | Chat with local AI |
| `summer_status` | Check Summer Engine status |

### Proxied MCPs (needs running)
| Tool | Description |
|------|-------------|
| `proxy_godot` | Call any godot-mcp tool |
| `proxy_blender` | Call any blender-mcp tool |
| `proxy_tiled` | Call any tiled-mcp tool |
| `proxy_audacity` | Call any audacity-mcp tool |
| `proxy_blockbench` | Call any blockbench-mcp tool |
| `proxy_pixelorama` | Call any pixelorama-mcp tool |
| `proxy_status` | Check all proxy status |

### Pipeline Tools (multi-step)
| Tool | Description |
|------|-------------|
| `pipeline_import_tiled_to_godot` | Tiled → Godot scene |
| `pipeline_export_godot_to_blender` | Godot → Blender |
| `pipeline_process_audio` | Audacity audio pipeline |

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `CHIMERA_ROOT` | `C:/Users/aditya/Desktop/project-chimera/godot` | Project root |
| `GODOT_MCP_PORT` | `6505` | Godot MCP port |
| `BLENDER_MCP_PORT` | `9876` | Blender MCP port |
| `TILED_MCP_PORT` | `8080` | Tiled MCP port |
| `AUDACITY_MCP_PORT` | `8000` | Audacity MCP port |
| `BLOCKBENCH_MCP_PORT` | `3000` | Blockbench MCP port |
| `PIXELORAMA_MCP_PORT` | `9877` | Pixelorama MCP port |
| `SUMMER_ENGINE_URL` | `http://localhost:3001` | Summer Engine URL |

## Adding New Tools

1. Create a new file in `tools/` (e.g., `tools/mytool.js`)
2. Export a `registerXxxTools(server)` function
3. Import and call it in `index.js`

## Adding New Proxies

1. Add the proxy config to `PROXIES` in `tools/proxy.js`
2. The hub auto-registers `proxy_<name>` tool for it
