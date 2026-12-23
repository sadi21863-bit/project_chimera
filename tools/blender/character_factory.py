"""Procedural 3D character sprite factory (J21).

Builds stylised cast characters from Blender primitives, lit and framed with the
same locked true-isometric camera as ``tools/blender/room_factory.py`` (ortho,
azimuth 45 deg, elevation 35.264 deg, warm key + cool fill + cool ambient,
transparent film).  Each character is rendered from 8 facing directions in
three short animations (idle / walk / talk) as transparent PNG frames, then
downsampled to 96x96 cells and packed with a contact sheet + metadata JSON so a
later pass can convert them to Godot ``SpriteFrames`` resources.

Usage:
    blender -b --factory-startup --python tools/blender/character_factory.py -- detective draft
    blender -b --factory-startup --python tools/blender/character_factory.py -- detective final
    blender -b --factory-startup --python tools/blender/character_factory.py -- alex draft down,left,right,up
    blender -b --factory-startup --python tools/blender/character_factory.py -- all final
    blender -b --factory-startup --python tools/blender/character_factory.py -- detective draft anims=idle,walk samples=6 res=192

Positional args after ``--``:  <char_id|all> [draft|final] [views]
    views = ``all`` (default), ``cardinal`` or a comma list of direction names.
Key=value tokens (optional): ``anims=all|idle,walk,talk``, ``res=<px>``,
``samples=<n>``, ``threads=<n>``, ``keepraw=1``, ``shadow=0``.

Everything is written under ``%TEMP%/opencode/character_factory/<char>/<mode>/``:
    frames/<anim>_<dir>_<frame>.png   96x96 RGBA cell sprites
    contact_sheet.png                directions x frames proof sheet
    metadata.json                    frame list, grid layout, camera, palette

Direction convention (clockwise on screen, camera at -X/-Y/+Z looking at origin,
model built facing -Y and yawed around Z):
    down -> down_left -> left -> up_left -> up -> up_right -> right -> down_right
    down faces the camera; down_right is the model's unrotated forward (-Y).
"""
from __future__ import annotations

import json
import math
import os
import struct
import sys
import time
import zlib
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

# --------------------------------------------------------------------------- constants
ROOT = Path(__file__).resolve().parents[2]
TMP = Path(os.environ.get("TEMP", os.environ.get("TMP", "/tmp"))) / "opencode"
OUT_ROOT = TMP / "character_factory"

CELL = 96  # final cell size (px)

EL_DEG = 35.264389682754654
EL = math.radians(EL_DEG)
SIN_E, COS_E = math.sin(EL), math.cos(EL)
# Screen-up projection (matches room_factory plates): s = (x+y)/sqrt(6) + 2z/sqrt(6).
H_S = 1.0 / math.sqrt(6.0)
Z_S = 2.0 / math.sqrt(6.0)

# Fixed framing shared by every direction / animation / character: world metres
# visible vertically (ortho scale) and the world-z the camera aims at.  A 1.80 m
# model with a fedora occupies ~90 of the 96 cell pixels; feet sit near row 90.
FRAME_ORTHO = 1.84
FRAME_CENTER_Z = 0.845

# Model proportions (metres, before the per-character root height scale).
MODEL_H = 1.80
HIP_Z = 0.92
THIGH_LEN = 0.42
SHIN_LEN = 0.405
SHOE_DROP = 0.093
HIP_X = 0.088
TORSO_Z = 0.98
HEAD_Z = 0.545
SHOULDER_Z = 0.44
ARM_ABD = 0.11
UPPER_ARM = 0.29
FOREARM = 0.255

ROUGH_CLOTH = 0.86
ROUGH_SKIN = 0.62
ROUGH_HAIR = 0.58
ROUGH_LEATHER = 0.48

# Same warm key / cool fill / cool ambient as room_factory day rooms.
WORLD_COLOR = (0.70, 0.77, 0.86)
WORLD_STRENGTH = 0.50
KEY_FROM, KEY_ENERGY, KEY_COLOR, KEY_ANGLE = (-0.66, -0.16, 0.74), 2.5, (1.0, 0.94, 0.85), 16.0
FILL_FROM, FILL_ENERGY, FILL_COLOR, FILL_ANGLE = (0.60, -0.62, 0.50), 0.58, (0.76, 0.85, 1.0), 38.0

DIRECTIONS = ["down", "down_left", "left", "up_left", "up", "up_right", "right", "down_right"]
DIR_YAW = {
    "down": -45.0,
    "down_left": -90.0,
    "left": -135.0,
    "up_left": 180.0,
    "up": 135.0,
    "up_right": 90.0,
    "right": 45.0,
    "down_right": 0.0,
}
CARDINAL = ["down", "left", "right", "up"]

ANIMS = {
    "idle": {"frames": 2, "fps": 3.0, "loop": True},
    "walk": {"frames": 4, "fps": 10.0, "loop": True},
    "talk": {"frames": 2, "fps": 3.0, "loop": True},
}
ANIM_ORDER = ["idle", "walk", "talk"]

MODES = {
    "draft": {"render_res": 192, "samples": 8, "threads": 2},
    "final": {"render_res": 384, "samples": 16, "threads": 2},
}

# --------------------------------------------------------------------------- cast
CHARACTERS = {
    "detective": {
        "display_name": "Detective", "height": 1.80, "build": 1.00,
        "skin": "#dcb28c", "hair": "#3b2c22", "hair_style": "short",
        "outfit": "trench",
        "coat": "#b3925f", "coat_dark": "#8a6d43", "coat_light": "#c9ab77",
        "shirt": "#e9e2d2", "tie": "#7c3034", "trousers": "#3a434d",
        "shoes": "#2b221d", "sole": "#1b1613",
        "hat": "fedora", "hat_color": "#6a5136", "hat_band": "#2e2520",
        "buttons": "#c4a460",
    },
    "alex": {
        "display_name": "Alex", "height": 1.70, "build": 0.93,
        "skin": "#d9a982", "hair": "#33261f", "hair_style": "bob",
        "outfit": "blazer",
        "coat": "#3f807c", "coat_dark": "#2f6462", "coat_light": "#55948f",
        "shirt": "#ece6d8", "tie": None, "trousers": "#2f3743",
        "shoes": "#4a3527", "sole": "#231a14",
        "buttons": "#d8d2c2",
        "lanyard": True, "lanyard_color": "#27484b", "badge_accent": "#4ecdc4",
    },
    "jordan": {
        "display_name": "Jordan", "height": 1.74, "build": 0.95,
        "skin": "#c9946d", "hair": "#3a2a22", "hair_style": "wavy",
        "outfit": "blazer",
        "coat": "#46333b", "coat_dark": "#33252c", "coat_light": "#5d454f",
        "shirt": "#e6dcc8", "tie": None, "trousers": "#2c2a30",
        "shoes": "#2e2622", "sole": "#181514",
        "buttons": "#c9a45c",
        "scarf": True, "scarf_color": "#b8444b", "scarf_alt": "#a33a41", "scarf_dark": "#7a2c32",
    },
    "sam": {
        "display_name": "Sam", "height": 1.72, "build": 0.97,
        "skin": "#e0b48f", "hair": "#2f2620", "hair_style": "messy",
        "outfit": "hoodie",
        "coat": "#4a79ab", "coat_dark": "#375d87", "coat_light": "#6a94bf",
        "shirt": "#d9d4c8", "tie": None, "trousers": "#3c5170",
        "shoes": "#d9d6cf", "sole": "#8e8b85",
        "accent": "#e8e2d2", "hood_strings": "#e8e2d2",
        "glasses": True, "glasses_frame": "#23252b", "glasses_lens": "#cfe2ee",
    },
    "riley": {
        "display_name": "Riley", "height": 1.67, "build": 0.90,
        "skin": "#edc4a4", "hair": "#6b4632", "hair_style": "ponytail",
        "outfit": "labcoat",
        "coat": "#e8e4d9", "coat_dark": "#c7c1b1", "coat_light": "#f4f1e8",
        "shirt": "#8b6bb5", "tie": None, "trousers": "#7d8898",
        "shoes": "#e3e0d8", "sole": "#a8a49b",
        "accent": "#a55eea", "hair_tie": "#a55eea", "buttons": "#b9b3a4",
        "stethoscope": True, "pen": True,
    },
    "morgan": {
        "display_name": "Morgan", "height": 1.83, "build": 1.10,
        "skin": "#a7724e", "hair": "#2c2622", "hair_style": "buzz",
        "outfit": "hoodie",
        "coat": "#3b4145", "coat_dark": "#272c30", "coat_light": "#4c5459",
        "shirt": "#d9d4c8", "tie": None, "trousers": "#2c3036",
        "shoes": "#e2e0da", "sole": "#7c8a80",
        "accent": "#3f9e6b", "hood_strings": "#4fbf82", "sleeve_stripe": "#3f9e6b",
        "shoe_stripe": "#3f9e6b",
    },
    "casey": {
        "display_name": "Casey", "height": 1.70, "build": 0.94,
        "skin": "#e2b592", "hair": "#4a3220", "hair_style": "tousled",
        "outfit": "apron",
        "coat": "#c98a3f", "coat_dark": "#a56d2c", "coat_light": "#e0a55a",
        "shirt": "#c98a3f", "tie": None, "trousers": "#3c3a42",
        "shoes": "#6b4a32", "sole": "#2c2018",
        "apron": "#d9cfba", "apron_dark": "#b3a68c",
        "hat": "beret", "hat_color": "#3c6570", "hat_band": "#2c4b54",
        "rolled_sleeves": True, "paint": True, "brush": True,
    },
    "dean": {
        "display_name": "Dean", "height": 1.78, "build": 1.03,
        "skin": "#d4a883", "hair": "#9a968e", "hair_style": "short",
        "outfit": "trench",
        "coat": "#a98c63", "coat_dark": "#826a48", "coat_light": "#c2a67c",
        "shirt": "#d8d3c4", "tie": "#39434f", "trousers": "#3d4854",
        "shoes": "#2a221d", "sole": "#191512",
        "hat": None, "mustache": True,
        "glasses": True, "glasses_frame": "#3a2c22", "glasses_lens": "#d7e3ea",
        "buttons": "#c4a460",
    },
}

# --------------------------------------------------------------------------- materials
_MATS: dict = {}

# Optional mesh-detail multiplier for close-up renderers (dialogue_stage_factory.py).
# Default 1.0 keeps sprite-factory geometry identical; e.g. 1.75 rounds the
# spheres / cylinders / tori used in 512x768 full-body and 384x384 bust renders.
QUALITY = {"seg": 1.0, "face_detail": False}


def _hex_lin(hexstr: str):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def mat(color: str, rough: float = 0.82, metallic: float = 0.0, emit: float = 0.0):
    hexstr = color if color.startswith("#") else "#808080"
    key = (hexstr.lower(), round(rough, 3), round(metallic, 3), round(emit, 3))
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new("cf_%s_%d_%d_%d" % (hexstr.lstrip("#"), int(rough * 100), int(metallic * 100), int(emit * 100)))
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    r, g, bl = _hex_lin(hexstr)
    b.inputs["Base Color"].default_value = (r, g, bl, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if emit > 0:
        b.inputs["Emission Color"].default_value = (r, g, bl, 1.0)
        b.inputs["Emission Strength"].default_value = emit
    _MATS[key] = m
    return m


# --------------------------------------------------------------------------- primitives
def _attach(o, parent, loc):
    if parent is not None:
        o.parent = parent
    o.location = loc


def empty(name, parent=None, loc=(0.0, 0.0, 0.0)):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.05
    bpy.context.scene.collection.objects.link(e)
    _attach(e, parent, loc)
    return e


def box(parent, name, cx, cy, cz, sx, sy, sz, color, bevel=0.015, rot=None, rough=ROUGH_CLOTH,
        metallic=0.0, emit=0.0):
    """Rounded box whose geometry is centred on its own origin, parented at (cx, cy, cz)."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
    o = bpy.context.object
    o.name = name
    o.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat(color, rough, metallic, emit))
    b = min(bevel, min(sx, sy, sz) * 0.38) if bevel > 0 else 0.0
    if b > 0:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = b
        mod.segments = 2
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(40.0)
    if rot is not None:
        o.rotation_euler = rot
    _attach(o, parent, (cx, cy, cz))
    return o


def sphere(parent, name, cx, cy, cz, r, color, scale=(1.0, 1.0, 1.0), rot=None, rough=0.66,
           metallic=0.0, emit=0.0, segs=16, rings=8):
    q = QUALITY.get("seg", 1.0)
    if q != 1.0:
        segs = max(8, int(round(segs * q)))
        rings = max(6, int(round(rings * q)))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=r, location=(0.0, 0.0, 0.0))
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.materials.append(mat(color, rough, metallic, emit))
    if rot is not None:
        o.rotation_euler = rot
    _attach(o, parent, (cx, cy, cz))
    return o


def cyl(parent, name, cx, cy, cz, r, h, color, r2=None, rot=None, sx=1.0, sy=1.0, verts=14,
        rough=ROUGH_CLOTH, metallic=0.0, emit=0.0):
    """Cylinder / frustum centred on its own origin (r = bottom radius, r2 = top radius)."""
    q = QUALITY.get("seg", 1.0)
    if q != 1.0:
        verts = max(8, int(round(verts * q)))
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=(0.0, 0.0, 0.0))
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r2, depth=h, location=(0.0, 0.0, 0.0))
    o = bpy.context.object
    o.name = name
    if sx != 1.0 or sy != 1.0:
        o.scale = (sx, sy, 1.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for p in o.data.polygons:
        if abs(p.normal.z) < 0.85:
            p.use_smooth = True
    o.data.materials.append(mat(color, rough, metallic, emit))
    if rot is not None:
        o.rotation_euler = rot
    _attach(o, parent, (cx, cy, cz))
    return o


def torus(parent, name, cx, cy, cz, major_r, minor_r, color, scale=(1.0, 1.0, 1.0), rot=None,
          rough=0.82, metallic=0.0, emit=0.0, major_seg=16, minor_seg=8):
    q = QUALITY.get("seg", 1.0)
    if q != 1.0:
        major_seg = max(8, int(round(major_seg * q)))
        minor_seg = max(6, int(round(minor_seg * q)))
    bpy.ops.mesh.primitive_torus_add(major_radius=major_r, minor_radius=minor_r,
                                     major_segments=major_seg, minor_segments=minor_seg,
                                     location=(0.0, 0.0, 0.0))
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.materials.append(mat(color, rough, metallic, emit))
    if rot is not None:
        o.rotation_euler = rot
    _attach(o, parent, (cx, cy, cz))
    return o


def torso_front(z, b):
    """Front (-Y) surface of the torso frustum at local torso height z."""
    zc = max(0.0, min(0.47, z))
    return 0.64 * (0.160 + 0.038 * (zc / 0.47)) * b


# --------------------------------------------------------------------------- legs / arms
def build_leg(sign, spec, body):
    tag = "L" if sign < 0 else "R"
    trouser = spec["trousers"]
    hip = empty("leg_" + tag, body, (sign * HIP_X, 0.0, HIP_Z))
    cyl(hip, "thigh_" + tag, 0, 0, -THIGH_LEN * 0.5, 0.062, THIGH_LEN, trouser, r2=0.088, verts=14)
    knee = empty("knee_" + tag, hip, (0.0, 0.0, -THIGH_LEN))
    sphere(knee, "knee_cap_" + tag, 0, 0, 0, 0.066, trouser, scale=(1.0, 1.0, 0.92), rough=ROUGH_CLOTH)
    cyl(knee, "shin_" + tag, 0, 0, -SHIN_LEN * 0.5, 0.050, SHIN_LEN, trouser, r2=0.064, verts=14)
    # shoe + sole (toe points -Y, sole bottom at knee-local z = -(SHIN_LEN + SHOE_DROP))
    cy = -0.05
    cz = -SHIN_LEN - 0.045
    box(knee, "shoe_" + tag, 0, cy, cz, 0.108, 0.25, 0.085, spec["shoes"], bevel=0.034, rough=ROUGH_LEATHER)
    box(knee, "sole_" + tag, 0, cy, cz - 0.035, 0.114, 0.258, 0.028, spec["sole"], bevel=0.012, rough=0.6)
    if spec.get("shoe_stripe"):
        box(knee, "shoe_stripe_" + tag, 0, cy - 0.035, cz + 0.008, 0.112, 0.06, 0.034, spec["shoe_stripe"], bevel=0.014)
    # toe cap highlight (subtle lighter shoe leather at the front)
    sphere(knee, "toe_" + tag, 0, cy - 0.075, cz - 0.004, 0.05, spec["shoes"], scale=(1.05, 0.95, 0.82), rough=ROUGH_LEATHER)
    return hip, knee


def build_arm(sign, spec, torso, sh_x):
    tag = "L" if sign < 0 else "R"
    sleeve = spec["coat"]
    roll = bool(spec.get("rolled_sleeves"))
    arm = empty("arm_" + tag, torso, (sign * sh_x, 0.0, SHOULDER_Z))
    sphere(arm, "shoulder_" + tag, 0, 0, 0, 0.070, sleeve, scale=(1.0, 0.95, 0.95), rough=ROUGH_CLOTH)
    cyl(arm, "upperarm_" + tag, 0, 0, -UPPER_ARM * 0.5, 0.054, UPPER_ARM, sleeve, r2=0.064, verts=14)
    if spec.get("sleeve_stripe"):
        cyl(arm, "armstripe_" + tag, 0, 0, -UPPER_ARM * 0.62, 0.064, 0.030, spec["sleeve_stripe"], verts=14)
    elbow = empty("elbow_" + tag, arm, (0.0, 0.0, -UPPER_ARM))
    fore_col = spec["skin"] if roll else sleeve
    fore_rough = ROUGH_SKIN if roll else ROUGH_CLOTH
    sphere(elbow, "elbow_" + tag, 0, 0, 0, 0.056, fore_col, scale=(1.0, 1.0, 0.95), rough=fore_rough)
    cyl(elbow, "forearm_" + tag, 0, 0, -FOREARM * 0.5, 0.040, FOREARM, fore_col, r2=0.054, verts=14, rough=fore_rough)
    if roll:
        cyl(elbow, "roll_" + tag, 0, 0, -0.028, 0.064, 0.060, spec["coat_light"], verts=14)
    else:
        cyl(elbow, "cuff_" + tag, 0, 0, -FOREARM + 0.024, 0.058, 0.038, spec["coat_dark"], verts=14)
    sphere(elbow, "hand_" + tag, 0, -0.004, -FOREARM - 0.048, 0.050, spec["skin"],
           scale=(0.86, 0.95, 1.15), rough=ROUGH_SKIN)
    return arm, elbow


# --------------------------------------------------------------------------- outfits
def outfit_trench(t, spec, b):
    coat, dark, light = spec["coat"], spec["coat_dark"], spec["coat_light"]
    fy = torso_front(0.375, b)
    box(t, "shirt_strip", 0, -(fy + 0.014), 0.375, 0.10, 0.03, 0.19, spec["shirt"], bevel=0.02,
        rot=(-0.10, 0, 0), rough=0.88)
    box(t, "tie_knot", 0, -(fy + 0.032), 0.447, 0.046, 0.026, 0.040, spec["tie"], bevel=0.01, rot=(-0.12, 0, 0))
    box(t, "tie_blade", 0, -(fy + 0.030), 0.350, 0.044, 0.024, 0.175, spec["tie"], bevel=0.008, rot=(-0.10, 0, 0))
    for s in (-1, 1):
        box(t, "lapel_%d" % s, s * 0.088 * b, -(fy + 0.020), 0.352, 0.088, 0.030, 0.275, light,
            bevel=0.022, rot=(-0.10, s * 0.28, 0), rough=ROUGH_CLOTH)
    box(t, "collar_back", 0, 0.060, 0.468, 0.20 * b, 0.05, 0.075, dark, bevel=0.022)
    for s in (-1, 1):
        box(t, "collar_wing_%d" % s, s * 0.074, -0.072, 0.468, 0.075, 0.036, 0.065, light,
            bevel=0.02, rot=(-0.20, s * 0.35, s * 0.25))
    for s in (-1, 1):
        box(t, "coat_panel_%d" % s, s * 0.086 * b, 0.006, -0.225, 0.158 * b, 0.245, 0.505, coat,
            bevel=0.032, rot=(0, -s * 0.055, s * 0.02))
        box(t, "pocket_%d" % s, s * 0.108 * b, -0.122, -0.125, 0.085, 0.024, 0.032, dark, bevel=0.01)
    box(t, "belt", 0, 0, 0.012, 0.345 * b, 0.245, 0.056, dark, bevel=0.022)
    box(t, "buckle", 0, -0.128 * b, 0.012, 0.06, 0.022, 0.054, "#c4a460", bevel=0.008, rough=0.4, metallic=0.6)
    for i, zz in enumerate((0.125, 0.205)):
        sphere(t, "button_%d" % i, 0.052 * b, -(torso_front(zz, b) + 0.010), zz, 0.015, spec["buttons"],
               rough=0.4, metallic=0.5, segs=10, rings=6)


def outfit_blazer(t, spec, b):
    coat, dark = spec["coat"], spec["coat_dark"]
    cyl(t, "blazer_skirt", 0, 0, -0.062, 0.186 * b, 0.17, coat, r2=0.166 * b, verts=18, sy=0.68)
    fy = torso_front(0.385, b)
    box(t, "shirt_strip", 0, -(fy + 0.014), 0.385, 0.10, 0.03, 0.165, spec["shirt"], bevel=0.02,
        rot=(-0.10, 0, 0), rough=0.88)
    for s in (-1, 1):
        box(t, "lapel_%d" % s, s * 0.078 * b, -(fy + 0.020), 0.382, 0.074, 0.028, 0.215, dark,
            bevel=0.02, rot=(-0.10, s * 0.27, 0))
    box(t, "collar_back", 0, 0.058, 0.466, 0.185 * b, 0.046, 0.066, coat, bevel=0.02)
    box(t, "front_seam", 0, -0.122 * b, -0.055, 0.014, 0.02, 0.15, dark, bevel=0.006)
    for i, zz in enumerate((0.010, -0.060)):
        sphere(t, "button_%d" % i, 0.024, -(0.180 * 0.68 * b + 0.012), zz, 0.014, spec["buttons"],
               rough=0.4, metallic=0.3, segs=10, rings=6)


def outfit_hoodie(t, spec, b):
    hc, dark = spec["coat"], spec["coat_dark"]
    cyl(t, "hoodie_skirt", 0, 0, -0.062, 0.182 * b, 0.17, hc, r2=0.166 * b, verts=18, sy=0.68)
    cyl(t, "hoodie_hem", 0, 0, -0.142, 0.185 * b, 0.04, dark, verts=18, sy=0.68)
    box(t, "kangaroo", 0, -0.122 * b, 0.065, 0.235 * b, 0.04, 0.135, dark, bevel=0.036)
    for s in (-1, 1):
        box(t, "pocket_slit_%d" % s, s * 0.088 * b, -(0.122 * b + 0.022), 0.080, 0.022, 0.014, 0.09, hc,
            bevel=0.006, rot=(0, 0, s * 0.22))
    torus(t, "hood_roll", 0, 0.030, 0.478, 0.082, 0.046, hc, scale=(1.18, 1.05, 0.85))
    sphere(t, "hood_bag", 0, 0.100, 0.495, 0.12, dark, scale=(1.20, 0.62, 0.66), rough=ROUGH_CLOTH)
    if spec.get("accent"):
        torus(t, "hood_trim", 0, 0.030, 0.490, 0.084, 0.018, spec["accent"], scale=(1.20, 1.05, 0.85))
    sc = spec.get("hood_strings", "#e8e2d2")
    for s in (-1, 1):
        cyl(t, "drawstring_%d" % s, s * 0.036, -0.130 * b, 0.402, 0.0075, 0.125, sc, verts=8, rough=0.8)
        sphere(t, "drawtip_%d" % s, s * 0.036, -0.130 * b, 0.334, 0.011, sc, rough=0.8, segs=10, rings=6)


def outfit_labcoat(t, spec, b):
    coat, dark, light = spec["coat"], spec["coat_dark"], spec["coat_light"]
    inner = spec["shirt"]
    fy = torso_front(0.385, b)
    box(t, "inner_top", 0, -(fy + 0.014), 0.385, 0.105, 0.03, 0.16, inner, bevel=0.02, rot=(-0.10, 0, 0), rough=0.85)
    for s in (-1, 1):
        box(t, "coat_panel_%d" % s, s * 0.102 * b, 0.004, -0.225, 0.15 * b, 0.24, 0.50, coat,
            bevel=0.03, rot=(0, -s * 0.06, s * 0.03))
        box(t, "pocket_%d" % s, s * 0.118 * b, -0.122, -0.16, 0.085, 0.02, 0.085, dark, bevel=0.014)
    box(t, "tunic_panel", 0, -0.106, -0.105, 0.10, 0.05, 0.27, inner, bevel=0.02, rough=0.85)
    for s in (-1, 1):
        box(t, "lapel_%d" % s, s * 0.080 * b, -(fy + 0.020), 0.36, 0.075, 0.03, 0.25, light,
            bevel=0.022, rot=(-0.10, s * 0.26, 0))
    box(t, "collar_back", 0, 0.058, 0.466, 0.185 * b, 0.048, 0.07, coat, bevel=0.022)
    box(t, "chest_pocket", 0.112 * b, -(torso_front(0.33, b) + 0.012), 0.33, 0.07, 0.022, 0.065, dark, bevel=0.012)
    if spec.get("pen"):
        cyl(t, "pen_body", 0.118 * b, -(torso_front(0.33, b) + 0.024), 0.37, 0.0085, 0.08, "#3a4a63", verts=10, rough=0.5)
        sphere(t, "pen_cap", 0.118 * b, -(torso_front(0.33, b) + 0.024), 0.412, 0.010, "#c9a45c", rough=0.4, segs=10, rings=6)
    for i, zz in enumerate((0.28, 0.19, 0.10)):
        sphere(t, "button_%d" % i, -0.048 * b, -(torso_front(zz, b) + 0.008), zz, 0.013, spec["buttons"],
               rough=0.5, segs=10, rings=6)


def outfit_apron(t, spec, b):
    shirt_light = spec["coat_light"]
    apron, apron_d = spec["apron"], spec["apron_dark"]
    bib_y = torso_front(0.345, b) + 0.012
    box(t, "apron_bib", 0, -bib_y, 0.345, 0.215 * b, 0.03, 0.20, apron, bevel=0.03, rot=(-0.06, 0, 0), rough=0.9)
    box(t, "apron_skirt", 0, -0.122, -0.165, 0.27 * b, 0.04, 0.44, apron, bevel=0.035, rot=(-0.015, 0, 0), rough=0.9)
    box(t, "apron_band", 0, 0, 0.028, 0.335 * b, 0.242, 0.052, apron_d, bevel=0.02, rough=0.9)
    for s in (-1, 1):
        box(t, "apron_strap_%d" % s, s * 0.072 * b, -0.070, 0.462, 0.03, 0.15, 0.024, apron_d, bevel=0.01,
            rot=(0.85, 0, 0), rough=0.9)
    box(t, "apron_pocket", 0.095 * b, -0.150, -0.115, 0.085, 0.022, 0.075, apron_d, bevel=0.015, rough=0.9)
    if spec.get("paint"):
        bib_splat_y = bib_y + 0.016
        skirt_splat_y = 0.146
        splats = [
            (0.045, bib_splat_y, 0.375, 0.020, "#e8843c"),
            (-0.055, bib_splat_y, 0.325, 0.023, "#4e8f8a"),
            (0.005, bib_splat_y, 0.285, 0.013, "#f0ebdf"),
            (-0.082, skirt_splat_y, -0.050, 0.026, "#a64a4a"),
            (0.045, skirt_splat_y, -0.135, 0.021, "#4e8f8a"),
            (0.098, skirt_splat_y, -0.245, 0.015, "#e8843c"),
            (-0.035, skirt_splat_y, -0.285, 0.022, "#f0ebdf"),
            (-0.095, skirt_splat_y, -0.185, 0.014, "#e0b64a"),
            (0.020, skirt_splat_y, -0.200, 0.012, "#a64a4a"),
        ]
        for i, (xx, yy, zz, rr, cc) in enumerate(splats):
            sphere(t, "paint_%d" % i, xx * b, -yy, zz, rr, cc, scale=(1.0, 0.35, 1.0), rough=0.75, segs=10, rings=6)
    if spec.get("brush"):
        bx, by = 0.098 * b, -0.152
        rot = (0.0, 0.30, 0.0)
        cyl(t, "brush_shaft", bx, by, -0.048, 0.008, 0.16, "#b98a54", verts=8, rot=rot, rough=0.6)
        cyl(t, "brush_ferrule", bx + 0.019, by, -0.005, 0.012, 0.026, "#c4a460", verts=8, rot=rot, rough=0.4, metallic=0.5)
        cyl(t, "brush_tip", bx + 0.028, by, 0.028, 0.013, 0.042, "#e8843c", verts=8, rot=rot, rough=0.7)
    if spec.get("rolled_sleeves"):
        # rolled cuff collars already live on the arm; tiny shoulder seam accent on the bib
        box(t, "apron_tag", -0.085 * b, -(bib_y + 0.014), 0.405, 0.04, 0.02, 0.028, shirt_light, bevel=0.008)


def add_scarf(t, spec, b):
    sc, sd, sa = spec["scarf_color"], spec["scarf_dark"], spec["scarf_alt"]
    torus(t, "scarf_wrap", 0, 0.004, 0.492, 0.078, 0.050, sc, scale=(1.10, 1.08, 0.95), rough=0.92)
    sphere(t, "scarf_bulk", 0, 0.012, 0.462, 0.102, sa, scale=(1.18, 1.04, 0.52), rough=0.92)
    yf = -(torso_front(0.30, b) + 0.056)
    box(t, "scarf_tail_long", 0.040, yf, 0.305, 0.078, 0.036, 0.335, sc, bevel=0.026,
        rot=(-0.07, 0.07, 0.04), rough=0.92)
    box(t, "scarf_tail_short", -0.036, yf + 0.022, 0.365, 0.072, 0.034, 0.215, sa, bevel=0.024,
        rot=(-0.07, -0.06, -0.03), rough=0.92)
    for zz in (0.185, 0.225):
        box(t, "scarf_stripe", 0.047, yf - 0.010, zz, 0.080, 0.038, 0.026, sd, bevel=0.008,
            rot=(-0.07, 0.07, 0.04), rough=0.92)
    box(t, "scarf_stripe_s", -0.034, yf + 0.012, 0.305, 0.074, 0.036, 0.026, sd, bevel=0.008,
        rot=(-0.07, -0.06, -0.03), rough=0.92)
    for k in range(3):
        box(t, "scarf_fringe_%d" % k, 0.018 + k * 0.028, yf - 0.010, 0.108, 0.016, 0.03, 0.055, sd,
            bevel=0.006, rot=(-0.07, 0.07, 0))


def add_lanyard(t, spec, b):
    col = spec.get("lanyard_color", "#27484b")
    acc = spec.get("badge_accent", "#4ecdc4")
    fy = torso_front(0.39, b) + 0.034
    yb = torso_front(0.20, b) + 0.060
    for s in (-1, 1):
        box(t, "lanyard_strap_%d" % s, s * 0.036 * b, -fy, 0.392, 0.023, 0.018, 0.20, col,
            bevel=0.008, rot=(-0.08, s * 0.30, 0), rough=0.8)
    sphere(t, "badge_clip", 0, -yb + 0.012, 0.262, 0.018, "#c4a460", scale=(0.9, 0.7, 1.0), rough=0.4, segs=10, rings=6)
    box(t, "badge_card", 0, -yb, 0.196, 0.088, 0.022, 0.105, "#f0ece0", bevel=0.018, rot=(-0.05, 0, 0))
    box(t, "badge_header", 0.0, -yb - 0.010, 0.233, 0.089, 0.014, 0.028, acc, bevel=0.007, rot=(-0.05, 0, 0))
    box(t, "badge_photo", -0.020, -yb - 0.013, 0.192, 0.028, 0.008, 0.030, "#8090a0", bevel=0.004, rot=(-0.05, 0, 0))
    for k, zz in enumerate((0.204, 0.184)):
        box(t, "badge_line_%d" % k, 0.018, -yb - 0.013, zz, 0.038, 0.008, 0.008, "#5a6470", bevel=0.002, rot=(-0.05, 0, 0))


def add_stethoscope(t, spec, b):
    tube, metal = "#3a4552", "#b9bfc4"
    fy = torso_front(0.345, b) + 0.036
    for s in (-1, 1):
        box(t, "steth_tube_%d" % s, s * 0.036, -fy, 0.345, 0.014, 0.016, 0.20, tube, bevel=0.007,
            rot=(-0.08, s * 0.20, 0))
    yc = torso_front(0.235, b) + 0.036
    cyl(t, "steth_chest", 0.016, -yc, 0.235, 0.028, 0.014, metal, verts=16, rot=(math.pi / 2, 0, 0), rough=0.35, metallic=0.6)


# --------------------------------------------------------------------------- head
def build_head(torso, spec, b):
    head = empty("head", torso, (0.0, 0.0, HEAD_Z))
    skin = spec["skin"]
    hair = spec["hair"]
    style = spec["hair_style"]
    # skull + jaw
    sphere(head, "skull", 0, 0, 0.105, 0.108, skin, scale=(0.93, 0.98, 1.10), rough=ROUGH_SKIN, segs=20, rings=10)
    sphere(head, "jaw", 0, -0.022, 0.052, 0.072, skin, scale=(0.92, 0.92, 0.82), rough=ROUGH_SKIN)
    # ears
    for s in (-1, 1):
        sphere(head, "ear_%d" % s, s * 0.096, 0.004, 0.103, 0.024, skin, scale=(0.5, 0.85, 1.05), rough=ROUGH_SKIN, segs=10, rings=6)
    # eyes / brows / nose / mouth
    eye = "#221c19"
    face_detail = bool(QUALITY.get("face_detail", False))
    for s in (-1, 1):
        if face_detail:
            # close-up dialogue detail: warm sclera + dark iris + tiny catch-light
            sphere(head, "eye_white_%d" % s, s * 0.036, -0.1005, 0.118, 0.0170, "#f0e9dd",
                   scale=(1.02, 0.50, 0.95), rough=0.35, segs=16, rings=8)
            sphere(head, "eye_%d" % s, s * 0.0350, -0.1060, 0.1185, 0.0108, eye,
                   scale=(1.0, 0.50, 1.12), rough=0.30, segs=14, rings=7)
            sphere(head, "eye_glint_%d" % s, s * 0.0350 - 0.0035, -0.1115, 0.1225, 0.0028, "#ffffff",
                   rough=0.2, segs=8, rings=5, emit=0.25)
        else:
            sphere(head, "eye_%d" % s, s * 0.036, -0.0995, 0.118, 0.0125, eye, scale=(1.0, 0.55, 1.15), rough=0.35, segs=12, rings=6)
        box(head, "brow_%d" % s, s * 0.038, -0.101, 0.147, 0.036, 0.016, 0.0085, hair, bevel=0.003,
            rot=(0, s * 0.08, 0), rough=ROUGH_HAIR)
    sphere(head, "nose", 0, -0.107, 0.096, 0.0155, skin, scale=(0.82, 1.0, 1.15), rough=ROUGH_SKIN, segs=12, rings=6)
    box(head, "mouth", 0, -0.100, 0.058, 0.030, 0.012, 0.008, "#a5645a", bevel=0.003, rough=0.7)

    # ---- hair
    if style == "short":
        sphere(head, "hair_cap", 0, 0.020, 0.132, 0.118, hair, scale=(0.98, 1.02, 0.95), rough=ROUGH_HAIR)
        sphere(head, "hair_fringe", 0.012, -0.068, 0.182, 0.062, hair, scale=(1.35, 0.62, 0.52), rough=ROUGH_HAIR)
        for s in (-1, 1):
            sphere(head, "sideburn_%d" % s, s * 0.092, -0.006, 0.112, 0.030, hair, scale=(0.55, 0.75, 1.30), rough=ROUGH_HAIR, segs=12, rings=6)
    elif style == "bob":
        sphere(head, "hair_cap", 0, 0.020, 0.132, 0.118, hair, scale=(0.98, 1.02, 0.95), rough=ROUGH_HAIR)
        sphere(head, "hair_bob", 0, 0.030, 0.080, 0.112, hair, scale=(1.04, 0.92, 1.05), rough=ROUGH_HAIR)
        sphere(head, "hair_fringe", 0.022, -0.070, 0.183, 0.064, hair, scale=(1.32, 0.60, 0.50), rough=ROUGH_HAIR)
        sphere(head, "hair_bun", 0, 0.132, 0.155, 0.050, hair, scale=(1.0, 0.92, 1.0), rough=ROUGH_HAIR)
    elif style == "wavy":
        sphere(head, "hair_cap", 0, 0.020, 0.132, 0.118, hair, scale=(0.98, 1.02, 0.95), rough=ROUGH_HAIR)
        sphere(head, "hair_back", 0, 0.030, 0.075, 0.112, hair, scale=(1.05, 0.92, 1.08), rough=ROUGH_HAIR)
        for s in (-1, 1):
            sphere(head, "hair_lock_%d" % s, s * 0.099, 0.012, 0.010, 0.050, hair, scale=(0.72, 0.86, 1.75), rough=ROUGH_HAIR)
        sphere(head, "hair_fringe", 0.015, -0.068, 0.185, 0.062, hair, scale=(1.28, 0.60, 0.50), rough=ROUGH_HAIR)
    elif style == "messy":
        sphere(head, "hair_cap", 0, 0.020, 0.132, 0.118, hair, scale=(0.98, 1.02, 0.95), rough=ROUGH_HAIR)
        tufts = [(0.032, 0.012, 0.222, 0.045), (-0.042, 0.024, 0.214, 0.042), (0.004, -0.040, 0.222, 0.044),
                 (-0.018, 0.068, 0.212, 0.046), (0.052, 0.062, 0.202, 0.040)]
        for i, (tx, ty, tz, tr) in enumerate(tufts):
            sphere(head, "hair_tuft_%d" % i, tx, ty, tz, tr, hair, scale=(1.05, 1.05, 0.80), rough=ROUGH_HAIR)
        sphere(head, "hair_fringe", 0.020, -0.070, 0.185, 0.060, hair, scale=(1.30, 0.60, 0.50), rough=ROUGH_HAIR)
    elif style == "ponytail":
        sphere(head, "hair_cap", 0, 0.020, 0.132, 0.118, hair, scale=(0.98, 1.02, 0.95), rough=ROUGH_HAIR)
        sphere(head, "hair_pony", 0, 0.124, 0.080, 0.050, hair, scale=(0.86, 0.90, 2.05), rough=ROUGH_HAIR)
        sphere(head, "hair_tie", 0, 0.108, 0.157, 0.034, spec.get("hair_tie", "#a55eea"), scale=(1.0, 0.60, 0.55), rough=0.7)
        for s in (-1, 1):
            sphere(head, "hair_strand_%d" % s, s * 0.094, -0.035, 0.095, 0.030, hair, scale=(0.5, 0.7, 1.5), rough=ROUGH_HAIR, segs=12, rings=6)
        sphere(head, "hair_fringe", 0.020, -0.070, 0.184, 0.063, hair, scale=(1.30, 0.60, 0.50), rough=ROUGH_HAIR)
    elif style == "buzz":
        sphere(head, "hair_cap", 0, 0.020, 0.136, 0.114, hair, scale=(0.985, 1.0, 0.90), rough=ROUGH_HAIR)
        sphere(head, "hair_fringe", 0.010, -0.074, 0.190, 0.055, hair, scale=(1.25, 0.55, 0.45), rough=ROUGH_HAIR)
    elif style == "tousled":
        sphere(head, "hair_cap", 0, 0.020, 0.132, 0.118, hair, scale=(0.98, 1.02, 0.95), rough=ROUGH_HAIR)
        for s in (-1, 1):
            sphere(head, "hair_curl_%d" % s, s * 0.096, 0.008, 0.095, 0.042, hair, scale=(0.80, 0.95, 1.15), rough=ROUGH_HAIR)
        sphere(head, "hair_back", 0, 0.103, 0.085, 0.055, hair, scale=(1.15, 0.75, 1.15), rough=ROUGH_HAIR)
        sphere(head, "hair_tuft_a", 0.055, 0.060, 0.150, 0.045, hair, rough=ROUGH_HAIR)
        sphere(head, "hair_tuft_b", -0.060, 0.050, 0.155, 0.045, hair, rough=ROUGH_HAIR)
        sphere(head, "hair_fringe", 0.010, -0.070, 0.183, 0.060, hair, scale=(1.25, 0.60, 0.50), rough=ROUGH_HAIR)

    # ---- moustache (Dean)
    if spec.get("mustache"):
        for s in (-1, 1):
            box(head, "mustache_%d" % s, s * 0.022, -0.104, 0.070, 0.042, 0.020, 0.018, hair, bevel=0.008,
                rot=(0, s * 0.22, 0), rough=ROUGH_HAIR)

    # ---- glasses
    if spec.get("glasses"):
        frame = spec.get("glasses_frame", "#23252b")
        lens = spec.get("glasses_lens", "#cfe2ee")
        big = 1.0 if style == "messy" else 0.86
        for s in (-1, 1):
            box(head, "glasses_frame_%d" % s, s * 0.040, -0.108, 0.120, 0.060 * big, 0.016, 0.044 * big, frame,
                bevel=0.011, rough=0.4)
            box(head, "glasses_lens_%d" % s, s * 0.040, -0.117, 0.120, 0.046 * big, 0.010, 0.031 * big, lens,
                bevel=0.007, rough=0.2, emit=0.16)
            box(head, "glasses_temple_%d" % s, s * 0.102, -0.044, 0.128, 0.012, 0.108, 0.012, frame, bevel=0.004, rough=0.4)
        box(head, "glasses_bridge", 0, -0.110, 0.126, 0.026, 0.016, 0.012, frame, bevel=0.004, rough=0.4)

    # ---- hat
    hat = spec.get("hat")
    if hat == "fedora":
        hc, hb = spec["hat_color"], spec["hat_band"]
        cyl(head, "fedora_brim", 0, 0.018, 0.200, 0.166, 0.020, hc, verts=24, sy=1.04, rough=0.72)
        cyl(head, "fedora_crown", 0, 0.014, 0.248, 0.114, 0.096, hc, r2=0.090, verts=22, sy=0.93, rough=0.72)
        cyl(head, "fedora_band", 0, 0.014, 0.208, 0.118, 0.028, hb, verts=22, sy=0.93, rough=0.7)
    elif hat == "beret":
        hc, hb = spec["hat_color"], spec["hat_band"]
        sphere(head, "beret", 0.024, 0.006, 0.226, 0.150, hc, scale=(1.05, 1.08, 0.30), rot=(0.0, 0.12, 0.15), rough=0.88)
        sphere(head, "beret_stem", 0.036, 0.010, 0.272, 0.016, hb, scale=(1.0, 1.0, 1.6), rough=0.85, segs=10, rings=6)
        cyl(head, "beret_band", 0, 0.012, 0.196, 0.106, 0.028, hb, verts=20, sy=1.04, rough=0.88)

    return head


# --------------------------------------------------------------------------- whole character
def build_character(spec):
    root = empty("root")
    k = spec["height"] / MODEL_H
    root.scale = (k, k, k)
    body = empty("body", root)
    b = spec["build"]

    leg_l, knee_l = build_leg(-1, spec, body)
    leg_r, knee_r = build_leg(+1, spec, body)

    torso = empty("torso", body, (0.0, 0.0, TORSO_Z))
    cyl(torso, "torso_mesh", 0, 0, 0.235, 0.160 * b, 0.47, spec["coat"], r2=0.198 * b, verts=18, sy=0.64)
    box(torso, "pelvis", 0, 0, -0.060, 0.30 * b, 0.215, 0.17, spec["trousers"], bevel=0.055)
    cyl(torso, "neck", 0, 0, 0.505, 0.047, 0.105, spec["skin"], verts=14, rough=ROUGH_SKIN)

    outfit = spec["outfit"]
    if outfit == "trench":
        outfit_trench(torso, spec, b)
    elif outfit == "blazer":
        outfit_blazer(torso, spec, b)
    elif outfit == "hoodie":
        outfit_hoodie(torso, spec, b)
    elif outfit == "labcoat":
        outfit_labcoat(torso, spec, b)
    elif outfit == "apron":
        outfit_apron(torso, spec, b)
    else:
        raise ValueError("unknown outfit: %r" % outfit)

    if spec.get("scarf"):
        add_scarf(torso, spec, b)
    if spec.get("lanyard"):
        add_lanyard(torso, spec, b)
    if spec.get("stethoscope"):
        add_stethoscope(torso, spec, b)

    sh_x = 0.198 * b + 0.010
    arm_l, elbow_l = build_arm(-1, spec, torso, sh_x)
    arm_r, elbow_r = build_arm(+1, spec, torso, sh_x)

    head = build_head(torso, spec, b)

    return {
        "root": root, "body": body, "torso": torso, "head": head,
        "leg_l": leg_l, "knee_l": knee_l, "leg_r": leg_r, "knee_r": knee_r,
        "arm_l": arm_l, "elbow_l": elbow_l, "arm_r": arm_r, "elbow_r": elbow_r,
        "spec": spec,
    }


# --------------------------------------------------------------------------- animation poses
def compute_pose(anim, fi):
    p = {
        "lift": 0.0, "lean": 0.0, "side_lean": 0.0, "twist": 0.0,
        "head_nod": 0.0, "head_turn": 0.0, "head_tilt": 0.0,
        "leg_l": 0.0, "knee_l": 0.02, "leg_r": 0.0, "knee_r": 0.02,
        "arm_l": (0.0, 0.0, 0.0), "elbow_l": -0.20,
        "arm_r": (0.0, 0.0, 0.0), "elbow_r": -0.20,
    }
    if anim == "idle":
        if fi % 2 == 1:
            p.update({"lift": 0.006, "elbow_l": -0.26, "elbow_r": -0.26,
                      "head_nod": 0.02, "lean": 0.012, "leg_l": 0.0, "leg_r": 0.0,
                      "knee_l": 0.02, "knee_r": 0.02})
        else:
            p.update({"leg_l": -0.015, "leg_r": 0.015, "knee_l": 0.035, "knee_r": 0.035,
                      "arm_l": (0.02, 0.01, 0.0), "arm_r": (-0.02, 0.01, 0.0),
                      "elbow_l": -0.18, "elbow_r": -0.18, "head_turn": -0.03})
    elif anim == "walk":
        # legL, kneeL, legR, kneeR, armL_x, elbowL, armR_x, elbowR, lift, twist, lean
        table = [
            (-0.33, 0.05, 0.28, 0.38, 0.32, -0.20, -0.34, -0.56, 0.000, -0.055, -0.050),
            (0.03, 0.08, -0.08, 0.62, 0.05, -0.32, -0.07, -0.46, 0.000, 0.000, -0.035),
            (0.28, 0.38, -0.33, 0.05, -0.34, -0.56, 0.32, -0.20, 0.000, 0.055, -0.050),
            (-0.08, 0.62, 0.03, 0.08, -0.07, -0.46, 0.05, -0.32, 0.000, 0.000, -0.035),
        ]
        ll, kl, lr, kr, al, el, ar, er, lift, twist, lean = table[fi % 4]
        p.update({
            "leg_l": ll, "knee_l": kl, "leg_r": lr, "knee_r": kr,
            "arm_l": (al, 0.0, 0.0), "elbow_l": el, "arm_r": (ar, 0.0, 0.0), "elbow_r": er,
            "lift": lift, "twist": twist, "lean": lean,
            "head_turn": -twist * 0.7, "head_nod": -lean * 0.55,
        })
    elif anim == "talk":
        table = [
            # armR (x, abd, z), elbowR, armL (x, abd, z), elbowL, nod, turn, tilt, twist, lean, lift
            ((-0.62, 0.26, 0.15), -1.38, (-0.10, 0.02, 0.0), -0.50, -0.03, 0.05, 0.03, 0.05, -0.02, 0.000),
            ((-0.40, 0.20, 0.06), -1.08, (0.02, 0.00, 0.0), -0.34, 0.055, -0.03, -0.05, -0.03, 0.000, 0.006),
        ]
        ar, er, al, el, nod, turn, tilt, twist, lean, lift = table[fi % 2]
        p.update({
            "arm_r": ar, "elbow_r": er, "arm_l": al, "elbow_l": el,
            "head_nod": nod, "head_turn": turn, "head_tilt": tilt,
            "twist": twist, "lean": lean, "lift": lift,
            "leg_l": -0.015, "leg_r": 0.015, "knee_l": 0.035, "knee_r": 0.035,
        })
    return p


def foot_low_z(thigh_x, knee_x):
    """Lowest shoe sole point (model metres) for a leg pose, relative to body origin."""
    knee_z = HIP_Z - THIGH_LEN * math.cos(thigh_x)
    a = thigh_x + knee_x
    z0 = -(SHIN_LEN + SHOE_DROP)
    best = 1e9
    for y0 in (-0.175, 0.075):  # toe, heel
        z = knee_z + y0 * math.sin(a) + z0 * math.cos(a)
        best = min(best, z)
    return best


def set_pose(rig, anim, fi, direction):
    p = compute_pose(anim, fi)
    rig["root"].rotation_euler = (0.0, 0.0, math.radians(DIR_YAW[direction]))
    rig["torso"].rotation_euler = (p["lean"], p["side_lean"], p["twist"])
    rig["head"].rotation_euler = (p["head_nod"], p["head_tilt"], p["head_turn"])
    rig["leg_l"].rotation_euler = (p["leg_l"], 0.0, 0.0)
    rig["knee_l"].rotation_euler = (p["knee_l"], 0.0, 0.0)
    rig["leg_r"].rotation_euler = (p["leg_r"], 0.0, 0.0)
    rig["knee_r"].rotation_euler = (p["knee_r"], 0.0, 0.0)
    rig["arm_l"].rotation_euler = (p["arm_l"][0], ARM_ABD + p["arm_l"][1], p["arm_l"][2])
    rig["arm_r"].rotation_euler = (p["arm_r"][0], -(ARM_ABD + p["arm_r"][1]), p["arm_r"][2])
    rig["elbow_l"].rotation_euler = (p["elbow_l"], 0.0, 0.0)
    rig["elbow_r"].rotation_euler = (p["elbow_r"], 0.0, 0.0)
    low = min(foot_low_z(p["leg_l"], p["knee_l"]), foot_low_z(p["leg_r"], p["knee_r"]))
    rig["body"].location = (0.0, 0.0, -low + p["lift"])


# --------------------------------------------------------------------------- lighting / camera / render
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


def setup_lights():
    scene = bpy.context.scene
    world = bpy.data.worlds.new("CF_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (WORLD_COLOR[0], WORLD_COLOR[1], WORLD_COLOR[2], 1.0)
    bg.inputs[1].default_value = WORLD_STRENGTH
    _sun("CF_Key", KEY_FROM, KEY_ENERGY, KEY_COLOR, KEY_ANGLE)
    _sun("CF_Fill", FILL_FROM, FILL_ENERGY, FILL_COLOR, FILL_ANGLE)


def setup_camera():
    scene = bpy.context.scene
    cam_d = bpy.data.cameras.new("CF_Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = FRAME_ORTHO
    cam_d.clip_start = 0.1
    cam_d.clip_end = 100.0
    cam = bpy.data.objects.new("CF_Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    v = Vector((-COS_E / math.sqrt(2.0), -COS_E / math.sqrt(2.0), SIN_E))
    cam.location = Vector((0.0, 0.0, FRAME_CENTER_Z)) + v * 12.0
    cam.rotation_euler = (Vector((0.0, 0.0, FRAME_CENTER_Z)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    return cam


def configure_render(render_res, samples, threads):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.max_bounces = 2
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 1
    sc.cycles.transmission_bounces = 0
    sc.cycles.transparent_max_bounces = 2
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.render.use_persistent_data = True
    sc.render.resolution_x = render_res
    sc.render.resolution_y = render_res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    sc.render.image_settings.compression = 15
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0
    sc.render.threads_mode = "FIXED"
    sc.render.threads = threads


# --------------------------------------------------------------------------- PNG codec (self-contained)
def png_write(path, arr):
    """Write uint8 HxWx4 (RGBA) array as a PNG (filter 0)."""
    arr = np.ascontiguousarray(arr, dtype=np.uint8)
    h, w, ch = arr.shape
    assert ch == 4
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw.extend(arr[y].tobytes())

    def chunk(typ, data):
        return struct.pack(">I", len(data)) + typ + data + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(out)


def png_read(path):
    """Read an 8-bit non-interlaced RGB/RGBA PNG into a uint8 HxWx4 array."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG: %s" % path)
    pos = 8
    idat = []
    w = h = bitdepth = colortype = None
    while pos < len(data):
        ln, typ = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, bitdepth, colortype, _comp, _filt, interlace = struct.unpack(">IIBBBBB", chunk)
        elif typ == b"IDAT":
            idat.append(chunk)
        elif typ == b"IEND":
            break
    if bitdepth != 8 or colortype not in (2, 6) or interlace != 0:
        raise ValueError("unsupported PNG format (%s, depth=%s, ct=%s, interlace=%s)" % (path, bitdepth, colortype, interlace))
    ch = 4 if colortype == 6 else 3
    raw = zlib.decompress(b"".join(idat))
    stride = w * ch
    out = np.zeros((h, w, 4), dtype=np.uint8)
    prev = np.zeros(stride, dtype=np.int32)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
        line = np.frombuffer(raw, dtype=np.uint8, count=stride, offset=p).astype(np.int32)
        p += stride
        if ft == 0:
            cur = line.copy()
        elif ft == 1:
            cur = line.copy()
            for i in range(ch, stride):
                cur[i] = (cur[i] + cur[i - ch]) & 255
        elif ft == 2:
            cur = (line + prev) & 255
        elif ft == 3:
            cur = line.copy()
            for i in range(stride):
                a = cur[i - ch] if i >= ch else 0
                cur[i] = (cur[i] + ((a + int(prev[i])) >> 1)) & 255
        elif ft == 4:
            cur = line.copy()
            for i in range(stride):
                a = int(cur[i - ch]) if i >= ch else 0
                b = int(prev[i])
                c = int(prev[i - ch]) if i >= ch else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                cur[i] = (cur[i] + pr) & 255
        else:
            raise ValueError("unsupported PNG filter %d" % ft)
        cur = cur.astype(np.int32)
        prev = cur
        out[y, :, :3] = cur.reshape(w, ch)[:, :3]
        out[y, :, 3] = cur.reshape(w, ch)[:, 3] if ch == 4 else 255
    return out


# --------------------------------------------------------------------------- post-processing
def cell_ground_px(cell=CELL):
    gx = cell * 0.5
    gy = cell * 0.5 + (Z_S * FRAME_CENTER_Z / FRAME_ORTHO) * cell
    return gx, gy


def downsample_to_cell(raw_u8, cell=CELL):
    """Premultiplied box downsample from (cell*factor) RGBA to cell RGBA float (straight alpha, 0..1)."""
    h, w = raw_u8.shape[:2]
    if h != w or h % cell != 0:
        raise ValueError("render res %dx%d is not an integer multiple of cell %d" % (w, h, cell))
    factor = h // cell
    f = raw_u8.astype(np.float32) / 255.0
    a = f[..., 3:4]
    prem = np.concatenate([f[..., :3] * a, a], axis=2)
    blocks = prem.reshape(cell, factor, cell, factor, 4).mean(axis=(1, 3))
    oa = blocks[..., 3:4]
    rgb = np.where(oa > 1e-6, blocks[..., :3] / np.maximum(oa, 1e-6), 0.0)
    return np.concatenate([rgb, oa], axis=2)


def composite_contact_shadow(cell_f, alpha=0.30, color=(0.055, 0.048, 0.042)):
    """Bake a soft elliptical contact shadow under the feet (straight-alpha cell float 0..1)."""
    h, w = cell_f.shape[:2]
    gx, gy = cell_ground_px(w)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rx, ry = w * 0.125, w * 0.036
    d = ((xx - gx) / rx) ** 2 + ((yy - gy) / ry) ** 2
    sa = np.clip(1.0 - d, 0.0, 1.0) ** 1.5 * alpha
    ca = cell_f[..., 3]
    out_a = sa + ca * (1.0 - sa)
    denom = np.maximum(out_a, 1e-6)
    shadow_rgb = np.array(color, dtype=np.float32)[None, None, :]
    out_rgb = (shadow_rgb * sa[..., None] + cell_f[..., :3] * (ca * (1.0 - sa))[..., None]) / denom[..., None]
    return np.concatenate([out_rgb, out_a[..., None]], axis=2)


def to_u8(arr_f):
    return np.clip(arr_f * 255.0 + 0.5, 0, 255).astype(np.uint8)


# --------------------------------------------------------------------------- contact sheet
_FONT = {
    "A": ("010", "101", "111", "101", "101"), "B": ("110", "101", "110", "101", "110"),
    "C": ("011", "100", "100", "100", "011"), "D": ("110", "101", "101", "101", "110"),
    "E": ("111", "100", "110", "100", "111"), "F": ("111", "100", "110", "100", "100"),
    "G": ("011", "100", "101", "101", "011"), "H": ("101", "101", "111", "101", "101"),
    "I": ("111", "010", "010", "010", "111"), "J": ("001", "001", "001", "101", "010"),
    "K": ("101", "101", "110", "101", "101"), "L": ("100", "100", "100", "100", "111"),
    "M": ("101", "111", "111", "101", "101"), "N": ("101", "111", "111", "111", "101"),
    "O": ("010", "101", "101", "101", "010"), "P": ("110", "101", "110", "100", "100"),
    "Q": ("010", "101", "101", "110", "011"), "R": ("110", "101", "110", "101", "101"),
    "S": ("011", "100", "010", "001", "110"), "T": ("111", "010", "010", "010", "010"),
    "U": ("101", "101", "101", "101", "111"), "V": ("101", "101", "101", "101", "010"),
    "W": ("101", "101", "111", "111", "101"), "X": ("101", "101", "010", "101", "101"),
    "Y": ("101", "101", "010", "010", "010"), "Z": ("111", "001", "010", "100", "111"),
    "0": ("111", "101", "101", "101", "111"), "1": ("010", "110", "010", "010", "111"),
    "2": ("110", "001", "010", "100", "111"), "3": ("111", "001", "011", "001", "111"),
    "4": ("101", "101", "111", "001", "001"), "5": ("111", "100", "110", "001", "110"),
    "6": ("011", "100", "111", "101", "111"), "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"), "9": ("111", "101", "111", "001", "110"),
    "_": ("000", "000", "000", "000", "111"), "-": ("000", "000", "111", "000", "000"),
    " ": ("000", "000", "000", "000", "000"), ".": ("000", "000", "000", "000", "010"),
}


def text_width(text, scale=2):
    return max(0, len(text) * (3 * scale + 2) - 2)


def draw_text(img, x, y, text, color, scale=2):
    h, w = img.shape[:2]
    cx = x
    for chx in text.upper():
        glyph = _FONT.get(chx, _FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    yy0 = y + gy * scale
                    xx0 = cx + gx * scale
                    if 0 <= yy0 < h - scale and 0 <= xx0 < w - scale:
                        img[yy0:yy0 + scale, xx0:xx0 + scale, :3] = color
        cx += 3 * scale + 2


def make_contact_sheet(path, char_id, mode, dirs, cols, cells):
    """cells: dict[(direction, anim, idx)] -> uint8 cell RGBA (CELL x CELL)."""
    cell, gap, pad, label_w, header_h = CELL, 6, 6, 92, 30
    ncol, nrow = len(cols), len(dirs)
    sheet_w = pad * 2 + label_w + ncol * cell + (ncol - 1) * gap
    sheet_h = pad * 2 + header_h + nrow * cell + (nrow - 1) * gap
    sheet = np.zeros((sheet_h, sheet_w, 4), dtype=np.float32)
    sheet[..., :3] = np.array([24, 27, 32], dtype=np.float32) / 255.0
    sheet[..., 3] = 1.0
    text_col = np.array([205, 210, 218], dtype=np.float32) / 255.0
    sub_col = np.array([140, 146, 156], dtype=np.float32) / 255.0
    # header labels
    for ci, (anim, idx) in enumerate(cols):
        label = "%s %d" % (anim.upper(), idx)
        x0 = pad + label_w + ci * (cell + gap)
        draw_text(sheet, x0 + (cell - text_width(label, 2)) // 2, pad + 8, label, sub_col, 2)
    # row labels + cells
    for ri, d in enumerate(dirs):
        y0 = pad + header_h + ri * (cell + gap)
        label = d.upper().replace("_", " ")
        draw_text(sheet, pad, y0 + cell // 2 - 5, label, text_col, 2)
        for ci, (anim, idx) in enumerate(cols):
            x0 = pad + label_w + ci * (cell + gap)
            # cell backdrop
            sheet[y0:y0 + cell, x0:x0 + cell, :3] = np.array([42, 46, 53], dtype=np.float32) / 255.0
            # subtle floor band at the ground row so grounded feet read
            gy = int(round(cell_ground_px(cell)[1]))
            sheet[y0 + gy:y0 + gy + 1, x0:x0 + cell, :3] = np.array([54, 58, 66], dtype=np.float32) / 255.0
            frame = cells[(d, anim, idx)].astype(np.float32) / 255.0
            a = frame[..., 3:4]
            bg = sheet[y0:y0 + cell, x0:x0 + cell, :3]
            sheet[y0:y0 + cell, x0:x0 + cell, :3] = frame[..., :3] * a + bg * (1.0 - a)
    png_write(path, to_u8(sheet))


# --------------------------------------------------------------------------- CLI + main loop
def parse_cli(argv):
    pos, kv = [], {}
    for tok in argv:
        if "=" in tok:
            k, v = tok.split("=", 1)
            kv[k.strip().lower()] = v.strip()
        elif tok.strip():
            pos.append(tok.strip())
    char_arg = pos[0].lower() if pos else "detective"
    mode = (pos[1].lower() if len(pos) > 1 else "draft")
    views_tok = pos[2].lower() if len(pos) > 2 else kv.get("views", "all").lower()
    anims_tok = kv.get("anims", "all").lower()
    if char_arg == "all":
        chars = list(CHARACTERS.keys())
    else:
        chars = [c.strip() for c in char_arg.split(",") if c.strip()]
        bad = [c for c in chars if c not in CHARACTERS]
        if not chars or bad:
            raise SystemExit("unknown character %r (choose: %s, all)" % (bad or char_arg, ", ".join(CHARACTERS)))
    if mode not in MODES:
        raise SystemExit("unknown mode %r (draft|final)")
    cfg = dict(MODES[mode])
    if "res" in kv:
        cfg["render_res"] = int(kv["res"])
    if "samples" in kv:
        cfg["samples"] = int(kv["samples"])
    if "threads" in kv:
        cfg["threads"] = int(kv["threads"])
    if cfg["render_res"] % CELL != 0:
        raise SystemExit("res must be a multiple of %d" % CELL)
    if views_tok in ("all", ""):
        dirs = list(DIRECTIONS)
    elif views_tok == "cardinal":
        dirs = list(CARDINAL)
    else:
        dirs = [v.strip() for v in views_tok.split(",") if v.strip()]
        bad = [d for d in dirs if d not in DIRECTIONS]
        if bad:
            raise SystemExit("unknown directions %r (valid: %s)" % (bad, ", ".join(DIRECTIONS)))
    if anims_tok in ("all", ""):
        anims = list(ANIM_ORDER)
    else:
        anims = [a.strip() for a in anims_tok.split(",") if a.strip()]
        bad = [a for a in anims if a not in ANIMS]
        if bad:
            raise SystemExit("unknown animations %r (valid: %s)" % (bad, ", ".join(ANIM_ORDER)))
        anims = [a for a in ANIM_ORDER if a in anims]
    return {
        "chars": chars, "mode": mode, "dirs": dirs, "anims": anims, "cfg": cfg,
        "keepraw": kv.get("keepraw", "0") not in ("0", "false", "no"),
        "shadow": kv.get("shadow", "1") not in ("0", "false", "no"),
    }


def render_character(cid, mode, dirs, anims, cfg, keepraw=False, shadow=True):
    spec = CHARACTERS[cid]
    out_dir = OUT_ROOT / cid / mode
    frames_dir = out_dir / "frames"
    raw_dir = out_dir / "raw"
    frames_dir.mkdir(parents=True, exist_ok=True)
    if keepraw:
        raw_dir.mkdir(parents=True, exist_ok=True)
    tmp_raw = out_dir / "_raw_tmp.png"
    render_res = cfg["render_res"]
    factor = render_res // CELL

    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()
    rig = build_character(spec)
    setup_lights()
    setup_camera()
    configure_render(render_res, cfg["samples"], cfg["threads"])
    scene = bpy.context.scene

    cells = {}
    frame_files = {}
    col_list = [(a, i) for a in anims for i in range(ANIMS[a]["frames"])]
    t_start = time.time()
    n_frames = 0
    for d in dirs:
        for anim in anims:
            for fi in range(ANIMS[anim]["frames"]):
                name = "%s_%s_%d" % (anim, d, fi)
                set_pose(rig, anim, fi, d)
                raw_path = (raw_dir / (name + ".png")) if keepraw else tmp_raw
                scene.render.filepath = str(raw_path)
                bpy.ops.render.render(write_still=True)
                raw_u8 = png_read(raw_path)
                cell_f = downsample_to_cell(raw_u8, CELL)
                if shadow:
                    cell_f = composite_contact_shadow(cell_f)
                cell_u8 = to_u8(cell_f)
                png_write(frames_dir / (name + ".png"), cell_u8)
                cells[(d, anim, fi)] = cell_u8
                frame_files[name] = "frames/%s.png" % name
                n_frames += 1
        print("  [%s/%s] %d/%d frames  (%.1fs elapsed)" % (cid, mode, n_frames, len(dirs) * len(col_list), time.time() - t_start), flush=True)
    elapsed = time.time() - t_start
    if tmp_raw.exists():
        tmp_raw.unlink()

    # alpha extents (silhouette only, alpha > 64) + clip detection
    all_a = np.stack([cells[(d, a, i)][..., 3] for d in dirs for (a, i) in col_list])  # N,H,W
    mask = all_a > 64
    ys, xs = np.where(mask.any(axis=0))
    if len(xs):
        ext = {"min_x": int(xs.min()), "max_x": int(xs.max()), "min_y": int(ys.min()), "max_y": int(ys.max())}
        ext["margins_px"] = {"left": ext["min_x"], "right": CELL - 1 - ext["max_x"], "top": ext["min_y"], "bottom": CELL - 1 - ext["max_y"]}
    else:
        ext = {"min_x": 0, "max_x": 0, "min_y": 0, "max_y": 0, "margins_px": {"left": 0, "right": 0, "top": 0, "bottom": 0}}
    clipped = []
    for d in dirs:
        for (a, i) in col_list:
            al = cells[(d, a, i)][..., 3]
            if al[0, :].max() > 40 or al[-1, :].max() > 40 or al[:, 0].max() > 40 or al[:, -1].max() > 40:
                clipped.append("%s_%s_%d" % (a, d, i))
    if clipped:
        print("  WARN_CLIP %s: silhouette touches cell border in %s" % (cid, ", ".join(clipped[:8])), flush=True)

    sheet_path = out_dir / "contact_sheet.png"
    make_contact_sheet(sheet_path, cid, mode, dirs, col_list, cells)

    meta = {
        "factory": "character_factory",
        "version": 1,
        "character": cid,
        "display_name": spec.get("display_name", cid.title()),
        "mode": mode,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "cell_size": [CELL, CELL],
        "render_res": render_res,
        "downsample": "premultiplied box %dx -> %d" % (factor, CELL),
        "samples": cfg["samples"],
        "threads": cfg["threads"],
        "camera": {
            "projection": "orthographic",
            "azimuth_deg": 45.0,
            "elevation_deg": EL_DEG,
            "view_dir": [-COS_E / math.sqrt(2.0), -COS_E / math.sqrt(2.0), SIN_E],
            "ortho_scale_m": FRAME_ORTHO,
            "target_world_m": [0.0, 0.0, FRAME_CENTER_Z],
            "film_transparent": True,
            "note": "Same locked iso camera + warm key/cool fill/cool ambient as room_factory day plates.",
        },
        "lighting": {
            "world_color": list(WORLD_COLOR), "world_strength": WORLD_STRENGTH,
            "key": {"from": list(KEY_FROM), "energy": KEY_ENERGY, "color": list(KEY_COLOR), "angle_deg": KEY_ANGLE},
            "fill": {"from": list(FILL_FROM), "energy": FILL_ENERGY, "color": list(FILL_COLOR), "angle_deg": FILL_ANGLE},
        },
        "directions": dirs,
        "direction_yaw_deg": {d: DIR_YAW[d] for d in dirs},
        "direction_order": "clockwise on screen, down faces camera",
        "animations": {a: ANIMS[a] for a in anims},
        "grid": {
            "rows": "directions (metadata.directions order)",
            "columns": [{"anim": a, "frame": i} for (a, i) in col_list],
            "contact_sheet": "contact_sheet.png",
        },
        "frames": frame_files,
        "alpha_extents": ext,
        "baked_contact_shadow": bool(shadow),
        "clip_warnings": clipped,
        "palette": {k: v for k, v in spec.items() if isinstance(k, (str, int, float, bool)) and (k.startswith("#") or k.endswith("_color") or k in ("skin", "hair", "coat", "coat_dark", "coat_light", "shirt", "tie", "trousers", "shoes", "sole", "accent", "hat_color", "hat_band", "scarf_color", "scarf_alt", "scarf_dark", "lanyard_color", "badge_accent", "apron", "apron_dark", "glasses_frame", "glasses_lens", "hood_strings", "sleeve_stripe", "shoe_stripe", "hair_tie", "buttons"))},
        "source": "tools/blender/character_factory.py",
        "timing_sec": round(elapsed, 2),
        "frame_count": n_frames,
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("CHARACTER_DONE %s %s frames=%d sec=%.1f (%.2fs/frame) margins=%s out=%s" % (
        cid, mode, n_frames, elapsed, elapsed / max(1, n_frames), ext["margins_px"], out_dir), flush=True)
    if clipped:
        print("CHARACTER_CLIP_WARNINGS %s %s" % (cid, clipped), flush=True)
    return meta


def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    opts = parse_cli(args)
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    print("CHARACTER_FACTORY_START chars=%s mode=%s dirs=%d anims=%s res=%d samples=%d threads=%d out=%s" % (
        opts["chars"], opts["mode"], len(opts["dirs"]), opts["anims"], opts["cfg"]["render_res"],
        opts["cfg"]["samples"], opts["cfg"]["threads"], OUT_ROOT), flush=True)
    for cid in opts["chars"]:
        render_character(cid, opts["mode"], opts["dirs"], opts["anims"], opts["cfg"],
                         keepraw=opts["keepraw"], shadow=opts["shadow"])
    print("CHARACTER_FACTORY_DONE total_sec=%.1f" % (time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
