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
ROOM_W, ROOM_D = 4.8, 4.0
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


def setup_lights(night: bool):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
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
    cam_d.ortho_scale = 5.9
    cam_d.clip_start = 0.1
    cam_d.clip_end = 100.0
    cam = bpy.data.objects.new("CamTop", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = (ROOM_W * 0.5, ROOM_D * 0.5, 12.0)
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
    else:
        raise SystemExit(f"no layout for room {room_id}")
    wall_centre = fl(ROOM_W * 0.5, ROOM_D * 0.5)
    out = {
        "room_id": room_id,
        "display_name": "Alex's Room" if room_id == "bedroom_1" else room_id,
        "camera": {"az_deg": 45.0, "el_deg": round(EL_DEG, 4), "ortho_width_m": round(ORTHO_W_M, 4)},
        "plate": {
            "width": PLATE_W, "height": PLATE_H, "logical_w": LOG_W, "logical_h": LOG_H,
            "px_per_m": round(PX_M, 4), "cx": round(CX, 4), "cy": round(CY, 4),
            "unit": UNIT,
            "floor_corners_logical": [fl(0, 0), fl(ROOM_W, 0), fl(ROOM_W, ROOM_D), fl(0, ROOM_D)],
            "room_center_logical": wall_centre,
        },
        "metres": {"w": ROOM_W, "d": ROOM_D, "wall_height": WALL_H},
        "exit": {
            "node": "ExitDoor", "dest_id": "dorm", "dest_label": "the hallway",
            "pos_floor_m": list(exit_floor), "pos_logical": fl(*exit_floor),
            "door_wall": "right", "opening_y_m": [0.55, 1.50],
        },
        "search_points": {
            pid: {"pos_floor_m": list(xy), "pos_logical": fl(*xy)}
            for pid, xy in search_floor.items()
        },
        "spawn": {"pos_floor_m": list(spawn_floor), "pos_logical": fl(*spawn_floor)},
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
BUILDERS = {"bedroom_1": build_bedroom_1}


def build_scene(room_id: str, night: bool):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()
    BUILDERS[room_id](night)
    setup_lights(night)


def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    room = args[0] if args else "bedroom_1"
    mode = args[1] if len(args) > 1 else "draft"
    TMP.mkdir(parents=True, exist_ok=True)
    write_layout(room)

    if mode == "draft":
        day_res = (720, 600)
        over_res = (720, 600)
        samples_day, samples_night, samples_over = 8, 8, 8
    else:
        day_res = (1440, 1200)
        over_res = (1080, 900)
        samples_day, samples_night, samples_over = 48, 40, 24

    build_scene(room, False)
    setup_camera_iso()
    render_to(str(TMP / f"raw_{room}_day_{mode}.png"), day_res[0], day_res[1], samples_day)

    build_scene(room, True)
    setup_camera_iso()
    render_to(str(TMP / f"raw_{room}_night_{mode}.png"), day_res[0], day_res[1], samples_night)

    build_scene(room, False)
    setup_camera_overhead()
    render_to(str(TMP / f"raw_{room}_overhead_{mode}.png"), over_res[0], over_res[1], samples_over)

    print("ROOM_FACTORY_DONE", room, mode, flush=True)


if __name__ == "__main__":
    main()
