"""Crestwood Hall master floor-plan builder (J02 blockout).

Builds the whole ground floor as ONE Blender scene from the style contract:
  - footprint 32 x 18 m; corridor y 7.5..10.0
  - south row: Daniel | Alex | Jordan | LOBBY(front double doors) | Sam | Riley | Casey
  - north row: Kitchen | Common Room | Bathroom | Morgan | Stairwell
  - interior partitions are cutaway-height (1.05 m) with real door gaps + door frames/leaves
  - far walls (north + west) full height 2.6 m, camera-side walls low (0.45 m)
Renders a 16:9 aerial overview (orthographic, az 45, el 50).

Usage: blender -b --factory-startup --python tools/blender/crestwood_hall_factory.py -- draft
"""
import math
import os
import sys
import bpy
from mathutils import Vector

TMP = os.path.join(os.environ.get("TEMP", "/tmp"), "opencode")
os.makedirs(TMP, exist_ok=True)

PAL = {
    "wood": "#b5896a", "wood_light": "#c9a37a", "wood_dark": "#7e5a3e", "wood_deep": "#584032",
    "leg": "#2f2a24", "teal": "#4e7470", "teal_light": "#6f948c", "teal_dark": "#30585e",
    "cream": "#ded4bc", "paper": "#eae2ce", "white": "#e6e2d8", "cork": "#8a6244",
    "red": "#a6584c", "red_dark": "#7c3e38", "crimson": "#8f3b3f", "blue": "#688488",
    "navy": "#3b5266", "slate": "#66727a", "slate_dark": "#3e4a52", "slate_light": "#8c989e",
    "amber": "#c68e4e", "brass": "#c4a460", "sage": "#808e85", "olive": "#6f7a4d",
    "charcoal": "#4f5357", "mustard": "#b8924a", "ochre": "#b07a3e", "pale_blue": "#a9c0c8",
    "green": "#5e8a5c", "leaf": "#5c8a5a", "ink": "#1c1e1c", "void": "#1e1c19",
    "alex_floor": "#b58a63", "jordan_floor": "#8f6a4c", "sam_floor": "#858a8a",
    "riley_floor": "#cfd2cb", "morgan_floor": "#a07c5a", "casey_floor": "#b78c5c",
    "daniel_floor": "#70573f", "cab_cream": "#cfc3a8", "copper": "#b87333",
}

_mats = {}


def lin(hexs):
    h = hexs.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def mat(name, rough=0.78, metallic=0.0, emit=0.0, alpha=1.0):
    key = (name, rough, metallic, emit, alpha)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    r, g, bl = lin(PAL.get(name, name))
    b.inputs["Base Color"].default_value = (r, g, bl, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if emit > 0:
        b.inputs["Emission Color"].default_value = (r, g, bl, 1.0)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND" if hasattr(m, "blend_method") else m.blend_method
    _mats[key] = m
    return m


def box(name, x, y, z, sx, sy, sz, color, bevel=0.02, rough=0.78, metallic=0.0, emit=0.0, rot_z=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, z), rotation=(0, 0, rot_z))
    o = bpy.context.object
    o.name = name
    o.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat(color, rough, metallic, emit))
    if bevel > 0:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = min(bevel, min(sx, sy, sz) * 0.4)
        mod.segments = 2
        mod.limit_method = "ANGLE"
    return o


def slab(name, x0, y0, x1, y1, thickness, z_top, color, bevel=0.0, rough=0.78, metallic=0.0):
    """Axis-aligned slab whose TOP surface is at z_top, spanning [x0,x1]x[y0,y1]."""
    return box(name, (x0 + x1) / 2, (y0 + y1) / 2, z_top - thickness / 2, x1 - x0, y1 - y0, thickness,
               color, bevel, rough, metallic)


def cyl(name, x, y, z, r, h, color, verts=16, rough=0.7, metallic=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=(x, y, z + h / 2))
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat(color, rough, metallic))
    return o


def sphere(name, x, y, z, r, color, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=8, radius=r, location=(x, y, z))
    o = bpy.context.object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat(color))
    return o


# --------------------------------------------------------------------------- layout data
SOUTH_ROOMS = [
    ("daniel", 0.8, 6.8), ("alex", 6.8, 10.8), ("jordan", 10.8, 14.8),
    ("lobby", 14.8, 19.2), ("sam", 19.2, 23.2), ("riley", 23.2, 27.2), ("casey", 27.2, 31.2),
]
NORTH_ROOMS = [
    ("kitchen", 0.8, 6.8), ("common", 6.8, 19.8), ("bathroom", 19.8, 23.5),
    ("morgan", 23.5, 27.3), ("stairs", 27.3, 31.2),
]
XT0, XT1, YT0, YT1 = 0.8, 31.2, 0.8, 17.2
COR_Y0, COR_Y1 = 7.5, 10.0
PART_H = 1.05
FAR_H = 2.6
NEAR_H = 0.45

DOORS_SOUTH = {  # room id -> (center x, width)
    "daniel": (3.8, 1.0), "alex": (8.8, 0.95), "jordan": (12.8, 0.95),
    "lobby": (17.0, 2.2), "sam": (21.2, 0.95), "riley": (25.2, 0.95), "casey": (29.2, 0.95),
}
DOORS_NORTH = {
    "kitchen": (3.8, 0.95), "common": (12.8, 1.8), "bathroom": (21.65, 0.9),
    "morgan": (25.4, 0.95), "stairs": (29.2, 2.0),
}
FLOOR_COL = {
    "daniel": "daniel_floor", "alex": "alex_floor", "jordan": "jordan_floor", "lobby": "cream",
    "sam": "sam_floor", "riley": "riley_floor", "casey": "casey_floor", "kitchen": "cab_cream",
    "common": "wood", "bathroom": "pale_blue", "morgan": "morgan_floor", "stairs": "slate",
}


def wall_h(x0, y0, x1, y1, h, t=0.16, color="cream"):
    box("wall", (x0 + x1) / 2, (y0 + y1) / 2, h / 2.0, max(x1 - x0, t), max(y1 - y0, t), h, color, bevel=0.015)


def wall_x(y, x0, x1, gaps, h=PART_H, t=0.16, color="cream"):
    """Wall along X at y with door gaps [(cx, w)]."""
    segs = []
    cur = x0
    for cx, w in sorted(gaps):
        a, b = cx - w / 2, cx + w / 2
        if a > cur + 0.02:
            segs.append((cur, a))
        cur = max(cur, b)
    if cur < x1 - 0.02:
        segs.append((cur, x1))
    for a, b in segs:
        wall_h(a, y - t / 2, b, y + t / 2, h, 0.01, color)


def wall_y(x, y0, y1, h=PART_H, t=0.16, color="cream"):
    wall_h(x - t / 2, y0, x + t / 2, y1, h, 0.01, color)


def door_frame(cx, y, width, along="x", h=2.05, double=False, leaf_color="wood_dark", open_deg=28):
    """Posts + lintel + door leaf/leaves in a doorway gap."""
    t = 0.12
    if along == "x":
        for sx in (cx - width / 2 - 0.05, cx + width / 2 + 0.05):
            box("door_post", sx, y, h / 2.0, 0.11, t, h, "wood_dark", bevel=0.012)
        box("door_lintel", cx, y, h, width + 0.32, t, 0.11, "wood_dark", bevel=0.012)
        if double:
            lw = width / 2 - 0.03
            for s in (-1, 1):
                hx = cx + s * (width / 4)
                box("door_leaf", hx, y, (h - 0.08) / 2.0, lw, 0.05, h - 0.08, leaf_color, bevel=0.01, rot_z=math.radians(s * open_deg))
        else:
            leaf = box("door_leaf", cx, y, (h - 0.08) / 2.0, width - 0.08, 0.05, h - 0.08, leaf_color, bevel=0.01,
                       rot_z=math.radians(open_deg))
            leaf.location.x = cx + width * 0.42 + 0.05
            sphere("knob", cx + width * 0.42, y, 1.0, 0.045, "brass")
    else:
        for sy in (y - width / 2 - 0.05, y + width / 2 + 0.05):
            box("door_post", cx, sy, h / 2.0, t, 0.11, h, "wood_dark", bevel=0.012)
        box("door_lintel", cx, y, h, t, width + 0.32, 0.11, "wood_dark", bevel=0.012)


def rug(x, y, sx, sy, color, border=None, z=0.035):
    slab("rug", x - sx / 2, y - sy / 2, x + sx / 2, y + sy / 2, 0.02, z, color, rough=0.9)
    if border:
        for dx in (-sx / 2 + 0.06, sx / 2 - 0.06):
            slab("rug_b", x + dx - 0.03, y - sy / 2 + 0.06, x + dx + 0.03, y + sy / 2 - 0.06, 0.006, z + 0.006, border, rough=0.9)
        for dy in (-sy / 2 + 0.06, sy / 2 - 0.06):
            slab("rug_b", x - sx / 2 + 0.06, y + dy - 0.03, x + sx / 2 - 0.06, y + dy + 0.03, 0.006, z + 0.006, border, rough=0.9)


def sconce(x, y, side=0):
    box("sconce_plate", x, y, 1.82, 0.07 if side else 0.16, 0.16 if side else 0.07, 0.2, "brass", bevel=0.02)
    sphere("sconce_globe", x, y, 1.98, 0.11, "amber")


# --------------------------------------------------------------------------- furniture
def bed(x, y, blanket, yaw=0.0, pillow="white"):
    # yaw 0 -> head at +y; keeps top at z=1.0
    def b(nm, dx, dy, dz, sx, sy, sz, c):
        x2 = x + dx * math.cos(yaw) - dy * math.sin(yaw)
        y2 = y + dx * math.sin(yaw) + dy * math.cos(yaw)
        box(nm, x2, y2, dz, sx, sy, sz, c, bevel=0.03, rot_z=yaw)
    b("bed_frame", 0, 0, 0.18, 2.05, 0.98, 0.22, "wood_dark")
    b("bed_mattress", 0, 0, 0.4, 1.95, 0.88, 0.2, "cream")
    b("bed_blanket", 0, -0.22, 0.48, 1.95, 1.2, 0.09, blanket)
    b("bed_pillow", 0, 0.62, 0.5, 1.75, 0.42, 0.16, pillow)
    b("bed_head", 0, 0.98, 0.72, 2.1, 0.1, 0.95, "wood")


def desk(x, y, yaw=0.0):
    def b(dx, dy, dz, sx, sy, sz, c):
        x2 = x + dx * math.cos(yaw) - dy * math.sin(yaw)
        y2 = y + dx * math.sin(yaw) + dy * math.cos(yaw)
        box("desk", x2, y2, dz, sx, sy, sz, c, bevel=0.02, rot_z=yaw)
    b(0, 0, 0.74, 1.5, 0.65, 0.07, "wood")
    b(-0.55, 0, 0.36, 0.38, 0.6, 0.7, "wood_dark")
    b(0.6, -0.25, 0.36, 0.08, 0.08, 0.7, "wood_dark")
    b(0.6, 0.25, 0.36, 0.08, 0.08, 0.7, "wood_dark")
    b(0.1, 0.0, 0.80, 0.42, 0.3, 0.05, "slate")


def chair(x, y, color="teal", yaw=0.0):
    box("chair_seat", x, y, 0.45, 0.46, 0.46, 0.07, color, bevel=0.03, rot_z=yaw)
    box("chair_back", x - 0.2 * math.sin(yaw), y + 0.2 * math.cos(yaw), 0.78, 0.46, 0.07, 0.62, "wood_dark", bevel=0.02, rot_z=yaw)


def shelf(x, y, yaw=0.0, w=1.15, h=1.85, colors=("teal", "red", "amber", "cream", "blue")):
    box("shelf_body", x, y, h / 2, w, 0.32, h, "wood_dark", bevel=0.02, rot_z=yaw)
    for i in range(4):
        z = 0.22 + i * (h - 0.35) / 4
        ox, oy = 0.15 * math.sin(yaw), -0.15 * math.cos(yaw)
        box("shelf_row", x + ox, y + oy, z, w - 0.12, 0.14, (h - 0.35) / 4 - 0.08, colors[i % len(colors)], bevel=0.01, rot_z=yaw)


def wardrobe(x, y, color="wood_dark"):
    box("wardrobe", x, y, 0.9, 0.9, 0.5, 1.8, color, bevel=0.025)
    box("wardrobe_door", x, y - 0.26, 0.95, 0.36, 0.03, 1.55, "wood", bevel=0.01)
    box("wardrobe_door2", x, y - 0.26, 0.95, 0.36, 0.03, 1.55, "wood", bevel=0.01, rot_z=0)
    sphere("wardrobe_knob", x - 0.07, y - 0.29, 0.95, 0.025, "brass")


def plant(x, y, scale=1.0):
    cyl("pot", x, y, 0.0, 0.16 * scale, 0.34 * scale, "amber", 14)
    cyl("stem", x, y, 0.3 * scale, 0.035 * scale, 0.3 * scale, "wood_dark", 8)
    sphere("leaf_a", x, y, 0.78 * scale, 0.32 * scale, "leaf", scale=(1, 1, 0.85))
    sphere("leaf_b", x - 0.2 * scale, y, 0.66 * scale, 0.2 * scale, "green", scale=(1, 0.9, 0.8))
    sphere("leaf_c", x + 0.2 * scale, y + 0.05, 0.64 * scale, 0.2 * scale, "leaf", scale=(1, 0.9, 0.75))


def sink(x, y):
    box("sink_cab", x, y, 0.4, 0.6, 0.48, 0.8, "teal_dark", bevel=0.02)
    box("sink_basin", x, y, 0.82, 0.5, 0.38, 0.12, "white", bevel=0.05)


def lamp(x, y, h=1.5):
    cyl("lamp_stem", x, y, 0.0, 0.045, h - 0.3, "slate_dark", 10)
    cyl("lamp_shade", x, y, h - 0.34, 0.22, 0.34, "cream", 16)
    sphere("lamp_bulb", x, y, h - 0.24, 0.1, "amber")


# --------------------------------------------------------------------------- rooms
def build_shell():
    # base slab + void ground
    slab("ground", -0.5, -0.5, 32.5, 18.5, 0.1, 0.0, "void", rough=1.0)
    slab("base", 0.0, 0.0, 32.0, 18.0, 0.16, 0.02, "leg")
    # per-room floors
    for rid, x0, x1 in SOUTH_ROOMS:
        slab("floor_" + rid, x0, YT0, x1, COR_Y0, 0.04, 0.06, FLOOR_COL[rid])
    for rid, x0, x1 in NORTH_ROOMS:
        slab("floor_" + rid, x0, COR_Y1, x1, YT1, 0.04, 0.06, FLOOR_COL[rid])
    slab("floor_corridor", XT0, COR_Y0, XT1, COR_Y1, 0.04, 0.06, "wood")
    # checkered lobby tiles
    for i in range(6):
        for j in range(7):
            x0 = 14.9 + i * 0.7
            y0 = 0.9 + j * 0.92
            col = "slate_light" if (i + j) % 2 == 0 else "cream"
            slab("tile", x0, y0, x0 + 0.7, y0 + 0.92, 0.012, 0.066, col)
    # bathroom + kitchen checker
    for i in range(4):
        for j in range(9):
            x0 = 19.9 + i * 0.88
            y0 = 10.1 + j * 0.78
            col = "white" if (i + j) % 2 == 0 else "pale_blue"
            slab("btile", x0, y0, x0 + 0.88, y0 + 0.78, 0.012, 0.066, col)
    for i in range(8):
        for j in range(8):
            x0 = 0.9 + i * 0.7
            y0 = 10.1 + j * 0.88
            col = "cream" if (i + j) % 2 == 0 else "sage"
            slab("ktile", x0, y0, x0 + 0.7, y0 + 0.88, 0.012, 0.066, col)

    # outer walls: far (north y 17.2..18, west x 0..0.8) full; near (south, east) low
    slab("wall_n", 0.0, YT1, 32.0, 18.0, 0.8, FAR_H, "cream")
    slab("wall_w", 0.0, 0.0, 0.8, YT1, 0.8, FAR_H, "cream")
    # south wall low with entrance gap x 16.0..18.0
    slab("wall_s_a", 0.0, 0.0, 16.0, 0.8, 0.8, NEAR_H, "cream")
    slab("wall_s_b", 18.0, 0.0, 32.0, 0.8, 0.8, NEAR_H, "cream")
    slab("wall_e", 31.2, 0.8, 32.0, 17.2, 0.8, NEAR_H, "cream")
    # north wall picture rail / trim
    slab("trim_n", 0.8, YT1 - 0.06, 31.2, YT1, 0.14, 1.0, "wood_dark")
    slab("trim_w", 0.8, 0.8, 0.86, YT1 - 0.06, 0.14, 1.0, "wood_dark")

    # corridor walls with doors
    wall_x(COR_Y0, XT0, XT1, [(cx, w) for cx, w in DOORS_SOUTH.values()], h=PART_H)
    wall_x(COR_Y1, XT0, XT1, [(cx, w) for cx, w in DOORS_NORTH.values()], h=PART_H)
    # north-south partitions (south row)
    prev = XT0
    for rid, x0, x1 in SOUTH_ROOMS[1:]:
        wall_y(x0, YT0, COR_Y0, h=PART_H)
    # north row partitions
    for rid, x0, x1 in NORTH_ROOMS[1:]:
        wall_y(x0, COR_Y1, YT1, h=PART_H)

    # door frames + leaves
    for rid, (cx, w) in DOORS_SOUTH.items():
        double = rid == "lobby"
        door_frame(cx, COR_Y0, w, double=double, leaf_color="teal_dark" if rid == "alex" else "wood_dark",
                   open_deg=32 if rid in ("alex", "jordan", "sam") else 22)
    for rid, (cx, w) in DOORS_NORTH.items():
        door_frame(cx, COR_Y1, w, double=(rid in ("common", "stairs")), leaf_color="wood_dark",
                   open_deg=18 if rid in ("kitchen", "bathroom") else 30)

    # front entrance: portal + open double glass doors + EXIT sign + mat
    for sx in (15.95, 18.05):
        box("ent_post", sx, 0.4, 1.175, 0.16, 0.16, 2.35, "wood_deep", bevel=0.02)
    box("ent_lintel", 17.0, 0.4, 2.35, 2.5, 0.2, 0.16, "wood_deep", bevel=0.02)
    box("ent_sign_plate", 17.0, 0.28, 2.55, 1.6, 0.06, 0.26, "ink", bevel=0.02)
    box("ent_sign", 17.0, 0.24, 2.58, 1.2, 0.03, 0.1, "amber", bevel=0.01, emit=3.0)
    for s in (-1, 1):
        box("glass_door", 17.0 + s * 0.62, -0.42, 1.025, 0.86, 0.05, 2.05, "slate", bevel=0.015,
            rot_z=math.radians(s * -68))
        box("glass_pane", 17.0 + s * 0.62, -0.42, 1.075, 0.6, 0.06, 1.25, "blue", bevel=0.01,
            rot_z=math.radians(s * -68), rough=0.2)
    rug(17.0, -0.7, 2.4, 1.0, "red_dark", "amber", z=0.03)

    # corridor runner + sconces
    slab("runner", 2.2, 8.45, 30.8, 9.0, 0.025, 0.085, "crimson")
    slab("runner_edge_a", 2.2, 8.38, 30.8, 8.43, 0.02, 0.083, "amber")
    slab("runner_edge_b", 2.2, 9.02, 30.8, 9.07, 0.02, 0.083, "amber")
    for x in (4.0, 8.0, 12.0, 16.0, 20.0, 24.0, 28.0):
        sconce(x, COR_Y0 + 0.13, side=0)
        sconce(x, COR_Y1 - 0.13, side=0)


def build_rooms():
    # ---- Daniel (0.8..6.8)
    bed(2.6, 5.4, "olive")
    desk(5.4, 5.6)
    shelf(1.5, 1.0, yaw=math.radians(90), colors=("wood_dark", "red_dark", "olive", "cream"))
    box("daniel_board", 4.6, 5.9, 0.86, 1.3, 0.06, 0.75, "cork", bevel=0.02)
    rug(3.6, 3.4, 2.4, 1.8, "olive", "wood_light")
    box("daniel_box", 1.5, 4.5, 0.3, 0.6, 0.45, 0.5, "wood_dark", bevel=0.03)

    # ---- Alex (6.8..10.8)
    bed(8.0, 5.3, "teal")
    shelf(7.4, 1.05, yaw=math.radians(90), colors=("teal", "red", "amber", "cream", "blue"))
    desk(9.8, 5.7); chair(9.8, 4.9, "teal")
    wardrobe(9.95, 1.6)
    rug(8.9, 3.5, 1.8, 1.4, "red", "amber")

    # ---- Jordan (10.8..14.8)
    bed(12.0, 5.3, "crimson")
    shelf(11.4, 1.05, yaw=math.radians(90), colors=("crimson", "red_dark", "cream", "wood_dark", "amber"))
    desk(13.8, 5.7); chair(13.8, 4.9, "crimson")
    wardrobe(13.95, 1.6)
    rug(12.9, 3.5, 1.8, 1.4, "teal", "cream")
    box("jordan_scripts", 12.6, 4.1, 0.51, 0.45, 0.35, 0.12, "paper", bevel=0.02)

    # ---- Lobby (14.8..19.2)
    slab("lobby_rug", 15.6, 2.1, 18.4, 5.2, 0.03, 0.09, "red_dark")
    box("lobby_rug_in", 17.0, 3.65, 0.095, 2.3, 2.6, 0.012, "crimson", bevel=0.0)
    # reception desk (left) + bench (right) + noticeboard on west side wall
    box("reception", 15.5, 6.5, 0.5, 1.1, 0.6, 1.0, "wood_dark", bevel=0.04)
    slab("reception_top", 15.45, 6.15, 16.55, 6.85, 0.08, 1.04, "wood")
    box("bench_seat", 18.55, 5.6, 0.42, 0.55, 1.5, 0.12, "teal", bevel=0.04)
    box("bench_back", 18.88, 5.6, 0.85, 0.1, 1.5, 0.7, "teal", bevel=0.03)
    box("noticeboard", 14.92, 3.2, 1.2, 0.07, 1.7, 1.0, "cork", bevel=0.02)
    for i, (dy, col) in enumerate([(-0.45, "paper"), (0.3, "amber"), (0.55, "cream")]):
        box("note", 14.97, 3.2 + dy, 1.45 - i * 0.12, 0.02, 0.32, 0.26, col, bevel=0.0)
    plant(15.3, 1.4, 1.05); plant(18.7, 1.4, 1.05)
    sconce(17.0, 7.3, side=0)

    # ---- Sam (19.2..23.2)
    bed(20.4, 5.3, "navy")
    shelf(19.65, 1.05, yaw=math.radians(90), colors=("slate", "navy", "slate_light", "teal_dark", "blue"))
    desk(22.2, 5.7); chair(22.2, 4.9, "navy")
    wardrobe(22.35, 1.6, "slate_dark")
    rug(21.3, 3.5, 1.8, 1.4, "navy", "slate_light")
    box("sam_laptop", 22.1, 5.6, 0.79, 0.4, 0.3, 0.06, "slate_dark", bevel=0.02)

    # ---- Riley (23.2..27.2)
    bed(24.4, 5.3, "pale_blue", pillow="white")
    shelf(23.65, 1.05, yaw=math.radians(90), colors=("pale_blue", "cream", "blue", "slate_light", "white"))
    desk(26.2, 5.7); chair(26.2, 4.9, "pale_blue")
    box("riley_locker", 26.3, 1.6, 0.95, 1.0, 0.55, 1.9, "cream", bevel=0.025)
    rug(25.3, 3.5, 1.8, 1.4, "pale_blue", "white")

    # ---- Casey (27.2..31.2)
    bed(28.4, 5.3, "teal_light")
    shelf(27.65, 1.05, yaw=math.radians(90), colors=("teal", "ochre", "amber", "cream", "teal_dark"))
    desk(30.2, 5.7); chair(30.2, 4.9, "ochre")
    box("casey_easel", 30.1, 1.9, 0.8, 0.75, 0.08, 1.5, "paper", bevel=0.02, rot_z=math.radians(12))
    rug(29.3, 3.5, 1.8, 1.4, "teal", "ochre")

    # ---- Morgan north (23.5..27.3, y 10..17.2)
    bed(24.6, 15.4, "charcoal", yaw=math.pi, pillow="cream")
    shelf(27.0, 16.4, yaw=math.radians(180), colors=("charcoal", "mustard", "wood_dark", "amber", "cream"))
    desk(26.0, 11.2); chair(26.0, 11.9, "mustard")
    wardrobe(23.95, 11.5, "wood_dark")
    rug(25.3, 13.2, 2.0, 1.6, "charcoal", "mustard")

    # ---- Common room north (6.8..19.8, y 10..17.2)
    rug(11.0, 13.8, 4.6, 3.2, "sage", "cream")
    # sofa 1 facing +x side (near 9.2) + sofa 2 near 13.4
    box("sofa1_base", 8.7, 13.7, 0.36, 0.95, 2.4, 0.7, "teal", bevel=0.08)
    box("sofa1_back", 8.25, 13.7, 0.9, 0.25, 2.4, 0.75, "teal", bevel=0.06)
    box("sofa2_base", 13.4, 13.7, 0.36, 0.95, 2.4, 0.7, "sage", bevel=0.08)
    box("sofa2_back", 13.85, 13.7, 0.9, 0.25, 2.4, 0.75, "sage", bevel=0.06)
    box("coffee_table", 11.05, 13.7, 0.36, 1.1, 1.9, 0.09, "wood", bevel=0.03)
    box("tv_stand", 11.05, 16.7, 0.3, 2.0, 0.5, 0.55, "wood_dark", bevel=0.03)
    box("tv", 11.05, 16.85, 1.05, 1.7, 0.08, 0.95, "ink", bevel=0.02)
    box("pool_table", 16.6, 13.6, 0.72, 2.4, 1.2, 0.14, "teal_dark", bevel=0.03)
    slab("pool_felt", 15.5, 13.05, 17.7, 14.15, 0.03, 0.84, "green")
    shelf(7.3, 16.9, yaw=0, w=1.5, colors=("teal", "red", "amber", "cream", "blue", "sage"))
    plant(19.2, 16.6, 1.15); plant(7.5, 10.9, 0.95)
    sconce(11.0, 17.1, side=0); sconce(16.0, 17.1, side=0)

    # ---- Kitchen north (0.8..6.8, y 10..17.2)
    # counters along north wall (y ~16.6) + west wall (x ~1.3)
    slab("counter_top_n", 1.0, 16.3, 6.4, 17.0, 0.08, 0.95, "cab_cream")
    box("counter_body_n", 3.7, 16.65, 0.45, 5.4, 0.55, 0.9, "teal_dark", bevel=0.03)
    box("fridge", 1.55, 16.5, 1.0, 0.9, 0.75, 2.0, "white", bevel=0.04)
    box("stove", 4.6, 16.62, 0.97, 0.9, 0.6, 0.06, "ink", bevel=0.02)
    box("sink_k", 3.0, 16.6, 0.96, 0.6, 0.42, 0.06, "slate_light", bevel=0.02)
    box("upper_cab", 4.6, 16.95, 1.4, 2.0, 0.35, 0.7, "cab_cream", bevel=0.03)
    box("upper_cab2", 2.4, 16.95, 1.4, 1.4, 0.35, 0.7, "cab_cream", bevel=0.03)
    # breakfast table
    box("k_table", 3.4, 12.9, 0.73, 1.7, 0.95, 0.08, "wood", bevel=0.03)
    for dx in (-0.65, 0.65):
        for dy in (-0.35, 0.35):
            box("k_table_leg", 3.4 + dx, 12.9 + dy, 0.36, 0.08, 0.08, 0.72, "wood_dark", bevel=0.015)
    chair(2.2, 12.9, "amber", yaw=math.radians(90))
    chair(4.6, 12.9, "amber", yaw=math.radians(-90))
    rug(4.4, 14.9, 2.6, 1.5, "sage", "cream")

    # ---- Bathroom north (19.8..23.5, y 10..17.2)
    for i in range(3):
        sx = 20.35 + i * 1.05
        box("shower_panel", sx, 15.2, 1.0, 1.0, 0.05, 1.95, "teal_light", bevel=0.01, rough=0.35)
        box("shower_tray", sx, 15.85, 0.08, 1.02, 1.25, 0.12, "white", bevel=0.03)
        box("shower_head", sx, 16.2, 1.8, 0.12, 0.2, 0.08, "slate_light", bevel=0.02)
    for i in range(3):
        sink(20.3 + i * 1.05, 11.0)
    box("bath_mirror", 21.35, 10.35, 1.35, 2.6, 0.05, 0.8, "slate_light", bevel=0.02, rough=0.2)
    box("toilet_cab", 23.05, 16.3, 0.45, 0.6, 0.45, 0.9, "white", bevel=0.06)
    rug(21.4, 13.1, 1.8, 1.0, "pale_blue", "white")

    # ---- Stairwell north (27.3..31.2, y 10..17.2)
    box("stair_well", 29.25, 13.2, 0.03, 3.5, 6.4, 0.04, "slate")
    for i in range(11):
        box("step", 29.25, 11.0 + i * 0.34, (0.14 + i * 0.11) / 2.0, 1.5, 0.34, 0.14 + i * 0.11, "wood_dark", bevel=0.012)
    box("landing", 29.25, 15.2, 0.68, 2.6, 2.3, 1.36, "wood")
    box("banister_a", 28.42, 12.85, 0.75, 0.07, 4.0, 0.07, "wood_dark", bevel=0.01)
    box("banister_b", 30.08, 12.85, 0.75, 0.07, 4.0, 0.07, "wood_dark", bevel=0.01)
    for i in range(6):
        box("baluster", 28.42, 10.9 + i * 0.7, 0.4, 0.05, 0.05, 1.1, "brass", bevel=0.01)
    box("stair_rail", 29.25, 15.2, 1.36, 2.7, 0.08, 0.08, "wood_dark", bevel=0.01)


def setup_and_render(out_path, draft=True):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8 if draft else 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 960 if draft else 1600
    scene.render.resolution_y = 540 if draft else 900
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

    world = bpy.data.worlds.new("W"); scene.world = world; world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.16, 0.17, 0.20, 1.0)
    bg.inputs[1].default_value = 0.6

    sun_d = bpy.data.lights.new("Key", "SUN"); sun_d.energy = 2.6; sun_d.angle = math.radians(16); sun_d.color = (1.0, 0.95, 0.86)
    sun = bpy.data.objects.new("Key", sun_d); scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(48), 0, math.radians(-35))
    fill_d = bpy.data.lights.new("Fill", "SUN"); fill_d.energy = 0.6; fill_d.angle = math.radians(35); fill_d.color = (0.75, 0.84, 1.0)
    fill = bpy.data.objects.new("Fill", fill_d); scene.collection.objects.link(fill)
    fill.rotation_euler = (math.radians(65), 0, math.radians(130))

    # warm interior practicals
    for (x, y, z, e, r) in [(17.0, 3.6, 2.6, 260, 7), (16.0, 8.8, 2.4, 200, 8), (11.5, 13.6, 2.6, 260, 8),
                            (3.8, 13.4, 2.5, 180, 6), (21.6, 13.0, 2.5, 160, 5), (25.4, 14.0, 2.3, 140, 5),
                            (8.8, 3.6, 2.2, 110, 4), (12.8, 3.6, 2.2, 110, 4), (21.2, 3.6, 2.2, 110, 4),
                            (25.2, 3.6, 2.2, 110, 4), (29.2, 3.6, 2.2, 110, 4), (3.8, 3.6, 2.2, 110, 4)]:
        ld = bpy.data.lights.new("Warm", "POINT"); ld.energy = e; ld.color = (1.0, 0.82, 0.58); ld.shadow_soft_size = r * 0.4
        lo = bpy.data.objects.new("Warm", ld); lo.location = (x, y, z); scene.collection.objects.link(lo)

    # camera: ortho, az 45, el 50, fit building
    cam_d = bpy.data.cameras.new("Cam"); cam_d.type = "ORTHO"
    cam = bpy.data.objects.new("Cam", cam_d); scene.collection.objects.link(cam); scene.camera = cam
    az, el = math.radians(45), math.radians(50)
    V = Vector((math.cos(az) * math.cos(el), -math.sin(az) * math.cos(el), math.sin(el)))
    R = Vector((math.cos(az), math.sin(az), 0.0))  # screen right
    U = V.cross(R).normalized()                     # screen up (+z)
    pts = [Vector((x, y, z)) for x in (0, 32) for y in (0, 18) for z in (0, 2.6)]
    xs = [p.dot(R) for p in pts]; ys = [p.dot(U) for p in pts]
    cx = (max(xs) + min(xs)) / 2; cy = (max(ys) + min(ys)) / 2
    center = R * cx + U * cy
    aspect = scene.render.resolution_x / scene.render.resolution_y
    span_w = max(xs) - min(xs); span_h = max(ys) - min(ys)
    cam_d.ortho_scale = max(span_w, span_h * aspect) * 1.035
    cam.location = center + V * 60.0
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()

    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print("RENDERED", out_path)


def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    mode = args[0] if args else "draft"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()
    slab("ground", -40, -40, 72, 58, 0.1, -0.02, "void", rough=1.0)
    build_shell()
    build_rooms()
    out = os.path.join(TMP, "crestwood_hall_draft.png" if mode == "draft" else "crestwood_hall_final.png")
    setup_and_render(out, draft=(mode == "draft"))
    print("CRESTWOOD_FACTORY_DONE")


if __name__ == "__main__":
    main()
