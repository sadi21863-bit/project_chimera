"""Full 3D cutaway room plates (J07+).

Builds real-scale rooms in metres, rendered with the locked room camera
(orthographic, azimuth 45 deg, elevation 35.264 deg = true isometric, same
screen convention as the old room plates) and transparent film so the diorama
floats on charcoal after tools/finish_room_plate.py composites it.

Projection (plate 720x600 units; logical gameplay rect 192x160 at 3.75 px/unit):
    px = CX + PX_M * (x - y) / sqrt(2)
    py = CY - PX_M * (x + y) / sqrt(6) - PX_M * 2z / sqrt(6)
with PX_M ~104.46 px/m for a 4.8 x 4.0 m room (floor diamond 650 px wide).
The companion layout JSON (docs/room_layouts/<room>.json) carries every
logical-space position (spawn, exit door, search point, furniture colliders and
diamond wall segments) so tools/apply_room_layout.py can wire the Godot scene.

Usage:
    blender -b --factory-startup --python tools/blender/room_factory.py -- bedroom_1 draft
    blender -b --factory-startup --python tools/blender/room_factory.py -- bedroom_1 final
    blender -b --factory-startup --python tools/blender/room_factory.py -- bedroom_2 final night,overhead
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

# --------------------------------------------------------------------------- constants
BASE_ROOM_W, BASE_ROOM_D = 4.8, 4.0
ROOM_W, ROOM_D = BASE_ROOM_W, BASE_ROOM_D
WALL_H = 2.12
EL_DEG = 35.264389682754654
EL = math.radians(EL_DEG)
SIN_E, COS_E = math.sin(EL), math.cos(EL)  # 0.57735, 0.81650

PLATE_W, PLATE_H = 720, 600
LOG_W, LOG_H = 192.0, 160.0
UNIT = PLATE_W / LOG_W  # 3.75 plate px per logical unit
FLOOR_DIAMOND_PX = 650.0
PX_M = FLOOR_DIAMOND_PX / ((ROOM_W + ROOM_D) / math.sqrt(2.0))  # ~104.46 plate px / m
CX = PLATE_W * 0.5 - PX_M * (ROOM_W - ROOM_D) / (2.0 * math.sqrt(2.0))
CY = 582.0  # plate y of the near floor corner (0,0)
ORTHO_W_M = PLATE_W / PX_M

# Per-room floor footprints sharing the 720x600 plate. The floor diamond stays
# 650 px wide; longer/shallower rooms just scale PX_M down (true iso).
ROOM_FRAMES = {
    "hallway": {"w": 10.6, "d": 4.0, "cy": 545.0},
    "landing": {"w": 12.8, "d": 4.2, "cy": 538.0},
}


def configure_frame(room_id: str) -> None:
    """Set ROOM_W/ROOM_D and projection constants for the room being built."""
    global ROOM_W, ROOM_D, PX_M, CX, CY, ORTHO_W_M
    frame = ROOM_FRAMES.get(room_id)
    ROOM_W = float(frame["w"]) if frame else BASE_ROOM_W
    ROOM_D = float(frame["d"]) if frame else BASE_ROOM_D
    CY = float(frame["cy"]) if frame else 582.0
    PX_M = FLOOR_DIAMOND_PX / ((ROOM_W + ROOM_D) / math.sqrt(2.0))
    CX = PLATE_W * 0.5 - PX_M * (ROOM_W - ROOM_D) / (2.0 * math.sqrt(2.0))
    ORTHO_W_M = PLATE_W / PX_M

ROOT = Path(__file__).resolve().parents[2]
TMP = Path(os.environ.get("TEMP", "/tmp")) / "opencode"
LAYOUT_DIR = ROOT / "docs" / "room_layouts"

PAL = {
    "honey": "#b58a63", "honey2": "#ac815b", "honey3": "#b98e67",
    "wall": "#d9cdb6", "wall_side": "#cfc2aa",
    "wood": "#b5896a", "wood_light": "#c9a37a", "wood_dark": "#7e5a3e", "wood_deep": "#584032",
    "leg": "#2f2a24",
    "teal": "#4e7470", "teal_light": "#6f948c", "teal_dark": "#30585e", "teal_deep": "#446864",
    "cream": "#ded4bc", "paper": "#eae2ce", "white": "#e9e4d9", "cork": "#9c7650",
    "red": "#a6584c", "red_dark": "#8f3b3f", "red_field": "#97493f", "crimson": "#8f3b3f",
    "blue": "#688488", "navy": "#3b5266", "slate": "#66727a", "slate_dark": "#3e4a52",
    "slate_light": "#8c989e", "amber": "#c68e4e", "brass": "#c4a460", "brown_brass": "#a2814a",
    "sage": "#808e85", "olive": "#6f7a4d", "charcoal": "#4f5357", "pale_blue": "#a9c0c8",
    "green": "#5e8a5c", "leaf": "#5c8a5a", "terracotta": "#b5714f",
    "screen_off": "#263238",
    # Jordan's Room (J08)
    "jfloor": "#8f6a4c", "jfloor2": "#856046", "jfloor3": "#987050",
    "jwall": "#d6c6ae", "jcrimson": "#7a3b3c", "jcrimson_dark": "#6b3233",
    "jcrimson_light": "#9c4a4c", "wine": "#5c262a", "crimson_light": "#a8504f",
    # Sam's Room (J09): cool grey planks, pale cool wall, navy wainscot, blue/teal tech accents
    "sfloor": "#858a8a", "sfloor2": "#7c8181", "sfloor3": "#8e9393",
    "swall": "#d3d6d2",
    "sn_navy": "#3b5266", "sn_navy_dark": "#2c3f50", "sn_navy_deep": "#22313f",
    "sn_blue": "#5f8fb4", "sn_sky": "#8fc1dc", "sn_ice": "#c4e0ee",
    "sn_teal": "#4e7470", "sn_teal_light": "#6f9a96",
    "shoodie": "#6f93b0", "shoodie_dark": "#4c6a82", "shoodie_light": "#9bbdd6",
    "sn_screen": "#12212e", "sn_cyan": "#5fd6e6", "sn_space": "#1d2b4a",
    # Crestwood Hall Lobby (J06)
    "lobby_floor": "#a67f5c", "lobby_floor2": "#9c7654", "lobby_floor3": "#b08864",
    "lobby_wains": "#584032", "lobby_wains_dark": "#44322a", "lobby_green": "#1d3b2a",
}
_mats: dict = {}


# --------------------------------------------------------------------------- projection
def floor_to_plate(x: float, y: float, z: float = 0.0):
    px = CX + PX_M * (x - y) / math.sqrt(2.0)
    py = CY - PX_M * (x + y) / math.sqrt(6.0) - PX_M * 2.0 * z / math.sqrt(6.0)
    return px, py


def fl(x: float, y: float):
    """Floor metres -> logical gameplay coords (192 x 160, origin top-left)."""
    px, py = floor_to_plate(x, y, 0.0)
    return [round(px / UNIT, 2), round(py / UNIT, 2)]


def plate_target():
    a = (PLATE_W * 0.5 - CX) * math.sqrt(2.0) / PX_M   # target_x - target_y
    b = (CY - PLATE_H * 0.5) * math.sqrt(6.0) / PX_M   # target_x + target_y
    return (a + b) * 0.5, (b - a) * 0.5


# --------------------------------------------------------------------------- materials / primitives
def _hex_lin(hexstr: str):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def mat(color: str, rough: float = 0.78, metallic: float = 0.0, emit: float = 0.0):
    key = (color, round(rough, 3), round(metallic, 3), round(emit, 3))
    if key in _mats:
        return _mats[key]
    hexstr = PAL.get(color, color)
    m = bpy.data.materials.new(color)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    r, g, bl = _hex_lin(hexstr)
    b.inputs["Base Color"].default_value = (r, g, bl, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if emit > 0:
        b.inputs["Emission Color"].default_value = (r, g, bl, 1.0)
        b.inputs["Emission Strength"].default_value = emit
    _mats[key] = m
    return m


def _finish(o, color, bevel, rough, metallic, emit):
    o.data.materials.append(mat(color, rough, metallic, emit))
    if bevel > 0:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = "ANGLE"
    return o


def box(name, cx, cy, cz, sx, sy, sz, color, bevel=0.02, rot_z=0.0, rot=None,
        rough=0.78, metallic=0.0, emit=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz))
    o = bpy.context.object
    o.name = name
    o.scale = (sx, sy, sz)
    if rot is not None:
        o.rotation_euler = rot
    elif rot_z:
        o.rotation_euler = (0.0, 0.0, rot_z)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    b = min(bevel, min(sx, sy, sz) * 0.38) if bevel > 0 else 0.0
    return _finish(o, color, b, rough, metallic, emit)


def slab(name, x0, y0, x1, y1, z0, z1, color, bevel=0.0, rough=0.78, metallic=0.0, emit=0.0):
    return box(name, (x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5,
               abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), color, bevel, 0.0, None, rough, metallic, emit)


def cyl(name, x, y, z0, r, h, color, verts=24, r2=None, rot=None, rough=0.7,
        metallic=0.0, emit=0.0, zc=None):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h,
                                            location=(x, y, zc if zc is not None else z0 + h * 0.5))
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r2, depth=h,
                                        location=(x, y, zc if zc is not None else z0 + h * 0.5))
    o = bpy.context.object
    o.name = name
    if rot is not None:
        o.rotation_euler = rot
    return _finish(o, color, 0.0, rough, metallic, emit)


def cyl_x(name, cx, cy, cz, r, length, color, verts=20, rough=0.6, metallic=0.0, emit=0.0):
    return cyl(name, cx, cy, 0.0, r, length, color, verts=verts, rough=rough,
               metallic=metallic, emit=emit, rot=(0.0, math.pi / 2.0, 0.0), zc=cz)


def cyl_y(name, cx, cy, cz, r, length, color, verts=20, rough=0.6, metallic=0.0, emit=0.0):
    return cyl(name, cx, cy, 0.0, r, length, color, verts=verts, rough=rough,
               metallic=metallic, emit=emit, rot=(math.pi / 2.0, 0.0, 0.0), zc=cz)


def sphere(name, x, y, z, r, color, scale=(1.0, 1.0, 1.0), rough=0.65, emit=0.0, rot=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=10, radius=r, location=(x, y, z))
    o = bpy.context.object
    o.name = name
    o.scale = scale
    if rot is not None:
        o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.materials.append(mat(color, rough, 0.0, emit))
    return o


def text3d(name, body, x, y, z, size, color, rot, extrude=0.004, align="CENTER", emit=0.0):
    """Small planar 3D text (signage). Default text plane faces +Z; pass rot."""
    bpy.ops.object.text_add(location=(x, y, z), rotation=rot)
    o = bpy.context.object
    o.name = name
    o.data.body = body
    o.data.size = size
    o.data.extrude = extrude
    o.data.align_x = align
    o.data.align_y = "CENTER"
    o.data.materials.append(mat(color, 0.45, 0.0, emit))
    return o


def local(cx, cy, yaw, dx, dy):
    c, s = math.cos(yaw), math.sin(yaw)
    return cx + dx * c - dy * s, cy + dx * s + dy * c


# --------------------------------------------------------------------------- room shell
def build_shell(night: bool):
    W, D, H = ROOM_W, ROOM_D, WALL_H
    T = 0.16
    # plinth + subfloor + planks
    slab("plinth", -0.24, -0.24, W + 0.24, D + 0.24, -0.20, 0.0, "wood_deep", bevel=0.025, rough=0.72)
    slab("subfloor", 0.0, 0.0, W, D, 0.0, 0.011, "leg", rough=0.9)
    rng = random.Random(7)
    rows = 15
    rh = D / rows
    for i in range(rows):
        y0 = i * rh + 0.0025
        y1 = (i + 1) * rh - 0.0025
        if i % 2 == 0:
            cuts = [rng.uniform(1.15, 1.85), rng.uniform(2.85, 3.55)]
        else:
            cuts = [rng.uniform(1.6, 3.1)]
        xs = [0.0] + cuts + [W]
        for j in range(len(xs) - 1):
            x0 = xs[j] + (0.0025 if j > 0 else 0.0)
            x1 = xs[j + 1] - (0.0025 if j < len(xs) - 2 else 0.0)
            col = ("honey", "honey2", "honey3")[rng.randrange(3)]
            slab("plank", x0, y0, x1, y1, 0.011, 0.02, col, bevel=0.004, rough=0.7)

    # ---- left wall (y = D .. D+T) with window opening
    wx0, wx1, wz0, wz1 = 1.95, 3.15, 1.08, 1.98
    slab("wall_l_a", -T, D, wx0, D + T, 0.0, H, "wall", bevel=0.015)
    slab("wall_l_b", wx1, D, W, D + T, 0.0, H, "wall", bevel=0.015)
    slab("wall_l_below", wx0, D, wx1, D + T, 0.0, wz0, "wall")
    slab("wall_l_above", wx0, D, wx1, D + T, wz1, H, "wall")
    # ---- right wall (x = W .. W+T) with door opening
    dy0, dy1, dh = 0.55, 1.50, 2.02
    slab("wall_r_near", W, -T, W + T, dy0, 0.0, H, "wall", bevel=0.015)
    slab("wall_r_far", W, dy1, W + T, D + T, 0.0, H, "wall", bevel=0.015)
    slab("wall_r_head", W, dy0, W + T, dy1, dh, H, "wall")
    # cut-wall top caps (left cap owns the corner so faces never overlap)
    slab("cap_l", -T - 0.02, D - 0.03, W + T + 0.02, D + T + 0.03, H, H + 0.05, "wood_dark", bevel=0.012)
    slab("cap_r", W - 0.03, -T - 0.02, W + T + 0.03, D - 0.03, H, H + 0.05, "wood_dark", bevel=0.012)

    # ---- wainscot + trims (left wall inner face y=D)
    slab("wains_l", 0.0, D - 0.016, W, D, 0.13, 1.03, "teal", rough=0.85)
    gx = 0.24
    while gx < W - 0.05:
        slab("bead_l", gx - 0.006, D - 0.022, gx + 0.006, D - 0.016, 0.13, 1.03, "teal_deep", rough=0.85)
        gx += 0.24
    slab("rail_l", 0.0, D - 0.05, W, D, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("base_l", 0.0, D - 0.05, W, D, 0.02, 0.13, "wood_deep", bevel=0.012)
    # right wall inner face x=W (split around the door)
    for ya, yb, tag in ((0.0, dy0, "near"), (dy1, D - 0.016, "far")):
        slab("wains_r_" + tag, W - 0.016, ya, W, yb, 0.13, 1.03, "teal", rough=0.85)
        gy = 0.24
        while gy < D - 0.05:
            if ya <= gy <= yb:
                slab("bead_r", W - 0.022, gy - 0.006, W - 0.016, gy + 0.006, 0.13, 1.03, "teal_deep", rough=0.85)
            gy += 0.24
    slab("rail_r_near", W - 0.05, 0.0, W, dy0, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("rail_r_far", W - 0.05, dy1, W, D - 0.05, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("base_r_near", W - 0.05, 0.0, W, dy0, 0.02, 0.13, "wood_deep", bevel=0.012)
    slab("base_r_far", W - 0.05, dy1, W, D - 0.05, 0.02, 0.13, "wood_deep", bevel=0.012)

    # ---- window (left wall)
    if night:
        glass_low, glass_low_e = "#2a4168", 0.55
        glass_hi, glass_hi_e = "#1a2c4f", 0.40
    else:
        glass_low, glass_low_e = "#d7e4ea", 1.45
        glass_hi, glass_hi_e = "#b7d2e8", 1.25
    # architrave
    slab("win_arch_l", wx0 - 0.065, D - 0.03, wx0, D + 0.02, wz0 - 0.05, wz1 + 0.06, "wood_deep", bevel=0.014)
    slab("win_arch_r", wx1, D - 0.03, wx1 + 0.065, D + 0.02, wz0 - 0.05, wz1 + 0.06, "wood_deep", bevel=0.014)
    slab("win_arch_t", wx0, D - 0.03, wx1, D + 0.02, wz1, wz1 + 0.06, "wood_deep", bevel=0.014)
    slab("win_sill", wx0 - 0.10, D - 0.16, wx1 + 0.10, D + 0.06, wz0 - 0.06, wz0, "wood_dark", bevel=0.016)
    # reveal linings
    slab("win_rev_l", wx0, D - 0.005, wx0 + 0.025, D + 0.11, wz0, wz1, "wood_dark", bevel=0.006)
    slab("win_rev_r", wx1 - 0.025, D - 0.005, wx1, D + 0.11, wz0, wz1, "wood_dark", bevel=0.006)
    slab("win_rev_t", wx0, D - 0.005, wx1, D + 0.11, wz1 - 0.025, wz1, "wood_dark", bevel=0.006)
    slab("win_rev_b", wx0, D - 0.005, wx1, D + 0.11, wz0, wz0 + 0.025, "wood_dark", bevel=0.006)
    # glass (two-tone sky) + sash / mullions
    zm = (wz0 + wz1) * 0.5
    slab("win_glass_lo", wx0, D + 0.095, wx1, D + 0.11, wz0, zm, glass_low, rough=0.25, emit=glass_low_e)
    slab("win_glass_hi", wx0, D + 0.095, wx1, D + 0.11, zm, wz1, glass_hi, rough=0.25, emit=glass_hi_e)
    sy0, sy1 = D + 0.045, D + 0.075
    slab("sash_t", wx0, sy0, wx1, sy1, wz1 - 0.045, wz1 - 0.02, "wood_dark", bevel=0.008)
    slab("sash_b", wx0, sy0, wx1, sy1, wz0 + 0.02, wz0 + 0.045, "wood_dark", bevel=0.008)
    slab("sash_l", wx0 + 0.02, sy0, wx0 + 0.045, sy1, wz0, wz1, "wood_dark", bevel=0.008)
    slab("sash_r", wx1 - 0.045, sy0, wx1 - 0.02, sy1, wz0, wz1, "wood_dark", bevel=0.008)
    xm = (wx0 + wx1) * 0.5
    slab("mull_v", xm - 0.02, sy0 - 0.005, xm + 0.02, sy1 + 0.005, wz0, wz1, "wood_dark", bevel=0.008)
    slab("mull_h", wx0, sy0 - 0.005, wx1, sy1 + 0.005, zm - 0.018, zm + 0.018, "wood_dark", bevel=0.008)

    # ---- curtains + rod (teal)
    rod_y, rod_z = D - 0.14, 2.06
    cyl_x("curtain_rod", (wx0 + wx1) * 0.5, rod_y, rod_z, 0.022, 1.84, "brass", rough=0.35, metallic=0.65)
    sphere("rod_fin_l", (wx0 + wx1) * 0.5 - 0.94, rod_y, rod_z, 0.045, "brass", rough=0.35)
    sphere("rod_fin_r", (wx0 + wx1) * 0.5 + 0.94, rod_y, rod_z, 0.045, "brass", rough=0.35)
    for pi, (pa, pb) in enumerate(((1.64, 2.02), (3.08, 3.46))):
        py0 = rod_y - 0.03
        slab("curtain_back", pa, py0, pb, py0 + 0.035, 0.58, 2.04, "teal", bevel=0.012, rough=0.92)
        n = 4
        for k in range(n):
            px = pa + 0.05 + (pb - pa - 0.10) * k / (n - 1)
            c = cyl("curtain_fold", px, py0 - 0.018 + 0.012 * (k % 2), 0.56, 0.052, 1.49,
                    "teal" if (k + pi) % 2 == 0 else "teal_dark", verts=14, rough=0.92)
            c.scale = (1.0, 0.72, 1.0)
        slab("curtain_hdr", pa - 0.01, py0 - 0.035, pb + 0.01, py0 + 0.03, 2.0, 2.045, "teal_dark", bevel=0.012)

    # ---- right-wall door: frame, open leaf, threshold
    slab("door_post_a", W - 0.04, dy0 - 0.075, W + T + 0.03, dy0, 0.0, dh + 0.075, "wood_deep", bevel=0.015)
    slab("door_post_b", W - 0.04, dy1, W + T + 0.03, dy1 + 0.075, 0.0, dh + 0.075, "wood_deep", bevel=0.015)
    slab("door_lintel", W - 0.04, dy0, W + T + 0.03, dy1, dh, dh + 0.075, "wood_deep", bevel=0.015)
    slab("door_threshold", W - 0.07, dy0, W + T + 0.02, dy1, 0.0, 0.03, "wood_dark", bevel=0.008)
    # open leaf, hinged on the far jamb, swung 70 deg into the room
    theta = math.radians(70.0)
    hinges = (W - 0.015, dy1)  # x, y
    ldx, ldy = -math.sin(theta), -math.cos(theta)
    lnx, lny = -ldy, ldx
    leaf_len = 0.92
    lcx = hinges[0] + ldx * leaf_len * 0.5
    lcy = hinges[1] + ldy * leaf_len * 0.5
    leaf_yaw = math.atan2(ldy, ldx)
    box("door_leaf", lcx, lcy, 1.0, leaf_len, 0.046, 1.95, "wood", bevel=0.014, rot_z=leaf_yaw)
    for side in (-1.0, 1.0):
        for tz, ph in ((1.42, 0.72), (0.62, 0.86)):
            px = hinges[0] + ldx * 0.46 + lnx * side * 0.032
            py = hinges[1] + ldy * 0.46 + lny * side * 0.032
            box("door_panel", px, py, tz, ph, 0.014, 0.56, "wood_light", bevel=0.012, rot_z=leaf_yaw)
    # knob near the free edge, both faces
    for side in (-1.0, 1.0):
        kx = hinges[0] + ldx * 0.83 + lnx * side * 0.055
        ky = hinges[1] + ldy * 0.83 + lny * side * 0.055
        sphere("door_knob", kx, ky, 1.0, 0.032, "brass", rough=0.35)
        sphere("door_knob_in", kx - lnx * side * 0.015, ky - lny * side * 0.015, 1.0, 0.02, "wood_dark")
    # small brass room-number plaque on the near wall strip beside the door
    slab("door_plate", W - 0.035, 0.16, W - 0.02, 0.40, 1.58, 1.76, "brown_brass", bevel=0.01, metallic=0.45, rough=0.45)
    slab("door_plate_slot", W - 0.04, 0.22, W - 0.03, 0.34, 1.65, 1.675, "slate_dark", bevel=0.0)

    # ---- framed poster on the left wall above the nightstand, centred in the
    # wall gap between the window curtain (left) and the wardrobe silhouette (right)
    ay = D - 0.034
    slab("art_frame", 3.62, D - 0.038, 4.24, D, 1.40, 1.94, "wood_dark", bevel=0.018)
    slab("art_canvas", 3.668, D - 0.044, 4.192, D - 0.03, 1.448, 1.892, "cream", bevel=0.004)
    slab("art_band1", 3.668, D - 0.05, 4.192, D - 0.038, 1.448, 1.60, "teal_light", bevel=0.002)
    slab("art_band2", 3.69, D - 0.052, 4.17, D - 0.042, 1.51, 1.55, "amber", bevel=0.002)
    cyl_y("art_sun", 3.84, ay - 0.012, 1.755, 0.085, 0.012, "amber", verts=24, rough=0.8)
    slab("art_rect", 4.02, D - 0.052, 4.16, D - 0.042, 1.66, 1.83, "red", bevel=0.003)
    slab("art_rect2", 3.96, D - 0.054, 4.08, D - 0.044, 1.58, 1.64, "cream", bevel=0.003)

    # ---- pinboard on right wall (above the desk)
    slab("pin_frame", W - 0.036, 1.80, W, 2.82, 1.23, 1.89, "wood_dark", bevel=0.014)
    slab("pin_cork", W - 0.042, 1.845, W - 0.03, 2.775, 1.275, 1.845, "cork", bevel=0.004, rough=0.92)
    notes = [
        (2.02, 1.74, 0.16, 0.22, "paper", 0.07),
        (2.22, 1.62, 0.20, 0.15, "white", -0.06),
        (2.46, 1.74, 0.15, 0.20, "cream", 0.04),
        (2.64, 1.47, 0.20, 0.14, "#e5cfa4", -0.08),
        (2.12, 1.42, 0.18, 0.15, "pale_blue", 0.05),
        (2.41, 1.44, 0.13, 0.11, "paper", 0.10),
        (2.32, 1.79, 0.12, 0.09, "amber", -0.05),
    ]
    for i, (ny, nz, nw, nh, ncol, tilt) in enumerate(notes):
        box("note", W - 0.049, ny, nz, 0.008, nw, nh, ncol, bevel=0.002, rot=(tilt, 0.0, 0.0), rough=0.9)
        sphere("pin", W - 0.058, ny, nz + nh * 0.5 - 0.025, 0.013, "red" if i % 3 == 0 else "brass")


# --------------------------------------------------------------------------- furniture
def build_rug():
    x0, x1, y0, y1 = 1.325, 3.775, 0.30, 1.80
    slab("rug_base", x0, y0, x1, y1, 0.02, 0.034, "red", bevel=0.01, rough=0.95)
    # amber border frame
    bw = 0.075
    slab("rug_b_t", x0 + 0.03, y0 + 0.03, x1 - 0.03, y0 + 0.03 + bw, 0.034, 0.040, "amber", rough=0.93)
    slab("rug_b_b", x0 + 0.03, y1 - 0.03 - bw, x1 - 0.03, y1 - 0.03, 0.034, 0.040, "amber", rough=0.93)
    slab("rug_b_l", x0 + 0.03, y0 + 0.03 + bw, x0 + 0.03 + bw, y1 - 0.03 - bw, 0.034, 0.040, "amber", rough=0.93)
    slab("rug_b_r", x1 - 0.03 - bw, y0 + 0.03 + bw, x1 - 0.03, y1 - 0.03 - bw, 0.034, 0.040, "amber", rough=0.93)
    fx0, fx1, fy0, fy1 = x0 + 0.105, x1 - 0.105, y0 + 0.105, y1 - 0.105
    slab("rug_field", fx0, fy0, fx1, fy1, 0.032, 0.037, "red_field", rough=0.95)
    # cream inner pinstripe
    p = 0.055
    slab("rug_p_t", fx0 + p, fy0 + p, fx1 - p, fy0 + p + 0.018, 0.037, 0.0405, "cream", rough=0.92)
    slab("rug_p_b", fx0 + p, fy1 - p - 0.018, fx1 - p, fy1 - p, 0.037, 0.0405, "cream", rough=0.92)
    slab("rug_p_l", fx0 + p, fy0 + p + 0.018, fx0 + p + 0.018, fy1 - p - 0.018, 0.037, 0.0405, "cream", rough=0.92)
    slab("rug_p_r", fx1 - p - 0.018, fy0 + p + 0.018, fx1 - p, fy1 - p - 0.018, 0.037, 0.0405, "cream", rough=0.92)
    # centre medallion (diamonds)
    mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    box("rug_med1", mx, my, 0.040, 0.62, 0.62, 0.008, "amber", bevel=0.0, rot_z=math.pi / 4.0, rough=0.93)
    box("rug_med2", mx, my, 0.043, 0.42, 0.42, 0.007, "teal_dark", bevel=0.0, rot_z=math.pi / 4.0, rough=0.93)
    box("rug_med3", mx, my, 0.0455, 0.20, 0.20, 0.006, "cream", bevel=0.0, rot_z=math.pi / 4.0, rough=0.93)
    # small corner diamonds
    for (dx, dy) in ((-0.92, -0.36), (-0.92, 0.36), (0.92, -0.36), (0.92, 0.36)):
        box("rug_dia", mx + dx, my + dy, 0.0395, 0.16, 0.16, 0.006, "cream", bevel=0.0,
            rot_z=math.pi / 4.0, rough=0.93)


def build_bed():
    """Alex's bed: head against the left wall, honey wood frame, teal blanket."""
    xc = 2.58
    # legs
    for dx in (-0.46, 0.46):
        for yy in (1.90, 3.80):
            box("bed_leg", xc + dx, yy, 0.11, 0.07, 0.07, 0.18, "wood_dark", bevel=0.012)
    # frame rails
    box("bed_rail", xc, 2.86, 0.28, 1.02, 1.98, 0.20, "wood_dark", bevel=0.018)
    # footboard
    box("bed_foot", xc, 1.81, 0.42, 1.04, 0.07, 0.52, "wood", bevel=0.018)
    box("bed_foot_cap", xc, 1.81, 0.70, 1.12, 0.10, 0.06, "wood_light", bevel=0.016)
    for dx in (-0.49, 0.49):
        box("bed_foot_post", xc + dx, 1.81, 0.39, 0.085, 0.085, 0.76, "wood", bevel=0.016)
        box("bed_foot_postcap", xc + dx, 1.81, 0.79, 0.105, 0.105, 0.045, "wood_light", bevel=0.014)
    # headboard: posts + solid lower panel + 3 slats + top rail
    hy = 3.935
    for dx in (-0.53, 0.53):
        box("bed_head_post", xc + dx + (0.0 if dx < 0 else -0.02), hy, 0.56, 0.09, 0.09, 1.10,
            "wood", bevel=0.018)
        box("bed_head_cap", xc + dx + (0.0 if dx < 0 else -0.02), hy, 1.14, 0.115, 0.115, 0.05,
            "wood_light", bevel=0.016)
    box("bed_head_panel", xc, hy, 0.50, 0.96, 0.05, 0.34, "wood_dark", bevel=0.014)
    for dx in (-0.29, 0.0, 0.29):
        box("bed_head_slat", xc + dx, hy, 0.82, 0.075, 0.045, 0.32, "wood_light", bevel=0.012)
    box("bed_head_rail", xc, hy, 1.00, 1.06, 0.06, 0.085, "wood", bevel=0.016)
    # mattress + bedding
    box("bed_mattress", xc, 2.87, 0.45, 0.96, 1.96, 0.18, "cream", bevel=0.05)
    box("bed_blanket", xc, 2.46, 0.565, 0.985, 1.16, 0.07, "teal", bevel=0.04, rough=0.9)
    for dx in (-0.497, 0.497):
        box("bed_blanket_side", xc + dx, 2.46, 0.47, 0.028, 1.16, 0.19, "teal", bevel=0.01, rough=0.9)
    box("bed_fold", xc, 3.055, 0.58, 0.97, 0.15, 0.085, "cream", bevel=0.03, rough=0.9)
    box("bed_throw", xc, 2.10, 0.607, 0.99, 0.24, 0.032, "amber", bevel=0.012, rough=0.9)
    box("bed_throw_s1", xc, 2.045, 0.624, 0.995, 0.028, 0.012, "red_dark", bevel=0.0, rough=0.9)
    box("bed_throw_s2", xc, 2.155, 0.624, 0.995, 0.028, 0.012, "red_dark", bevel=0.0, rough=0.9)
    # pillows + accent cushion
    box("bed_pillow_l", xc - 0.235, 3.58, 0.585, 0.42, 0.36, 0.14, "white", bevel=0.06, rot_z=0.06, rough=0.9)
    box("bed_pillow_r", xc + 0.235, 3.58, 0.585, 0.42, 0.36, 0.14, "white", bevel=0.06, rot_z=-0.05, rough=0.9)
    box("bed_cushion", xc + 0.05, 3.30, 0.62, 0.30, 0.30, 0.095, "amber", bevel=0.045, rot_z=0.16, rough=0.9)
    # slippers on the floor beside the bed
    box("slipper_a", 1.84, 2.44, 0.047, 0.13, 0.27, 0.054, "teal_dark", bevel=0.025, rot_z=0.32)
    box("slipper_b", 1.69, 2.22, 0.047, 0.13, 0.27, 0.054, "teal_dark", bevel=0.025, rot_z=0.26)


def build_bookshelf():
    """Bookshelf against the left wall, facing the room (-y)."""
    x0, x1 = 0.15, 1.29
    yb, yf = 3.985, 3.985 - 0.34  # back near wall, front at 3.645
    top = 1.90
    # back + sides + plinth + top
    slab("sh_back", x0 + 0.025, yb - 0.03, x1 - 0.025, yb, 0.05, top - 0.04, "wood_deep", bevel=0.006)
    slab("sh_side_l", x0, yf, x0 + 0.045, yb, 0.02, top - 0.04, "wood", bevel=0.014)
    slab("sh_side_r", x1 - 0.045, yf, x1, yb, 0.02, top - 0.04, "wood", bevel=0.014)
    slab("sh_plinth", x0 + 0.035, yf + 0.02, x1 - 0.035, yb, 0.02, 0.14, "wood_dark", bevel=0.014)
    slab("sh_top", x0 - 0.025, yf - 0.028, x1 + 0.025, yb, top - 0.065, top, "wood_light", bevel=0.018)
    # shelf boards (4 bays)
    shelves = [0.14, 0.57, 1.00, 1.43]
    for sz in shelves[1:]:
        slab("sh_board", x0 + 0.04, yf + 0.015, x1 - 0.04, yb - 0.03, sz - 0.035, sz, "wood_light", bevel=0.01)
    bays = [(0.14, 0.57 - 0.035), (0.57, 1.00 - 0.035), (1.00, 1.43 - 0.035), (1.43, top - 0.065)]
    rng = random.Random(21)
    colours = ["teal", "red", "amber", "cream", "blue", "navy", "olive", "white", "slate", "pale_blue", "crimson"]
    fx0, fx1 = x0 + 0.065, x1 - 0.065
    for bi, (zbase, ztop) in enumerate(bays):
        maxh = ztop - zbase
        x = fx0
        slot = 0
        while x < fx1 - 0.03:
            slot += 1
            if bi == 1 and slot == 5:
                # small horizontal stack instead of standing books
                for k in range(3):
                    box("sh_stack", x + 0.115, yf + 0.095 + 0.008 * k, zbase + 0.024 + 0.043 * k,
                        0.21, 0.20, 0.038, colours[(k + 4) % len(colours)], bevel=0.008)
                x += 0.24
                continue
            if rng.random() < 0.10:
                x += rng.uniform(0.035, 0.07)
                continue
            t = rng.uniform(0.038, 0.072)
            if x + t > fx1:
                break
            hh = maxh * rng.uniform(0.60, 0.92)
            depth = rng.uniform(0.17, 0.23)
            col = colours[rng.randrange(len(colours))]
            yc = yf + 0.045 + depth * 0.5 + rng.uniform(0.0, 0.022)
            box("sh_book", x + t * 0.5, yc, zbase + hh * 0.5 + 0.002, t, depth, hh, col,
                bevel=0.008, rough=0.82)
            x += t + rng.uniform(0.003, 0.008)
        # top shelf: trailing plant + couple of books/keepsake at the ends
    # decor on top of the bookshelf
    for k in range(2):
        box("sh_top_book", 0.98 + 0.02 * k, yf + 0.18, top + 0.024 + 0.045 * k, 0.24, 0.18, 0.045,
            ("navy", "amber")[k], bevel=0.01, rot_z=0.08 - 0.2 * k)
    cyl("sh_top_pot", 0.42, yf + 0.17, top, 0.085, 0.13, "terracotta", verts=16, r2=0.10)
    sphere("sh_top_foliage", 0.42, yf + 0.17, top + 0.19, 0.125, "leaf", scale=(1.1, 1.1, 0.8))
    sphere("sh_top_foliage2", 0.33, yf + 0.15, top + 0.14, 0.085, "green", scale=(1.2, 1.0, 0.7))
    sphere("sh_top_foliage3", 0.50, yf + 0.20, top + 0.14, 0.08, "leaf", scale=(1.1, 1.0, 0.7))


def build_nightstand(night: bool):
    cx, cy = 3.42, 3.65
    # legs
    for dx in (-0.19, 0.19):
        for dy in (-0.17, 0.17):
            box("ns_leg", cx + dx, cy + dy, 0.085, 0.045, 0.045, 0.13, "wood_dark", bevel=0.01)
    box("ns_body", cx, cy, 0.38, 0.48, 0.46, 0.46, "wood_dark", bevel=0.022)  # z 0.15..0.61
    box("ns_top", cx, cy, 0.625, 0.52, 0.50, 0.035, "wood_light", bevel=0.012)  # z .6075..0.6425
    box("ns_drawer", cx, cy - 0.24, 0.46, 0.38, 0.03, 0.18, "wood_light", bevel=0.012)
    sphere("ns_knob", cx, cy - 0.268, 0.46, 0.024, "brass", rough=0.35)
    # table lamp
    lx, ly = cx + 0.06, cy + 0.02
    cyl("ns_lamp_base", lx, ly, 0.64, 0.075, 0.028, "brass", verts=20, rough=0.4, metallic=0.6)
    cyl("ns_lamp_stem", lx, ly, 0.668, 0.017, 0.26, "brass", verts=12, rough=0.4, metallic=0.6)
    shade_emit = 1.7 if night else 0.18
    bulb_emit = 4.5 if night else 1.2
    cyl("ns_lamp_shade", lx, ly, 0.88, 0.155, 0.22, "cream", verts=20, r2=0.095, rough=0.85, emit=shade_emit)
    sphere("ns_lamp_bulb", lx, ly, 0.925, 0.055, "#ffe3ad", emit=bulb_emit, rough=0.3)
    # a book and phone on the nightstand
    box("ns_book", cx - 0.17, cy - 0.08, 0.662, 0.19, 0.25, 0.038, "teal_dark", bevel=0.01, rot_z=0.22)
    box("ns_phone", cx - 0.16, cy + 0.02, 0.652, 0.085, 0.16, 0.012, "slate_dark", bevel=0.006, rot_z=0.15)


def build_desk_and_chair(night: bool):
    # ---- desk: against right wall, long axis along y
    x0, x1 = 4.05, 4.79
    y0, y1 = 1.55, 3.09
    top = 0.825
    slab("desk_top", x0, y0, x1, y1, 0.77, top, "wood", bevel=0.02)
    # near-end legs
    for xx in (x0 + 0.06, x1 - 0.06):
        slab("desk_leg", xx - 0.03, y0 + 0.045, xx + 0.03, y0 + 0.105, 0.02, 0.77, "wood_dark", bevel=0.012)
    slab("desk_apron", x0 + 0.03, y0 + 0.10, x0 + 0.065, 3.02, 0.67, 0.77, "wood_dark", bevel=0.012)
    slab("desk_apron_end", x0 + 0.03, y0 + 0.10, x1 - 0.25, y0 + 0.135, 0.67, 0.77, "wood_dark", bevel=0.012)
    # drawer pedestal at far end
    slab("desk_ped", 4.47, 2.63, x1, 3.04, 0.02, 0.77, "wood_dark", bevel=0.018)
    for dz in (0.17, 0.40, 0.62):
        slab("desk_drawer", 4.445, 2.69, 4.47, 2.99, dz - 0.085, dz + 0.085, "wood_light", bevel=0.012)
        sphere("desk_knob", 4.425, 2.84, dz, 0.022, "brass", rough=0.35)
    # waste bin under the near end
    cyl("waste_bin", 4.38, 1.94, 0.03, 0.105, 0.28, "slate_dark", verts=18, r2=0.125, rough=0.6)
    # ---- desk items
    # laptop (open, screen facing the chair)
    slab("lap_base", 4.24, 2.45, 4.48, 2.79, top, top + 0.024, "slate", bevel=0.008)
    slab("lap_keys", 4.26, 2.49, 4.42, 2.75, top + 0.024, top + 0.028, "slate_dark", bevel=0.002)
    slab("lap_lid", 4.50, 2.45, 4.525, 2.79, 0.845, 1.105, "slate", bevel=0.008)
    screen_emit = 2.0 if night else 0.35
    slab("lap_screen", 4.492, 2.47, 4.50, 2.77, 0.875, 1.075, "#9ec4d8", bevel=0.0, rough=0.2, emit=screen_emit)
    # papers + pen
    box("desk_paper_a", 4.30, 2.26, 0.829, 0.31, 0.23, 0.008, "paper", bevel=0.002, rot_z=0.10, rough=0.9)
    box("desk_paper_b", 4.325, 2.235, 0.835, 0.26, 0.20, 0.006, "white", bevel=0.002, rot_z=-0.09, rough=0.9)
    box("desk_pen", 4.33, 2.20, 0.842, 0.15, 0.016, 0.012, "crimson", bevel=0.004, rot_z=0.55)
    # mug + coffee
    cyl("desk_mug", 4.23, 2.88, top, 0.05, 0.10, "amber", verts=18, rough=0.5)
    cyl("desk_coffee", 4.23, 2.88, 0.0, 0.042, 0.004, "#3a2a1e", verts=18, zc=top + 0.099, rough=0.4)
    # books
    box("desk_book_a", 4.27, 1.99, top + 0.024, 0.25, 0.18, 0.046, "teal_dark", bevel=0.01, rot_z=0.07)
    box("desk_book_b", 4.275, 2.00, top + 0.063, 0.22, 0.16, 0.034, "crimson", bevel=0.01, rot_z=-0.13)
    # pen cup + pencils
    cyl("pen_cup", 4.65, 2.40, top, 0.05, 0.115, "slate_dark", verts=16, rough=0.5)
    for k, (dx, dy, col) in enumerate(((-0.014, 0.01, "amber"), (0.018, -0.008, "crimson"), (0.0, 0.02, "teal_light"))):
        cyl("pencil", 4.65 + dx, 2.40 + dy, top + 0.04 + 0.012 * k, 0.009, 0.17, col, verts=8, rough=0.6)
    # desk lamp (tilted amber shade, warm bulb)
    lx, ly = 4.58, 3.00
    cyl("dl_base", lx, ly, top, 0.075, 0.03, "brass", verts=20, rough=0.4, metallic=0.6)
    cyl("dl_stem", lx, ly, top + 0.03, 0.016, 0.34, "brass", verts=12, rough=0.4, metallic=0.6)
    shade_emit = 1.5 if night else 0.25
    cyl("dl_shade", 4.46, ly, 0.0, 0.14, 0.19, "amber", verts=24, r2=0.075,
        rot=(0.0, math.radians(-42.0), 0.0), zc=1.20, rough=0.7, emit=shade_emit)
    sphere("dl_bulb", 4.475, ly, 1.155, 0.048, "#ffe3ad", emit=(4.0 if night else 1.1), rough=0.3)

    # ---- chair (facing +x toward the desk)
    cx, cy = 3.58, 2.32
    box("chair_seat", cx, cy, 0.47, 0.47, 0.47, 0.055, "wood", bevel=0.02)
    box("chair_pad", cx, cy, 0.525, 0.41, 0.41, 0.045, "teal", bevel=0.02, rough=0.85)
    for dx in (-0.2, 0.2):
        for dy in (-0.2, 0.2):
            box("chair_leg", cx + dx, cy + dy, 0.235, 0.05, 0.05, 0.43, "wood_dark", bevel=0.012)
    bx = cx - 0.225
    for dy in (-0.2, 0.2):
        box("chair_post", bx, cy + dy, 0.66, 0.05, 0.05, 0.52, "wood_dark", bevel=0.012)
    box("chair_back_top", bx, cy, 0.91, 0.055, 0.47, 0.10, "wood", bevel=0.018)
    box("chair_back_panel", bx, cy, 0.745, 0.045, 0.37, 0.20, "teal", bevel=0.02, rough=0.85)
    box("chair_back_slat", bx, cy, 0.60, 0.04, 0.44, 0.045, "wood_dark", bevel=0.012)


def build_wardrobe():
    wx0, wx1, wy0, wy1 = 4.29, 4.79, 3.12, 3.98
    slab("wd_plinth", wx0 + 0.03, wy0 + 0.04, wx1, wy1 - 0.04, 0.0, 0.07, "leg", bevel=0.01)
    slab("wd_body", wx0, wy0, wx1, wy1, 0.07, 1.84, "wood_dark", bevel=0.022)
    slab("wd_cornice", wx0 - 0.02, wy0 - 0.02, wx1 + 0.01, wy1 + 0.02, 1.84, 1.905, "wood", bevel=0.02)
    for ya, yb in ((3.14, 3.54), (3.56, 3.96)):
        slab("wd_door", wx0 - 0.026, ya, wx0 + 0.006, yb, 0.13, 1.80, "wood_light", bevel=0.014)
        slab("wd_panel", wx0 - 0.034, ya + 0.065, wx0 - 0.02, yb - 0.065, 0.26, 1.69, "wood", bevel=0.012)
        slab("wd_panel2", wx0 - 0.038, ya + 0.10, wx0 - 0.03, yb - 0.10, 0.32, 1.63, "wood_light", bevel=0.008)
    for ky in (3.505, 3.595):
        sphere("wd_knob", wx0 - 0.058, ky, 1.00, 0.028, "brass", rough=0.35)
    # things stored on top of the wardrobe
    cyl("hatbox", 4.50, 3.30, 1.905, 0.15, 0.16, "teal_dark", verts=24, rough=0.85)
    cyl("hatbox_lid", 4.50, 3.30, 2.065, 0.16, 0.035, "cream", verts=24, rough=0.85)
    box("wd_blanket_a", 4.52, 3.70, 1.945, 0.30, 0.26, 0.08, "amber", bevel=0.03, rough=0.9)
    box("wd_blanket_b", 4.52, 3.70, 2.005, 0.27, 0.23, 0.05, "cream", bevel=0.025, rough=0.9, rot_z=0.06)


def build_plant():
    px, py = 1.68, 3.58
    cyl("plant_pot", px, py, 0.02, 0.125, 0.30, "terracotta", verts=20, r2=0.165, rough=0.8)
    cyl("plant_rim", px, py, 0.32, 0.175, 0.04, "terracotta", verts=20, rough=0.8)
    cyl("plant_soil", px, py, 0.0, 0.15, 0.02, "#3c2f26", verts=20, zc=0.352, rough=0.95)
    cyl("plant_stem", px, py, 0.36, 0.024, 0.38, "wood_dark", verts=10, rough=0.8)
    sphere("plant_leaf_a", px, py, 0.88, 0.225, "leaf", scale=(1.0, 1.0, 0.85))
    sphere("plant_leaf_b", px - 0.155, py + 0.02, 0.75, 0.165, "green", scale=(1.22, 1.0, 0.72),
           rot=(0.0, 0.0, 0.5))
    sphere("plant_leaf_c", px + 0.155, py - 0.03, 0.77, 0.17, "leaf", scale=(1.2, 1.0, 0.72),
           rot=(0.0, 0.0, -0.5))
    sphere("plant_leaf_d", px - 0.035, py + 0.105, 0.66, 0.13, "leaf", scale=(1.28, 1.0, 0.6),
           rot=(0.0, 0.0, 0.9))
    sphere("plant_leaf_e", px + 0.045, py - 0.11, 0.68, 0.13, "green", scale=(1.28, 1.0, 0.6),
           rot=(0.0, 0.0, -0.9))


def build_suitcase():
    cx, cy = 1.62, 1.24
    yaw = 0.42
    z0 = 0.047  # sits on the rug
    # body
    box("case_body", cx, cy, z0 + 0.17, 0.68, 0.44, 0.34, "red", bevel=0.045, rot_z=yaw, rough=0.7)
    # corner protectors
    for dx in (-0.31, 0.31):
        for dy in (-0.19, 0.19):
            px, py = local(cx, cy, yaw, dx, dy)
            box("case_corner", px, py, z0 + 0.17, 0.075, 0.075, 0.35, "wood_deep", bevel=0.02, rot_z=yaw)
    # straps around the body
    for t in (-0.16, 0.16):
        px, py = local(cx, cy, yaw, t, 0.0)
        box("case_strap", px, py, z0 + 0.17, 0.07, 0.452, 0.35, "wood_dark", bevel=0.012, rot_z=yaw)
        qx, qy = local(cx, cy, yaw, t, 0.0)
        box("case_buckle", qx, qy, z0 + 0.27, 0.085, 0.462, 0.06, "brass", bevel=0.012, rot_z=yaw,
            metallic=0.5, rough=0.4)
    # handle on top
    hx, hy = local(cx, cy, yaw, 0.0, 0.0)
    box("case_handle", hx, hy, z0 + 0.375, 0.26, 0.065, 0.045, "wood_dark", bevel=0.02, rot_z=yaw)
    # small travel tag
    tx, ty = local(cx, cy, yaw, 0.28, 0.12)
    box("case_tag", tx, ty, z0 + 0.36, 0.09, 0.05, 0.012, "cream", bevel=0.004, rot_z=yaw + 0.4)


def build_bedroom_1(night: bool):
    build_shell(night)
    build_rug()
    build_bed()
    build_bookshelf()
    build_nightstand(night)
    build_desk_and_chair(night)
    build_wardrobe()
    build_plant()
    build_suitcase()


# --------------------------------------------------------------------------- Jordan's Room (J08)
def build_window_left(night, wx0, wx1, wz0, wz1, panels, c_a, c_b):
    """Window in the left wall (y=D) with two-tone sky glass, sash, sill and curtains."""
    D = ROOM_D
    if night:
        glass_low, glass_low_e = "#2a4168", 0.55
        glass_hi, glass_hi_e = "#1a2c4f", 0.40
    else:
        glass_low, glass_low_e = "#d7e4ea", 1.45
        glass_hi, glass_hi_e = "#b7d2e8", 1.25
    slab("win_arch_l", wx0 - 0.065, D - 0.03, wx0, D + 0.02, wz0 - 0.05, wz1 + 0.06, "wood_deep", bevel=0.014)
    slab("win_arch_r", wx1, D - 0.03, wx1 + 0.065, D + 0.02, wz0 - 0.05, wz1 + 0.06, "wood_deep", bevel=0.014)
    slab("win_arch_t", wx0, D - 0.03, wx1, D + 0.02, wz1, wz1 + 0.06, "wood_deep", bevel=0.014)
    slab("win_sill", wx0 - 0.10, D - 0.16, wx1 + 0.10, D + 0.06, wz0 - 0.06, wz0, "wood_dark", bevel=0.016)
    slab("win_rev_l", wx0, D - 0.005, wx0 + 0.025, D + 0.11, wz0, wz1, "wood_deep", bevel=0.006)
    slab("win_rev_r", wx1 - 0.025, D - 0.005, wx1, D + 0.11, wz0, wz1, "wood_deep", bevel=0.006)
    slab("win_rev_t", wx0, D - 0.005, wx1, D + 0.11, wz1 - 0.025, wz1, "wood_deep", bevel=0.006)
    slab("win_rev_b", wx0, D - 0.005, wx1, D + 0.11, wz0, wz0 + 0.025, "wood_deep", bevel=0.006)
    zm = (wz0 + wz1) * 0.5
    slab("win_glass_lo", wx0, D + 0.095, wx1, D + 0.11, wz0, zm, glass_low, rough=0.25, emit=glass_low_e)
    slab("win_glass_hi", wx0, D + 0.095, wx1, D + 0.11, zm, wz1, glass_hi, rough=0.25, emit=glass_hi_e)
    sy0, sy1 = D + 0.045, D + 0.075
    slab("sash_t", wx0, sy0, wx1, sy1, wz1 - 0.045, wz1 - 0.02, "wood_deep", bevel=0.008)
    slab("sash_b", wx0, sy0, wx1, sy1, wz0 + 0.02, wz0 + 0.045, "wood_deep", bevel=0.008)
    slab("sash_l", wx0 + 0.02, sy0, wx0 + 0.045, sy1, wz0, wz1, "wood_deep", bevel=0.008)
    slab("sash_r", wx1 - 0.045, sy0, wx1 - 0.02, sy1, wz0, wz1, "wood_deep", bevel=0.008)
    xm = (wx0 + wx1) * 0.5
    slab("mull_v", xm - 0.02, sy0 - 0.005, xm + 0.02, sy1 + 0.005, wz0, wz1, "wood_deep", bevel=0.008)
    slab("mull_h", wx0, sy0 - 0.005, wx1, sy1 + 0.005, zm - 0.018, zm + 0.018, "wood_deep", bevel=0.008)
    px0, px1 = panels[0]
    qx0, qx1 = panels[-1]
    rod_x0, rod_x1 = px0 - 0.02, qx1 + 0.02
    rod_cx = (rod_x0 + rod_x1) * 0.5
    rod_len = rod_x1 - rod_x0
    rod_y, rod_z = D - 0.14, wz1 + 0.075
    cyl_x("curtain_rod", rod_cx, rod_y, rod_z, 0.022, rod_len, "brass", rough=0.35, metallic=0.65)
    sphere("rod_fin_l", rod_cx - rod_len * 0.5 - 0.02, rod_y, rod_z, 0.045, "brass", rough=0.35)
    sphere("rod_fin_r", rod_cx + rod_len * 0.5 + 0.02, rod_y, rod_z, 0.045, "brass", rough=0.35)
    c_top = rod_z - 0.015
    c_bot = wz0 - 0.52
    for pi, (pa, pb) in enumerate(panels):
        py0 = rod_y - 0.03
        slab("curtain_back", pa, py0, pb, py0 + 0.035, c_bot, c_top, c_a, bevel=0.012, rough=0.92)
        n = 4
        for k in range(n):
            px = pa + 0.05 + (pb - pa - 0.10) * k / (n - 1)
            c = cyl("curtain_fold", px, py0 - 0.018 + 0.012 * (k % 2), c_bot - 0.02, 0.052,
                    c_top - c_bot + 0.02, c_a if (k + pi) % 2 == 0 else c_b, verts=14, rough=0.92)
            c.scale = (1.0, 0.72, 1.0)
        slab("curtain_hdr", pa - 0.01, py0 - 0.035, pb + 0.01, py0 + 0.03, c_top - 0.03, c_top, c_b, bevel=0.012)


def j_rug():
    """Teal patterned rug with cream/amber border and crimson medallion."""
    x0, x1, y0, y1 = 1.58, 3.80, 0.20, 1.46
    slab("jrug_base", x0, y0, x1, y1, 0.02, 0.034, "teal_dark", bevel=0.01, rough=0.95)
    # cream outer frame
    m = 0.04
    w = 0.028
    slab("jrug_c_t", x0 + m, y0 + m, x1 - m, y0 + m + w, 0.034, 0.040, "cream", rough=0.93)
    slab("jrug_c_b", x0 + m, y1 - m - w, x1 - m, y1 - m, 0.034, 0.040, "cream", rough=0.93)
    slab("jrug_c_l", x0 + m, y0 + m + w, x0 + m + w, y1 - m - w, 0.034, 0.040, "cream", rough=0.93)
    slab("jrug_c_r", x1 - m - w, y0 + m + w, x1 - m, y1 - m - w, 0.034, 0.040, "cream", rough=0.93)
    # field
    fx0, fx1, fy0, fy1 = x0 + 0.085, x1 - 0.085, y0 + 0.085, y1 - 0.085
    slab("jrug_field", fx0, fy0, fx1, fy1, 0.032, 0.037, "teal", rough=0.95)
    # amber inner frame
    a = 0.05
    aw = 0.024
    slab("jrug_a_t", fx0 + a, fy0 + a, fx1 - a, fy0 + a + aw, 0.037, 0.0405, "amber", rough=0.92)
    slab("jrug_a_b", fx0 + a, fy1 - a - aw, fx1 - a, fy1 - a, 0.037, 0.0405, "amber", rough=0.92)
    slab("jrug_a_l", fx0 + a, fy0 + a + aw, fx0 + a + aw, fy1 - a - aw, 0.037, 0.0405, "amber", rough=0.92)
    slab("jrug_a_r", fx1 - a - aw, fy0 + a + aw, fx1 - a, fy1 - a - aw, 0.037, 0.0405, "amber", rough=0.92)
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    box("jrug_med1", cx, cy, 0.040, 0.58, 0.58, 0.008, "crimson", rot_z=math.pi / 4.0, rough=0.92)
    box("jrug_med2", cx, cy, 0.043, 0.42, 0.42, 0.007, "cream", rot_z=math.pi / 4.0, rough=0.92)
    box("jrug_med3", cx, cy, 0.0455, 0.27, 0.27, 0.006, "teal_dark", rot_z=math.pi / 4.0, rough=0.92)
    box("jrug_med4", cx, cy, 0.0475, 0.13, 0.13, 0.005, "amber", rot_z=math.pi / 4.0, rough=0.92)
    for dx in (-0.82, 0.82):
        for dy in (-0.40, 0.40):
            box("jrug_corner", cx + dx, cy + dy, 0.0395, 0.16, 0.16, 0.006, "cream", rot_z=math.pi / 4.0, rough=0.92)
            box("jrug_corner2", cx + dx, cy + dy, 0.042, 0.075, 0.075, 0.005, "crimson", rot_z=math.pi / 4.0, rough=0.92)


def j_dresser_mirror(night):
    """Vanity dresser + wall mirror with the taped rehearsal schedule note."""
    x0, x1, y0, y1 = 1.69, 2.65, 3.56, 3.99
    for dx in (x0 + 0.055, x1 - 0.055):
        for dy in (y0 + 0.06, y1 - 0.05):
            box("dr_leg", dx, dy, 0.065, 0.055, 0.055, 0.11, "wood_deep", bevel=0.012)
    box("dr_body", (x0 + x1) * 0.5, (y0 + y1) * 0.5, 0.45, x1 - x0, y1 - y0, 0.70, "wood_dark", bevel=0.02)
    slab("dr_top", 1.65, 3.52, 2.69, 4.0, 0.795, 0.86, "wood", bevel=0.022)
    for zc in (0.24, 0.445, 0.65):
        slab("dr_drawer", x0 + 0.06, y0 - 0.026, x1 - 0.06, y0 + 0.006, zc - 0.082, zc + 0.082,
             "wood_light", bevel=0.014)
        sphere("dr_knob", (x0 + x1) * 0.5, y0 - 0.036, zc, 0.026, "brass", rough=0.35)
    for xx in (x0 + 0.02, x1 - 0.02):
        box("dr_pilaster", xx, y0 - 0.012, 0.45, 0.035, 0.04, 0.68, "wood_dark", bevel=0.01)
    # wall mirror
    slab("mir_frame", 1.78, 3.955, 2.56, 4.0, 1.14, 2.04, "wood_dark", bevel=0.03)
    slab("mir_glass", 1.84, 3.942, 2.50, 3.958, 1.20, 1.98, "#9fb9c4", bevel=0.004, rough=0.14, metallic=0.35,
         emit=(0.10 if night else 0.06))
    box("mir_hl1", 2.00, 3.938, 1.62, 0.055, 0.008, 0.66, "cream", bevel=0.002, rot=(0.0, 0.45, 0.0), emit=0.16)
    box("mir_hl2", 2.13, 3.9375, 1.78, 0.03, 0.008, 0.36, "cream", bevel=0.0, rot=(0.0, 0.45, 0.0), emit=0.16)
    slab("mir_bead_t", 1.78, 3.948, 2.56, 3.958, 2.02, 2.04, "wood_light", bevel=0.008)
    # taped rehearsal schedule note (bottom-right of mirror)
    slab("note_paper", 2.29, 3.931, 2.45, 3.939, 1.26, 1.47, "cream", bevel=0.002, rough=0.9)
    slab("note_head", 2.30, 3.930, 2.44, 3.938, 1.425, 1.452, "crimson", bevel=0.0)
    for k, zz in enumerate((1.388, 1.352, 1.316, 1.286)):
        w = (0.115, 0.10, 0.12, 0.075)[k]
        slab("note_line", 2.305, 3.9305, 2.305 + w, 3.936, zz, zz + 0.009, "slate_dark", bevel=0.0)
    box("note_tape_l", 2.296, 3.928, 1.468, 0.045, 0.006, 0.018, "amber", bevel=0.0, rot=(0.0, 0.5, 0.0))
    box("note_tape_r", 2.444, 3.928, 1.468, 0.045, 0.006, 0.018, "amber", bevel=0.0, rot=(0.0, -0.5, 0.0))
    # two little vanity bulbs on brass arms at the mirror top corners
    b_emit = 1.25 if night else 0.10
    for bx in (1.84, 2.50):
        cyl("van_arm", bx, 3.93, 2.04, 0.012, 0.06, "brass", verts=10, rough=0.4, metallic=0.6)
        sphere("van_bulb", bx, 3.90, 2.11, 0.04, "#f4d9a8", emit=b_emit, rough=0.35)
    # dresser-top items
    # crimson cloche hat with teal band
    cyl("hat_brim", 1.79, 3.74, 0.86, 0.112, 0.014, "crimson", verts=24, rough=0.9)
    cyl("hat_crown", 1.79, 3.74, 0.874, 0.082, 0.10, "crimson", verts=24, r2=0.062, rough=0.9)
    cyl("hat_band", 1.79, 3.74, 0.885, 0.081, 0.022, "teal_dark", verts=24, rough=0.9)
    box("hat_feather", 1.85, 3.78, 0.945, 0.035, 0.13, 0.016, "amber", bevel=0.004, rot_z=0.35)
    # perfume tray
    slab("pf_tray", 1.93, 3.70, 2.21, 3.86, 0.86, 0.875, "wood_deep", bevel=0.008)
    cyl("pf_bottle_a", 1.99, 3.79, 0.875, 0.026, 0.105, "amber", verts=16, rough=0.35)
    cyl("pf_cap_a", 1.99, 3.79, 0.98, 0.015, 0.032, "brass", verts=12, rough=0.35, metallic=0.6)
    sphere("pf_atomizer", 2.08, 3.75, 0.912, 0.038, "crimson", rough=0.3)
    cyl("pf_collar", 2.08, 3.75, 0.945, 0.015, 0.028, "brass", verts=12, rough=0.35, metallic=0.6)
    sphere("pf_bulb", 2.08, 3.69, 0.93, 0.022, "amber", rough=0.4)
    cyl("pf_bottle_b", 2.16, 3.80, 0.875, 0.021, 0.12, "pale_blue", verts=16, rough=0.3)
    cyl("pf_cap_b", 2.16, 3.80, 0.995, 0.013, 0.026, "brass", verts=12, rough=0.35, metallic=0.6)
    # jewellery box
    box("jbox", 2.46, 3.77, 0.9025, 0.16, 0.12, 0.085, "teal_dark", bevel=0.018, rough=0.7)
    box("jbox_lid", 2.46, 3.77, 0.955, 0.17, 0.13, 0.022, "wood", bevel=0.012)
    sphere("jbox_clasp", 2.46, 3.707, 0.925, 0.016, "brass", rough=0.35)
    # brush cup + brushes
    cyl("br_cup", 2.575, 3.64, 0.86, 0.04, 0.095, "cream", verts=18, rough=0.5)
    cyl("br_cup_band", 2.575, 3.64, 0.905, 0.042, 0.02, "crimson", verts=18, rough=0.6)
    cyl("br_brush_a", 2.565, 3.632, 0.90, 0.008, 0.17, "wood_dark", verts=8, rough=0.6, rot=(0.12, 0.10, 0.0), zc=0.985)
    cyl("br_brush_b", 2.588, 3.65, 0.90, 0.008, 0.16, "amber", verts=8, rough=0.6, rot=(-0.10, -0.08, 0.0), zc=0.98)


def j_bed():
    """Jordan's theatrical bed: deep walnut frame, crimson blanket, teal throw/bolster."""
    xc = 3.48
    for dx in (-0.49, 0.49):
        for yy in (1.94, 3.82):
            box("jbed_leg", xc + dx, yy, 0.13, 0.075, 0.075, 0.22, "wood_deep", bevel=0.014)
    box("jbed_rail", xc, 2.90, 0.33, 1.02, 2.02, 0.20, "wood_deep", bevel=0.02)
    box("jbed_rail_trim", xc, 2.90, 0.43, 1.04, 2.04, 0.03, "wood_dark", bevel=0.01)
    # footboard (y=1.89)
    box("jbed_foot", xc, 1.89, 0.655, 1.06, 0.075, 0.45, "wood_dark", bevel=0.02)
    box("jbed_foot_panel", xc, 1.845, 0.655, 0.84, 0.022, 0.28, "crimson", bevel=0.02, rough=0.9)
    box("jbed_foot_cap", xc, 1.89, 0.90, 1.12, 0.10, 0.055, "wood", bevel=0.016)
    for dx in (-0.50, 0.50):
        box("jbed_foot_post", xc + dx, 1.89, 0.45, 0.09, 0.09, 0.86, "wood_dark", bevel=0.016)
        box("jbed_foot_postcap", xc + dx, 1.89, 0.905, 0.105, 0.105, 0.05, "wood", bevel=0.016)
    # headboard (y=3.94), crest stays below the window sill (z 1.19)
    hy = 3.94
    for dx in (-0.52, 0.52):
        box("jbed_head_post", xc + dx, hy, 0.54, 0.10, 0.10, 1.08, "wood_dark", bevel=0.02)
        box("jbed_head_cap", xc + dx, hy, 1.105, 0.115, 0.115, 0.055, "wood", bevel=0.018)
        sphere("jbed_head_finial", xc + dx, hy, 1.145, 0.034, "brass", rough=0.35)
    box("jbed_head_panel", xc, hy, 0.72, 0.94, 0.06, 0.64, "wood_dark", bevel=0.02)
    box("jbed_head_cushion", xc, hy - 0.04, 0.76, 0.82, 0.03, 0.42, "crimson", bevel=0.025, rough=0.92)
    for bx in (-0.24, 0.0, 0.24):
        for bzz in (0.845, 0.705):
            sphere("jbed_button", xc + bx, hy - 0.058, bzz, 0.017, "crimson_light", rough=0.7)
    box("jbed_head_crest", xc, hy, 1.085, 0.56, 0.075, 0.13, "wood", bevel=0.02)
    box("jbed_head_shoulder_l", xc - 0.34, hy, 1.06, 0.20, 0.07, 0.075, "wood", bevel=0.016)
    box("jbed_head_shoulder_r", xc + 0.34, hy, 1.06, 0.20, 0.07, 0.075, "wood", bevel=0.016)
    box("jbed_head_trim", xc, hy, 1.015, 0.90, 0.085, 0.032, "wood_light", bevel=0.012)
    # mattress + bedding
    box("jbed_mattress", xc, 2.91, 0.525, 0.97, 1.96, 0.19, "cream", bevel=0.05)
    box("jbed_blanket", xc, 2.485, 0.65, 0.985, 1.11, 0.07, "crimson", bevel=0.04, rough=0.9)
    for dx in (-0.50, 0.50):
        box("jbed_blanket_side", xc + dx, 2.485, 0.56, 0.03, 1.11, 0.19, "crimson", bevel=0.012, rough=0.9)
    box("jbed_fold", xc, 3.085, 0.665, 0.975, 0.15, 0.085, "cream", bevel=0.03, rough=0.9)
    box("jbed_throw", xc, 2.19, 0.70, 0.995, 0.26, 0.035, "teal", bevel=0.014, rough=0.9)
    for yy in (2.13, 2.25):
        box("jbed_throw_s", xc, yy, 0.7195, 1.0, 0.026, 0.012, "amber", bevel=0.0, rough=0.9)
    for dx in (-0.50, 0.50):
        box("jbed_throw_side", xc + dx, 2.19, 0.60, 0.028, 0.26, 0.15, "teal", bevel=0.01, rough=0.9)
    box("jbed_pillow_l", xc - 0.24, 3.62, 0.665, 0.42, 0.36, 0.14, "white", bevel=0.06, rot_z=0.05, rough=0.9)
    box("jbed_pillow_r", xc + 0.24, 3.62, 0.665, 0.42, 0.36, 0.14, "white", bevel=0.06, rot_z=-0.06, rough=0.9)
    cyl_x("jbed_bolster", xc, 3.36, 0.70, 0.086, 0.50, "teal", verts=20, rough=0.92)
    for dx in (-0.225, 0.225):
        cyl_x("jbed_bolster_band", xc + dx, 3.36, 0.70, 0.089, 0.045, "amber", verts=20, rough=0.9)
    box("jbed_cushion", xc + 0.20, 3.22, 0.68, 0.25, 0.25, 0.09, "amber", bevel=0.045, rot_z=0.28, rough=0.9)


def j_trunk():
    """Steamer trunk slid under the foot of the bed, white ghost-sheet peeking out."""
    cx, cy, yaw = 3.44, 1.70, 0.03
    def L(dx, dy):
        return local(cx, cy, yaw, dx, dy)
    box("tr_body", cx, cy, 0.102, 0.80, 0.42, 0.16, "wood_deep", bevel=0.022, rot_z=yaw)
    box("tr_lid", cx, cy, 0.197, 0.83, 0.45, 0.03, "wood_dark", bevel=0.016, rot_z=yaw)
    for dx in (-0.215, 0.215):
        px, py = L(dx, 0.0)
        box("tr_strap", px, py, 0.112, 0.05, 0.458, 0.205, "brown_brass", bevel=0.012,
            rot_z=yaw, metallic=0.3, rough=0.5)
        qx, qy = L(dx, -0.235)
        box("tr_latch", qx, qy, 0.165, 0.06, 0.022, 0.075, "brass", bevel=0.008, rot_z=yaw,
            metallic=0.6, rough=0.35)
    for dx in (-0.385, 0.385):
        for dy in (-0.20, 0.20):
            px, py = L(dx, dy)
            box("tr_corner", px, py, 0.105, 0.07, 0.07, 0.165, "brown_brass", bevel=0.012,
                rot_z=yaw, metallic=0.25, rough=0.55)
    # handle on front + travel stickers
    hx, hy = L(0.0, -0.225)
    box("tr_handle", hx, hy, 0.10, 0.20, 0.04, 0.05, "wood_dark", bevel=0.018, rot_z=yaw)
    for dx, dz, col in ((-0.07, 0.115, "cream"), (0.02, 0.09, "amber"), (0.09, 0.12, "pale_blue")):
        px, py = L(dx, -0.216)
        box("tr_sticker", px, py, dz, 0.075, 0.008, 0.06, col, bevel=0.0, rot_z=yaw + 0.2)
    # white sheet costume peeking out to the right
    px, py = L(0.36, -0.10)
    box("tr_sheet_a", px, py, 0.208, 0.26, 0.20, 0.05, "white", bevel=0.03, rot_z=yaw + 0.18, rough=0.95)
    px, py = L(0.48, -0.18)
    box("tr_sheet_b", px, py, 0.15, 0.10, 0.18, 0.05, "white", bevel=0.022, rot_z=yaw + 0.35, rough=0.95)
    px, py = L(0.44, -0.24)
    sphere("tr_sheet_c", px, py, 0.10, 0.06, "white", scale=(1.2, 0.8, 1.0), rough=0.95)


def j_desk_chair(night):
    """Compact writing desk against the right wall: typewriter, scripts, teal lamp; spindle chair."""
    x0, x1, y0, y1 = 4.07, 4.79, 0.42, 1.66
    top = 0.825
    slab("jd_top", x0, y0, x1, y1, 0.77, top, "wood", bevel=0.02)
    for xx in (x0 + 0.06, x1 - 0.06):
        slab("jd_leg", xx - 0.03, y0 + 0.045, xx + 0.03, y0 + 0.105, 0.02, 0.77, "wood_deep", bevel=0.012)
    slab("jd_apron", x0 + 0.03, y0 + 0.10, x0 + 0.065, 1.18, 0.67, 0.77, "wood_deep", bevel=0.012)
    slab("jd_apron_end", x0 + 0.03, y0 + 0.10, x1 - 0.25, y0 + 0.135, 0.67, 0.77, "wood_deep", bevel=0.012)
    # pedestal at the far end
    slab("jd_ped", 4.48, 1.21, x1, 1.62, 0.02, 0.77, "wood_deep", bevel=0.018)
    for dz in (0.17, 0.40, 0.62):
        slab("jd_drawer", 4.455, 1.26, 4.48, 1.57, dz - 0.085, dz + 0.085, "wood_light", bevel=0.012)
        sphere("jd_knob", 4.437, 1.415, dz, 0.022, "brass", rough=0.35)
    # ---- typewriter at (4.385, 0.98)
    slab("tw_base", 4.24, 0.82, 4.53, 1.14, top, top + 0.02, "slate_dark", bevel=0.012)
    box("tw_body", 4.385, 0.98, 0.8875, 0.24, 0.30, 0.085, "slate", bevel=0.025, rough=0.55)
    for r in range(3):
        for c in range(6):
            sphere("tw_key", 4.292 + 0.030 * r, 0.895 + 0.033 * c, top + 0.118, 0.0125, "cream",
                   rough=0.5, scale=(1.0, 1.0, 0.7))
    box("tw_space", 4.272, 0.98, top + 0.114, 0.014, 0.15, 0.012, "slate_light", bevel=0.004)
    cyl_y("tw_roller", 4.50, 0.98, 0.972, 0.024, 0.32, "slate_dark", verts=16, rough=0.5)
    for sy in (0.818, 1.142):
        sphere("tw_knob", 4.50, sy, 0.972, 0.024, "brass", rough=0.35)
    slab("tw_paper", 4.512, 0.875, 4.52, 1.085, 0.96, 1.16, "cream", bevel=0.002, rough=0.9)
    for k, zz in enumerate((1.118, 1.082, 1.048)):
        w = (0.14, 0.16, 0.11)[k]
        slab("tw_line", 4.507, 0.98 - w * 0.5, 4.512, 0.98 + w * 0.5, zz, zz + 0.008, "slate_dark", bevel=0.0)
    # script stack
    box("jd_script_a", 4.29, 0.62, top + 0.024, 0.25, 0.19, 0.046, "crimson", bevel=0.01, rot_z=0.08)
    box("jd_script_b", 4.285, 0.625, top + 0.060, 0.24, 0.18, 0.034, "teal_dark", bevel=0.01, rot_z=-0.07)
    box("jd_script_c", 4.30, 0.615, top + 0.088, 0.22, 0.17, 0.028, "cream", bevel=0.008, rot_z=0.13)
    # loose papers + pen
    box("jd_paper_a", 4.31, 1.31, top + 0.005, 0.30, 0.22, 0.008, "paper", bevel=0.002, rot_z=0.10, rough=0.9)
    box("jd_paper_b", 4.33, 1.29, top + 0.011, 0.25, 0.19, 0.006, "white", bevel=0.002, rot_z=-0.08, rough=0.9)
    box("jd_pen", 4.33, 1.255, top + 0.018, 0.145, 0.015, 0.012, "teal_dark", bevel=0.004, rot_z=0.5)
    # mug
    cyl("jd_mug", 4.23, 1.50, top, 0.05, 0.10, "teal", verts=18, rough=0.5)
    cyl("jd_tea", 4.23, 1.50, 0.0, 0.042, 0.004, "#3a2a1e", verts=18, zc=top + 0.099, rough=0.4)
    # pen cup + pencils
    cyl("jd_pencup", 4.64, 1.17, top, 0.045, 0.115, "teal_dark", verts=16, rough=0.5)
    for k, (dx, dy, col) in enumerate(((-0.013, 0.01, "amber"), (0.016, -0.008, "crimson"), (0.0, 0.02, "cream"))):
        cyl("jd_pencil", 4.64 + dx, 1.17 + dy, top + 0.04 + 0.012 * k, 0.008, 0.165, col, verts=8, rough=0.6)
    # teal desk lamp
    lx, ly = 4.58, 1.50
    cyl("jl_base", lx, ly, top, 0.075, 0.03, "brass", verts=20, rough=0.4, metallic=0.6)
    cyl("jl_stem", lx, ly, top + 0.03, 0.016, 0.34, "brass", verts=12, rough=0.4, metallic=0.6)
    shade_emit = 0.95 if night else 0.20
    cyl("jl_shade", 4.48, ly, 0.0, 0.14, 0.19, "teal", verts=24, r2=0.075,
        rot=(0.0, math.radians(-42.0), 0.0), zc=1.215, rough=0.75, emit=shade_emit)
    sphere("jl_bulb", 4.495, ly, 1.16, 0.048, "#ffe3ad", emit=(3.0 if night else 0.9), rough=0.3)
    # ---- spindle chair facing +x
    cx, cy = 3.60, 1.02
    box("jc_seat", cx, cy, 0.47, 0.47, 0.47, 0.055, "wood_dark", bevel=0.02)
    box("jc_pad", cx, cy, 0.525, 0.41, 0.41, 0.045, "crimson", bevel=0.02, rough=0.9)
    for dx in (-0.2, 0.2):
        for dy in (-0.2, 0.2):
            box("jc_leg", cx + dx, cy + dy, 0.235, 0.05, 0.05, 0.43, "wood_deep", bevel=0.012)
    bx = cx - 0.225
    for dy in (-0.2, 0.2):
        box("jc_post", bx, cy + dy, 0.71, 0.05, 0.05, 0.55, "wood_deep", bevel=0.012)
    box("jc_toprail", bx, cy, 0.965, 0.055, 0.47, 0.085, "wood_dark", bevel=0.018)
    box("jc_midrail", bx, cy, 0.60, 0.04, 0.42, 0.045, "wood_dark", bevel=0.012)
    for dy in (-0.12, 0.0, 0.12):
        box("jc_spindle", bx, cy + dy, 0.77, 0.032, 0.032, 0.30, "wood_dark", bevel=0.01)


def j_bookshelf():
    """Bookshelf on the right wall (facing -x), books + drama trophy + scripts."""
    by0, by1 = 2.04, 3.02
    slab("jsh_side_a", 4.46, by0, 4.80, by0 + 0.045, 0.03, 1.84, "wood_dark", bevel=0.014)
    slab("jsh_side_b", 4.46, by1 - 0.045, 4.80, by1, 0.03, 1.84, "wood_dark", bevel=0.014)
    slab("jsh_back", 4.765, by0, 4.80, by1, 0.05, 1.84, "wood_deep", bevel=0.006)
    slab("jsh_plinth", 4.48, by0 + 0.045, 4.80, by1 - 0.045, 0.02, 0.14, "wood_deep", bevel=0.014)
    slab("jsh_top", 4.43, by0 - 0.025, 4.80, by1 + 0.025, 1.775, 1.84, "wood_light", bevel=0.018)
    for sz in (0.57, 1.00, 1.43):
        slab("jsh_board", 4.47, by0 + 0.04, 4.78, by1 - 0.04, sz - 0.035, sz, "wood_light", bevel=0.01)
    bays = [(0.14, 0.57 - 0.035), (0.57, 1.00 - 0.035), (1.00, 1.43 - 0.035), (1.43, 1.775)]
    rng = random.Random(29)
    colours = ["crimson", "teal_dark", "amber", "cream", "navy", "olive", "white", "pale_blue",
               "slate", "jcrimson_light", "teal", "red"]
    y_lo, y_hi = by0 + 0.07, by1 - 0.07
    for bi, (zbase, ztop) in enumerate(bays):
        maxh = ztop - zbase
        y = y_lo
        slot = 0
        while y < y_hi - 0.03:
            slot += 1
            if bi == 2 and slot == 5:
                for k in range(3):
                    box("jsh_stack", 4.665, y + 0.095 + 0.006 * k, zbase + 0.022 + 0.042 * k,
                        0.19, 0.20, 0.038, colours[(k + 3) % len(colours)], bevel=0.008)
                y += 0.215
                continue
            if rng.random() < 0.10:
                y += rng.uniform(0.035, 0.065)
                continue
            t = rng.uniform(0.036, 0.070)
            if y + t > y_hi:
                break
            hh = maxh * rng.uniform(0.58, 0.92)
            depth = rng.uniform(0.16, 0.21)
            col = colours[rng.randrange(len(colours))]
            xc = 4.775 - depth * 0.5 - rng.uniform(0.0, 0.02)
            box("jsh_book", xc, y + t * 0.5, zbase + hh * 0.5 + 0.002, depth, t, hh, col,
                bevel=0.008, rough=0.82)
            y += t + rng.uniform(0.003, 0.008)
    # top: drama trophy + script stack
    box("trophy_base", 4.60, 2.33, 1.8625, 0.15, 0.14, 0.045, "wood_deep", bevel=0.012)
    box("trophy_plaque", 4.60, 2.252, 1.8625, 0.11, 0.012, 0.025, "brass", bevel=0.004, metallic=0.6, rough=0.4)
    cyl("trophy_stem", 4.60, 2.33, 1.885, 0.018, 0.055, "brass", verts=12, rough=0.3, metallic=0.7)
    cyl("trophy_cup", 4.60, 2.33, 1.94, 0.04, 0.12, "brass", verts=18, r2=0.078, rough=0.3, metallic=0.7)
    cyl("trophy_lip", 4.60, 2.33, 2.055, 0.082, 0.016, "brass", verts=18, rough=0.3, metallic=0.7)
    box("trophy_top", 4.60, 2.33, 1.83, 0.17, 0.16, 0.02, "wood_dark", bevel=0.008)
    box("jsh_script_a", 4.62, 2.80, 1.862, 0.22, 0.17, 0.04, "crimson", bevel=0.01, rot_z=0.10)
    box("jsh_script_b", 4.615, 2.805, 1.895, 0.20, 0.16, 0.03, "teal_dark", bevel=0.01, rot_z=-0.14)


def j_costume_rack():
    """Brass costume rail in the far-right corner with three hanging costumes."""
    rx = 4.42
    for yy in (3.12, 3.97):
        box("rack_post", rx, yy, 0.88, 0.045, 0.045, 1.70, "wood_deep", bevel=0.012)
        box("rack_foot", rx, yy, 0.05, 0.44, 0.055, 0.04, "wood_deep", bevel=0.012)
        sphere("rack_foot_cap", rx, yy, 1.745, 0.032, "brass", rough=0.35)
    cyl_y("rack_rail", rx, 3.545, 1.66, 0.02, 0.94, "brass", verts=18, rough=0.35, metallic=0.65)
    # hangers
    for yy in (3.28, 3.55, 3.82):
        cyl("rack_hook", rx, yy, 1.60, 0.006, 0.10, "brass", verts=8, rough=0.4, metallic=0.5)
        box("rack_hanger", rx, yy, 1.59, 0.05, 0.20, 0.022, "wood_dark", bevel=0.008)
    # 1) long teal dress
    y = 3.28
    box("g1_shoulder", rx, y, 1.555, 0.07, 0.26, 0.075, "teal_dark", bevel=0.025, rough=0.9)
    box("g1_bodice", rx, y, 1.40, 0.10, 0.22, 0.27, "teal", bevel=0.03, rough=0.92)
    for s in (-0.13, 0.13):
        box("g1_sleeve", rx, y + s, 1.455, 0.085, 0.075, 0.14, "teal", bevel=0.022, rough=0.92)
    box("g1_belt", rx, y, 1.245, 0.105, 0.235, 0.035, "amber", bevel=0.01, rough=0.8)
    box("g1_skirt_top", rx, y, 1.06, 0.11, 0.27, 0.34, "teal", bevel=0.035, rough=0.92)
    box("g1_skirt_low", rx, y, 0.65, 0.135, 0.33, 0.50, "teal", bevel=0.04, rough=0.92)
    box("g1_hem", rx, y, 0.405, 0.14, 0.34, 0.03, "teal_dark", bevel=0.01, rough=0.9)
    # 2) crimson theatre coat
    y = 3.55
    box("g2_shoulder", rx, y, 1.575, 0.085, 0.30, 0.08, "crimson", bevel=0.028, rough=0.9)
    box("g2_body", rx, y, 1.23, 0.115, 0.27, 0.68, "crimson", bevel=0.035, rough=0.92)
    for s in (-0.155, 0.155):
        box("g2_sleeve", rx + 0.005, y + s, 1.27, 0.085, 0.075, 0.50, "crimson", bevel=0.022, rough=0.92)
        box("g2_cuff", rx + 0.005, y + s, 1.025, 0.09, 0.08, 0.035, "cream", bevel=0.012, rough=0.9)
    for s in (-0.06, 0.06):
        box("g2_lapel", rx - 0.058, y + s, 1.42, 0.012, 0.06, 0.26, "cream", bevel=0.004, rot_z=(0.22 if s > 0 else -0.22))
    box("g2_belt", rx, y, 1.10, 0.12, 0.275, 0.04, "wood_deep", bevel=0.01, rough=0.8)
    for zz in (1.30, 1.19):
        sphere("g2_button", rx - 0.062, y, zz, 0.015, "brass", rough=0.35)
    # 3) cream shirt with teal scarf + amber brooch
    y = 3.82
    box("g3_shoulder", rx, y, 1.585, 0.07, 0.25, 0.07, "cream", bevel=0.025, rough=0.9)
    box("g3_body", rx, y, 1.31, 0.085, 0.21, 0.52, "cream", bevel=0.03, rough=0.92)
    for s in (-0.125, 0.125):
        box("g3_sleeve", rx, y + s, 1.32, 0.078, 0.07, 0.44, "cream", bevel=0.022, rough=0.92)
    box("g3_scarf", rx - 0.055, y - 0.03, 1.38, 0.03, 0.075, 0.36, "teal", bevel=0.012, rot_z=0.08, rough=0.9)
    box("g3_scarf2", rx - 0.05, y - 0.05, 1.545, 0.055, 0.11, 0.06, "teal", bevel=0.018, rough=0.9)
    sphere("g3_brooch", rx - 0.075, y - 0.04, 1.485, 0.02, "amber", rough=0.4)


def j_armchair():
    """Teal reading armchair facing the rug (local +y = forward)."""
    cx, cy, yaw = 0.98, 1.20, -1.80

    def L(dx, dy):
        return local(cx, cy, yaw, dx, dy)

    def part(name, dx, dy, zc, sx, sy, sz, color, bevel=0.03, rough=0.9, extra_yaw=0.0):
        px, py = L(dx, dy)
        return box(name, px, py, zc, sx, sy, sz, color, bevel=bevel, rot_z=yaw + extra_yaw, rough=rough)

    for dx in (-0.30, 0.30):
        for dy in (-0.28, 0.28):
            px, py = L(dx, dy)
            box("jac_leg", px, py, 0.09, 0.055, 0.055, 0.13, "wood_deep", bevel=0.012, rot_z=yaw)
    part("jac_base", 0.0, 0.0, 0.21, 0.76, 0.74, 0.16, "wood_dark", bevel=0.025, rough=0.8)
    part("jac_seat", 0.0, 0.03, 0.365, 0.62, 0.60, 0.15, "teal", bevel=0.05, rough=0.95)
    for s in (-1, 1):
        part("jac_arm_frame", s * 0.345, 0.02, 0.40, 0.15, 0.74, 0.30, "wood_dark", bevel=0.025, rough=0.8)
        part("jac_arm_pad", s * 0.345, 0.02, 0.595, 0.17, 0.74, 0.09, "teal", bevel=0.035, rough=0.95)
    part("jac_back_frame", 0.0, -0.35, 0.60, 0.78, 0.16, 0.74, "wood_dark", bevel=0.03, rough=0.8)
    part("jac_back_pad", 0.0, -0.265, 0.63, 0.62, 0.07, 0.54, "teal", bevel=0.03, rough=0.95)
    part("jac_back_crest", 0.0, -0.35, 0.985, 0.82, 0.185, 0.07, "wood_dark", bevel=0.02, rough=0.8)
    for bx in (-0.16, 0.0, 0.16):
        px, py = L(bx, -0.225)
        sphere("jac_button", px, py, 0.66, 0.02, "crimson", rough=0.6)
    part("jac_cushion", 0.10, -0.10, 0.56, 0.26, 0.12, 0.28, "amber", bevel=0.05, rough=0.9, extra_yaw=0.35)


def j_floor_lamp(night):
    cx, cy = 0.42, 1.80
    cyl("fl_base", cx, cy, 0.02, 0.16, 0.035, "wood_deep", verts=20, rough=0.5)
    cyl("fl_stem", cx, cy, 0.055, 0.017, 1.46, "brass", verts=12, rough=0.4, metallic=0.6)
    shade_emit = 1.35 if night else 0.15
    cyl("fl_shade", cx, cy, 1.50, 0.20, 0.24, "crimson", verts=24, r2=0.12, rough=0.85, emit=shade_emit)
    sphere("fl_bulb", cx, cy, 1.57, 0.055, "#ffe3ad", emit=(3.2 if night else 0.9), rough=0.3)


def j_side_table():
    cx, cy = 1.32, 0.48
    cyl("st_base", cx, cy, 0.022, 0.15, 0.04, "wood_deep", verts=20, rough=0.7)
    cyl("st_col", cx, cy, 0.06, 0.034, 0.45, "wood_deep", verts=14, rough=0.7)
    cyl("st_top", cx, cy, 0.50, 0.23, 0.04, "wood", verts=24, rough=0.72)
    cyl("st_rim", cx, cy, 0.535, 0.21, 0.012, "wood_light", verts=24, rough=0.72)
    box("st_book_a", cx - 0.03, cy + 0.02, 0.558, 0.22, 0.16, 0.036, "crimson", bevel=0.01, rot_z=0.22)
    box("st_book_b", cx - 0.025, cy + 0.025, 0.588, 0.20, 0.15, 0.028, "teal_dark", bevel=0.008, rot_z=-0.12)
    cyl("st_saucer", cx + 0.11, cy - 0.05, 0.54, 0.058, 0.008, "cream", verts=20, rough=0.5)
    cyl("st_cup", cx + 0.11, cy - 0.05, 0.548, 0.036, 0.055, "cream", verts=18, rough=0.5)
    cyl("st_tea", cx + 0.11, cy - 0.05, 0.0, 0.029, 0.003, "#6b4a2e", verts=16, zc=0.601, rough=0.4)


def j_plant():
    """Snake plant in a glazed teal pot (compact, distinct from Alex's round bush)."""
    px, py = 4.36, 0.22
    cyl("jplant_pot", px, py, 0.02, 0.115, 0.30, "teal_dark", verts=20, r2=0.155, rough=0.35)
    cyl("jplant_band", px, py, 0.16, 0.151, 0.04, "cream", verts=20, rough=0.45)
    cyl("jplant_rim", px, py, 0.32, 0.165, 0.035, "teal_dark", verts=20, rough=0.35)
    cyl("jplant_soil", px, py, 0.0, 0.14, 0.02, "#3c2f26", verts=20, zc=0.35, rough=0.95)
    blades = [
        (-0.13, -0.04, 0.034, 0.58, "leaf", 0.14, 0.08),
        (0.01, -0.08, 0.036, 0.78, "green", -0.04, -0.12),
        (0.12, 0.00, 0.036, 0.66, "leaf", -0.12, 0.06),
        (-0.05, 0.09, 0.035, 0.70, "leaf", 0.06, 0.15),
        (-0.13, 0.05, 0.030, 0.48, "green", 0.18, 0.10),
        (0.08, 0.10, 0.032, 0.54, "green", -0.16, -0.12),
        (0.00, 0.00, 0.043, 0.90, "leaf", 0.0, 0.0),
        (0.04, -0.03, 0.029, 0.62, "cream", 0.02, -0.05),  # variegated pale blade accent
    ]
    for dx, dy, w, h, col, tx, ty in blades:
        sphere("jplant_blade", px + dx, py + dy, 0.34 + h * 0.5, 1.0, col,
               scale=(w, w * 0.55, h * 0.5), rot=(tx, ty, 0.0), rough=0.85)


def j_posters():
    """Two framed theatre posters on the right wall above the desk."""
    W = ROOM_W
    # Poster A: crimson night, cream moon, lone figure, amber stage
    slab("jpA_frame", W - 0.042, 0.56, W, 1.04, 1.28, 1.96, "wood_dark", bevel=0.016)
    slab("jpA_bg", W - 0.050, 0.60, W - 0.04, 1.00, 1.32, 1.92, "crimson", bevel=0.003, rough=0.85)
    cyl_x("jpA_moon", W - 0.056, 0.84, 1.76, 0.115, 0.012, "cream", verts=24, rough=0.85)
    slab("jpA_stage", W - 0.056, 0.60, W - 0.048, 1.00, 1.32, 1.44, "amber", bevel=0.002, rough=0.85)
    slab("jpA_fig", W - 0.058, 0.68, W - 0.050, 0.74, 1.46, 1.69, "wine", bevel=0.003)
    cyl_x("jpA_fighead", W - 0.058, 0.71, 1.73, 0.036, 0.012, "wine", verts=18, rough=0.85)
    slab("jpA_title", W - 0.058, 0.65, W - 0.050, 0.92, 1.375, 1.395, "cream", bevel=0.0, rough=0.85)
    slab("jpA_title2", W - 0.058, 0.72, W - 0.050, 0.86, 1.345, 1.36, "amber", bevel=0.0, rough=0.85)
    # Poster B: teal spotlight, amber sun, crimson ribbon
    slab("jpB_frame", W - 0.042, 1.10, W, 1.56, 1.34, 1.92, "wood_dark", bevel=0.016)
    slab("jpB_bg", W - 0.050, 1.14, W - 0.04, 1.52, 1.38, 1.88, "teal_dark", bevel=0.003, rough=0.85)
    cyl_x("jpB_sun", W - 0.056, 1.33, 1.72, 0.10, 0.012, "amber", verts=24, rough=0.85)
    box("jpB_ribbon", W - 0.057, 1.33, 1.555, 0.012, 0.30, 0.07, "crimson", bevel=0.002, rot=(0.58, 0.0, 0.0))
    for yy, zz in ((1.20, 1.80), (1.46, 1.50), (1.20, 1.48), (1.45, 1.82)):
        cyl_x("jpB_star", W - 0.058, yy, zz, 0.022, 0.012, "cream", verts=14, rough=0.85)
    slab("jpB_title", W - 0.058, 1.19, W - 0.050, 1.47, 1.415, 1.435, "cream", bevel=0.0, rough=0.85)


def build_jordan_shell(night: bool):
    W, D, H = ROOM_W, ROOM_D, WALL_H
    T = 0.16
    slab("plinth", -0.24, -0.24, W + 0.24, D + 0.24, -0.20, 0.0, "wood_deep", bevel=0.025, rough=0.72)
    slab("subfloor", 0.0, 0.0, W, D, 0.0, 0.011, "leg", rough=0.9)
    # dark walnut planks running along y (distinct from Alex's along-x planks)
    rng = random.Random(13)
    cols = 15
    cw = W / cols
    for i in range(cols):
        x0 = i * cw + 0.0025
        x1 = (i + 1) * cw - 0.0025
        cuts = [rng.uniform(1.1, 1.8), rng.uniform(2.8, 3.5)] if i % 2 == 0 else [rng.uniform(1.6, 3.0)]
        ys = [0.0] + cuts + [D]
        for j in range(len(ys) - 1):
            y0 = ys[j] + (0.0025 if j > 0 else 0.0)
            y1 = ys[j + 1] - (0.0025 if j < len(ys) - 2 else 0.0)
            col = ("jfloor", "jfloor2", "jfloor3")[rng.randrange(3)]
            slab("plank", x0, y0, x1, y1, 0.011, 0.02, col, bevel=0.004, rough=0.7)

    dx0, dx1, dh = 0.55, 1.50, 2.02
    wx0, wx1, wz0, wz1 = 3.05, 4.00, 1.25, 2.02
    # left wall pieces around the door (x 0.55..1.50) and window (x 2.98..4.12)
    slab("wall_l_0", -T, D, dx0, D + T, 0.0, H, "jwall", bevel=0.015)
    slab("wall_l_1", dx1, D, wx0, D + T, 0.0, H, "jwall", bevel=0.015)
    slab("wall_l_2", wx1, D, W, D + T, 0.0, H, "jwall", bevel=0.015)
    slab("wall_l_below", wx0, D, wx1, D + T, 0.0, wz0, "jwall")
    slab("wall_l_above", wx0, D, wx1, D + T, wz1, H, "jwall")
    slab("wall_l_head", dx0, D, dx1, D + T, dh, H, "jwall")
    slab("wall_r", W, -T, W + T, D + T, 0.0, H, "jwall", bevel=0.015)
    slab("cap_l", -T - 0.02, D - 0.03, W + T + 0.02, D + T + 0.03, H, H + 0.05, "wood_dark", bevel=0.012)
    slab("cap_r", W - 0.03, -T - 0.02, W + T + 0.03, D - 0.03, H, H + 0.05, "wood_dark", bevel=0.012)

    # wainscot + rails + baseboards (left wall split around the door)
    for ya, yb, tag in ((0.0, dx0, "a"), (dx1, W, "b")):
        slab("wains_l_" + tag, ya, D - 0.016, yb, D, 0.13, 1.03, "jcrimson", rough=0.85)
        gx = 0.24
        while gx < yb - 0.05:
            if gx > ya + 0.06:
                slab("bead_l", gx - 0.006, D - 0.022, gx + 0.006, D - 0.016, 0.13, 1.03, "jcrimson_dark", rough=0.85)
            gx += 0.24
    slab("rail_l_a", 0.0, D - 0.05, dx0 - 0.075, D, 1.03, 1.105, "wood_deep", bevel=0.014)
    slab("rail_l_b", dx1 + 0.075, D - 0.05, W, D, 1.03, 1.105, "wood_deep", bevel=0.014)
    slab("base_l_a", 0.0, D - 0.05, dx0 - 0.075, D, 0.02, 0.13, "wood_deep", bevel=0.012)
    slab("base_l_b", dx1 + 0.075, D - 0.05, W, D, 0.02, 0.13, "wood_deep", bevel=0.012)
    slab("wains_r", W - 0.016, 0.0, W, D - 0.016, 0.13, 1.03, "jcrimson", rough=0.85)
    gy = 0.24
    while gy < D - 0.05:
        slab("bead_r", W - 0.022, gy - 0.006, W - 0.016, gy + 0.006, 0.13, 1.03, "jcrimson_dark", rough=0.85)
        gy += 0.24
    slab("rail_r", W - 0.05, 0.0, W, D - 0.05, 1.03, 1.105, "wood_deep", bevel=0.014)
    slab("base_r", W - 0.05, 0.0, W, D - 0.05, 0.02, 0.13, "wood_deep", bevel=0.012)

    build_window_left(night, wx0, wx1, wz0, wz1, [(2.73, 3.07), (3.98, 4.32)], "crimson", "jcrimson")

    # door on the left wall: frame, threshold, plaque, open leaf (hinged at far jamb x=1.50)
    slab("door_post_l", dx0 - 0.075, D - 0.04, dx0, D + T + 0.03, 0.0, dh + 0.075, "wood_deep", bevel=0.015)
    slab("door_post_r", dx1, D - 0.04, dx1 + 0.075, D + T + 0.03, 0.0, dh + 0.075, "wood_deep", bevel=0.015)
    slab("door_lintel", dx0, D - 0.04, dx1, D + T + 0.03, dh, dh + 0.075, "wood_deep", bevel=0.015)
    slab("door_threshold", dx0, D - 0.07, dx1, D + T + 0.02, 0.0, 0.03, "wood_dark", bevel=0.008)
    slab("door_plate", 0.17, D - 0.032, 0.40, D - 0.015, 1.58, 1.74, "brown_brass", bevel=0.01,
         metallic=0.45, rough=0.45)
    slab("door_plate_slot", 0.22, D - 0.037, 0.35, D - 0.03, 1.65, 1.672, "slate_dark", bevel=0.0)
    theta = math.radians(85.0)
    hinges = (dx1 - 0.015, D - 0.015)
    ldx, ldy = -math.cos(theta), -math.sin(theta)
    lnx, lny = -ldy, ldx
    leaf_len = 0.92
    lcx = hinges[0] + ldx * leaf_len * 0.5
    lcy = hinges[1] + ldy * leaf_len * 0.5
    leaf_yaw = math.atan2(ldy, ldx)
    box("door_leaf", lcx, lcy, 1.0, leaf_len, 0.046, 1.95, "wood", bevel=0.014, rot_z=leaf_yaw)
    for side in (-1.0, 1.0):
        for tz, ph in ((1.42, 0.72), (0.62, 0.86)):
            px = hinges[0] + ldx * 0.46 + lnx * side * 0.032
            py = hinges[1] + ldy * 0.46 + lny * side * 0.032
            box("door_panel", px, py, tz, ph, 0.014, 0.56, "wood_light", bevel=0.012, rot_z=leaf_yaw)
    for side in (-1.0, 1.0):
        kx = hinges[0] + ldx * 0.83 + lnx * side * 0.055
        ky = hinges[1] + ldy * 0.83 + lny * side * 0.055
        sphere("door_knob", kx, ky, 1.0, 0.032, "brass", rough=0.35)
        sphere("door_knob_in", kx - lnx * side * 0.015, ky - lny * side * 0.015, 1.0, 0.02, "wood_dark")


def build_bedroom_2(night: bool):
    build_jordan_shell(night)
    j_rug()
    j_dresser_mirror(night)
    j_bed()
    j_trunk()
    j_desk_chair(night)
    j_bookshelf()
    j_costume_rack()
    j_armchair()
    j_floor_lamp(night)
    j_side_table()
    j_plant()
    j_posters()


# --------------------------------------------------------------------------- Sam's Room (J09)
def sam_posters():
    """Two framed posters (dark code editor + deep-space print) on the right wall
    above the desk, plus a cluster of sticky notes beside the door frame."""
    W = ROOM_W
    # --- Poster A: dark code editor with glowing cyan / ice / amber lines
    slab("spA_frame", W - 0.042, 1.86, W, 2.42, 1.43, 1.99, "wood_dark", bevel=0.016)
    slab("spA_bg", W - 0.050, 1.90, W - 0.04, 2.38, 1.47, 1.95, "sn_screen", bevel=0.003, rough=0.8)
    slab("spA_tab", W - 0.056, 1.94, W - 0.048, 2.34, 1.895, 1.935, "sn_navy", bevel=0.002, rough=0.8)
    for k, yy in enumerate((1.955, 2.02, 2.085)):
        slab("spA_tabdot", W - 0.058, yy, W - 0.054, yy + 0.035, 1.905, 1.925,
             ("sn_sky", "amber", "sn_teal_light")[k], bevel=0.0)
    code = [
        (1.945, 0.10, 1.845, "sn_sky"),
        (1.945, 0.17, 1.800, "sn_ice"),
        (1.975, 0.12, 1.755, "amber"),
        (1.975, 0.21, 1.710, "sn_teal_light"),
        (2.010, 0.09, 1.665, "sn_sky"),
        (2.010, 0.15, 1.620, "sn_ice"),
        (1.945, 0.08, 1.575, "amber"),
        (1.945, 0.14, 1.530, "sn_sky"),
        (1.975, 0.19, 1.485, "sn_teal_light"),
    ]
    for y0, w, zc, col in code:
        slab("spA_code", W - 0.058, y0, W - 0.050, y0 + w, zc - 0.014, zc + 0.014, col,
             bevel=0.0, emit=(0.85 if col != "amber" else 0.9))
    for i in range(8):
        slab("spA_tick", W - 0.058, 1.915, W - 0.052, 1.932, 1.565 + i * 0.045, 1.572 + i * 0.045,
             "slate", bevel=0.0)
    # bracket glyphs "< >" in ice at the bottom right of the canvas
    box("spA_br1", W - 0.06, 2.27, 1.555, 0.008, 0.018, 0.075, "sn_ice", bevel=0.0, rot=(0.6, 0.0, 0.0))
    box("spA_br2", W - 0.06, 2.27, 1.555, 0.008, 0.018, 0.075, "sn_ice", bevel=0.0, rot=(-0.6, 0.0, 0.0))
    box("spA_br3", W - 0.06, 2.31, 1.555, 0.008, 0.018, 0.075, "sn_ice", bevel=0.0, rot=(0.6, 0.0, 0.0))
    box("spA_br4", W - 0.06, 2.31, 1.555, 0.008, 0.018, 0.075, "sn_ice", bevel=0.0, rot=(-0.6, 0.0, 0.0))

    # --- Poster B: deep-space print with ringed planet, moon, stars and a tiny rocket
    slab("spB_frame", W - 0.042, 2.54, W, 3.10, 1.43, 1.99, "wood_dark", bevel=0.016)
    slab("spB_bg", W - 0.050, 2.58, W - 0.04, 3.06, 1.47, 1.95, "sn_space", bevel=0.003, rough=0.85)
    cyl_x("spB_planet", W - 0.058, 2.77, 1.76, 0.115, 0.014, "amber", verts=26, rough=0.8)
    box("spB_ring", W - 0.061, 2.77, 1.76, 0.008, 0.36, 0.030, "sn_ice", bevel=0.0,
        rot=(0.42, 0.0, 0.0), emit=0.25)
    sphere("spB_planet_hl", W - 0.066, 2.745, 1.795, 0.045, "cream", scale=(1.0, 0.35, 1.0), rough=0.8)
    cyl_x("spB_moon", W - 0.058, 2.985, 1.60, 0.052, 0.014, "sn_sky", verts=22, rough=0.8, emit=0.2)
    sphere("spB_moon_hl", W - 0.066, 2.97, 1.615, 0.022, "sn_ice", scale=(1.0, 1.0, 1.0), rough=0.8)
    for i, (sy, sz, r) in enumerate(((2.95, 1.86, 0.017), (2.64, 1.86, 0.013), (2.70, 1.55, 0.014),
                                     (3.00, 1.79, 0.011), (2.61, 1.70, 0.010), (2.90, 1.53, 0.012))):
        cyl_x("spB_star%d" % i, W - 0.058, sy, sz, r, 0.012, "cream", verts=10, rough=0.6, emit=0.5)
    box("spB_rocket", W - 0.062, 2.855, 1.705, 0.012, 0.045, 0.15, "cream", bevel=0.012,
        rot=(0.55, 0.0, 0.0))
    box("spB_nose", W - 0.063, 2.895, 1.785, 0.012, 0.032, 0.05, "amber", bevel=0.01,
        rot=(0.55, 0.0, 0.0))
    for s in (-1, 1):
        box("spB_fin", W - 0.064, 2.825 + s * 0.030, 1.655, 0.010, 0.022, 0.055, "sn_sky",
            bevel=0.006, rot=(0.55, 0.0, 0.0))
    box("spB_flame", W - 0.063, 2.825, 1.612, 0.012, 0.026, 0.048, "red", bevel=0.01,
        rot=(0.55, 0.0, 0.0), emit=0.6)

    # --- sticky-note cluster between the door frame and the posters
    for ny, nz, nw, nh, ncol in ((1.685, 1.60, 0.090, 0.080, "amber"),
                                 (1.755, 1.52, 0.075, 0.075, "sn_sky"),
                                 (1.66, 1.45, 0.080, 0.070, "cream"),
                                 (1.78, 1.63, 0.060, 0.055, "sn_teal_light")):
        slab("sn_wallnote", W - 0.010, ny - nw * 0.5, W - 0.003, ny + nw * 0.5,
             nz - nh * 0.5, nz + nh * 0.5, ncol, bevel=0.0, rough=0.9)


def build_sam_shell(night: bool):
    W, D, H = ROOM_W, ROOM_D, WALL_H
    T = 0.16
    slab("plinth", -0.24, -0.24, W + 0.24, D + 0.24, -0.20, 0.0, "wood_deep", bevel=0.025, rough=0.72)
    slab("subfloor", 0.0, 0.0, W, D, 0.0, 0.011, "leg", rough=0.9)
    # cool grey planks running along y (columns), staggered cuts
    rng = random.Random(43)
    cols = 14
    cw = W / cols
    for i in range(cols):
        x0 = i * cw + 0.0025
        x1 = (i + 1) * cw - 0.0025
        cuts = [rng.uniform(1.05, 1.75), rng.uniform(2.65, 3.45)] if i % 2 == 0 else [rng.uniform(1.45, 3.05)]
        ys = [0.0] + cuts + [D]
        for j in range(len(ys) - 1):
            y0 = ys[j] + (0.0025 if j > 0 else 0.0)
            y1 = ys[j + 1] - (0.0025 if j < len(ys) - 2 else 0.0)
            col = ("sfloor", "sfloor2", "sfloor3")[rng.randrange(3)]
            slab("plank", x0, y0, x1, y1, 0.011, 0.02, col, bevel=0.004, rough=0.72)

    dy0, dy1, dh = 0.55, 1.50, 2.02
    wx0, wx1, wz0, wz1 = 1.68, 2.74, 1.10, 2.00
    # left wall (y = D) around the window opening
    slab("wall_l_0", -T, D, wx0, D + T, 0.0, H, "swall", bevel=0.015)
    slab("wall_l_1", wx1, D, W, D + T, 0.0, H, "swall", bevel=0.015)
    slab("wall_l_below", wx0, D, wx1, D + T, 0.0, wz0, "swall")
    slab("wall_l_above", wx0, D, wx1, D + T, wz1, H, "swall")
    # right wall (x = W) around the door opening
    slab("wall_r_near", W, -T, W + T, dy0, 0.0, H, "swall", bevel=0.015)
    slab("wall_r_far", W, dy1, W + T, D + T, 0.0, H, "swall", bevel=0.015)
    slab("wall_r_head", W, dy0, W + T, dy1, dh, H, "swall")
    slab("cap_l", -T - 0.02, D - 0.03, W + T + 0.02, D + T + 0.03, H, H + 0.05, "wood_dark", bevel=0.012)
    slab("cap_r", W - 0.03, -T - 0.02, W + T + 0.03, D - 0.03, H, H + 0.05, "wood_dark", bevel=0.012)

    # navy wainscot + wood rail / baseboard
    slab("wains_l", 0.0, D - 0.016, W, D, 0.13, 1.03, "sn_navy", rough=0.85)
    gx = 0.24
    while gx < W - 0.05:
        slab("bead_l", gx - 0.006, D - 0.022, gx + 0.006, D - 0.016, 0.13, 1.03, "sn_navy_dark", rough=0.85)
        gx += 0.24
    slab("rail_l", 0.0, D - 0.05, W, D, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("base_l", 0.0, D - 0.05, W, D, 0.02, 0.13, "wood_deep", bevel=0.012)
    for ya, yb, tag in ((0.0, dy0, "near"), (dy1, D - 0.016, "far")):
        slab("wains_r_" + tag, W - 0.016, ya, W, yb, 0.13, 1.03, "sn_navy", rough=0.85)
        gy = 0.24
        while gy < D - 0.05:
            if ya <= gy <= yb:
                slab("bead_r", W - 0.022, gy - 0.006, W - 0.016, gy + 0.006, 0.13, 1.03,
                     "sn_navy_dark", rough=0.85)
            gy += 0.24
    slab("rail_r_near", W - 0.05, 0.0, W, dy0, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("rail_r_far", W - 0.05, dy1, W, D - 0.05, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("base_r_near", W - 0.05, 0.0, W, dy0, 0.02, 0.13, "wood_deep", bevel=0.012)
    slab("base_r_far", W - 0.05, dy1, W, D - 0.05, 0.02, 0.13, "wood_deep", bevel=0.012)

    # left-wall window + blue curtains
    build_window_left(night, wx0, wx1, wz0, wz1, [(1.40, 1.78), (2.64, 3.02)], "sn_blue", "sn_navy")

    # right-wall door: frame, threshold, plaque, open leaf hinged at far jamb (70 deg)
    slab("door_post_a", W - 0.04, dy0 - 0.075, W + T + 0.03, dy0, 0.0, dh + 0.075, "wood_deep", bevel=0.015)
    slab("door_post_b", W - 0.04, dy1, W + T + 0.03, dy1 + 0.075, 0.0, dh + 0.075, "wood_deep", bevel=0.015)
    slab("door_lintel", W - 0.04, dy0, W + T + 0.03, dy1, dh, dh + 0.075, "wood_deep", bevel=0.015)
    slab("door_threshold", W - 0.07, dy0, W + T + 0.02, dy1, 0.0, 0.03, "wood_dark", bevel=0.008)
    theta = math.radians(70.0)
    hinges = (W - 0.015, dy1)
    ldx, ldy = -math.sin(theta), -math.cos(theta)
    lnx, lny = -ldy, ldx
    leaf_len = 0.92
    lcx = hinges[0] + ldx * leaf_len * 0.5
    lcy = hinges[1] + ldy * leaf_len * 0.5
    leaf_yaw = math.atan2(ldy, ldx)
    box("door_leaf", lcx, lcy, 1.0, leaf_len, 0.046, 1.95, "wood", bevel=0.014, rot_z=leaf_yaw)
    for side in (-1.0, 1.0):
        for tz, ph in ((1.42, 0.72), (0.62, 0.86)):
            px = hinges[0] + ldx * 0.46 + lnx * side * 0.032
            py = hinges[1] + ldy * 0.46 + lny * side * 0.032
            box("door_panel", px, py, tz, ph, 0.014, 0.56, "wood_light", bevel=0.012, rot_z=leaf_yaw)
    for side in (-1.0, 1.0):
        kx = hinges[0] + ldx * 0.83 + lnx * side * 0.055
        ky = hinges[1] + ldy * 0.83 + lny * side * 0.055
        sphere("door_knob", kx, ky, 1.0, 0.032, "brass", rough=0.35)
        sphere("door_knob_in", kx - lnx * side * 0.015, ky - lny * side * 0.015, 1.0, 0.02, "wood_dark")
    # brass plaque + tiny cyan smart-lock LED on the near wall strip beside the door
    slab("door_plate", W - 0.035, 0.16, W - 0.02, 0.42, 1.58, 1.76, "brown_brass", bevel=0.01,
         metallic=0.45, rough=0.45)
    slab("door_plate_slot", W - 0.04, 0.22, W - 0.03, 0.36, 1.65, 1.675, "slate_dark", bevel=0.0)
    sphere("door_led", W - 0.043, 0.34, 1.71, 0.013, "sn_cyan", rough=0.3, emit=(1.6 if night else 0.7))
    sam_posters()


def sam_rug():
    """Navy pixel-motif rug with ice/sky frames and a teal medallion."""
    x0, x1, y0, y1 = 1.26, 3.60, 0.26, 1.62
    slab("srug_base", x0, y0, x1, y1, 0.02, 0.034, "sn_navy_dark", bevel=0.01, rough=0.95)
    m, w = 0.045, 0.026
    slab("srug_c_t", x0 + m, y0 + m, x1 - m, y0 + m + w, 0.034, 0.040, "sn_ice", rough=0.93)
    slab("srug_c_b", x0 + m, y1 - m - w, x1 - m, y1 - m, 0.034, 0.040, "sn_ice", rough=0.93)
    slab("srug_c_l", x0 + m, y0 + m + w, x0 + m + w, y1 - m - w, 0.034, 0.040, "sn_ice", rough=0.93)
    slab("srug_c_r", x1 - m - w, y0 + m + w, x1 - m, y1 - m - w, 0.034, 0.040, "sn_ice", rough=0.93)
    fx0, fx1, fy0, fy1 = x0 + 0.085, x1 - 0.085, y0 + 0.085, y1 - 0.085
    slab("srug_field", fx0, fy0, fx1, fy1, 0.032, 0.037, "navy", rough=0.95)
    a, aw = 0.045, 0.022
    slab("srug_a_t", fx0 + a, fy0 + a, fx1 - a, fy0 + a + aw, 0.037, 0.0405, "sn_sky", rough=0.92)
    slab("srug_a_b", fx0 + a, fy1 - a - aw, fx1 - a, fy1 - a, 0.037, 0.0405, "sn_sky", rough=0.92)
    slab("srug_a_l", fx0 + a, fy0 + a + aw, fx0 + a + aw, fy1 - a - aw, 0.037, 0.0405, "sn_sky", rough=0.92)
    slab("srug_a_r", fx1 - a - aw, fy0 + a + aw, fx1 - a, fy1 - a - aw, 0.037, 0.0405, "sn_sky", rough=0.92)
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    box("srug_med1", cx, cy, 0.040, 0.60, 0.60, 0.008, "sn_navy_dark", rot_z=math.pi / 4.0, rough=0.92)
    box("srug_med2", cx, cy, 0.043, 0.44, 0.44, 0.007, "sn_sky", rot_z=math.pi / 4.0, rough=0.92)
    box("srug_med3", cx, cy, 0.0455, 0.28, 0.28, 0.006, "sn_teal", rot_z=math.pi / 4.0, rough=0.92)
    box("srug_med4", cx, cy, 0.0475, 0.13, 0.13, 0.005, "amber", rot_z=math.pi / 4.0, rough=0.92)
    # pixel-tile rows along both long edges ("code blocks")
    cols = ["sn_teal_light", "sn_sky", "sn_teal", "sn_ice", "sn_blue"]
    for row, ty in enumerate((y0 + 0.20, y1 - 0.20)):
        for k in range(16):
            tx = x0 + 0.20 + k * 0.13
            col = cols[(k + row * 2) % len(cols)]
            box("srug_pix", tx, ty, 0.0392 + 0.0002 * (k % 3), 0.075, 0.075, 0.005, col,
                bevel=0.0, rough=0.92)
    for dx in (-0.90, 0.90):
        for dy in (-0.30, 0.30):
            box("srug_dia", cx + dx, cy + dy, 0.0395, 0.11, 0.11, 0.005, "sn_sky",
                rot_z=math.pi / 4.0, rough=0.92)


def sam_bed():
    """Sam's bed: navy-painted frame, channel-tufted navy headboard, navy blanket,
    ice fold, teal throw and sky/teal cushions (head against the left wall)."""
    xc = 1.02
    for dx in (-0.49, 0.49):
        for yy in (1.93, 3.82):
            box("sbed_leg", xc + dx, yy, 0.13, 0.075, 0.075, 0.22, "wood_deep", bevel=0.014)
    box("sbed_rail", xc, 2.90, 0.33, 1.02, 2.02, 0.20, "sn_navy_dark", bevel=0.02)
    box("sbed_rail_trim", xc, 2.90, 0.43, 1.04, 2.04, 0.03, "sn_navy", bevel=0.01)
    # footboard
    box("sbed_foot", xc, 1.87, 0.655, 1.06, 0.075, 0.45, "sn_navy_dark", bevel=0.02)
    box("sbed_foot_panel", xc, 1.825, 0.655, 0.84, 0.022, 0.26, "sn_teal", bevel=0.02, rough=0.9)
    box("sbed_foot_cap", xc, 1.87, 0.90, 1.12, 0.10, 0.055, "wood_light", bevel=0.016)
    for dx in (-0.50, 0.50):
        box("sbed_foot_post", xc + dx, 1.87, 0.45, 0.09, 0.09, 0.86, "sn_navy_dark", bevel=0.016)
        box("sbed_foot_postcap", xc + dx, 1.87, 0.905, 0.105, 0.105, 0.05, "wood_light", bevel=0.016)
    # headboard (y = 3.94), channel-tufted navy pads with warm oak caps
    hy = 3.94
    for dx in (-0.52, 0.52):
        box("sbed_head_post", xc + dx, hy, 0.54, 0.10, 0.10, 1.08, "sn_navy_dark", bevel=0.02)
        box("sbed_head_cap", xc + dx, hy, 1.105, 0.115, 0.115, 0.055, "wood_light", bevel=0.018)
        sphere("sbed_head_finial", xc + dx, hy, 1.145, 0.032, "brass", rough=0.35)
    box("sbed_head_panel", xc, hy, 0.72, 0.94, 0.06, 0.64, "sn_navy_dark", bevel=0.02)
    for cx_off in (-0.32, -0.16, 0.0, 0.16, 0.32):
        box("sbed_head_channel", xc + cx_off, hy - 0.04, 0.78, 0.148, 0.035, 0.48, "navy",
            bevel=0.022, rough=0.92)
    box("sbed_head_rail", xc, hy, 1.055, 0.98, 0.085, 0.04, "wood_light", bevel=0.014)
    # mattress + bedding
    box("sbed_mattress", xc, 2.91, 0.525, 0.97, 1.96, 0.19, "cream", bevel=0.05)
    box("sbed_blanket", xc, 2.475, 0.65, 0.985, 1.11, 0.07, "navy", bevel=0.04, rough=0.9)
    for dx in (-0.50, 0.50):
        box("sbed_blanket_side", xc + dx, 2.475, 0.56, 0.03, 1.11, 0.19, "navy", bevel=0.012, rough=0.9)
    box("sbed_fold", xc, 3.08, 0.665, 0.975, 0.15, 0.085, "sn_ice", bevel=0.03, rough=0.9)
    box("sbed_throw", xc, 2.15, 0.70, 0.995, 0.26, 0.035, "teal", bevel=0.014, rough=0.9)
    for yy in (2.09, 2.21):
        box("sbed_throw_s", xc, yy, 0.7195, 1.0, 0.026, 0.012, "sn_sky", bevel=0.0, rough=0.9)
    for dx in (-0.50, 0.50):
        box("sbed_throw_side", xc + dx, 2.15, 0.60, 0.028, 0.26, 0.15, "teal", bevel=0.01, rough=0.9)
    box("sbed_pillow_l", xc - 0.24, 3.62, 0.665, 0.42, 0.36, 0.14, "white", bevel=0.06, rot_z=0.05, rough=0.9)
    box("sbed_pillow_r", xc + 0.24, 3.62, 0.665, 0.42, 0.36, 0.14, "white", bevel=0.06, rot_z=-0.06, rough=0.9)
    box("sbed_cushion_sky", xc - 0.20, 3.30, 0.675, 0.24, 0.24, 0.085, "sn_sky", bevel=0.045, rot_z=-0.18, rough=0.9)
    box("sbed_cushion_teal", xc + 0.18, 3.27, 0.675, 0.22, 0.22, 0.085, "teal", bevel=0.045, rot_z=0.26, rough=0.9)
    # phone resting on the blanket (night-owl alarm)
    box("sbed_phone", xc + 0.28, 2.96, 0.694, 0.085, 0.15, 0.016, "slate_dark", bevel=0.007, rot_z=0.35)
    box("sbed_phone_scr", xc + 0.28, 2.96, 0.704, 0.058, 0.112, 0.004, "sn_teal", bevel=0.0,
        rot_z=0.35, emit=0.5)


def sam_nightstand(night: bool):
    cx, cy = 1.96, 3.70
    top = 0.625
    for dx in (-0.19, 0.19):
        for dy in (-0.17, 0.17):
            box("sns_leg", cx + dx, cy + dy, 0.085, 0.045, 0.045, 0.13, "wood_deep", bevel=0.01)
    box("sns_body", cx, cy, 0.37, 0.48, 0.46, 0.44, "wood_dark", bevel=0.022)
    box("sns_top", cx, cy, 0.6075, 0.52, 0.50, 0.035, "wood_light", bevel=0.012)
    box("sns_drawer", cx, cy - 0.245, 0.46, 0.38, 0.03, 0.17, "sn_navy", bevel=0.012)
    sphere("sns_knob", cx, cy - 0.275, 0.46, 0.022, "brass", rough=0.35)
    # digital alarm clock with cyan display (back-left)
    box("sns_clock", cx - 0.15, cy + 0.145, top + 0.0425, 0.15, 0.065, 0.085, "slate_dark",
        bevel=0.012, rot_z=-0.10)
    box("sns_clock_face", cx - 0.15, cy + 0.178, top + 0.048, 0.115, 0.008, 0.045, "sn_cyan",
        bevel=0.0, rot_z=-0.10, emit=(2.0 if night else 0.9))
    # glowing cyan LED cube night light (back-right)
    box("sns_cube_base", cx + 0.15, cy + 0.145, top + 0.008, 0.10, 0.10, 0.016, "sn_navy_deep", bevel=0.004)
    box("sns_cube", cx + 0.15, cy + 0.145, top + 0.056, 0.075, 0.075, 0.075, "sn_sky", bevel=0.014,
        emit=(1.8 if night else 0.45), rough=0.4)
    # open repair notebook + sketch lines + multitool
    box("sns_book", cx + 0.02, cy - 0.015, top + 0.014, 0.17, 0.19, 0.028, "paper",
        bevel=0.008, rot_z=-0.10, rough=0.9)
    for k, (dx, dy, ln) in enumerate(((-0.042, 0.045, 0.07), (-0.042, -0.035, 0.085), (0.045, 0.02, 0.075))):
        box("sns_sketch", cx + 0.02 + dx, cy - 0.015 + dy, top + 0.031, 0.008, ln, 0.004,
            ("sn_teal", "red_dark")[k % 2], bevel=0.0, rot_z=-0.10)
    box("sns_tool", cx + 0.066, cy + 0.015, top + 0.034, 0.10, 0.026, 0.014, "red", bevel=0.005, rot_z=0.35)
    box("sns_tool_head", cx + 0.112, cy + 0.068, top + 0.034, 0.044, 0.03, 0.011, "slate_light",
        bevel=0.004, rot_z=0.35, metallic=0.4)
    # phone (front-left)
    box("sns_phone", cx - 0.16, cy - 0.13, top + 0.009, 0.08, 0.15, 0.014, "slate_dark", bevel=0.006, rot_z=-0.28)
    box("sns_phone_scr", cx - 0.16, cy - 0.13, top + 0.018, 0.064, 0.125, 0.004, "sn_teal_light",
        bevel=0.0, rot_z=-0.28, emit=(1.2 if night else 0.4))
    # pen (front edge)
    box("sns_pen", cx + 0.06, cy - 0.19, top + 0.009, 0.13, 0.013, 0.012, "amber", bevel=0.004, rot_z=0.10)
    # parts box with fuses (front-right)
    box("sns_parts", cx + 0.17, cy - 0.155, top + 0.022, 0.10, 0.07, 0.044, "slate_dark", bevel=0.01)
    box("sns_parts_lid", cx + 0.17, cy - 0.155, top + 0.047, 0.102, 0.072, 0.010, "sn_navy", bevel=0.006)
    box("sns_parts_latch", cx + 0.17, cy - 0.193, top + 0.03, 0.03, 0.010, 0.022, "brass", bevel=0.003)


def sam_bookshelf(night: bool):
    """Bookshelf on the left wall (facing -y): tech books with spine labels, a NAS
    box, energy drink cans, a debugging rubber duck and a succulent on top."""
    x0, x1 = 3.12, 4.20
    yb, yf = 3.985, 3.62
    top = 1.86
    slab("ssh_back", x0 + 0.02, yb - 0.03, x1 - 0.02, yb, 0.05, top - 0.04, "sn_navy_deep", bevel=0.006)
    slab("ssh_side_l", x0, yf, x0 + 0.045, yb, 0.02, top - 0.04, "wood_dark", bevel=0.014)
    slab("ssh_side_r", x1 - 0.045, yf, x1, yb, 0.02, top - 0.04, "wood_dark", bevel=0.014)
    slab("ssh_plinth", x0 + 0.035, yf + 0.02, x1 - 0.035, yb, 0.02, 0.14, "wood_deep", bevel=0.014)
    slab("ssh_top", x0 - 0.025, yf - 0.028, x1 + 0.025, yb, top - 0.065, top, "wood_light", bevel=0.018)
    shelves = [0.14, 0.56, 0.99, 1.42]
    for sz in shelves[1:]:
        slab("ssh_board", x0 + 0.04, yf + 0.015, x1 - 0.04, yb - 0.03, sz - 0.035, sz, "wood_light", bevel=0.01)
    bays = [(0.14, 0.525), (0.56, 0.955), (0.99, 1.385), (1.42, top - 0.065)]
    rng = random.Random(37)
    colours = ["navy", "sn_navy_dark", "sn_navy", "sn_blue", "sn_sky", "sn_sky", "slate", "slate_dark",
               "teal", "teal_dark", "teal_light", "cream", "white", "amber", "charcoal"]
    bands = ["sn_ice", "amber", "cream", "sn_sky"]
    fx0, fx1 = x0 + 0.065, x1 - 0.065
    starts = [0.20, 0.0, 0.17, 0.0]
    cans_done = False
    for bi, (zbase, ztop) in enumerate(bays):
        maxh = ztop - zbase
        x = fx0 + starts[bi]
        while x < fx1 - 0.03:
            if bi == 1 and not cans_done and x >= fx0 + 0.40:
                for cxk, ccol in ((fx0 + 0.445, "sn_sky"), (fx0 + 0.515, "sn_ice")):
                    cyl("ssh_can", cxk, yf + 0.10, zbase, 0.031, 0.125, ccol, verts=18, rough=0.35, metallic=0.25)
                    cyl("ssh_can_top", cxk, yf + 0.10, zbase + 0.125, 0.027, 0.008, "slate_light",
                        verts=18, rough=0.35, metallic=0.4)
                    cyl("ssh_can_band", cxk, yf + 0.10, zbase + 0.045, 0.032, 0.028, "sn_navy_dark",
                        verts=18, rough=0.4)
                cans_done = True
                x = fx0 + 0.585
                continue
            if rng.random() < 0.10:
                x += rng.uniform(0.03, 0.06)
                continue
            t = rng.uniform(0.040, 0.080)
            if x + t > fx1:
                break
            hh = maxh * rng.uniform(0.58, 0.92)
            depth = rng.uniform(0.17, 0.22)
            col = colours[rng.randrange(len(colours))]
            yc = yf + 0.04 + depth * 0.5 + rng.uniform(0.0, 0.015)
            box("ssh_book", x + t * 0.5, yc, zbase + hh * 0.5 + 0.002, t, depth, hh, col,
                bevel=0.008, rough=0.82)
            if rng.random() < 0.6:
                bcol = bands[rng.randrange(len(bands))]
                box("ssh_band", x + t * 0.5, yc - depth * 0.5 - 0.003, zbase + hh * 0.70,
                    t * 0.78, 0.006, 0.024, bcol, bevel=0.0, rough=0.6)
            x += t + rng.uniform(0.003, 0.008)
    # bay 0: small NAS / server box with status LEDs
    box("ssh_nas", fx0 + 0.075, yf + 0.115, 0.20, 0.15, 0.19, 0.11, "slate_dark", bevel=0.015)
    for k, (dx, col) in enumerate(((-0.042, "sn_cyan"), (0.0, "amber"), (0.042, "sn_cyan"))):
        box("ssh_nas_led", fx0 + 0.075 + dx, yf + 0.017, 0.215, 0.014, 0.006, 0.014, col,
            bevel=0.0, emit=(1.6 if night else 0.7))
    # bay 2: rubber-duck debugging mascot
    dz = 0.99
    sphere("ssh_duck", fx0 + 0.09, yf + 0.10, dz + 0.052, 0.045, "amber", scale=(1.15, 1.0, 0.82), rough=0.5)
    sphere("ssh_duck_head", fx0 + 0.09, yf + 0.075, dz + 0.11, 0.034, "amber", rough=0.5)
    box("ssh_duck_beak", fx0 + 0.09, yf + 0.040, dz + 0.106, 0.028, 0.032, 0.014, "terracotta", bevel=0.006)
    for s in (-1, 1):
        sphere("ssh_duck_eye", fx0 + 0.09 + s * 0.018, yf + 0.062, dz + 0.122, 0.006, "leg", rough=0.4)
    # ---- on top (z = top): succulent, horizontal book stack, energy drink can
    sx, sy = x0 + 0.21, yf + 0.16
    cyl("ssh_pot", sx, sy, top, 0.058, 0.085, "sn_teal", verts=18, r2=0.078, rough=0.4)
    cyl("ssh_soil", sx, sy, 0.0, 0.066, 0.016, "#3c2f26", verts=18, zc=top + 0.082, rough=0.95)
    for dx, dy, dz2, r, col in ((0.0, 0.0, 0.155, 0.060, "leaf"), (0.062, 0.02, 0.132, 0.044, "green"),
                                (-0.058, 0.03, 0.130, 0.042, "leaf"), (0.01, -0.058, 0.128, 0.042, "sn_teal_light"),
                                (0.02, 0.06, 0.134, 0.040, "sage")):
        sphere("ssh_succ", sx + dx, sy + dy, top + dz2, r, col, scale=(1.0, 1.0, 0.72), rough=0.85)
    bx, by = x0 + 0.60, yf + 0.16
    box("ssh_stack_a", bx, by, top + 0.022, 0.26, 0.20, 0.040, "sn_navy_dark", bevel=0.012, rot_z=0.06)
    box("ssh_stack_b", bx + 0.01, by, top + 0.058, 0.24, 0.18, 0.034, "cream", bevel=0.01, rot_z=-0.10)
    box("ssh_stack_c", bx - 0.01, by, top + 0.089, 0.20, 0.15, 0.028, "teal_dark", bevel=0.01, rot_z=0.13)
    cxk = x1 - 0.17
    cyl("ssh_top_can", cxk, yf + 0.15, top, 0.031, 0.125, "sn_sky", verts=18, rough=0.35, metallic=0.25)
    cyl("ssh_top_can_lid", cxk, yf + 0.15, top + 0.125, 0.027, 0.008, "slate_light", verts=18,
        rough=0.35, metallic=0.4)
    cyl("ssh_top_can_band", cxk, yf + 0.15, top + 0.045, 0.032, 0.028, "sn_navy_dark", verts=18, rough=0.4)


def sam_desk(night: bool):
    x0, x1, y0, y1 = 4.04, 4.80, 1.70, 3.20
    top = 0.82
    slab("sd_top", x0 - 0.02, y0 - 0.02, x1, y1 + 0.02, 0.77, top, "wood", bevel=0.018)
    # slate steel frame + far-end drawer pedestal
    for xx in (x0 + 0.04, x1 - 0.06):
        slab("sd_leg", xx, y0 + 0.05, xx + 0.055, y0 + 0.105, 0.02, 0.77, "slate_dark", bevel=0.01)
    slab("sd_apron_front", x0 + 0.02, y0 + 0.085, x0 + 0.065, y1 - 0.10, 0.675, 0.77, "slate_dark", bevel=0.01)
    slab("sd_apron_end", x0 + 0.02, y0 + 0.085, x1 - 0.08, y0 + 0.13, 0.675, 0.77, "slate_dark", bevel=0.01)
    slab("sd_ped", 4.48, 2.86, x1, 3.16, 0.02, 0.77, "sn_navy_dark", bevel=0.016)
    for dz in (0.17, 0.40, 0.62):
        slab("sd_drawer", 4.455, 2.90, 4.48, 3.12, dz - 0.085, dz + 0.085, "wood_light", bevel=0.012)
        sphere("sd_knob", 4.437, 3.01, dz, 0.021, "brass", rough=0.35)
    # cyan under-desk light strip on the front lip
    box("sd_led", x0 - 0.024, (y0 + y1) * 0.5, 0.762, 0.012, 1.34, 0.010, "sn_cyan", bevel=0.0,
        emit=(1.1 if night else 0.35))
    # ---- PC tower on the floor under the near end, glowing side panel facing the room
    px, py = 4.59, 1.94
    box("pc_body", px, py, 0.30, 0.29, 0.32, 0.54, "sn_navy_deep", bevel=0.018, rough=0.5)
    box("pc_glass", px - 0.149, py, 0.32, 0.010, 0.25, 0.42, "#101c26", bevel=0.004, rough=0.25,
        emit=(0.35 if night else 0.15))
    for fz in (0.42, 0.21):
        cyl_x("pc_fan", px - 0.157, py, fz, 0.064, 0.008, "sn_cyan", verts=22, rough=0.4,
              emit=(1.9 if night else 0.65))
        cyl_x("pc_fan_hub", px - 0.163, py, fz, 0.022, 0.006, "sn_navy_deep", verts=14, rough=0.5)
    slab("pc_strip_led", px - 0.156, py + 0.10, px - 0.151, py + 0.13, 0.08, 0.54, "sn_sky",
         bevel=0.0, emit=(1.4 if night else 0.4))
    slab("pc_front_in", px - 0.11, py - 0.165, px + 0.11, py - 0.158, 0.06, 0.52, "slate_dark", bevel=0.004)
    sphere("pc_power", px - 0.06, py - 0.170, 0.46, 0.016, "amber", rough=0.35, emit=(1.8 if night else 0.5))
    slab("pc_usb", px - 0.02, py - 0.171, px + 0.07, py - 0.164, 0.44, 0.46, "slate_light", bevel=0.0)
    for fx in (px - 0.105, px + 0.105):
        for fy in (py - 0.12, py + 0.12):
            cyl("pc_foot", fx, fy, 0.0, 0.022, 0.03, "leg", verts=12)

    # ---- three monitors: two code screens + one camera-feed screen (camera #3 black)
    s_emit = 0.9 if night else 0.55
    c_emit = 2.3 if night else 1.05

    def monitor(tag, yc, w, h, zc):
        box("mon_" + tag + "_bezel", 4.723, yc, zc, 0.034, w, h, "slate_dark", bevel=0.008)
        slab("mon_" + tag + "_scr", 4.698, yc - w * 0.5 + 0.018, 4.705, yc + w * 0.5 - 0.018,
             zc - h * 0.5 + 0.022, zc + h * 0.5 - 0.026, "sn_screen", bevel=0.0, rough=0.22, emit=s_emit)
        slab("mon_" + tag + "_base", 4.62, yc - 0.08, 4.76, yc + 0.08, top, top + 0.014, "slate_dark", bevel=0.006)
        box("mon_" + tag + "_neck", 4.745, yc, 0.895, 0.028, 0.055, 0.15, "slate_dark", bevel=0.008)

    monitor("left", 2.02, 0.36, 0.27, 1.06)
    monitor("mid", 2.44, 0.46, 0.32, 1.06)
    monitor("right", 2.86, 0.34, 0.27, 1.06)

    def scr(name, y0_, y1_, z0_, z1_, col, emit=None, x0_=4.690, x1_=4.6975):
        slab(name, x0_, y0_, x1_, y1_, z0_, z1_, col, bevel=0.0, rough=0.3,
             emit=(c_emit if emit is None else emit))

    # left monitor: code editor
    scr("ml_title", 1.862, 2.178, 1.138, 1.162, "sn_navy_dark", c_emit * 0.45)
    for k, (ya, yb, col) in enumerate(((1.870, 1.905, "sn_sky"), (1.912, 1.952, "amber"), (1.960, 2.000, "sn_teal_light"))):
        scr("ml_tab", ya, yb, 1.145, 1.155, col)
    for (ya, yb, zc, col) in ((1.878, 1.988, 1.112, "sn_sky"), (1.900, 2.052, 1.086, "sn_ice"),
                              (1.878, 1.946, 1.060, "amber"), (1.910, 2.030, 1.034, "sn_teal_light"),
                              (1.898, 1.978, 1.008, "cream"), (1.878, 2.068, 0.982, "sn_sky")):
        scr("ml_line", ya, yb, zc - 0.008, zc + 0.008, col)
    scr("ml_status", 1.862, 2.178, 0.952, 0.966, "sn_navy_deep", c_emit * 0.3)
    scr("ml_dot", 2.150, 2.170, 0.955, 0.963, "sn_cyan", c_emit)

    # centre monitor: split code + terminal panes
    scr("mc_title", 2.232, 2.648, 1.160, 1.188, "sn_navy_dark", c_emit * 0.45)
    scr("mc_tab_a", 2.240, 2.330, 1.168, 1.180, "sn_teal_light")
    scr("mc_tab_b", 2.340, 2.428, 1.168, 1.180, "sn_sky")
    for (ya, yb, zc, col) in ((2.242, 2.336, 1.130, "sn_sky"), (2.262, 2.386, 1.102, "sn_ice"),
                              (2.262, 2.332, 1.074, "amber"), (2.242, 2.362, 1.046, "sn_teal_light"),
                              (2.262, 2.398, 1.018, "cream"), (2.262, 2.340, 0.990, "sn_sky"),
                              (2.242, 2.318, 0.962, "sn_ice")):
        scr("mc_code", ya, yb, zc - 0.008, zc + 0.008, col)
    scr("mc_div", 2.412, 2.420, 0.955, 1.150, "sn_navy", c_emit * 0.5)
    for (ya, yb, zc, col) in ((2.436, 2.576, 1.130, "sn_teal_light"), (2.436, 2.520, 1.102, "sn_sky"),
                              (2.436, 2.560, 1.074, "sn_ice"), (2.452, 2.556, 1.046, "cream"),
                              (2.436, 2.512, 1.018, "sn_sky"), (2.452, 2.596, 0.990, "sn_teal_light"),
                              (2.436, 2.500, 0.962, "amber")):
        scr("mc_term", ya, yb, zc - 0.008, zc + 0.008, col)
    scr("mc_cursor", 2.510, 2.536, 0.955, 0.971, "amber", c_emit * 1.25)
    scr("mc_status", 2.232, 2.648, 0.927, 0.943, "sn_navy_deep", c_emit * 0.3)
    scr("mc_dot_a", 2.240, 2.256, 0.931, 0.939, "sn_cyan", c_emit)
    scr("mc_dot_b", 2.596, 2.612, 0.931, 0.939, "amber", c_emit)

    # right monitor: 3x2 CCTV grid, one tile black (disabled camera #3)
    scr("mr_title", 2.718, 2.994, 1.137, 1.161, "sn_navy_dark", c_emit * 0.45)
    scr("mr_rec", 2.724, 2.740, 1.144, 1.156, "red", c_emit)
    scr("mr_hdrline", 2.752, 2.850, 1.146, 1.154, "sn_sky", c_emit * 0.7)
    col_ys = (2.726, 2.818, 2.910)
    row_zs = (1.051, 0.965)
    ce = 1.5 if night else 0.75
    for ri, rz in enumerate(row_zs):
        for ci, cyy in enumerate(col_ys):
            disabled = (ri == 0 and ci == 2)
            scr("mr_tile", cyy, cyy + 0.084, rz, rz + 0.080, "#05090c" if disabled else "#1b3a4c",
                0.03 if disabled else (0.8 if night else 0.45))
            if disabled:
                scr("mr_off_dot", cyy + 0.060, cyy + 0.072, rz + 0.056, rz + 0.068, "red", c_emit * 1.1, 4.6845, 4.6905)
                scr("mr_off_bar", cyy + 0.014, cyy + 0.050, rz + 0.020, rz + 0.030, "slate_dark", 0.15, 4.6845, 4.6905)
            else:
                scr("mr_feed", cyy + 0.014, cyy + 0.070, rz + 0.018, rz + 0.064, "#4f8fa6", ce, 4.6855, 4.691)
                scr("mr_fig", cyy + 0.030, cyy + 0.054, rz + 0.018, rz + 0.036, "sn_navy_deep", 0.15, 4.6825, 4.6865)
    # sticky note stuck over the lower-left of the CCTV screen ("Feed routed to app.")
    box("mr_sticky", 4.689, 2.762, 0.988, 0.006, 0.075, 0.075, "amber", bevel=0.002,
        rot=(0.14, 0.0, 0.0), emit=(0.3 if night else 0.12))
    for zz in (0.972, 0.988, 1.004):
        slab("mr_sticky_line", 4.6845, 2.732, 4.6868, 4.789 if zz == 0.988 else 2.782,
             zz - 0.004, zz + 0.004, "slate_dark", bevel=0.0, rough=0.6)
    # webcam on top of the centre monitor
    box("mon_webcam", 4.715, 2.44, 1.235, 0.028, 0.085, 0.024, "slate_dark", bevel=0.006)
    cyl_x("mon_lens", 4.699, 2.44, 1.235, 0.011, 0.010, "leg", verts=14)
    sphere("mon_webcam_led", 4.700, 2.462, 1.243, 0.005, "sn_cyan", rough=0.3, emit=1.5)

    # ---- keyboard on the desk mat (cyan underglow) + mouse on a navy pad
    slab("sd_mat", 4.14, 2.24, 4.52, 2.98, top, top + 0.004, "slate_dark", bevel=0.004, rough=0.85)
    slab("kb_body", 4.22, 2.28, 4.44, 2.66, top + 0.004, top + 0.020, "slate_dark", bevel=0.008)
    slab("kb_keys", 4.245, 2.305, 4.415, 2.635, top + 0.020, top + 0.028, "#2c3945", bevel=0.002)
    for r in range(4):
        for c in range(10):
            box("kb_key", 4.262 + r * 0.036, 2.33 + c * 0.030, top + 0.033, 0.024, 0.022, 0.008,
                "slate_light" if (r + c) % 3 else "slate", bevel=0.003, rough=0.55)
    slab("kb_space", 4.385, 2.36, 4.405, 2.58, top + 0.029, top + 0.036, "slate_light", bevel=0.004, rough=0.55)
    box("kb_glow", 4.218, 2.47, top + 0.010, 0.008, 0.36, 0.008, "sn_cyan", bevel=0.0,
        emit=(1.5 if night else 0.5))
    slab("mouse_pad", 4.15, 2.72, 4.42, 2.95, top, top + 0.004, "sn_navy_dark", bevel=0.004, rough=0.9)
    box("mouse_body", 4.27, 2.83, top + 0.020, 0.065, 0.10, 0.032, "slate_dark", bevel=0.012, rot_z=0.08)
    box("mouse_led", 4.27, 2.83, top + 0.037, 0.008, 0.028, 0.004, "sn_cyan", bevel=0.0,
        rot_z=0.08, emit=(1.4 if night else 0.5))

    # ---- open wiring notebook + pen, mug, energy drink cans, warm desk lamp
    slab("nb_cover", 4.12, 1.80, 4.38, 2.08, top, top + 0.008, "sn_navy_dark", bevel=0.006, rough=0.8)
    slab("nb_page_l", 4.128, 1.81, 4.246, 2.07, top + 0.008, top + 0.018, "paper", bevel=0.002, rough=0.9)
    slab("nb_page_r", 4.254, 1.81, 4.372, 2.07, top + 0.008, top + 0.018, "white", bevel=0.002, rough=0.9)
    for k, (ly, ll, col) in enumerate(((1.985, 0.085, "sn_teal"), (1.940, 0.070, "sn_teal"),
                                       (1.895, 0.090, "red_dark"), (1.850, 0.075, "sn_teal"))):
        slab("nb_line", 4.268, ly, 4.268 + ll, ly + 0.012, top + 0.018, top + 0.022, col, bevel=0.0, rough=0.6)
    slab("nb_line_v", 4.305, 1.850, 4.317, 1.997, top + 0.022, top + 0.024, "red_dark", bevel=0.0, rough=0.6)
    for ly in (2.00, 1.95, 1.90, 1.85):
        slab("nb_text", 4.142, ly, 4.232, ly + 0.012, top + 0.018, top + 0.022, "sn_navy_dark", bevel=0.0, rough=0.7)
    box("nb_pen", 4.20, 2.125, top + 0.009, 0.13, 0.013, 0.012, "amber", bevel=0.004, rot_z=0.12)
    # mug
    cyl("sd_mug", 4.52, 1.84, top, 0.048, 0.095, "sn_teal", verts=18, rough=0.5)
    cyl("sd_coffee", 4.52, 1.84, 0.0, 0.040, 0.004, "#3a2a1e", verts=18, zc=top + 0.093, rough=0.4)
    box("sd_mug_handle", 4.52, 1.786, top + 0.050, 0.018, 0.024, 0.052, "sn_teal", bevel=0.008, rough=0.5)
    # energy drink cans
    for cx_, cy_, col_ in ((4.52, 2.13, "sn_sky"), (4.48, 2.99, "sn_ice")):
        cyl("sd_can", cx_, cy_, top, 0.031, 0.12, col_, verts=18, rough=0.35, metallic=0.25)
        cyl("sd_can_top", cx_, cy_, top + 0.12, 0.027, 0.008, "slate_light", verts=18, rough=0.35, metallic=0.4)
        cyl("sd_can_band", cx_, cy_, top + 0.042, 0.032, 0.026, "sn_navy_dark", verts=18, rough=0.4)
    # warm desk lamp
    lx, ly = 4.58, 3.13
    cyl("sd_lamp_base", lx, ly, top, 0.072, 0.028, "brass", verts=20, rough=0.4, metallic=0.6)
    cyl("sd_lamp_stem", lx, ly, top + 0.028, 0.016, 0.32, "brass", verts=12, rough=0.4, metallic=0.6)
    cyl("sd_lamp_shade", 4.43, ly, 0.0, 0.125, 0.18, "amber", verts=24, r2=0.066,
        rot=(0.0, math.radians(-42.0), 0.0), zc=1.20, rough=0.7, emit=(1.7 if night else 0.25))
    sphere("sd_lamp_bulb", 4.445, ly, 1.16, 0.045, "#ffe3ad", emit=(4.6 if night else 1.15), rough=0.3)


def sam_chair():
    """Swivel office chair facing the desk (+x) with Sam's hoodie draped over the back."""
    cx, cy = 3.62, 2.88
    cyl("sch_hub", cx, cy, 0.085, 0.038, 0.05, "slate_dark", verts=14, rough=0.5, metallic=0.2)
    for k in range(5):
        ang = k * (2.0 * math.pi / 5.0) + 0.35
        dx, dy = math.cos(ang), math.sin(ang)
        box("sch_arm", cx + dx * 0.125, cy + dy * 0.125, 0.075, 0.25, 0.042, 0.028, "slate_dark",
            bevel=0.01, rot_z=ang, rough=0.55)
        sphere("sch_caster", cx + dx * 0.255, cy + dy * 0.255, 0.036, 0.034, "leg",
               scale=(1.0, 1.0, 0.85), rough=0.6)
    cyl("sch_lift", cx, cy, 0.10, 0.030, 0.34, "slate", verts=16, rough=0.4, metallic=0.4)
    cyl("sch_lift_collar", cx, cy, 0.42, 0.045, 0.05, "slate_dark", verts=16, rough=0.45)
    box("sch_seat", cx, cy, 0.50, 0.47, 0.47, 0.07, "slate_dark", bevel=0.028)
    box("sch_pad", cx, cy, 0.555, 0.43, 0.43, 0.055, "teal", bevel=0.025, rough=0.9)
    box("sch_spine", cx - 0.245, cy, 0.60, 0.055, 0.08, 0.26, "slate_dark", bevel=0.014, rot=(0.0, 0.16, 0.0))
    box("sch_back", cx - 0.245, cy, 0.865, 0.075, 0.46, 0.56, "slate_dark", bevel=0.03)
    box("sch_back_pad", cx - 0.205, cy, 0.865, 0.045, 0.40, 0.44, "teal", bevel=0.025, rough=0.9)
    for s in (-1.0, 1.0):
        box("sch_armpost", cx - 0.04, cy + s * 0.255, 0.615, 0.045, 0.035, 0.21, "slate_dark", bevel=0.01)
        box("sch_armpad", cx - 0.01, cy + s * 0.255, 0.735, 0.27, 0.06, 0.032, "slate_dark", bevel=0.012)
    # ---- hoodie draped over the backrest (slate-blue; hood cowl, hanging sleeves, pocket)
    hx = cx - 0.235
    box("hood_torso_front", hx + 0.085, cy, 0.88, 0.035, 0.40, 0.44, "shoodie", bevel=0.03, rough=0.92)
    box("hood_torso_back", hx - 0.065, cy, 0.885, 0.035, 0.40, 0.40, "shoodie_dark", bevel=0.03, rough=0.92)
    box("hood_shoulder", hx, cy, 1.165, 0.22, 0.44, 0.065, "shoodie", bevel=0.03, rough=0.92)
    sphere("hood_cowl", hx + 0.02, cy, 1.195, 0.098, "shoodie", scale=(0.95, 1.12, 0.46), rough=0.92)
    sphere("hood_inner", hx + 0.035, cy, 1.212, 0.052, "shoodie_dark", scale=(0.8, 1.1, 0.34), rough=0.92)
    for s in (-1.0, 1.0):
        box("hood_sleeve", hx + 0.09, cy + s * 0.25, 0.83, 0.085, 0.085, 0.46, "shoodie",
            bevel=0.03, rot=(s * -0.07, 0.0, 0.0), rough=0.92)
        box("hood_cuff", hx + 0.09, cy + s * 0.265, 0.605, 0.09, 0.09, 0.035, "shoodie_dark",
            bevel=0.014, rough=0.92)
    box("hood_pocket", hx + 0.068, cy, 0.745, 0.02, 0.21, 0.10, "shoodie_dark", bevel=0.015, rough=0.92)
    for s in (-1.0, 1.0):
        box("hood_string", hx + 0.104, cy + s * 0.038, 1.06, 0.008, 0.012, 0.13, "sn_ice", bevel=0.004)


def sam_mini_fridge(night: bool):
    """Compact white mini-fridge in the far-right corner (faces -x) with noodle cups,
    an energy drink and a small kettle on top; magnets + a sticky note on the door."""
    for fx, fy in ((4.33, 3.40), (4.74, 3.40), (4.33, 3.80), (4.74, 3.80)):
        cyl("fr_foot", fx, fy, 0.0, 0.03, 0.035, "leg", verts=12)
    slab("fr_body", 4.31, 3.36, 4.78, 3.84, 0.035, 0.80, "white", bevel=0.03, rough=0.5)
    slab("fr_gasket", 4.285, 3.38, 4.315, 3.82, 0.06, 0.775, "slate_dark", bevel=0.008)
    slab("fr_door", 4.26, 3.375, 4.29, 3.825, 0.055, 0.78, "white", bevel=0.018, rough=0.45)
    cyl("fr_handle", 4.235, 3.43, 0.27, 0.017, 0.32, "brass", verts=14, rough=0.35, metallic=0.6)
    for hz in (0.31, 0.55):
        box("fr_handle_post", 4.247, 3.43, hz, 0.035, 0.022, 0.022, "brass", bevel=0.006,
            metallic=0.6, rough=0.35)
    for hy in (3.42, 3.78):
        box("fr_hinge", 4.255, hy, 0.40, 0.03, 0.025, 0.10, "slate_light", bevel=0.006, metallic=0.4)
    # magnets + sticky note on the door face (x = 4.26)
    slab("fr_sticker", 4.252, 3.55, 4.260, 3.72, 0.60, 0.70, "sn_navy", bevel=0.0, rough=0.7)
    slab("fr_sticker2", 4.250, 3.58, 4.258, 3.69, 0.635, 0.665, "sn_sky", bevel=0.0, rough=0.7)
    slab("fr_note", 4.252, 3.75, 4.259, 3.81, 0.56, 0.64, "amber", bevel=0.0, rough=0.9)
    sphere("fr_mag_a", 4.250, 3.72, 0.72, 0.017, "sn_cyan", scale=(0.4, 1.0, 1.0), rough=0.5)
    sphere("fr_mag_b", 4.250, 3.58, 0.53, 0.017, "amber", scale=(0.4, 1.0, 1.0), rough=0.5)
    # ---- on top (z = 0.80): instant noodle cup stack, loose cup, kettle, energy drink can
    for k, (nx, ny) in enumerate(((4.41, 3.55), (4.42, 3.57))):
        cyl("fr_noodle", nx, ny, 0.80 + 0.098 * k, 0.052, 0.098, "cream" if k == 0 else "paper",
            verts=18, r2=0.062, rough=0.7)
        cyl("fr_noodle_lid", nx, ny, 0.80 + 0.098 * k + 0.092, 0.063, 0.012,
            "amber" if k == 0 else "sn_navy", verts=18, rough=0.6)
        cyl("fr_noodle_band", nx, ny, 0.80 + 0.098 * k + 0.03, 0.060, 0.028,
            "red_dark" if k == 0 else "sn_sky", verts=18, rough=0.6)
    cyl("fr_noodle2", 4.60, 3.47, 0.80, 0.052, 0.098, "paper", verts=18, r2=0.062, rough=0.7)
    cyl("fr_noodle2_lid", 4.60, 3.47, 0.892, 0.063, 0.012, "amber", verts=18, rough=0.6)
    cyl("fr_kettle", 4.64, 3.69, 0.80, 0.072, 0.17, "sn_navy", verts=20, r2=0.062, rough=0.45)
    cyl("fr_kettle_lid", 4.64, 3.69, 0.968, 0.048, 0.022, "slate_dark", verts=16, rough=0.45)
    box("fr_kettle_spout", 4.575, 3.69, 0.90, 0.055, 0.04, 0.03, "sn_navy", bevel=0.01, rough=0.45)
    box("fr_kettle_handle", 4.71, 3.69, 0.90, 0.03, 0.03, 0.13, "slate_dark", bevel=0.012, rough=0.5)
    cyl("fr_can", 4.37, 3.74, 0.80, 0.030, 0.122, "sn_sky", verts=18, rough=0.35, metallic=0.25)
    cyl("fr_can_top", 4.37, 3.74, 0.922, 0.026, 0.008, "slate_light", verts=18, rough=0.35, metallic=0.4)
    cyl("fr_can_band", 4.37, 3.74, 0.845, 0.031, 0.026, "sn_navy_dark", verts=18, rough=0.4)


def sam_plant():
    """Snake plant in a glazed navy pot (left-back corner beside the bed head)."""
    px, py = 0.27, 3.66
    cyl("splant_pot", px, py, 0.02, 0.105, 0.28, "sn_navy", verts=20, r2=0.145, rough=0.35)
    cyl("splant_band", px, py, 0.15, 0.142, 0.035, "sn_ice", verts=20, rough=0.45)
    cyl("splant_rim", px, py, 0.30, 0.155, 0.032, "sn_navy_dark", verts=20, rough=0.35)
    cyl("splant_soil", px, py, 0.0, 0.132, 0.018, "#3c2f26", verts=20, zc=0.327, rough=0.95)
    blades = [
        (-0.11, -0.03, 0.032, 0.52, "leaf", 0.14, 0.08),
        (0.01, -0.07, 0.034, 0.72, "green", -0.04, -0.12),
        (0.10, 0.01, 0.034, 0.60, "leaf", -0.12, 0.06),
        (-0.04, 0.08, 0.033, 0.64, "leaf", 0.06, 0.15),
        (-0.11, 0.05, 0.028, 0.44, "green", 0.18, 0.10),
        (0.07, 0.09, 0.030, 0.50, "green", -0.16, -0.12),
        (0.00, 0.00, 0.040, 0.84, "leaf", 0.0, 0.0),
        (0.04, -0.03, 0.027, 0.58, "sn_teal_light", 0.02, -0.05),
    ]
    for dx, dy, w, h, col, tx, ty in blades:
        sphere("splant_blade", px + dx, py + dy, 0.32 + h * 0.5, 1.0, col,
               scale=(w, w * 0.55, h * 0.5), rot=(tx, ty, 0.0), rough=0.85)


def sam_backpack():
    """Navy/teal backpack resting on the rug by the foot of the bed."""
    cx, cy, yaw = 1.80, 1.44, 0.25
    z0 = 0.04

    def L(dx, dy):
        return local(cx, cy, yaw, dx, dy)

    box("bp_body", cx, cy, z0 + 0.16, 0.30, 0.20, 0.34, "teal_dark", bevel=0.055, rot_z=yaw, rough=0.88)
    box("bp_lid", cx, cy, z0 + 0.31, 0.29, 0.19, 0.075, "sn_navy", bevel=0.035, rot_z=yaw, rough=0.88)
    px, py = L(0.0, -0.105)
    box("bp_pocket", px, py, z0 + 0.115, 0.21, 0.06, 0.16, "sn_navy_dark", bevel=0.025, rot_z=yaw, rough=0.88)
    pz = L(0.0, -0.14)
    box("bp_zip", pz[0], pz[1], z0 + 0.175, 0.17, 0.012, 0.014, "amber", bevel=0.004, rot_z=yaw)
    box("bp_loop", cx, cy, z0 + 0.365, 0.10, 0.035, 0.035, "sn_navy_dark", bevel=0.012, rot_z=yaw)
    for side in (-0.115, 0.115):
        px, py = L(side, 0.11)
        box("bp_strap", px, py, z0 + 0.17, 0.045, 0.025, 0.28, "leg", bevel=0.01, rot_z=yaw)


def build_bedroom_3(night: bool):
    build_sam_shell(night)
    sam_rug()
    sam_bed()
    sam_nightstand(night)
    sam_bookshelf(night)
    sam_desk(night)
    sam_chair()
    sam_mini_fridge(night)
    sam_plant()
    sam_backpack()


# --------------------------------------------------------------------------- Crestwood Hall Lobby (J06)
def build_lobby_shell(night: bool):
    W, D, H = ROOM_W, ROOM_D, WALL_H
    T = 0.16
    slab("plinth", -0.24, -0.24, W + 0.24, D + 0.24, -0.20, 0.0, "wood_deep", bevel=0.025, rough=0.72)
    slab("subfloor", 0.0, 0.0, W, D, 0.0, 0.011, "leg", rough=0.9)
    # oak planks running along x
    rng = random.Random(17)
    rows = 15
    rh = D / rows
    for i in range(rows):
        y0 = i * rh + 0.0025
        y1 = (i + 1) * rh - 0.0025
        cuts = [rng.uniform(1.15, 1.85), rng.uniform(2.85, 3.55)] if i % 2 == 0 else [rng.uniform(1.6, 3.1)]
        xs = [0.0] + cuts + [W]
        for j in range(len(xs) - 1):
            x0 = xs[j] + (0.0025 if j > 0 else 0.0)
            x1 = xs[j + 1] - (0.0025 if j < len(xs) - 2 else 0.0)
            col = ("lobby_floor", "lobby_floor2", "lobby_floor3")[rng.randrange(3)]
            slab("plank", x0, y0, x1, y1, 0.011, 0.02, col, bevel=0.004, rough=0.7)

    # checkerboard marble entry in front of the double doors (right wall)
    tx0, tx1, ty0, ty1 = 3.70, 4.58, 1.02, 2.98
    cols, trows = 4, 8
    for ci in range(cols):
        for ri in range(trows):
            x0 = tx0 + ci * (tx1 - tx0) / cols + 0.003
            x1 = tx0 + (ci + 1) * (tx1 - tx0) / cols - 0.003
            y0 = ty0 + ri * (ty1 - ty0) / trows + 0.003
            y1 = ty0 + (ri + 1) * (ty1 - ty0) / trows - 0.003
            col = "cream" if (ci + ri) % 2 == 0 else "slate"
            slab("lobby_tile", x0, y0, x1, y1, 0.02, 0.036, col, bevel=0.004, rough=0.42)

    dx0, dx1, dh = 0.62, 1.57, 2.02           # corridor door on left wall
    dy0, dy1, dh_r = 1.10, 2.90, 1.99         # double glass doors on right wall
    # walls
    slab("wall_l_0", -T, D, dx0, D + T, 0.0, H, "jwall", bevel=0.015)
    slab("wall_l_1", dx1, D, W, D + T, 0.0, H, "jwall", bevel=0.015)
    slab("wall_l_head", dx0, D, dx1, D + T, dh, H, "jwall")
    slab("wall_r_near", W, -T, W + T, dy0, 0.0, H, "jwall", bevel=0.015)
    slab("wall_r_far", W, dy1, W + T, D + T, 0.0, H, "jwall", bevel=0.015)
    slab("wall_r_head", W, dy0, W + T, dy1, dh_r, H, "jwall")
    slab("cap_l", -T - 0.02, D - 0.03, W + T + 0.02, D + T + 0.03, H, H + 0.05, "wood_dark", bevel=0.012)
    slab("cap_r", W - 0.03, -T - 0.02, W + T + 0.03, D - 0.03, H, H + 0.05, "wood_dark", bevel=0.012)

    # wainscot (dark wood) + rail + baseboard, split around both door openings
    for xa, xb, tag in ((0.0, dx0, "a"), (dx1, W, "b")):
        slab("wains_l_" + tag, xa, D - 0.016, xb, D, 0.13, 1.03, "lobby_wains", rough=0.8)
        gx = 0.24
        while gx < xb - 0.05:
            if gx > xa + 0.06:
                slab("bead_l", gx - 0.006, D - 0.022, gx + 0.006, D - 0.016, 0.13, 1.03, "lobby_wains_dark", rough=0.8)
            gx += 0.24
    slab("rail_l_a", 0.0, D - 0.05, dx0 - 0.075, D, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("rail_l_b", dx1 + 0.075, D - 0.05, W, D, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("base_l_a", 0.0, D - 0.05, dx0 - 0.075, D, 0.02, 0.13, "wood_deep", bevel=0.012)
    slab("base_l_b", dx1 + 0.075, D - 0.05, W, D, 0.02, 0.13, "wood_deep", bevel=0.012)
    for ya, yb, tag in ((0.0, dy0, "a"), (dy1, D - 0.016, "b")):
        slab("wains_r_" + tag, W - 0.016, ya, W, yb, 0.13, 1.03, "lobby_wains", rough=0.8)
        gy = 0.24
        while gy < D - 0.05:
            if gy > ya + 0.06 and gy < yb - 0.04:
                slab("bead_r", W - 0.022, gy - 0.006, W - 0.016, gy + 0.006, 0.13, 1.03, "lobby_wains_dark", rough=0.8)
            gy += 0.24
    slab("rail_r_a", W - 0.05, 0.0, W, dy0 - 0.08, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("rail_r_b", W - 0.05, dy1 + 0.08, W, D - 0.05, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("base_r_a", W - 0.05, 0.0, W, dy0 - 0.08, 0.02, 0.13, "wood_deep", bevel=0.012)
    slab("base_r_b", W - 0.05, dy1 + 0.08, W, D - 0.05, 0.02, 0.13, "wood_deep", bevel=0.012)

    # ---- corridor door (left wall, closed wood door with brass plate)
    slab("door_c_post_a", dx0 - 0.075, D - 0.04, dx0, D + T + 0.03, 0.0, dh + 0.075, "wood_deep", bevel=0.015)
    slab("door_c_post_b", dx1, D - 0.04, dx1 + 0.075, D + T + 0.03, 0.0, dh + 0.075, "wood_deep", bevel=0.015)
    slab("door_c_lintel", dx0, D - 0.04, dx1, D + T + 0.03, dh, dh + 0.075, "wood_deep", bevel=0.015)
    slab("door_c_thresh", dx0, D - 0.07, dx1, D + T + 0.02, 0.0, 0.03, "wood_dark", bevel=0.008)
    box("door_c_leaf", (dx0 + dx1) * 0.5, D - 0.005, 1.0, dx1 - dx0 - 0.02, 0.05, 1.94, "wood_dark", bevel=0.014)
    for zc, ph in ((1.42, 0.62), (0.62, 0.74)):
        slab("door_c_panel", dx0 + 0.14, D - 0.036, dx1 - 0.14, D - 0.026, zc - ph * 0.5, zc + ph * 0.5, "wood_light", bevel=0.012)
        slab("door_c_panel_in", dx0 + 0.19, D - 0.042, dx1 - 0.19, D - 0.034, zc - ph * 0.5 + 0.06, zc + ph * 0.5 - 0.06, "wood", bevel=0.01)
    sphere("door_c_knob", dx1 - 0.11, D - 0.065, 1.02, 0.032, "brass", rough=0.35)
    sphere("door_c_knob2", dx1 - 0.11, D - 0.05, 1.02, 0.022, "wood_deep")
    slab("door_c_plate", 1.00, D - 0.040, 1.34, D - 0.028, 1.31, 1.52, "brass", bevel=0.008, metallic=0.5, rough=0.4)
    text3d("sign_rooms", "ROOMS", 1.17, D - 0.048, 1.415, 0.085, "wood_deep", (math.pi / 2.0, 0.0, 0.0), extrude=0.007)

    # ---- front double glass doors (right wall)
    slab("fd_post_a", W - 0.04, dy0 - 0.08, W + T + 0.03, dy0, 0.0, dh_r + 0.08, "wood_deep", bevel=0.015)
    slab("fd_post_b", W - 0.04, dy1, W + T + 0.03, dy1 + 0.08, 0.0, dh_r + 0.08, "wood_deep", bevel=0.015)
    slab("fd_lintel", W - 0.04, dy0, W + T + 0.03, dy1, dh_r, dh_r + 0.08, "wood_deep", bevel=0.015)
    slab("fd_thresh", W - 0.07, dy0, W + T + 0.02, dy1, 0.0, 0.03, "wood_dark", bevel=0.008)
    glass_col = "#1d2e52" if night else "#bfd8e8"
    glass_emit = 0.45 if night else 0.72
    for li, (ya, yb) in enumerate(((dy0 + 0.007, 1.993), (2.007, dy1 - 0.007))):
        yc = (ya + yb) * 0.5
        slab("fd_leaf", W - 0.005, ya, W + 0.045, yb, 0.03, 1.98, "wood_deep", bevel=0.014)
        slab("fd_glass", W - 0.014, yc - 0.33, W - 0.004, yc + 0.33, 0.94, 1.86, glass_col, bevel=0.003, rough=0.2, emit=glass_emit)
        slab("fd_mull_h", W - 0.021, yc - 0.33, W - 0.012, yc + 0.33, 1.385, 1.415, "wood_deep", bevel=0.004)
        vx = 0.155 if li == 0 else -0.155
        slab("fd_mull_v", W - 0.021, yc + vx - 0.015, W - 0.012, yc + vx + 0.015, 0.94, 1.86, "wood_deep", bevel=0.004)
        slab("fd_panel", W - 0.014, yc - 0.30, W - 0.002, yc + 0.30, 0.20, 0.80, "wood_light", bevel=0.012)
        slab("fd_panel_in", W - 0.020, yc - 0.24, W - 0.012, yc + 0.24, 0.27, 0.73, "wood", bevel=0.01)
        slab("fd_kick", W - 0.018, yc - 0.38, W - 0.002, yc + 0.38, 0.06, 0.17, "brass", bevel=0.008, metallic=0.6, rough=0.35)
        hy = 1.93 if li == 0 else 2.07
        cyl("fd_handle", W - 0.075, hy, 0.82, 0.018, 0.50, "brass", verts=12, rough=0.3, metallic=0.7)
        for hz in (0.90, 1.24):
            box("fd_handle_post", W - 0.045, hy, hz, 0.06, 0.03, 0.03, "brass", bevel=0.006, metallic=0.6, rough=0.35)
        hinge_y = ya + 0.02 if li == 0 else yb - 0.02
        for hz in (0.35, 1.05, 1.72):
            box("fd_hinge", W - 0.012, hinge_y, hz, 0.045, 0.04, 0.14, "brass", bevel=0.008, metallic=0.5, rough=0.4)
    # EXIT light box on the header above the double doors
    slab("exit_board", W - 0.062, 1.66, W - 0.03, 2.34, 2.005, 2.112, "wood_dark", bevel=0.01)
    slab("exit_face", W - 0.069, 1.70, W - 0.055, 2.30, 2.015, 2.102, "lobby_green", bevel=0.004,
         emit=(1.1 if night else 0.5), rough=0.5)
    text3d("exit_text", "EXIT", W - 0.074, 2.0, 2.058, 0.078, "cream", (math.pi / 2.0, 0.0, -math.pi / 2.0),
           extrude=0.008, emit=(1.0 if night else 0.55))


def lobby_runner():
    x0, x1, y0, y1 = 0.24, 3.70, 1.40, 2.60
    slab("rn_base", x0, y0, x1, y1, 0.02, 0.034, "crimson", bevel=0.01, rough=0.95)
    m, w = 0.035, 0.03
    slab("rn_c_t", x0 + m, y0 + m, x1 - m, y0 + m + w, 0.034, 0.040, "cream", rough=0.93)
    slab("rn_c_b", x0 + m, y1 - m - w, x1 - m, y1 - m, 0.034, 0.040, "cream", rough=0.93)
    slab("rn_c_l", x0 + m, y0 + m + w, x0 + m + w, y1 - m - w, 0.034, 0.040, "cream", rough=0.93)
    slab("rn_c_r", x1 - m - w, y0 + m + w, x1 - m, y1 - m - w, 0.034, 0.040, "cream", rough=0.93)
    fx0, fx1, fy0, fy1 = x0 + 0.10, x1 - 0.10, y0 + 0.10, y1 - 0.10
    slab("rn_field", fx0, fy0, fx1, fy1, 0.032, 0.037, "red_field", rough=0.95)
    a, aw = 0.05, 0.022
    slab("rn_a_t", fx0 + a, fy0 + a, fx1 - a, fy0 + a + aw, 0.037, 0.0405, "amber", rough=0.92)
    slab("rn_a_b", fx0 + a, fy1 - a - aw, fx1 - a, fy1 - a, 0.037, 0.0405, "amber", rough=0.92)
    slab("rn_a_l", fx0 + a, fy0 + a + aw, fx0 + a + aw, fy1 - a - aw, 0.037, 0.0405, "amber", rough=0.92)
    slab("rn_a_r", fx1 - a - aw, fy0 + a + aw, fx1 - a, fy1 - a - aw, 0.037, 0.0405, "amber", rough=0.92)
    cy = (y0 + y1) * 0.5
    for k in range(8):
        cx = 0.55 + k * 0.42
        box("rn_dia", cx, cy, 0.0415, 0.20, 0.20, 0.006, "amber", rot_z=math.pi / 4.0, rough=0.92)
        box("rn_dia2", cx, cy, 0.044, 0.11, 0.11, 0.005, "cream", rot_z=math.pi / 4.0, rough=0.92)
        box("rn_dia3", cx, cy, 0.046, 0.055, 0.055, 0.004, "crimson", rot_z=math.pi / 4.0, rough=0.92)
        if k < 7:
            box("rn_dot", cx + 0.21, cy, 0.041, 0.07, 0.07, 0.004, "cream", rot_z=math.pi / 4.0, rough=0.92)


def lobby_desk(night: bool):
    """Reception counter against the left wall + pigeonhole key rack + desk items."""
    D = ROOM_D
    slab("rd_plinth", 2.06, 3.38, 3.64, 3.97, 0.02, 0.12, "wood_deep", bevel=0.014)
    slab("rd_front", 2.10, 3.44, 3.60, 3.95, 0.12, 0.98, "wood_dark", bevel=0.022)
    for xa, xb in ((2.17, 2.66), (2.75, 3.03), (3.12, 3.53)):
        slab("rd_panel", xa, 3.424, xb, 3.446, 0.20, 0.84, "wood_light", bevel=0.016)
        slab("rd_panel_in", xa + 0.055, 3.412, xb - 0.055, 3.43, 0.26, 0.78, "wood", bevel=0.012)
    slab("rd_top", 2.04, 3.36, 3.66, 4.0, 0.96, 1.03, "wood", bevel=0.024)
    slab("rd_top_trim", 2.03, 3.345, 3.67, 3.40, 0.94, 0.99, "wood_light", bevel=0.012)
    cyl_x("rd_rail", 2.85, 3.37, 0.17, 0.02, 1.48, "brass", verts=12, rough=0.3, metallic=0.7)
    for xx in (2.15, 3.55):
        box("rd_rail_post", xx, 3.40, 0.17, 0.03, 0.08, 0.03, "brass", bevel=0.006, metallic=0.6, rough=0.4)
    text3d("rd_text", "RECEPTION", 2.85, 3.402, 0.54, 0.125, "brass", (math.pi / 2.0, 0.0, 0.0), extrude=0.008)

    # pigeonhole key rack on the wall above the desk
    x0, x1, z0, z1 = 2.14, 3.56, 1.22, 1.98
    slab("cub_frame", x0 - 0.04, D - 0.035, x1 + 0.04, D, z0 - 0.04, z1 + 0.04, "wood_deep", bevel=0.02)
    slab("cub_back", x0, D - 0.045, x1, D - 0.03, z0, z1, "wood_dark", bevel=0.004)
    rrows, ccols = 4, 8
    for r in range(rrows + 1):
        zz = z0 + r * (z1 - z0) / rrows
        slab("cub_shelf", x0, D - 0.16, x1, D - 0.02, zz - 0.016, zz + 0.016, "wood_deep", bevel=0.008)
    for c in range(ccols + 1):
        xx = x0 + c * (x1 - x0) / ccols
        slab("cub_div", xx - 0.013, D - 0.16, xx + 0.013, D - 0.02, z0, z1, "wood_deep", bevel=0.008)
    rng = random.Random(51)
    for r in range(rrows):
        for c in range(ccols):
            cx = x0 + (c + 0.5) * (x1 - x0) / ccols
            rz0 = z0 + r * (z1 - z0) / rrows
            if rng.random() < 0.42:
                col = rng.choice(["brass", "amber", "cream", "pale_blue"])
                box("cub_item", cx, D - 0.085, rz0 + 0.075, 0.075, 0.02, 0.095, col, bevel=0.006,
                    rot_z=rng.uniform(-0.15, 0.15))
                sphere("cub_hook", cx, D - 0.10, rz0 + 0.115, 0.011, "brass")
            if rng.random() < 0.5:
                sphere("cub_key", cx, D - 0.105, rz0 + 0.13, 0.021, "brass", rough=0.3)
                box("cub_keybit", cx, D - 0.105, rz0 + 0.085, 0.024, 0.012, 0.058, "brass", bevel=0.004)
    text3d("sign_hall", "CRESTWOOD HALL", 2.85, D - 0.048, 2.048, 0.082, "brass", (math.pi / 2.0, 0.0, 0.0), extrude=0.006)

    # desk items (top z = 1.03)
    cyl("rd_bell_base", 2.40, 3.68, 1.03, 0.07, 0.02, "wood_deep", verts=20, rough=0.5)
    sphere("rd_bell", 2.40, 3.68, 1.085, 0.055, "brass", scale=(1.0, 1.0, 0.8), rough=0.3)
    cyl("rd_bell_btn", 2.40, 3.68, 1.115, 0.014, 0.025, "brass", verts=10, rough=0.3)
    # open ledger
    slab("rd_ledger_cover", 2.72, 3.55, 3.12, 3.83, 1.03, 1.052, "crimson", bevel=0.008)
    box("rd_ledger_l", 2.825, 3.69, 1.059, 0.18, 0.23, 0.014, "cream", bevel=0.003, rot_z=0.04)
    box("rd_ledger_r", 3.015, 3.69, 1.059, 0.18, 0.23, 0.014, "cream", bevel=0.003, rot_z=-0.04)
    for k, zz in enumerate((3.77, 3.73, 3.69, 3.65)):
        slab("rd_ledger_line", 2.76, zz, 2.89, zz + 0.008, 1.066, 1.068, "slate", bevel=0.0)
        slab("rd_ledger_line2", 2.95, zz, 3.08, zz + 0.008, 1.066, 1.068, "slate", bevel=0.0)
    box("rd_pen", 2.97, 3.60, 1.078, 0.145, 0.016, 0.012, "wood_deep", bevel=0.004, rot_z=0.5)
    # envelope stack + wax seal
    box("rd_env_a", 3.40, 3.69, 1.052, 0.22, 0.15, 0.042, "cream", bevel=0.008, rot_z=0.14)
    box("rd_env_b", 3.415, 3.675, 1.081, 0.20, 0.14, 0.02, "white", bevel=0.006, rot_z=-0.08)
    sphere("rd_seal", 3.44, 3.66, 1.096, 0.02, "crimson", rough=0.5)
    # little banker lamp
    lam_emit = 1.3 if night else 0.2
    cyl("rd_lamp_base", 3.46, 3.86, 1.03, 0.065, 0.025, "brass", verts=18, rough=0.35, metallic=0.6)
    cyl("rd_lamp_stem", 3.46, 3.86, 1.055, 0.013, 0.25, "brass", verts=10, rough=0.35, metallic=0.6)
    cyl("rd_lamp_shade", 3.43, 3.82, 1.29, 0.125, 0.12, "amber", verts=22, r2=0.07,
        rot=(math.radians(38.0), 0.0, 0.0), zc=1.36, rough=0.7, emit=lam_emit)
    sphere("rd_lamp_bulb", 3.425, 3.79, 1.34, 0.036, "#ffe3ad", emit=(3.0 if night else 0.9), rough=0.3)


def lobby_clock():
    yc = 3.56
    slab("gk_base", 4.40, 3.34, 4.80, 3.78, 0.03, 0.42, "wood_deep", bevel=0.022)
    slab("gk_waist", 4.44, 3.40, 4.80, 3.72, 0.42, 1.28, "wood_dark", bevel=0.02)
    slab("gk_hood", 4.38, 3.32, 4.80, 3.80, 1.28, 1.86, "wood_dark", bevel=0.022)
    slab("gk_cornice", 4.35, 3.29, 4.80, 3.83, 1.86, 1.93, "wood", bevel=0.02)
    slab("gk_top", 4.42, 3.36, 4.78, 3.76, 1.93, 1.99, "wood_deep", bevel=0.02)
    cyl_x("gk_rim", 4.372, yc, 1.57, 0.185, 0.024, "brass", verts=28, rough=0.35, metallic=0.6)
    cyl_x("gk_dial", 4.362, yc, 1.57, 0.155, 0.02, "cream", verts=28, rough=0.6)
    for k in range(12):
        ang = k * math.pi / 6.0
        sphere("gk_tick", 4.352, yc + math.sin(ang) * 0.125, 1.57 + math.cos(ang) * 0.125, 0.011, "wood_deep")
    box("gk_hand_h", 4.348, yc + 0.035, 1.585, 0.012, 0.02, 0.095, "wood_deep", bevel=0.003, rot=(0.65, 0.0, 0.0))
    box("gk_hand_m", 4.346, yc - 0.055, 1.60, 0.012, 0.018, 0.15, "wood_deep", bevel=0.003, rot=(-0.72, 0.0, 0.0))
    sphere("gk_pin", 4.344, yc, 1.57, 0.018, "brass")
    slab("gk_pend_glass", 4.425, 3.49, 4.445, 3.67, 0.58, 1.10, "slate_dark", bevel=0.006, rough=0.3, metallic=0.2)
    slab("gk_pend_rod", 4.416, 3.575, 4.426, 3.585, 0.62, 0.98, "brass", bevel=0.004, metallic=0.6, rough=0.4)
    cyl_x("gk_pend_bob", 4.412, 3.58, 0.70, 0.06, 0.016, "brass", verts=22, rough=0.3, metallic=0.7)


def lobby_bench():
    slab("bn_seat_frame", 4.38, 0.10, 4.74, 1.02, 0.38, 0.45, "wood_dark", bevel=0.02)
    for yy in (0.16, 0.96):
        for xx in (4.42, 4.70):
            box("bn_leg", xx, yy, 0.19, 0.055, 0.055, 0.34, "wood_deep", bevel=0.012)
    for ya, yb in ((0.14, 0.54), (0.58, 0.98)):
        box("bn_cushion", 4.55, (ya + yb) * 0.5, 0.50, 0.30, 0.38, 0.10, "crimson", bevel=0.04, rough=0.92)
        sphere("bn_button", 4.55, (ya + yb) * 0.5, 0.555, 0.016, "crimson_light", rough=0.6)
    slab("bn_back", 4.70, 0.10, 4.78, 1.02, 0.45, 0.98, "wood_dark", bevel=0.02)
    for ya, yb in ((0.15, 0.53), (0.59, 0.97)):
        slab("bn_backpad", 4.665, ya, 4.70, yb, 0.56, 0.93, "crimson", bevel=0.03, rough=0.92)
    for yy in (0.11, 1.01):
        slab("bn_arm", 4.38, yy - 0.035, 4.74, yy + 0.035, 0.55, 0.62, "wood_dark", bevel=0.018)


def lobby_plant():
    px, py = 0.59, 0.59
    cyl("lp_pot", px, py, 0.02, 0.15, 0.34, "terracotta", verts=20, r2=0.20, rough=0.8)
    cyl("lp_rim", px, py, 0.36, 0.21, 0.045, "terracotta", verts=20, rough=0.8)
    cyl("lp_soil", px, py, 0.0, 0.18, 0.02, "#3c2f26", verts=20, zc=0.40, rough=0.95)
    cyl("lp_stem", px, py, 0.41, 0.03, 0.40, "wood_dark", verts=10, rough=0.8)
    sphere("lp_l1", px, py, 1.05, 0.28, "leaf", scale=(1.0, 1.0, 0.85))
    sphere("lp_l2", px - 0.17, py + 0.06, 0.90, 0.19, "green", scale=(1.2, 1.0, 0.72), rot=(0.0, 0.0, 0.5))
    sphere("lp_l3", px + 0.16, py - 0.07, 0.92, 0.19, "leaf", scale=(1.2, 1.0, 0.72), rot=(0.0, 0.0, -0.5))
    sphere("lp_l4", px - 0.04, py + 0.14, 0.80, 0.15, "leaf", scale=(1.25, 1.0, 0.62), rot=(0.0, 0.0, 0.9))
    sphere("lp_l5", px + 0.05, py - 0.14, 0.82, 0.15, "green", scale=(1.25, 1.0, 0.62), rot=(0.0, 0.0, -0.9))
    sphere("lp_l6", px + 0.02, py + 0.02, 1.24, 0.17, "green", scale=(1.1, 1.0, 0.75))


def lobby_noticeboard():
    W = ROOM_W
    slab("nb_frame", W - 0.036, 0.16, W, 1.00, 1.12, 1.92, "wood_dark", bevel=0.016)
    slab("nb_cork", W - 0.044, 0.205, W - 0.03, 0.955, 1.165, 1.875, "cork", bevel=0.004, rough=0.92)
    notes = [
        (0.30, 1.76, 0.19, 0.23, "paper", 0.06),
        (0.54, 1.66, 0.17, 0.20, "white", -0.08),
        (0.79, 1.75, 0.18, 0.22, "cream", 0.05),
        (0.86, 1.42, 0.15, 0.19, "pale_blue", -0.07),
        (0.62, 1.38, 0.20, 0.16, "#e5cfa4", 0.09),
        (0.38, 1.40, 0.17, 0.15, "paper", -0.05),
        (0.58, 1.56, 0.15, 0.11, "amber", 0.03),
        (0.24, 1.47, 0.12, 0.12, "white", 0.10),
    ]
    for i, (ny, nz, nw, nh, ncol, tilt) in enumerate(notes):
        box("nb_note", W - 0.051, ny, nz, 0.008, nw, nh, ncol, bevel=0.002, rot=(tilt, 0.0, 0.0), rough=0.9)
        sphere("nb_pin", W - 0.06, ny, nz + nh * 0.5 - 0.025, 0.013, "crimson" if i % 2 == 0 else "brass")


def lobby_sconce(x: float, night: bool):
    D = ROOM_D
    slab("sc_plate", x - 0.06, D - 0.045, x + 0.06, D, 1.50, 1.68, "brass", bevel=0.012, metallic=0.6, rough=0.4)
    box("sc_arm", x, D - 0.10, 1.535, 0.035, 0.14, 0.035, "brass", bevel=0.01, metallic=0.6, rough=0.4)
    cyl("sc_shade", x, D - 0.175, 1.50, 0.085, 0.15, "amber", verts=20, r2=0.11, rough=0.45,
        emit=(1.5 if night else 0.2))
    sphere("sc_bulb", x, D - 0.175, 1.60, 0.045, "#ffe3ad", emit=(3.6 if night else 0.9), rough=0.3)


def build_lobby(night: bool):
    build_lobby_shell(night)
    lobby_runner()
    lobby_desk(night)
    lobby_clock()
    lobby_bench()
    lobby_plant()
    lobby_noticeboard()
    lobby_sconce(1.90, night)
    lobby_sconce(3.88, night)


# --------------------------------------------------------------------------- Corridor / Hallway (J06b)
# 10.6 x 4.0 m dorm corridor (NLT single-room interior). Fewer, roomier doors:
# the back wall (y = D) carries four spaced doors - LOBBY, COMMON, KITCHEN,
# BATH - with the lit SNACKS vending machine, cork noticeboard + radiator and
# two framed pictures on the wall between them; the end wall (x = W) carries
# ALEX's door, an ascending staircase in the front corner and a teal bench +
# potted plant in the back corner. Four back-wall doors spaced 2.1-3.3 m apart
# (1.0 m+ of wall between frames) instead of a packed row of ten; the other
# residents' rooms are reached from the campus/dorm travel map, NLT-style one
# room at a time.
DOOR_XS = [1.30, 3.40, 5.50, 8.80]
VENDING_CX = 6.58
HALL_NB_CX = 7.70
HALL_NB_Z = (1.10, 1.94)
HALL_TRIGGER_DEPTH = 0.95
HALL_SIDE_TRIGGER_DEPTH = 1.00
HALL_STAIR_SPOT = (9.40, 1.30)
HALL_LANDING_SPOT = (9.62, 1.60)
HALL_BENCH_CY = 3.27
HALL_PENDANT_XS = (2.40, 6.10, 9.30)
HALL_H = 2.42
HALL_DOOR_TONES = [
    ("wood_dark", "wood_light", "wood"),
    ("wood", "wood_light", "wood_dark"),
    ("wood_deep", "wood", "wood_dark"),
]
HALL_BACK_DOORS = [
    ("DoorToLobby", "lobby", "the lobby", "LOBBY"),
    ("DoorToCommon", "common_room", "the common room", "COMMON"),
    ("DoorToKitchen", "kitchen", "the kitchen", "KITCHEN"),
    ("DoorToBathroom", "bathroom", "the bathroom", "BATH"),
]
HALL_RIGHT_DOORS = [
    ("DoorToBedroom1", "bedroom_1", "Alex's room", "ALEX", 2.00),
]


def _hall_door_back(xc, tone, label_text):
    D = ROOM_D
    leaf, panel, pin = tone
    for xx in (xc - 0.545, xc + 0.475):
        slab("hd_post", xx, D - 0.095, xx + 0.07, D, 0.0, 2.08, "wood_deep", bevel=0.014)
    slab("hd_lintel", xc - 0.545, D - 0.095, xc + 0.545, D, 2.02, 2.08, "wood_deep", bevel=0.014)
    slab("hd_leaf", xc - 0.475, D - 0.088, xc + 0.475, D - 0.045, 0.01, 2.01, leaf, bevel=0.014)
    for zc, ph in ((1.42, 0.72), (0.56, 0.74)):
        slab("hd_panel", xc - 0.33, D - 0.094, xc + 0.33, D - 0.084, zc - ph * 0.5, zc + ph * 0.5, panel, bevel=0.012)
        slab("hd_panel_in", xc - 0.25, D - 0.099, xc + 0.25, D - 0.089, zc - ph * 0.5 + 0.065, zc + ph * 0.5 - 0.065, pin, bevel=0.01)
    sphere("hd_knob", xc + 0.36, D - 0.122, 1.0, 0.03, "brass", rough=0.35)
    sphere("hd_knob_in", xc + 0.36, D - 0.099, 1.0, 0.02, "wood_deep")
    slab("hd_thresh", xc - 0.50, D - 0.145, xc + 0.50, D - 0.02, 0.0, 0.026, "wood_dark", bevel=0.008)
    slab("hp_plate", xc - 0.33, D - 0.052, xc + 0.33, D - 0.036, 2.115, 2.275, "brass", bevel=0.006, metallic=0.45, rough=0.45)
    text3d("hp_text", label_text, xc, D - 0.056, 2.19, 0.115, "wood_deep", (math.pi / 2.0, 0.0, 0.0), extrude=0.004)


def _hall_door_right(yc, tone, label_text):
    W = ROOM_W
    leaf, panel, pin = tone
    for yy in (yc - 0.545, yc + 0.475):
        slab("hdr_post", W - 0.095, yy, W, yy + 0.07, 0.0, 2.08, "wood_deep", bevel=0.014)
    slab("hdr_lintel", W - 0.095, yc - 0.545, W, yc + 0.545, 2.02, 2.08, "wood_deep", bevel=0.014)
    slab("hdr_leaf", W - 0.088, yc - 0.475, W - 0.045, yc + 0.475, 0.01, 2.01, leaf, bevel=0.014)
    for zc, ph in ((1.42, 0.72), (0.56, 0.74)):
        slab("hdr_panel", W - 0.094, yc - 0.33, W - 0.084, yc + 0.33, zc - ph * 0.5, zc + ph * 0.5, panel, bevel=0.012)
        slab("hdr_panel_in", W - 0.099, yc - 0.25, W - 0.089, yc + 0.25, zc - ph * 0.5 + 0.065, zc + ph * 0.5 - 0.065, pin, bevel=0.01)
    sphere("hdr_knob", W - 0.122, yc - 0.36, 1.0, 0.03, "brass", rough=0.35)
    sphere("hdr_knob_in", W - 0.099, yc - 0.36, 1.0, 0.02, "wood_deep")
    slab("hdr_thresh", W - 0.145, yc - 0.50, W - 0.02, yc + 0.50, 0.0, 0.026, "wood_dark", bevel=0.008)
    slab("hpr_plate", W - 0.052, yc - 0.33, W - 0.036, yc + 0.33, 2.115, 2.275, "brass", bevel=0.006, metallic=0.45, rough=0.45)
    text3d("hpr_text", label_text, W - 0.056, yc, 2.19, 0.115, "wood_deep", (math.pi / 2.0, 0.0, -math.pi / 2.0), extrude=0.004)


def _hall_pendant(x, night):
    y = ROOM_D * 0.5
    cyl("hp_canopy", x, y, HALL_H - 0.02, 0.05, 0.03, "brass", verts=16, rough=0.4, metallic=0.6)
    cyl("hp_rod", x, y, 2.16, 0.011, 0.25, "brass", verts=10, rough=0.4, metallic=0.6)
    cyl("hp_cap", x, y, 2.115, 0.06, 0.05, "brass", verts=16, r2=0.035, rough=0.4, metallic=0.6)
    sphere("hp_globe", x, y, 2.03, 0.115, "amber", rough=0.35, emit=(1.6 if night else 0.25))
    sphere("hp_bulb", x, y, 1.995, 0.05, "#ffe3ad", emit=(4.0 if night else 0.9), rough=0.3)


def _hall_vending(night: bool):
    cx = VENDING_CX
    x0, x1 = cx - 0.46, cx + 0.46
    y0, y1 = ROOM_D - 0.66, ROOM_D - 0.04
    slab("vd_base", x0 + 0.03, y0 + 0.03, x1 - 0.03, y1, 0.0, 0.085, "charcoal", bevel=0.02)
    slab("vd_body", x0, y0, x1, y1, 0.085, 1.98, "teal_deep", bevel=0.035, rough=0.5)
    slab("vd_trim_l", x0 - 0.006, y0 - 0.03, x0 + 0.05, y0 + 0.012, 0.085, 1.98, "brass", bevel=0.014, metallic=0.4, rough=0.4)
    slab("vd_trim_r", x1 - 0.05, y0 - 0.03, x1 + 0.006, y0 + 0.012, 0.085, 1.98, "brass", bevel=0.014, metallic=0.4, rough=0.4)
    slab("vd_header", x0 + 0.03, y0 - 0.034, x1 - 0.03, y0 + 0.02, 1.72, 1.95, "cream", bevel=0.012, rough=0.6, emit=(0.45 if night else 0.08))
    text3d("vd_text", "SNACKS", cx - 0.09, y0 - 0.042, 1.795, 0.135, "red_dark", (math.pi / 2.0, 0.0, 0.0), extrude=0.006)
    slab("vd_glass", x0 + 0.07, y0 - 0.036, x0 + 0.64, y0 + 0.02, 0.74, 1.665, "#ffe9bd", bevel=0.01, rough=0.35, emit=(2.6 if night else 1.25))
    rows = [(0.84, ("red", "amber", "blue")), (1.00, ("amber", "green", "crimson")), (1.16, ("teal", "red", "amber")), (1.32, ("crimson", "blue", "green")), (1.48, ("green", "crimson", "amber"))]
    for zc, cols in rows:
        slab("vd_shelf", x0 + 0.085, y0 - 0.045, x0 + 0.625, y0 - 0.036, zc - 0.068, zc - 0.052, "slate_dark", bevel=0.003)
        for i, c in enumerate(cols):
            sx = x0 + 0.16 + i * 0.19
            box("vd_snack", sx, y0 - 0.056, zc, 0.10, 0.02, 0.105, c, bevel=0.008, rough=0.6)
    xc = x0 + 0.745
    slab("vd_panel", xc - 0.075, y0 - 0.034, xc + 0.075, y0 + 0.01, 0.74, 1.665, "slate_dark", bevel=0.012, rough=0.5)
    slab("vd_display", xc - 0.058, y0 - 0.04, xc + 0.058, y0 - 0.028, 1.55, 1.63, "teal_light", bevel=0.004, emit=(1.2 if night else 0.5))
    slab("vd_coin", xc - 0.056, y0 - 0.044, xc + 0.056, y0 - 0.03, 1.28, 1.42, "brass", bevel=0.006, metallic=0.5, rough=0.4)
    slab("vd_slot", xc - 0.012, y0 - 0.049, xc + 0.012, y0 - 0.04, 1.31, 1.39, "leg", bevel=0.002)
    for r in range(4):
        for c in range(3):
            box("vd_key", xc - 0.04 + c * 0.04, y0 - 0.041, 0.97 + r * 0.06, 0.028, 0.008, 0.032, "cream" if (r + c) % 2 else "amber", bevel=0.004, rough=0.5)
    slab("vd_flap", x0 + 0.09, y0 - 0.036, x0 + 0.62, y0 + 0.01, 0.17, 0.41, "charcoal", bevel=0.016, rough=0.5)
    slab("vd_flap_lip", x0 + 0.11, y0 - 0.058, x0 + 0.60, y0 - 0.034, 0.36, 0.40, "brass", bevel=0.008, metallic=0.4, rough=0.4)


def _hall_noticeboard():
    D = ROOM_D
    xc = HALL_NB_CX
    z0, z1 = HALL_NB_Z
    hw = 0.40
    slab("nb_frame", xc - hw, D - 0.052, xc + hw, D - 0.02, z0 - 0.04, z1 + 0.04, "wood_dark", bevel=0.012)
    slab("nb_cork", xc - hw + 0.045, D - 0.058, xc + hw - 0.045, D - 0.048, z0, z1, "cork", bevel=0.006, rough=0.95)
    papers = [
        (-0.26, 1.72, 0.16, 0.19, "paper", -0.08),
        (-0.06, 1.76, 0.17, 0.14, "pale_blue", 0.05),
        (0.17, 1.70, 0.16, 0.21, "cream", 0.09),
        (-0.25, 1.43, 0.16, 0.17, "cream", 0.06),
        (-0.02, 1.46, 0.18, 0.15, "paper", -0.05),
        (0.20, 1.42, 0.14, 0.18, "white", -0.10),
        (-0.07, 1.22, 0.21, 0.095, "amber", 0.03),
        (0.17, 1.21, 0.15, 0.095, "pale_blue", -0.04),
    ]
    for dx, zc, pw, ph, col, ang in papers:
        box("nb_paper", xc + dx, D - 0.064, zc, pw, 0.006, ph, col, bevel=0.002, rot=(0.0, ang, 0.0), rough=0.9)
        sphere("nb_pin", xc + dx, D - 0.068, zc + ph * 0.5 - 0.024, 0.011, "red_dark" if col != "amber" else "brass", rough=0.4)
    slab("nb_ledge", xc - hw - 0.03, D - 0.10, xc + hw + 0.03, D - 0.02, z0 - 0.06, z0 - 0.035, "wood_deep", bevel=0.008)


def _hall_radiator():
    D = ROOM_D
    xc = HALL_NB_CX
    hw = 0.38
    slab("rad_body", xc - hw, D - 0.17, xc + hw, D - 0.05, 0.20, 0.70, "cream", bevel=0.025, rough=0.55)
    n = 9
    for i in range(n):
        rx = xc - hw + 0.055 + i * ((2 * hw - 0.11) / (n - 1))
        slab("rad_rib", rx - 0.022, D - 0.195, rx + 0.022, D - 0.15, 0.23, 0.67, "sage", bevel=0.012, rough=0.5)
    for dx in (-hw + 0.07, hw - 0.07):
        slab("rad_foot", xc + dx - 0.03, D - 0.15, xc + dx + 0.03, D - 0.05, 0.0, 0.21, "charcoal", bevel=0.01)
        cyl("rad_pipe", xc + dx, D - 0.10, 0.0, 0.016, 0.22, "brown_brass", verts=10, rough=0.5, metallic=0.4)


def _hall_bench():
    W = ROOM_W
    yc = HALL_BENCH_CY
    hw = 0.39
    x0, x1 = W - 0.44, W - 0.10
    slab("hb_seat", x0, yc - hw, x1, yc + hw, 0.38, 0.46, "wood_dark", bevel=0.02)
    slab("hb_cushion", x0 + 0.025, yc - hw + 0.035, x1 - 0.025, yc + hw - 0.035, 0.46, 0.54, "teal", bevel=0.035, rough=0.9)
    for dy in (-hw + 0.07, hw - 0.07):
        slab("hb_leg", x0 + 0.03, yc + dy - 0.045, x1 - 0.03, yc + dy + 0.045, 0.0, 0.38, "wood_deep", bevel=0.014)
    slab("hb_stretcher", x0 + 0.09, yc - hw + 0.07, x0 + 0.15, yc + hw - 0.07, 0.13, 0.19, "wood_deep", bevel=0.012)
    sphere("hb_button", (x0 + x1) * 0.5, yc - 0.19, 0.54, 0.02, "teal_dark", rough=0.7)
    sphere("hb_button", (x0 + x1) * 0.5, yc + 0.19, 0.54, 0.02, "teal_dark", rough=0.7)


def _hall_painting(xc, zc, w, h, kind):
    D = ROOM_D
    slab("pic_frame", xc - w * 0.5, D - 0.050, xc + w * 0.5, D - 0.02, zc - h * 0.5, zc + h * 0.5,
         "wood_dark" if kind == 0 else "brass", bevel=0.012, metallic=(0.0 if kind == 0 else 0.3), rough=0.5)
    x0, x1 = xc - w * 0.5 + 0.065, xc + w * 0.5 - 0.065
    z0, z1 = zc - h * 0.5 + 0.065, zc + h * 0.5 - 0.065
    if kind == 0:
        slab("pic_canvas", x0, D - 0.060, x1, D - 0.048, z0, z1, "pale_blue", bevel=0.004, rough=0.85)
        slab("pic_hill", x0 + 0.01, D - 0.068, x1 - 0.01, D - 0.058, z0 + 0.01, z0 + (z1 - z0) * 0.42, "olive", bevel=0.004, rough=0.9)
        slab("pic_field", x0 + 0.01, D - 0.068, x1 - 0.01, D - 0.058, z0 + 0.01, z0 + (z1 - z0) * 0.22, "sage", bevel=0.004, rough=0.9)
        sphere("pic_sun", x1 - 0.14, D - 0.072, z1 - 0.16, 0.055, "amber", scale=(1.0, 0.12, 1.0), rough=0.4, emit=0.3)
        sphere("pic_cloud", xc - 0.08, D - 0.072, z1 - 0.15, 0.06, "white", scale=(1.5, 0.10, 0.7), rough=0.9)
    else:
        slab("pic_canvas", x0, D - 0.060, x1, D - 0.048, z0, z1, "cream", bevel=0.004, rough=0.85)
        cx = (x0 + x1) * 0.5
        cz = (z0 + z1) * 0.5
        slab("pic_block_a", x0 + 0.03, D - 0.068, cx + 0.04, D - 0.058, cz - 0.04, z1 - 0.03, "crimson", bevel=0.004, rough=0.85)
        slab("pic_block_b", x0 + 0.03, D - 0.068, cx - 0.05, D - 0.058, z0 + 0.03, cz + 0.14, "teal", bevel=0.004, rough=0.85)
        slab("pic_block_c", cx + 0.10, D - 0.068, x1 - 0.03, D - 0.058, z0 + 0.18, cz + 0.02, "amber", bevel=0.004, rough=0.85)
        sphere("pic_dot", cx + 0.08, D - 0.072, z1 - 0.12, 0.045, "navy", scale=(1.0, 0.10, 1.0), rough=0.6)


def _hall_plant(x, y, s=1.0):
    cyl("plant_pot", x, y, 0.0, 0.22 * s, 0.36 * s, "terracotta", verts=16, r2=0.26 * s, rough=0.7)
    slab("plant_soil", x - 0.18 * s, y - 0.18 * s, x + 0.18 * s, y + 0.18 * s, 0.32 * s, 0.35 * s, "leg", rough=0.9)
    leaves = ((0.0, 0.0, 0.58, 0.26, "leaf"), (0.16, 0.05, 0.48, 0.19, "green"), (-0.14, 0.10, 0.50, 0.18, "sage"),
              (0.03, -0.14, 0.52, 0.17, "leaf"), (-0.04, 0.02, 0.78, 0.20, "green"))
    for dx, dy, dz, r, col in leaves:
        sphere("plant_leaf", x + dx * s, y + dy * s, dz * s, r * s, col, rough=0.8)
    cyl("plant_stem", x, y, 0.33 * s, 0.028 * s, 0.26 * s, "wood_dark", verts=8, rough=0.8)


def _hall_staircase():
    """Ascending staircase in the front-right corner (up to the next floor):
    solid treads rising toward the open cutaway edge, corridor-side stringer,
    balusters, sloped handrail and two newel posts."""
    W = ROOM_W
    n, run, rise = 6, 0.23, 0.18
    base_y = 1.43
    x0, x1 = W - 0.92, W - 0.04
    for k in range(n):
        y1 = base_y - k * run
        y0 = y1 - run
        zt = (k + 1) * rise
        slab("stair_step", x0, y0, x1, y1, 0.0, zt - 0.022, "wood_deep" if k % 2 == 0 else "wood_dark", bevel=0.012, rough=0.7)
        slab("stair_tread", x0 - 0.018, y0 - 0.025, x1, y1, zt - 0.022, zt, "wood" if k % 2 == 0 else "wood_light", bevel=0.008, rough=0.6)
    total_run = n * run
    total_rise = n * rise
    ang = math.atan2(total_rise, total_run)
    mid_y = base_y - total_run * 0.5
    box("stair_stringer", W - 0.945, mid_y, total_rise * 0.5 - 0.02, 0.05, math.hypot(total_run, total_rise) + 0.12, 0.20,
        "wood_deep", bevel=0.014, rot=(-ang, 0.0, 0.0), rough=0.7)
    for i, (ny, top_z) in enumerate(((base_y + 0.03, 1.16), (base_y - total_run + 0.03, total_rise + 1.06))):
        box("stair_newel%d" % i, W - 0.945, ny, top_z * 0.5, 0.075, 0.075, top_z, "wood_deep", bevel=0.016, rough=0.6)
        sphere("stair_newel_cap%d" % i, W - 0.945, ny, top_z + 0.045, 0.052, "brass", rough=0.35)
    rail_base_z, rail_top_z = 1.12, total_rise + 1.02
    r_run = total_run - 0.06
    r_ang = math.atan2(rail_top_z - rail_base_z, r_run)
    box("stair_rail", W - 0.945, base_y - total_run * 0.5, (rail_base_z + rail_top_z) * 0.5, 0.062,
        math.hypot(r_run, rail_top_z - rail_base_z), 0.055, "wood_dark", bevel=0.02, rot=(-r_ang, 0.0, 0.0), rough=0.55)
    for k in range(n):
        ym = base_y - (k + 0.5) * run
        zt = (k + 1) * rise
        zr = rail_base_z + (base_y - 0.03 - ym) * (rail_top_z - rail_base_z) / r_run
        h = max(0.12, zr - zt)
        cyl("stair_baluster", W - 0.945, ym, zt, 0.014, h, "wood_dark", verts=8, rough=0.55)


def hall_runner():
    W = ROOM_W
    x0, x1, y0, y1 = 0.16, W - 0.86, ROOM_D * 0.5 - 0.36, ROOM_D * 0.5 + 0.36
    slab("hrn_base", x0, y0, x1, y1, 0.02, 0.034, "crimson", bevel=0.01, rough=0.95)
    m, w = 0.03, 0.028
    slab("hrn_c_t", x0 + m, y0 + m, x1 - m, y0 + m + w, 0.034, 0.040, "cream", rough=0.93)
    slab("hrn_c_b", x0 + m, y1 - m - w, x1 - m, y1 - m, 0.034, 0.040, "cream", rough=0.93)
    slab("hrn_c_l", x0 + m, y0 + m + w, x0 + m + w, y1 - m - w, 0.034, 0.040, "cream", rough=0.93)
    slab("hrn_c_r", x1 - m - w, y0 + m + w, x1 - m, y1 - m - w, 0.034, 0.040, "cream", rough=0.93)
    fx0, fx1, fy0, fy1 = x0 + 0.08, x1 - 0.08, y0 + 0.08, y1 - 0.08
    slab("hrn_field", fx0, fy0, fx1, fy1, 0.032, 0.037, "red_field", rough=0.95)
    a, aw = 0.04, 0.02
    slab("hrn_a_t", fx0 + a, fy0 + a, fx1 - a, fy0 + a + aw, 0.037, 0.0405, "amber", rough=0.92)
    slab("hrn_a_b", fx0 + a, fy1 - a - aw, fx1 - a, fy1 - a, 0.037, 0.0405, "amber", rough=0.92)
    cy = (y0 + y1) * 0.5
    for k in range(24):
        cx = 0.48 + k * 0.60
        if cx > x1 - 0.34:
            break
        box("hrn_dia", cx, cy, 0.0415, 0.17, 0.17, 0.006, "amber", rot_z=math.pi / 4.0, rough=0.92)
        box("hrn_dia2", cx, cy, 0.044, 0.095, 0.095, 0.005, "cream", rot_z=math.pi / 4.0, rough=0.92)
        box("hrn_dia3", cx, cy, 0.046, 0.048, 0.048, 0.004, "crimson", rot_z=math.pi / 4.0, rough=0.92)


def build_hallway_shell():
    W, D, H = ROOM_W, ROOM_D, HALL_H
    T = 0.16
    slab("plinth", -0.24, -0.24, W + 0.24, D + 0.24, -0.20, 0.0, "wood_deep", bevel=0.025, rough=0.72)
    slab("subfloor", 0.0, 0.0, W, D, 0.0, 0.011, "leg", rough=0.9)
    rng = random.Random(23)
    rows = 13
    rh = D / rows
    for i in range(13):
        y0 = i * rh + 0.0025
        y1 = (i + 1) * rh - 0.0025
        shift = 0.0 if i % 2 == 0 else rng.uniform(-0.5, 0.5)
        cuts = sorted(min(max(rng.uniform(a, b) + shift, 0.9), W - 0.9) for a, b in ((2.0, 2.9), (4.2, 5.2), (7.2, 8.2)))
        xs = [0.0] + cuts + [W]
        for j in range(len(xs) - 1):
            x0 = xs[j] + (0.0025 if j > 0 else 0.0)
            x1 = xs[j + 1] - (0.0025 if j < len(xs) - 2 else 0.0)
            col = ("honey", "honey2", "honey3")[rng.randrange(3)]
            slab("plank", x0, y0, x1, y1, 0.011, 0.02, col, bevel=0.004, rough=0.7)

    slab("wall_l", -T, D, W, D + T, 0.0, H, "wall", bevel=0.015)
    slab("wall_r", W, -T, W + T, D + T, 0.0, H, "wall", bevel=0.015)
    slab("cap_l", -T - 0.02, D - 0.03, W + T + 0.02, D + T + 0.03, H, H + 0.05, "wood_dark", bevel=0.012)
    slab("cap_r", W - 0.03, -T - 0.02, W + T + 0.03, D - 0.03, H, H + 0.05, "wood_dark", bevel=0.012)

    slab("wains_l", 0.0, D - 0.016, W, D, 0.13, 1.03, "lobby_wains", rough=0.8)
    gx = 0.24
    while gx < W - 0.05:
        slab("bead_l", gx - 0.006, D - 0.022, gx + 0.006, D - 0.016, 0.13, 1.03, "lobby_wains_dark", rough=0.8)
        gx += 0.24
    slab("rail_l", 0.0, D - 0.05, W, D, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("base_l", 0.0, D - 0.05, W, D, 0.02, 0.13, "wood_deep", bevel=0.012)
    slab("wains_r", W - 0.016, 0.0, W, D - 0.016, 0.13, 1.03, "lobby_wains", rough=0.8)
    gy = 0.24
    while gy < D - 0.05:
        slab("bead_r", W - 0.022, gy - 0.006, W - 0.016, gy + 0.006, 0.13, 1.03, "lobby_wains_dark", rough=0.8)
        gy += 0.24
    slab("rail_r", W - 0.05, 0.0, W, D - 0.05, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("base_r", W - 0.05, 0.0, W, D - 0.05, 0.02, 0.13, "wood_deep", bevel=0.012)


def build_hallway(night: bool):
    build_hallway_shell()
    hall_runner()
    _hall_vending(night)
    _hall_noticeboard()
    _hall_radiator()
    _hall_bench()
    _hall_staircase()
    _hall_painting(2.35, 1.62, 0.62, 0.80, 0)
    _hall_painting(4.45, 1.60, 0.58, 0.74, 1)
    _hall_plant(0.42, 3.55, 1.0)
    _hall_plant(9.86, 3.62, 0.9)
    for k, xc in enumerate(DOOR_XS):
        _name, _dest, _label, text = HALL_BACK_DOORS[k]
        _hall_door_back(xc, HALL_DOOR_TONES[k % len(HALL_DOOR_TONES)], text)
    for i, (name, dest, label, text, yc) in enumerate(HALL_RIGHT_DOORS):
        _hall_door_right(yc, HALL_DOOR_TONES[(i + 1) % len(HALL_DOOR_TONES)], text)
    for x in HALL_PENDANT_XS:
        _hall_pendant(x, night)


# --------------------------------------------------------------------------- Upper Landing (J06c)
# 12.8 x4.2 m upper-floor landing reached by walking up the corridor staircase.
# Six back-wall doors (JORDAN, SAM, RILEY, MORGAN, CASEY, DANIEL) spaced 2.0 m
# apart with a gallery of framed pictures in each 0.91 m wall gap; end wall
# carries the STAIRS door back down to the corridor, a curtained sunset window,
# a teal window seat and a potted plant. Calm, light-filled counterpart to the
# wainscoted ground-floor corridor.
LANDING_H = 2.42
LANDING_DOOR_XS = [1.30, 3.30, 5.30, 7.30, 9.30, 11.30]
LANDING_TRIGGER_DEPTH = 0.95
LANDING_STAIR_DOOR_Y = 1.25
LANDING_WINDOW_Y = 2.75
LANDING_BENCH_CY = 2.75
LANDING_PENDANT_XS = (2.50, 6.30, 10.10)
LANDING_STAIR_SEARCH = (11.40, 2.20)
LANDING_EXIT_SPOT = (11.05, 1.25)
LANDING_DOORS = [
    ("DoorToBedroom2", "bedroom_2", "Jordan's room", "JORDAN"),
    ("DoorToBedroom3", "bedroom_3", "Sam's room", "SAM"),
    ("DoorToBedroom4", "bedroom_4", "Riley's room", "RILEY"),
    ("DoorToBedroom5", "bedroom_5", "Morgan's room", "MORGAN"),
    ("DoorToBedroom6", "bedroom_6", "Casey's room", "CASEY"),
    ("DoorToDaniel", "daniel_room", "Daniel's room", "DANIEL"),
]


def _landing_window(night: bool):
    W = ROOM_W
    yc = LANDING_WINDOW_Y
    hw = 0.46
    z0, z1 = 1.10, 2.06
    slab("lwin_sky", W - 0.045, yc - hw + 0.03, W - 0.025, yc + hw - 0.03, z0 + 0.03, z1 - 0.03,
         "#1b2a4a" if night else "pale_blue", bevel=0.003, rough=0.25, emit=(0.55 if night else 0.28))
    if night:
        sphere("lwin_moon", W - 0.056, yc + 0.19, z1 - 0.27, 0.085, "amber", scale=(1.0, 0.12, 1.0), rough=0.3, emit=1.2)
        for i, (dy, dz, r) in enumerate(((-0.24, -0.18, 0.016), (0.06, -0.42, 0.012), (-0.12, -0.34, 0.010), (0.32, -0.14, 0.013))):
            sphere("lwin_star%d" % i, W - 0.058, yc + dy, z1 - 0.16 + dz - 0.30, r, "#e9e4d9", scale=(1.0, 0.12, 1.0), emit=1.4)
    else:
        sphere("lwin_cloud", W - 0.058, yc - 0.14, z1 - 0.24, 0.10, "white", scale=(1.5, 0.12, 0.55), rough=0.9)
        sphere("lwin_cloud2", W - 0.058, yc + 0.20, z1 - 0.38, 0.075, "white", scale=(1.3, 0.12, 0.55), rough=0.9)
        slab("lwin_hill", W - 0.058, yc - hw + 0.05, W - 0.049, yc + hw - 0.05, z0 + 0.03, z0 + 0.22, "sage", bevel=0.003, rough=0.9)
    slab("lwin_frame_l", W - 0.075, yc - hw - 0.05, W - 0.02, yc - hw + 0.02, z0 - 0.05, z1 + 0.05, "wood_dark", bevel=0.012)
    slab("lwin_frame_r", W - 0.075, yc + hw - 0.02, W - 0.02, yc + hw + 0.05, z0 - 0.05, z1 + 0.05, "wood_dark", bevel=0.012)
    slab("lwin_frame_t", W - 0.075, yc - hw - 0.05, W - 0.02, yc + hw + 0.05, z1 - 0.02, z1 + 0.05, "wood_dark", bevel=0.012)
    slab("lwin_frame_b", W - 0.10, yc - hw - 0.07, W - 0.02, yc + hw + 0.07, z0 - 0.07, z0 + 0.01, "wood_dark", bevel=0.012)
    slab("lwin_muntin_v", W - 0.063, yc - 0.02, W - 0.030, yc + 0.02, z0 + 0.02, z1 - 0.02, "wood_dark", bevel=0.004)
    slab("lwin_muntin_h", W - 0.063, yc - hw + 0.02, W - 0.030, yc + hw - 0.02, (z0 + z1) * 0.5 - 0.02, (z0 + z1) * 0.5 + 0.02, "wood_dark", bevel=0.004)
    # brass rod + teal curtains pulled to the sides
    cyl("lwin_rod", W - 0.07, yc, 0.0, 0.022, 2 * hw + 0.34, "brass", verts=12, rot=(math.pi / 2.0, 0.0, 0.0), zc=z1 + 0.08, rough=0.35, metallic=0.4)
    for side in (-1, 1):
        y_a = yc + side * (hw + 0.13)
        y_b = yc + side * (hw - 0.05)
        ya, yb = min(y_a, y_b), max(y_a, y_b)
        slab("lwin_curtain", W - 0.086, ya, W - 0.046, yb, z0 - 0.05, z1 + 0.07, "teal", bevel=0.01, rough=0.9)
        slab("lwin_fold", W - 0.092, (ya + yb) * 0.5 - 0.012, W - 0.082, (ya + yb) * 0.5 + 0.012, z0 - 0.04, z1 + 0.06, "teal_dark", bevel=0.004)
    sphere("lwin_finial_l", W - 0.07, yc - hw - 0.18, z1 + 0.08, 0.035, "brass", rough=0.35)
    sphere("lwin_finial_r", W - 0.07, yc + hw + 0.18, z1 + 0.08, 0.035, "brass", rough=0.35)


def _landing_bench():
    W = ROOM_W
    yc = LANDING_BENCH_CY
    hw = 0.42
    x0, x1 = W - 0.44, W - 0.10
    slab("lb_seat", x0, yc - hw, x1, yc + hw, 0.38, 0.46, "wood_dark", bevel=0.02)
    slab("lb_cushion", x0 + 0.025, yc - hw + 0.035, x1 - 0.025, yc + hw - 0.035, 0.46, 0.54, "teal", bevel=0.035, rough=0.9)
    for dy in (-hw + 0.07, hw - 0.07):
        slab("lb_leg", x0 + 0.03, yc + dy - 0.045, x1 - 0.03, yc + dy + 0.045, 0.0, 0.38, "wood_deep", bevel=0.014)
    slab("lb_stretcher", x0 + 0.09, yc - hw + 0.07, x0 + 0.15, yc + hw - 0.07, 0.13, 0.19, "wood_deep", bevel=0.012)
    sphere("lb_button", (x0 + x1) * 0.5, yc - 0.19, 0.54, 0.02, "teal_dark", rough=0.7)
    sphere("lb_button", (x0 + x1) * 0.5, yc + 0.19, 0.54, 0.02, "teal_dark", rough=0.7)
    # cream + amber scatter cushions
    slab("lb_cushion_a", W - 0.38, yc - 0.30, W - 0.16, yc - 0.06, 0.54, 0.66, "cream", bevel=0.03, rough=0.9)
    slab("lb_cushion_b", W - 0.36, yc + 0.10, W - 0.18, yc + 0.30, 0.54, 0.64, "amber", bevel=0.03, rough=0.9)


def build_landing_shell():
    W, D, H = ROOM_W, ROOM_D, LANDING_H
    T = 0.16
    slab("plinth", -0.24, -0.24, W + 0.24, D + 0.24, -0.20, 0.0, "wood_deep", bevel=0.025, rough=0.72)
    slab("subfloor", 0.0, 0.0, W, D, 0.0, 0.011, "leg", rough=0.9)
    rng = random.Random(41)
    rows = 13
    rh = D / rows
    for i in range(13):
        y0 = i * rh + 0.0025
        y1 = (i + 1) * rh - 0.0025
        shift = 0.0 if i % 2 == 0 else rng.uniform(-0.5, 0.5)
        cuts = sorted(min(max(rng.uniform(a, b) + shift, 0.9), W - 0.9) for a, b in ((2.0, 2.9), (4.2, 5.2), (7.2, 8.2), (9.8, 10.8)))
        xs = [0.0] + cuts + [W]
        for j in range(len(xs) - 1):
            x0 = xs[j] + (0.0025 if j > 0 else 0.0)
            x1 = xs[j + 1] - (0.0025 if j < len(xs) - 2 else 0.0)
            col = ("honey", "honey2", "honey3")[rng.randrange(3)]
            slab("plank", x0, y0, x1, y1, 0.011, 0.02, col, bevel=0.004, rough=0.7)

    slab("wall_l", -T, D, W, D + T, 0.0, H, "wall", bevel=0.015)
    slab("wall_r", W, -T, W + T, D + T, 0.0, H, "wall", bevel=0.015)
    slab("cap_l", -T - 0.02, D - 0.03, W + T + 0.02, D + T + 0.03, H, H + 0.05, "wood_dark", bevel=0.012)
    slab("cap_r", W - 0.03, -T - 0.02, W + T + 0.03, D - 0.03, H, H + 0.05, "wood_dark", bevel=0.012)

    slab("wains_l", 0.0, D - 0.016, W, D, 0.13, 1.03, "lobby_wains", rough=0.8)
    gx = 0.24
    while gx < W - 0.05:
        slab("bead_l", gx - 0.006, D - 0.022, gx + 0.006, D - 0.016, 0.13, 1.03, "lobby_wains_dark", rough=0.8)
        gx += 0.24
    slab("rail_l", 0.0, D - 0.05, W, D, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("base_l", 0.0, D - 0.05, W, D, 0.02, 0.13, "wood_deep", bevel=0.012)
    slab("wains_r", W - 0.016, 0.0, W, D - 0.016, 0.13, 1.03, "lobby_wains", rough=0.8)
    gy = 0.24
    while gy < D - 0.05:
        slab("bead_r", W - 0.022, gy - 0.006, W - 0.016, gy + 0.006, 0.13, 1.03, "lobby_wains_dark", rough=0.8)
        gy += 0.24
    slab("rail_r", W - 0.05, 0.0, W, D - 0.05, 1.03, 1.105, "wood_dark", bevel=0.014)
    slab("base_r", W - 0.05, 0.0, W, D - 0.05, 0.02, 0.13, "wood_deep", bevel=0.012)


def build_landing(night: bool):
    build_landing_shell()
    hall_runner()
    _landing_window(night)
    _landing_bench()
    _hall_plant(0.46, 3.74, 0.95)
    _hall_plant(ROOM_W - 0.46, ROOM_D - 0.46, 0.88)
    for i, xc in enumerate(LANDING_DOOR_XS):
        _name, _dest, _label, text = LANDING_DOORS[i]
        _hall_door_back(xc, HALL_DOOR_TONES[i % len(HALL_DOOR_TONES)], text)
    _hall_door_right(LANDING_STAIR_DOOR_Y, HALL_DOOR_TONES[1], "STAIRS")
    paintings = [
        (2.30, 1.60, 0.55, 0.72, 0),
        (4.30, 1.62, 0.58, 0.76, 1),
        (6.30, 1.60, 0.55, 0.72, 0),
        (8.30, 1.62, 0.58, 0.76, 1),
        (10.30, 1.60, 0.55, 0.72, 0),
    ]
    for xc, zc, w, h, kind in paintings:
        _hall_painting(xc, zc, w, h, kind)
    for x in LANDING_PENDANT_XS:
        _hall_pendant(x, night)


# --------------------------------------------------------------------------- lighting / camera
def _sun(name, v_from, energy, color, angle_deg):
    d = bpy.data.lights.new(name, "SUN")
    d.energy = energy
    d.color = color
    d.angle = math.radians(angle_deg)
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    beam = -Vector(v_from).normalized()
    o.rotation_euler = beam.to_track_quat("-Z", "Y").to_euler()
    return o


def _point(name, loc, energy, color, radius):
    d = bpy.data.lights.new(name, "POINT")
    d.energy = energy
    d.color = color
    d.shadow_soft_size = radius
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    return o


def _area(name, loc, target, energy, color, size_x, size_y):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = energy
    d.color = color
    d.shape = "RECTANGLE"
    d.size = size_x
    d.size_y = size_y
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def setup_lights(night: bool, room_id: str = "bedroom_1"):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    if room_id == "hallway":
        if night:
            bg.inputs[0].default_value = (0.34, 0.42, 0.68, 1.0)
            bg.inputs[1].default_value = 0.27
            _sun("Moon", (-0.48, -0.32, 0.82), 0.66, (0.60, 0.72, 1.0), 24)
            _sun("RimFill", (0.58, -0.52, 0.42), 0.18, (0.52, 0.64, 1.0), 40)
            for i, x in enumerate(HALL_PENDANT_XS):
                _point("HallLampNight%d" % i, (x, ROOM_D * 0.5, 1.95), 34, (1.0, 0.80, 0.55), 0.13)
            _point("VendGlowNight", (VENDING_CX, ROOM_D - 1.15, 1.35), 20, (0.82, 0.92, 1.0), 0.24)
        else:
            bg.inputs[0].default_value = (0.70, 0.77, 0.86, 1.0)
            bg.inputs[1].default_value = 0.50
            _sun("Key", (-0.66, -0.16, 0.74), 2.4, (1.0, 0.94, 0.85), 16)
            _sun("Fill", (0.60, -0.62, 0.50), 0.56, (0.76, 0.85, 1.0), 38)
            for i, x in enumerate(HALL_PENDANT_XS):
                _point("HallLampDay%d" % i, (x, ROOM_D * 0.5, 1.95), 10, (1.0, 0.80, 0.55), 0.13)
            _point("VendGlowDay", (VENDING_CX, ROOM_D - 1.15, 1.35), 6, (0.82, 0.92, 1.0), 0.2)
        return
    if room_id == "landing":
        if night:
            bg.inputs[0].default_value = (0.34, 0.42, 0.68, 1.0)
            bg.inputs[1].default_value = 0.26
            _sun("Moon", (-0.48, -0.32, 0.82), 0.62, (0.60, 0.72, 1.0), 24)
            _sun("RimFill", (0.58, -0.52, 0.42), 0.18, (0.52, 0.64, 1.0), 40)
            for i, x in enumerate(LANDING_PENDANT_XS):
                _point("LandLampNight%d" % i, (x, ROOM_D * 0.5, 1.95), 34, (1.0, 0.80, 0.55), 0.13)
            _point("LandWindowNight", (ROOM_W - 0.8, LANDING_WINDOW_Y, 1.6), 22, (0.62, 0.74, 1.0), 0.26)
        else:
            bg.inputs[0].default_value = (0.70, 0.77, 0.86, 1.0)
            bg.inputs[1].default_value = 0.50
            _sun("Key", (-0.66, -0.16, 0.74), 2.4, (1.0, 0.94, 0.85), 16)
            _sun("Fill", (0.60, -0.62, 0.50), 0.56, (0.76, 0.85, 1.0), 38)
            for i, x in enumerate(LANDING_PENDANT_XS):
                _point("LandLampDay%d" % i, (x, ROOM_D * 0.5, 1.95), 10, (1.0, 0.80, 0.55), 0.13)
            _point("LandWindowDay", (ROOM_W - 0.8, LANDING_WINDOW_Y, 1.6), 8, (0.82, 0.90, 1.0), 0.22)
        return
    if room_id == "lobby":
        if night:
            bg.inputs[0].default_value = (0.34, 0.42, 0.68, 1.0)
            bg.inputs[1].default_value = 0.29
            _sun("Moon", (-0.48, -0.32, 0.82), 0.72, (0.60, 0.72, 1.0), 24)
            _sun("RimFill", (0.58, -0.52, 0.42), 0.20, (0.52, 0.64, 1.0), 40)
            _area("DoorMoon", (4.48, 2.0, 1.50), (2.4, 2.0, 0.4), 16, (0.50, 0.64, 1.0), 1.2, 1.4)
            _point("SconceNightA", (1.90, 3.62, 1.62), 26, (1.0, 0.78, 0.5), 0.10)
            _point("SconceNightB", (3.88, 3.62, 1.62), 26, (1.0, 0.78, 0.5), 0.10)
            _point("DeskLampNight", (3.40, 3.78, 1.12), 22, (1.0, 0.80, 0.54), 0.08)
        else:
            bg.inputs[0].default_value = (0.70, 0.77, 0.86, 1.0)
            bg.inputs[1].default_value = 0.50
            _sun("Key", (-0.66, -0.16, 0.74), 2.5, (1.0, 0.94, 0.85), 16)
            _sun("Fill", (0.60, -0.62, 0.50), 0.58, (0.76, 0.85, 1.0), 38)
            _area("DoorDay", (4.48, 2.0, 1.50), (2.4, 2.0, 0.4), 34, (0.82, 0.90, 1.0), 1.2, 1.4)
            _point("SconceDayA", (1.90, 3.62, 1.62), 10, (1.0, 0.80, 0.55), 0.10)
            _point("SconceDayB", (3.88, 3.62, 1.62), 10, (1.0, 0.80, 0.55), 0.10)
            _point("DeskLampDay", (3.40, 3.78, 1.12), 11, (1.0, 0.80, 0.55), 0.08)
        return
    if room_id == "bedroom_2":
        if night:
            bg.inputs[0].default_value = (0.34, 0.42, 0.68, 1.0)
            bg.inputs[1].default_value = 0.29
            _sun("Moon", (-0.48, -0.32, 0.82), 0.72, (0.60, 0.72, 1.0), 24)
            _sun("RimFill", (0.58, -0.52, 0.42), 0.20, (0.52, 0.64, 1.0), 40)
            _area("WindowMoon", (3.50, 3.82, 1.62), (3.0, 0.9, 0.25), 18, (0.50, 0.64, 1.0), 1.0, 0.85)
            _point("DeskLampNight", (4.42, 1.48, 1.08), 56, (1.0, 0.78, 0.52), 0.10)
            _point("FloorLampNight", (0.42, 1.80, 1.55), 60, (1.0, 0.80, 0.55), 0.12)
            _point("VanityNight", (2.17, 3.60, 1.86), 12, (1.0, 0.80, 0.56), 0.10)
        else:
            bg.inputs[0].default_value = (0.70, 0.77, 0.86, 1.0)
            bg.inputs[1].default_value = 0.50
            _sun("Key", (-0.66, -0.16, 0.74), 2.5, (1.0, 0.94, 0.85), 16)
            _sun("Fill", (0.60, -0.62, 0.50), 0.58, (0.76, 0.85, 1.0), 38)
            _area("WindowDay", (3.50, 3.82, 1.62), (3.0, 0.9, 0.25), 42, (0.82, 0.90, 1.0), 1.0, 0.85)
            _point("DeskLampDay", (4.42, 1.48, 1.08), 18, (1.0, 0.80, 0.55), 0.10)
            _point("FloorLampDay", (0.42, 1.80, 1.55), 15, (1.0, 0.82, 0.58), 0.12)
            _point("VanityDay", (2.17, 3.60, 1.86), 7, (1.0, 0.82, 0.6), 0.10)
        return
    if room_id == "bedroom_3":
        if night:
            bg.inputs[0].default_value = (0.34, 0.42, 0.68, 1.0)
            bg.inputs[1].default_value = 0.29
            _sun("Moon", (-0.48, -0.32, 0.82), 0.72, (0.60, 0.72, 1.0), 24)
            _sun("RimFill", (0.58, -0.52, 0.42), 0.20, (0.52, 0.64, 1.0), 40)
            _area("WindowMoon", (2.21, 3.82, 1.56), (1.9, 0.9, 0.25), 19, (0.50, 0.64, 1.0), 1.0, 0.85)
            _point("DeskLampNight", (4.42, 3.10, 1.06), 74, (1.0, 0.78, 0.52), 0.10)
            _point("MonitorGlowNight", (4.46, 2.44, 1.02), 22, (0.52, 0.78, 1.0), 0.14)
            _point("NightstandCyanNight", (2.11, 3.82, 0.80), 13, (0.45, 0.82, 1.0), 0.09)
            _point("PcGlowNight", (4.40, 1.92, 0.34), 9, (0.45, 0.82, 1.0), 0.10)
        else:
            bg.inputs[0].default_value = (0.70, 0.77, 0.86, 1.0)
            bg.inputs[1].default_value = 0.50
            _sun("Key", (-0.66, -0.16, 0.74), 2.5, (1.0, 0.94, 0.85), 16)
            _sun("Fill", (0.60, -0.62, 0.50), 0.58, (0.76, 0.85, 1.0), 38)
            _area("WindowDay", (2.21, 3.82, 1.56), (1.9, 0.9, 0.25), 40, (0.82, 0.90, 1.0), 1.0, 0.85)
            _point("DeskLampDay", (4.42, 3.10, 1.06), 18, (1.0, 0.80, 0.55), 0.10)
            _point("MonitorGlowDay", (4.46, 2.44, 1.02), 7, (0.66, 0.84, 1.0), 0.12)
            _point("NightstandCyanDay", (2.11, 3.82, 0.80), 3, (0.55, 0.85, 1.0), 0.08)
        return
    if night:
        bg.inputs[0].default_value = (0.34, 0.42, 0.68, 1.0)
        bg.inputs[1].default_value = 0.29
        _sun("Moon", (-0.48, -0.32, 0.82), 0.72, (0.60, 0.72, 1.0), 24)
        _sun("RimFill", (0.58, -0.52, 0.42), 0.20, (0.52, 0.64, 1.0), 40)
        _area("WindowMoon", (2.55, 3.82, 1.58), (2.0, 0.9, 0.25), 18, (0.50, 0.64, 1.0), 1.2, 0.85)
        _point("DeskLampNight", (4.40, 2.96, 1.10), 75, (1.0, 0.78, 0.52), 0.10)
        _point("BedLampNight", (3.48, 3.67, 0.99), 58, (1.0, 0.80, 0.55), 0.10)
        _point("ScreenGlow", (4.36, 2.62, 0.98), 9, (0.62, 0.78, 1.0), 0.08)
    else:
        bg.inputs[0].default_value = (0.70, 0.77, 0.86, 1.0)
        bg.inputs[1].default_value = 0.50
        _sun("Key", (-0.66, -0.16, 0.74), 2.5, (1.0, 0.94, 0.85), 16)
        _sun("Fill", (0.60, -0.62, 0.50), 0.58, (0.76, 0.85, 1.0), 38)
        _area("WindowDay", (2.55, 3.82, 1.58), (2.0, 0.9, 0.25), 42, (0.82, 0.90, 1.0), 1.2, 0.85)
        _point("DeskLampDay", (4.40, 2.96, 1.10), 20, (1.0, 0.80, 0.55), 0.10)
        _point("BedLampDay", (3.48, 3.67, 0.99), 13, (1.0, 0.82, 0.58), 0.10)


def setup_camera_iso():
    scene = bpy.context.scene
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = ORTHO_W_M
    cam_d.clip_start = 0.1
    cam_d.clip_end = 100.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    tx, ty = plate_target()
    target = Vector((tx, ty, 0.0))
    v = Vector((-COS_E / math.sqrt(2.0), -COS_E / math.sqrt(2.0), SIN_E))
    cam.location = target + v * 28.0
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()


def setup_camera_overhead():
    scene = bpy.context.scene
    cam_d = bpy.data.cameras.new("CamTop")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 5.9 if ROOM_W <= 6.0 else ROOM_W + 1.0
    cam_d.clip_start = 0.1
    cam_d.clip_end = 100.0
    cam = bpy.data.objects.new("CamTop", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = (ROOM_W * 0.5, ROOM_D * 0.5, 14.0)
    cam.rotation_euler = (0.0, 0.0, 0.0)


def render_to(path: str, res_x: int, res_y: int, samples: int):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 40
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("RENDERED", path, flush=True)


# --------------------------------------------------------------------------- layout JSON
def _rect_pts(x0, y0, x1, y1):
    return [fl(x0, y0), fl(x1, y0), fl(x1, y1), fl(x0, y1)]


def _rot_rect_pts(cx, cy, w, d, ang):
    c, s = math.cos(ang), math.sin(ang)
    out = []
    for dx, dy in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)):
        out.append(fl(cx + dx * c - dy * s, cy + dx * s + dy * c))
    return out


def _leaf_point(t, side=0.0):
    theta = math.radians(70.0)
    hx, hy = ROOM_W - 0.015, 1.50
    dx, dy = -math.sin(theta), -math.cos(theta)
    nx, ny = -dy, dx
    return hx + dx * t + nx * side, hy + dy * t + ny * side


def _jordan_leaf_point(t, side=0.0):
    theta = math.radians(85.0)
    hx, hy = 1.485, ROOM_D - 0.015
    dx, dy = -math.cos(theta), -math.sin(theta)
    nx, ny = -dy, dx
    return hx + dx * t + nx * side, hy + dy * t + ny * side


def _wall_segments():
    """Diamond floor edges as collision segments (centre, angle, length) in logical coords."""
    corners = [fl(0, 0), fl(ROOM_W, 0), fl(ROOM_W, ROOM_D), fl(0, ROOM_D)]
    centre = fl(ROOM_W * 0.5, ROOM_D * 0.5)
    names = ["WallFrontRight", "WallBackRight", "WallBackLeft", "WallFrontLeft"]
    segs = []
    for i, nm in enumerate(names):
        a = corners[i]
        b = corners[(i + 1) % 4]
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        mx, my = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
        # outward normal
        nx, ny = dy / length, -dx / length
        if nx * (mx - centre[0]) + ny * (my - centre[1]) < 0:
            nx, ny = -nx, -ny
        thick = 18.0
        segs.append({
            "name": nm,
            "center": [round(mx + nx * thick * 0.5, 2), round(my + ny * thick * 0.5, 2)],
            "angle_deg": round(math.degrees(math.atan2(dy, dx)), 4),
            "length": round(length, 2),
            "thickness": thick,
        })
    return segs


def compute_layout(room_id: str) -> dict:
    if room_id == "bedroom_1":
        exit_dest_id = "hallway"
        exit_dest_label = "the hallway"
        search_logical = {}
        extra_doors = []
        exit_floor = (4.70, 1.00)
        search_floor = {"bedroom_1_desk": (4.32, 2.32)}
        spawn_floor = (2.35, 0.85)
        colliders = [
            {"name": "Bed", "polygon": _rect_pts(2.03, 1.78, 3.13, 3.99)},
            {"name": "Desk", "polygon": _rect_pts(4.05, 1.55, 4.80, 3.09)},
            {"name": "Chair", "polygon": _rect_pts(3.33, 2.06, 3.85, 2.58)},
            {"name": "Bookcase", "polygon": _rect_pts(0.13, 3.59, 1.31, 3.99)},
            {"name": "Wardrobe", "polygon": _rect_pts(4.27, 3.10, 4.80, 3.99)},
            {"name": "Nightstand", "polygon": _rect_pts(3.15, 3.41, 3.69, 3.91)},
            {"name": "Plant", "polygon": _rect_pts(1.50, 3.40, 1.86, 3.76)},
            {"name": "Suitcase", "polygon": _rot_rect_pts(1.62, 1.24, 0.70, 0.46, 0.42)},
            {"name": "DoorLeaf", "polygon": [
                fl(*_leaf_point(0.04, -0.03)), fl(*_leaf_point(0.92, -0.03)),
                fl(*_leaf_point(0.92, 0.03)), fl(*_leaf_point(0.04, 0.03)),
            ]},
        ]
        objects = {
            "bed": {"center_floor_m": [2.58, 2.86], "size_m": [1.06, 2.18]},
            "desk": {"center_floor_m": [4.42, 2.32], "size_m": [0.74, 1.54]},
            "bookshelf": {"center_floor_m": [0.72, 3.81], "size_m": [1.14, 0.34]},
            "wardrobe": {"center_floor_m": [4.54, 3.55], "size_m": [0.50, 0.86]},
            "rug": {"center_floor_m": [2.55, 1.05], "size_m": [2.45, 1.50]},
            "chair": {"center_floor_m": [3.58, 2.32]},
            "plant": {"center_floor_m": [1.68, 3.58]},
            "suitcase": {"center_floor_m": [1.62, 1.24]},
            "door": {"wall": "right", "opening_y_m": [0.55, 1.50], "height_m": 2.02,
                     "hinge_floor_m": [ROOM_W - 0.015, 1.50]},
            "window": {"wall": "left", "opening_x_m": [1.95, 3.15], "sill_m": 1.08, "top_m": 1.98},
        }
        door_wall = "right"
        door_open = [0.55, 1.50]
    elif room_id == "bedroom_2":
        exit_dest_id = "landing"
        exit_dest_label = "the upper landing"
        search_logical = {}
        extra_doors = []
        exit_floor = (0.82, 3.55)
        search_floor = {
            "jordan_dresser": (1.86, 3.40),
            "jordan_costume_trunk": (3.44, 1.52),
            "bedroom_2_mirror": (2.46, 3.40),
        }
        spawn_floor = (2.25, 0.68)
        door_wall = "left"
        door_open = [0.55, 1.50]
        arm_pts = [fl(*local(0.98, 1.20, -1.80, dx, dy))
                   for dx, dy in ((-0.43, -0.43), (0.43, -0.43), (0.43, 0.39), (-0.43, 0.39))]
        colliders = [
            {"name": "Bed", "polygon": _rect_pts(2.94, 1.84, 4.02, 3.99)},
            {"name": "Trunk", "polygon": _rect_pts(3.00, 1.46, 3.88, 1.86)},
            {"name": "Dresser", "polygon": _rect_pts(1.64, 3.50, 2.70, 4.00)},
            {"name": "Armchair", "polygon": arm_pts},
            {"name": "SideTable", "polygon": _rect_pts(1.08, 0.24, 1.56, 0.72)},
            {"name": "FloorLamp", "polygon": _rect_pts(0.24, 1.62, 0.60, 1.98)},
            {"name": "Desk", "polygon": _rect_pts(4.05, 0.40, 4.80, 1.68)},
            {"name": "Chair", "polygon": _rect_pts(3.36, 0.75, 3.86, 1.29)},
            {"name": "Bookshelf", "polygon": _rect_pts(4.45, 2.00, 4.80, 3.06)},
            {"name": "CostumeRack", "polygon": _rect_pts(4.20, 3.06, 4.80, 4.00)},
            {"name": "Plant", "polygon": _rect_pts(4.17, 0.01, 4.55, 0.39)},
            {"name": "DoorLeaf", "polygon": [
                fl(*_jordan_leaf_point(0.04, -0.03)), fl(*_jordan_leaf_point(0.92, -0.03)),
                fl(*_jordan_leaf_point(0.92, 0.03)), fl(*_jordan_leaf_point(0.04, 0.03)),
            ]},
        ]
        objects = {
            "bed": {"center_floor_m": [3.48, 2.90], "size_m": [1.06, 2.16]},
            "trunk": {"center_floor_m": [3.44, 1.70], "size_m": [0.82, 0.44]},
            "dresser": {"center_floor_m": [2.17, 3.76], "size_m": [1.02, 0.46]},
            "mirror": {"wall": "left", "center_m": [2.17, 3.97], "z_range_m": [1.14, 2.04]},
            "rug": {"center_floor_m": [2.69, 0.83], "size_m": [2.22, 1.26]},
            "armchair": {"center_floor_m": [0.98, 1.20], "yaw_rad": -1.80},
            "side_table": {"center_floor_m": [1.32, 0.48]},
            "floor_lamp": {"center_floor_m": [0.42, 1.80]},
            "desk": {"center_floor_m": [4.43, 1.04], "size_m": [0.74, 1.24]},
            "chair": {"center_floor_m": [3.60, 1.02]},
            "bookshelf": {"center_floor_m": [4.63, 2.53], "size_m": [0.34, 1.02]},
            "costume_rack": {"center_floor_m": [4.42, 3.55], "size_m": [0.44, 0.94]},
            "plant": {"center_floor_m": [4.36, 0.21]},
            "door": {"wall": "left", "opening_x_m": [0.55, 1.50], "height_m": 2.02,
                     "hinge_floor_m": [1.485, 3.985]},
            "window": {"wall": "left", "opening_x_m": [3.05, 4.00], "sill_m": 1.25, "top_m": 2.02},
        }
    elif room_id == "bedroom_3":
        exit_dest_id = "landing"
        exit_dest_label = "the upper landing"
        search_logical = {}
        extra_doors = []
        exit_floor = (4.70, 1.00)
        search_floor = {
            "sam_nightstand": (1.96, 3.62),
            "bedroom_3_desk": (4.32, 2.05),
        }
        spawn_floor = (2.55, 0.95)
        door_wall = "right"
        door_open = [0.55, 1.50]
        colliders = [
            {"name": "Bed", "polygon": _rect_pts(0.46, 1.81, 1.58, 4.00)},
            {"name": "Nightstand", "polygon": _rect_pts(1.70, 3.44, 2.22, 3.98)},
            {"name": "Bookshelf", "polygon": _rect_pts(3.10, 3.60, 4.24, 4.00)},
            {"name": "MiniFridge", "polygon": _rect_pts(4.21, 3.30, 4.80, 3.90)},
            {"name": "Desk", "polygon": _rect_pts(4.02, 1.68, 4.80, 3.24)},
            {"name": "Chair", "polygon": _rect_pts(3.32, 2.58, 3.92, 3.18)},
            {"name": "Plant", "polygon": _rect_pts(0.08, 3.46, 0.46, 3.86)},
            {"name": "Backpack", "polygon": _rot_rect_pts(1.80, 1.44, 0.34, 0.24, 0.25)},
            {"name": "DoorLeaf", "polygon": [
                fl(*_leaf_point(0.04, -0.03)), fl(*_leaf_point(0.92, -0.03)),
                fl(*_leaf_point(0.92, 0.03)), fl(*_leaf_point(0.04, 0.03)),
            ]},
        ]
        objects = {
            "bed": {"center_floor_m": [1.02, 2.89], "size_m": [1.06, 2.12]},
            "nightstand": {"center_floor_m": [1.96, 3.70], "size_m": [0.52, 0.50]},
            "bookshelf": {"center_floor_m": [3.66, 3.80], "size_m": [1.06, 0.36]},
            "mini_fridge": {"center_floor_m": [4.53, 3.60], "size_m": [0.50, 0.48]},
            "rug": {"center_floor_m": [2.43, 0.94], "size_m": [2.34, 1.36]},
            "desk": {"center_floor_m": [4.42, 2.45], "size_m": [0.76, 1.50]},
            "chair": {"center_floor_m": [3.62, 2.88]},
            "plant": {"center_floor_m": [0.27, 3.66]},
            "backpack": {"center_floor_m": [1.80, 1.44]},
            "door": {"wall": "right", "opening_y_m": [0.55, 1.50], "height_m": 2.02,
                     "hinge_floor_m": [ROOM_W - 0.015, 1.50]},
            "window": {"wall": "left", "opening_x_m": [1.68, 2.74], "sill_m": 1.10, "top_m": 2.00},
            "posters": {"wall": "right", "center_y_m": [2.14, 2.82], "z_range_m": [1.43, 1.99]},
        }
    elif room_id == "lobby":
        exit_dest_id = "campus"
        exit_dest_label = "the campus"
        exit_floor = (4.66, 2.00)                 # front double glass doors (right wall)
        corridor_floor = (1.095, 3.55)            # interior door to the corridor (left wall)
        extra_doors = [{
            "node": "DoorToCorridor", "dest_id": "hallway", "dest_label": "the corridor",
            "pos_floor_m": list(corridor_floor), "pos_logical": fl(*corridor_floor),
        }]
        search_floor = {"dorm_entrance": (4.66, 0.59)}
        search_logical = {"dorm_entrance": [158.0, 84.0]}
        spawn_floor = (2.00, 1.30)
        door_wall = "right"
        door_open = [1.10, 2.90]
        colliders = [
            {"name": "ReceptionDesk", "polygon": _rect_pts(2.02, 3.34, 3.68, 4.00)},
            {"name": "Bench", "polygon": _rect_pts(4.34, 0.06, 4.80, 1.06)},
            {"name": "Clock", "polygon": _rect_pts(4.34, 3.28, 4.80, 3.86)},
            {"name": "Plant", "polygon": _rect_pts(0.34, 0.34, 0.84, 0.84)},
        ]
        objects = {
            "reception_desk": {"center_floor_m": [2.85, 3.665], "size_m": [1.64, 0.64]},
            "key_rack": {"wall": "left", "center_m": [2.85, 3.97], "z_range_m": [1.18, 2.02]},
            "bench": {"center_floor_m": [4.58, 0.56], "size_m": [0.42, 0.92]},
            "grandfather_clock": {"center_floor_m": [4.60, 3.56], "size_m": [0.44, 0.52]},
            "plant": {"center_floor_m": [0.59, 0.59]},
            "noticeboard": {"wall": "right", "center_m": [4.79, 0.58], "z_range_m": [1.12, 1.92]},
            "runner": {"center_floor_m": [1.97, 2.00], "size_m": [3.46, 1.20]},
            "entry_checker": {"center_floor_m": [4.14, 2.00], "size_m": [0.88, 1.96]},
            "corridor_door": {"wall": "left", "opening_x_m": [0.62, 1.57], "height_m": 2.02, "closed": True},
            "front_double_doors": {"wall": "right", "opening_y_m": [1.10, 2.90], "height_m": 1.99,
                                   "glass": True, "exit_sign": True},
        }
    elif room_id == "hallway":
        mid_y = ROOM_D * 0.5
        trig_y = ROOM_D - HALL_TRIGGER_DEPTH
        exit_dest_id = "lobby"
        exit_dest_label = "the lobby"
        exit_floor = (DOOR_XS[0], trig_y)
        extra_doors = []
        for k, (node, dest, label, _txt) in enumerate(HALL_BACK_DOORS[1:]):
            f = (DOOR_XS[k + 1], trig_y)
            extra_doors.append({"node": node, "dest_id": dest, "dest_label": label,
                                "pos_floor_m": [round(f[0], 3), round(f[1], 3)], "pos_logical": fl(*f)})
        for node, dest, label, _txt, yc in HALL_RIGHT_DOORS:
            f = (ROOM_W - HALL_SIDE_TRIGGER_DEPTH, yc)
            extra_doors.append({"node": node, "dest_id": dest, "dest_label": label,
                                "pos_floor_m": [round(f[0], 3), round(f[1], 3)], "pos_logical": fl(*f)})
        f = HALL_LANDING_SPOT
        extra_doors.append({"node": "DoorToLanding", "dest_id": "landing", "dest_label": "the upper landing",
                            "pos_floor_m": [round(f[0], 3), round(f[1], 3)], "pos_logical": fl(*f)})
        search_floor = {
            "hall_board": (HALL_NB_CX, ROOM_D - 0.78),
            "hallway_vending": (VENDING_CX, ROOM_D - 0.78),
        }
        search_logical = {}
        spawn_floor = (VENDING_CX, mid_y - 0.05)
        door_wall = "left"
        door_open = [round(DOOR_XS[0] - 0.50, 3), round(DOOR_XS[0] + 0.50, 3)]
        colliders = [
            {"name": "VendingMachine", "polygon": _rect_pts(VENDING_CX - 0.47, ROOM_D - 0.68,
                                                            VENDING_CX + 0.47, ROOM_D - 0.02)},
            {"name": "HallBench", "polygon": _rect_pts(ROOM_W - 0.44, HALL_BENCH_CY - 0.41,
                                                       ROOM_W - 0.08, HALL_BENCH_CY + 0.41)},
        ]
        objects = {
            "back_wall_doors": {"wall": "left", "x_m": [round(x, 3) for x in DOOR_XS],
                                "labels": [d[3] for d in HALL_BACK_DOORS]},
            "end_wall_doors": {"wall": "right", "y_m": [d[4] for d in HALL_RIGHT_DOORS],
                               "labels": [d[3] for d in HALL_RIGHT_DOORS]},
            "vending_machine": {"center_floor_m": [VENDING_CX, round(ROOM_D - 0.35, 3)],
                                "size_m": [0.92, 0.66]},
            "noticeboard": {"wall": "left", "center_m": [HALL_NB_CX, round(ROOM_D - 0.03, 3)],
                            "z_range_m": list(HALL_NB_Z)},
            "radiator": {"wall": "left", "center_m": [HALL_NB_CX, round(ROOM_D - 0.11, 3)],
                         "size_m": [0.76, 0.14]},
            "bench": {"center_floor_m": [round(ROOM_W - 0.27, 3), HALL_BENCH_CY], "size_m": [0.34, 0.78]},
            "staircase": {"center_floor_m": [round(ROOM_W - 0.48, 3), 0.74], "size_m": [0.88, 1.38]},
            "paintings": {"wall": "left", "center_x_m": [2.35, 4.45], "z_center_m": [1.62, 1.60]},
            "plants": {"floor_m": [[0.42, 3.55], [9.86, 3.62]]},
            "runner": {"center_floor_m": [round((0.16 + ROOM_W - 0.86) * 0.5, 3), mid_y],
                       "size_m": [round(ROOM_W - 1.02, 3), 0.72]},
            "pendants": {"x_m": list(HALL_PENDANT_XS), "y_m": mid_y},
            "presence_spots_logical": [fl(2.4, mid_y - 0.05), fl(4.6, mid_y - 0.05), fl(8.2, mid_y - 0.05)],
        }
    elif room_id == "landing":
        mid_y = ROOM_D * 0.5
        trig_y = ROOM_D - LANDING_TRIGGER_DEPTH
        exit_dest_id = "hallway"
        exit_dest_label = "the hallway"
        exit_floor = LANDING_EXIT_SPOT
        extra_doors = []
        for k, (node, dest, label, _txt) in enumerate(LANDING_DOORS):
            f = (LANDING_DOOR_XS[k], trig_y)
            extra_doors.append({"node": node, "dest_id": dest, "dest_label": label,
                                "pos_floor_m": [round(f[0], 3), round(f[1], 3)], "pos_logical": fl(*f)})
        search_floor = {
            "hallway_stairs": LANDING_STAIR_SEARCH,
        }
        search_logical = {}
        spawn_floor = (10.20, mid_y - 0.40)
        door_wall = "right"
        door_open = [round(LANDING_STAIR_DOOR_Y - 0.50, 3), round(LANDING_STAIR_DOOR_Y + 0.50, 3)]
        colliders = [
            {"name": "WindowSeat", "polygon": _rect_pts(ROOM_W - 0.46, LANDING_BENCH_CY - 0.44,
                                                         ROOM_W - 0.04, LANDING_BENCH_CY + 0.44)},
        ]
        objects = {
            "back_wall_doors": {"wall": "left", "x_m": [round(x, 3) for x in LANDING_DOOR_XS],
                                "labels": [d[3] for d in LANDING_DOORS]},
            "end_wall_doors": {"wall": "right", "y_m": [LANDING_STAIR_DOOR_Y], "labels": ["STAIRS"]},
            "window": {"wall": "right", "center_m": [round(ROOM_W - 0.03, 3), LANDING_WINDOW_Y],
                       "z_range_m": [1.10, 2.06]},
            "bench": {"center_floor_m": [round(ROOM_W - 0.27, 3), LANDING_BENCH_CY], "size_m": [0.34, 0.84]},
            "paintings": {"wall": "left", "center_x_m": [2.30, 4.30, 6.30, 8.30, 10.30],
                          "z_center_m": [1.60, 1.62, 1.60, 1.62, 1.60]},
            "plants": {"floor_m": [[0.46, 3.74], [round(ROOM_W - 0.46, 3), round(ROOM_D - 0.46, 3)]]},
            "runner": {"center_floor_m": [round((0.16 + ROOM_W - 0.86) * 0.5, 3), mid_y],
                       "size_m": [round(ROOM_W - 1.02, 3), 0.72]},
            "pendants": {"x_m": list(LANDING_PENDANT_XS), "y_m": mid_y},
        }
    else:
        raise SystemExit(f"no layout for room {room_id}")
    wall_centre = fl(ROOM_W * 0.5, ROOM_D * 0.5)
    out = {
        "room_id": room_id,
        "display_name": {"bedroom_1": "Alex's Room", "bedroom_2": "Jordan's Room",
                         "bedroom_3": "Sam's Room",
                         "lobby": "Crestwood Hall Lobby", "hallway": "Hallway"}.get(room_id, room_id),
        "camera": {"az_deg": 45.0, "el_deg": round(EL_DEG, 4), "ortho_width_m": round(ORTHO_W_M, 4)},
        "plate": {
            "width": PLATE_W, "height": PLATE_H, "logical_w": LOG_W, "logical_h": LOG_H,
            "px_per_m": round(PX_M, 4), "cx": round(CX, 4), "cy": round(CY, 4),
            "unit": UNIT,
            "floor_corners_logical": [fl(0, 0), fl(ROOM_W, 0), fl(ROOM_W, ROOM_D), fl(0, ROOM_D)],
            "room_center_logical": wall_centre,
        },
        "metres": {"w": ROOM_W, "d": ROOM_D, "wall_height": HALL_H if room_id in ("hallway", "landing") else WALL_H},
        "exit": {
            "node": "ExitDoor", "dest_id": exit_dest_id, "dest_label": exit_dest_label,
            "pos_floor_m": [round(float(v), 3) for v in exit_floor],
            "pos_logical": fl(*exit_floor),
            "door_wall": door_wall, "wall_opening_m": [round(float(v), 3) for v in door_open],
        },
        "extra_doors": extra_doors,
        "search_points": {
            pid: {"pos_floor_m": [round(float(xy[0]), 3), round(float(xy[1]), 3)],
                  "pos_logical": search_logical.get(pid, fl(*xy))}
            for pid, xy in search_floor.items()
        },
        "spawn": {"pos_floor_m": [round(float(spawn_floor[0]), 3), round(float(spawn_floor[1]), 3)],
                  "pos_logical": fl(*spawn_floor)},
        "objects": objects,
        "colliders": colliders,
        "walls": _wall_segments(),
    }
    return out


def write_layout(room_id: str) -> None:
    LAYOUT_DIR.mkdir(parents=True, exist_ok=True)
    data = compute_layout(room_id)
    path = LAYOUT_DIR / f"{room_id}.json"
    path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print("LAYOUT", path, flush=True)
    print("  spawn logical", data["spawn"]["pos_logical"],
          "exit logical", data["exit"]["pos_logical"], flush=True)
    for pid, sp in data["search_points"].items():
        print("  search", pid, sp["pos_logical"], flush=True)


# --------------------------------------------------------------------------- main
BUILDERS = {"bedroom_1": build_bedroom_1, "bedroom_2": build_bedroom_2, "bedroom_3": build_bedroom_3,
            "lobby": build_lobby, "hallway": build_hallway, "landing": build_landing}


def build_scene(room_id: str, night: bool):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()
    BUILDERS[room_id](night)
    setup_lights(night, room_id)


def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    room = args[0] if args else "bedroom_1"
    mode = args[1] if len(args) > 1 else "draft"
    configure_frame(room)
    TMP.mkdir(parents=True, exist_ok=True)
    write_layout(room)

    if mode == "layout":
        print("LAYOUT_ONLY_DONE", room, flush=True)
        return
    if mode == "draft":
        day_res = (720, 600)
        over_res = (720, 600)
        samples_day, samples_night, samples_over = 8, 8, 8
    else:
        day_res = (1440, 1200)
        over_res = (1080, 900)
        samples_day, samples_night, samples_over = 48, 40, 24
    if room == "hallway":
        over_res = (1020, 340) if mode == "draft" else (1360, 400)
    if room == "landing":
        over_res = (1020, 380) if mode == "draft" else (1360, 460)

    only_arg = args[2] if len(args) > 2 and args[2] else "day,night,overhead"
    only = {v.strip() for v in only_arg.split(",") if v.strip()}
    if "day" in only:
        build_scene(room, False)
        setup_camera_iso()
        render_to(str(TMP / f"raw_{room}_day_{mode}.png"), day_res[0], day_res[1], samples_day)
    if "night" in only:
        build_scene(room, True)
        setup_camera_iso()
        render_to(str(TMP / f"raw_{room}_night_{mode}.png"), day_res[0], day_res[1], samples_night)
    if "overhead" in only:
        build_scene(room, False)
        setup_camera_overhead()
        render_to(str(TMP / f"raw_{room}_overhead_{mode}.png"), over_res[0], over_res[1], samples_over)

    print("ROOM_FACTORY_DONE", room, mode, sorted(only), flush=True)


if __name__ == "__main__":
    main()
