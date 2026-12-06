#!/usr/bin/env python3
"""
Generate Godot 4 .tscn dorm room scene files and a room_mapping.gd for MCP integration.

Usage:
    uv run tools/generate_dorm_scenes.py

Output:
    godot/scenes/dorm/{room_id}.tscn  - One scene per room
    godot/scripts/dorm/room_mapping.gd - Search point registry for MCP
"""

import base64
import os
import struct
from pathlib import Path

# ── Project paths ──────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCENES_DIR = PROJECT_ROOT / "godot" / "scenes" / "dorm"
SCRIPTS_DIR = PROJECT_ROOT / "godot" / "scripts" / "dorm"
TILESET_PATH = "res://resources/tilesets/floor.tres"
DOOR_SCRIPT = "res://scripts/player/door_trigger.gd"
SEARCH_SCRIPT = "res://scripts/player/search_point.gd"

TILE_SIZE = 16

# ── Suspect data ──────────────────────────────────────────────────────────
SUSPECTS = [
    {"id": "bedroom_1", "name": "Alex",    "display": "Alex's Room"},
    {"id": "bedroom_2", "name": "Jordan",  "display": "Jordan's Room"},
    {"id": "bedroom_3", "name": "Sam",     "display": "Sam's Room"},
    {"id": "bedroom_4", "name": "Riley",   "display": "Riley's Room"},
    {"id": "bedroom_5", "name": "Morgan",  "display": "Morgan's Room"},
    {"id": "bedroom_6", "name": "Casey",   "display": "Casey's Room"},
]

# ── Tile map data encoder ─────────────────────────────────────────────────
def encode_tile_map_data(cells: list[tuple[int, int, int, int, int, int]]) -> str:
    """Encode cells into Godot 4 TileMapLayer tile_map_data (PackedByteArray).

    Format (little-endian):
        2-byte version (uint16, always 0)
        + 12 bytes per cell:
            int16   cell_x
            int16   cell_y
            uint16  source_id
            uint16  atlas_x
            uint16  atlas_y
            uint16  alternative_tile
    """
    data = struct.pack("<H", 0)  # version 0
    for x, y, src, ax, ay, alt in cells:
        data += struct.pack("<hhHHHH", x, y, src, ax, ay, alt)
    b64 = base64.b64encode(data).decode("ascii")
    return f'PackedByteArray("{b64}")'


def make_floor_cells(width: int, height: int) -> list[tuple[int, int, int, int, int, int]]:
    """Generate tile cells for a solid floor (source 0, atlas 0,0, alt 0)."""
    cells = []
    for y in range(height):
        for x in range(width):
            cells.append((x, y, 0, 0, 0, 0))
    return cells


# ── Room definitions ──────────────────────────────────────────────────────
# Each room: (room_id, display_name, width_tiles, height_tiles, doors, furniture, search_points)

def _bedroom_furniture(suspect_name: str) -> list[dict]:
    """Return furniture list for a bedroom (in pixel coords relative to room origin)."""
    return [
        {"name": "Bed",     "x": 24,  "y": 24,  "w": 48, "h": 32, "color": "0.6, 0.4, 0.3"},
        {"name": "Desk",    "x": 120, "y": 24,  "w": 40, "h": 24, "color": "0.5, 0.4, 0.3"},
        {"name": "Chair",   "x": 136, "y": 56,  "w": 16, "h": 16, "color": "0.4, 0.3, 0.2"},
        {"name": "Bookcase","x": 24,  "y": 80,  "w": 32, "h": 48, "color": "0.45, 0.35, 0.25"},
        {"name": "Dresser", "x": 120, "y": 100, "w": 40, "h": 32, "color": "0.5, 0.45, 0.4"},
    ]


def _bedroom_search_points(suspect_name: str) -> list[dict]:
    """Search points matching search_data.gd point_ids per bedroom."""
    # Map suspect names to their specific search point IDs from search_data.gd
    # Correct mapping: bedroom_1=Alex, bedroom_2=Jordan, bedroom_3=Sam, bedroom_4=Riley, bedroom_5=Morgan, bedroom_6=Casey
    suspect_search_map = {
        "Alex": [
            {"name": "Desk", "point_id": "bedroom_1_desk", "label": "Alex's desk", "x": 140, "y": 40},
        ],
        "Jordan": [
            {"name": "Dresser", "point_id": "jordan_dresser", "label": "Jordan's dresser", "x": 120, "y": 100},
            {"name": "Costume Trunk", "point_id": "jordan_costume_trunk", "label": "the trunk under Jordan's bed", "x": 48, "y": 72},
            {"name": "Mirror", "point_id": "bedroom_2_mirror", "label": "Jordan's mirror", "x": 140, "y": 40},
        ],
        "Sam": [
            {"name": "Nightstand", "point_id": "sam_nightstand", "label": "Sam's nightstand", "x": 48, "y": 72},
            {"name": "Desk", "point_id": "bedroom_3_desk", "label": "Sam's desk", "x": 140, "y": 40},
        ],
        "Riley": [
            {"name": "Bed", "point_id": "bedroom_4_bed", "label": "Riley's bed", "x": 48, "y": 40},
            {"name": "Closet", "point_id": "riley_closet", "label": "Riley's closet", "x": 140, "y": 104},
        ],
        "Morgan": [
            {"name": "Desk", "point_id": "morgan_desk", "label": "Morgan's desk", "x": 48, "y": 104},
            {"name": "Window", "point_id": "bedroom_5_window", "label": "Morgan's window", "x": 140, "y": 40},
        ],
        "Casey": [
            {"name": "Shelf", "point_id": "casey_shelf", "label": "Casey's shelf", "x": 40, "y": 104},
            {"name": "Easel", "point_id": "bedroom_6_easel", "label": "Casey's easel", "x": 140, "y": 40},
        ],
    }
    return suspect_search_map.get(suspect_name, [])


def _common_room_furniture() -> list[dict]:
    return [
        {"name": "Couch1",      "x": 24,  "y": 24,  "w": 64, "h": 32, "color": "0.5, 0.3, 0.2"},
        {"name": "Couch2",      "x": 24,  "y": 160, "w": 64, "h": 32, "color": "0.5, 0.3, 0.2"},
        {"name": "CoffeeTable", "x": 56,  "y": 80,  "w": 48, "h": 24, "color": "0.4, 0.35, 0.3"},
        {"name": "TVStand",     "x": 240, "y": 24,  "w": 48, "h": 32, "color": "0.2, 0.2, 0.2"},
        {"name": "Bookcase",    "x": 280, "y": 100, "w": 32, "h": 48, "color": "0.45, 0.35, 0.25"},
        {"name": "Lamp1",       "x": 16,  "y": 16,  "w": 16, "h": 16, "color": "0.8, 0.7, 0.3"},
        {"name": "Lamp2",       "x": 296, "y": 16,  "w": 16, "h": 16, "color": "0.8, 0.7, 0.3"},
        {"name": "NoticeBoard", "x": 160, "y": 8,   "w": 48, "h": 8,  "color": "0.6, 0.5, 0.3"},
    ]


def _common_room_search_points() -> list[dict]:
    """Search points matching search_data.gd point_ids for common room."""
    return [
        {"name": "Couch", "point_id": "common_room_couch", "label": "the common room couch", "x": 56, "y": 40},
    ]


def _kitchen_furniture() -> list[dict]:
    return [
        {"name": "Counter",  "x": 24,  "y": 24,  "w": 64, "h": 24, "color": "0.6, 0.6, 0.6"},
        {"name": "Stove",    "x": 96,  "y": 24,  "w": 32, "h": 32, "color": "0.3, 0.3, 0.3"},
        {"name": "Fridge",   "x": 176, "y": 24,  "w": 32, "h": 48, "color": "0.8, 0.8, 0.8"},
        {"name": "Table",    "x": 24,  "y": 80,  "w": 48, "h": 32, "color": "0.5, 0.4, 0.3"},
        {"name": "Chair1",   "x": 80,  "y": 80,  "w": 16, "h": 16, "color": "0.4, 0.3, 0.2"},
        {"name": "Chair2",   "x": 80,  "y": 104, "w": 16, "h": 16, "color": "0.4, 0.3, 0.2"},
        {"name": "Sink",     "x": 56,  "y": 24,  "w": 24, "h": 24, "color": "0.7, 0.7, 0.75"},
    ]


def _kitchen_search_points() -> list[dict]:
    """Search points matching search_data.gd point_ids for kitchen."""
    return [
        {"name": "Counter", "point_id": "kitchen_counter", "label": "the kitchen counter", "x": 56, "y": 40},
    ]


def _hallway_furniture() -> list[dict]:
    return [
        {"name": "Locker1", "x": 24,  "y": 8,   "w": 32, "h": 48, "color": "0.4, 0.45, 0.5"},
        {"name": "Locker2", "x": 64,  "y": 8,   "w": 32, "h": 48, "color": "0.4, 0.45, 0.5"},
        {"name": "Locker3", "x": 104, "y": 8,   "w": 32, "h": 48, "color": "0.4, 0.45, 0.5"},
        {"name": "Locker4", "x": 144, "y": 8,   "w": 32, "h": 48, "color": "0.4, 0.45, 0.5"},
        {"name": "NoticeBoard", "x": 240, "y": 8, "w": 48, "h": 8, "color": "0.6, 0.5, 0.3"},
        {"name": "Plant1",  "x": 320, "y": 16,  "w": 16, "h": 24, "color": "0.2, 0.6, 0.3"},
        {"name": "Plant2",  "x": 352, "y": 16,  "w": 16, "h": 24, "color": "0.2, 0.6, 0.3"},
    ]


def _hallway_search_points() -> list[dict]:
    """Search points matching search_data.gd point_ids for hallway."""
    return [
        {"name": "Notice Board", "point_id": "hall_board", "label": "the noticeboard", "x": 264, "y": 24},
        {"name": "Vending Machine", "point_id": "hallway_vending", "label": "the vending machine", "x": 328, "y": 32},
        {"name": "Stairs", "point_id": "hallway_stairs", "label": "the staircase", "x": 200, "y": 80},
        {"name": "Entrance", "point_id": "dorm_entrance", "label": "the entrance noticeboard", "x": 120, "y": 24},
    ]


# ── Room layout table ─────────────────────────────────────────────────────
ROOMS = []

for s in SUSPECTS:
    ROOMS.append({
        "id": s["id"],
        "display": s["display"],
        "name": s["name"],
        "width": 12,
        "height": 10,
        "type": "bedroom",
        "doors": [
            {"name": "ExitDoor", "x": 96, "y": 152, "dest": "dorm", "label": "the hallway"},
        ],
        "furniture": _bedroom_furniture(s["name"]),
        "search_points": _bedroom_search_points(s["name"]),
        "spawn": (96, 80),
        "modulate": "1, 0.95, 0.9, 1",
    })

ROOMS.append({
    "id": "common_room",
    "display": "Common Room",
    "name": "CommonRoom",
    "width": 20,
    "height": 14,
    "type": "common_room",
    "doors": [
        {"name": "DoorToHallway", "x": 160, "y": 216, "dest": "hallway", "label": "the hallway"},
    ],
    "furniture": _common_room_furniture(),
    "search_points": _common_room_search_points(),
    "spawn": (160, 120),
    "modulate": "1, 1, 1, 1",
})

ROOMS.append({
    "id": "kitchen",
    "display": "Kitchen",
    "name": "Kitchen",
    "width": 14,
    "height": 10,
    "type": "kitchen",
    "doors": [
        {"name": "DoorToHallway", "x": 112, "y": 152, "dest": "hallway", "label": "the hallway"},
    ],
    "furniture": _kitchen_furniture(),
    "search_points": _kitchen_search_points(),
    "spawn": (112, 104),
    "modulate": "1, 1, 0.95, 1",
})

ROOMS.append({
    "id": "hallway",
    "display": "Hallway",
    "name": "Hallway",
    "width": 24,
    "height": 6,
    "type": "hallway",
    "doors": [
        {"name": "DoorToCommon",  "x": 48,  "y": 80, "dest": "common_room", "label": "the common room"},
        {"name": "DoorToKitchen", "x": 336, "y": 80, "dest": "kitchen",     "label": "the kitchen"},
    ],
    "furniture": _hallway_furniture(),
    "search_points": _hallway_search_points(),
    "spawn": (192, 48),
    "modulate": "0.95, 0.95, 0.9, 1",
})

# Bathroom - separate LocationManager location (was malformed stub)
def _bathroom_furniture() -> list[dict]:
    return [
        {"name": "Sink",   "x": 60,  "y": 30,  "w": 32, "h": 24, "color": "0.7, 0.7, 0.75"},
        {"name": "Mirror", "x": 60,  "y": 10,  "w": 32, "h": 16, "color": "0.8, 0.85, 0.9"},
        {"name": "Cabinet","x": 150, "y": 110, "w": 32, "h": 24, "color": "0.6, 0.6, 0.65"},
    ]

def _bathroom_search_points() -> list[dict]:
    return [
        {"name": "MedicineCabinet", "point_id": "bathroom_cabinet", "label": "the medicine cabinet", "x": 150, "y": 125},
    ]

ROOMS.append({
    "id": "bathroom",
    "display": "Bathroom",
    "name": "Bathroom",
    "width": 14,
    "height": 10,
    "type": "bathroom",
    "doors": [
        {"name": "ExitDoor", "x": 112, "y": 152, "dest": "dorm", "label": "the dorm"},
    ],
    "furniture": _bathroom_furniture(),
    "search_points": _bathroom_search_points(),
    "spawn": (112, 80),
    "modulate": "0.85, 0.9, 0.95, 1",
})

# Daniel's room — the victim's locked room (hall-side LockedDoorTrigger gates entry).
# Larger than suspect bedrooms; holds the 3 lore-only daniel_* SearchData points.
def _daniel_furniture() -> list[dict]:
    return [
        {"name": "Bed",       "x": 120, "y": 90,  "w": 96, "h": 48, "color": "0.45, 0.4, 0.38"},
        {"name": "Desk",      "x": 360, "y": 80,  "w": 64, "h": 32, "color": "0.5, 0.4, 0.3"},
        {"name": "Chair",     "x": 380, "y": 130, "w": 16, "h": 16, "color": "0.4, 0.3, 0.2"},
        {"name": "Nightstand","x": 60,  "y": 150, "w": 32, "h": 24, "color": "0.5, 0.45, 0.4"},
        {"name": "Bookcase",  "x": 240, "y": 60,  "w": 40, "h": 24, "color": "0.45, 0.35, 0.25"},
    ]

def _daniel_search_points() -> list[dict]:
    return [
        {"name": "Desk",       "point_id": "daniel_desk",       "label": "Daniel's desk",                            "x": 360, "y": 110},
        {"name": "Ledger",     "point_id": "daniel_ledger",     "label": "a notebook tucked behind the headboard",   "x": 120, "y": 125},
        {"name": "Nightstand", "point_id": "daniel_nightstand", "label": "Daniel's nightstand",                      "x": 60,  "y": 185},
    ]

ROOMS.append({
    "id": "daniel_room",
    "display": "Daniel's Room",
    "name": "DanielRoom",
    "width": 31,
    "height": 25,
    "type": "bedroom",
    "doors": [
        {"name": "ExitDoor", "x": 248, "y": 376, "dest": "dorm", "label": "the hallway"},
    ],
    "furniture": _daniel_furniture(),
    "search_points": _daniel_search_points(),
    "spawn": (248, 220),
    "modulate": "0.72, 0.75, 0.8, 1",
})


# ── TSCN generation ──────────────────────────────────────────────────────
class TscnBuilder:
    """Accumulates ext_resources, sub_resources, and nodes for a .tscn file."""

    def __init__(self):
        self.ext_resources: list[str] = []
        self.sub_resources: list[str] = []
        self.nodes: list[str] = []
        self._ext_id = 0
        self._sub_id = 0

    def ext_res(self, res_type: str, path: str) -> str:
        self._ext_id += 1
        rid = f"ext_{self._ext_id}"
        self.ext_resources.append(
            f'[ext_resource type="{res_type}" path="{path}" id="{rid}"]'
        )
        return rid

    def sub_res(self, res_type: str, props: dict) -> str:
        self._sub_id += 1
        rid = f"sub_{self._sub_id}"
        lines = [f'[sub_resource type="{res_type}" id="{rid}"]']
        for k, v in props.items():
            lines.append(f"{k} = {v}")
        self.sub_resources.append("\n".join(lines))
        return rid

    def node(self, name: str, ntype: str, parent: str = ".",
             props: dict | None = None, indent: int = 0):
        prefix = "\t" * indent
        if parent == "":
            lines = [f'{prefix}[node name="{name}" type="{ntype}"]']
        else:
            lines = [f'{prefix}[node name="{name}" type="{ntype}" parent="{parent}"]']
        if props:
            for k, v in props.items():
                lines.append(f"{prefix}{k} = {v}")
        self.nodes.append("\n".join(lines))

    def render(self) -> str:
        steps = len(self.ext_resources) + len(self.sub_resources) + 1
        parts = [f'[gd_scene load_steps={steps} format=4]\n']
        for e in self.ext_resources:
            parts.append(e)
        parts.append("")
        for s in self.sub_resources:
            parts.append(s)
            parts.append("")
        for n in self.nodes:
            parts.append(n)
            parts.append("")
        return "\n".join(parts)


def generate_tscn(room: dict) -> str:
    b = TscnBuilder()
    ext_tileset = b.ext_res("TileSet", TILESET_PATH)
    ext_bedroom = b.ext_res("Script", "res://scenes/dorm/bedroom.gd")
    ext_door = b.ext_res("Script", DOOR_SCRIPT)
    ext_search = b.ext_res("Script", SEARCH_SCRIPT)

    w_tiles = room["width"]
    h_tiles = room["height"]
    w_px = w_tiles * TILE_SIZE
    h_px = h_tiles * TILE_SIZE

    # ── Sub resources ──────────────────────────────────────────────────
    # Wall collision shapes
    wall_shape_n = b.sub_res("RectangleShape2D",
                             {"size": f"Vector2({w_px}, 10)"})
    wall_shape_s = b.sub_res("RectangleShape2D",
                             {"size": f"Vector2({w_px}, 10)"})
    wall_shape_w = b.sub_res("RectangleShape2D",
                             {"size": f"Vector2(10, {h_px})"})
    wall_shape_e = b.sub_res("RectangleShape2D",
                             {"size": f"Vector2(10, {h_px})"})

    # Door circle shape
    door_shape = b.sub_res("CircleShape2D", {"radius": "20.0"})

    # Search point circle shape
    search_shape = b.sub_res("CircleShape2D", {"radius": "16.0"})

    # Furniture collision shapes
    furniture_shapes: dict[str, str] = {}
    for f in room["furniture"]:
        key = f"{f['w']}_{f['h']}"
        if key not in furniture_shapes:
            furniture_shapes[key] = b.sub_res(
                "RectangleShape2D",
                {"size": f"Vector2({f['w']}, {f['h']})"}
            )

    # ── Tile map data ──────────────────────────────────────────────────
    cells = make_floor_cells(w_tiles, h_tiles)
    tile_data_str = encode_tile_map_data(cells)

    # ── Nodes ──────────────────────────────────────────────────────────

    # Root - matches daniel_room.tscn pattern (bedroom.gd handles search points + detective)
    b.node(room["name"], "Node2D", "", {
        "script": f'ExtResource("{ext_bedroom}")',
        "room_id": f'"{room["id"]}"',
        "display_name": f'"{room["display"]}"',
    })

    # Floor
    b.node("Floor", "TileMapLayer", ".", {
        "modulate": f"Color({room['modulate']})",
        "tile_map_data": tile_data_str,
        "tile_set": f'ExtResource("{ext_tileset}")',
    })

    # Name label
    b.node("NameLabel", "Label", ".", {
        "offset_left": f"{w_px // 2 - 40}.0",
        "offset_top": f"{h_px - 20}.0",
        "offset_right": f"{w_px // 2 + 40}.0",
        "offset_bottom": f"{h_px}.0",
        "text": f'"{room["display"]}"',
    })

    # ── Walls ──────────────────────────────────────────────────────────
    b.node("Walls", "StaticBody2D", ".", {"collision_mask": "0"})

    # North
    b.node("North", "CollisionShape2D", "Walls", {
        "position": f"Vector2({w_px // 2}, 5)",
        "shape": f'SubResource("{wall_shape_n}")',
    })
    b.node("NorthVisual", "ColorRect", "Walls", {
        "offset_left": "0.0",
        "offset_top": "0.0",
        "offset_right": f"{w_px}.0",
        "offset_bottom": "10.0",
        "mouse_filter": "2",
        "color": "Color(0.1, 0.09, 0.08, 1)",
    })

    # South
    b.node("South", "CollisionShape2D", "Walls", {
        "position": f"Vector2({w_px // 2}, {h_px - 5})",
        "shape": f'SubResource("{wall_shape_s}")',
    })
    b.node("SouthVisual", "ColorRect", "Walls", {
        "offset_left": "0.0",
        "offset_top": f"{h_px - 10}.0",
        "offset_right": f"{w_px}.0",
        "offset_bottom": f"{h_px}.0",
        "mouse_filter": "2",
        "color": "Color(0.1, 0.09, 0.08, 1)",
    })

    # West
    b.node("West", "CollisionShape2D", "Walls", {
        "position": f"Vector2(5, {h_px // 2})",
        "shape": f'SubResource("{wall_shape_w}")',
    })
    b.node("WestVisual", "ColorRect", "Walls", {
        "offset_left": "0.0",
        "offset_top": "10.0",
        "offset_right": "10.0",
        "offset_bottom": f"{h_px - 10}.0",
        "mouse_filter": "2",
        "color": "Color(0.1, 0.09, 0.08, 1)",
    })

    # East
    b.node("East", "CollisionShape2D", "Walls", {
        "position": f"Vector2({w_px - 5}, {h_px // 2})",
        "shape": f'SubResource("{wall_shape_e}")',
    })
    b.node("EastVisual", "ColorRect", "Walls", {
        "offset_left": f"{w_px - 10}.0",
        "offset_top": "10.0",
        "offset_right": f"{w_px}.0",
        "offset_bottom": f"{h_px - 10}.0",
        "mouse_filter": "2",
        "color": "Color(0.1, 0.09, 0.08, 1)",
    })

    # ── Door triggers ──────────────────────────────────────────────────
    for door in room["doors"]:
        b.node(door["name"], "Area2D", ".", {
            "position": f'Vector2({door["x"]}, {door["y"]})',
            "script": f'ExtResource("{ext_door}")',
            "dest_id": f'"{door["dest"]}"',
            "dest_label": f'"{door["label"]}"',
        })
        b.node("CollisionShape2D", "CollisionShape2D", door["name"], {
            "shape": f'SubResource("{door_shape}")',
        })

    # ── Furniture ──────────────────────────────────────────────────────
    b.node("Furniture", "Node2D", ".")
    for f in room["furniture"]:
        shape_key = f"{f['w']}_{f['h']}"
        shape_rid = furniture_shapes[shape_key]
        b.node(f["name"], "StaticBody2D", "Furniture", {
            "position": f'Vector2({f["x"]}, {f["y"]})',
        })
        b.node("Visual", "ColorRect", f"Furniture/{f['name']}", {
            "offset_left": f"{-f['w'] // 2}.0",
            "offset_top": f"{-f['h'] // 2}.0",
            "offset_right": f"{f['w'] // 2}.0",
            "offset_bottom": f"{f['h'] // 2}.0",
            "mouse_filter": "2",
            "color": f"Color({f['color']}, 1)",
        })
        b.node("CollisionShape2D", "CollisionShape2D", f"Furniture/{f['name']}", {
            "shape": f'SubResource("{shape_rid}")',
        })

    # ── Search points ──────────────────────────────────────────────────
    b.node("SearchPoints", "Node2D", ".")
    for sp in room["search_points"]:
        node_name = sp["name"].replace(" ", "")
        # Use explicit point_id if provided, otherwise generate from room_id + name
        point_id = sp.get("point_id", f'{room["id"]}_{sp["name"].lower().replace(" ", "_")}')
        b.node(node_name, "Area2D", "SearchPoints", {
            "position": f'Vector2({sp["x"]}, {sp["y"]})',
            "script": f'ExtResource("{ext_search}")',
            "point_id": f'"{point_id}"',
            "label": f'"{sp["label"]}"',
        })
        b.node("CollisionShape2D", "CollisionShape2D", f"SearchPoints/{node_name}", {
            "shape": f'SubResource("{search_shape}")',
        })
        b.node("Label", "Label", f"SearchPoints/{node_name}", {
            "offset_left": "-20.0",
            "offset_top": "-24.0",
            "offset_right": "80.0",
            "offset_bottom": "-4.0",
            "text": f'"{sp["label"]}"',
            "visible": "false",
        })

    # ── Player spawn ───────────────────────────────────────────────────
    b.node("PlayerSpawn", "Marker2D", ".", {
        "position": f'Vector2({room["spawn"][0]}, {room["spawn"][1]})',
    })

    return b.render()


# ── room_mapping.gd generation ───────────────────────────────────────────
def generate_room_mapping() -> str:
    lines = [
        "## Auto-generated by tools/generate_dorm_scenes.py",
        "## Room search-point registry for MCP integration.",
        "## Usage: var points = RoomMapping.get_search_points(\"bedroom_1\")",
        "",
        "class_name RoomMapping",
        "extends RefCounted",
        "",
        "",
        "static func get_search_points(room_id: String) -> Array[Dictionary]:",
        "\tmatch room_id:",
    ]

    for room in ROOMS:
        rid = room["id"]
        lines.append(f'\t\t"{rid}":')
        lines.append("\t\t\treturn [")
        for sp in room["search_points"]:
            # Use explicit point_id if provided
            point_id = sp.get("point_id", f'{rid}_{sp["name"].lower().replace(" ", "_")}')
            lines.append(
                f'\t\t\t\t{{"point_id": "{point_id}", '
                f'"label": "{sp["label"]}", '
                f'"room": "{rid}"}},'
            )
        lines.append("\t\t\t]")
    lines.append("\t\t_:")
    lines.append('\t\t\treturn []')
    lines.append("")

    lines.append("")
    lines.append("static func get_all_room_ids() -> Array[String]:")
    lines.append("\treturn [")
    for room in ROOMS:
        lines.append(f'\t\t"{room["id"]}",')
    lines.append("\t]")
    lines.append("")

    lines.append("")
    lines.append("static func get_room_display_name(room_id: String) -> String:")
    lines.append("\tmatch room_id:")
    for room in ROOMS:
        lines.append(f'\t\t"{room["id"]}": return "{room["display"]}"')
    lines.append('\t\t_: return "Unknown"')
    lines.append("")

    lines.append("")
    lines.append("static func get_search_point_count(room_id: String) -> int:")
    lines.append("\treturn get_search_points(room_id).size()")
    lines.append("")

    return "\n".join(lines) + "\n"


# ── Main ──────────────────────────────────────────────────────────────────
def main():
    SCENES_DIR.mkdir(parents=True, exist_ok=True)
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)

    print("=== Dorm Scene Generator ===")
    print(f"Output: {SCENES_DIR}")
    print()

    for room in ROOMS:
        tscn = generate_tscn(room)
        out_path = SCENES_DIR / f'{room["id"]}.tscn'
        out_path.write_text(tscn, encoding="utf-8")
        print(f'  Generated: {out_path.relative_to(PROJECT_ROOT)}  '
              f'({room["width"]}x{room["height"]} tiles, '
              f'{len(room["furniture"])} furniture, '
              f'{len(room["search_points"])} search points)')

    mapping = generate_room_mapping()
    mapping_path = SCRIPTS_DIR / "room_mapping.gd"
    mapping_path.write_text(mapping, encoding="utf-8")
    print(f'\n  Generated: {mapping_path.relative_to(PROJECT_ROOT)}')
    print(f'  Total search points: {sum(len(r["search_points"]) for r in ROOMS)}')
    print()
    print("=== Done ===")


if __name__ == "__main__":
    main()
