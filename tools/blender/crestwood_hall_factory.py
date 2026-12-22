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
            box("door_post", sx, y, h / 2.0, 0.085, t, h, "wood_deep", bevel=0.012)
        box("door_lintel", cx, y, h, width + 0.25, t, 0.085, "wood_deep", bevel=0.012)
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
            box("door_post", cx, sy, h / 2.0, t, 0.085, h, "wood_deep", bevel=0.012)
        box("door_lintel", cx, y, h, t, width + 0.32, 0.11, "wood_dark", bevel=0.012)


def rug(x, y, sx, sy, color, border=None, z=0.08):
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
    # Single bed: 1.0 m wide (X) x 2.1 m long (Y); yaw 0 -> head at +y.
    def b(nm, dx, dy, dz, sx, sy, sz, c):
        x2 = x + dx * math.cos(yaw) - dy * math.sin(yaw)
        y2 = y + dx * math.sin(yaw) + dy * math.cos(yaw)
        box(nm, x2, y2, dz, sx, sy, sz, c, bevel=0.03, rot_z=yaw)
    for dx in (-0.42, 0.42):
        for dy in (-0.92, 0.92):
            b("bed_leg", dx, dy, 0.065, 0.08, 0.08, 0.13, "leg")
    b("bed_frame", 0, 0, 0.17, 1.02, 2.08, 0.2, "wood_dark")
    b("bed_mattress", 0, 0, 0.38, 0.92, 1.96, 0.2, "cream")
    b("bed_blanket", 0, -0.24, 0.475, 0.955, 1.22, 0.09, blanket)
    b("bed_fold", 0, 0.34, 0.50, 0.955, 0.14, 0.075, "cream")
    b("bed_pillow", 0, 0.70, 0.49, 0.62, 0.38, 0.14, pillow)
    b("bed_head", 0, 1.02, 0.60, 1.08, 0.1, 0.86, "wood")
    b("bed_foot", 0, -1.03, 0.33, 1.02, 0.07, 0.26, "wood")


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
    box("wardrobe", x, y, 0.9, 0.95, 0.5, 1.8, color, bevel=0.025)
    for s in (-1, 1):
        box("wardrobe_door", x + s * 0.23, y - 0.255, 0.95, 0.42, 0.03, 1.55, "wood", bevel=0.01)
        sphere("wardrobe_knob", x + s * 0.06, y - 0.28, 0.95, 0.025, "brass")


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
    slab("wall_w", 0.0, 0.0, 0.8, YT1, 0.8, 1.35, "cream")
    # south wall low with entrance gap x 16.0..18.0
    slab("wall_s_a", 0.0, 0.0, 16.0, 0.8, 0.8, NEAR_H, "cream")
    slab("wall_s_b", 18.0, 0.0, 32.0, 0.8, 0.8, NEAR_H, "cream")
    slab("wall_e", 31.2, 0.8, 32.0, 17.2, 0.8, NEAR_H, "cream")
    # north wall picture rail / trim
    slab("trim_n", 0.8, YT1 - 0.06, 31.2, YT1, 0.14, 1.0, "wood_dark")
    slab("trim_w", 0.8, 0.8, 0.86, YT1 - 0.06, 0.14, 1.3, "wood_dark")
    # back-wall windows (inner face) at z 1.45..2.35, 1.3 m wide with frames/curtains
    for wx, wcurtain in [(3.8, "amber"), (10.0, "teal"), (15.6, "teal"), (21.6, "pale_blue"), (25.4, "mustard"), (29.2, "wood_dark")]:
        box("win_frame", wx, YT1 - 0.04, 1.9, 1.42, 0.08, 1.0, "wood_deep", bevel=0.02)
        box("win_glass", wx, YT1 - 0.085, 1.9, 1.22, 0.04, 0.8, "pale_blue", bevel=0.01, rough=0.15)
        box("win_mull_v", wx, YT1 - 0.11, 1.9, 0.05, 0.03, 0.8, "wood_deep", bevel=0.01)
        box("win_mull_h", wx, YT1 - 0.11, 1.9, 1.22, 0.03, 0.05, "wood_deep", bevel=0.01)
        box("win_sill", wx, YT1 - 0.12, 1.38, 1.55, 0.16, 0.07, "wood_dark", bevel=0.015)
        box("win_curtain_l", wx - 0.82, YT1 - 0.13, 1.88, 0.24, 0.06, 1.25, wcurtain, bevel=0.03)
        box("win_curtain_r", wx + 0.82, YT1 - 0.13, 1.88, 0.24, 0.06, 1.25, wcurtain, bevel=0.03)
        box("win_rod", wx, YT1 - 0.14, 2.53, 1.95, 0.05, 0.05, "brass", bevel=0.01)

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
                   open_deg=-24 if rid in ("kitchen", "bathroom") else 30)

    # front entrance: portal + open double glass doors + EXIT sign + mat
    for sx in (15.95, 18.05):
        box("ent_post", sx, 0.4, 1.175, 0.16, 0.16, 2.35, "wood_deep", bevel=0.02)
    box("ent_lintel", 17.0, 0.4, 2.35, 2.5, 0.2, 0.16, "wood_deep", bevel=0.02)
    box("ent_sign_plate", 17.0, 0.06, 2.52, 1.7, 0.07, 0.30, "ink", bevel=0.02)
    box("ent_sign", 17.0, 0.01, 2.52, 1.35, 0.03, 0.14, "amber", bevel=0.01, emit=4.0)
    for lx in (15.5, 18.5):
        box("ent_lamp", lx, 0.36, 1.85, 0.12, 0.12, 0.24, "amber", bevel=0.03, emit=5.0)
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
    bed(2.6, 5.75, "olive")
    desk(5.4, 5.6)
    shelf(2.0, 1.3, yaw=0, colors=("wood_dark", "red_dark", "olive", "cream"))
    box("daniel_board", 4.6, 5.9, 0.86, 1.3, 0.06, 0.75, "cork", bevel=0.02)
    rug(3.6, 3.4, 2.4, 1.8, "olive", "wood_light")
    box("daniel_box", 1.5, 4.5, 0.3, 0.6, 0.45, 0.5, "wood_dark", bevel=0.03)

    # ---- Alex (6.8..10.8)
    bed(8.0, 5.75, "teal")
    shelf(8.0, 1.3, yaw=0, colors=("teal", "red", "amber", "cream", "blue"))
    desk(9.8, 5.7); chair(9.8, 4.9, "teal")
    wardrobe(9.95, 1.6)
    rug(8.9, 3.5, 1.8, 1.4, "red", "amber")

    # ---- Jordan (10.8..14.8)
    bed(12.0, 5.75, "crimson")
    shelf(12.0, 1.3, yaw=0, colors=("crimson", "red_dark", "cream", "wood_dark", "amber"))
    desk(13.8, 5.7); chair(13.8, 4.9, "crimson")
    wardrobe(13.95, 1.6)
    rug(12.9, 3.5, 1.8, 1.4, "teal", "cream")
    box("jordan_scripts", 12.6, 4.1, 0.51, 0.45, 0.35, 0.12, "paper", bevel=0.02)

    # ---- Lobby (14.8..19.2)
    slab("lobby_rug", 15.6, 2.1, 18.4, 5.2, 0.03, 0.09, "red_dark")
    box("lobby_rug_in", 17.0, 3.65, 0.095, 2.3, 2.6, 0.012, "crimson", bevel=0.0)
    # reception desk (left) + bench (right) + noticeboard on west side wall
    box("reception", 15.35, 5.6, 0.5, 1.1, 0.6, 1.0, "wood_dark", bevel=0.04)
    slab("reception_top", 14.74, 5.26, 15.96, 5.94, 0.08, 1.04, "wood")
    box("bench_seat", 18.55, 5.6, 0.42, 0.55, 1.5, 0.12, "teal", bevel=0.04)
    box("bench_back", 18.88, 5.6, 0.85, 0.1, 1.5, 0.7, "teal", bevel=0.03)
    box("noticeboard", 14.92, 3.2, 1.2, 0.07, 1.7, 1.0, "cork", bevel=0.02)
    for i, (dy, col) in enumerate([(-0.45, "paper"), (0.3, "amber"), (0.55, "cream")]):
        box("note", 14.97, 3.2 + dy, 1.45 - i * 0.12, 0.02, 0.32, 0.26, col, bevel=0.0)
    plant(15.3, 1.4, 1.05); plant(18.7, 1.4, 1.05)
    sconce(17.0, 7.3, side=0)

    # ---- Sam (19.2..23.2)
    bed(20.4, 5.75, "navy")
    shelf(20.4, 1.3, yaw=0, colors=("slate", "navy", "slate_light", "teal_dark", "blue"))
    desk(22.2, 5.7); chair(22.2, 4.9, "navy")
    wardrobe(22.35, 1.6, "slate_dark")
    rug(21.3, 3.5, 1.8, 1.4, "navy", "slate_light")
    box("sam_laptop", 22.1, 5.6, 0.79, 0.4, 0.3, 0.06, "slate_dark", bevel=0.02)

    # ---- Riley (23.2..27.2)
    bed(24.4, 5.75, "pale_blue", pillow="white")
    shelf(24.4, 1.3, yaw=0, colors=("pale_blue", "cream", "blue", "slate_light", "white"))
    desk(26.2, 5.7); chair(26.2, 4.9, "pale_blue")
    box("riley_locker", 26.3, 1.6, 0.95, 1.0, 0.55, 1.9, "cream", bevel=0.025)
    rug(25.3, 3.5, 1.8, 1.4, "pale_blue", "white")

    # ---- Casey (27.2..31.2)
    bed(28.4, 5.75, "teal_light")
    shelf(28.4, 1.3, yaw=0, colors=("teal", "ochre", "amber", "cream", "teal_dark"))
    desk(30.2, 5.7); chair(30.2, 4.9, "ochre")
    box("casey_easel", 30.1, 1.9, 0.8, 0.75, 0.08, 1.5, "paper", bevel=0.02, rot_z=math.radians(12))
    rug(29.3, 3.5, 1.8, 1.4, "teal", "ochre")

    # ---- Morgan north (23.5..27.3, y 10..17.2)
    bed(24.6, 15.1, "charcoal", yaw=math.pi, pillow="cream")
    shelf(25.0, 16.55, yaw=0, colors=("charcoal", "mustard", "wood_dark", "amber", "cream"))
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
    box("pool_table", 16.6, 13.6, 0.70, 2.4, 1.2, 0.16, "wood_dark", bevel=0.03)
    slab("pool_felt", 15.52, 13.07, 17.68, 14.13, 0.03, 0.80, "green")
    slab("pool_rail_a", 15.44, 12.99, 17.76, 13.07, 0.06, 0.86, "wood_deep")
    slab("pool_rail_b", 15.44, 14.13, 17.76, 14.21, 0.06, 0.86, "wood_deep")
    slab("pool_rail_c", 15.44, 12.99, 15.52, 14.21, 0.06, 0.86, "wood_deep")
    slab("pool_rail_d", 17.68, 12.99, 17.76, 14.21, 0.06, 0.86, "wood_deep")
    for dx in (-1.05, 1.05):
        for dy in (-0.45, 0.45):
            box("pool_leg", 16.6 + dx, 13.6 + dy, 0.31, 0.14, 0.14, 0.62, "wood_dark", bevel=0.02)
    shelf(7.3, 16.9, yaw=0, w=1.5, colors=("teal", "red", "amber", "cream", "blue", "sage"))
    plant(19.2, 16.6, 1.15); plant(7.5, 10.9, 0.95)
    sconce(11.0, 17.1, side=0); sconce(16.0, 17.1, side=0)
    lamp(8.25, 10.95, 1.6)
    chair(10.2, 11.3, "sage", yaw=math.radians(180))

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
    # 3 shower stalls along the north wall
    for i in range(3):
        sx = 20.35 + i * 1.05
        box("shower_tray", sx, 16.0, 0.14, 1.02, 1.35, 0.16, "white", bevel=0.03)
        box("shower_panel", sx, 15.32, 0.95, 1.0, 0.05, 1.86, "teal_light", bevel=0.01, rough=0.35)
        box("shower_head", sx, 16.45, 2.05, 0.14, 0.2, 0.08, "slate_light", bevel=0.02)
        cyl("shower_pipe", sx, 16.62, 1.5, 0.025, 0.55, "slate_light", 8)
    # vanity row along the west wall, facing camera
    slab("vanity_top", 19.85, 11.0, 20.75, 14.6, 0.08, 0.95, "white")
    box("vanity_body", 20.2, 12.8, 0.45, 0.6, 3.5, 0.86, "teal_dark", bevel=0.03)
    for yy in (11.5, 12.75, 14.0):
        box("basin", 20.25, yy, 0.98, 0.5, 0.5, 0.08, "white", bevel=0.05)
        cyl("tap", 20.05, yy, 0.98, 0.02, 0.16, "slate_light", 8)
    box("vanity_mirror", 20.02, 12.75, 1.75, 0.05, 2.9, 0.9, "slate_light", bevel=0.015, rough=0.15)
    # toilet on the east side + towel rail
    box("toilet_tank", 22.95, 12.95, 0.5, 0.5, 0.25, 0.85, "white", bevel=0.04)
    cyl("toilet_bowl", 22.95, 12.55, 0.0, 0.26, 0.42, "white", 18, rough=0.4)
    box("towel_rail", 23.3, 14.6, 1.35, 0.06, 1.0, 0.07, "slate_light", bevel=0.02)
    box("towel", 23.26, 14.6, 1.05, 0.05, 0.7, 0.6, "pale_blue", bevel=0.03)
    rug(21.55, 12.9, 1.7, 1.0, "pale_blue", "white")

    # ---- Stairwell north (27.3..31.2, y 10..17.2)
    # flight rises north: 11 steps (rise 0.16, run 0.36), thin landing at top
    _n, _rise, _run = 11, 0.16, 0.36
    for i in range(_n):
        z_top = (i + 1) * _rise
        col = "wood_light" if i % 2 == 0 else "wood"
        box("step", 29.45, 11.0 + i * _run, z_top / 2.0, 1.75, _run + 0.02, z_top, col, bevel=0.015)
    top_z = _n * _rise
    box("landing", 29.85, 15.3, top_z - 0.09, 2.05, 1.9, 0.18, "wood_dark", bevel=0.02)
    # balusters + handrail posts along the open (west) edge
    for i in range(_n + 1):
        h = (i + 0.7) * _rise
        box("baluster", 28.55, 11.0 + i * _run, h / 2.0, 0.05, 0.05, h, "brass", bevel=0.008)
    box("rail_post", 28.55, 10.82, 0.62, 0.09, 0.09, 1.24, "wood_dark", bevel=0.012)
    box("rail_top_post", 28.55, 15.08, 1.25, 0.09, 0.09, 1.25, "wood_dark", bevel=0.012)
    # rug at stair foot
    rug(29.45, 10.6, 1.5, 0.8, "red_dark", "amber")


# ---- plate mapping (final 1280x720 gameplay coordinates) -------------------
CAM_EL = math.radians(56.0)
CAM_SIN, CAM_COS = math.sin(CAM_EL), math.cos(CAM_EL)
ORTHO_WIDTH = 33.6            # metres visible across the 16:9 width
TARGET_Z = 0.485              # keeps wall-top .. front-mat centred vertically
PLATE_W, PLATE_H = 1280, 720
S_PX = PLATE_W / ORTHO_WIDTH  # 38.095 px per metre (horizontal)


def to_plate(xm, ym):
    """Floor point (metres) -> plate pixel coords (1280x720 gameplay space)."""
    px = PLATE_W / 2.0 + (xm - 16.0) * S_PX
    py = PLATE_H / 2.0 - ((ym - 9.0) * CAM_SIN + (0.0 - TARGET_Z) * CAM_COS) * S_PX
    return round(px, 1), round(py, 1)


def export_layout(path):
    import json
    rooms = {}
    for rid, x0, x1 in SOUTH_ROOMS:
        rooms[rid] = {"x0": x0, "x1": x1, "y0": YT0, "y1": COR_Y0,
                      "center": to_plate((x0 + x1) / 2, (YT0 + COR_Y0) / 2)}
    for rid, x0, x1 in NORTH_ROOMS:
        rooms[rid] = {"x0": x0, "x1": x1, "y0": COR_Y1, "y1": YT1,
                      "center": to_plate((x0 + x1) / 2, (COR_Y1 + YT1) / 2)}
    doors = []
    for rid, (cx, w) in DOORS_SOUTH.items():
        doors.append({"room": rid, "pos_m": [cx, COR_Y0], "pos": to_plate(cx, COR_Y0), "width": w,
                      "kind": "entrance" if rid == "lobby" else "room"})
    for rid, (cx, w) in DOORS_NORTH.items():
        doors.append({"room": rid, "pos_m": [cx, COR_Y1], "pos": to_plate(cx, COR_Y1), "width": w, "kind": "room"})
    front = {"room": "campus", "pos_m": [17.0, 0.35], "pos": to_plate(17.0, 0.35), "width": 1.9, "kind": "entrance"}
    markers = {"corridor": to_plate(16.0, 8.75), "lobby_spawn": to_plate(17.0, 2.6), "stairs": to_plate(29.25, 13.4)}
    data = {"units": "plate pixels 1280x720; floor metres = building plan metres",
            "building_m": [32.0, 18.0], "px_per_m_x": S_PX, "px_per_m_y": S_PX * CAM_SIN,
            "camera": {"az_deg": 0, "el_deg": 56, "ortho_width_m": ORTHO_WIDTH, "target_m": [16.0, 9.0, TARGET_Z]},
            "rooms": rooms, "doors": doors, "front_door": front, "markers": markers}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    print("LAYOUT", path)


def setup_and_render(out_path, draft=True):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8 if draft else 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1280 if draft else 1600
    scene.render.resolution_y = 720 if draft else 900
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

    world = bpy.data.worlds.new("W"); scene.world = world; world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.16, 0.17, 0.20, 1.0)
    bg.inputs[1].default_value = 0.40

    sun_d = bpy.data.lights.new("Key", "SUN"); sun_d.energy = 3.0; sun_d.angle = math.radians(14); sun_d.color = (1.0, 0.95, 0.86)
    sun = bpy.data.objects.new("Key", sun_d); scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(48), 0, math.radians(-35))
    fill_d = bpy.data.lights.new("Fill", "SUN"); fill_d.energy = 0.5; fill_d.angle = math.radians(35); fill_d.color = (0.75, 0.84, 1.0)
    fill = bpy.data.objects.new("Fill", fill_d); scene.collection.objects.link(fill)
    fill.rotation_euler = (math.radians(65), 0, math.radians(130))

    # warm interior practicals
    for (x, y, z, e, r) in [(17.0, 3.6, 2.6, 260, 7), (16.0, 8.8, 2.4, 200, 8), (11.5, 13.6, 2.6, 260, 8),
                            (3.8, 13.4, 2.5, 180, 6), (21.6, 13.0, 2.5, 160, 5), (25.4, 14.0, 2.3, 140, 5),
                            (8.8, 3.6, 2.2, 110, 4), (12.8, 3.6, 2.2, 110, 4), (21.2, 3.6, 2.2, 110, 4),
                            (25.2, 3.6, 2.2, 110, 4), (29.2, 3.6, 2.2, 110, 4), (3.8, 3.6, 2.2, 110, 4)]:
        ld = bpy.data.lights.new("Warm", "POINT"); ld.energy = e; ld.color = (1.0, 0.82, 0.58); ld.shadow_soft_size = r * 0.4
        lo = bpy.data.objects.new("Warm", ld); lo.location = (x, y, z); scene.collection.objects.link(lo)

    # camera: front-facing elevated top-down (az 0, el 56) so plan axes stay
    # screen-aligned for the 2D top-down gameplay layer (style contract sec. 1).
    cam_d = bpy.data.cameras.new("Cam"); cam_d.type = "ORTHO"
    cam_d.ortho_scale = ORTHO_WIDTH
    cam = bpy.data.objects.new("Cam", cam_d); scene.collection.objects.link(cam); scene.camera = cam
    V = Vector((0.0, -CAM_COS, CAM_SIN))
    target = Vector((16.0, 9.0, TARGET_Z))
    cam.location = target + V * 60.0
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()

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
    export_layout(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "docs", "crestwood_layout.json"))
    out = os.path.join(TMP, "crestwood_hall_draft.png" if mode == "draft" else "crestwood_hall_final.png")
    setup_and_render(out, draft=(mode == "draft"))
    print("CRESTWOOD_FACTORY_DONE")


if __name__ == "__main__":
    main()
