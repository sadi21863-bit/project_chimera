"""Project Chimera - low-poly world massing factory (Blender 5.3.1, headless).

Builds the whole 380 x 90 m world master plan as reproducible low-poly blockout
models: 8 building exterior massings, 3 district grounds, 1 Crestwood Hall
ground-floor cutaway interior, the composed world master, Workbench previews,
and docs/world-lowpoly/manifest.json.

Usage (always redirect Blender output to a log file):
    blender -b --factory-startup --python tools/blender/world_lowpoly_factory.py -- all [no-render]
    blender -b --factory-startup --python tools/blender/world_lowpoly_factory.py -- place <id> [no-render]
    blender -b --factory-startup --python tools/blender/world_lowpoly_factory.py -- master [no-render]

Coordinate convention (single source of truth: docs/world-map-plan.json)
-------------------------------------------------------------------------
World plan pixels (canvas 3800 x 900, origin top-left, y down), 10 px = 1 m:
    X_m = wx / 10.0
    Y_m = (900.0 - wy) / 10.0            (map top/north = +Y, south = -Y)
So the world spans X in [0, 380] m, Y in [0, 90] m, Z up in metres.

Districts (px rect [x0, y0, x1, y1]) in world metres:
    campus    X 0..140,   Y 0..90
    courtyard X 140..260, Y 0..90
    town      X 260..380, Y 0..90

Standalone place files use LOCAL frames; the master composes them in world metres:
  * Buildings: origin (0,0,0) = doorstep threshold on the ground. Front facade
    faces -Y (south), the massing extends into +Y. Relative to the door
    (door_px = [dx, dy], footprint_px = [fx, fy, fw, fh]):
        X in [-(dx - fx)/10, (fx + fw - dx)/10]
        Y in [((dy) - (fy + fh))/10, (dy - fy)/10]   i.e. (dy - wy)/10
        (depth = fh/10; lobby + police_station have a 1.2 m gap between door
        line and footprint south face which holds their entrance porch/steps)
    Master placement: object origin at (dx/10, (900 - dy)/10, 0).
  * Grounds: origin (0,0,0) at the district's south-west map corner (plan
    bottom-left). Local X = X_world - x0_m in [0, width_m], local Y = Y_world in
    [0, 90]. Master offsets: campus (0,0), courtyard (140,0), town (260,0).
    Seam gates are walls/hedges/pillars at the EXACT seam opening Y ranges:
    campus/courtyard at X=140 m, Y 36.8..53.2 (plan y 368..532);
    courtyard/town at X=260 m, Y 31.0..47.0 (plan y 430..590).
  * Interior (crestwood_hall_interior): origin at the Crestwood Hall plan
    south-west corner, metres straight from docs/crestwood_layout.json (32 x 18
    m, north = +Y). Standalone only - the cutaway is not placed in the outdoor
    master (Crestwood Hall's exterior is placed there as building `lobby`).

Previews: orthographic 3/4 camera matching docs/art-style-contract.md
(az 45 deg, el 35.264 deg, i.e. camera offset direction (1,-1,1)/sqrt(3),
screen_x = (x+y)/sqrt(2), screen_y = (-x+y+2z)/sqrt(6)).  World overview uses
az 30 / el 30 so the 380 x 90 m canvas fills a 2000 x 760 frame.  Rendered with
BLENDER_WORKBENCH (STUDIO light `paint.sl`, MATERIAL color, shadows, cavity) on
a dark #1a1816 studio background.

All geometry is generated from the checked-in Palettes / plan JSON; random
placement (tree jitter etc.) uses fixed seeds, so `-- all` regenerates
deterministically.  Low-poly budget: buildings 1,000..5,000 tris (hard max
8,000), grounds < 20,000 tris each, master < 100,000 tris total.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from datetime import date
from pathlib import Path

import bpy
import bmesh

ROOT = Path(__file__).resolve().parents[2]
PLAN_PATH = ROOT / "docs" / "world-map-plan.json"
LAYOUT_PATH = ROOT / "docs" / "crestwood_layout.json"
OUT_WORLD = ROOT / "godot" / "assets" / "3d" / "lowpoly_world"
OUT_PLACES = OUT_WORLD / "places"
OUT_PREVIEWS = ROOT / "docs" / "world-lowpoly" / "previews"
MANIFEST_PATH = ROOT / "docs" / "world-lowpoly" / "manifest.json"

EL_ISO = math.degrees(math.atan(1.0 / math.sqrt(2.0)))  # 35.264389682754654
AZ_ISO = 45.0

# --------------------------------------------------------------------------- palette
# Locked art-style-contract anchors + low-poly blockout tints.
PALETTE = {
    # void / base
    "void": "#1a1816", "plinth": "#211e1b", "earth": "#2b2621", "charcoal": "#34312d", "leg": "#2f2a24",
    # brick / masonry
    "brick": "#9a5240", "brick_dark": "#7c4234", "brick_light": "#b06a52", "brick_warm": "#a85c45",
    "brick_red": "#8c4638",
    # stone / cream (art contract cream #ded4bc)
    "cream": "#ded4bc", "cream_dark": "#c9bda2", "stone": "#c6ba9f", "stone_light": "#e7dfcc",
    "stone_dark": "#998e79", "pale_stone": "#d8d0c0", "hospital_stone": "#cfcabd",
    "hospital_dark": "#aaa696",
    # timber
    "wood": "#a87b56", "wood_light": "#c49a6c", "wood_dark": "#6e4d38", "wood_deep": "#4a3326",
    "timber": "#3f2f26", "timber_dark": "#2e231d",
    # roofs
    "slate": "#56646f", "slate_dark": "#3a454f", "slate_light": "#74838f",
    "roof_teal": "#3e7270", "teal": "#4e7470", "teal_light": "#6f948c", "teal_dark": "#30585e",
    "patina": "#4b7d78", "teal_sign": "#3f9691",
    # metals / accents
    "brass": "#c4a460", "brass_dark": "#9a7d45", "amber": "#d99a4e", "copper": "#b87333",
    "iron": "#2b2e33", "steel": "#7b858c", "steel_dark": "#4f585f",
    # glass / glows (bright diffuse colours so Workbench reads them)
    "glass": "#31434f", "glass_dark": "#24333d", "glass_cool": "#86b6c0", "glass_sky": "#a7cfd6",
    "glass_warm": "#f5c874", "glass_warm_dim": "#cf9f5c", "glass_teal": "#4f8f92",
    "lamp_amber": "#ffd27a", "lamp_blue": "#4f93e6", "lamp_teal": "#6fd0c8", "lamp_red": "#e04c40",
    "beacon": "#ff5a4a",
    # accents (crimson #8f3b3f, navy #3b5266)
    "crimson": "#8f3b3f", "crimson_dark": "#6e2d31", "red": "#a6584c", "maroon": "#703238", "red_dark": "#7c3e38",
    "cab_cream": "#cfc3a8",
    "navy": "#3b5266", "blue": "#5a7f9c", "pale_blue": "#a9c0c8",
    # planting
    "grass": "#587e58", "grass_dark": "#4a6c50", "grass_light": "#648a62", "grass_gold": "#808d58",
    "leaf": "#4f7f50", "leaf_dark": "#3c6446", "leaf_light": "#6a9660",
    "leaf_gold": "#c3943f", "leaf_amber": "#c7783a", "leaf_rust": "#a8513a", "leaf_olive": "#8a9150",
    "hedge": "#3f6648", "hedge_light": "#557f58", "ivy": "#4a7a4c",
    "soil": "#4a3a2e", "flower_red": "#c2544a", "flower_gold": "#e0b04e", "flower_cream": "#efe6cf",
    "flower_teal": "#5f9a94", "flower_lilac": "#9a83b0",
    # paving
    "path": "#b5aa91", "path_light": "#ccbFA5", "path_dark": "#8f8572",
    "paving": "#a79d88", "paving_dark": "#7e7565",
    "cobble": "#6b655f", "cobble_dark": "#57524d", "cobble_light": "#7e776e",
    # harbour
    "water": "#3f6b78", "water_light": "#568994", "water_dark": "#2f5360", "quay": "#6d665c",
    # interior floors / furniture (art contract 4.2)
    "daniel_floor": "#70573f", "alex_floor": "#b58a63", "jordan_floor": "#8f6a4c",
    "sam_floor": "#858a8a", "riley_floor": "#cfd2cb", "casey_floor": "#b78c5c",
    "morgan_floor": "#a07c5a", "kitchen_floor": "#cfc3a8", "bath_floor": "#cfd6d4",
    "sage": "#808e85", "white": "#ece7db", "paper": "#eae2ce", "cork": "#8a6244",
    "mustard": "#b8924a", "ink": "#1c1a18", "ink_dark": "#26221f", "olive": "#6f7a4d",
    # extra interior furniture
    "sofa_teal": "#4e7470", "sofa_sage": "#808e85", "blanket_crimson": "#8f3b3f",
    "blanket_charcoal": "#4f5357", "pale_mint": "#7fa6a0", "shower_teal": "#6f948c",
}
PALETTE["path_light"] = "#ccbfa5"  # normalise typo-proof literal

# Emissive strength in Principled BSDF (glTF/EEVEE); Workbench uses diffuse colour.
EMISSIVE = {
    "glass_warm": 1.4, "glass_warm_dim": 0.5, "lamp_amber": 2.5, "lamp_blue": 2.2,
    "lamp_teal": 2.0, "lamp_red": 2.2, "beacon": 3.0, "glass_cool": 0.25,
}
METALLIC = {"brass": 0.7, "brass_dark": 0.6, "copper": 0.6, "steel": 0.5, "steel_dark": 0.4, "iron": 0.3}
ROUGH = {"brass": 0.35, "brass_dark": 0.4, "copper": 0.4, "steel": 0.4, "glass": 0.2, "glass_cool": 0.15,
         "glass_sky": 0.15, "glass_warm": 0.3, "glass_warm_dim": 0.3, "glass_teal": 0.2, "water": 0.25,
         "lamp_amber": 0.3, "lamp_blue": 0.3, "lamp_teal": 0.3, "beacon": 0.3}


def lin_rgb(hexs: str):
    h = hexs.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def sRGB_lum(hexs: str) -> float:
    h = hexs.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


# --------------------------------------------------------------------------- blender state
_mats: dict = {}
_active_col = None
_origin = (0.0, 0.0)


def reset_scene():
    global _mats, _active_col, _origin
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats = {}
    _active_col = None
    _origin = (0.0, 0.0)


def set_origin(ox: float, oy: float):
    global _origin
    _origin = (float(ox), float(oy))


def new_collection(name: str):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def set_collection(col):
    global _active_col
    _active_col = col


def ensure_mat(key: str):
    if key in _mats:
        return _mats[key]
    if key not in PALETTE:
        raise KeyError(f"unknown palette key: {key}")
    m = bpy.data.materials.new("pal_" + key)
    rgb = lin_rgb(PALETTE[key])
    m.diffuse_color = (rgb[0], rgb[1], rgb[2], 1.0)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = getattr(m, "node_tree", None)
    if nt is not None:
        bsdf = nt.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
            bsdf.inputs["Roughness"].default_value = ROUGH.get(key, 0.82)
            bsdf.inputs["Metallic"].default_value = METALLIC.get(key, 0.0)
            emit = EMISSIVE.get(key, 0.0)
            if emit > 0:
                bsdf.inputs["Emission Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
                bsdf.inputs["Emission Strength"].default_value = emit
    _mats[key] = m
    return m


def _mesh_obj(name: str, verts, faces, mat_key: str):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(ensure_mat(mat_key))
    for p in mesh.polygons:
        p.use_smooth = False
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (_origin[0], _origin[1], 0.0)
    _active_col.objects.link(obj)
    return obj


# --------------------------------------------------------------------------- mesh helpers
def box(name, cx, cy, z0, sx, sy, sz, mat, rot=0.0):
    """Axis-aligned (or Z-rotated) box; z0 is the bottom, sz the height."""
    hx, hy = sx / 2.0, sy / 2.0
    c, s = math.cos(rot), math.sin(rot)
    verts = []
    for z in (z0, z0 + sz):
        for dx, dy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
            verts.append((cx + dx * c - dy * s, cy + dx * s + dy * c, z))
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return _mesh_obj(name, verts, faces, mat)


def boxm(name, x0, y0, x1, y1, z0, z1, mat):
    xa, xb = (x0, x1) if x0 <= x1 else (x1, x0)
    ya, yb = (y0, y1) if y0 <= y1 else (y1, y0)
    za, zb = (z0, z1) if z0 <= z1 else (z1, z0)
    return box(name, (xa + xb) / 2.0, (ya + yb) / 2.0, za, xb - xa, yb - ya, zb - za, mat)


def slab_face(name, face, plane, u, w_u, v, w_v, out0, out1, mat):
    """Box hugging a facade. `plane` = wall coordinate; `out` grows outward."""
    ua, ub = u - w_u / 2.0, u + w_u / 2.0
    if face == "S":
        return boxm(name, ua, plane - out1, ub, plane - out0, v, v + w_v, mat)
    if face == "N":
        return boxm(name, ua, plane + out0, ub, plane + out1, v, v + w_v, mat)
    if face == "E":
        return boxm(name, plane + out0, ua, plane + out1, ub, v, v + w_v, mat)
    if face == "W":
        return boxm(name, plane - out1, ua, plane - out0, ub, v, v + w_v, mat)
    raise ValueError(face)


def _face_pt(face, plane, u, v, out):
    if face == "S":
        return (u, plane - out, v)
    if face == "N":
        return (u, plane + out, v)
    if face == "E":
        return (plane + out, u, v)
    if face == "W":
        return (plane - out, u, v)
    raise ValueError(face)


def extrude_face(name, face, plane, poly_uv, out0, out1, mat):
    n = len(poly_uv)
    verts = [_face_pt(face, plane, u, v, out0) for u, v in poly_uv] + \
            [_face_pt(face, plane, u, v, out1) for u, v in poly_uv]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return _mesh_obj(name, verts, faces, mat)


def extrude_poly(name, poly, axis, a0, a1, mat):
    """Extrude 2D polygon `poly` along axis. axis 'z':(x,y); 'x':(y,z); 'y':(x,z)."""
    def mp(p, q, a):
        if axis == "z":
            return (p, q, a)
        if axis == "x":
            return (a, p, q)
        return (p, a, q)

    n = len(poly)
    verts = [mp(p, q, a0) for p, q in poly] + [mp(p, q, a1) for p, q in poly]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return _mesh_obj(name, verts, faces, mat)


def poly_x(name, yz_poly, x0, x1, mat):
    return extrude_poly(name, yz_poly, "x", x0, x1, mat)


def poly_y(name, xz_poly, y0, y1, mat):
    return extrude_poly(name, xz_poly, "y", y0, y1, mat)


def poly_z(name, xy_poly, z0, z1, mat):
    return extrude_poly(name, xy_poly, "z", z0, z1, mat)


def gable_x(name, x0, x1, y0, y1, z_eave, rise, mat, ox=0.0, oy=0.0):
    """Gable roof, ridge along X, triangular ends face +/-X."""
    return poly_x(name, [(y0 - oy, z_eave), (y1 + oy, z_eave), ((y0 + y1) / 2.0, z_eave + rise)],
                  x0 - ox, x1 + ox, mat)


def gable_y(name, cx, width, y0, y1, z_eave, rise, mat, oy=0.0, oy0=None):
    """Gable roof, ridge along Y, triangular ends face -Y (front) and +Y."""
    return poly_y(name, [(cx - width / 2.0, z_eave), (cx + width / 2.0, z_eave), (cx, z_eave + rise)],
                  y0 - (oy if oy0 is None else oy0), y1 + oy, mat)


def frustum(name, x0, y0, x1, y1, z0, ix, iy, z1, mat):
    """Tapered block / mansard / hip mass: bottom rect, inset top rect."""
    b = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    t = [(x0 + ix, y0 + iy), (x1 - ix, y0 + iy), (x1 - ix, y1 - iy), (x0 + ix, y1 - iy)]
    verts = [(x, y, z0) for x, y in b] + [(x, y, z1) for x, y in t]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return _mesh_obj(name, verts, faces, mat)


def pyramid(name, cx, cy, z0, hx, hy, h, mat, rot=0.0):
    c, s = math.cos(rot), math.sin(rot)
    pts = []
    for dx, dy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
        pts.append((cx + dx * c - dy * s, cy + dx * s + dy * c, z0))
    pts.append((cx, cy, z0 + h))
    faces = [(0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    return _mesh_obj(name, pts, faces, mat)


def cylinder(name, cx, cy, z0, r, h, mat, segs=8, r_top=None, rot=0.0):
    rt = r if r_top is None else r_top
    base = []
    for i in range(segs):
        a = rot + 2.0 * math.pi * i / segs
        base.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    if rt <= 1e-6:
        verts = [(x, y, z0) for x, y in base] + [(cx, cy, z0 + h)]
        faces = [tuple(range(segs - 1, -1, -1))]
        for i in range(segs):
            j = (i + 1) % segs
            faces.append((i, j, segs))
        return _mesh_obj(name, verts, faces, mat)
    top = []
    for i in range(segs):
        a = rot + 2.0 * math.pi * i / segs
        top.append((cx + rt * math.cos(a), cy + rt * math.sin(a)))
    verts = [(x, y, z0) for x, y in base] + [(x, y, z0 + h) for x, y in top]
    faces = [tuple(range(segs - 1, -1, -1)), tuple(range(segs, 2 * segs))]
    for i in range(segs):
        j = (i + 1) % segs
        faces.append((i, j, segs + j, segs + i))
    return _mesh_obj(name, verts, faces, mat)


def lathe(name, cx, cy, profile, segs, mat, rot=0.0):
    """Revolve profile [(r, z), ...] (bottom -> top) around vertical axis at (cx, cy)."""
    prof = list(profile)
    bottom_apex = top_apex = None
    if prof[0][0] <= 1e-6:
        bottom_apex = (cx, cy, prof[0][1])
        prof = prof[1:]
    if prof[-1][0] <= 1e-6:
        top_apex = (cx, cy, prof[-1][1])
        prof = prof[:-1]
    verts = []
    for r, z in prof:
        for i in range(segs):
            a = rot + 2.0 * math.pi * i / segs
            verts.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
    nr = len(prof)
    faces = []
    for k in range(nr - 1):
        for i in range(segs):
            j = (i + 1) % segs
            faces.append((k * segs + i, k * segs + j, (k + 1) * segs + j, (k + 1) * segs + i))
    if bottom_apex is not None:
        ai = len(verts)
        verts.append(bottom_apex)
        for i in range(segs):
            j = (i + 1) % segs
            faces.append((ai, j, i))
    else:
        faces.append(tuple(range(segs - 1, -1, -1)))
    if top_apex is not None:
        ai = len(verts)
        verts.append(top_apex)
        base = (nr - 1) * segs
        for i in range(segs):
            j = (i + 1) % segs
            faces.append((ai, base + i, base + j))
    else:
        base = (nr - 1) * segs
        faces.append(tuple(range(base, base + segs)))
    return _mesh_obj(name, verts, faces, mat)


_ICO_CACHE: dict = {}


def _ico_unit(subdiv):
    if subdiv in _ICO_CACHE:
        return _ICO_CACHE[subdiv]
    t = (1.0 + math.sqrt(5.0)) / 2.0
    verts = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
             (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    l = math.sqrt(1.0 + t * t)
    verts = [tuple(v / l for v in p) for p in verts]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
             (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5),
             (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    if subdiv >= 2:
        cache = {}
        def mid(a, b):
            key = (a, b) if a < b else (b, a)
            if key not in cache:
                p = [(verts[a][k] + verts[b][k]) / 2.0 for k in range(3)]
                ln = math.sqrt(sum(v * v for v in p))
                verts.append(tuple(v / ln for v in p))
                cache[key] = len(verts) - 1
            return cache[key]
        nf = []
        for a, b, c in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = nf
    _ICO_CACHE[subdiv] = (verts, faces)
    return verts, faces


def ico(name, cx, cy, cz, rx, ry, rz, mat, subdiv=1, rot=0.0):
    verts, faces = _ico_unit(subdiv)
    c, s = math.cos(rot), math.sin(rot)
    out = []
    for x, y, z in verts:
        x2, y2 = x * rx, y * ry
        out.append((cx + x2 * c - y2 * s, cy + x2 * s + y2 * c, cz + z * rz))
    return _mesh_obj(name, out, faces, mat)


def ribbon(name, pts, width, z0, z1, mat):
    """Flat closed stone/lawn ribbon following a polyline with mitred joints."""
    n = len(pts)
    hw = width / 2.0
    offs = []
    for i in range(n):
        if i == 0:
            dx, dy = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
            L = math.hypot(dx, dy)
            offs.append((-dy / L * hw, dx / L * hw))
        elif i == n - 1:
            dx, dy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
            L = math.hypot(dx, dy)
            offs.append((-dy / L * hw, dx / L * hw))
        else:
            dx1, dy1 = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
            L1 = math.hypot(dx1, dy1)
            dx2, dy2 = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
            L2 = math.hypot(dx2, dy2)
            n1 = (-dy1 / L1, dx1 / L1)
            n2 = (-dy2 / L2, dx2 / L2)
            mx, my = n1[0] + n2[0], n1[1] + n2[1]
            ml = math.hypot(mx, my)
            if ml < 1e-4:
                offs.append((n1[0] * hw, n1[1] * hw))
            else:
                nx, ny = mx / ml, my / ml
                dot = nx * n1[0] + ny * n1[1]
                sc = min(1.0 / max(dot, 0.35), 1.9)
                offs.append((nx * hw * sc, ny * hw * sc))
    verts = []
    for (x, y), (ox, oy) in zip(pts, offs):
        verts += [(x + ox, y + oy, z1), (x - ox, y - oy, z1), (x - ox, y - oy, z0), (x + ox, y + oy, z0)]
    faces = []
    for i in range(n - 1):
        a, b = 4 * i, 4 * (i + 1)
        faces += [(a, a + 1, b + 1, b), (a + 1, a + 2, b + 2, b + 1),
                  (a + 2, a + 3, b + 3, b + 2), (a + 3, a, b, b + 3)]
    e = 4 * (n - 1)
    faces += [(0, 3, 2, 1), (e, e + 1, e + 2, e + 3)]
    return _mesh_obj(name, verts, faces, mat)


def stairs(name, cx, width, y_front, y_back, z_base, n_steps, rise, mat):
    """Stepped prism rising from y_front (low) to y_back (high), centred on x=cx."""
    run = (y_back - y_front) / n_steps
    poly = [(y_front, z_base)]
    for k in range(n_steps):
        y0 = y_front + k * run
        zt = z_base + (k + 1) * rise
        poly.append((y0, zt))
        poly.append((y0 + run, zt))
    poly.append((y_back, z_base))
    # last tread ends exactly at y_back, top already emitted; drop duplicate
    poly = poly[:-2] + [(y_back, z_base + n_steps * rise), (y_back, z_base)]
    return poly_x(name, poly, cx - width / 2.0, cx + width / 2.0, mat)


# --------------------------------------------------------------------------- facade details
def win_plain(name, face, plane, u, v0, w, h, glass="glass", sill=None, lintel=None, mull=None, out=0.0,
              bar=0.07):
    slab_face(name + "_glass", face, plane, u, w, v0, h, out, out + 0.05, glass)
    if sill:
        slab_face(name + "_sill", face, plane, u, w + 0.22, v0 - 0.06, 0.11, out, out + 0.16, sill)
    if lintel:
        slab_face(name + "_lintel", face, plane, u, w + 0.22, v0 + h, 0.13, out, out + 0.10, lintel)
    if mull:
        slab_face(name + "_mull", face, plane, u, bar, v0, h, out + 0.05, out + 0.095, mull)


def win_frame(name, face, plane, u, v0, w, h, glass="glass", frame="cream", out=0.0, mull_v=1, mull_h=0,
              sill=True, bar=0.12, sill_w=0.26, panels=False):
    """Framed window: glass + 4 frame bars + mullions + sill."""
    slab_face(name + "_glass", face, plane, u, w, v0, h, out, out + 0.05, glass)
    o1 = out + 0.12
    slab_face(name + "_fl", face, plane, u - w / 2.0 + bar / 2.0, bar, v0, h, out, o1, frame)
    slab_face(name + "_fr", face, plane, u + w / 2.0 - bar / 2.0, bar, v0, h, out, o1, frame)
    slab_face(name + "_ft", face, plane, u, w - 2 * bar, v0 + h - bar, bar, out, o1, frame)
    slab_face(name + "_fb", face, plane, u, w - 2 * bar, v0, bar, out, o1, frame)
    iw, ih = w - 2 * bar, h - 2 * bar
    for k in range(mull_v):
        mu = u - (iw / 2.0) + iw * (k + 1) / (mull_v + 1)
        slab_face(f"{name}_mv{k}", face, plane, mu, 0.07, v0 + bar, ih, out + 0.05, out + 0.105, frame)
    for k in range(mull_h):
        mv = v0 + bar + ih * (k + 1) / (mull_h + 1)
        slab_face(f"{name}_mh{k}", face, plane, u, iw, mv - 0.035, 0.07, out + 0.05, out + 0.105, frame)
    if sill:
        slab_face(name + "_sill", face, plane, u, w + sill_w, v0 - 0.07, 0.14, out, out + 0.22, frame)


def win_gothic(name, face, plane, u, v0, w, h, glass="glass_cool", frame="cream", out=0.0, mull=True,
               transom=False, border=0.16):
    """Pointed-arch window: pentagon outer stone frame + inner glass + mullion."""
    spring = v0 + h - w * 0.62
    inner = [(u - w / 2.0, v0), (u + w / 2.0, v0), (u + w / 2.0, spring), (u, v0 + h), (u - w / 2.0, spring)]
    outer = [(u - w / 2.0 - border, v0 - 0.05), (u + w / 2.0 + border, v0 - 0.05),
             (u + w / 2.0 + border, spring), (u, v0 + h + border * 1.1), (u - w / 2.0 - border, spring)]
    extrude_face(name + "_frame", face, plane, outer, out, out + 0.10, frame)
    extrude_face(name + "_glass", face, plane, inner, out, out + 0.14, glass)
    if mull:
        slab_face(name + "_mull", face, plane, u, 0.07, v0, spring - v0, out + 0.14, out + 0.19, frame)
    if transom:
        slab_face(name + "_transom", face, plane, u, w - 0.12, v0 + (spring - v0) * 0.58, 0.07,
                  out + 0.14, out + 0.185, frame)


def oculus(name, face, plane, u, vc, r, glass="glass_teal", frame="cream", out=0.0, segs=8, mull=False,
           rot=None):
    if rot is None:
        rot = math.pi / segs
    outer = [(u + r * 1.28 * math.cos(rot + 2 * math.pi * i / segs),
              vc + r * 1.28 * math.sin(rot + 2 * math.pi * i / segs)) for i in range(segs)]
    inner = [(u + r * math.cos(rot + 2 * math.pi * i / segs),
              vc + r * math.sin(rot + 2 * math.pi * i / segs)) for i in range(segs)]
    extrude_face(name + "_ring", face, plane, outer, out, out + 0.09, frame)
    extrude_face(name + "_glass", face, plane, inner, out, out + 0.13, glass)
    if mull:
        slab_face(name + "_mv", face, plane, u, 0.06, vc - r, 2 * r, out + 0.13, out + 0.17, frame)
        slab_face(name + "_mh", face, plane, u, r * 1.7, vc - 0.03, 0.06, out + 0.13, out + 0.17, frame)


def plaque(name, face, plane, u, vc, w, h, bg="ink_dark", letters="brass", n=7, out=0.0, ratio=0.46,
           block=0.62):
    """Low-poly sign plaque with abstract raised letter blocks (readable as signage)."""
    slab_face(name + "_bg", face, plane, u, w, vc - h / 2.0, h, out, out + 0.08, bg)
    pad = w * 0.065
    span = w - 2 * pad
    bw = (span / n) * block
    gap = (span - n * bw) / max(n - 1, 1)
    for i in range(n):
        cu = u - span / 2.0 + bw / 2.0 + i * (bw + gap)
        slab_face(f"{name}_c{i}", face, plane, cu, bw, vc - h * ratio / 2.0, h * ratio, out + 0.08, out + 0.13,
                  letters)


def gothic_poly(u0, u1, v0, spring, apex):
    return [(u0, v0), (u1, v0), (u1, spring), ((u0 + u1) / 2.0, apex), (u0, spring)]


# --------------------------------------------------------------------------- generic props
def tree_round(name, x, y, s=1.0, leaf="leaf", leaf2="leaf_light", z0=0.10, seed=0):
    rng = random.Random(seed)
    cylinder(name + "_trunk", x, y, z0, 0.20 * s, 2.3 * s, "wood_dark", 6, r_top=0.14 * s)
    a = rng.uniform(0, math.pi * 2)
    ico(name + "_c0", x, y, z0 + 3.3 * s, 1.55 * s, 1.45 * s, 1.35 * s, leaf, 1, a)
    ico(name + "_c1", x + 0.9 * s * math.cos(a), y + 0.9 * s * math.sin(a), z0 + 2.9 * s, 1.05 * s, 1.05 * s,
        0.95 * s, leaf2, 1, a + 0.6)
    ico(name + "_c2", x - 0.75 * s * math.sin(a), y + 0.75 * s * math.cos(a), z0 + 3.75 * s, 0.9 * s, 0.9 * s,
        0.8 * s, leaf, 1, a + 1.3)


def tree_cone(name, x, y, s=1.0, leaf="leaf_dark", leaf2="leaf", z0=0.10):
    cylinder(name + "_trunk", x, y, z0, 0.17 * s, 1.5 * s, "wood_dark", 6, r_top=0.11 * s)
    cylinder(name + "_t1", x, y, z0 + 1.1 * s, 1.35 * s, 1.9 * s, leaf, 7, r_top=0.05)
    cylinder(name + "_t2", x, y, z0 + 2.3 * s, 1.0 * s, 1.8 * s, leaf2, 7, r_top=0.0)
    cylinder(name + "_t3", x, y, z0 + 3.4 * s, 0.68 * s, 1.6 * s, leaf, 7, r_top=0.0)


def bush(name, x, y, s=1.0, mat="hedge", z0=0.12):
    ico(name, x, y, z0 + 0.45 * s, 0.62 * s, 0.58 * s, 0.5 * s, mat, 1)


def lamp_post(name, x, y, z0=0.10, h=3.7, rot=0.0, double=False, lantern="lamp_amber", iron="iron",
              body="steel_dark"):
    """Street/town lamp: plinth, tapered post, cross-arm and glass lantern(s)."""
    box(name + "_base", x, y, z0, 0.42, 0.42, 0.42, iron, rot)
    cylinder(name + "_post", x, y, z0 + 0.42, 0.085, h - 0.42, body, 6, r_top=0.06)
    cylinder(name + "_collar", x, y, z0 + 0.42, 0.14, 0.1, "brass" if lantern == "lamp_amber" else body, 6)
    if double:
        arm = 0.95
        box(name + "_arm", x, y, z0 + h - 0.35, arm, 0.08, 0.08, iron, rot)
        dirs = [(-arm / 2 + 0.05, 0.0), (arm / 2 - 0.05, 0.0)]
    else:
        dirs = [(0.0, 0.0)]
    for k, (dx, dy) in enumerate(dirs):
        lx = x + dx * math.cos(rot) - dy * math.sin(rot)
        ly = y + dx * math.sin(rot) + dy * math.cos(rot)
        zb = z0 + h - (0.62 if double else 0.36)
        box(f"{name}_lantern{k}", lx, ly, zb, 0.30, 0.30, 0.44, lantern, rot)
        pyramid(f"{name}_cap{k}", lx, ly, zb + 0.44, 0.25, 0.25, 0.22, iron, rot + math.pi / 4)


def bench_prop(name, x, y, rot=0.0, z0=0.10, seat="wood", back="wood_dark", iron="iron", length=2.0):
    """Low-poly park bench centred at (x, y), facing -Y in local space before rot."""
    c, s = math.cos(rot), math.sin(rot)

    def rbox(suffix, dx, dy, z, sx, sy, sz, mat):
        bx = x + dx * c - dy * s
        by = y + dx * s + dy * c
        return box(name + suffix, bx, by, z, sx, sy, sz, mat, rot)

    rbox("_seat", 0, 0, z0 + 0.42, length, 0.52, 0.09, seat)
    rbox("_back", 0, 0.28, z0 + 0.52, length, 0.10, 0.52, back)
    for k, dx in enumerate((-length / 2 + 0.18, length / 2 - 0.18)):
        rbox(f"_leg{k}a", dx, -0.18, z0, 0.10, 0.10, 0.44, iron)
        rbox(f"_leg{k}b", dx, 0.2, z0, 0.10, 0.10, 1.0, iron)
        rbox(f"_arm{k}", dx, 0.0, z0 + 0.66, 0.10, 0.58, 0.07, iron)


# --------------------------------------------------------------------------- preview / io helpers
def setup_workbench(res_x, res_y):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.display.render_aa = "8"
    sh = scene.display.shading
    sh.light = "STUDIO"
    sh.studio_light = "paint.sl"
    sh.color_type = "MATERIAL"
    sh.show_shadows = True
    sh.shadow_intensity = 0.30
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_specular_highlight = False
    sh.show_object_outline = False
    sh.background_type = "VIEWPORT"
    bg = lin_rgb(PALETTE["void"])
    sh.background_color = (bg[0], bg[1], bg[2])
    return scene


def _collect_verts():
    bpy.context.view_layer.update()
    pts = []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        mw = obj.matrix_world
        for v in obj.data.vertices:
            p = mw @ v.co
            pts.append((p.x, p.y, p.z))
    return pts


def render_scene(out_path, res_x, res_y, az_deg=AZ_ISO, el_deg=EL_ISO, margin=0.075):
    scene = setup_workbench(res_x, res_y)
    pts = _collect_verts()
    if not pts:
        raise RuntimeError("nothing to render: no mesh objects in scene")
    az, el = math.radians(az_deg), math.radians(el_deg)
    v = (math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))
    r = (math.cos(az), math.sin(az), 0.0)
    # u = cross(v, r)
    u = (v[1] * r[2] - v[2] * r[1], v[2] * r[0] - v[0] * r[2], v[0] * r[1] - v[1] * r[0])

    def dot(p, q):
        return p[0] * q[0] + p[1] * q[1] + p[2] * q[2]

    xs = [dot(p, r) for p in pts]
    ys = [dot(p, u) for p in pts]
    ds = [dot(p, v) for p in pts]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    cx, cy = (minx + maxx) / 2.0, (miny + maxy) / 2.0
    depth = (min(ds) + max(ds)) / 2.0
    ext_x, ext_y = maxx - minx, maxy - miny
    aspect = res_x / float(res_y)
    ortho = max(ext_x * (1.0 + margin), ext_y * aspect * (1.0 + margin))
    px = r[0] * cx + u[0] * cy + v[0] * depth
    py = r[1] * cx + u[1] * cy + v[1] * depth
    pz = r[2] * cx + u[2] * cy + v[2] * depth
    cam_d = bpy.data.cameras.new("PreviewCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = ortho
    cam_d.clip_start = 0.1
    cam_d.clip_end = 4000.0
    cam = bpy.data.objects.new("PreviewCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = (px + v[0] * 600.0, py + v[1] * 600.0, pz + v[2] * 600.0)
    cam.rotation_euler = (-v[0], -v[1], -v[2])
    from mathutils import Vector
    cam.rotation_euler = Vector((-v[0], -v[1], -v[2])).to_track_quat("-Z", "Y").to_euler()
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {out_path} ({res_x}x{res_y}, ortho {ortho:.2f} m, az {az_deg} el {el_deg:.3f})")


def mesh_objects():
    return [o for o in bpy.context.scene.objects if o.type == "MESH"]


def measure_counts():
    objs = mesh_objects()
    verts = 0
    tris = 0
    mats = set()
    for o in objs:
        me = o.data
        verts += len(me.vertices)
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        for m in me.materials:
            if m is not None:
                mats.add(m.name)
    return {"objects": len(objs), "verts": verts, "tris": tris, "materials": len(mats)}


def measure_bounds(world=False):
    """Bounding box of all mesh vertices; world=True includes object origins (master)."""
    bpy.context.view_layer.update()
    xs, ys, zs = [], [], []
    for o in mesh_objects():
        lx, ly = (o.location.x, o.location.y) if world else (0.0, 0.0)
        for v in o.data.vertices:
            xs.append(v.co.x + lx)
            ys.append(v.co.y + ly)
            zs.append(v.co.z)
    if not xs:
        return [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    return [min(xs), min(ys), min(zs)], [max(xs), max(ys), max(zs)]


def save_blend(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path), check_existing=False)


def export_glb(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_apply=True, export_yup=True,
                              export_cameras=False, export_lights=False, export_animations=False,
                              use_selection=False)


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT)).replace("\\", "/")


# --------------------------------------------------------------------------- plan loading
PLAN = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
LAYOUT = json.loads(LAYOUT_PATH.read_text(encoding="utf-8"))
BUILDINGS = {b["id"]: b for b in PLAN["buildings"]}
DISTRICTS = PLAN["world"]["districts"]
CANVAS = PLAN["world"]["canvas_px"]
WORLD_H_M = CANVAS[1] / 10.0
SEAM_GATES = PLAN["world"]["seam_gates"]
STREET_RECTS = PLAN["world"].get("street_rects", {})
PLAN_PATHS = PLAN["world"]["plan_paths"]
SEARCH_POINTS = {p["id"]: p for p in PLAN["exterior_search_points"]}


def wx(px: float) -> float:
    return px / 10.0


def wy(py: float) -> float:
    return (CANVAS[1] - py) / 10.0


def building_local_frame(pid: str):
    b = BUILDINGS[pid]
    fx, fy, fw, fh = b["footprint"]
    dx, dy = b["door"]
    x0 = -(dx - fx) / 10.0
    x1 = (fx + fw - dx) / 10.0
    y0 = (dy - (fy + fh)) / 10.0
    y1 = (dy - fy) / 10.0
    return x0, x1, y0, y1


def district_local_paths(dname: str):
    """Plan paths for a district converted to that district's local metres."""
    d = DISTRICTS[dname]
    x0m = d["rect"][0] / 10.0
    out = []
    for p in PLAN_PATHS.get(dname, []):
        pts = [((px / 10.0) - x0m, wy(py)) for px, py in p["points"]]
        out.append((p["id"], pts))
    return out


def seam_openings_y():
    """Seam gate openings as world-metre Y intervals [(x_m, y_lo, y_hi, id)]."""
    out = []
    for g in SEAM_GATES:
        out.append((g["x"] / 10.0, wy(g["opening_y"][1]), wy(g["opening_y"][0]), g["id"]))
    return out


# =========================================================================== BUILDERS
# Extra facade helpers used by the building builders --------------------------------
def extrude_u(name, face, plane, u0, u1, out_z_poly, mat):
    """Prism spanning facade-u from u0..u1; polygon in (out, z) coordinates."""
    n = len(out_z_poly)
    verts = [_face_pt(face, plane, u0, z, o) for o, z in out_z_poly] + \
            [_face_pt(face, plane, u1, z, o) for o, z in out_z_poly]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return _mesh_obj(name, verts, faces, mat)


def disc_face(name, face, plane, u, vc, r, out0, out1, mat, segs=8, rot=None):
    if rot is None:
        rot = math.pi / segs
    poly = [(u + r * math.cos(rot + 2 * math.pi * i / segs), vc + r * math.sin(rot + 2 * math.pi * i / segs))
            for i in range(segs)]
    return extrude_face(name, face, plane, poly, out0, out1, mat)


def buttress(name, face, plane, u, z0, z1, w=0.55, depth=0.34, mat="stone", cap="stone_light", pin=0.85,
             up=True):
    slab_face(name + "_base", face, plane, u, w + 0.16, z0, 0.55, 0.0, depth + 0.12, "stone_dark")
    slab_face(name + "_lo", face, plane, u, w, z0, z1 - z0, 0.0, depth, mat)
    extrude_u(name + "_wedge", face, plane, u - w / 2.0 - 0.02, u + w / 2.0 + 0.02,
              [(depth + 0.03, z1), (depth + 0.03, z1 + 0.14), (0.02, z1 + 0.52)], cap)
    if up:
        slab_face(name + "_up", face, plane, u, w * 0.6, z1 + 0.28, 0.95, 0.0, depth * 0.62, mat)
        a = _face_pt(face, plane, u, 0, depth * 0.3)
        pyramid(name + "_pin", a[0], a[1], z1 + 1.23, w * 0.34, max(depth * 0.34, w * 0.2), pin, cap)


def satellite_dish(name, cx, cy, cz, r=1.0, elev_deg=38.0, mat="steel", segs=10):
    el = math.radians(elev_deg)
    n = (0.0, -math.cos(el), math.sin(el))
    ex = (1.0, 0.0, 0.0)
    ey = (0.0, math.sin(el), math.cos(el))
    ar = (cx - n[0] * 0.42 * r, cy - n[1] * 0.42 * r, cz - n[2] * 0.42 * r)
    af = (cx - n[0] * 0.24 * r, cy - n[1] * 0.24 * r, cz - n[2] * 0.24 * r)
    rim = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        rim.append((cx + r * (math.cos(a) * ex[0] + math.sin(a) * ey[0]),
                    cy + r * (math.cos(a) * ex[1] + math.sin(a) * ey[1]),
                    cz + r * (math.cos(a) * ex[2] + math.sin(a) * ey[2])))
    verts = [ar, af] + rim
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append((0, 2 + j, 2 + i))
        faces.append((1, 2 + i, 2 + j))
    _mesh_obj(name + "_bowl", verts, faces, mat)
    f = (cx + n[0] * 0.85 * r, cy + n[1] * 0.85 * r, cz + n[2] * 0.85 * r)
    ico(name + "_feed", f[0], f[1], f[2], 0.13 * r, 0.13 * r, 0.13 * r, "lamp_teal", 1)
    return f


def urn(name, x, y, z0, s=1.0, mat="stone_light", tip="brass"):
    box(name + "_plinth", x, y, z0, 0.5 * s, 0.5 * s, 0.22 * s, mat)
    lathe(name + "_body", x, y, [(0.16 * s, z0 + 0.22 * s), (0.3 * s, z0 + 0.42 * s), (0.26 * s, z0 + 0.62 * s),
                                 (0.14 * s, z0 + 0.78 * s)], 8, mat)
    ico(name + "_tip", x, y, z0 + 0.9 * s, 0.13 * s, 0.13 * s, 0.13 * s, tip, 1)


# --------------------------------------------------------------------------- 1. lobby (Crestwood Hall)
def build_lobby():
    XL, XR, Y1 = -16.2, 16.2, 14.6
    PF, F, CF = 0.95, 1.25, 0.80
    Z0, EAVE, PE, CE = 0.62, 10.4, 10.6, 10.6

    # stone plinth + cap band (extends 0.3 m into the porch zone, still inside the 1.2 m gap)
    boxm("lobby_Plinth", XL - 0.3, 0.9, XR + 0.3, Y1 + 0.3, 0.0, 0.5, "stone_dark")
    boxm("lobby_PlinthCap", XL - 0.38, 0.82, XR + 0.38, Y1 + 0.38, 0.5, Z0, "stone")

    # masonry volumes
    boxm("lobby_Body", XL, F, XR, Y1, Z0, EAVE, "brick")
    for tag, xa, xb in (("W", XL, XL + 4.9), ("E", XR - 4.9, XR)):
        xc = (xa + xb) / 2.0
        boxm(f"lobby_Pav{tag}", xa, PF, xb, Y1, Z0, PE, "brick")
        gable_y(f"lobby_PavRoof{tag}", xc, 5.36, PF + 0.10, Y1 + 0.24, PE, 3.3, "slate", oy=0.0)
        poly_y(f"lobby_PavGable{tag}", [(xa - 0.03, PE), (xb + 0.03, PE), (xc, PE + 3.3)], PF - 0.03, PF + 0.12,
               "brick")
        poly_y(f"lobby_PavGableTeal{tag}", [(xc - 1.15, PE + 0.5), (xc + 1.15, PE + 0.5), (xc, PE + 2.55)],
               PF - 0.085, PF - 0.03, "teal_dark")
        cylinder(f"lobby_PavFinial{tag}", xc, PF - 0.05, PE + 3.2, 0.09, 1.35, "brass", 6, r_top=0.02)
        ico(f"lobby_PavFinialBall{tag}", xc, PF - 0.05, PE + 3.42, 0.2, 0.2, 0.2, "brass", 1)
    boxm("lobby_CentralBay", -3.4, CF, 3.4, Y1, Z0, CE, "brick")
    gable_y("lobby_CentralRoof", 0.0, 7.24, CF + 0.12, Y1 + 0.3, CE, 4.1, "slate")
    poly_y("lobby_CentralGable", [(-3.44, CE), (3.44, CE), (0.0, CE + 4.1)], CF - 0.03, CF + 0.14, "brick")
    poly_y("lobby_CentralGableTeal", [(-2.0, CE + 0.55), (2.0, CE + 0.55), (0.0, CE + 2.95)], CF - 0.085,
           CF - 0.03, "teal_dark")
    cylinder("lobby_CentralFinial", 0.0, CF - 0.05, CE + 4.05, 0.11, 1.5, "brass", 6, r_top=0.02)
    ico("lobby_CentralFinialBall", 0.0, CF - 0.05, CE + 4.3, 0.24, 0.24, 0.24, "brass", 1)

    # steep main slate roof + brass ridge cresting
    gable_x("lobby_MainRoof", XL - 0.15, XR + 0.15, F, Y1 + 0.1, EAVE, 5.0, "slate", oy=0.24)
    boxm("lobby_RidgeCrest", XL - 0.1, (F + Y1) / 2.0 - 0.07, XR + 0.1, (F + Y1) / 2.0 + 0.07, EAVE + 4.93,
         EAVE + 5.1, "brass")

    # eave cornices
    boxm("lobby_EaveF", XL - 0.25, F - 0.28, XR + 0.25, F + 0.12, EAVE - 0.25, EAVE, "stone_dark")
    boxm("lobby_CourseF0", XL - 0.05, F - 0.11, XR + 0.05, F + 0.05, 3.74, 3.94, "stone")
    boxm("lobby_CourseF1", XL - 0.05, F - 0.11, XR + 0.05, F + 0.05, 6.74, 6.94, "stone")
    for tag, xe, sgn in (("W", XL, -1), ("E", XR, 1)):
        boxm(f"lobby_EaveSide{tag}", xe - 0.22 if sgn < 0 else xe - 0.05, PF - 0.1,
             xe + 0.05 if sgn < 0 else xe + 0.22, Y1 + 0.22, EAVE - 0.25, EAVE + 0.1, "stone_dark")
        for k, zz in enumerate((3.74, 6.74)):
            xa, xb = (xe - 0.11, xe + 0.05) if sgn < 0 else (xe - 0.05, xe + 0.11)
            boxm(f"lobby_CourseSide{tag}{k}", xa, PF, xb, Y1, zz, zz + 0.2, "stone")
    boxm("lobby_CourseB0", XL - 0.05, Y1 - 0.05, XR + 0.05, Y1 + 0.11, 3.74, 3.94, "stone")
    boxm("lobby_CourseB1", XL - 0.05, Y1 - 0.05, XR + 0.05, Y1 + 0.11, 6.74, 6.94, "stone")

    # corner quoins (alternating stone blocks on the outer corners)
    for tag, xe, sgn in (("W", XL, -1), ("E", XR, 1)):
        for k in range(5):
            zz = 0.85 + k * 1.9
            long = (k % 2 == 0)
            w_u = 1.05 if long else 0.72
            xa, xb = (xe - 0.07, xe + w_u) if sgn < 0 else (xe - w_u, xe + 0.07)
            boxm(f"lobby_Quoin{tag}{k}", xa, PF - 0.07, xb, PF + 0.34, zz, zz + 0.72, "stone_light")

    # stone piers with pinnacles on the front bays
    for k, (px, py) in enumerate(((-3.5, CF), (3.5, CF), (-11.3, PF), (11.3, PF))):
        boxm(f"lobby_Pier{k}", px - 0.3, py - 0.2, px + 0.3, py + 0.14, Z0, 9.75, "stone")
        pyramid(f"lobby_PierCap{k}", px, py - 0.03, 9.75, 0.36, 0.34, 1.0, "stone_light")
        boxm(f"lobby_PierBase{k}", px - 0.4, py - 0.26, px + 0.4, py + 0.14, Z0, 1.25, "stone_dark")

    # windows: gothic front bays, light-framed sides, plain rear
    for tag, xc in (("W", XL + 2.45), ("E", XR - 2.45)):
        for ci, dx in enumerate((-1.15, 1.15)):
            for fi, z0 in enumerate((1.95, 4.95, 7.95)):
                win_gothic(f"lobby_GWin{tag}{ci}_{fi}", "S", PF, xc + dx, z0, 1.1, 2.25,
                           glass="glass_cool" if (ci + fi) % 3 else "glass_warm_dim", frame="cream")
    for sx in (-1, 1):
        for ci, xcol in enumerate((6.2, 9.0)):
            for fi, z0 in enumerate((1.95, 4.95, 7.95)):
                win_gothic(f"lobby_GWinL{sx}_{ci}_{fi}", "S", F, sx * xcol, z0, 1.15, 2.25,
                           glass="glass_teal" if ci == 0 else "glass_cool", frame="cream")
    for ci, xcol in enumerate((-2.15, 2.15)):
        for fi, z0 in enumerate((4.95, 7.95)):
            win_gothic(f"lobby_GWinC{ci}_{fi}", "S", CF, xcol, z0, 0.92, 2.25,
                       glass="glass_cool", frame="cream")
    oculus("lobby_RoseWindow", "S", CF, 0.0, 8.42, 0.82, glass="glass_teal", frame="stone_light", out=0.0,
           segs=12, mull=True)
    # side elevation windows (plain, stone lintels/sills)
    for face, plane in (("E", XR), ("W", XL)):
        for bi, yy in enumerate((3.3, 7.6, 12.0)):
            for fi, z0 in enumerate((1.95, 4.95, 7.95)):
                win_plain(f"lobby_SideWin{face}{bi}_{fi}", face, plane, yy, z0, 1.0, 2.05,
                          glass="glass_warm_dim" if (bi == 1 and fi == 1) else "glass", sill="stone_light",
                          lintel="stone_light", mull="cream")
    # rear windows
    for bi, xx in enumerate((-10.5, -3.6, 3.6, 10.5)):
        for fi, z0 in enumerate((2.2, 7.6)):
            win_plain(f"lobby_RearWin{bi}_{fi}", "N", Y1, xx, z0, 1.0, 2.0, glass="glass", sill="stone_light")

    # dormers on the front roof slope
    for k, xc in enumerate((-8.8, -5.3, 5.3, 8.8)):
        boxm(f"lobby_Dormer{k}", xc - 0.63, 1.78, xc + 0.63, 3.6, 10.95, 12.58, "brick")
        gable_y(f"lobby_DormerRoof{k}", xc, 1.58, 1.68, 3.78, 12.58, 0.78, "slate")
        poly_y(f"lobby_DormerGable{k}", [(xc - 0.67, 12.58), (xc + 0.67, 12.58), (xc, 13.36)], 1.68, 1.8, "cream")
        win_gothic(f"lobby_DormerWin{k}", "S", 1.78, xc, 11.35, 0.66, 0.95, glass="glass_teal", frame="cream",
                   border=0.1, mull=False)

    # tall brick chimneys with stone caps and pots
    for k, xc in enumerate((-12.6, -4.4, 4.4, 12.6)):
        boxm(f"lobby_Chimney{k}", xc - 0.75, 7.15, xc + 0.75, 8.15, 12.6, 17.0, "brick")
        boxm(f"lobby_ChimneyBand{k}", xc - 0.86, 7.04, xc + 0.86, 8.26, 16.45, 16.82, "stone")
        boxm(f"lobby_ChimneyCap{k}", xc - 0.82, 7.08, xc + 0.82, 8.22, 16.95, 17.12, "stone_dark")
        for pi, dx in enumerate((-0.36, 0.36)):
            cylinder(f"lobby_ChimneyPot{k}{pi}", xc + dx, 7.65, 17.12, 0.17, 0.55, "brick_dark", 6, r_top=0.13)

    # central porch: landing, steps, cheek walls, lanterns, columns, gable roof
    boxm("lobby_Landing", -2.75, 0.36, 2.75, CF + 0.1, 0.0, 0.5, "stone")
    boxm("lobby_Step1", -2.5, 0.18, 2.5, 0.36, 0.0, 0.34, "stone")
    boxm("lobby_Step2", -2.35, 0.0, 2.35, 0.18, 0.0, 0.17, "stone")
    for sgn in (-1, 1):
        xa, xb = (sgn * 2.75, sgn * 3.2) if sgn > 0 else (sgn * 3.2, sgn * 2.75)
        boxm(f"lobby_Cheek{sgn}", xa, 0.0, xb, CF + 0.06, 0.0, 0.95, "stone_dark")
        boxm(f"lobby_CheekCap{sgn}", xa - 0.05, -0.05, xb + 0.05, CF + 0.11, 0.95, 1.08, "stone")
        # porch piers + pinnacles
        px = sgn * 2.975
        boxm(f"lobby_PorchPierBase{sgn}", px - 0.29, 0.23, px + 0.29, 0.81, 1.08, 1.32, "stone")
        boxm(f"lobby_PorchPier{sgn}", px - 0.22, 0.3, px + 0.22, 0.74, 1.32, 4.95, "stone")
        boxm(f"lobby_PorchPierCap{sgn}", px - 0.3, 0.22, px + 0.3, 0.82, 4.72, 4.98, "stone_light")
        pyramid(f"lobby_PorchPierPin{sgn}", px, 0.52, 4.98, 0.24, 0.24, 1.05, "stone_light")
        # cheek lanterns
        lx, ly = sgn * 2.975, 0.14
        boxm(f"lobby_CheekLampBase{lx}", lx - 0.13, ly - 0.13, lx + 0.13, ly + 0.13, 1.08, 1.3, "iron")
        boxm(f"lobby_CheekLamp{lx}", lx - 0.11, ly - 0.11, lx + 0.11, ly + 0.11, 1.3, 1.66, "lamp_amber")
        pyramid(f"lobby_CheekLampCap{lx}", lx, ly, 1.66, 0.18, 0.18, 0.2, "iron", rot=math.pi / 4)

    # porch gable roof
    gable_y("lobby_PorchRoof", 0.0, 6.66, 0.1, CF + 0.55, 5.0, 2.15, "slate")
    poly_y("lobby_PorchGable", [(-3.33, 4.95), (3.33, 4.95), (0.0, 7.15)], 0.02, 0.14, "stone_light")
    poly_y("lobby_PorchGableTeal", [(-1.55, 5.22), (1.55, 5.22), (0.0, 6.36)], -0.035, 0.025, "teal_dark")
    oculus("lobby_PorchMedallion", "S", 0.02, 0.0, 5.62, 0.3, glass="brass", frame="brass_dark", out=0.0, segs=8)
    cylinder("lobby_PorchFinial", 0.0, 0.05, 7.1, 0.08, 1.15, "brass", 6, r_top=0.02)
    ico("lobby_PorchFinialBall", 0.0, 0.05, 7.32, 0.17, 0.17, 0.17, "brass", 1)

    # gothic portal + teal double doors with brass furniture
    extrude_face("lobby_DoorSurround", "S", CF, gothic_poly(-1.85, 1.85, 0.42, 3.42, 4.48), 0.0, 0.17,
                 "stone_light")
    extrude_face("lobby_DoorRecess", "S", CF, gothic_poly(-1.36, 1.36, 0.5, 3.27, 3.95), 0.17, 0.2, "timber")
    for sgn in (-1, 1):
        slab_face(f"lobby_DoorLeaf{sgn}", "S", CF, sgn * 0.665, 1.24, 0.5, 2.66, 0.2, 0.26, "teal_dark")
        slab_face(f"lobby_DoorKick{sgn}", "S", CF, sgn * 0.665, 1.1, 0.5, 0.32, 0.26, 0.29, "brass")
        slab_face(f"lobby_DoorGlint{sgn}", "S", CF, sgn * 0.665, 0.3, 2.25, 0.62, 0.26, 0.29, "glass_teal")
        slab_face(f"lobby_DoorHandle{sgn}", "S", CF, sgn * 0.1, 0.07, 1.5, 0.62, 0.26, 0.34, "brass")
        slab_face(f"lobby_DoorMidRail{sgn}", "S", CF, sgn * 0.665, 1.2, 1.55, 0.09, 0.26, 0.3, "brass_dark")
    extrude_face("lobby_DoorTympanum", "S", CF, gothic_poly(-0.92, 0.92, 3.3, 3.46, 3.82), 0.2, 0.26,
                 "glass_teal")
    slab_face("lobby_DoorTymMull", "S", CF, 0.0, 0.08, 3.3, 0.52, 0.26, 0.31, "brass")


# --------------------------------------------------------------------------- 2. university (Crestwood University)
def build_university():
    XL, XR, Y1 = -16.7, 16.7, 13.4
    Z0 = 0.58
    # plinth
    boxm("uni_Plinth", XL - 0.22, 0.02, XR + 0.22, Y1 + 0.25, 0.0, 0.46, "stone_dark")
    boxm("uni_PlinthCap", XL - 0.28, -0.02, XR + 0.28, Y1 + 0.3, 0.46, Z0, "stone")

    # volumes: end wings project to y=0.15, link at y=0.40, central pavilion at y=0.32
    WF, LF, CF = 0.15, 0.40, 0.32
    boxm("uni_Link", -11.3, LF, 11.3, Y1, Z0, 9.3, "stone")
    boxm("uni_Pavilion", -4.8, CF, 4.8, Y1, Z0, 9.9, "stone")
    for tag, xa, xb in (("W", XL, -11.3), ("E", 11.3, XR)):
        boxm(f"uni_Wing{tag}", xa, WF, xb, Y1, Z0, 10.3, "stone")
        # pale trim bands
        boxm(f"uni_WingBand{tag}", xa - 0.05, WF - 0.06, xb + 0.05, WF + 0.04, 4.25, 4.45, "cream")
        boxm(f"uni_WingCornice{tag}", xa - 0.12, WF - 0.22, xb + 0.12, Y1 + 0.12, 10.05, 10.3, "stone_light")
    boxm("uni_LinkBand", -11.3, LF - 0.07, 11.3, LF + 0.04, 4.25, 4.45, "cream")
    boxm("uni_LinkCornice", -11.35, LF - 0.2, 11.35, Y1 + 0.1, 9.08, 9.3, "stone_light")
    boxm("uni_PavBand", -4.85, CF - 0.08, 4.85, CF + 0.04, 4.05, 4.3, "cream")
    boxm("uni_PavCornice", -4.92, CF - 0.2, 4.92, Y1 + 0.12, 9.68, 9.9, "stone_light")
    # quoin strips at outer corners
    for tag, xe, sgn in (("W", XL, -1), ("E", XR, 1)):
        for k in range(5):
            zz = 0.8 + k * 1.95
            long = (k % 2 == 0)
            w_u = 0.95 if long else 0.62
            xa, xb = (xe - 0.07, xe + w_u) if sgn < 0 else (xe - w_u, xe + 0.07)
            boxm(f"uni_Quoin{tag}{k}", xa, WF - 0.07, xb, WF + 0.32, zz, zz + 0.68, "cream")

    # roofs (distinct teal/patina gothic roofs)
    gable_x("uni_MainRoof", -11.45, 11.45, LF, Y1 + 0.05, 9.3, 4.25, "roof_teal", oy=0.2)
    for tag, xa, xb in (("W", XL, -11.3), ("E", 11.3, XR)):
        xc = (xa + xb) / 2.0
        gable_y(f"uni_WingRoof{tag}", xc, 5.72, WF + 0.1, Y1 + 0.18, 10.3, 3.3, "roof_teal", oy=0.14)
        poly_y(f"uni_WingGable{tag}", [(xa - 0.03, 10.3), (xb + 0.03, 10.3), (xc, 13.6)], 0.03, 0.16, "stone")
        cylinder(f"uni_WingFinial{tag}", xc, 0.08, 13.5, 0.07, 1.0, "brass", 6, r_top=0.02)
        ico(f"uni_WingFinialBall{tag}", xc, 0.08, 13.66, 0.16, 0.16, 0.16, "brass", 1)
    gable_y("uni_CentralRoof", 0.0, 9.96, CF + 0.1, Y1 + 0.22, 9.9, 4.35, "roof_teal", oy=0.2)
    poly_y("uni_CentralGable", [(-5.02, 9.9), (5.02, 9.9), (0.0, 14.25)], 0.16, 0.34, "stone_light")
    poly_y("uni_CentralGableInset", [(-3.3, 10.12), (3.3, 10.12), (0.0, 13.4)], 0.11, 0.17, "stone")
    cylinder("uni_CentralFinial", 0.0, 0.16, 14.2, 0.1, 1.3, "brass", 6, r_top=0.02)
    ico("uni_CentralFinialBall", 0.0, 0.16, 14.38, 0.2, 0.2, 0.2, "brass", 1)
    oculus("uni_GableRose", "S", 0.11, 0.0, 11.55, 0.66, glass="glass_teal", frame="cream", out=0.0, segs=8,
           mull=True)

    # buttresses (front links, wing corners, sides)
    for k, bx in enumerate((-10.35, -7.8, -5.2, 5.2, 7.8, 10.35)):
        buttress(f"uni_ButtF{k}", "S", LF, bx, Z0, 6.6, w=0.56, depth=0.36, mat="stone", cap="cream", pin=0.95)
    for k, (bx, bp) in enumerate(((-15.55, WF), (-12.45, WF), (-11.45, WF - 0.02), (11.45, WF - 0.02),
                                  (12.45, WF), (15.55, WF))):
        buttress(f"uni_ButtW{k}", "S", bp, bx, Z0, 6.9 if abs(bx) < 16 else 7.6, w=0.52, depth=0.33,
                 mat="stone", cap="cream", pin=0.9)
    for face, plane in (("E", XR), ("W", XL)):
        for k, by in enumerate((3.25, 6.6, 9.95)):
            buttress(f"uni_ButtSide{face}{k}", face, plane, by, Z0, 7.2, w=0.52, depth=0.34, mat="stone",
                     cap="cream", pin=0.9)

    # tall gothic windows: central pane, link bays, wing fronts, gables, sides
    win_gothic("uni_BigWindow", "S", CF, 0.0, 4.35, 2.5, 4.35, glass="glass_teal", frame="cream", transom=True,
               border=0.2)
    for sx in (-1, 1):
        for ci, xcol in enumerate((6.5, 9.1)):
            win_gothic(f"uni_LinkWin{sx}{ci}", "S", LF, sx * xcol, 1.75, 1.3, 4.85,
                       glass="glass_cool" if ci == 0 else "glass_sky", frame="cream", transom=True)
            oculus(f"uni_LinkOculus{sx}{ci}", "S", LF, sx * xcol, 8.08, 0.42, glass="glass_teal", frame="cream",
                   segs=8, mull=False)
        xc = (XL - 11.3) / 2.0 if sx < 0 else (XR + 11.3) / 2.0
        for ci, dx in enumerate((-1.36, 1.36)):
            win_gothic(f"uni_WingWin{sx}{ci}", "S", WF, xc + dx, 1.8, 1.25, 4.45,
                       glass="glass_cool" if ci == 0 else "glass_teal", frame="cream", transom=True)
        win_gothic(f"uni_WingGableWin{sx}", "S", 0.03, xc, 10.62, 0.98, 1.75, glass="glass_sky", frame="cream",
                   border=0.12, mull=True)
    for face, plane in (("E", XR), ("W", XL)):
        for bi, by in enumerate((3.4, 6.8, 10.4)):
            win_gothic(f"uni_SideWin{face}{bi}", face, plane, by, 1.8, 1.3, 4.35, glass="glass_cool", frame="cream",
                       transom=False)
    for bi, bx in enumerate((-10.0, -3.5, 3.5, 10.0)):
        win_plain(f"uni_RearWin{bi}", "N", Y1, bx, 2.5, 1.3, 3.7, glass="glass", sill="cream", lintel="cream")

    # portal: steps filling the 0.4 m gap, pointed stone surround, oak doors with teal glazing
    boxm("uni_Landing", -2.25, 0.22, 2.25, CF + 0.1, 0.0, 0.46, "stone_light")
    boxm("uni_Step1", -2.1, 0.1, 2.1, 0.22, 0.0, 0.31, "stone")
    boxm("uni_Step2", -1.95, 0.0, 1.95, 0.1, 0.0, 0.16, "stone_dark")
    extrude_face("uni_DoorSurround", "S", CF, gothic_poly(-1.9, 1.9, 0.46, 3.3, 4.42), 0.0, 0.18, "stone_light")
    extrude_face("uni_DoorRecess", "S", CF, gothic_poly(-1.42, 1.42, 0.5, 3.15, 3.92), 0.18, 0.21, "timber")
    for sgn in (-1, 1):
        slab_face(f"uni_DoorLeaf{sgn}", "S", CF, sgn * 0.69, 1.3, 0.5, 2.72, 0.21, 0.27, "wood_dark")
        slab_face(f"uni_DoorBandLo{sgn}", "S", CF, sgn * 0.69, 1.24, 0.86, 0.12, 0.27, 0.3, "brass_dark")
        slab_face(f"uni_DoorSlit{sgn}", "S", CF, sgn * 0.69, 0.34, 2.3, 0.72, 0.27, 0.3, "glass_teal")
        slab_face(f"uni_DoorHandle{sgn}", "S", CF, sgn * 0.1, 0.075, 1.45, 0.64, 0.27, 0.35, "brass")
    extrude_face("uni_DoorTympanum", "S", CF, gothic_poly(-0.98, 0.98, 3.27, 3.44, 3.82), 0.21, 0.27,
                 "glass_teal")
    slab_face("uni_DoorTymMull", "S", CF, 0.0, 0.08, 3.27, 0.52, 0.27, 0.32, "brass")


# --------------------------------------------------------------------------- 3. library (University Library)
def build_library():
    XL, XR, Y1 = -12.8, 12.8, 14.2
    ZP = 0.55
    # podium plinth + cap
    boxm("lib_Podium", XL - 0.15, 0.95, XR + 0.15, Y1 + 0.2, 0.0, ZP, "stone_dark")
    boxm("lib_PodiumCap", XL - 0.2, 0.9, XR + 0.2, Y1 + 0.25, ZP, 0.68, "stone")
    Z0 = 0.68

    # end pavilions + main block
    for tag, xa, xb in (("W", XL, -8.2), ("E", 8.2, XR)):
        boxm(f"lib_Pav{tag}", xa, 0.62, xb, Y1, Z0, 9.7, "cream")
        boxm(f"lib_PavCornice{tag}", xa - 0.14, 0.48, xb + 0.14, Y1 + 0.14, 9.7, 10.08, "stone_light")
        boxm(f"lib_PavParapet{tag}", xa + 0.12, 0.76, xb - 0.12, Y1 - 0.1, 10.08, 10.72, "cream")
        boxm(f"lib_PavCoping{tag}", xa + 0.05, 0.68, xb - 0.05, Y1 - 0.04, 10.72, 10.9, "stone_light")
        boxm(f"lib_PavPlinth{tag}", xa - 0.08, 0.56, xb + 0.08, Y1 + 0.06, Z0, 1.25, "stone")
    boxm("lib_Main", -8.2, 2.2, 8.2, Y1, Z0, 9.1, "cream")
    boxm("lib_MainCornice", -8.3, 2.05, 8.3, Y1 + 0.1, 9.1, 9.45, "stone_light")
    boxm("lib_MainPlinth", -8.22, 2.16, 8.22, Y1 + 0.04, Z0, 1.1, "stone")
    frustum("lib_Roof", -8.0, 2.45, 8.0, Y1 - 0.1, 9.45, 2.0, 1.4, 10.35, "slate")
    boxm("lib_MainBand", -8.24, 2.1, 8.24, 2.26, 4.55, 4.72, "stone_light")

    # portico: steps (5 risers), stylobate, 6 columns
    stairs("lib_PorticoSteps", 0.0, 11.3, 0.0, 0.95, 0.0, 5, 0.19, "stone_light")
    for sgn in (-1, 1):
        xa, xb = (sgn * 5.9, sgn * 6.32) if sgn > 0 else (sgn * 6.32, sgn * 5.9)
        boxm(f"lib_StepCheek{sgn}", xa, 0.0, xb, 0.98, 0.0, 1.04, "stone_dark")
        boxm(f"lib_StepCheekCap{sgn}", xa - 0.05, -0.04, xb + 0.05, 1.02, 1.04, 1.16, "stone")
    boxm("lib_Stylobate", -5.95, 0.95, 5.95, 2.25, 0.68, 0.95, "stone")
    for k, cxx in enumerate((-5.2, -3.12, -1.04, 1.04, 3.12, 5.2)):
        boxm(f"lib_ColBase{k}", cxx - 0.45, 0.9, cxx + 0.45, 1.8, 0.95, 1.18, "stone_light")
        cylinder(f"lib_ColShaft{k}", cxx, 1.35, 1.18, 0.35, 5.86, "cream", 8, r_top=0.31)
        boxm(f"lib_ColCap{k}", cxx - 0.46, 0.89, cxx + 0.46, 1.81, 7.04, 7.32, "stone_light")
        boxm(f"lib_ColBand{k}", cxx - 0.44, 0.91, cxx + 0.44, 1.79, 7.32, 7.42, "brass")
    # entablature + frieze + dentils
    boxm("lib_Architrave", -6.15, 0.85, 6.15, 2.35, 7.42, 7.9, "cream")
    boxm("lib_Frieze", -6.15, 0.87, 6.15, 2.35, 7.9, 8.3, "stone_light")
    for k in range(9):
        dx = -5.4 + k * 1.35
        boxm(f"lib_Dentil{k}", dx - 0.18, 0.72, dx + 0.18, 0.88, 8.24, 8.42, "cream")
    boxm("lib_PorticoCornice", -6.42, 0.64, 6.42, 2.46, 8.42, 8.68, "stone_light")
    plaque("lib_Sign", "S", 0.86, 0.0, 7.9, 4.9, 0.62, bg="ink_dark", letters="brass", n=7, out=0.0, block=0.56)
    # pediment + teal tympanum + brass medallion
    poly_y("lib_Pediment", [(-6.42, 8.68), (6.42, 8.68), (0.0, 11.2)], 0.62, 2.46, "cream")
    poly_y("lib_Tympanum", [(-4.55, 8.98), (4.55, 8.98), (0.0, 10.55)], 0.595, 0.66, "teal_dark")
    disc_face("lib_Medallion", "S", 0.595, 0.0, 9.42, 0.46, 0.0, 0.07, "brass", segs=12)
    ico("lib_MedallionBoss", 0.0, 0.51, 9.42, 0.17, 0.08, 0.17, "brass_dark", 1)

    # rotunda drum + teal dome + lantern/finial
    RCX, RCY = 0.0, 8.7
    cylinder("lib_RotundaDrum", RCX, RCY, 9.3, 4.5, 3.7, "cream", 12)
    cylinder("lib_RotundaBaseRing", RCX, RCY, 10.05, 4.82, 0.42, "stone_light", 12)
    cylinder("lib_RotundaTopRing", RCX, RCY, 12.72, 4.84, 0.38, "stone_light", 12)
    for k in range(8):
        a = math.radians(22.5 + k * 45.0)
        gx, gy = RCX + 4.5 * math.cos(a), RCY + 4.5 * math.sin(a)
        box(f"lib_RotundaWin{k}", gx, gy, 10.85, 0.98, 0.2, 1.72, "glass_teal" if k % 2 == 0 else "glass_cool",
            a + math.pi / 2.0)
    lathe("lib_Dome", RCX, RCY, [(4.56, 13.1), (4.5, 13.65), (4.02, 14.55), (2.85, 15.38), (1.3, 15.9),
                                 (0.0, 16.08)], 12, "roof_teal")
    cylinder("lib_Lantern", RCX, RCY, 16.0, 0.58, 0.85, "stone_light", 8, r_top=0.5)
    lathe("lib_LanternCap", RCX, RCY, [(0.66, 16.85), (0.5, 17.2), (0.0, 17.38)], 8, "brass")
    cylinder("lib_FinialSpike", RCX, RCY, 17.3, 0.065, 1.15, "brass", 6, r_top=0.02)
    ico("lib_FinialBall", RCX, RCY, 17.78, 0.2, 0.2, 0.2, "brass", 1)

    # end pavilion windows (tall front pair + small upper pair; sides)
    for tag, xa, xb in (("W", XL, -8.2), ("E", 8.2, XR)):
        xc = (xa + xb) / 2.0
        for ci, dx in enumerate((-1.2, 1.2)):
            win_frame(f"lib_PavWin{tag}{ci}", "S", 0.62, xc + dx, 1.65, 1.15, 4.55, glass="glass_cool",
                      frame="cream", mull_v=1, mull_h=1)
            boxm(f"lib_PavWinCap{tag}{ci}", xc + dx - 0.72, 0.5, xc + dx + 0.72, 0.66, 6.2, 6.46, "stone_light")
            win_plain(f"lib_PavUpWin{tag}{ci}", "S", 0.62, xc + dx, 7.15, 1.05, 1.45, glass="glass_teal",
                      sill="stone_light", lintel="stone_light", mull="cream")
    for face, plane in (("E", XR), ("W", XL)):
        for bi, by in enumerate((3.7, 7.3, 10.7)):
            win_plain(f"lib_PavSideWin{face}{bi}", face, plane, by, 1.8, 1.1, 4.0, glass="glass_cool",
                      sill="stone_light", lintel="stone_light", mull="cream")
    # pavilion roof urns
    for k, (ux, uy) in enumerate(((-12.45, 0.98), (-8.5, 0.98), (8.5, 0.98), (12.45, 0.98))):
        urn(f"lib_Urn{k}", ux, uy, 10.9, s=1.0)

    # windows on main block behind portico + aedicule doorway
    for sx in (-1, 1):
        for ci, xcol in enumerate((4.35, 6.65)):
            win_frame(f"lib_MainWin{sx}{ci}", "S", 2.2, sx * xcol, 2.0, 1.25, 4.45, glass="glass_teal",
                      frame="cream", mull_v=1, mull_h=1)
            win_plain(f"lib_MainUpWin{sx}{ci}", "S", 2.2, sx * xcol, 7.15, 1.2, 1.45, glass="glass_cool",
                      sill="stone_light", lintel="stone_light", mull="cream")
    # door aedicule
    boxm("lib_DoorRecess", -1.08, 2.14, 1.08, 2.3, 0.95, 4.35, "timber")
    for sgn in (-1, 1):
        boxm(f"lib_AediculePost{sgn}", sgn * 1.36 - 0.19, 2.02, sgn * 1.36 + 0.19, 2.34, 0.95, 4.86, "stone_light")
        slab_face(f"lib_DoorLeaf{sgn}", "S", 2.2, sgn * 0.52, 0.99, 0.95, 2.86, 0.0, 0.07, "wood_dark")
        slab_face(f"lib_DoorPanel{sgn}", "S", 2.2, sgn * 0.52, 0.72, 1.25, 0.85, 0.07, 0.095, "wood")
        slab_face(f"lib_DoorPanel2{sgn}", "S", 2.2, sgn * 0.52, 0.72, 2.3, 1.05, 0.07, 0.095, "wood")
        slab_face(f"lib_DoorHandle{sgn}", "S", 2.2, sgn * 0.09, 0.065, 1.5, 0.42, 0.07, 0.14, "brass")
    slab_face("lib_DoorTransom", "S", 2.2, 0.0, 1.86, 3.9, 0.72, 0.0, 0.07, "glass_cool")
    slab_face("lib_DoorTransomBar", "S", 2.2, 0.0, 1.9, 3.86, 0.09, 0.07, 0.11, "brass")
    boxm("lib_AediculeLintel", -1.75, 1.98, 1.75, 2.36, 4.72, 5.26, "cream")
    poly_y("lib_AediculePediment", [(-1.85, 5.26), (1.85, 5.26), (0.0, 6.18)], 1.95, 2.38, "stone_light")
    plaque("lib_DoorPlaque", "S", 1.98, 0.0, 5.0, 2.3, 0.36, bg="ink_dark", letters="brass", n=5, out=0.0, block=0.5)

    # rear simple windows
    for bi, bx in enumerate((-5.4, 0.0, 5.4)):
        win_plain(f"lib_RearWin{bi}", "N", Y1, bx, 2.2, 1.2, 3.8, glass="glass", sill="stone_light")


# --------------------------------------------------------------------------- 4. server_room (Computing Annex)
def build_server_room():
    XL, XR, Y1 = -7.5, 7.5, 12.2
    F, Z0, ZROOF = 0.9, 0.35, 5.5
    # plinth + body
    boxm("srv_Plinth", XL - 0.06, F - 0.06, XR + 0.06, Y1, 0.0, Z0, "stone_dark")
    boxm("srv_Body", XL, F, XR, Y1, Z0, ZROOF, "brick")
    # cream top fascia + flat slate roof slab
    boxm("srv_FasciaF", XL - 0.04, F - 0.08, XR + 0.04, F + 0.06, 5.12, ZROOF, "cream")
    boxm("srv_FasciaE", XR - 0.06, F, XR + 0.08, Y1, 5.12, ZROOF, "cream")
    boxm("srv_FasciaW", XL - 0.08, F, XL + 0.06, Y1, 5.12, ZROOF, "cream")
    boxm("srv_FasciaB", XL, Y1 - 0.06, XR, Y1 + 0.08, 5.12, ZROOF, "cream")
    boxm("srv_Roof", XL - 0.32, F - 0.32, XR + 0.32, Y1 + 0.3, ZROOF, 5.84, "slate_dark")
    boxm("srv_RoofTrim", XL - 0.34, F - 0.34, XR + 0.34, Y1 + 0.32, ZROOF, 5.68, "slate")
    RT = 5.84

    # teal sign band + abstract lettering + status LEDs
    slab_face("srv_SignBand", "S", F, 0.0, 12.4, 4.0, 0.92, 0.0, 0.12, "teal_dark")
    slab_face("srv_SignStrip", "S", F, 0.0, 12.4, 3.93, 0.07, 0.0, 0.17, "teal_light")
    plaque("srv_Sign", "S", F, 0.5, 4.48, 6.2, 0.6, bg="teal_dark", letters="cream", n=8, out=0.12, block=0.56)
    for k, mat in enumerate(("lamp_amber", "lamp_amber", "lamp_teal")):
        slab_face(f"srv_Led{k}", "S", F, -5.35 + k * 0.38, 0.16, 4.38, 0.16, 0.12, 0.17, mat)
    disc_face("srv_LogoTile", "S", F, 5.15, 4.46, 0.3, 0.12, 0.17, "teal_light", segs=8)
    disc_face("srv_LogoTile2", "S", F, 5.15, 4.46, 0.15, 0.17, 0.2, "lamp_teal", segs=8)

    # entrance steps + glass double doors + canopy on steel posts
    stairs("srv_Steps", 0.0, 2.9, 0.0, F, 0.0, 3, 0.12, "paving")
    slab_face("srv_DoorFrameTop", "S", F, 0.0, 2.5, 2.68, 0.2, 0.0, 0.16, "steel_dark")
    for sgn in (-1, 1):
        slab_face(f"srv_DoorFrame{sgn}", "S", F, sgn * 1.16, 0.18, 0.36, 2.34, 0.0, 0.16, "steel_dark")
        slab_face(f"srv_DoorGlass{sgn}", "S", F, sgn * 0.52, 0.94, 0.36, 2.3, 0.0, 0.07, "glass_cool")
        slab_face(f"srv_DoorStile{sgn}", "S", F, sgn * 0.06, 0.08, 0.36, 2.3, 0.05, 0.12, "steel")
        slab_face(f"srv_DoorPush{sgn}", "S", F, sgn * 0.14, 0.06, 0.95, 0.85, 0.07, 0.14, "brass")
        slab_face(f"srv_DoorKick{sgn}", "S", F, sgn * 0.52, 0.86, 0.38, 0.22, 0.07, 0.1, "steel_dark")
    slab_face("srv_DoorTransom", "S", F, 0.0, 2.1, 2.36, 0.28, 0.0, 0.06, "glass_cool")
    boxm("srv_Canopy", -2.65, 0.3, 2.65, F + 0.05, 3.0, 3.2, "slate_dark")
    boxm("srv_CanopyEdge", -2.68, 0.26, 2.68, 0.36, 2.94, 3.22, "teal")
    for sgn in (-1, 1):
        cylinder(f"srv_CanopyPost{sgn}", sgn * 2.38, 0.42, 0.0, 0.07, 3.0, "steel_dark", 6)

    # strip windows: front lower pair, upper small pair, sides, rear
    for tag, cx in (("L", -4.65), ("R", 4.65)):
        head = [("S", F, cx, 1.62, 2.95, 1.3, "glass_cool")]
        for face, plane, u, v0, w, h, gm in head:
            slab_face(f"srv_FWin{tag}_glass", face, plane, u, w - 0.12, v0, h, 0.0, 0.06, gm)
            slab_face(f"srv_FWin{tag}_top", face, plane, u, w, v0 + h, 0.12, 0.0, 0.14, "cream")
            slab_face(f"srv_FWin{tag}_bot", face, plane, u, w + 0.12, v0 - 0.12, 0.12, 0.0, 0.18, "cream")
            slab_face(f"srv_FWin{tag}_l", face, plane, u - w / 2 + 0.06, 0.12, v0, h, 0.0, 0.13, "cream")
            slab_face(f"srv_FWin{tag}_r", face, plane, u + w / 2 - 0.06, 0.12, v0, h, 0.0, 0.13, "cream")
            for mi, dx in enumerate((-0.45, 0.45)):
                slab_face(f"srv_FWin{tag}_m{mi}", face, plane, u + dx * w / 1.0, 0.07, v0, h, 0.06, 0.1, "cream")
        # upper small slit window
        slab_face(f"srv_FUp{tag}_glass", "S", F, cx, 1.0, 3.28, 0.5, 0.0, 0.06, "glass_cool")
        slab_face(f"srv_FUp{tag}_top", "S", F, cx, 1.14, 3.78, 0.1, 0.0, 0.13, "cream")
        slab_face(f"srv_FUp{tag}_bot", "S", F, cx, 1.14, 3.2, 0.08, 0.0, 0.15, "cream")
    for face, plane in (("E", XR), ("W", XL)):
        for bi, by in enumerate((3.9, 8.5)):
            slab_face(f"srv_SWin{face}{bi}_glass", face, plane, by, 2.3, 1.62, 1.28, 0.0, 0.06, "glass_cool")
            slab_face(f"srv_SWin{face}{bi}_top", face, plane, by, 2.5, 2.9, 0.12, 0.0, 0.13, "cream")
            slab_face(f"srv_SWin{face}{bi}_bot", face, plane, by, 2.62, 1.5, 0.12, 0.0, 0.17, "cream")
            slab_face(f"srv_SWin{face}{bi}_l", face, plane, by - 1.19, 0.12, 1.62, 1.28, 0.0, 0.12, "cream")
            slab_face(f"srv_SWin{face}{bi}_r", face, plane, by + 1.19, 0.12, 1.62, 1.28, 0.0, 0.12, "cream")
            slab_face(f"srv_SWin{face}{bi}_m", face, plane, by, 0.07, 1.62, 1.28, 0.06, 0.1, "cream")
    for bi, bx in enumerate((-3.8, 3.8)):
        win_plain(f"srv_RearWin{bi}", "N", Y1, bx, 1.9, 2.2, 1.3, glass="glass_cool", sill="cream", mull="steel_dark")
    # rear service door
    slab_face("srv_RearDoor", "N", Y1, 0.0, 1.1, 0.35, 2.2, 0.0, 0.08, "steel_dark")
    slab_face("srv_RearDoorBand", "N", Y1, 0.0, 1.1, 1.85, 0.1, 0.08, 0.11, "brass")

    # east-side service conduit + meter box
    cylinder("srv_Conduit", XR + 0.1, 2.1, 0.35, 0.09, 5.1, "steel", 6)
    boxm("srv_MeterBox", XR, 5.6, XR + 0.22, 6.4, 1.15, 2.0, "steel_dark")
    slab_face("srv_MeterLed", "E", XR + 0.22, 6.0, 0.14, 1.7, 0.12, 0.0, 0.03, "lamp_teal")

    # rooftop plant: chillers, bulkhead, vents, antenna mast, satellite dish
    boxm("srv_Bulkhead", -1.7, 6.3, 1.6, 9.1, RT, 7.55, "slate_dark")
    boxm("srv_BulkheadCap", -1.85, 6.15, 1.75, 9.25, 7.55, 7.72, "cream")
    slab_face("srv_BulkheadDoor", "S", 6.3, -0.05, 0.9, RT, 1.45, 0.0, 0.06, "steel_dark")
    # chiller 1 (left front)
    boxm("srv_Chiller1", -5.9, 2.6, -2.9, 5.2, RT, 7.1, "steel")
    for k in range(4):
        yy = 2.95 + k * 0.6
        boxm(f"srv_Chiller1Louvre{k}", -5.75, yy, -3.05, yy + 0.3, 6.05, 6.75, "slate_dark")
    cylinder("srv_Chiller1Fan", -4.4, 3.9, 7.1, 0.52, 0.2, "slate_dark", 10)
    cylinder("srv_Chiller1Hub", -4.4, 3.9, 7.3, 0.18, 0.12, "steel", 8)
    # chiller 2 (right back)
    boxm("srv_Chiller2", 2.9, 8.6, 6.1, 10.8, RT, 7.05, "steel_dark")
    slab_face("srv_Chiller2Panel", "S", 8.6, 4.5, 1.6, 6.1, 0.55, 0.0, 0.05, "teal")
    cylinder("srv_Chiller2Fan", 5.0, 9.7, 7.05, 0.55, 0.2, "steel", 10)
    cylinder("srv_Chiller2Hub", 5.0, 9.7, 7.25, 0.18, 0.12, "slate_dark", 8)
    # vent stacks
    cylinder("srv_Vent1", -5.6, 9.6, RT, 0.34, 1.65, "steel", 8)
    cylinder("srv_Vent1Cap", -5.6, 9.6, RT + 1.65, 0.55, 0.16, "slate_dark", 8, r_top=0.2)
    cylinder("srv_Vent2", 0.9, 4.3, RT, 0.28, 1.25, "steel", 8)
    cylinder("srv_Vent2Cap", 0.9, 4.3, RT + 1.25, 0.5, 0.14, "slate_dark", 8, r_top=0.16)
    cylinder("srv_Vent3", 6.0, 2.7, RT, 0.2, 0.95, "steel", 8)
    cylinder("srv_Vent3Cap", 6.0, 2.7, RT + 0.95, 0.36, 0.12, "slate_dark", 8, r_top=0.12)
    # duct runs
    boxm("srv_Duct1", -2.6, 4.4, 2.8, 5.0, RT, RT + 0.42, "steel_dark")
    boxm("srv_Duct2", -0.5, 9.3, 2.7, 9.8, RT, RT + 0.42, "steel_dark")
    # antenna mast + crossbars + red beacon
    boxm("srv_MastBase", 1.1, 10.1, 1.8, 10.8, RT, RT + 0.35, "steel_dark")
    cylinder("srv_Mast", 1.45, 10.45, RT + 0.35, 0.07, 4.9, "steel", 6)
    for k, (zz, ww) in enumerate(((9.3, 1.7), (9.95, 1.35), (10.55, 1.0))):
        boxm(f"srv_MastBar{k}", 1.45 - ww / 2, 10.39, 1.45 + ww / 2, 10.51, zz, zz + 0.07, "steel")
    ico("srv_MastBeacon", 1.45, 10.45, RT + 5.38, 0.16, 0.16, 0.16, "beacon", 1)
    # satellite dish on front-left roof
    cylinder("srv_DishPole", -4.6, 7.9, RT, 0.09, 1.5, "steel_dark", 6)
    satellite_dish("srv_Dish", -4.6, 7.9, RT + 1.85, r=1.25, elev_deg=38.0, mat="cream", segs=10)
    cylinder("srv_DishArm", -4.6, 7.75, RT + 1.9, 0.045, 0.8, "steel_dark", 5)


# --------------------------------------------------------------------------- 5. police_station (Police Station)
def build_police_station():
    XL, XR, Y1 = -15.1, 15.1, 14.0
    LF, PF, CF = 1.25, 0.95, 0.90
    Z0 = 0.62
    # plinth
    boxm("pol_Plinth", XL - 0.25, 0.82, XR + 0.25, Y1 + 0.25, 0.0, 0.5, "stone_dark")
    boxm("pol_PlinthCap", XL - 0.32, 0.74, XR + 0.32, Y1 + 0.32, 0.5, Z0, "stone")

    # masses + parapet roofs
    boxes = [
        ("pol_LinkW", XL, LF, -5.0, Y1, Z0, 8.6),
        ("pol_LinkE", 5.0, LF, XR, Y1, Z0, 8.6),
        ("pol_PavW", XL, PF, -10.6, Y1, Z0, 9.3),
        ("pol_PavE", 10.6, PF, XR, Y1, Z0, 9.3),
        ("pol_Central", -5.0, CF, 5.0, Y1, Z0, 9.9),
    ]
    # draw pavilions/central after links so their fronts win
    for name, xa, ya, xb, yb, za, zb in (boxes[0], boxes[1], boxes[2], boxes[3], boxes[4]):
        boxm(name, xa, ya, xb, yb, za, zb, "brick")
    # roofs + cornice + parapets + stone copings
    def parapet(tag, xa, xb, front, top, inset=0.2):
        boxm(f"pol_{tag}_Cornice", xa - 0.14, front - 0.16, xb + 0.14, Y1 + 0.14, top, top + 0.34, "stone_light")
        parapet_roof(f"pol_{tag}", xa, xb, front, Y1, top + 0.34, h=0.52, inset=inset, t=0.34, wall="cream",
                     cap="stone_light", deck="slate_dark")

    parapet("LinkW", XL, -5.0, LF, 8.6)
    parapet("LinkE", 5.0, XR, LF, 8.6)
    parapet("PavW", XL, -10.6, PF, 9.3)
    parapet("PavE", 10.6, XR, PF, 9.3)
    parapet("Central", -5.0, 5.0, CF, 9.9)
    # stepped central crest with brass shield (steps in front of the central parapet)
    boxm("pol_Crest", -2.1, 0.86, 2.1, 1.32, 10.3, 11.42, "stone_light")
    boxm("pol_CrestCap", -2.25, 0.78, 2.25, 1.38, 11.42, 11.6, "cream")
    disc_face("pol_CrestShield", "S", 0.86, 0.0, 11.08, 0.32, 0.0, 0.08, "brass", segs=8)
    ico("pol_CrestStar", 0.0, 0.8, 11.08, 0.15, 0.09, 0.15, "navy", 1)
    # belt courses + corner pilasters
    boxm("pol_BandF", XL - 0.05, LF - 0.09, XR + 0.05, LF + 0.04, 4.1, 4.34, "cream")
    boxm("pol_BandSides", XL - 0.09, LF, XR + 0.09, Y1 + 0.08, 4.1, 4.34, "cream")
    for tag, xe, sgn, front in (("W", XL, -1, PF), ("E", XR, 1, PF)):
        xa, xb = (xe - 0.09, xe + 0.56) if sgn < 0 else (xe - 0.56, xe + 0.09)
        for k in range(6):
            zz = 0.8 + k * 1.5
            boxm(f"pol_Quoin{tag}{k}", xa, front - 0.07, xb, front + 0.3, zz, zz + 0.62, "cream")
    for k, px in enumerate((-10.6, -5.0, 5.0, 10.6)):
        py = PF if abs(px) > 6 else CF
        boxm(f"pol_Pier{k}", px - 0.24, py - 0.12, px + 0.24, py + 0.22, Z0, 9.7 if abs(px) < 6 else 9.1,
             "cream")

    # civic windows: framed on fronts, plain on sides/rear
    for sx in (-1, 1):
        # link columns at 6.6, 8.9 ; pavilion columns at 12.0, 14.0
        for ci, (xcol, plane, tag) in enumerate(((6.6, LF, "L"), (8.9, LF, "L"), (12.0, PF, "P"), (14.0, PF, "P"))):
            for fi, (z0, hh) in enumerate(((1.9, 2.0), (5.15, 1.75))):
                win_frame(f"pol_Win{sx}{tag}{ci}_{fi}", "S", plane, sx * xcol, z0, 1.18, hh,
                          glass="glass_cool" if (ci + fi) % 2 == 0 else ("glass_warm_dim" if fi == 1 and ci == 1 else "glass"),
                          frame="cream", mull_v=1, mull_h=0, sill=True, bar=0.11)
    # central upper trio
    for ci, xcol in enumerate((-2.9, 0.0, 2.9)):
        win_frame(f"pol_CWin{ci}", "S", CF, xcol, 5.75, 1.12, 1.75, glass="glass_cool" if ci != 1 else "glass_warm_dim",
                  frame="cream", mull_v=1, mull_h=0)
    # side elevations
    for face, plane in (("E", XR), ("W", XL)):
        for bi, by in enumerate((3.5, 6.7, 9.9, 12.5)):
            for fi, (z0, hh) in enumerate(((1.9, 2.0), (5.15, 1.75))):
                win_plain(f"pol_SideWin{face}{bi}_{fi}", face, plane, by, z0, 1.1, hh,
                          glass="glass_warm_dim" if (bi == 2 and fi == 1) else "glass", sill="cream", lintel="cream",
                          mull="cream")
    for bi, bx in enumerate((-11.0, -6.2, -1.6, 1.6, 6.2, 11.0)):
        win_plain(f"pol_RearWin{bi}", "N", Y1, bx, 2.4, 1.15, 2.2, glass="glass", sill="cream")

    # columned entrance portico: landing, steps, cheek blocks, 4 columns
    boxm("pol_Landing", -3.45, 0.3, 3.45, CF + 0.06, 0.0, 0.5, "stone")
    boxm("pol_Step1", -3.2, 0.15, 3.2, 0.3, 0.0, 0.33, "stone_light")
    boxm("pol_Step2", -3.0, 0.0, 3.0, 0.15, 0.0, 0.17, "stone_dark")
    for sgn in (-1, 1):
        xa, xb = (sgn * 3.45, sgn * 3.78) if sgn > 0 else (sgn * 3.78, sgn * 3.45)
        boxm(f"pol_Cheek{sgn}", xa, 0.0, xb, CF + 0.1, 0.0, 0.86, "stone_dark")
        boxm(f"pol_CheekCap{sgn}", xa - 0.05, -0.04, xb + 0.05, CF + 0.14, 0.86, 0.98, "stone_light")
    for k, cxx in enumerate((-3.6, -1.25, 1.25, 3.6)):
        boxm(f"pol_ColBase{k}", cxx - 0.33, 0.3, cxx + 0.33, 0.96, 0.5, 0.7, "stone_light")
        cylinder(f"pol_ColShaft{k}", cxx, 0.63, 0.7, 0.27, 4.0, "cream", 8, r_top=0.24)
        boxm(f"pol_ColCap{k}", cxx - 0.35, 0.28, cxx + 0.35, 0.98, 4.7, 4.92, "stone_light")
        boxm(f"pol_ColBand{k}", cxx - 0.33, 0.3, cxx + 0.33, 0.96, 4.64, 4.72, "brass")
    boxm("pol_Entablature", -4.45, 0.36, 4.45, 1.02, 4.92, 5.5, "cream")
    slab_face("pol_FriezeBand", "S", 0.36, 0.0, 8.3, 5.08, 0.26, 0.0, 0.05, "navy")
    plaque("pol_Sign", "S", 0.31, 0.0, 5.2, 6.2, 0.42, bg="navy", letters="brass", n=7, out=0.0, block=0.58)
    boxm("pol_PorticoCornice", -4.74, 0.18, 4.74, 1.08, 5.5, 5.74, "stone_light")
    poly_y("pol_Pediment", [(-4.74, 5.74), (4.74, 5.74), (0.0, 7.38)], 0.2, 1.06, "cream")
    poly_y("pol_Tympanum", [(-3.0, 5.96), (3.0, 5.96), (0.0, 6.98)], 0.155, 0.24, "navy")
    disc_face("pol_Badge", "S", 0.155, 0.0, 6.28, 0.34, 0.0, 0.07, "brass", segs=8)
    ico("pol_BadgeStar", 0.0, 0.07, 6.28, 0.16, 0.08, 0.16, "brass_dark", 1)

    # doorway on the central pavilion plane
    slab_face("pol_DoorRecess", "S", CF, 0.0, 2.3, 0.5, 2.62, 0.0, 0.05, "timber")
    for sgn in (-1, 1):
        boxm(f"pol_DoorJamb{sgn}", sgn * 1.42 - 0.18, CF - 0.14, sgn * 1.42 + 0.18, CF + 0.04, 0.5, 3.55, "cream")
        slab_face(f"pol_DoorLeaf{sgn}", "S", CF, sgn * 0.57, 1.1, 0.5, 2.5, 0.05, 0.12, "wood_dark")
        slab_face(f"pol_DoorPane{sgn}", "S", CF, sgn * 0.57, 0.7, 1.55, 1.05, 0.12, 0.15, "glass_cool")
        slab_face(f"pol_DoorKick{sgn}", "S", CF, sgn * 0.57, 1.04, 0.5, 0.34, 0.12, 0.16, "navy")
        slab_face(f"pol_DoorHandle{sgn}", "S", CF, sgn * 0.1, 0.07, 1.35, 0.55, 0.12, 0.21, "brass")
    boxm("pol_DoorLintel", -1.75, CF - 0.16, 1.75, CF + 0.04, 3.5, 3.86, "cream")
    slab_face("pol_DoorTransom", "S", CF, 0.0, 2.1, 3.05, 0.36, 0.05, 0.1, "glass_cool")
    slab_face("pol_DoorTransomBar", "S", CF, 0.0, 2.16, 3.02, 0.08, 0.1, 0.14, "brass")

    # blue police lamps: big street lantern left of the steps + 2 wall lamps flanking the door
    lx, ly = -5.9, 1.02
    boxm("pol_BlueLampBase", lx - 0.26, ly - 0.26, lx + 0.26, ly + 0.26, Z0, Z0 + 0.42, "iron")
    cylinder("pol_BlueLampPost", lx, ly, Z0 + 0.42, 0.1, 3.25, "iron", 6, r_top=0.075)
    cylinder("pol_BlueLampCollar", lx, ly, Z0 + 3.2, 0.2, 0.14, "brass", 8)
    box("pol_BlueLampGlass", lx, ly, Z0 + 3.38, 0.46, 0.46, 0.72, "lamp_blue", rot=0.0)
    for k, (dx, dy) in enumerate(((-0.24, -0.24), (0.24, -0.24), (0.24, 0.24), (-0.24, 0.24))):
        boxm(f"pol_BlueLampRib{k}", lx + dx - 0.035, ly + dy - 0.035, lx + dx + 0.035, ly + dy + 0.035,
             Z0 + 3.3, Z0 + 4.18, "iron")
    pyramid("pol_BlueLampCap", lx, ly, Z0 + 4.1, 0.38, 0.38, 0.34, "iron")
    ico("pol_BlueLampFinial", lx, ly, Z0 + 4.5, 0.11, 0.11, 0.11, "brass", 1)
    for sgn in (-1, 1):
        wx_, wz = sgn * 2.15, 3.55
        slab_face(f"pol_WallLampArm{sgn}", "S", CF, wx_, 0.08, wz + 0.55, 0.08, 0.0, 0.42, "iron")
        slab_face(f"pol_WallLampGlass{sgn}", "S", CF, wx_, 0.28, wz + 0.05, 0.46, 0.26, 0.56, "lamp_blue")
        slab_face(f"pol_WallLampCap{sgn}", "S", CF, wx_, 0.38, wz + 0.51, 0.09, 0.22, 0.6, "iron")
        slab_face(f"pol_WallLampBase{sgn}", "S", CF, wx_, 0.34, wz - 0.02, 0.08, 0.24, 0.58, "iron")


# --------------------------------------------------------------------------- 6. hospital (St. Mercy Hospital)
def build_hospital():
    XL, XR, Y1 = -19.5, 19.5, 18.0
    CF, WF, Z0 = 1.2, 1.6, 0.45
    # plinth
    boxm("hosp_Plinth", XL - 0.2, 1.05, XR + 0.2, Y1 + 0.2, 0.0, Z0, "hospital_dark")
    # volumes
    boxm("hosp_Central", -9.0, CF, 9.0, Y1, Z0, 15.0, "hospital_stone")
    boxm("hosp_WingW", XL, WF, -9.0, Y1, Z0, 11.6, "hospital_stone")
    boxm("hosp_WingE", 9.0, WF, XR, Y1, Z0, 11.6, "hospital_stone")
    # cornices + parapets + copings + roof slabs
    def roofcap(tag, xa, xb, front, top):
        boxm(f"hosp_{tag}_Cornice", xa - 0.12, front - 0.14, xb + 0.12, Y1 + 0.12, top - 0.36, top, "cream")
        parapet_roof(f"hosp_{tag}", xa, xb, front, Y1, top, h=0.5, inset=0.18, t=0.34, wall="pale_stone",
                     cap="cream", deck="slate_dark", over=0.08)

    roofcap("Central", -9.0, 9.0, CF, 15.0)
    roofcap("WingW", XL, -9.0, WF, 11.6)
    roofcap("WingE", 9.0, XR, WF, 11.6)
    # string courses + pilaster strips
    for k, zz in enumerate((4.85, 9.3, 12.25)):
        boxm(f"hosp_CBand{k}", -9.08, CF - 0.08, 9.08, CF + 0.04, zz, zz + 0.16, "cream")
    for tag, xa, xb, front in (("W", XL, -9.0, WF), ("E", 9.0, XR, WF)):
        for k, zz in enumerate((4.15, 8.55)):
            boxm(f"hosp_{tag}Band{k}", xa - 0.06, front - 0.08, xb + 0.06, front + 0.04, zz, zz + 0.16, "cream")
        for k, px in enumerate((9.25, 11.8, 14.35, 16.9, 19.35)):
            xx = px if tag == "E" else -px
            boxm(f"hosp_{tag}Pilaster{k}", xx - 0.17, front - 0.09, xx + 0.17, front + 0.06, Z0, 11.24, "cream")

    # windows: front wings (4 cols x 4 rows), central (2+4 cols), sides, rear
    for sx in (-1, 1):
        for ci, xcol in enumerate((10.55, 13.05, 15.55, 17.9)):
            for ri, z0 in enumerate((1.95, 4.35, 6.75, 9.15)):
                win_plain(f"hosp_WinWing{sx}{ci}_{ri}", "S", WF, sx * xcol, z0, 1.3, 1.6,
                          glass="glass_cool" if (ci + ri) % 3 == 0 else ("glass_warm_dim" if (ci == 1 and ri == 2) else "glass"),
                          sill="cream", lintel="cream")
        for ci, xcol in enumerate((2.9, 6.6)):
            for ri, z0 in enumerate((5.45, 7.95, 10.45, 12.95)):
                win_plain(f"hosp_CWin{sx}{ci}_{ri}", "S", CF, sx * xcol, z0, 1.3, 1.6,
                          glass="glass_cool" if (ci + ri) % 2 == 0 else "glass", sill="cream", lintel="cream",
                          mull="cream")
        win_plain(f"hosp_CGround{sx}", "S", CF, sx * 6.3, 1.95, 1.35, 1.85, glass="glass_cool", sill="cream",
                  lintel="cream", mull="cream")
    for face, plane in (("E", XR), ("W", XL)):
        for bi, by in enumerate((4.4, 8.6, 12.9)):
            for ri, z0 in enumerate((1.95, 4.35, 6.75, 9.15)):
                win_plain(f"hosp_SideWin{face}{bi}_{ri}", face, plane, by, z0, 1.25, 1.6, glass="glass",
                          sill="cream", lintel="cream")
    for bi, bx in enumerate((-15.5, -11.0, -4.5, 0.0, 4.5, 11.0, 15.5)):
        win_plain(f"hosp_RearWin{bi}", "N", Y1, bx, 3.6 if abs(bx) < 10 else 2.2, 1.3, 1.7, glass="glass",
                  sill="cream")

    # entrance: steps, cheek walls, canopy, columns, sliding doors, teal cross, twin sign plaques
    stairs("hosp_Steps", 0.0, 6.3, 0.0, CF, 0.0, 3, 0.15, "stone")
    for sgn in (-1, 1):
        xa, xb = (sgn * 3.15, sgn * 3.72) if sgn > 0 else (sgn * 3.72, sgn * 3.15)
        boxm(f"hosp_Cheek{sgn}", xa, 0.0, xb, CF + 0.05, 0.0, 0.62, "hospital_dark")
        boxm(f"hosp_CheekCap{sgn}", xa - 0.05, -0.05, xb + 0.05, CF + 0.1, 0.62, 0.76, "cream")
        # canopy columns
        cx = sgn * 4.2
        boxm(f"hosp_PostBase{cx}", cx - 0.3, 0.1, cx + 0.3, 0.7, 0.0, 0.72, "cream")
        boxm(f"hosp_Post{cx}", cx - 0.19, 0.21, cx + 0.19, 0.59, 0.72, 3.56, "cream")
        boxm(f"hosp_PostCap{cx}", cx - 0.3, 0.1, cx + 0.3, 0.7, 3.42, 3.62, "cream")
    # canopy slab + teal fascia + soffit lights
    boxm("hosp_Canopy", -4.7, 0.0, 4.7, CF + 0.06, 3.62, 3.94, "teal_dark")
    boxm("hosp_CanopyFasciaF", -4.78, -0.1, 4.78, 0.06, 3.56, 4.02, "teal")
    boxm("hosp_CanopyFasciaE", 4.6, 0.0, 4.78, CF + 0.06, 3.56, 4.02, "teal")
    boxm("hosp_CanopyFasciaW", -4.78, 0.0, -4.6, CF + 0.06, 3.56, 4.02, "teal")
    for k, lx in enumerate((-3.2, -1.1, 1.1, 3.2)):
        boxm(f"hosp_CanopyLight{k}", lx - 0.26, 0.55, lx + 0.26, 0.85, 3.56, 3.62, "lamp_amber")
    # teal cross on the canopy front
    boxm("hosp_CrossV", -0.42, -0.09, 0.42, 0.1, 3.96, 6.95, "teal_sign")
    boxm("hosp_CrossH", -1.48, -0.1, 1.48, 0.1, 5.28, 6.02, "teal_sign")
    boxm("hosp_CrossPlate", -0.56, 0.08, 0.56, 0.16, 3.94, 4.1, "slate_dark")
    # sign plaques either side of the cross on the wall between canopy and 2nd-floor windows
    plaque("hosp_SignL", "S", CF, -3.05, 4.58, 3.6, 0.5, bg="navy", letters="cream", n=5, out=0.0, block=0.58)
    plaque("hosp_SignR", "S", CF, 3.05, 4.58, 3.8, 0.5, bg="navy", letters="cream", n=6, out=0.0, block=0.58)
    # sliding glass entrance doors on plane CF behind canopy
    boxm("hosp_DoorFrame", -1.9, CF - 0.05, 1.9, CF + 0.1, 0.45, 3.42, "steel_dark")
    slab_face("hosp_DoorGlassL", "S", CF - 0.05, -0.92, 1.5, 0.52, 2.42, 0.04, 0.09, "glass_cool")
    slab_face("hosp_DoorGlassR", "S", CF - 0.05, 0.92, 1.5, 0.52, 2.42, 0.04, 0.09, "glass_cool")
    slab_face("hosp_DoorTransom", "S", CF - 0.05, 0.0, 3.5, 2.98, 0.34, 0.04, 0.09, "glass_sky")
    slab_face("hosp_DoorMull", "S", CF - 0.05, 0.0, 0.12, 0.45, 2.95, 0.04, 0.14, "steel")
    for sgn in (-1, 1):
        slab_face(f"hosp_DoorPush{sgn}", "S", CF - 0.05, sgn * 0.14, 0.06, 1.05, 0.72, 0.09, 0.17, "brass")
        slab_face(f"hosp_DoorKick{sgn}", "S", CF - 0.05, sgn * 0.92, 1.46, 0.52, 0.24, 0.09, 0.12, "steel")

    # rooftop plant: enclosure, water tank, chillers, vents, antenna
    RT = 15.02
    boxm("hosp_PlantBox", -3.8, 7.2, 2.4, 12.4, RT, 16.45, "slate_dark")
    boxm("hosp_PlantBoxTop", -3.95, 7.05, 2.55, 12.55, 16.45, 16.62, "cream")
    for k in range(3):
        slab_face(f"hosp_PlantLouvre{k}", "S", 7.2, -0.7, 4.4, RT + 0.35 + k * 0.34, 0.2, 0.0, 0.06, "steel")
    slab_face("hosp_PlantBand", "S", 7.2, -0.7, 4.5, RT + 1.25, 0.08, 0.0, 0.07, "teal")
    # water tank on legs (right of roof)
    tx, ty = 4.9, 10.6
    for k, (dx, dy) in enumerate(((-0.75, -0.75), (0.75, -0.75), (0.75, 0.75), (-0.75, 0.75))):
        boxm(f"hosp_TankLeg{k}", tx + dx - 0.09, ty + dy - 0.09, tx + dx + 0.09, ty + dy + 0.09, RT, 16.55, "iron")
    boxm("hosp_TankDeck", tx - 1.25, ty - 1.25, tx + 1.25, ty + 1.25, 16.5, 16.62, "wood_dark")
    cylinder("hosp_Tank", tx, ty, 16.62, 1.12, 2.0, "wood", 10)
    cylinder("hosp_TankBand", tx, ty, 17.45, 1.15, 0.14, "iron", 10)
    cylinder("hosp_TankRoof", tx, ty, 18.62, 1.28, 0.78, "slate_dark", 10, r_top=0.06)
    # HVAC units + vents + antenna
    boxm("hosp_Hvac1", -6.9, 4.0, -4.2, 6.0, RT, 16.1, "steel")
    cylinder("hosp_Hvac1Fan", -5.55, 5.0, 16.1, 0.55, 0.2, "slate_dark", 8)
    boxm("hosp_Hvac2", -2.2, 3.6, 0.6, 5.2, RT, 15.95, "steel_dark")
    cylinder("hosp_Hvac2Fan", -0.8, 4.4, 15.95, 0.5, 0.18, "steel", 8)
    for k, (vx, vy, vh) in enumerate(((6.6, 6.0, 1.5), (7.6, 6.4, 1.1), (-7.4, 13.4, 1.7))):
        cylinder(f"hosp_Vent{k}", vx, vy, RT, 0.3, vh, "steel", 8)
        cylinder(f"hosp_VentCap{k}", vx, vy, RT + vh, 0.46, 0.16, "slate_dark", 8, r_top=0.14)
    cylinder("hosp_Antenna", -7.6, 3.2, RT, 0.06, 4.4, "steel", 6)
    boxm("hosp_AntennaBar", -8.6, 3.14, -6.6, 3.26, RT + 3.7, RT + 3.77, "steel")
    ico("hosp_AntennaBeacon", -7.6, 3.2, RT + 4.5, 0.13, 0.13, 0.13, "beacon", 1)
    # wing roof vents
    for sx in (-1, 1):
        boxm(f"hosp_WingVent{sx}", sx * 14.2 - 0.8, 6.2, sx * 14.2 + 0.8, 8.0, 11.6, 12.35, "steel_dark")
        cylinder(f"hosp_WingStack{sx}", sx * 16.6, 12.4, 11.6, 0.28, 1.15, "steel", 8)


# --------------------------------------------------------------------------- 7. bar (The Rusty Anchor)
def build_bar():
    XL, XR, Y1 = -16.0, 16.0, 15.0
    F = 0.8       # main facade
    WF = 0.55     # low left-wing facade
    EAVE = 6.3
    # plinth
    boxm("bar_Plinth", XL, 0.5, XR, Y1 + 0.1, 0.0, 0.3, "stone_dark")
    # main two-storey block + lean-to left wing
    boxm("bar_Main", -8.8, F, XR, Y1, 0.3, EAVE, "cream")
    poly_y("bar_Wing", [(XL, 0.3), (-8.8, 0.3), (-8.8, EAVE), (XL, 4.35)], WF, Y1, "cream")
    boxm("bar_WingStep", XL, 0.0, -8.8, WF, 0.0, 0.16, "stone")
    boxm("bar_WingPlinth", XL - 0.03, WF - 0.04, -8.75, Y1, 0.3, 0.95, "stone_dark")
    poly_y("bar_WingRoof", [(XL - 0.25, 4.36), (-8.72, EAVE + 0.26), (-8.72, EAVE + 0.52), (XL - 0.25, 4.62)],
           WF - 0.2, Y1 + 0.2, "slate_dark")
    # roofs: main steep gable (ridge along X) + projecting cross gable over the bay (ridge along Y)
    gable_x("bar_MainRoof", -8.8, XR, F, Y1, EAVE, 4.2, "slate_dark", ox=0.18, oy=0.25)
    boxm("bar_RidgeCap", -8.9, 7.86, 16.15, 7.98, EAVE + 4.16, EAVE + 4.32, "slate")
    GX, GW = 6.6, 6.0
    gable_y("bar_CrossRoof", GX, GW + 0.42, 0.34, Y1 + 0.15, EAVE, 3.92, "slate_dark")
    # gable front wall + half-timbering + bargeboards
    poly_y("bar_GableWall", [(GX - GW / 2, EAVE), (GX + GW / 2, EAVE), (GX, EAVE + 3.92)], F - 0.03, F + 0.06, "cream")
    poly_y("bar_BargeL", [(GX - 3.14, EAVE - 0.02), (GX - 2.94, EAVE - 0.14), (GX + 0.06, EAVE + 3.74),
                          (GX - 0.1, EAVE + 3.92)], F - 0.09, F - 0.03, "timber")
    poly_y("bar_BargeR", [(GX + 3.14, EAVE - 0.02), (GX + 3.3, EAVE - 0.14), (GX - 0.06 + 0.32, EAVE + 3.78),
                          (GX + 0.14, EAVE + 3.94)], F - 0.09, F - 0.03, "timber")
    slab_face("bar_GableTie", "S", F - 0.03, GX, GW - 0.1, EAVE - 0.04, 0.26, 0.0, 0.09, "timber")
    slab_face("bar_GablePost", "S", F - 0.03, GX, 0.22, EAVE + 0.2, 2.45, 0.0, 0.09, "timber")
    for sgn in (-1, 1):
        slab_face(f"bar_GableStrut{sgn}", "S", F - 0.03, GX + sgn * 1.55, 0.2, EAVE + 0.22, 1.7, 0.0, 0.085,
                  "timber")
        slab_face(f"bar_GableBrace{sgn}", "S", F - 0.03, GX + sgn * 0.63, 0.9, EAVE + 0.36, 0.16, 0.0, 0.08,
                  "timber")
    # half-timber framing on the main block
    slab_face("bar_FloorBeam", "S", F, 3.6, XR - (-8.8) - 0.2, 3.32, 0.24, 0.0, 0.09, "timber")
    slab_face("bar_EaveBeam", "S", F, 3.6, XR - (-8.8) - 0.1, EAVE - 0.36, 0.32, 0.0, 0.1, "timber")
    for k, pxx in enumerate((-8.64, 16.0, -1.72, 1.72, 9.85, 3.55)):
        slab_face(f"bar_Post{k}", "S", F, pxx, 0.28, 0.3, EAVE - 0.3, 0.0, 0.1, "timber")
    slab_face("bar_SillTier", "S", F, 3.6, XR - (-8.8), 0.3, 0.34, 0.0, 0.07, "stone_dark")
    # side wall beams
    slab_face("bar_SideBeamE", "E", XR, 8.0, Y1 - F - 0.3, 3.32, 0.24, 0.0, 0.08, "timber")
    slab_face("bar_SideBeamE2", "E", XR, 8.0, Y1 - F - 0.3, EAVE - 0.36, 0.32, 0.0, 0.09, "timber")
    slab_face("bar_SideBeamW", "W", XL, 7.8, Y1 - WF, 4.1, 0.2, 0.0, 0.08, "timber")

    # bay window (ground floor, project to y=0.2)
    BX, BW, BF = GX, 2.9, 0.2
    boxm("bar_BayBase", BX - BW / 2 - 0.1, BF - 0.06, BX + BW / 2 + 0.1, F + 0.02, 0.0, 0.7, "stone_dark")
    boxm("bar_BayBody", BX - BW / 2, BF, BX + BW / 2, F + 0.02, 0.7, 3.5, "cream")
    slab_face("bar_BayBeamLo", "S", BF, BX, BW, 0.7, 0.36, 0.0, 0.08, "timber")
    slab_face("bar_BayBeamHi", "S", BF, BX, BW, 3.16, 0.34, 0.0, 0.08, "timber")
    slab_face("bar_BayGlass", "S", BF, BX, BW - 0.42, 1.12, 1.98, 0.0, 0.06, "glass_warm")
    for k, dx in enumerate((-0.82, 0.0, 0.82)):
        slab_face(f"bar_BayMull{k}", "S", BF, BX + dx, 0.1, 1.06, 2.1, 0.06, 0.14, "timber")
    slab_face("bar_BaySill", "S", BF, BX, BW + 0.06, 1.0, 0.12, 0.0, 0.18, "wood_dark")
    slab_face("bar_BayHead", "S", BF, BX, BW + 0.06, 3.06, 0.12, 0.0, 0.16, "wood_dark")
    for face, plane, sgn in (("E", BX + BW / 2, 1), ("W", BX - BW / 2, -1)):
        slab_face(f"bar_BaySideGlass{face}", face, plane, (BF + F) / 2 - 0.05, 0.44, 1.12, 1.98, 0.0, 0.06, "glass_warm")
        slab_face(f"bar_BaySideSill{face}", face, plane, (BF + F) / 2, 0.58, 1.0, 0.12, 0.0, 0.12, "wood_dark")
        slab_face(f"bar_BaySideHead{face}", face, plane, (BF + F) / 2, 0.58, 3.06, 0.12, 0.0, 0.12, "wood_dark")
    gable_x("bar_BayRoof", BX - BW / 2 - 0.18, BX + BW / 2 + 0.18, BF - 0.1, F + 0.08, 3.5, 0.5, "slate_dark")

    # ground-floor and upper windows (warm lit pub panes, timber frames, teal shutters on wing)
    ground = [(-4.6, "S", F), (3.35, "S", F), (10.8, "S", F), (13.9, "S", F)]
    for k, (ux, face, plane) in enumerate(ground):
        win_frame(f"bar_GWin{k}", face, plane, ux, 1.32, 1.5, 1.72, glass="glass_warm" if k != 2 else "glass_warm_dim",
                  frame="timber", mull_v=1, mull_h=1, sill=True, bar=0.1, sill_w=0.2)
    upper = [(-6.6, 4.45), (-3.3, 4.45), (0.6, 4.45), (2.75, 4.45), (10.95, 4.45), (13.95, 4.45)]
    for k, (ux, z0) in enumerate(upper):
        win_frame(f"bar_UWin{k}", "S", F, ux, z0, 1.46 if k != 3 else 1.2, 1.5,
                  glass="glass_warm" if k in (0, 2) else ("glass_warm_dim" if k in (1, 4) else "glass"),
                  frame="timber", mull_v=1, mull_h=0, sill=True, bar=0.1, sill_w=0.2)
    # wing windows (ground floor of the low left wing) + teal shutters
    for k, ux in enumerate((-13.9, -10.5)):
        win_frame(f"bar_WWin{k}", "S", WF, ux, 1.32, 1.5, 1.65, glass="glass_warm" if k == 0 else "glass_warm_dim",
                  frame="timber", mull_v=1, mull_h=1, sill=True, bar=0.1, sill_w=0.2)
        for sgn in (-1, 1):
            slab_face(f"bar_WShutter{k}{sgn}", "S", WF, ux + sgn * 1.02, 0.38, 0.98, 2.35, 0.0, 0.07, "teal_dark")
    # gable attic window
    win_gothic("bar_GableWin", "S", F - 0.03, GX, 7.62, 1.0, 1.55, glass="glass_warm_dim", frame="timber",
               border=0.13, mull=True)
    # side + rear windows
    for face, plane in (("E", XR),):
        for k, (uy, z0, gm) in enumerate(((3.6, 1.4, "glass_warm"), (9.6, 1.4, "glass_warm_dim"),
                                          (3.6, 4.45, "glass"), (9.6, 4.45, "glass_warm_dim"))):
            win_frame(f"bar_EWin{k}", face, plane, uy, z0, 1.5, 1.55, glass=gm, frame="timber", mull_v=1,
                      mull_h=0, sill=True, bar=0.1, sill_w=0.2)
    for k, (uy, z0, gm) in enumerate(((3.6, 1.5, "glass_warm_dim"), (9.8, 1.5, "glass_warm"))):
        win_frame(f"bar_WinWSide{k}", "W", XL, uy, z0, 1.5, 1.5, glass=gm, frame="timber", mull_v=1, mull_h=0,
                  sill=True, bar=0.1, sill_w=0.2)
    for bi, bx in enumerate((-6.0, -1.5, 3.0, 7.5, 12.0)):
        win_plain(f"bar_RearWin{bi}", "N", Y1, bx, 1.6, 1.35, 1.55, glass="glass", sill="timber", mull="timber")

    # main entrance: steps + porch hood on posts + double doors + name plaque
    stairs("bar_Steps", 0.0, 3.0, 0.0, F, 0.0, 3, 0.14, "stone")
    for sgn in (-1, 1):
        px, py = sgn * 1.62, 0.16
        boxm(f"bar_PorchPostBase{sgn}", px - 0.2, py - 0.2, px + 0.2, py + 0.2, 0.0, 0.34, "stone_dark")
        boxm(f"bar_PorchPost{sgn}", px - 0.075, py - 0.075, px + 0.075, py + 0.075, 0.34, 3.3, "timber")
        slab_face(f"bar_PorchBracket{sgn}", "S", F, px, 0.12, 2.92, 0.36, 0.0, 0.5, "wood_dark")
    gable_y("bar_PorchHood", 0.0, 3.62, 0.0, 0.95, 3.32, 0.92, "slate_dark")
    poly_y("bar_PorchHoodFront", [(-1.82, 3.3), (1.82, 3.3), (0.0, 4.26)], -0.015, 0.07, "timber")
    slab_face("bar_DoorRecess", "S", F, 0.0, 2.32, 0.42, 2.46, 0.0, 0.05, "timber_dark")
    for sgn in (-1, 1):
        slab_face(f"bar_DoorJamb{sgn}", "S", F, sgn * 1.26, 0.2, 0.42, 2.56, 0.0, 0.12, "wood_deep")
        slab_face(f"bar_DoorLeaf{sgn}", "S", F, sgn * 0.57, 1.1, 0.42, 2.4, 0.06, 0.12, "wood_dark")
        slab_face(f"bar_DoorPane{sgn}", "S", F, sgn * 0.57, 0.58, 1.8, 0.62, 0.12, 0.15, "glass_warm")
        slab_face(f"bar_DoorKick{sgn}", "S", F, sgn * 0.57, 1.02, 0.42, 0.26, 0.12, 0.16, "brass_dark")
        slab_face(f"bar_DoorHandle{sgn}", "S", F, sgn * 0.1, 0.07, 1.3, 0.52, 0.12, 0.21, "brass")
    slab_face("bar_DoorLintel", "S", F, 0.0, 2.74, 2.86, 0.2, 0.0, 0.14, "wood_deep")
    plaque("bar_NamePlaque", "S", F, 0.0, 5.68, 4.3, 0.38, bg="wood_deep", letters="brass", n=8, out=0.0, block=0.56)

    # hanging anchor sign on an iron bracket (hangs clear in front of the porch, left of the doorway)
    SX = -2.65
    slab_face("bar_SignArm", "S", F, SX, 0.1, 4.8, 0.12, 0.0, 0.98, "iron")
    boxm("bar_SignArmGusset", SX - 0.05, 0.5, SX + 0.05, 0.8, 4.42, 4.8, "iron")
    ico("bar_SignArmKnob", SX, -0.22, 4.86, 0.1, 0.1, 0.1, "brass", 1)
    for k, hx in enumerate((-3.2, -2.1)):
        slab_face(f"bar_SignLink{k}", "S", -0.06, hx, 0.05, 4.66, 0.2, 0.0, 0.06, "iron")
    # board (front face plane y = -0.16)
    boxm("bar_SignBoard", -3.55, -0.16, -1.75, -0.07, 3.35, 4.68, "wood_deep")
    boxm("bar_SignBoardTrimT", -3.62, -0.2, -1.68, -0.04, 4.6, 4.72, "wood_light")
    boxm("bar_SignBoardTrimB", -3.62, -0.2, -1.68, -0.04, 3.31, 3.43, "wood_light")
    # brass anchor glyph on the board front (plane -0.16)
    disc_face("bar_AnchorRing", "S", -0.16, SX, 4.4, 0.13, 0.0, 0.055, "brass", segs=8)
    disc_face("bar_AnchorRingHole", "S", -0.16, SX, 4.4, 0.06, 0.0, 0.07, "wood_deep", segs=8)
    slab_face("bar_AnchorShank", "S", -0.16, SX, 0.11, 3.62, 0.68, 0.0, 0.055, "brass")
    slab_face("bar_AnchorStock", "S", -0.16, SX, 0.64, 4.2, 0.09, 0.0, 0.055, "brass")
    slab_face("bar_AnchorCrown", "S", -0.16, SX, 0.84, 3.52, 0.1, 0.0, 0.055, "brass")
    extrude_face("bar_AnchorFlukeL", "S", -0.16, [(SX - 0.41, 3.56), (SX - 0.64, 3.78), (SX - 0.32, 3.62)], 0.0,
                 0.055, "brass")
    extrude_face("bar_AnchorFlukeR", "S", -0.16, [(SX + 0.41, 3.56), (SX + 0.64, 3.78), (SX + 0.32, 3.62)], 0.0,
                 0.055, "brass")

    # brick chimneys
    for k, (cx, cy, z_hi, top) in enumerate(((-4.4, 7.8, 11.6, 8.3), (11.6, 7.8, 11.6, 8.3), (-12.6, 8.6, 8.5, 4.9))):
        boxm(f"bar_Chimney{k}", cx - 0.6, cy - 0.46, cx + 0.6, cy + 0.46, top, z_hi, "brick")
        boxm(f"bar_ChimneyBand{k}", cx - 0.7, cy - 0.56, cx + 0.7, cy + 0.56, z_hi - 0.42, z_hi - 0.16, "stone")
        boxm(f"bar_ChimneyCap{k}", cx - 0.66, cy - 0.52, cx + 0.66, cy + 0.52, z_hi, z_hi + 0.14, "stone_dark")
        for pi, dx in enumerate((-0.28, 0.28)):
            cylinder(f"bar_ChimneyPot{k}{pi}", cx + dx, cy, z_hi + 0.14, 0.14, 0.44, "brick_dark", 6, r_top=0.1)


# --------------------------------------------------------------------------- 8. detective_room (Ivy Court Apartments)
def build_detective_room():
    XL, XR, Y1 = -13.0, 13.0, 17.0
    Z0 = 0.3
    # three attached brick houses: A (left), C (centre / Ivy Court), B (right)
    FA, FC, FB = 1.05, 0.9, 1.0
    EA, EC, EB = 12.25, 13.3, 12.62
    boxm("det_HouseA", XL, FA, -4.4, Y1, Z0, EA, "brick_dark")
    boxm("det_HouseC", -4.4, FC, 4.4, Y1, Z0, EC, "brick_warm")
    boxm("det_HouseB", 4.4, FB, XR, Y1, Z0, EB, "brick")
    # plinth bands
    boxm("det_PlinthA", XL - 0.05, FA - 0.07, -4.4, FA + 0.1, 0.0, 0.78, "stone_dark")
    boxm("det_PlinthC", -4.4, FC - 0.07, 4.4, FC + 0.1, 0.0, 0.78, "stone_dark")
    boxm("det_PlinthB", 4.4, FB - 0.07, XR + 0.05, FB + 0.1, 0.0, 0.78, "stone_dark")

    # mansard roofs + flat slate caps
    frustum("det_MansardA", XL - 0.05, FA - 0.1, -4.35, Y1 + 0.05, EA, 0.92, 1.5, EA + 2.1, "slate_dark")
    frustum("det_MansardC", -4.45, FC - 0.1, 4.45, Y1 + 0.05, EC, 1.0, 1.55, EC + 2.35, "slate_dark")
    frustum("det_MansardB", 4.35, FB - 0.1, XR + 0.05, Y1 + 0.05, EB, 0.92, 1.5, EB + 2.1, "slate_dark")
    boxm("det_MansardCapA", XL + 0.82, FA + 1.35, -5.22, Y1 - 1.42, EA + 2.1, EA + 2.24, "slate")
    boxm("det_MansardCapC", -3.5, FC + 1.4, 3.5, Y1 - 1.52, EC + 2.35, EC + 2.5, "slate")
    boxm("det_MansardCapB", 5.22, FB + 1.35, XR - 0.82, Y1 - 1.42, EB + 2.1, EB + 2.24, "slate")
    # heavy eave cornices
    for tag, xa, xb, front, top in (("A", XL, -4.4, FA, EA), ("C", -4.4, 4.4, FC, EC), ("B", 4.4, XR, FB, EB)):
        boxm(f"det_Cornice{tag}", xa - 0.06, front - 0.16, xb + 0.06, front + 0.12, top - 0.32, top + 0.04, "cream")
        boxm(f"det_CorniceSideE{tag}", xb - 0.06, front, xb + 0.12, Y1, top - 0.32, top + 0.04, "cream")
        boxm(f"det_CorniceSideW{tag}", xa - 0.12, front, xa + 0.06, Y1, top - 0.32, top + 0.04, "cream")

    # centre: iron cresting on the mansard top + dormers, side houses: dormers
    boxm("det_CrestRail", -3.2, 2.3, 3.2, 2.38, EC + 2.72, EC + 2.8, "iron")
    for k, px in enumerate((-3.2, -1.07, 1.07, 3.2)):
        boxm(f"det_CrestPost{k}", px - 0.04, 2.3, px + 0.04, 2.38, EC + 2.42, EC + 2.76, "iron")
        pyramid(f"det_CrestTip{k}", px, 2.34, EC + 2.8, 0.07, 0.07, 0.24, "iron")
    dormers = [(-10.55, FA, EA, "brick_dark"), (-6.85, FA, EA, "brick_dark"), (7.0, FB, EB, "brick"),
               (10.4, FB, EB, "brick"), (-2.35, FC, EC, "brick_warm"), (2.35, FC, EC, "brick_warm")]
    for k, (dx, front, eave, wall) in enumerate(dormers):
        y0 = front + 0.1
        boxm(f"det_Dormer{k}", dx - 0.58, y0, dx + 0.58, y0 + 1.2, eave + 0.38, eave + 1.62, wall)
        gable_y(f"det_DormerRoof{k}", dx, 1.44, y0 - 0.12, y0 + 1.32, eave + 1.62, 0.42, "slate")
        poly_y(f"det_DormerFace{k}", [(dx - 0.66, eave + 1.6), (dx + 0.66, eave + 1.6), (dx, eave + 1.98)],
               y0 - 0.1, y0 + 0.02, "cream")
        slab_face(f"det_DormerGlass{k}", "S", y0, dx, 0.74, eave + 0.68, 0.76, 0.0, 0.05,
                  "glass_teal" if k % 2 else "glass_cool")
        slab_face(f"det_DormerSill{k}", "S", y0, dx, 0.92, eave + 0.6, 0.12, 0.0, 0.13, "cream")
        slab_face(f"det_DormerMull{k}", "S", y0, dx, 0.06, eave + 0.68, 0.76, 0.05, 0.09, "cream")

    # centre bay window stack above the entrance (x -1.25..1.25, projects to y=0.18)
    BX0, BX1, BXF = -1.25, 1.25, 0.18
    boxm("det_BayBody", BX0, BXF, BX1, FC + 0.02, 3.95, 12.35, "brick_warm")
    boxm("det_BayCorbel", BX0 + 0.12, BXF + 0.14, BX1 - 0.12, FC + 0.02, 3.55, 3.95, "stone_dark")
    boxm("det_BayCap", BX0 - 0.18, BXF - 0.12, BX1 + 0.18, FC + 0.04, 12.35, 12.58, "slate_dark")
    for k, zz in enumerate((3.95, 6.82, 9.62, 12.2)):
        boxm(f"det_BayBand{k}", BX0 - 0.06, BXF - 0.06, BX1 + 0.06, BXF + 0.06, zz, zz + 0.17, "cream")
    for k, dx in enumerate((BX0, BX1)):
        boxm(f"det_BayPilaster{k}", dx - 0.11, BXF - 0.05, dx + 0.11, BXF + 0.1, 3.95, 12.35, "cream")
    for k, z0 in enumerate((4.5, 7.28, 10.08)):
        gm = "pale_blue" if k == 0 else ("glass_cool" if k == 1 else "glass_warm_dim")
        win_frame(f"det_BayWin{k}", "S", BXF, 0.0, z0, 1.62, 1.95, glass=gm, frame="cream", mull_v=1, mull_h=1,
                  sill=True, bar=0.1, sill_w=0.2)

    # centre entrance: steps, stone surround, hood, door, sign plaque
    stairs("det_Steps", 0.0, 2.4, 0.0, FC, 0.0, 3, 0.14, "stone")
    for sgn in (-1, 1):
        boxm(f"det_DoorJamb{sgn}", sgn * 0.84 - 0.15, FC - 0.12, sgn * 0.84 + 0.15, FC + 0.04, 0.42, 2.95, "cream")
        boxm(f"det_HoodBracket{sgn}", sgn * 1.14 - 0.1, FC - 0.38, sgn * 1.14 + 0.1, FC + 0.02, 2.96, 3.16, "stone_dark")
    boxm("det_DoorLintel", -1.12, FC - 0.13, 1.12, FC + 0.04, 2.8, 3.04, "cream")
    boxm("det_DoorHood", -1.42, FC - 0.46, 1.42, FC + 0.04, 3.14, 3.32, "stone_light")
    slab_face("det_DoorLeaf", "S", FC, 0.0, 1.42, 0.42, 2.38, 0.0, 0.08, "wood_deep")
    slab_face("det_DoorTransom", "S", FC, 0.0, 1.42, 2.48, 0.3, 0.0, 0.07, "glass_teal")
    for k, dx in enumerate((-0.4, 0.0, 0.4)):
        slab_face(f"det_DoorTransomBar{k}", "S", FC, dx, 0.05, 2.48, 0.3, 0.07, 0.1, "brass_dark")
    slab_face("det_DoorPanel1", "S", FC, 0.0, 0.9, 1.5, 0.62, 0.08, 0.1, "wood_dark")
    slab_face("det_DoorPanel2", "S", FC, 0.0, 0.9, 0.72, 0.58, 0.08, 0.1, "wood_dark")
    slab_face("det_DoorHandle", "S", FC, 0.44, 0.06, 1.18, 0.42, 0.08, 0.17, "brass")
    slab_face("det_DoorKick", "S", FC, 0.0, 1.4, 0.42, 0.16, 0.08, 0.11, "brass_dark")
    plaque("det_Sign", "S", FC, 0.0, 3.76, 2.8, 0.42, bg="ink_dark", letters="brass", n=8, out=0.0, block=0.58)

    # corner quoin strips
    for k, (qx, front, sign) in enumerate(((XL, FA, -1), (-4.4, FC, -1), (4.4, FC, 1), (XR, FB, 1))):
        xa, xb = (qx - 0.06, qx + 0.34) if sign < 0 else (qx - 0.34, qx + 0.06)
        boxm(f"det_Quoin{k}", xa, front - 0.05, xb, front + 0.22, 0.78, 12.1, "cream")

    # windows: side houses (2 cols x 3 upper rows), centre house (2 cols x 3 upper + ground), ground side windows
    for sx, plane, tag in ((-1, FA, "A"), (1, FB, "B")):
        for ci, xcol in enumerate((6.3, 11.1)):
            for ri, z0 in enumerate((4.45, 7.25, 9.92)):
                gm = ("glass_warm_dim" if (sx == 1 and ci == 1 and ri == 1) else
                      ("glass_teal" if (ci + ri) % 3 == 0 else ("glass_cool" if (ci + ri) % 3 == 1 else "glass")))
                win_frame(f"det_Win{tag}{ci}_{ri}", "S", plane, sx * xcol, z0, 1.2, 1.92, glass=gm, frame="cream",
                          mull_v=0, mull_h=0, sill=True, bar=0.11)
        # ground floor windows beside the side doors
        win_frame(f"det_GWin{tag}", "S", plane, sx * 11.15, 1.72, 1.2, 1.9, glass="glass_warm_dim" if sx < 0 else "glass",
                  frame="cream", mull_v=0, mull_h=0, sill=True, bar=0.11)
        win_frame(f"det_GWin2{tag}", "S", plane, sx * 6.25, 1.72, 1.2, 1.9, glass="glass", frame="cream",
                  mull_v=0, mull_h=0, sill=True, bar=0.11)
        # side doors (A at x=-8.7 on FA, B at x=8.7 on FB)
        dx = sx * 8.72
        slab_face(f"det_SideDoor{tag}", "S", plane, dx, 1.15, 0.42, 2.32, 0.0, 0.07, "wood_dark")
        slab_face(f"det_SideDoorPanel{tag}", "S", plane, dx, 0.8, 1.55, 0.55, 0.07, 0.09, "wood_deep")
        slab_face(f"det_SideDoorTransom{tag}", "S", plane, dx, 1.15, 2.46, 0.26, 0.0, 0.06, "glass_teal")
        boxm(f"det_SideDoorLintel{tag}", dx - 0.78, plane - 0.09, dx + 0.78, plane + 0.04, 2.72, 2.92, "cream")
        slab_face(f"det_SideDoorHandle{tag}", "S", plane, dx + sx * 0.38, 0.05, 1.15, 0.32, 0.07, 0.15, "brass")
        stairs(f"det_SideSteps{tag}", dx, 1.9, 0.0, plane, 0.0, 2, 0.21, "stone")
    for sx in (-1, 1):
        for ri, z0 in enumerate((1.62, 4.45, 7.25, 10.05)):
            gm = ("glass_warm_dim" if (sx == -1 and ri == 0) else
                  ("glass_cool" if (ri + (0 if sx < 0 else 1)) % 2 == 0 else "glass_teal"))
            win_frame(f"det_CWin{sx}_{ri}", "S", FC, sx * 2.95, z0, 1.1, 1.92 if ri else 1.85, glass=gm,
                      frame="cream", mull_v=1 if ri == 0 else 0, mull_h=0, sill=True, bar=0.11)
    # upper centre windows are at x=±2.95, which overlaps bay? bay spans -1.25..1.25, ok.
    # side elevations (plain windows)
    for face, plane in (("E", XR), ("W", XL)):
        for bi, by in enumerate((5.4, 11.8)):
            for ri, z0 in enumerate((4.45, 7.25, 10.0)):
                win_plain(f"det_SideWin{face}{bi}_{ri}", face, plane, by, z0, 1.05, 1.75,
                          glass="glass_warm_dim" if (bi == 1 and ri == 1) else "glass", sill="cream")
    for bi, bx in enumerate((-8.0, -2.8, 2.8, 8.0)):
        for ri, z0 in enumerate((2.2, 7.4)):
            win_plain(f"det_RearWin{bi}_{ri}", "N", Y1, bx, z0, 1.15, 1.7, glass="glass", sill="cream")

    # iron fire escape on the right house (3 balconies + drop ladders)
    FX0, FX1, FY0, FY1 = 5.35, 9.55, 0.17, FB + 0.04
    for k, z in enumerate((4.1, 6.9, 9.6)):
        boxm(f"det_FE_Deck{k}", FX0, FY0, FX1, FY1, z, z + 0.07, "iron")
        boxm(f"det_FE_TopRail{k}", FX0, FY0, FX1, FY0 + 0.06, z + 0.95, z + 1.0, "iron")
        boxm(f"det_FE_MidRail{k}", FX0, FY0, FX1, FY0 + 0.05, z + 0.5, z + 0.55, "iron")
        for bi in range(5):
            bx_ = FX0 + bi * (FX1 - FX0 - 0.05) / 4.0
            boxm(f"det_FE_Bar{k}_{bi}", bx_, FY0, bx_ + 0.05, FY0 + 0.05, z + 0.07, z + 0.98, "iron")
        for si, sx_ in enumerate((FX0, FX1 - 0.05)):
            boxm(f"det_FE_SideRail{k}{si}", sx_, FY0, sx_ + 0.05, FY1, z + 0.95, z + 1.0, "iron")
            for bi in range(2):
                by_ = FY0 + 0.1 + bi * 0.52
                boxm(f"det_FE_SideBar{k}{si}{bi}", sx_, by_, sx_ + 0.05, by_ + 0.05, z + 0.07, z + 0.98, "iron")
        # support bracket under the deck centre
        boxm(f"det_FE_Bracket{k}", (FX0 + FX1) / 2.0 - 0.06, FY0 + 0.2, (FX0 + FX1) / 2.0 + 0.06, FY1, z - 0.26, z, "iron")
    # ladders: ground->deck0, deck0->deck1, deck1->deck2 (left of centre)
    lx = 7.85
    for k, (za, zb) in enumerate(((0.32, 4.1), (4.17, 6.9), (6.97, 9.6))):
        for si, sx_ in enumerate((lx - 0.22, lx + 0.17)):
            boxm(f"det_FE_Rail{k}{si}", sx_, FY0 - 0.02, sx_ + 0.05, FY0 + 0.05, za, zb, "iron")
        for ri in range(2):
            rz = za + (zb - za) * (ri + 0.5) / 2.0
            boxm(f"det_FE_Rung{k}{ri}", lx - 0.2, FY0, lx + 0.2, FY0 + 0.05, rz, rz + 0.05, "iron")

    # brick chimneys on party walls
    for k, (cx, cy, top, z_hi, base_z) in enumerate(((-4.4, 9.2, 16.2, 17.0, 12.4), (4.4, 9.2, 16.2, 17.0, 12.4),
                                                     (-12.55, 9.2, 15.4, 16.2, 11.9), (12.55, 9.2, 15.2, 16.0, 11.9))):
        boxm(f"det_Chimney{k}", cx - 0.48, cy - 0.7, cx + 0.48, cy + 0.7, base_z, z_hi, "brick")
        boxm(f"det_ChimneyBand{k}", cx - 0.58, cy - 0.8, cx + 0.58, cy + 0.8, z_hi - 0.5, z_hi - 0.22, "stone")
        boxm(f"det_ChimneyCap{k}", cx - 0.54, cy - 0.76, cx + 0.54, cy + 0.76, z_hi, z_hi + 0.16, "stone_dark")
        for pi, dy in enumerate((-0.35, 0.35)):
            cylinder(f"det_ChimneyPot{k}{pi}", cx, cy + dy, z_hi + 0.16, 0.15, 0.5, "brick_dark", 6, r_top=0.11)

    # ivy climbing the left corner of house A
    for k, (ix, iz, r) in enumerate(((-12.45, 1.05, 0.52), (-12.15, 2.25, 0.45), (-12.42, 3.35, 0.42),
                                     (-12.0, 4.5, 0.4), (-12.35, 5.55, 0.36), (-11.75, 6.4, 0.3))):
        ico(f"det_Ivy{k}", ix, FA - 0.04, iz, r, 0.14, r * 1.05, "ivy" if k % 2 == 0 else "leaf_dark", 1,
            rot=k * 0.7)


# --------------------------------------------------------------------------- ground helpers + 9-11 grounds
def ground_base(prefix, w, h=90.0):
    boxm(prefix + "_BasePlinth", 0.0, 0.0, w, h, -1.25, -0.3, "plinth")
    boxm(prefix + "_BaseEarth", 0.0, 0.0, w, h, -0.3, 0.0, "earth")


def z_disc(name, cx, cy, rx, ry, z0, z1, mat, segs=12, rot=0.0):
    poly = [(cx + rx * math.cos(rot + 2 * math.pi * i / segs), cy + ry * math.sin(rot + 2 * math.pi * i / segs))
            for i in range(segs)]
    return extrude_poly(name, poly, "z", z0, z1, mat)


def wall_with_piers(name, x0, y0, x1, y1, h=1.9, thick=0.7, mat="stone", cap="stone_light", cap_h=0.16,
                    z0=0.10, spacing=11.5, pier_h=0.62, pier_scale=1.34):
    dx, dy = x1 - x0, y1 - y0
    if abs(dx) >= abs(dy):
        lo, hi, fixed = min(x0, x1), max(x0, x1), (y0 + y1) / 2.0
        boxm(name + "_wall", lo, fixed - thick / 2.0, hi, fixed + thick / 2.0, z0, z0 + h, mat)
        boxm(name + "_cap", lo, fixed - thick / 2.0 - 0.09, hi, fixed + thick / 2.0 + 0.09, z0 + h, z0 + h + cap_h, cap)
        n = int((hi - lo) // spacing)
        for k in range(n):
            cx = lo + (hi - lo) * (k + 1) / (n + 1)
            if cx - lo < 0.9 or hi - cx < 0.9:
                continue
            s = thick * pier_scale
            boxm(f"{name}_pier{k}", cx - s / 2.0, fixed - s / 2.0, cx + s / 2.0, fixed + s / 2.0, z0,
                 z0 + h + pier_h, mat)
            boxm(f"{name}_piercap{k}", cx - s / 2.0 - 0.08, fixed - s / 2.0 - 0.08, cx + s / 2.0 + 0.08,
                 fixed + s / 2.0 + 0.08, z0 + h + pier_h, z0 + h + pier_h + 0.14, cap)
            pyramid(f"{name}_pierpin{k}", cx, fixed, z0 + h + pier_h + 0.14, s * 0.45, s * 0.45, 0.3, cap)
    else:
        lo, hi, fixed = min(y0, y1), max(y0, y1), (x0 + x1) / 2.0
        boxm(name + "_wall", fixed - thick / 2.0, lo, fixed + thick / 2.0, hi, z0, z0 + h, mat)
        boxm(name + "_cap", fixed - thick / 2.0 - 0.09, lo, fixed + thick / 2.0 + 0.09, hi, z0 + h, z0 + h + cap_h, cap)
        n = int((hi - lo) // spacing)
        for k in range(n):
            cy = lo + (hi - lo) * (k + 1) / (n + 1)
            if cy - lo < 0.9 or hi - cy < 0.9:
                continue
            s = thick * pier_scale
            boxm(f"{name}_pier{k}", fixed - s / 2.0, cy - s / 2.0, fixed + s / 2.0, cy + s / 2.0, z0,
                 z0 + h + pier_h, mat)
            boxm(f"{name}_piercap{k}", fixed - s / 2.0 - 0.08, cy - s / 2.0 - 0.08, fixed + s / 2.0 + 0.08,
                 cy + s / 2.0 + 0.08, z0 + h + pier_h, z0 + h + pier_h + 0.14, cap)
            pyramid(f"{name}_pierpin{k}", fixed, cy, z0 + h + pier_h + 0.14, s * 0.45, s * 0.45, 0.3, cap)


def gate_pillar(name, x, y, s=1.5, h=3.7, z0=0.0, body="stone", cap="stone_light", lantern=True):
    boxm(name + "_base", x - s / 2.0 - 0.14, y - s / 2.0 - 0.14, x + s / 2.0 + 0.14, y + s / 2.0 + 0.14, z0,
         z0 + 0.5, "stone_dark")
    boxm(name + "_body", x - s / 2.0, y - s / 2.0, x + s / 2.0, y + s / 2.0, z0 + 0.5, z0 + h, body)
    boxm(name + "_band", x - s / 2.0 - 0.07, y - s / 2.0 - 0.07, x + s / 2.0 + 0.07, y + s / 2.0 + 0.07,
         z0 + h - 0.42, z0 + h - 0.2, cap)
    boxm(name + "_cap", x - s / 2.0 - 0.13, y - s / 2.0 - 0.13, x + s / 2.0 + 0.13, y + s / 2.0 + 0.13, z0 + h,
         z0 + h + 0.2, cap)
    pyramid(name + "_pin", x, y, z0 + h + 0.2, s * 0.34, s * 0.34, 0.62, cap)
    if lantern:
        zt = z0 + h + 0.82
        boxm(name + "_lampCollar", x - 0.19, y - 0.19, x + 0.19, y + 0.19, zt, zt + 0.12, "iron")
        boxm(name + "_lampGlass", x - 0.15, y - 0.15, x + 0.15, y + 0.15, zt + 0.12, zt + 0.5, "lamp_amber")
        pyramid(name + "_lampCap", x, y, zt + 0.5, 0.2, 0.2, 0.2, "iron", rot=math.pi / 4)
    else:
        ico(name + "_ball", x, y, z0 + h + 0.94, 0.22, 0.22, 0.22, "brass", 1)


def parapet_roof(tag, xa, xb, front, back, z0, h=0.52, inset=0.2, t=0.34, wall="cream", cap="stone_light",
                 deck="slate_dark", over=0.07):
    """Flat parapet roof ring (4 walls + 4 copings) around a dark deck slab."""
    x0, x1 = xa + inset, xb - inset
    y0, y1 = front + inset, back - inset
    zt = z0 + h
    boxm(f"{tag}_ParF", x0, y0, x1, y0 + t, z0, zt, wall)
    boxm(f"{tag}_ParB", x0, y1 - t, x1, y1, z0, zt, wall)
    boxm(f"{tag}_ParW", x0, y0 + t, x0 + t, y1 - t, z0, zt, wall)
    boxm(f"{tag}_ParE", x1 - t, y0 + t, x1, y1 - t, z0, zt, wall)
    boxm(f"{tag}_CopF", x0 - over, y0 - over, x1 + over, y0 + t + over, zt, zt + 0.15, cap)
    boxm(f"{tag}_CopB", x0 - over, y1 - t - over, x1 + over, y1 + over, zt, zt + 0.15, cap)
    boxm(f"{tag}_CopW", x0 - over, y0 + t, x0 + t + over, y1 - t, zt, zt + 0.15, cap)
    boxm(f"{tag}_CopE", x1 - t - over, y0 + t, x1 + over, y1 - t, zt, zt + 0.15, cap)
    boxm(f"{tag}_Deck", x0 + t - 0.03, y0 + t - 0.03, x1 - t + 0.03, y1 - t + 0.03, z0, z0 + 0.2, deck)


def hedge_run(name, x0, y0, x1, y1, h=1.0, thick=0.9, z0=0.10, step=2.5, seed=0, mat="hedge", light="hedge_light"):
    rng = random.Random(seed)
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    rot = math.atan2(dy, dx)
    box(name + "_body", (x0 + x1) / 2.0, (y0 + y1) / 2.0, z0, L, thick, h, mat, rot=rot)
    n = max(2, int(round(L / step)))
    for k in range(n):
        t = (k + 0.5) / n
        px, py = x0 + dx * t, y0 + dy * t
        rr = min(step * 0.48, L / n * 0.62)
        ico(f"{name}_lump{k}", px + rng.uniform(-0.18, 0.18), py + rng.uniform(-0.12, 0.12), z0 + h * 0.72,
            rr * 1.25, thick * 0.56, h * 0.5, light if k % 2 else mat, 1, rot=rot + rng.uniform(-0.3, 0.3))


def flower_bed(name, cx, cy, w, d, z0=0.12, cols=("flower_red", "flower_gold", "flower_cream"), seed=0, rows=None,
               border=None):
    rng = random.Random(seed)
    boxm(name + "_soil", cx - w / 2.0, cy - d / 2.0, cx + w / 2.0, cy + d / 2.0, z0, z0 + 0.13, "soil")
    if border:
        boxm(name + "_borderB", cx - w / 2.0 - 0.12, cy - d / 2.0 - 0.12, cx + w / 2.0 + 0.12, cy - d / 2.0, z0,
             z0 + 0.22, border)
        boxm(name + "_borderT", cx - w / 2.0 - 0.12, cy + d / 2.0, cx + w / 2.0 + 0.12, cy + d / 2.0 + 0.12, z0,
             z0 + 0.22, border)
        boxm(name + "_borderL", cx - w / 2.0 - 0.12, cy - d / 2.0, cx - w / 2.0, cy + d / 2.0, z0, z0 + 0.22, border)
        boxm(name + "_borderR", cx + w / 2.0, cy - d / 2.0, cx + w / 2.0 + 0.12, cy + d / 2.0, z0, z0 + 0.22, border)
    nx = max(1, int(w / 0.85))
    ny = rows if rows is not None else (2 if d >= 1.9 else 1)
    k = 0
    for j in range(ny):
        for i in range(nx):
            px = cx - w / 2.0 + (i + 0.5) * w / nx + rng.uniform(-0.16, 0.16)
            py = cy - d / 2.0 + (j + 0.5) * d / ny + rng.uniform(-0.14, 0.14)
            r = rng.uniform(0.2, 0.3)
            ico(f"{name}_bloom{k}", px, py, z0 + 0.13 + r * 0.7, r, r, r * 0.85, cols[(i + j * 2 + k) % len(cols)], 1)
            k += 1


def plot_pad(name, x0, y0, x1, y1, margin=0.7, pad="paving_dark", top="paving", edge="stone_light"):
    boxm(name + "_pad", x0 - margin, y0 - margin, x1 + margin, y1 + margin, 0.0, 0.22, pad)
    boxm(name + "_top", x0 - margin + 0.22, y0 - margin + 0.22, x1 + margin - 0.22, y1 + margin - 0.22, 0.22, 0.235,
         top)
    t = 0.08
    boxm(name + "_outS", x0 - t, y0 - t, x1 + t, y0 + t, 0.235, 0.28, edge)
    boxm(name + "_outN", x0 - t, y1 - t, x1 + t, y1 + t, 0.235, 0.28, edge)
    boxm(name + "_outW", x0 - t, y0 - t, x0 + t, y1 + t, 0.235, 0.28, edge)
    boxm(name + "_outE", x1 - t, y0 - t, x1 + t, y1 + t, 0.235, 0.28, edge)


def b_foot(pid, x_off_m):
    b = BUILDINGS[pid]
    fx, fy, fw, fh = b["footprint"]
    return (fx / 10.0 - x_off_m, wy(fy + fh), (fx + fw) / 10.0 - x_off_m, wy(fy))


def add_tree(prefix, idx, x, y, s, kind, leaf="leaf", leaf2="leaf_light"):
    if kind == "cone":
        tree_cone(f"{prefix}_Tree{idx}", x, y, s, leaf=leaf if leaf != "leaf" else "leaf_dark",
                  leaf2=leaf2 if leaf2 != "leaf_light" else "leaf")
    else:
        tree_round(f"{prefix}_Tree{idx}", x, y, s, leaf=leaf, leaf2=leaf2, seed=1000 + idx * 7)


def fountain(name, cx, cy, z=0.17, s=1.0):
    z_disc(name + "_Step0", cx, cy, 4.15 * s, 4.15 * s, z, z + 0.16, "stone_dark", segs=12)
    z_disc(name + "_Step1", cx, cy, 3.65 * s, 3.65 * s, z + 0.16, z + 0.30, "stone", segs=12)
    cylinder(name + "_Basin", cx, cy, z + 0.3, 3.05 * s, 0.74, "stone", 12)
    cylinder(name + "_Rim", cx, cy, z + 1.04, 3.26 * s, 0.18, "stone_light", 12)
    cylinder(name + "_Water", cx, cy, z + 1.22, 2.62 * s, 0.055, "water", 12)
    cylinder(name + "_Ripple0", cx, cy, z + 1.27, 1.35 * s, 0.02, "water_light", 10)
    cylinder(name + "_Ripple1", cx, cy, z + 1.29, 0.62 * s, 0.02, "water_light", 8)
    cylinder(name + "_Pedestal", cx, cy, z + 1.28, 0.5 * s, 1.22, "stone", 8)
    cylinder(name + "_Bowl", cx, cy, z + 2.5, 1.38 * s, 0.14, "stone_light", 10)
    cylinder(name + "_BowlWater", cx, cy, z + 2.64, 1.06 * s, 0.05, "water_light", 10)
    cylinder(name + "_Stem", cx, cy, z + 2.69, 0.26 * s, 0.5, "stone", 8)
    lathe(name + "_Finial", cx, cy, [(0.1 * s, z + 3.18), (0.36 * s, z + 3.28), (0.44 * s, z + 3.40),
                                     (0.28 * s, z + 3.58), (0.12 * s, z + 3.66), (0.17 * s, z + 3.8), (0.0, z + 3.98)],
          10, "brass")
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        jx, jy = cx + 1.22 * s * math.cos(a), cy + 1.22 * s * math.sin(a)
        cylinder(f"{name}_Jet{k}", jx, jy, z + 1.32, 0.07 * s, 1.2, "water_light", 5)


def build_campus_ground():
    W, H = 140.0, 90.0
    ground_base("campus", W, H)
    boxm("campus_Lawn", 0.6, 0.6, W - 0.6, H - 0.6, 0.0, 0.10, "grass")
    # tonal lawn beds
    for k, (px, py, pr, pm) in enumerate(((16, 79, 8.5, "grass_dark"), (28, 86, 4.2, "grass_dark"),
                                          (112, 69, 9.5, "grass_dark"), (124, 13, 7.5, "grass_dark"),
                                          (10, 27, 6.5, "grass_dark"), (72, 9, 7.0, "grass_light"),
                                          (131, 51, 5.0, "grass_light"))):
        z_disc(f"campus_LawnTone{k}", px, py, pr, pr * 0.72, 0.0, 0.114, pm, segs=10)
    # plan paths (ribbons straight from world.plan_paths.campus)
    for pid, pts in district_local_paths("campus"):
        ribbon("campus_Path_" + pid, pts, 2.6, 0.0, 0.165, "path")
    # paved circular quad + fountain at exact search point (700,430) -> (70,47)
    z_disc("campus_QuadOuter", 70.0, 47.0, 8.95, 8.95, 0.0, 0.158, "paving_dark", segs=14)
    z_disc("campus_QuadInner", 70.0, 47.0, 8.2, 8.2, 0.0, 0.176, "paving", segs=14)
    z_disc("campus_QuadBand", 70.0, 47.0, 6.6, 6.6, 0.176, 0.182, "paving_dark", segs=14)
    fountain("campus_Fountain", 70.0, 47.0, 0.182, 1.0)
    # building plot pads
    for bid in ("university", "library", "server_room", "lobby", "police_station"):
        plot_pad("campus_Pad_" + bid, *b_foot(bid, 0.0))
    # bench at exact search point (342,320) -> (34.2,58.0)
    bx, by = wx(SEARCH_POINTS["campus_bench"]["pos"][0]), wy(SEARCH_POINTS["campus_bench"]["pos"][1])
    boxm("campus_BenchPad", bx - 1.9, by - 1.3, bx + 1.9, by + 1.3, 0.10, 0.17, "paving")
    for nm, xa, ya, xb, yb in (("S", bx - 1.98, by - 1.38, bx + 1.98, by - 1.3), ("N", bx - 1.98, by + 1.3, bx + 1.98, by + 1.38),
                               ("W", bx - 1.98, by - 1.38, bx - 1.9, by + 1.38), ("E", bx + 1.9, by - 1.38, bx + 1.98, by + 1.38)):
        boxm("campus_BenchPadEdge" + nm, xa, ya, xb, yb, 0.10, 0.2, "stone_dark")
    bench_prop("campus_Bench", bx, by, rot=0.0, z0=0.17)
    # second scenic bench facing the quad fountain
    bench_prop("campus_FountainBench", 59.9, 53.6, rot=1.02, z0=0.176)

    # boundary walls + east gate (exact seam opening Y 36.8..53.2 -> pillars just outside the opening)
    wall_with_piers("campus_WallW", 0.5, 0.5, 0.5, 89.5, h=1.75, thick=0.68, spacing=12.5)
    wall_with_piers("campus_WallN", 0.85, 89.5, 139.5, 89.5, h=1.75, thick=0.68, spacing=12.6)
    wall_with_piers("campus_WallS", 0.5, 0.5, 139.5, 0.5, h=1.35, thick=0.68, spacing=12.8)
    wall_with_piers("campus_WallES", 139.5, 0.85, 139.5, 36.05, h=1.75, thick=0.68, spacing=11.0)
    wall_with_piers("campus_WallEN", 139.5, 53.95, 139.5, 89.15, h=1.75, thick=0.68, spacing=11.0)
    gate_pillar("campus_EastGatePillarS", 139.5, 36.05, s=1.5, h=3.65, lantern=True)
    gate_pillar("campus_EastGatePillarN", 139.5, 53.95, s=1.5, h=3.65, lantern=True)

    # hedges + flower beds + benches plantings
    hedge_run("campus_HedgeN1", 4.0, 88.2, 50.0, 88.2, h=1.0, thick=0.9, seed=11)
    hedge_run("campus_HedgeN2", 86.0, 88.2, 132.0, 88.2, h=1.0, thick=0.9, seed=12)
    hedge_run("campus_HedgeW1", 1.75, 7.0, 1.75, 30.0, h=1.0, thick=0.9, seed=13)
    hedge_run("campus_HedgeW2", 1.75, 64.0, 1.75, 84.0, h=1.0, thick=0.9, seed=14)
    beds = [
        ("LobbyL", 104.3, 29.5, 2.6, 1.2, ("flower_red", "flower_gold")),
        ("LobbyR", 108.5, 29.5, 2.6, 1.2, ("flower_cream", "flower_red")),
        ("PoliceL", 36.4, 29.5, 2.8, 1.2, ("flower_gold", "flower_teal")),
        ("PoliceR", 51.0, 29.5, 2.8, 1.2, ("flower_red", "flower_cream")),
        ("LibraryL", 7.8, 51.35, 2.6, 1.3, ("flower_lilac", "flower_cream")),
        ("LibraryR", 25.6, 51.35, 2.6, 1.3, ("flower_red", "flower_gold")),
        ("BenchL", 30.5, 60.3, 2.3, 1.2, ("flower_red", "flower_cream")),
        ("BenchR", 37.9, 60.3, 2.3, 1.2, ("flower_gold", "flower_lilac")),
        ("QuadL", 61.8, 57.8, 2.8, 1.3, ("flower_red", "flower_gold", "flower_teal")),
        ("QuadR", 86.6, 56.0, 2.8, 1.3, ("flower_cream", "flower_lilac", "flower_gold")),
    ]
    for k, (tag, fx, fy, fw, fd, cols) in enumerate(beds):
        flower_bed(f"campus_Bed{tag}", fx, fy, fw, fd, z0=0.11, cols=cols, seed=20 + k)
    # lamp posts
    lamps = [(67.6, 22.4), (72.4, 34.6), (54.8, 48.9), (40.6, 59.4), (46.8, 33.6), (83.6, 54.6),
             (68.2, 65.6), (98.6, 30.4), (123.6, 30.0), (135.8, 41.0), (49.6, 62.4), (17.6, 37.2)]
    for k, (lx, ly) in enumerate(lamps):
        lamp_post(f"campus_Lamp{k}", lx, ly, z0=0.10, h=3.7, double=(k in (2, 5)))
    # trees (round autumn mix + conifers)
    trees = [
        (8.5, 75.0, 1.2, "round", "leaf_gold"), (14.0, 80.8, 1.3, "round", "leaf"), (19.8, 75.4, 1.1, "round", "leaf_amber"),
        (9.5, 85.2, 1.1, "cone", "leaf_dark"), (24.5, 86.0, 1.15, "round", "leaf_rust"), (5.6, 70.6, 1.0, "cone", "leaf"),
        (84.0, 63.6, 1.25, "round", "leaf"), (91.2, 70.8, 1.3, "round", "leaf_gold"), (98.6, 64.8, 1.15, "round", "leaf_amber"),
        (106.2, 72.4, 1.25, "round", "leaf"), (114.6, 66.2, 1.15, "cone", "leaf_dark"), (122.0, 74.2, 1.25, "round", "leaf_rust"),
        (130.2, 68.0, 1.1, "round", "leaf"), (134.6, 79.0, 1.05, "cone", "leaf"), (84.6, 83.6, 1.1, "cone", "leaf_dark"),
        (92.4, 86.2, 1.0, "cone", "leaf"), (119.2, 85.2, 1.1, "round", "leaf_gold"), (128.2, 84.2, 1.05, "round", "leaf"),
        (133.4, 60.4, 1.0, "round", "leaf_amber"), (118.6, 36.8, 1.2, "round", "leaf"), (126.2, 44.2, 1.2, "round", "leaf_gold"),
        (121.4, 52.8, 1.15, "round", "leaf_amber"), (131.6, 31.6, 1.0, "cone", "leaf_dark"),
        (103.8, 12.2, 1.25, "round", "leaf_gold"), (113.8, 18.6, 1.15, "round", "leaf"), (123.8, 10.6, 1.2, "round", "leaf_amber"),
        (132.8, 17.2, 1.05, "cone", "leaf"), (135.2, 6.8, 1.05, "round", "leaf_rust"), (102.0, 4.2, 0.95, "cone", "leaf_dark"),
        (8.2, 46.0, 1.2, "round", "leaf_gold"), (4.9, 36.4, 1.05, "cone", "leaf"), (13.0, 29.2, 1.15, "round", "leaf"),
        (13.6, 18.2, 1.2, "round", "leaf_amber"), (12.0, 8.4, 1.05, "cone", "leaf_dark"), (24.2, 12.2, 1.15, "round", "leaf_gold"),
        (21.8, 24.6, 1.1, "round", "leaf"), (30.8, 62.2, 1.12, "round", "leaf_gold"), (37.8, 62.4, 1.18, "round", "leaf_amber"),
        (64.2, 6.8, 1.15, "round", "leaf"), (75.2, 4.6, 0.95, "cone", "leaf_dark"), (82.4, 9.2, 1.1, "round", "leaf_gold"),
        (88.4, 15.4, 1.05, "round", "leaf"), (62.4, 22.4, 1.1, "round", "leaf"), (5.4, 54.6, 1.05, "round", "leaf_rust"),
    ]
    for k, (tx, ty, ts, tk, lf) in enumerate(trees):
        add_tree("campus", k, tx, ty, ts, tk, lf)
    # boundary shrubs
    for k, (shx, shy, shs) in enumerate(((3.2, 40.4, 1.0), (3.2, 46.6, 1.1), (3.2, 58.2, 0.95), (3.4, 86.0, 1.0),
                                         (140.4 - 3.0, 60.0, 1.0), (140.4 - 3.0, 84.4, 1.1), (12.0, 88.3, 0.9),
                                         (60.0, 88.2, 0.95), (72.0, 88.2, 0.9), (112.0, 88.3, 0.95))):
        bush(f"campus_Bush{k}", shx, shy, shs)


def build_courtyard_garden():
    W, H = 120.0, 90.0
    ground_base("courtyard", W, H)
    boxm("court_Lawn", 0.6, 0.6, W - 0.6, H - 0.6, 0.0, 0.10, "grass")
    for k, (px, py, pr, pm) in enumerate(((16, 18, 9.5, "grass_dark"), (98, 14, 10.5, "grass_dark"),
                                          (14, 72, 8.0, "grass_dark"), (50, 82, 8.5, "grass_light"),
                                          (56, 22, 7.5, "grass_light"), (112, 56, 5.5, "grass_dark"))):
        z_disc(f"court_LawnTone{k}", px, py, pr, pr * 0.72, 0.0, 0.114, pm, segs=10)
    for pid, pts in district_local_paths("courtyard"):
        ribbon("court_Path_" + pid, pts, 2.5, 0.0, 0.165, "path")
    # bench pad at exact courtyard_bench point (346,288 local) -> bench at (34.6, 61.2)
    bx, by = wx(SEARCH_POINTS["courtyard_bench"]["local_pos"][0]), wy(SEARCH_POINTS["courtyard_bench"]["local_pos"][1])
    z_disc("court_BenchPad", bx, by + 0.1, 2.7, 2.0, 0.10, 0.17, "paving", segs=10)
    z_disc("court_BenchPadRim", bx, by + 0.1, 2.95, 2.22, 0.10, 0.15, "stone_dark", segs=10)
    bench_prop("court_Bench", bx, by, rot=0.0, z0=0.17)
    # spawn junction medallion (spawn 1800,360 -> local 40,54)
    z_disc("court_JunctionRim", 40.0, 54.0, 3.3, 3.3, 0.0, 0.158, "paving_dark", segs=12)
    z_disc("court_Junction", 40.0, 54.0, 2.8, 2.8, 0.0, 0.176, "paving", segs=12)

    # perimeter walls with exact seam gate gaps: west Y 36.8..53.2 ; east Y 31.0..47.0
    w_h = 2.25
    wall_with_piers("court_WallW1", 0.5, 0.85, 0.5, 36.05, h=w_h, thick=0.75, spacing=10.5)
    wall_with_piers("court_WallW2", 0.5, 53.95, 0.5, 89.15, h=w_h, thick=0.75, spacing=10.5)
    wall_with_piers("court_WallE1", 119.5, 0.85, 119.5, 30.25, h=w_h, thick=0.75, spacing=10.5)
    wall_with_piers("court_WallE2", 119.5, 47.75, 119.5, 89.15, h=w_h, thick=0.75, spacing=10.5)
    wall_with_piers("court_WallS", 0.85, 0.5, 119.15, 0.5, h=w_h, thick=0.75, spacing=10.5)
    wall_with_piers("court_WallN", 0.85, 89.5, 119.15, 89.5, h=w_h, thick=0.75, spacing=10.5)
    gate_pillar("court_WestGatePillarS", 0.5, 36.05, s=1.55, h=3.8, lantern=True)
    gate_pillar("court_WestGatePillarN", 0.5, 53.95, s=1.55, h=3.8, lantern=True)
    gate_pillar("court_EastGatePillarS", 119.5, 30.25, s=1.55, h=3.8, lantern=True)
    gate_pillar("court_EastGatePillarN", 119.5, 47.75, s=1.55, h=3.8, lantern=True)

    # formal parterre garden (NE quadrant): clipped box edging, soil beds, blooms, centre sundial plinth
    PX0, PX1, PY0, PY1 = 68.0, 108.0, 64.5, 84.0
    hedge_run("court_ParterreS1", PX0, PY0, 84.0, PY0, h=0.55, thick=0.55, z0=0.10, step=2.4, seed=31)
    hedge_run("court_ParterreS2", 92.0, PY0, PX1, PY0, h=0.55, thick=0.55, z0=0.10, step=2.4, seed=32)
    hedge_run("court_ParterreN", PX0, PY1, PX1, PY1, h=0.55, thick=0.55, z0=0.10, step=2.4, seed=33)
    hedge_run("court_ParterreW", PX0, PY0, PX0, PY1, h=0.55, thick=0.55, z0=0.10, step=2.4, seed=34)
    hedge_run("court_ParterreE", PX1, PY0, PX1, PY1, h=0.55, thick=0.55, z0=0.10, step=2.4, seed=35)
    # gravel walks inside parterre (cross) + 4 beds
    boxm("court_ParterreWalkEW", PX0 + 0.3, 73.9, PX1 - 0.3, 75.8, 0.10, 0.135, "path_light")
    boxm("court_ParterreWalkNS", 87.7, PY0 + 0.3, 89.5, PY1 - 0.3, 0.10, 0.137, "path_light")
    for k, (bcx, bcy, cols) in enumerate(((77.6, 69.2, ("flower_red", "flower_cream", "flower_crimson" if "flower_crimson" in PALETTE else "flower_red")),
                                          (98.4, 69.2, ("flower_gold", "flower_lilac", "flower_cream")),
                                          (77.6, 80.0, ("flower_teal", "flower_cream", "flower_gold")),
                                          (98.4, 80.0, ("flower_lilac", "flower_red", "flower_cream")))):
        flower_bed(f"court_ParterreBed{k}", bcx, bcy, 16.4, 6.4, z0=0.10, cols=cols, seed=40 + k, rows=2)
    # centre sundial on the parterre crossing
    cylinder("court_SundialBase", 88.6, 74.85, 0.137, 0.72, 0.28, "stone_dark", 8)
    cylinder("court_SundialShaft", 88.6, 74.85, 0.417, 0.28, 0.85, "stone", 8, r_top=0.2)
    cylinder("court_SundialDial", 88.6, 74.85, 1.267, 0.52, 0.12, "stone_light", 10)
    boxm("court_SundialGnomon", 88.56, 74.82, 88.66, 75.1, 1.387, 1.76, "brass")

    # rose arch over the garden walk near (66, 45)
    AX, AY = 66.0, 45.0
    ang = math.atan2(-2.0, 16.0)
    nx, ny = -math.sin(ang), math.cos(ang)
    for sgn in (-1, 1):
        ppx, ppy = AX + sgn * nx * 1.95, AY + sgn * ny * 1.95
        boxm(f"court_ArchFoot{sgn}", ppx - 0.16, ppy - 0.16, ppx + 0.16, ppy + 0.16, 0.10, 0.32, "stone_dark")
        box(f"court_ArchPost{sgn}", ppx, ppy, 0.32, 0.14, 0.14, 2.25, "wood_dark", rot=ang)
        ico(f"court_ArchRoseA{sgn}", ppx, ppy, 1.4, 0.42, 0.42, 0.55, "leaf" if sgn < 0 else "ivy", 1, rot=ang)
        ico(f"court_ArchRoseB{sgn}", ppx + sgn * nx * 0.1, ppy + sgn * ny * 0.1, 2.2, 0.36, 0.36, 0.44, "leaf_light", 1)
        for ri, (rz, rc) in enumerate(((1.25, "flower_red"), (1.75, "flower_cream"), (2.45, "flower_red"))):
            ico(f"court_ArchBloom{sgn}{ri}", ppx, ppy - 0.16, rz, 0.16, 0.14, 0.16, rc, 1)
    box("court_ArchBeam", AX, AY, 2.52, 4.5, 0.14, 0.14, "wood_dark", rot=ang + math.pi / 2.0)
    for k, off in enumerate((-0.62, -0.31, 0.0, 0.31, 0.62)):
        box(f"court_ArchSlat{k}", AX + math.cos(ang) * off, AY + math.sin(ang) * off, 2.66, 0.9, 0.09, 0.09,
            "wood_dark", rot=ang)
        if k in (0, 2, 4):
            ico(f"court_ArchLeaf{k}", AX + math.cos(ang) * off, AY + math.sin(ang) * off, 2.78, 0.42, 0.36, 0.26,
                "leaf_light" if k != 2 else "ivy", 1)
            ico(f"court_ArchRose{k}", AX + math.cos(ang) * off + 0.15, AY + math.sin(ang) * off - 0.12, 2.9, 0.15,
                0.14, 0.14, "flower_red" if k % 4 == 0 else "flower_cream", 1)

    # flower beds near bench
    flower_bed("court_BedBenchL", 30.4, 62.6, 2.6, 1.5, z0=0.11, cols=("flower_red", "flower_cream", "flower_gold"), seed=51,
               border="hedge")
    flower_bed("court_BedBenchR", 38.8, 62.6, 2.6, 1.5, z0=0.11, cols=("flower_gold", "flower_cream", "flower_red"), seed=52,
               border="hedge")
    flower_bed("court_BedWest", 9.0, 44.0, 4.0, 2.2, z0=0.11, cols=("flower_cream", "flower_lilac", "flower_gold"), seed=53,
               rows=2)
    flower_bed("court_BedEast", 102.0, 44.4, 4.6, 2.2, z0=0.11, cols=("flower_red", "flower_gold", "flower_cream"), seed=54,
               rows=2)

    # lamp posts along the walks
    lamps = [(13.6, 44.2), (30.6, 50.6), (38.0, 63.4), (56.6, 43.2), (78.2, 41.0), (100.6, 38.2),
             (111.0, 39.6), (26.0, 52.6), (64.0, 76.0), (116.0, 60.0)]
    for k, (lx, ly) in enumerate(lamps):
        lamp_post(f"court_Lamp{k}", lx, ly, z0=0.10, h=3.5, double=(k in (3, 4)))

    # trees (lush autumn garden)
    trees = [
        (8.0, 12.0, 1.25, "round", "leaf"), (18.4, 7.6, 1.1, "cone", "leaf_dark"), (29.0, 13.5, 1.2, "round", "leaf_gold"),
        (12.0, 25.0, 1.15, "round", "leaf_amber"), (24.0, 28.5, 1.25, "round", "leaf"), (33.0, 20.4, 1.05, "cone", "leaf"),
        (38.2, 30.2, 1.15, "round", "leaf_rust"), (9.6, 34.0, 1.1, "round", "leaf"), (22.0, 39.6, 1.05, "cone", "leaf_dark"),
        (30.0, 40.4, 1.1, "round", "leaf_gold"), (8.2, 68.4, 1.25, "round", "leaf_amber"), (16.4, 77.2, 1.2, "round", "leaf"),
        (26.0, 71.6, 1.1, "cone", "leaf"), (12.0, 84.2, 1.1, "round", "leaf_gold"), (24.0, 84.6, 1.05, "round", "leaf_rust"),
        (37.0, 80.2, 1.3, "round", "leaf"), (46.0, 72.6, 1.15, "round", "leaf_gold"), (57.0, 78.4, 1.2, "round", "leaf_amber"),
        (52.0, 65.4, 1.05, "cone", "leaf_dark"), (62.6, 68.6, 1.05, "round", "leaf"), (58.0, 86.2, 1.0, "round", "leaf_gold"),
        (25.6, 57.6, 1.05, "round", "leaf"), (9.0, 55.4, 1.1, "round", "leaf_rust"), (16.0, 59.8, 1.0, "cone", "leaf"),
        (5.2, 62.6, 1.05, "round", "leaf"), (114.4, 62.0, 1.15, "round", "leaf_gold"), (113.8, 86.2, 1.05, "cone", "leaf_dark"),
        (111.0, 56.2, 1.1, "round", "leaf"), (72.0, 86.6, 1.0, "round", "leaf_rust"), (100.0, 87.0, 1.0, "cone", "leaf"),
        (70.0, 24.4, 1.2, "round", "leaf"), (82.0, 15.2, 1.25, "round", "leaf_gold"), (74.4, 8.2, 1.05, "cone", "leaf_dark"),
        (94.0, 22.2, 1.15, "round", "leaf_amber"), (104.0, 12.6, 1.2, "round", "leaf"), (112.0, 23.6, 1.05, "round", "leaf_rust"),
        (100.0, 31.6, 1.05, "cone", "leaf"), (88.0, 32.0, 1.1, "round", "leaf"), (113.2, 10.2, 1.05, "round", "leaf_gold"),
        (61.8, 30.6, 1.15, "round", "leaf"), (78.2, 29.8, 1.15, "round", "leaf_gold"), (104.4, 30.4, 1.1, "round", "leaf"),
        (4.8, 6.6, 1.05, "cone", "leaf"), (114.6, 36.4, 1.0, "round", "leaf_amber"), (32.0, 86.4, 1.0, "round", "leaf"),
    ]
    for k, (tx, ty, ts, tk, lf) in enumerate(trees):
        add_tree("court", k, tx, ty, ts, tk, lf)
    # hedge strips inside south & north walls
    hedge_run("court_HedgeS", 8.0, 2.6, 112.0, 2.6, h=0.95, thick=0.85, seed=61, step=3.0)
    hedge_run("court_HedgeN1", 6.0, 87.0, 52.0, 87.0, h=0.9, thick=0.85, seed=62, step=3.0)


def build_town_street():
    W, H = 120.0, 90.0
    base_rng = random.Random(3401)
    ground_base("town", W, H)
    # --- harbour water (south edge) + quay wall
    boxm("town_Water", 0.6, 0.6, W - 0.6, 16.55, 0.0, 0.10, "water")
    for k, (x0, x1, y0, y1, mat) in enumerate(((8, 26, 5.4, 6.1, "water_light"), (38, 54, 10.2, 10.9, "water_light"),
                                               (64, 82, 4.0, 4.7, "water_dark"), (86, 104, 11.2, 11.9, "water_light"),
                                               (20, 32, 13.2, 13.8, "water_dark"), (66, 80, 13.8, 14.5, "water_light"),
                                               (110, 118, 6.5, 7.2, "water_dark"), (4, 12, 11.0, 11.6, "water_light"))):
        boxm(f"town_Ripple{k}", x0, y0, x1, y1, 0.10, 0.115, mat)
    boxm("town_QuayWall", 0.6, 16.55, W - 0.6, 17.55, 0.0, 0.52, "quay")
    boxm("town_QuayCoping", 0.5, 16.45, W - 0.5, 17.68, 0.52, 0.66, "stone")
    # mooring posts in the water along the quay
    for k, px in enumerate((16.0, 40.0, 70.0, 104.0)):
        cylinder(f"town_MoorPost{k}", px, 16.05, 0.02, 0.17, 1.5, "wood_dark", 6, r_top=0.14)
        cylinder(f"town_MoorPostBand{k}", px, 16.05, 1.2, 0.19, 0.12, "iron", 6)

    # --- promenade (Y 17.68..30) + kerb + cobbled street (exact rect X 2..118, Y 30..50)
    boxm("town_Promenade", 0.6, 17.68, W - 0.6, 30.0, 0.0, 0.13, "paving")
    boxm("town_PromBandA", 0.6, 21.6, W - 0.6, 22.0, 0.13, 0.145, "paving_dark")
    boxm("town_PromBandB", 0.6, 27.2, W - 0.6, 27.6, 0.13, 0.145, "paving_dark")
    boxm("town_Street", 2.0, 30.0, 118.0, 50.0, 0.0, 0.16, "cobble")
    boxm("town_KerbS", 1.7, 29.72, 118.3, 30.14, 0.0, 0.25, "stone_light")
    boxm("town_KerbN", 1.9, 49.88, 118.1, 50.3, 0.0, 0.25, "stone_light")
    boxm("town_ApproachW", 0.6, 30.0, 2.0, 50.0, 0.0, 0.155, "paving")
    boxm("town_ApproachE", 118.0, 30.0, W - 0.6, 50.0, 0.0, 0.155, "paving")
    # gutters + scattered cobble tone patches (all same-height flat inlays)
    boxm("town_GutterA", 2.3, 36.15, 117.7, 36.45, 0.16, 0.178, "cobble_dark")
    boxm("town_GutterB", 2.3, 43.35, 117.7, 43.65, 0.16, 0.178, "cobble_dark")
    for k in range(30):
        pw = base_rng.uniform(2.2, 4.6)
        ph = base_rng.uniform(1.0, 1.7)
        px = base_rng.uniform(4.0 + pw / 2, 116.0 - pw / 2)
        py = base_rng.uniform(30.8 + ph / 2, 49.2 - ph / 2)
        if 35.9 < py < 36.7 or 43.1 < py < 43.9:
            continue
        mat = "cobble_light" if k % 3 == 0 else "cobble_dark"
        boxm(f"town_CobblePatch{k}", px - pw / 2, py - ph / 2, px + pw / 2, py + ph / 2, 0.16, 0.172, mat)
    # lanes from world.plan_paths.town + door spurs
    for pid, pts in district_local_paths("town"):
        ribbon("town_Path_" + pid, pts, 2.7, 0.0, 0.205, "path_light")
    for pid, dx in (("hospital", 25.5), ("bar", 65.0), ("detective_room", 99.0)):
        ribbon(f"town_Path_door_{pid}", [(dx, 45.0), (dx, 50.15)], 2.5, 0.0, 0.21, "path_light")

    # --- north forecourt + backlot lawn
    boxm("town_Forecourt", 0.6, 50.3, W - 0.6, 68.0, 0.0, 0.12, "paving")
    boxm("town_ForecourtBand", 0.6, 67.6, W - 0.6, 68.0, 0.12, 0.145, "paving_dark")
    boxm("town_Backlot", 0.6, 68.0, W - 0.6, 89.4, 0.0, 0.10, "grass")
    for k, (px, py, pr, pm) in enumerate(((20, 79, 9.0, "grass_dark"), (62, 80, 8.5, "grass_dark"), (100, 79, 8.0, "grass_light"),
                                          (4.5, 60.0, 3.4, "grass_dark"))):
        z_disc(f"town_LawnTone{k}", px, py, pr, pr * 0.68, 0.0, 0.114, pm, segs=10)
    # plot pads for the 3 town buildings + lot dividers (low garden walls between yards)
    for bid in ("hospital", "bar", "detective_room"):
        plot_pad("town_Pad_" + bid, *b_foot(bid, 260.0))
    for k, (gx, gy0, gy1) in enumerate(((47.0, 68.0, 74.0), (83.4, 66.0, 74.0), (114.4, 68.0, 76.0))):
        wall_with_piers(f"town_YardWall{k}", gx, gy0, gx, gy1, h=1.3, thick=0.55, spacing=4.0, pier_h=0.3, pier_scale=1.3)

    # --- boundary walls: west stubs + gate pillars at exact seam opening Y 31.0..47.0 ; east + north
    wall_with_piers("town_WallW1", 0.5, 17.68, 0.5, 29.5, h=1.8, thick=0.7, spacing=6.0)
    wall_with_piers("town_WallW2", 0.5, 48.5, 0.5, 89.15, h=1.85, thick=0.7, spacing=11.0)
    wall_with_piers("town_WallE", 119.5, 17.68, 119.5, 89.15, h=1.85, thick=0.7, spacing=11.5)
    wall_with_piers("town_WallN", 0.85, 89.5, 119.15, 89.5, h=1.85, thick=0.7, spacing=11.5)
    gate_pillar("town_WestGatePillarS", 0.5, 30.25, s=1.55, h=3.8, lantern=True)
    gate_pillar("town_WestGatePillarN", 0.5, 47.75, s=1.55, h=3.8, lantern=True)
    # quay corner posts at the harbour mouth
    for k, (qx, qy) in enumerate(((0.62, 0.62), (119.38, 0.62))):
        boxm(f"town_HarbourPost{k}", qx - 0.42, qy - 0.42, qx + 0.42, qy + 0.42, 0.0, 1.15, "quay")
        boxm(f"town_HarbourPostCap{k}", qx - 0.5, qy - 0.5, qx + 0.5, qy + 0.5, 1.15, 1.3, "stone")

    # --- quay furniture: bollards, crates, barrels, boats
    for k, px in enumerate((8.0, 20.0, 32.0, 44.0, 56.0, 68.0, 80.0, 92.0, 104.0, 114.0)):
        cylinder(f"town_Bollard{k}", px, 18.15, 0.13, 0.2, 0.6, "iron", 6)
        ico(f"town_BollardCap{k}", px, 18.15, 0.8, 0.24, 0.24, 0.22, "iron", 1)
    for k, (cx, cy, sx, sy, sz, rot) in enumerate(((55.4, 19.2, 1.0, 0.8, 0.75, 0.1), (56.6, 19.3, 0.85, 0.85, 0.62, -0.2),
                                                   (55.8, 19.25, 0.72, 0.66, 0.55, 0.35))):
        zc = 0.13 + (0.75 if k == 2 else 0.0)
        box(f"town_Crate{k}", cx, cy, zc, sx, sy, sz, "wood_dark", rot=rot)
        box(f"town_CrateBand{k}", cx, cy, zc + sz - 0.1, sx + 0.04, sy + 0.04, 0.1, "wood", rot=rot)
    for k, (bx, by) in enumerate(((61.0, 19.4), (61.95, 19.0))):
        cylinder(f"town_Barrel{k}", bx, by, 0.13, 0.32, 0.82, "wood_dark", 8)
        cylinder(f"town_BarrelBandA{k}", bx, by, 0.32, 0.335, 0.08, "iron", 8)
        cylinder(f"town_BarrelBandB{k}", bx, by, 0.72, 0.335, 0.08, "iron", 8)
    boat_fishing("town_BoatA", 30.0, 8.6, 0.14, 1.0)
    boat_row("town_BoatB", 86.0, 8.2, -0.22, 1.0)
    boat_row("town_BoatC", 64.0, 12.6, 0.5, 0.78)

    # --- lamp posts: quay-side + kerb-side
    for k, lx in enumerate((12.0, 34.0, 58.0, 82.0, 106.0)):
        lamp_post(f"town_QuayLamp{k}", lx, 19.4, z0=0.13, h=3.5, double=False)
    for k, lx in enumerate((20.0, 44.0, 68.0, 92.0, 114.5)):
        lamp_post(f"town_KerbLamp{k}", lx, 29.25, z0=0.25, h=3.9, double=(k in (1, 3)))
    # promenade planters with small trees
    for k, (px, py) in enumerate(((42.0, 20.4), (94.0, 20.6))):
        boxm(f"town_Planter{k}", px - 0.85, py - 0.85, px + 0.85, py + 0.85, 0.13, 0.62, "stone_dark")
        boxm(f"town_PlanterSoil{k}", px - 0.68, py - 0.68, px + 0.68, py + 0.68, 0.62, 0.68, "soil")
        tree_round(f"town_PlanterTree{k}", px, py, 0.78, leaf="leaf_gold" if k == 0 else "leaf_amber", leaf2="leaf_light",
                   z0=0.66, seed=71 + k)

    # --- trees in the backlot
    trees = [
        (10.0, 78.4, 1.2, "round", "leaf_gold"), (17.4, 76.2, 1.1, "round", "leaf"), (27.6, 82.0, 1.25, "round", "leaf_amber"),
        (37.6, 75.0, 1.15, "round", "leaf"), (46.6, 82.6, 1.1, "cone", "leaf_dark"), (56.0, 76.4, 1.2, "round", "leaf_gold"),
        (64.4, 84.2, 1.05, "round", "leaf"), (74.2, 74.4, 1.15, "round", "leaf_rust"), (84.2, 82.2, 1.2, "round", "leaf"),
        (94.0, 75.8, 1.15, "round", "leaf_amber"), (103.2, 83.2, 1.05, "cone", "leaf_dark"), (110.2, 76.2, 1.2, "round", "leaf_gold"),
        (116.2, 84.2, 1.05, "round", "leaf"), (4.6, 84.4, 1.0, "cone", "leaf"), (36.0, 86.8, 1.0, "round", "leaf_rust"),
        (70.0, 87.0, 1.0, "cone", "leaf"), (99.0, 87.0, 1.0, "round", "leaf_gold"),
    ]
    for k, (tx, ty, ts, tk, lf) in enumerate(trees):
        add_tree("town", k, tx, ty, ts, tk, lf)
    # ivy/bushes by walls
    for k, (bx, by, bs) in enumerate(((4.0, 70.2, 0.9), (116.0, 70.4, 0.95), (60.0, 70.2, 0.85), (80.0, 70.4, 0.9),
                                      (24.0, 87.6, 0.9), (88.0, 87.6, 0.9), (114.5, 40.8, 0.85))):
        bush(f"town_Bush{k}", bx, by, bs)


def boat_fishing(name, cx, cy, rot=0.0, s=1.0):
    c, sn = math.cos(rot), math.sin(rot)

    def rp(lx, ly):
        return cx + (lx * c - ly * sn) * s, cy + (lx * sn + ly * c) * s

    L, Wd = 5.0, 1.9
    box(f"{name}_hull", cx, cy, 0.06, L, Wd, 0.6, "wood_dark", rot=rot)
    bow = [rp(L / 2, -Wd / 2), rp(L / 2 + 1.25, 0.0), rp(L / 2, Wd / 2)]
    extrude_poly(f"{name}_bow", bow, "z", 0.08, 0.62, "wood_dark")
    for sgn in (-1, 1):
        gx, gy = rp(0.0, sgn * (Wd / 2 - 0.05))
        box(f"{name}_gunwale{sgn}", gx, gy, 0.62, L, 0.14, 0.12, "wood_light", rot=rot)
    for k, lx in enumerate((-1.4, 0.0, 1.3)):
        tx, ty = rp(lx, 0.0)
        box(f"{name}_thwart{k}", tx, ty, 0.5, 0.36, Wd - 0.25, 0.09, "wood_light", rot=rot)
    deck_x, deck_y = rp(-0.4, 0.0)
    box(f"{name}_deck", deck_x, deck_y, 0.66, 2.2, Wd - 0.2, 0.08, "wood", rot=rot)
    cab_x, cab_y = rp(-1.0, 0.0)
    box(f"{name}_cabin", cab_x, cab_y, 0.72, 1.25, 1.25, 0.95, "cream", rot=rot)
    box(f"{name}_cabinRoof", cab_x, cab_y, 1.67, 1.45, 1.45, 0.12, "teal_dark", rot=rot)
    # wheelhouse front windows
    for sgn in (-1, 1):
        wx_, wy_ = rp(-0.36, sgn * 0.32)
        box(f"{name}_cabWin{sgn}", wx_, wy_, 1.08, 0.08, 0.4, 0.36, "glass_cool", rot=rot)
    mx, my = rp(-1.7, 0.0)
    cylinder(f"{name}_mast", mx, my, 0.72, 0.06, 3.1, "wood_dark", 6)
    box(f"{name}_yard", mx, my, 2.55, 0.07, 1.5, 0.07, "wood_dark", rot=rot)
    fx_, fy_ = rp(1.2, 0.35)
    box(f"{name}_crate", fx_, fy_, 0.6, 0.55, 0.5, 0.45, "wood", rot=rot + 0.2)
    z_disc(f"{name}_wake", cx, cy, 4.6 * s, 2.0 * s, 0.10, 0.115, "water_light", segs=10, rot=rot + 0.3)


def boat_row(name, cx, cy, rot=0.0, s=1.0):
    c, sn = math.cos(rot), math.sin(rot)

    def rp(lx, ly):
        return cx + (lx * c - ly * sn) * s, cy + (lx * sn + ly * c) * s

    L, Wd = 4.0, 1.5
    box(f"{name}_hull", cx, cy, 0.08, L, Wd, 0.48, "wood_dark", rot=rot)
    for sgn in (-1, 1):
        bow = [rp(L / 2, sgn * Wd / 2), rp(L / 2 + 0.95, sgn * 0.06), rp(L / 2, 0.0)]
        extrude_poly(f"{name}_bow{sgn}", bow, "z", 0.1, 0.56, "wood_dark")
        gx, gy = rp(0.0, sgn * (Wd / 2 - 0.05))
        box(f"{name}_gunwale{sgn}", gx, gy, 0.54, L, 0.12, 0.1, "wood_light", rot=rot)
    for k, lx in enumerate((-1.1, 0.1, 1.1)):
        tx, ty = rp(lx, 0.0)
        box(f"{name}_thwart{k}", tx, ty, 0.4, 0.3, Wd - 0.22, 0.08, "wood_light", rot=rot)
    ox, oy = rp(0.15, 0.0)
    box(f"{name}_oarR", ox, oy, 0.48, 0.08, Wd + 1.0, 0.06, "wood", rot=rot + 0.1)
    z_disc(f"{name}_wake", cx, cy, 3.8 * s, 1.7 * s, 0.10, 0.115, "water_light", segs=10, rot=rot - 0.2)


# --------------------------------------------------------------------------- 12. crestwood_hall_interior
def _int_wall_x(name, y, x0, x1, gaps, h, t, z0=0.05, cap="wood_light", mat="cream"):
    segs = []
    cur = x0
    for cx, w in sorted(gaps):
        a, b = cx - w / 2.0, cx + w / 2.0
        if a > cur + 0.02:
            segs.append((cur, a))
        cur = max(cur, b)
    if cur < x1 - 0.02:
        segs.append((cur, x1))
    for i, (a, b) in enumerate(segs):
        boxm(f"{name}_w{i}", a, y - t / 2.0, b, y + t / 2.0, z0, z0 + h, mat)
        boxm(f"{name}_cap{i}", a - 0.02, y - t / 2.0 - 0.03, b + 0.02, y + t / 2.0 + 0.03, z0 + h, z0 + h + 0.05, cap)
    for i, (cx, w) in enumerate(sorted(gaps)):
        for sgn in (-1, 1):
            px = cx + sgn * (w / 2.0 + 0.05)
            boxm(f"{name}_post{i}_{sgn}", px - 0.06, y - t / 2.0 - 0.035, px + 0.06, y + t / 2.0 + 0.035, z0,
                 z0 + h + 0.14, "wood_deep")
        boxm(f"{name}_lintel{i}", cx - w / 2.0 - 0.11, y - t / 2.0 - 0.035, cx + w / 2.0 + 0.11, y + t / 2.0 + 0.035,
             z0 + h, z0 + h + 0.13, "wood_deep")


def _int_wall_y(name, x, y0, y1, h, t, z0=0.05, cap="wood_light", mat="cream"):
    boxm(name + "_w", x - t / 2.0, y0, x + t / 2.0, y1, z0, z0 + h, mat)
    boxm(name + "_cap", x - t / 2.0 - 0.03, y0 - 0.02, x + t / 2.0 + 0.03, y1 + 0.02, z0 + h, z0 + h + 0.05, cap)


def _bed_i(p, x, y, blanket, pillow="cream", z=0.05):
    boxm(p + "_frame", x - 0.53, y - 1.05, x + 0.53, y + 1.05, z, z + 0.22, "wood_dark")
    boxm(p + "_mattress", x - 0.47, y - 0.98, x + 0.47, y + 0.98, z + 0.22, z + 0.38, "cream")
    boxm(p + "_blanket", x - 0.49, y - 0.98, x + 0.49, y + 0.3, z + 0.38, z + 0.47, blanket)
    boxm(p + "_fold", x - 0.49, y + 0.22, x + 0.49, y + 0.38, z + 0.38, z + 0.49, "paper")
    boxm(p + "_pillow", x - 0.3, y + 0.6, x + 0.3, y + 0.93, z + 0.38, z + 0.53, pillow)
    boxm(p + "_head", x - 0.56, y + 0.98, x + 0.56, y + 1.08, z, z + 0.8, "wood")


def _desk_i(p, x, y, z=0.05, w=1.4, d=0.62, top="wood", legs="wood_dark"):
    boxm(p + "_top", x - w / 2.0, y - d / 2.0, x + w / 2.0, y + d / 2.0, z + 0.72, z + 0.78, top)
    boxm(p + "_ped", x - w / 2.0 + 0.05, y - d / 2.0 + 0.04, x - w / 2.0 + 0.45, y + d / 2.0 - 0.04, z, z + 0.72, legs)
    boxm(p + "_legR", x + w / 2.0 - 0.12, y - d / 2.0 + 0.04, x + w / 2.0 - 0.04, y + d / 2.0 - 0.04, z, z + 0.72, legs)


def _chair_i(p, x, y, mat, z=0.05, back="N"):
    boxm(p + "_seat", x - 0.24, y - 0.24, x + 0.24, y + 0.24, z + 0.42, z + 0.48, mat)
    boxm(p + "_legs", x - 0.2, y - 0.2, x + 0.2, y + 0.2, z, z + 0.42, "wood_dark")
    if back == "N":
        boxm(p + "_back", x - 0.24, y + 0.2, x + 0.24, y + 0.27, z + 0.48, z + 1.02, mat)
    elif back == "S":
        boxm(p + "_back", x - 0.24, y - 0.27, x + 0.24, y - 0.2, z + 0.48, z + 1.02, mat)
    elif back == "E":
        boxm(p + "_back", x + 0.2, y - 0.24, x + 0.27, y + 0.24, z + 0.48, z + 1.02, mat)
    else:
        boxm(p + "_back", x - 0.27, y - 0.24, x - 0.2, y + 0.24, z + 0.48, z + 1.02, mat)


def _shelf_i(p, x, y, w=1.1, h=1.55, colors=("teal", "red", "cream", "amber"), z=0.05, d=0.3, side=-1):
    boxm(p + "_body", x - w / 2.0, y - d / 2.0, x + w / 2.0, y + d / 2.0, z, z + h, "wood_dark")
    y0, y1 = (y - d / 2.0 - 0.03, y - d / 2.0 + 0.06) if side < 0 else (y + d / 2.0 - 0.06, y + d / 2.0 + 0.03)
    for k in range(4):
        zz = z + 0.2 + k * (h - 0.28) / 4.0
        boxm(f"{p}_row{k}", x - w / 2.0 + 0.06, y0, x + w / 2.0 - 0.06, y1, zz, zz + (h - 0.28) / 4.0 - 0.09,
             colors[k % len(colors)])


def _wardrobe_i(p, x, y, z=0.05, w=0.95, d=0.5, h=1.7, mat="wood_dark", door="wood", side=-1):
    boxm(p + "_body", x - w / 2.0, y - d / 2.0, x + w / 2.0, y + d / 2.0, z, z + h, mat)
    y0, y1 = (y - d / 2.0 - 0.025, y - d / 2.0 + 0.01) if side < 0 else (y + d / 2.0 - 0.01, y + d / 2.0 + 0.025)
    for sgn in (-1, 1):
        xa, xb = sorted((x + sgn * w / 4.0 - w / 4.0 + 0.035, x + sgn * w / 4.0 + w / 4.0 - 0.035))
        boxm(f"{p}_door{sgn}", xa, y0, xb, y1, z + 0.1, z + h - 0.12, door)


def _plant_i(p, x, y, s=1.0, z=0.05):
    cylinder(p + "_pot", x, y, z, 0.17 * s, 0.34 * s, "amber", 8)
    cylinder(p + "_stem", x, y, z + 0.3 * s, 0.035 * s, 0.32 * s, "wood_dark", 5)
    ico(p + "_leafA", x, y, z + 0.84 * s, 0.32 * s, 0.32 * s, 0.3 * s, "leaf", 1)
    ico(p + "_leafB", x + 0.18 * s, y - 0.1 * s, z + 0.7 * s, 0.2 * s, 0.2 * s, 0.19 * s, "leaf_light", 1)


def _rug_i(p, x, y, w, d, mat, border=None, z=0.062):
    boxm(p, x - w / 2.0, y - d / 2.0, x + w / 2.0, y + d / 2.0, z - 0.012, z + 0.02, mat)
    if border:
        t = 0.08
        boxm(p + "_bS", x - w / 2.0, y - d / 2.0, x + w / 2.0, y - d / 2.0 + t, z + 0.02, z + 0.03, border)
        boxm(p + "_bN", x - w / 2.0, y + d / 2.0 - t, x + w / 2.0, y + d / 2.0, z + 0.02, z + 0.03, border)
        boxm(p + "_bW", x - w / 2.0, y - d / 2.0 + t, x - w / 2.0 + t, y + d / 2.0 - t, z + 0.02, z + 0.03, border)
        boxm(p + "_bE", x + w / 2.0 - t, y - d / 2.0 + t, x + w / 2.0, y + d / 2.0 - t, z + 0.02, z + 0.03, border)


def build_crestwood_hall_interior():
    R = LAYOUT["rooms"]
    Z = 0.05
    ZT = Z + 0.014
    IDS = list(R.keys()) + ["corridor"]
    shell = new_collection("Hall_Shell")
    cols = {rid: new_collection("Room_" + rid) for rid in IDS}

    # ---- shell: base slab, outer walls (cutaway 1.3 m), partitions (1.05 m) with real door gaps from the layout
    set_collection(shell)
    boxm("hall_Base", 0.0, 0.0, 32.0, 18.0, -0.55, 0.0, "leg")
    boxm("hall_BasePlinth", -0.16, -0.16, 32.16, 18.16, -0.78, -0.55, "void")
    # outer walls
    fdoor = LAYOUT["front_door"]
    fdx, fdw = fdoor["pos_m"][0], fdoor["width"]
    boxm("wall_south_a", 0.4, 0.4, fdx - fdw / 2.0, 0.8, Z, Z + 1.3, "cream")
    boxm("wall_south_b", fdx + fdw / 2.0, 0.4, 31.6, 0.8, Z, Z + 1.3, "cream")
    boxm("wall_south_a_cap", 0.38, 0.37, fdx - fdw / 2.0, 0.83, Z + 1.3, Z + 1.35, "wood_light")
    boxm("wall_south_b_cap", fdx + fdw / 2.0, 0.37, 31.62, 0.83, Z + 1.3, Z + 1.35, "wood_light")
    for sgn in (-1, 1):
        px = fdx + sgn * (fdw / 2.0 + 0.07)
        boxm(f"front_door_post{sgn}", px - 0.08, 0.34, px + 0.08, 0.86, Z, Z + 1.46, "wood_deep")
    boxm("front_door_lintel", fdx - fdw / 2.0 - 0.15, 0.34, fdx + fdw / 2.0 + 0.15, 0.86, Z + 1.3, Z + 1.44, "wood_deep")
    boxm("wall_north", 0.4, 17.2, 31.6, 17.6, Z, Z + 1.3, "cream")
    boxm("wall_north_cap", 0.38, 17.17, 31.62, 17.63, Z + 1.3, Z + 1.35, "wood_light")
    boxm("wall_west", 0.4, 0.8, 0.8, 17.2, Z, Z + 1.3, "cream")
    boxm("wall_west_cap", 0.37, 0.78, 0.83, 17.22, Z + 1.3, Z + 1.35, "wood_light")
    boxm("wall_east", 31.2, 0.8, 31.6, 17.2, Z, Z + 1.3, "cream")
    boxm("wall_east_cap", 31.17, 0.78, 31.63, 17.22, Z + 1.3, Z + 1.35, "wood_light")
    # corridor walls with door gaps straight from crestwood_layout.json doors[]
    gaps_s = [(d["pos_m"][0], d["width"]) for d in LAYOUT["doors"] if abs(d["pos_m"][1] - 7.5) < 1e-6]
    gaps_n = [(d["pos_m"][0], d["width"]) for d in LAYOUT["doors"] if abs(d["pos_m"][1] - 10.0) < 1e-6]
    _int_wall_x("wall_corr_s", 7.5, 0.8, 31.2, gaps_s, 1.05, 0.16, Z)
    _int_wall_x("wall_corr_n", 10.0, 0.8, 31.2, gaps_n, 1.05, 0.16, Z)
    # row partitions
    for k, px in enumerate((6.8, 10.8, 14.8, 19.2, 23.2, 27.2)):
        _int_wall_y(f"part_s{k}", px, 0.8, 7.42, 1.05, 0.16, Z)
    for k, px in enumerate((6.8, 19.8, 23.5, 27.3)):
        _int_wall_y(f"part_n{k}", px, 10.08, 17.2, 1.05, 0.16, Z)
    boxm("corr_wall_w_end", 0.8, 7.42, 0.96, 10.08, Z, Z + 1.05, "cream")
    boxm("corr_wall_e_end", 31.04, 7.42, 31.2, 10.08, Z, Z + 1.05, "cream")

    # ---- floors per room (art contract section 4.2 floor colours)
    floor_map = {"daniel": "daniel_floor", "alex": "alex_floor", "jordan": "jordan_floor", "sam": "sam_floor",
                 "riley": "riley_floor", "casey": "casey_floor", "common": "wood", "morgan": "morgan_floor",
                 "stairs": "slate", "bathroom": "bath_floor", "kitchen": "kitchen_floor", "lobby": "cream"}
    for rid, col in cols.items():
        set_collection(col)
        if rid == "corridor":
            boxm("floor_corridor", 0.8, 7.42, 31.2, 10.08, 0.0, Z, "wood")
            boxm("corridor_runner", 2.2, 8.48, 30.8, 9.02, Z, Z + 0.022, "crimson")
            boxm("corridor_runnerEdgeA", 2.2, 8.42, 30.8, 8.47, Z, Z + 0.02, "amber")
            boxm("corridor_runnerEdgeB", 2.2, 9.03, 30.8, 9.08, Z, Z + 0.02, "amber")
            continue
        r = R[rid]
        boxm("floor_" + rid, r["x0"], r["y0"], r["x1"], r["y1"], 0.0, Z, floor_map[rid])
    # lobby checker tiles
    set_collection(cols["lobby"])
    for i in range(6):
        for j in range(8):
            x0 = 14.86 + i * 0.7133
            y0 = 0.87 + j * 0.8225
            boxm(f"lobby_tile_{i}_{j}", x0, y0, x0 + 0.7133, y0 + 0.8225, Z, ZT,
                 "slate_light" if (i + j) % 2 == 0 else "cream")
    # kitchen checker tiles (cream / sage)
    set_collection(cols["kitchen"])
    for i in range(6):
        for j in range(7):
            x0 = 0.9 + i * 0.9667
            y0 = 10.1 + j * 1.0
            boxm(f"kitchen_tile_{i}_{j}", x0, y0, x0 + 0.9667, y0 + 1.0, Z, ZT,
                 "cream" if (i + j) % 2 == 0 else "sage")
    # bathroom checker tiles (white / pale blue)
    set_collection(cols["bathroom"])
    for i in range(4):
        for j in range(7):
            x0 = 19.9 + i * 0.875
            y0 = 10.1 + j * 0.985
            boxm(f"bath_tile_{i}_{j}", x0, y0, x0 + 0.875, y0 + 0.985, Z, ZT,
                 "white" if (i + j) % 2 == 0 else "pale_blue")

    # ---- room furniture blockout masses
    # Daniel (0.8..6.8, 0.8..7.5)
    set_collection(cols["daniel"])
    _bed_i("dan_bed", 2.7, 5.65, "olive")
    _desk_i("dan_desk", 5.7, 5.95)
    boxm("dan_papers", 5.6, 5.9, 6.1, 6.15, Z + 0.78, Z + 0.82, "paper")
    _chair_i("dan_chair", 5.7, 5.1, "olive", back="S")
    _shelf_i("dan_shelf", 2.1, 1.12, 1.15, 1.5, ("wood_dark", "leaf_rust", "olive", "cream"))
    boxm("dan_wardrobe", 5.9, 1.9, 6.4, 2.95, Z, Z + 1.7, "wood_dark")
    boxm("dan_wardrobeDoorA", 5.87, 1.95, 5.9, 2.4, Z + 0.1, Z + 1.58, "wood")
    boxm("dan_wardrobeDoorB", 5.87, 2.45, 5.9, 2.9, Z + 0.1, Z + 1.58, "wood")
    _rug_i("dan_rug", 3.6, 3.6, 2.3, 1.7, "olive", "wood_light")
    boxm("dan_trunk", 1.35, 4.2, 1.95, 4.65, Z, Z + 0.45, "wood_dark")
    # Alex (6.8..10.8)
    set_collection(cols["alex"])
    _bed_i("alex_bed", 8.05, 5.65, "teal")
    _desk_i("alex_desk", 9.85, 5.95)
    _chair_i("alex_chair", 9.85, 5.1, "teal", back="S")
    _shelf_i("alex_shelf", 8.0, 1.12, 1.1, 1.5, ("teal", "red", "amber", "cream"))
    boxm("alex_wardrobe", 10.35, 2.0, 10.7, 2.95, Z, Z + 1.7, "wood_dark")
    boxm("alex_wardrobeDoorA", 10.32, 2.04, 10.35, 2.45, Z + 0.1, Z + 1.58, "wood")
    boxm("alex_wardrobeDoorB", 10.32, 2.5, 10.35, 2.91, Z + 0.1, Z + 1.58, "wood")
    _rug_i("alex_rug", 8.9, 3.6, 1.8, 1.4, "red", "amber")
    _plant_i("alex_plant", 7.25, 1.35, 0.8)
    # Jordan (10.8..14.8)
    set_collection(cols["jordan"])
    _bed_i("jordan_bed", 12.05, 5.65, "blanket_crimson")
    _desk_i("jordan_desk", 13.85, 5.95)
    boxm("jordan_scripts", 13.5, 5.8, 13.95, 6.05, Z + 0.78, Z + 0.83, "paper")
    _chair_i("jordan_chair", 13.85, 5.1, "crimson", back="S")
    _shelf_i("jordan_shelf", 12.0, 1.12, 1.1, 1.5, ("blanket_crimson", "wood_dark", "cream", "amber"))
    boxm("jordan_wardrobe", 14.35, 2.0, 14.7, 2.95, Z, Z + 1.7, "wood_dark")
    boxm("jordan_wardrobeDoorA", 14.32, 2.04, 14.35, 2.45, Z + 0.1, Z + 1.58, "wood")
    boxm("jordan_wardrobeDoorB", 14.32, 2.5, 14.35, 2.91, Z + 0.1, Z + 1.58, "wood")
    _rug_i("jordan_rug", 12.95, 3.6, 1.8, 1.4, "teal", "cream")
    # Lobby (14.8..19.2)
    set_collection(cols["lobby"])
    _rug_i("lobby_rug", 17.0, 3.55, 2.4, 2.5, "red_dark", "amber", ZT)
    boxm("lobby_receptionBody", 14.92, 5.45, 15.98, 6.0, Z, Z + 0.95, "wood_dark")
    boxm("lobby_receptionTop", 14.84, 5.38, 16.06, 6.07, Z + 0.95, Z + 1.03, "wood")
    boxm("lobby_benchSeat", 18.3, 3.85, 18.85, 5.35, Z + 0.36, Z + 0.48, "teal")
    boxm("lobby_benchBack", 18.78, 3.85, 18.9, 5.35, Z + 0.48, Z + 1.12, "teal_dark")
    for sgn in (-1, 1):
        boxm(f"lobby_benchLeg{sgn}", 18.4, 4.5 + sgn * 0.65 - 0.06, 18.78, 4.5 + sgn * 0.65 + 0.06, Z, Z + 0.36, "wood_dark")
    boxm("lobby_noticeboard", 15.0, 2.3, 15.07, 3.8, Z + 0.85, Z + 1.72, "cork")
    boxm("lobby_noteA", 15.07, 2.5, 15.09, 2.95, Z + 1.4, Z + 1.62, "paper")
    boxm("lobby_noteB", 15.07, 3.0, 15.09, 3.5, Z + 1.2, Z + 1.5, "amber")
    boxm("lobby_noteC", 15.07, 2.7, 15.09, 3.15, Z + 0.94, Z + 1.14, "cream")
    boxm("lobby_mat", 16.25, 0.88, 17.75, 1.5, ZT, ZT + 0.018, "red_dark")
    boxm("lobby_keyRack", 16.1, 0.82, 17.9, 0.9, Z + 0.95, Z + 1.68, "wood_dark")
    for k in range(5):
        boxm(f"lobby_keyHook{k}", 16.25 + k * 0.34, 0.9, 16.38 + k * 0.34, 0.93, Z + 1.3, Z + 1.45, "brass")
    _plant_i("lobby_plantA", 15.3, 1.35, 0.95)
    _plant_i("lobby_plantB", 18.65, 1.35, 0.95)
    # Sam (19.2..23.2)
    set_collection(cols["sam"])
    _bed_i("sam_bed", 20.4, 5.65, "navy")
    _desk_i("sam_desk", 22.15, 5.95)
    boxm("sam_laptopBase", 21.75, 5.85, 22.3, 6.12, Z + 0.78, Z + 0.82, "slate_dark")
    boxm("sam_laptopLid", 21.72, 6.07, 22.3, 6.12, Z + 0.82, Z + 1.14, "slate")
    _chair_i("sam_chair", 22.15, 5.1, "navy", back="S")
    _shelf_i("sam_shelf", 20.4, 1.12, 1.1, 1.5, ("slate", "navy", "slate_light", "glass_cool"))
    boxm("sam_pcTower", 22.68, 5.62, 22.95, 6.15, Z, Z + 0.56, "slate_dark")
    boxm("sam_pcGlow", 22.665, 5.72, 22.68, 6.05, Z + 0.12, Z + 0.44, "glass_cool")
    boxm("sam_wardrobe", 22.72, 1.9, 23.15, 2.9, Z, Z + 1.7, "slate_dark")
    _rug_i("sam_rug", 21.35, 3.6, 1.8, 1.4, "navy", "slate_light")
    # Riley (23.2..27.2)
    set_collection(cols["riley"])
    _bed_i("riley_bed", 24.4, 5.65, "pale_blue", pillow="white")
    _desk_i("riley_desk", 26.15, 5.95)
    _chair_i("riley_chair", 26.15, 5.1, "pale_blue", back="S")
    _shelf_i("riley_shelf", 24.4, 1.12, 1.1, 1.5, ("pale_blue", "white", "cream", "sage"))
    boxm("riley_locker", 26.0, 1.1, 27.05, 1.72, Z, Z + 1.72, "cream")
    boxm("riley_lockerSeam", 26.5, 1.72, 26.56, 1.75, Z + 0.08, Z + 1.64, "stone_dark")
    _rug_i("riley_rug", 25.3, 3.6, 1.8, 1.4, "pale_blue", "white")
    # Casey (27.2..31.2)
    set_collection(cols["casey"])
    _bed_i("casey_bed", 28.45, 5.65, "teal_light")
    _desk_i("casey_desk", 30.2, 5.95)
    boxm("casey_canvas", 30.0, 5.8, 30.4, 6.1, Z + 0.78, Z + 0.8, "paper")
    _chair_i("casey_chair", 30.2, 5.1, "amber", back="S")
    _shelf_i("casey_shelf", 28.4, 1.12, 1.1, 1.5, ("teal", "amber", "cream", "pale_mint"))
    boxm("casey_easelBoard", 29.45, 2.0, 30.45, 2.08, Z + 0.45, Z + 1.62, "paper")
    boxm("casey_easelBar", 29.5, 1.97, 30.4, 2.11, Z + 1.0, Z + 1.07, "wood_dark")
    boxm("casey_easelLegL", 29.5, 2.02, 29.62, 2.14, Z, Z + 1.62, "wood_dark")
    boxm("casey_easelLegR", 30.28, 2.02, 30.4, 2.14, Z, Z + 1.62, "wood_dark")
    _rug_i("casey_rug", 29.3, 3.6, 1.8, 1.4, "teal", "amber")
    # Kitchen (0.8..6.8, 10..17.2)
    set_collection(cols["kitchen"])
    boxm("kit_counterBody", 1.1, 16.25, 6.5, 16.85, Z, Z + 0.84, "teal_dark")
    boxm("kit_counterTop", 1.05, 16.2, 6.55, 16.9, Z + 0.84, Z + 0.92, "kitchen_floor")
    boxm("kit_fridge", 1.12, 16.15, 1.98, 16.86, Z, Z + 1.78, "white")
    boxm("kit_fridgeDoorLine", 1.17, 16.12, 1.93, 16.15, Z + 1.1, Z + 1.16, "stone_dark")
    boxm("kit_stove", 4.3, 16.22, 5.15, 16.86, Z + 0.92, Z + 0.98, "ink")
    boxm("kit_sink", 2.85, 16.32, 3.5, 16.74, Z + 0.92, Z + 0.97, "steel")
    boxm("kit_upperCabA", 2.25, 16.72, 3.65, 17.08, Z + 1.28, Z + 1.86, "kitchen_floor")
    boxm("kit_upperCabB", 3.85, 16.72, 5.65, 17.08, Z + 1.28, Z + 1.86, "kitchen_floor")
    boxm("kit_tableTop", 2.55, 12.45, 4.25, 13.4, Z + 0.72, Z + 0.8, "wood")
    for k, (dx, dy) in enumerate(((2.65, 12.55), (4.15, 12.55), (2.65, 13.3), (4.15, 13.3))):
        boxm(f"kit_tableLeg{k}", dx - 0.05, dy - 0.05, dx + 0.05, dy + 0.05, Z, Z + 0.72, "wood_dark")
    _chair_i("kit_chairL", 2.0, 12.92, "amber", back="W")
    _chair_i("kit_chairR", 4.8, 12.92, "amber", back="E")
    _rug_i("kit_rug", 4.5, 14.8, 2.1, 1.3, "sage", "cream")
    # Common room (6.8..19.8, 10..17.2)
    set_collection(cols["common"])
    _rug_i("com_rug", 11.2, 13.75, 4.5, 3.0, "sage", "cream")
    boxm("com_sofa1Base", 8.55, 12.45, 9.45, 14.85, Z, Z + 0.68, "teal")
    boxm("com_sofa1Back", 8.2, 12.45, 8.5, 14.85, Z, Z + 1.12, "teal_dark")
    boxm("com_sofa1ArmA", 8.45, 12.3, 9.45, 12.48, Z, Z + 0.82, "teal_dark")
    boxm("com_sofa1ArmB", 8.45, 14.82, 9.45, 15.0, Z, Z + 0.82, "teal_dark")
    boxm("com_sofa2Base", 13.45, 12.45, 14.35, 14.85, Z, Z + 0.68, "sofa_sage")
    boxm("com_sofa2Back", 14.4, 12.45, 14.7, 14.85, Z, Z + 1.12, "sage")
    boxm("com_sofa2ArmA", 13.45, 12.3, 14.45, 12.48, Z, Z + 0.82, "sage")
    boxm("com_sofa2ArmB", 13.45, 14.82, 14.45, 15.0, Z, Z + 0.82, "sage")
    boxm("com_coffeeTop", 10.5, 12.85, 11.65, 14.65, Z + 0.42, Z + 0.5, "wood")
    for k, (dx, dy) in enumerate(((10.58, 12.95), (11.57, 12.95), (10.58, 14.55), (11.57, 14.55))):
        boxm(f"com_coffeeLeg{k}", dx - 0.05, dy - 0.05, dx + 0.05, dy + 0.05, Z, Z + 0.42, "wood_dark")
    boxm("com_tvStand", 10.0, 16.4, 12.0, 16.86, Z, Z + 0.52, "wood_dark")
    boxm("com_tv", 10.25, 16.55, 11.75, 16.65, Z + 0.62, Z + 1.5, "ink")
    boxm("com_tvScreen", 10.35, 16.52, 11.65, 16.55, Z + 0.72, Z + 1.4, "glass")
    boxm("com_poolTop", 15.45, 12.95, 17.85, 14.45, Z + 0.72, Z + 0.86, "wood_dark")
    boxm("com_poolFelt", 15.7, 13.15, 17.6, 14.25, Z + 0.86, Z + 0.9, "leaf")
    for k, (dx, dy) in enumerate(((15.58, 13.08), (17.65, 13.08), (15.58, 14.28), (17.65, 14.28))):
        boxm(f"com_poolLeg{k}", dx - 0.06, dy - 0.06, dx + 0.06, dy + 0.06, Z, Z + 0.72, "wood_dark")
    _shelf_i("com_shelf", 7.4, 16.4, 1.5, 1.6, ("blanket_crimson", "amber", "teal", "cream", "sage"))
    _plant_i("com_plantA", 19.25, 16.5, 1.05)
    _plant_i("com_plantB", 7.5, 10.95, 0.9)
    cylinder("com_lampPole", 16.2, 16.5, Z, 0.05, 1.5, "slate_dark", 6)
    cylinder("com_lampShade", 16.2, 16.5, Z + 1.42, 0.24, 0.28, "cream", 8)
    ico("com_lampBulb", 16.2, 16.5, Z + 1.42, 0.11, 0.11, 0.11, "amber", 1)
    _chair_i("com_chair", 10.2, 11.35, "sage", back="S")
    # Bathroom (19.8..23.5, 10..17.2)
    set_collection(cols["bathroom"])
    for k, sx in enumerate((20.35, 21.35, 22.35)):
        boxm(f"bath_showerTray{k}", sx, 15.35, sx + 0.96, 16.9, Z, Z + 0.13, "white")
        boxm(f"bath_showerPanel{k}", sx, 15.32, sx + 0.96, 15.4, Z + 0.13, Z + 1.5, "shower_teal")
        boxm(f"bath_showerHead{k}", sx + 0.38, 16.5, sx + 0.58, 16.72, Z + 1.82, Z + 1.9, "steel")
        cylinder(f"bath_showerPipe{k}", sx + 0.48, 16.6, Z + 1.4, 0.03, 0.45, "steel", 5)
    boxm("bath_vanityBody", 19.96, 11.0, 20.58, 14.3, Z, Z + 0.82, "teal_dark")
    boxm("bath_vanityTop", 19.92, 10.93, 20.68, 14.37, Z + 0.82, Z + 0.9, "white")
    for k, vy in enumerate((11.45, 12.6, 13.75)):
        boxm(f"bath_basin{k}", 20.05, vy, 20.55, vy + 0.45, Z + 0.9, Z + 0.99, "white")
        cylinder(f"bath_tap{k}", 20.05, vy + 0.22, Z + 0.9, 0.035, 0.2, "steel", 5)
    boxm("bath_mirror", 19.9, 11.4, 19.95, 13.9, Z + 1.0, Z + 1.75, "glass_cool")
    boxm("bath_toiletTank", 22.95, 11.75, 23.32, 12.5, Z, Z + 0.82, "white")
    boxm("bath_toiletBowl", 22.52, 11.92, 22.95, 12.38, Z, Z + 0.44, "white")
    boxm("bath_toiletLid", 22.52, 11.92, 22.95, 12.38, Z + 0.44, Z + 0.49, "pale_blue")
    boxm("bath_towelRail", 23.32, 13.4, 23.36, 14.6, Z + 1.25, Z + 1.33, "steel")
    boxm("bath_towel", 23.28, 13.6, 23.33, 14.4, Z + 0.8, Z + 1.28, "pale_blue")
    _rug_i("bath_mat", 21.5, 12.2, 1.5, 0.85, "pale_blue", "white")
    # Morgan (23.5..27.3, 10..17.2)
    set_collection(cols["morgan"])
    _bed_i("mor_bed", 24.65, 14.95, "blanket_charcoal", pillow="cream")
    _shelf_i("mor_shelf", 25.1, 16.68, 1.2, 1.5, ("blanket_charcoal", "mustard", "wood_dark", "amber"), side=-1)
    _desk_i("mor_desk", 26.25, 11.35, w=1.3)
    _chair_i("mor_chair", 26.25, 12.0, "mustard", back="S")
    boxm("mor_wardrobe", 23.72, 11.1, 24.2, 12.15, Z, Z + 1.7, "wood_dark")
    boxm("mor_wardrobeDoorA", 24.2, 11.18, 24.23, 11.6, Z + 0.1, Z + 1.58, "wood")
    boxm("mor_wardrobeDoorB", 24.2, 11.66, 24.23, 12.08, Z + 0.1, Z + 1.58, "wood")
    _rug_i("mor_rug", 25.5, 13.1, 2.0, 1.5, "blanket_charcoal", "mustard")
    # Stairwell (27.3..31.2, 10..17.2)
    set_collection(cols["stairs"])
    stairs("stair_Steps", 29.45, 1.75, 10.9, 15.3, Z, 8, 0.135, "wood")
    boxm("stair_Landing", 28.42, 15.3, 30.48, 17.05, Z + 0.98, Z + 1.16, "wood_dark")
    for k in range(6):
        yy = 10.95 + k * 0.72
        step_top = Z + (min(7, int(k * 0.98)) + 1) * 0.135
        boxm(f"stair_Baluster{k}", 28.55, yy, 28.6, yy + 0.05, step_top, step_top + 0.7, "brass")
    boxm("stair_RailPostLo", 28.52, 10.86, 28.62, 10.96, Z, Z + 1.15, "wood_dark")
    boxm("stair_RailPostHi", 28.52, 15.0, 28.62, 15.1, Z + 0.98, Z + 2.25, "wood_dark")
    _rug_i("stair_rug", 29.45, 10.45, 1.4, 0.7, "red_dark", "amber")


# =========================================================================== METADATA
PLACE_ORDER = ["lobby", "university", "library", "server_room", "police_station", "hospital", "bar",
               "detective_room", "campus_ground", "courtyard_garden", "town_street", "crestwood_hall_interior"]
BUILDING_IDS = ["lobby", "university", "library", "server_room", "police_station", "hospital", "bar", "detective_room"]
GROUND_SPECS = {
    "campus_ground": {"district": "campus", "name": "Crestwood Campus Grounds", "job": "J18", "x_off": 0.0},
    "courtyard_garden": {"district": "courtyard", "name": "Walled Courtyard Garden", "job": "J18", "x_off": 140.0},
    "town_street": {"district": "town", "name": "Old Town - Wharf Street", "job": "J34", "x_off": 260.0},
}
DISTRICT_GROUND = {"campus": "campus_ground", "courtyard": "courtyard_garden", "town": "town_street"}

POLISH_NOTES = {
    "lobby": [
        "Crestwood Hall: keep the triple gable rhythm (centre + two end pavilions), steep slate main roof and brick chimneys.",
        "Refine porch gothic portal / rose window tracery and teal double doors without losing the recessed doorway at X=0, Y=0..0.8.",
        "Side elevations are plain glass+lintel+sill windows; upgrade to pointed tracery if a closer pass is needed.",
        "Budget headroom: ~3.9k tris of 8k max - spend on dormer detail or stone banding, not extra mass.",
    ],
    "university": [
        "Gothic stone hall with teal roof: central cross gable + rose window is the hero; keep buttress rhythm on the link bays.",
        "Buttresses are stepped blockout pinnacles; polish with crockets/caps and slightly deeper weathering wedges.",
        "Wing fronts/stone bands read flat from iso; add light cream/stone two-tone banding for closer polish.",
        "Door surround and big window are the focus at eye level; keep teal glazing contrast.",
    ],
    "library": [
        "Neoclassical portico (6 columns, pediment, teal tympanum, brass medallion) + teal reading-room dome/skylight are the identity.",
        "Polish column capitals/entablature dentils and add book-room hints if windows become visible up close.",
        "End pavilion parapets are simple boxes + urns; refine cornice profile and balustrade if budget allows.",
        "Dome is 12-seg faceted blockout; smooth to 16-20 segs only if the silhouette needs it at final camera distance.",
    ],
    "server_room": [
        "Compact brick utility annex with flat slate roof, teal sign band + LED strip and glass doors under a slate canopy.",
        "Rooftop plant (dish, antenna mast with beacon, chillers, vents, bulkhead) carries the silhouette - polish cable runs/ladders.",
        "Keep the sign lettering abstract blocks until real sign art/text texture exists.",
        "Lowest tri count of the set (~1.8k); plenty of budget for facade conduits/AC grilles.",
    ],
    "police_station": [
        "Civic brick volume with stepped parapet roofs, cream cornices/quoins, columned portico, navy/brass pediment badge and blue lamps.",
        "Refine the blue lamp lantern cage and wall lamps; they are the key colour cue.",
        "Roof parapet reads well from above; add rooftop vents only if needed (currently clean).",
        "Column bases/capitals are simple boxes; spend budget there before adding new massing.",
    ],
    "hospital": [
        "Large pale stone block: taller central block (5 floors) + two 4-storey wings, many windows, teal canopy cross and twin sign plaques.",
        "Rooftop plant (water tank on legs, plant enclosure, chillers, vents, antenna) is the skyline; polish pipe runs/catwalk.",
        "Windows are repetitive glass+sill+lintel boxes; vary glass tint/night-lit states during the polish pass.",
        "Entrance canopy + cross already read from iso; check cross mullions and glass door framing up close.",
    ],
    "bar": [
        "Harbour pub: cream plaster + dark half-timbering, asymmetric lean-to left wing, steep slate gable roof, cross gable over the projecting bay window.",
        "Hanging anchor sign hangs in front of the porch; polish anchor glyph/bracket and warm glass mullions.",
        "Warm emissive windows and teal shutters on the wing are the colour signature.",
        "Keep the bay window (canted sides, warm panes) as the focal detail right of the door.",
    ],
    "detective_room": [
        "Ivy Court row: three attached brick tenements, taller centre house with mansard + iron cresting, projecting 3-storey bay window stack above the entrance.",
        "Fire escape on the right house (3 balconies + drop ladders) carries the silhouette; refine stairs/landing depth if needed.",
        "Ivy patches on the left corner + 'IVY COURT' plaque above the door sell the theme.",
        "Tri budget is the tightest (~5k after trims); side/rear windows are simplified on purpose.",
    ],
    "campus_ground": [
        "Raised lawn diorama with exact plan paths, circular quad plaza + tiered fountain at (70,47), bench at (34.2,58) and 5 plot pads.",
        "Boundary walls + lantern gate pillars frame the east seam opening (Y 36.8..53.2); polish pier spacing/caps.",
        "Trees are two-species icosphere/cone blockouts; vary species/colours and add flower detail per bed in polish.",
        "Statue/noticeboards/lamps can be added on the lawn patches without touching path or pad coordinates.",
    ],
    "courtyard_garden": [
        "Walled garden: stone perimeter walls with twin seam openings (west Y 36.8..53.2, east Y 31.0..47.0), lantern gate pillars, exact plan paths.",
        "Hero features: formal box parterre with sundial, rose arch over the garden walk, bench at (34.6,61.2), fountain-side plantings.",
        "Trees are dense here; thin or reposition (not the bench/junction) to open sightlines to the walls in polish.",
        "Parterre blossoms are tiny icospheres; swap for low-poly flower clusters if budget/time allows.",
    ],
    "town_street": [
        "Wharf Street: cobbled street exactly on plan rect (X 2..118, Y 30..50) with kerbs/gutters, south promenade, harbour water + quay wall.",
        "Three plot pads (hospital, bar, detective_room) at exact footprints; backlot lawn + yard walls behind.",
        "Harbour props (2 boats, crates, barrels, bollards, mooring posts) and promenade planters sell the wharf; polish boats/rigging.",
        "West seam gate opening Y 31.0..47.0 is flanked by lantern gate pillars; keep the closed iron gate itself in master SeamGates.",
    ],
    "crestwood_hall_interior": [
        "Ground-floor cutaway from docs/crestwood_layout.json (32 x 18 m): 12 rooms + corridor, one collection per room + Hall_Shell.",
        "Partitions are 1.05 m cutaway with real door gaps/frames from layout doors; outer walls 1.3 m with front door gap at X=16.05..17.95.",
        "Floors use the art contract section 4.2 colours; lobby/kitchen/bathroom have checker tiles, corridor has the crimson runner.",
        "Furniture is deliberately box blockout (bed/desk/shelf/wardrobe/sofa/pool table/counters/tub/toilet/stairs); polish per room one collection at a time.",
    ],
}

SEAM_INFO = [
    {"id": "campus_to_courtyard", "between": ["campus", "courtyard"], "x_m": 140.0, "y_m": [wy(532), wy(368)], "y_px": [368, 532], "status": "built"},
    {"id": "courtyard_to_town", "between": ["courtyard", "town"], "x_m": 260.0, "y_m": [wy(590), wy(430)], "y_px": [430, 590], "status": "planned"},
]


def convention_block():
    return {
        "plan": "docs/world-map-plan.json",
        "px_per_m": 10.0,
        "world_canvas_px": CANVAS,
        "world_size_m": [CANVAS[0] / 10.0, CANVAS[1] / 10.0],
        "world_to_m": "X = px_x / 10; Y = (900 - px_y) / 10 (map top/north = +Y, map bottom/south = -Y; Z up in metres)",
        "axes": "+X east, +Y north, +Z up; every building door faces -Y (south)",
        "building_local": ("origin (0,0,0) at doorstep threshold on the ground; front facade faces -Y; body extends +Y. "
                           "X in [-(door_x - fx)/10, (fx + w - door_x)/10]; Y in [(door_y - (fy + h))/10, (door_y - fy)/10]; "
                           "depth = footprint h/10. Master places object origin at (door_x/10, (900 - door_y)/10)."),
        "ground_local": ("origin (0,0,0) at the district south-west map corner; spans X 0..width_m (east) and Y 0..90 m (north). "
                         "Master offsets: campus (+0,+0), courtyard (+140,+0), town (+260,+0) m."),
        "interior_local": ("origin (0,0,0) at the Crestwood Hall plan south-west corner; floor metres from docs/crestwood_layout.json "
                           "(32 x 18 m, north = +Y); standalone only, not placed in the outdoor master."),
        "seam_gates": SEAM_INFO,
        "previews": {
            "places": "orthographic 3/4, az 45 deg / el 35.264 deg, 960x720, dark #1a1816 studio, BLENDER_WORKBENCH (paint.sl, MATERIAL, shadows, cavity)",
            "world_overview": "2000x760, az 30 deg / el 30 deg",
            "districts": "1200x640, az 45 deg / el 35.264 deg",
        },
    }


def blend_anchor_for(pid):
    if pid in BUILDINGS:
        x0, x1, y0, y1 = building_local_frame(pid)
        b = BUILDINGS[pid]
        return (f"doorstep threshold at (0,0,0); facade faces -Y; footprint X [{x0:.2f}, {x1:.2f}] m, Y [{y0:.2f}, {y1:.2f}] m "
                f"(plan footprint {b['footprint']}, door {b['door']})")
    if pid in GROUND_SPECS:
        d = DISTRICTS[GROUND_SPECS[pid]["district"]]
        w = (d["rect"][2] - d["rect"][0]) / 10.0
        return (f"district south-west corner at (0,0,0); spans X 0..{w:.0f} m, Y 0..90 m; base slab z -1.25..0; "
                f"master offset (+{GROUND_SPECS[pid]['x_off']:.0f}, +0) m")
    return ("Crestwood Hall plan south-west corner at (0,0,0); 32 x 18 m from docs/crestwood_layout.json; "
            "standalone cutaway, not placed in world_master")


def master_placements():
    out = {}
    for gid, spec in GROUND_SPECS.items():
        d = DISTRICTS[spec["district"]]
        rect = d["rect"]
        out[gid] = {"kind": "ground", "district": spec["district"], "footprint_px": rect, "door_px": None,
                    "pos_m": [round(rect[0] / 10.0, 3), 0.0, 0.0],
                    "local_size_m": [(rect[2] - rect[0]) / 10.0, 90.0]}
    for bid in BUILDING_IDS:
        b = BUILDINGS[bid]
        dx, dy = b["door"]
        lx0, lx1, ly0, ly1 = building_local_frame(bid)
        ox, oy = dx / 10.0, wy(dy)
        out[bid] = {"kind": "building", "district": b["district"], "footprint_px": b["footprint"], "door_px": b["door"],
                    "pos_m": [round(ox, 3), round(oy, 3), 0.0],
                    "local_footprint_m": [round(lx0, 3), round(ly0, 3), round(lx1, 3), round(ly1, 3)],
                    "world_footprint_m": [round(ox + lx0, 3), round(oy + ly0, 3), round(ox + lx1, 3), round(oy + ly1, 3)]}
    return out


def place_entry(pid, counts, size):
    files = {"blend": rel(OUT_PLACES / f"{pid}.blend"), "glb": rel(OUT_PLACES / f"{pid}.glb"),
             "preview": rel(OUT_PREVIEWS / f"{pid}.png")}
    if pid in BUILDINGS:
        b = BUILDINGS[pid]
        return {"kind": "building", "name": b["name"], "sign": b.get("sign", ""), "district": b["district"],
                "job": b["job"], "status": "blockout", "files": files, "counts": counts, "size_m": size,
                "blend_anchor": blend_anchor_for(pid), "polish_notes": POLISH_NOTES[pid]}
    if pid in GROUND_SPECS:
        g = GROUND_SPECS[pid]
        return {"kind": "ground", "name": g["name"], "district": g["district"], "job": g["job"],
                "status": "blockout", "files": files, "counts": counts, "size_m": size,
                "blend_anchor": blend_anchor_for(pid), "polish_notes": POLISH_NOTES[pid]}
    return {"kind": "interior", "name": "Crestwood Hall - Ground Floor Cutaway", "district": "campus", "job": "J02",
            "status": "blockout", "files": files, "counts": counts, "size_m": size,
            "blend_anchor": blend_anchor_for(pid), "polish_notes": POLISH_NOTES[pid]}


# =========================================================================== SEAM GATES (master only)
def build_seam_gates():
    # 1) campus <-> courtyard: open wrought-iron arch over clear opening X=140 m, Y 36.8..53.2
    gx = 140.0
    y0, y1 = wy(532), wy(368)  # 36.8, 53.2
    for tag, yy in (("S", y0 + 0.14), ("N", y1 - 0.14)):
        boxm(f"seam_arch_post{tag}", gx - 0.1, yy - 0.1, gx + 0.1, yy + 0.1, 0.1, 4.66, "iron")
        boxm(f"seam_arch_postBase{tag}", gx - 0.18, yy - 0.18, gx + 0.18, yy + 0.18, 0.1, 0.5, "iron")
        ico(f"seam_arch_postBall{tag}", gx, yy, 4.8, 0.18, 0.18, 0.18, "brass", 1)
    boxm("seam_arch_beam", gx - 0.12, y0 - 0.06, gx + 0.12, y1 + 0.06, 4.62, 4.86, "iron")
    boxm("seam_arch_beamTop", gx - 0.17, y0 + 4.0, gx + 0.17, y1 - 4.0, 4.86, 4.94, "iron")
    for k, yy in enumerate((y0 + 4.0, y1 - 4.0)):
        boxm(f"seam_arch_finialBase{k}", gx - 0.16, yy - 0.16, gx + 0.16, yy + 0.16, 4.94, 5.08, "iron")
        ico(f"seam_arch_finial{k}", gx, yy, 5.24, 0.2, 0.2, 0.2, "brass", 1)
    boxm("seam_arch_rail", gx - 0.055, y0 + 0.6, gx + 0.055, y1 - 0.6, 4.2, 4.32, "iron")
    for k in range(9):
        yy = y0 + 1.25 + k * (y1 - y0 - 2.5) / 8.0
        boxm(f"seam_arch_bar{k}", gx - 0.045, yy - 0.045, gx + 0.045, yy + 0.045, 4.32, 4.62, "iron")
        ico(f"seam_arch_barTip{k}", gx, yy, 4.62, 0.075, 0.075, 0.075, "brass", 1)
    # hanging amber lantern at the arch centre
    cy = (y0 + y1) / 2.0
    boxm("seam_arch_lampStem", gx - 0.04, cy - 0.05, gx + 0.04, cy + 0.05, 4.28, 4.62, "iron")
    boxm("seam_arch_lampCollar", gx - 0.22, cy - 0.22, gx + 0.22, cy + 0.22, 4.22, 4.34, "iron")
    boxm("seam_arch_lampGlass", gx - 0.17, cy - 0.17, gx + 0.17, cy + 0.17, 3.8, 4.22, "lamp_amber")
    boxm("seam_arch_lampBottom", gx - 0.21, cy - 0.21, gx + 0.21, cy + 0.21, 3.72, 3.8, "iron")
    pyramid("seam_arch_lampDrop", gx, cy, 3.5, 0.1, 0.1, 0.22, "brass", rot=math.pi / 4)

    # 2) courtyard <-> town: closed iron double gate + overhead arch at X=260 m, clear opening Y 31.0..47.0
    g2 = 260.0
    a, b = wy(590), wy(430)  # 31.0, 47.0
    zt = 4.74
    for tag, yy in (("S", a + 0.14), ("N", b - 0.14)):
        boxm(f"seam_gate_post{tag}", g2 - 0.11, yy - 0.11, g2 + 0.11, yy + 0.11, 0.1, zt, "iron")
        boxm(f"seam_gate_postBase{tag}", g2 - 0.2, yy - 0.2, g2 + 0.2, yy + 0.2, 0.1, 0.52, "iron")
        ico(f"seam_gate_postBall{tag}", g2, yy, zt + 0.17, 0.2, 0.2, 0.2, "brass", 1)
    boxm("seam_gate_arch", g2 - 0.13, a - 0.06, g2 + 0.13, b + 0.06, zt - 0.06, zt + 0.2, "iron")
    boxm("seam_gate_archTrim", g2 - 0.18, a + 4.4, g2 + 0.18, b - 4.4, zt + 0.2, zt + 0.28, "iron")
    # closed leaves: rails + vertical bars + brass spear tips
    boxm("seam_gate_railTop", g2 - 0.075, a + 0.06, g2 + 0.075, b - 0.06, 3.28, 3.46, "iron")
    boxm("seam_gate_railMid", g2 - 0.065, a + 0.06, g2 + 0.065, b - 0.06, 1.94, 2.06, "iron")
    boxm("seam_gate_railBot", g2 - 0.075, a + 0.06, g2 + 0.075, b - 0.06, 0.42, 0.58, "iron")
    boxm("seam_gate_stileS", g2 - 0.12, a + 0.06, g2 + 0.12, a + 0.3, 0.3, 3.56, "iron")
    boxm("seam_gate_stileN", g2 - 0.12, b - 0.3, g2 + 0.12, b - 0.06, 0.3, 3.56, "iron")
    boxm("seam_gate_meetStile", g2 - 0.12, 38.88, g2 + 0.12, 39.12, 0.24, 3.6, "iron")
    for k in range(15):
        yy = a + 1.02 + k * (b - a - 2.04) / 14.0
        boxm(f"seam_gate_bar{k}", g2 - 0.05, yy - 0.05, g2 + 0.05, yy + 0.05, 0.3, 3.46, "iron")
        pyramid(f"seam_gate_tip{k}", g2, yy, 3.46, 0.095, 0.095, 0.26, "brass", rot=math.pi / 4)
    for k, yy in enumerate((38.74, 39.26)):
        boxm(f"seam_gate_plate{k}", g2 + 0.075, yy - 0.11, g2 + 0.15, yy + 0.11, 2.32, 2.72, "brass")
        boxm(f"seam_gate_plateW{k}", g2 - 0.15, yy - 0.11, g2 - 0.075, yy + 0.11, 2.32, 2.72, "brass")
    # centre hanging lantern + plaque
    cy2 = (a + b) / 2.0
    boxm("seam_gate_lampStem", g2 - 0.04, cy2 - 0.05, g2 + 0.04, cy2 + 0.05, zt - 0.5, zt - 0.06, "iron")
    boxm("seam_gate_lampCollar", g2 - 0.22, cy2 - 0.22, g2 + 0.22, cy2 + 0.22, zt - 0.62, zt - 0.5, "iron")
    boxm("seam_gate_lampGlass", g2 - 0.17, cy2 - 0.17, g2 + 0.17, cy2 + 0.17, zt - 1.04, zt - 0.62, "lamp_amber")
    boxm("seam_gate_lampBottom", g2 - 0.21, cy2 - 0.21, g2 + 0.21, cy2 + 0.21, zt - 1.12, zt - 1.04, "iron")
    # brass name scroll on the arch (both sides read as lettering blocks)
    boxm("seam_gate_scroll", g2 + 0.13, cy2 - 1.9, g2 + 0.2, cy2 + 1.9, zt + 0.22, zt + 0.62, "ink_dark")
    for k in range(5):
        yy = cy2 - 1.55 + k * 0.72
        boxm(f"seam_gate_scrollL{k}", g2 + 0.2, yy, g2 + 0.235, yy + 0.46, zt + 0.36, zt + 0.48, "brass")


# =========================================================================== BUILD / PREVIEW / MANIFEST
def build_and_export_place(pid, no_render=False):
    reset_scene()
    col = new_collection("Place_" + pid)
    set_collection(col)
    set_origin(0.0, 0.0)
    BUILDERS[pid]()
    counts = measure_counts()
    mn, mx = measure_bounds()
    size = [round(mx[i] - mn[i], 2) for i in range(3)]
    blend_path = OUT_PLACES / f"{pid}.blend"
    glb_path = OUT_PLACES / f"{pid}.glb"
    save_blend(blend_path)
    export_glb(glb_path)
    prev = OUT_PREVIEWS / f"{pid}.png"
    if not no_render:
        render_scene(prev, 960, 720, az_deg=AZ_ISO, el_deg=EL_ISO, margin=0.075)
    print(f"PLACE_DONE {pid} counts={counts} size_m={size} bounds_min={[round(v, 2) for v in mn]} "
          f"bounds_max={[round(v, 2) for v in mx]}")
    return counts, size


def run_master(no_render=False):
    reset_scene()
    for gid, spec in GROUND_SPECS.items():
        col = new_collection("Place_" + gid)
        set_collection(col)
        set_origin(spec["x_off"], 0.0)
        BUILDERS[gid]()
    for bid in BUILDING_IDS:
        b = BUILDINGS[bid]
        dx, dy = b["door"]
        col = new_collection("Place_" + bid)
        set_collection(col)
        set_origin(dx / 10.0, wy(dy))
        BUILDERS[bid]()
    col = new_collection("SeamGates")
    set_collection(col)
    set_origin(0.0, 0.0)
    build_seam_gates()
    counts = measure_counts()
    mn, mx = measure_bounds(world=True)
    blend_path = OUT_WORLD / "world_master.blend"
    glb_path = OUT_WORLD / "world_master.glb"
    save_blend(blend_path)
    export_glb(glb_path)
    world_prev = OUT_PREVIEWS / "world_overview.png"
    if not no_render:
        render_scene(world_prev, 2000, 760, az_deg=30.0, el_deg=30.0, margin=0.04)
        for dname in ("campus", "courtyard", "town"):
            reset_scene()
            gid = DISTRICT_GROUND[dname]
            col = new_collection("District_" + dname)
            set_collection(col)
            set_origin(0.0, 0.0)
            BUILDERS[gid]()
            for bid in BUILDING_IDS:
                b = BUILDINGS[bid]
                if b["district"] != dname:
                    continue
                dx, dy = b["door"]
                c2 = new_collection("Place_" + bid)
                set_collection(c2)
                # district previews use the ground's local frame (0..width_m), so subtract the ground x offset
                set_origin(dx / 10.0 - GROUND_SPECS[gid]["x_off"], wy(dy))
                BUILDERS[bid]()
            set_origin(0.0, 0.0)
            render_scene(OUT_PREVIEWS / f"district_{dname}.png", 1200, 640, az_deg=AZ_ISO, el_deg=EL_ISO,
                         margin=0.05)
    overviews = {
        "world_overview": {"kind": "world", "file": rel(world_prev), "width": 2000, "height": 760,
                           "camera": "orthographic az 30 deg / el 30 deg",
                           "note": "whole 380 x 90 m master: 3 grounds + 8 buildings + seam gates"},
    }
    for dname in ("campus", "courtyard", "town"):
        overviews[f"district_{dname}"] = {
            "kind": "district", "district": dname, "file": rel(OUT_PREVIEWS / f"district_{dname}.png"),
            "width": 1200, "height": 640, "camera": "orthographic az 45 deg / el 35.264 deg",
            "note": "district ground with its buildings placed at plan coordinates",
        }
    master = {
        "files": {"blend": rel(blend_path), "glb": rel(glb_path), "preview": rel(world_prev)},
        "counts": counts,
        "size_m": [round(mx[i] - mn[i], 2) for i in range(3)],
        "placements": master_placements(),
        "collections": [f"Place_{gid}" for gid in GROUND_SPECS] + [f"Place_{bid}" for bid in BUILDING_IDS] + ["SeamGates"],
        "not_placed": ["crestwood_hall_interior"],
        "seam_gates": SEAM_INFO,
    }
    print(f"MASTER_DONE counts={counts} bounds_min={[round(v, 2) for v in mn]} bounds_max={[round(v, 2) for v in mx]}")
    return master, overviews


def load_manifest():
    if MANIFEST_PATH.exists():
        try:
            m = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            if isinstance(m, dict):
                return m
        except Exception as exc:
            print("WARN could not parse existing manifest, regenerating skeleton:", exc)
    return {
        "version": 1,
        "generated": PLAN.get("updated", ""),
        "factory": "tools/blender/world_lowpoly_factory.py",
        "status": "BLOCKOUT - polish one by one",
        "convention": convention_block(),
        "palette": dict(PALETTE),
        "order": PLACE_ORDER,
        "places": {},
        "master": None,
        "overviews": {},
    }


def write_manifest(m):
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    # keep a stable, readable key order
    out = {
        "version": m.get("version", 1),
        "generated": m.get("generated", PLAN.get("updated", "")),
        "factory": "tools/blender/world_lowpoly_factory.py",
        "status": "BLOCKOUT - polish one by one",
        "convention": convention_block(),
        "palette": dict(PALETTE),
        "order": PLACE_ORDER,
        "places": m.get("places", {}),
        "master": m.get("master"),
        "overviews": m.get("overviews", {}),
    }
    MANIFEST_PATH.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print("MANIFEST_WRITTEN", MANIFEST_PATH)


def parse_args(argv):
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    cmd, target, no_render = "all", None, False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "all":
            cmd = "all"
        elif a == "master":
            cmd = "master"
        elif a == "place":
            cmd = "place"
            if i + 1 >= len(args):
                raise SystemExit("usage: -- place <id>")
            i += 1
            target = args[i]
        elif a.startswith("place="):
            cmd, target = "place", a.split("=", 1)[1]
        elif a in ("no-render", "--no-render", "norender"):
            no_render = True
        else:
            raise SystemExit(f"unknown argument: {a}")
        i += 1
    return cmd, target, no_render


def main():
    cmd, target, no_render = parse_args(sys.argv)
    print(f"WORLD_LOWPOLY_START cmd={cmd} target={target} no_render={no_render} blender={bpy.app.version_string}")
    for d in (OUT_WORLD, OUT_PLACES, OUT_PREVIEWS):
        d.mkdir(parents=True, exist_ok=True)
    if cmd == "all":
        m = load_manifest()
        m["places"] = {}
        for pid in PLACE_ORDER:
            counts, size = build_and_export_place(pid, no_render)
            m["places"][pid] = place_entry(pid, counts, size)
            write_manifest(m)
        master, overviews = run_master(no_render)
        m["master"] = master
        m["overviews"] = overviews
        write_manifest(m)
        print("ALL_DONE places=%d master_tris=%d" % (len(m["places"]), master["counts"]["tris"]))
    elif cmd == "place":
        if target not in BUILDERS:
            raise SystemExit(f"unknown place '{target}'; expected one of: {', '.join(PLACE_ORDER)}")
        m = load_manifest()
        counts, size = build_and_export_place(target, no_render)
        m.setdefault("places", {})[target] = place_entry(target, counts, size)
        if not m.get("convention"):
            m["convention"] = convention_block()
        write_manifest(m)
        print(f"PLACE_CMD_DONE {target} tris={counts['tris']}")
    elif cmd == "master":
        m = load_manifest()
        master, overviews = run_master(no_render)
        m["master"] = master
        m["overviews"] = overviews
        write_manifest(m)
        print(f"MASTER_CMD_DONE tris={master['counts']['tris']}")
    print("WORLD_LOWPOLY_DONE")


# =========================================================================== BUILD REGISTRY
BUILDERS = {
    "lobby": build_lobby,
    "university": build_university,
    "library": build_library,
    "server_room": build_server_room,
    "police_station": build_police_station,
    "hospital": build_hospital,
    "bar": build_bar,
    "detective_room": build_detective_room,
    "campus_ground": build_campus_ground,
    "courtyard_garden": build_courtyard_garden,
    "town_street": build_town_street,
    "crestwood_hall_interior": build_crestwood_hall_interior,
}

if __name__ == "__main__":
    main()
