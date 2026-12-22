"""Project Chimera — Blender prop factory.

Runs headless in Blender 5.3:
    blender.exe -b --factory-startup --python tools/blender/prop_factory.py -- bed_alex

Each prop family is built from real-world dimensions (metres) with bevels and
Principled materials from the Archival Cutaway palette, then rendered with an
orthographic isometric camera (45 deg azimuth, 35.264 deg elevation, matching
the cutaway plate) to a transparent 640x640 PNG; tools/normalize_props.py turns
that into the 320x320 sprite. Variants share geometry invariants (camera,
lighting, scale, edge language) and vary material palette + accessories.
"""

import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW_DIR = os.path.join(os.environ.get("TEMP", "/tmp"), "chimera_blender_raw")
os.makedirs(RAW_DIR, exist_ok=True)

# --------------------------------------------------------------------------- colour
def hex_lin(h):
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)

# Archival Cutaway palette (sampled from the live plate, plus variants)
PALETTE = {
    "wood": "#b5896a", "wood_light": "#c9a37a", "wood_dark": "#7e5a3e", "wood_deep": "#584032",
    "leg": "#2f2a24", "teal": "#4e7470", "teal_light": "#6f948c", "teal_dark": "#30585e",
    "cream": "#ded4bc", "paper": "#eae2ce", "sheet": "#d8d0be", "white": "#e6e2d8",
    "cork": "#8a6244", "red": "#a6584c", "red_dark": "#7c3e38", "crimson": "#8f3b3f",
    "blue": "#688488", "navy": "#3b5266", "slate": "#66727a", "slate_dark": "#3e4a52", "slate_light": "#8c989e",
    "amber": "#c68e4e", "brass": "#c4a460", "sage": "#808e85", "olive": "#6f7a4d",
    "charcoal": "#4f5357", "mustard": "#b8924a", "ochre": "#b07a3e", "pale_blue": "#a9c0c8",
    "green": "#5e8a5c", "leaf": "#5c8a5a", "ink": "#1c1e1c", "green_led": "#8cd680",
}

_mats = {}


def mat(name, rough=0.78, metallic=0.0):
    key = (name, rough, metallic)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    r, g, b = hex_lin(PALETTE[name]) if name in PALETTE else hex_lin(name)
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    _mats[key] = m
    return m


# --------------------------------------------------------------------------- primitives
def box(name, loc, size, color, bevel=0.02, rough=0.78, rot=(0, 0, 0), metallic=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat(color, rough, metallic))
    if bevel > 0:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = min(bevel, min(size) * 0.45)
        mod.segments = 2
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(35)
        bpy.ops.object.shade_smooth()
    return o


def cyl(name, loc, radius, depth, color, verts=20, rot=(0, 0, 0), bevel=0.008, rough=0.7, metallic=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat(color, rough, metallic))
    if bevel > 0:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = min(bevel, radius * 0.4, depth * 0.3)
        mod.segments = 2
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(40)
        bpy.ops.object.shade_smooth()
    return o


def sphere(name, loc, radius, color, scale=(1, 1, 1), rough=0.75):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=radius, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat(color, rough))
    return o


def scene_clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()


# --------------------------------------------------------------------------- shared setup
def setup_scene():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 10
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 480
    scene.render.resolution_y = 480
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.70, 0.77, 0.86, 1.0)
    bg.inputs[1].default_value = 0.50

    # Warm key from the upper-left-front, soft cool fill from the right.
    key_d = bpy.data.lights.new("Key", "SUN")
    key_d.energy = 2.5
    key_d.angle = math.radians(14)
    key_d.color = (1.0, 0.95, 0.86)
    key = bpy.data.objects.new("Key", key_d)
    scene.collection.objects.link(key)
    key.rotation_euler = (math.radians(52), 0.0, math.radians(-32))

    fill_d = bpy.data.lights.new("Fill", "SUN")
    fill_d.energy = 0.55
    fill_d.angle = math.radians(30)
    fill_d.color = (0.74, 0.84, 1.0)
    fill = bpy.data.objects.new("Fill", fill_d)
    scene.collection.objects.link(fill)
    fill.rotation_euler = (math.radians(62), 0.0, math.radians(125))

    # camera: orthographic, azimuth 45 deg (front-right), elevation 35.264 deg
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene, cam


def render_auto(scene, cam, out_path, margin=1.14, target_z=None):
    """Aim an orthographic isometric camera so all meshes fit with `margin`."""
    az = math.radians(45.0)
    el = math.radians(35.264)
    view = Vector((math.cos(az) * math.cos(el), -math.sin(az) * math.cos(el), math.sin(el)))
    right = Vector((math.cos(az), math.sin(az), 0.0))
    up = Vector((0.0, 0.0, 1.0))

    pts = []
    for o in scene.objects:
        if o.type != "MESH" or o.name == "Ground":
            continue
        for c in o.bound_box:
            pts.append(o.matrix_world @ Vector(c))
    xs = [p.dot(right) for p in pts]
    ys = [p.dot(up) for p in pts]
    zs = [p.z for p in pts]
    cx = (max(xs) + min(xs)) * 0.5
    cy = (max(ys) + min(ys)) * 0.5
    cz = target_z if target_z is not None else (max(zs) + min(zs)) * 0.5
    center = right * cx + up * cy + view * 0.0
    center.z = cz
    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    piece = max(span_x, span_y)
    cam.data.ortho_scale = piece * margin
    cam.location = center + view * 8.0
    direction = center - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    # shadow catcher plane
    bpy.ops.mesh.primitive_plane_add(size=8.0, location=(center.x, center.y, min(zs) - 0.005))
    plane = bpy.context.object
    plane.name = "Ground"
    gm = bpy.data.materials.new("GroundMat")
    gm.use_nodes = True
    bsdf = gm.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.035, 0.03, 0.025, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    plane.data.materials.append(gm)
    plane.is_shadow_catcher = True

    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print("RENDERED", out_path)


# --------------------------------------------------------------------------- beds
BED_VARIANTS = {
    "bed_alex": dict(style="panel", wood="wood", wood_dark="wood_dark", sheet="sheet", blanket="teal", throw="amber", pillow="white", accessories=[]),
    "bed_jordan": dict(style="spindle", wood="wood_dark", wood_dark="wood_deep", sheet="cream", blanket="crimson", throw="wood_light", pillow="white", accessories=["scripts"]),
    "bed_sam": dict(style="platform", wood="wood", wood_dark="wood_dark", sheet="sheet", blanket="navy", throw="teal", pillow="white", accessories=["laptop"]),
    "bed_riley": dict(style="metal", wood="slate_dark", wood_dark="slate_dark", sheet="white", blanket="pale_blue", throw="cream", pillow="white", accessories=["books"]),
    "bed_morgan": dict(style="slat", wood="wood_dark", wood_dark="wood_deep", sheet="cream", blanket="charcoal", throw="mustard", pillow="cream", accessories=["scarf"]),
    "bed_casey": dict(style="panel", wood="wood", wood_dark="wood_dark", sheet="sheet", blanket="teal_light", throw="ochre", pillow="cream", accessories=["sketchbook"]),
    "bed_daniel": dict(style="antique", wood="wood_deep", wood_dark="leg", sheet="cream", blanket="olive", throw="wood_light", pillow="cream", accessories=["box"]),
}


def build_bed(v):
    style = v.get("style", "panel")
    wood, wood_dark = v["wood"], v["wood_dark"]
    sheet, blanket, throw, pillow = v["sheet"], v["blanket"], v["throw"], v["pillow"]
    metal = style == "metal"

    # === base / legs ===
    if style == "platform":
        # low platform base with recessed plinth, no separate legs
        box("plinth", (0, 0, 0.07), (0.86, 1.86, 0.14), wood_dark, 0.02)
        box("frame", (0, 0, 0.19), (1.02, 2.06, 0.13), wood, 0.03)
    elif metal:
        for x in (-0.45, 0.45):
            for y in (-0.94, 0.94):
                cyl("leg", (x, y, 0.10), 0.028, 0.20, wood_dark, 12, bevel=0.004, rough=0.45, metallic=0.5)
        box("frame_rail_l", (-0.46, 0, 0.24), (0.035, 1.98, 0.10), wood_dark, 0.008, metallic=0.4)
        box("frame_rail_r", (0.46, 0, 0.24), (0.035, 1.98, 0.10), wood_dark, 0.008, metallic=0.4)
        box("frame_rail_f", (0, -0.96, 0.24), (0.94, 0.035, 0.10), wood_dark, 0.008, metallic=0.4)
        box("frame_rail_b", (0, 0.96, 0.24), (0.94, 0.035, 0.10), wood_dark, 0.008, metallic=0.4)
    else:
        for x in (-0.44, 0.44):
            for y in (-0.93, 0.93):
                box("leg", (x, y, 0.07), (0.09, 0.09, 0.14), "leg", 0.015)
        box("frame", (0, 0, 0.20), (1.00, 2.04, 0.16), wood_dark, 0.025)

    # === mattress / sheet ===
    box("mattress", (0, 0, 0.365), (0.90, 1.94, 0.17), sheet, 0.045)
    # blanket top + drapes
    box("blanket", (0, -0.27, 0.47), (0.945, 1.24, 0.06), blanket, 0.03)
    box("blanket_l", (0.468, -0.27, 0.375), (0.036, 1.24, 0.21), blanket, 0.012)
    box("blanket_r", (-0.468, -0.27, 0.375), (0.036, 1.24, 0.21), blanket, 0.012)
    box("blanket_foot", (0, -0.985, 0.375), (0.945, 0.036, 0.21), blanket, 0.012)
    # throw across the foot
    box("throw", (0, -0.60, 0.508), (0.962, 0.24, 0.024), throw, 0.01)
    box("throw_l", (0.49, -0.60, 0.44), (0.026, 0.24, 0.155), throw, 0.01)
    box("throw_r", (-0.49, -0.60, 0.44), (0.026, 0.24, 0.155), throw, 0.01)
    # folded sheet edge
    box("hem", (0, 0.315, 0.49), (0.945, 0.12, 0.065), "cream", 0.022)
    # pillow
    box("pillow", (0, 0.69, 0.50), (0.62, 0.38, 0.115), pillow, 0.05)
    box("pillow_top", (0, 0.695, 0.565), (0.52, 0.28, 0.032), "cream", 0.014)

    # === headboard / footboard by style ===
    hb_y = 0.99
    top_z = 1.05
    if style == "panel":
        for x in (-0.47, 0.47):
            box("post", (x, hb_y, 0.56), (0.08, 0.08, 0.92), wood_dark, 0.016)
        box("headboard", (0, 1.00, 0.70), (0.88, 0.06, 0.74), wood, 0.018)
        box("headboard_inlay", (0, 0.965, 0.72), (0.66, 0.02, 0.50), wood_dark, 0.012)
        box("headboard_cap", (0, 1.00, top_z), (1.04, 0.12, 0.08), wood_dark, 0.02)
        box("footboard", (0, -1.055, 0.34), (1.00, 0.06, 0.24), wood, 0.018)
        box("footboard_cap", (0, -1.055, 0.47), (1.04, 0.10, 0.06), wood_dark, 0.018)
    elif style == "spindle":
        for x in (-0.47, 0.47):
            box("post", (x, hb_y, 0.56), (0.075, 0.075, 0.92), wood_dark, 0.016)
        box("hb_rail_top", (0, hb_y, 1.00), (1.0, 0.085, 0.085), wood, 0.018)
        box("hb_rail_mid", (0, hb_y, 0.63), (0.90, 0.05, 0.06), wood, 0.012)
        for i in range(7):
            x = -0.36 + i * 0.12
            cyl("spindle", (x, hb_y, 0.81), 0.021, 0.39, wood, 10, bevel=0.004)
        box("footboard", (0, -1.055, 0.33), (1.00, 0.06, 0.23), wood, 0.018)
        box("footboard_cap", (0, -1.055, 0.465), (1.04, 0.10, 0.06), wood_dark, 0.018)
    elif style == "platform":
        box("headboard", (0, 1.00, 0.62), (0.98, 0.07, 0.72), wood, 0.02)
        box("headboard_cap", (0, 1.00, 1.00), (1.04, 0.11, 0.055), wood_dark, 0.018)
        # no footboard; low side lip rails already the frame
    elif style == "metal":
        for x in (-0.47, 0.47):
            cyl("hb_post", (x, hb_y, 0.62), 0.03, 0.84, wood_dark, 12, bevel=0.005, rough=0.4, metallic=0.5)
            sph = sphere("hb_finial", (x, hb_y, 1.055), 0.045, wood_dark, rough=0.4)
        box("hb_rail_top", (0, hb_y, 0.97), (0.92, 0.03, 0.035), wood_dark, 0.008, metallic=0.4)
        box("hb_rail_mid", (0, hb_y, 0.74), (0.92, 0.03, 0.035), wood_dark, 0.008, metallic=0.4)
        box("hb_rail_low", (0, hb_y, 0.51), (0.92, 0.03, 0.035), wood_dark, 0.008, metallic=0.4)
        box("fb_rail_top", (0, -1.02, 0.47), (0.92, 0.03, 0.035), wood_dark, 0.008, metallic=0.4)
        box("fb_rail_low", (0, -1.02, 0.31), (0.92, 0.03, 0.035), wood_dark, 0.008, metallic=0.4)
        for x in (-0.47, 0.47):
            cyl("fb_post", (x, -1.02, 0.38), 0.028, 0.36, wood_dark, 12, bevel=0.005, rough=0.4, metallic=0.5)
    elif style == "slat":
        for x in (-0.47, 0.47):
            box("post", (x, hb_y, 0.56), (0.08, 0.08, 0.92), wood_dark, 0.016)
        for i, z in enumerate((0.56, 0.71, 0.86)):
            box(f"slat{i}", (0, hb_y, z), (0.86, 0.045, 0.105), wood, 0.014)
        box("headboard_cap", (0, hb_y, 0.99), (1.04, 0.11, 0.07), wood_dark, 0.018)
        box("footboard", (0, -1.055, 0.30), (1.00, 0.06, 0.18), wood, 0.018)
        box("footboard_cap", (0, -1.055, 0.41), (1.04, 0.10, 0.06), wood_dark, 0.018)
    elif style == "antique":
        for x in (-0.47, 0.47):
            box("post", (x, hb_y, 0.66), (0.085, 0.085, 1.10), wood_dark, 0.018)
            sphere("post_finial", (x, hb_y, 1.24), 0.062, wood, rough=0.6)
        box("headboard", (0, 1.00, 0.80), (0.86, 0.06, 0.84), wood, 0.02)
        box("headboard_inlay", (0, 0.965, 0.82), (0.62, 0.02, 0.58), wood_dark, 0.012)
        box("headboard_cap", (0, 1.00, 1.19), (1.02, 0.11, 0.075), wood, 0.02)
        box("footboard", (0, -1.055, 0.40), (1.00, 0.06, 0.34), wood_dark, 0.02)
        box("footboard_cap", (0, -1.055, 0.59), (1.04, 0.10, 0.07), wood, 0.02)
        for x in (-0.47, 0.47):
            sphere("fb_finial", (x, -1.055, 0.66), 0.04, wood_dark, rough=0.6)

    acc = v.get("accessories", [])
    if "scripts" in acc:
        # stack of folded theatre scripts on the blanket
        box("script1", (0.24, -0.15, 0.515), (0.24, 0.17, 0.028), "paper", 0.006, rot=(0, 0, math.radians(-12)))
        box("script2", (0.245, -0.16, 0.542), (0.23, 0.165, 0.026), "cream", 0.006, rot=(0, 0, math.radians(-4)))
        box("script3", (0.25, -0.165, 0.568), (0.21, 0.16, 0.024), "red_dark", 0.006, rot=(0, 0, math.radians(6)))
    if "laptop" in acc:
        # closed laptop on the mattress corner
        box("laptop_base", (-0.20, -0.72, 0.512), (0.33, 0.24, 0.018), "slate", 0.006)
        box("laptop_lid", (-0.20, -0.72, 0.526), (0.33, 0.24, 0.012), "slate_dark", 0.006)
        box("laptop_led", (-0.20, -0.845, 0.526), (0.10, 0.008, 0.006), "teal_light", 0.002)
    if "scarf" in acc:
        # mustard scarf draped over the footboard (clear of the wood)
        box("scarf_a", (0.22, -1.045, 0.455), (0.13, 0.10, 0.035), "mustard", 0.012, rot=(0, 0, math.radians(-8)))
        box("scarf_b", (0.255, -1.115, 0.32), (0.095, 0.03, 0.30), "mustard", 0.012, rot=(math.radians(5), 0, 0))
        box("scarf_c", (0.155, -1.11, 0.34), (0.085, 0.03, 0.24), "ochre", 0.012, rot=(math.radians(-4), 0, 0))
        box("scarf_top", (0.22, -0.995, 0.475), (0.12, 0.055, 0.02), "mustard", 0.008, rot=(0, 0, math.radians(-8)))
    if "sketchbook" in acc:
        box("sketchbook", (-0.18, -0.66, 0.515), (0.26, 0.20, 0.028), "ochre", 0.008, rot=(0, 0, math.radians(14)))
        box("sketchbook_pages", (-0.18, -0.66, 0.524), (0.24, 0.18, 0.02), "paper", 0.006, rot=(0, 0, math.radians(14)))
        cyl("paint_cup", (0.28, -0.25, 0.555), 0.05, 0.10, "cream", 16, bevel=0.01)
    if "books" in acc:
        box("textbook1", (0.22, -0.30, 0.516), (0.26, 0.20, 0.035), "pale_blue", 0.008, rot=(0, 0, math.radians(-10)))
        box("textbook2", (0.225, -0.305, 0.548), (0.24, 0.18, 0.03), "white", 0.008, rot=(0, 0, math.radians(4)))
    if "box" in acc:
        box("casebox", (-0.14, -0.55, 0.577), (0.36, 0.26, 0.15), "wood_dark", 0.02)
        box("casebox_lid", (-0.14, -0.55, 0.658), (0.385, 0.285, 0.035), "wood", 0.014)
        box("casebox_latch", (-0.14, -0.69, 0.61), (0.08, 0.02, 0.05), "brass", 0.008, metallic=0.6)


# --------------------------------------------------------------------------- bookshelves
import random

BOOK_COLORS = ["teal", "red", "red_dark", "amber", "cream", "blue", "wood_dark", "teal_dark", "navy",
               "slate", "olive", "ochre", "crimson", "paper", "charcoal", "mustard", "green"]
BINDER_COLORS = ["slate", "charcoal", "navy", "teal_dark", "olive", "red_dark", "blue", "cream"]

BOOKSHELF_VARIANTS = {
    "bookshelf_alex": dict(frame="wood", dark="wood_dark", back="wood_deep", shelf="wood_light", w=1.10, h=1.85, shelves=4, seed=11, mode="books", extras=["plant", "tidy"]),
    "bookshelf_jordan": dict(frame="wood_dark", dark="wood_deep", back="leg", shelf="wood", w=1.15, h=1.78, shelves=4, seed=23, mode="mixed", extras=["scripts", "trophy"], leaning=True),
    "bookshelf_sam": dict(frame="slate", dark="slate_dark", back="slate_dark", shelf="slate_light", w=1.10, h=1.80, shelves=4, seed=37, mode="binders_boxes", extras=["router"]),
    "bookshelf_riley": dict(frame="wood_light", dark="wood", back="cream", shelf="paper", w=1.05, h=1.82, shelves=4, seed=41, mode="textbooks_binders", extras=["jar"]),
    "bookshelf_morgan": dict(frame="wood_dark", dark="wood_deep", back="wood", shelf="wood", w=1.22, h=1.58, shelves=3, seed=53, mode="albums", extras=["frame", "clock"]),
    "bookshelf_casey": dict(frame="wood", dark="wood_dark", back="wood_deep", shelf="wood_light", w=1.12, h=1.72, shelves=4, seed=67, mode="mixed", extras=["brushes", "rolls"]),
    "bookshelf_daniel": dict(frame="wood_deep", dark="leg", back="leg", shelf="wood_dark", w=1.15, h=1.86, shelves=4, seed=71, mode="tomes", extras=["lockbox"]),
    "bookshelf_library": dict(frame="wood_dark", dark="wood_deep", back="wood_deep", shelf="wood", w=1.60, h=2.25, shelves=5, seed=83, mode="dense", extras=["globe"]),
    "bookshelf_university": dict(frame="wood", dark="wood_dark", back="wood_deep", shelf="wood_light", w=1.25, h=1.90, shelves=4, seed=97, mode="office", extras=["plant"]),
}


def _row_books(rng, x0, x1, zf, zc, palette, max_h, depth=0.20, y=0.0, thick=(0.045, 0.085), lean_x=None):
    x = x0
    i = 0
    while x < x1 - 0.04:
        t = rng.uniform(*thick)
        if x + t > x1:
            break
        h = min(max_h, rng.uniform(0.62, 0.98) * (zc - zf))
        col = rng.choice(palette)
        if lean_x is not None and abs(x - lean_x) < 0.06:
            # leaning book resting against neighbours
            box("book_lean", (x + 0.045, y, zf + h / 2 - 0.02), (t, depth, h), col, 0.0, rot=(0, math.radians(-16), 0))
            x += 0.13
            i += 1
            continue
        box("book", (x + t / 2, y, zf + h / 2 + 0.002), (t, depth, h), col, 0.0)
        if i % 4 == 2 and h > 0.2:
            box("book_band", (x + t / 2, y - depth / 2 - 0.002, zf + h * 0.72), (t * 0.86, 0.006, 0.035), "cream", 0.0)
        x += t + rng.uniform(0.004, 0.012)
        i += 1


def _row_binders(rng, x0, x1, zf, zc, palette, depth=0.22, y=-0.01, thick=(0.055, 0.085)):
    x = x0
    while x < x1 - 0.05:
        t = rng.uniform(*thick)
        if x + t > x1:
            break
        h = (zc - zf) * rng.uniform(0.80, 0.90)
        col = rng.choice(palette)
        box("binder", (x + t / 2, y, zf + h / 2 + 0.002), (t, depth, h), col, 0.0)
        box("binder_label", (x + t / 2, y - depth / 2 - 0.002, zf + h * 0.70), (t * 0.62, 0.006, 0.075), "paper", 0.0)
        box("binder_hole", (x + t / 2, y - depth / 2 - 0.003, zf + h * 0.48), (0.022, 0.006, 0.022), "ink", 0.004)
        x += t + rng.uniform(0.006, 0.014)


def _hstack(x, y, zf, w, d, colors, yaw=0.0):
    z = zf
    for i, col in enumerate(colors):
        t = 0.045 + (0.008 if i == 0 else 0)
        box("stack", (x, y, z + t / 2 + 0.002), (w - i * 0.025, d, t), col, 0.009, rot=(0, 0, yaw + math.radians(3 * i - 3)))
        z += t + 0.004
    return z


def build_bookshelf(v):
    rng = random.Random(v["seed"])
    frame, dark, back, shelf = v["frame"], v["dark"], v["back"], v["shelf"]
    w, h, shelves = v["w"], v["h"], v["shelves"]
    d = 0.34
    # carcass
    box("back", (0, d / 2 - 0.02, h / 2), (w, 0.04, h), back, 0.008)
    for x in (-w / 2 + 0.025, w / 2 - 0.025):
        box("side", (x, 0, h / 2), (0.055, d, h), frame, 0.016)
    box("plinth", (0, 0, 0.055), (w - 0.03, d - 0.035, 0.11), dark, 0.018)
    box("top", (0, 0, h + 0.028), (w + 0.075, d + 0.06, 0.056), dark, 0.02)
    box("top_board", (0, 0, h - 0.02), (w - 0.10, d - 0.05, 0.035), shelf, 0.01)
    z0, z1 = 0.11, h - 0.04
    bay = (z1 - z0) / shelves
    for i in range(1, shelves):
        box("shelfb", (0, -0.012, z0 + i * bay), (w - 0.10, d - 0.065, 0.035), shelf, 0.01)

    mode = v["mode"]
    xl, xr = -w / 2 + 0.075, w / 2 - 0.075
    for i in range(shelves):
        zf = z0 + i * bay + (0.02 if i > 0 else 0.0)
        zc = z0 + (i + 1) * bay - (0.02 if i < shelves - 1 else 0.012)
        if i == shelves - 1:
            zc = z1 - 0.025
        # deterministic per-bay content by mode
        if mode == "books" or mode == "dense":
            segment = (xr - xl)
            if mode == "dense":
                _row_books(rng, xl, xr, zf, zc, BOOK_COLORS, 0.36)
            else:
                # neat rows with occasional gaps/objects
                _row_books(rng, xl, xr - 0.28, zf, zc, BOOK_COLORS, 0.36)
                if i == 0:
                    box("magbox", (xr - 0.12, -0.01, zf + 0.11), (0.22, 0.24, 0.22), "teal", 0.015)
                    box("magbox_label", (xr - 0.12, -0.135, zf + 0.14), (0.10, 0.008, 0.05), "paper", 0.004)
                else:
                    _row_books(rng, xr - 0.22, xr, zf, zc, BOOK_COLORS, 0.32)
        elif mode == "mixed":
            if i % 2 == 0:
                _row_books(rng, xl, xl + 0.50, zf, zc, BOOK_COLORS, 0.36)
                _hstack(xr - 0.19, -0.01, zf, 0.32, 0.23, rng.sample(BOOK_COLORS, 3), yaw=math.radians(3))
            else:
                _row_books(rng, xl, xr, zf, zc, BOOK_COLORS, 0.38, lean_x=xl + 0.42 if v.get("leaning") else None)
        elif mode == "binders_boxes":
            if i % 2 == 0:
                box("storage1", (xl + 0.20, -0.005, zf + 0.14), (0.36, 0.28, 0.28), "wood_dark", 0.02)
                box("storage1_lid", (xl + 0.20, -0.005, zf + 0.285), (0.385, 0.30, 0.025), "wood", 0.012)
                box("storage1_label", (xl + 0.20, -0.15, zf + 0.15), (0.14, 0.006, 0.075), "paper", 0.004)
                _row_binders(rng, xl + 0.42, xr, zf, zc, BINDER_COLORS)
            else:
                _row_binders(rng, xl, xr, zf, zc, BINDER_COLORS)
                box("smallbox", (xl + 0.16, -0.01, zf + 0.085), (0.26, 0.22, 0.17), "teal_dark", 0.015)
        elif mode == "textbooks_binders":
            if i == 0:
                _row_binders(rng, xl, xl + 0.48, zf, zc, ["slate", "cream", "teal_dark", "blue"])
                _row_books(rng, xl + 0.52, xr, zf, zc, ["pale_blue", "white", "blue", "slate", "cream"], 0.34, thick=(0.055, 0.09))
            elif i == 1:
                _row_books(rng, xl, xr, zf, zc, ["pale_blue", "white", "blue", "cream", "slate"], 0.36, thick=(0.05, 0.085))
            else:
                _row_binders(rng, xl, xr, zf, zc, ["slate", "cream", "pale_blue", "blue", "teal_dark"])
        elif mode == "albums":
            if i == 0:
                _row_books(rng, xl, xl + 0.42, zf, zc, ["wood_dark", "amber", "ochre", "charcoal", "red_dark"], 0.32, thick=(0.06, 0.095))
                _hstack(xr - 0.20, -0.01, zf, 0.34, 0.22, ["cream", "teal_dark", "amber"], yaw=math.radians(-2))
            else:
                _row_books(rng, xl, xr, zf, zc, ["wood_dark", "amber", "ochre", "charcoal", "red_dark", "cream", "teal_dark"], 0.35, thick=(0.07, 0.10))
        elif mode == "tomes":
            _row_books(rng, xl, xr - 0.16, zf, zc, ["wood_dark", "red_dark", "wood_deep", "olive", "charcoal", "crimson", "amber"], 0.38, thick=(0.055, 0.08))
            if i % 2 == 1:
                box("trinket", (xr - 0.10, -0.01, zf + 0.06), (0.14, 0.16, 0.12), "brass", 0.02, metallic=0.5)
        elif mode == "office":
            if i % 2 == 0:
                _row_binders(rng, xl, xl + 0.55, zf, zc, ["olive", "charcoal", "navy", "red_dark", "cream", "slate"])
                _row_books(rng, xl + 0.60, xr, zf, zc, BOOK_COLORS[:8], 0.34)
            else:
                _row_books(rng, xl, xr, zf, zc, ["wood_dark", "amber", "teal", "red_dark", "cream", "blue", "olive"], 0.36)

    # === accessories on top ===
    top_z = h + 0.056
    ex = v.get("extras", [])
    if "plant" in ex:
        cyl("pot", (-w / 2 + 0.16, 0.0, top_z + 0.075), 0.09, 0.15, "amber", 16, bevel=0.012)
        cyl("pot_rim", (-w / 2 + 0.16, 0.0, top_z + 0.155), 0.10, 0.03, "wood_dark", 16, bevel=0.008)
        cyl("stem", (-w / 2 + 0.16, 0.0, top_z + 0.22), 0.022, 0.12, "green", 8, bevel=0.004)
        sphere("leaf1", (-w / 2 + 0.16, 0.0, top_z + 0.33), 0.13, "leaf", scale=(1.0, 1.0, 0.85))
        sphere("leaf2", (-w / 2 + 0.08, -0.03, top_z + 0.28), 0.085, "green", scale=(1.0, 0.9, 0.8))
        sphere("leaf3", (-w / 2 + 0.24, 0.02, top_z + 0.27), 0.08, "leaf", scale=(1.0, 0.9, 0.75))
    if "tidy" in ex:
        _hstack(w / 2 - 0.22, 0.0, top_z, 0.34, 0.23, ["teal_dark", "amber"])
    if "scripts" in ex:
        _hstack(w / 2 - 0.22, 0.0, top_z, 0.30, 0.22, ["paper", "cream", "red_dark"], yaw=math.radians(-4))
    if "trophy" in ex:
        cyl("trophy_base", (-w / 2 + 0.18, 0.0, top_z + 0.03), 0.075, 0.06, "wood_dark", 16, bevel=0.01)
        cyl("trophy_stem", (-w / 2 + 0.18, 0.0, top_z + 0.11), 0.025, 0.11, "brass", 12, bevel=0.004, metallic=0.7)
        sphere("trophy_cup", (-w / 2 + 0.18, 0.0, top_z + 0.21), 0.075, "brass", scale=(1.0, 1.0, 0.9))
    if "router" in ex:
        box("router", (0.0, 0.0, top_z + 0.03), (0.30, 0.20, 0.05), "slate_dark", 0.01)
        box("router_led", (0.02, -0.102, top_z + 0.035), (0.02, 0.006, 0.012), "green_led", 0.002)
        box("router_led2", (0.06, -0.102, top_z + 0.035), (0.02, 0.006, 0.012), "amber", 0.002)
        for sx in (-0.11, 0.11):
            cyl("antenna", (sx, 0.06, top_z + 0.14), 0.010, 0.20, "slate_dark", 8, bevel=0.002, rot=(math.radians(12), 0, 0))
        _hstack(w / 2 - 0.20, 0.0, top_z, 0.28, 0.2, ["teal_dark", "navy"])
    if "jar" in ex:
        cyl("specimen_jar", (w / 2 - 0.16, 0.0, top_z + 0.085), 0.075, 0.17, "pale_blue", 16, rough=0.25, bevel=0.015)
        cyl("jar_lid", (w / 2 - 0.16, 0.0, top_z + 0.18), 0.08, 0.03, "slate", 16, bevel=0.008)
        _hstack(-w / 2 + 0.20, 0.0, top_z, 0.30, 0.22, ["cream", "pale_blue"])
    if "frame" in ex:
        box("photo_frame", (-w / 2 + 0.20, 0.02, top_z + 0.12), (0.24, 0.03, 0.20), "wood_dark", 0.012, rot=(math.radians(-8), 0, 0))
        box("photo", (-w / 2 + 0.20, 0.003, top_z + 0.12), (0.18, 0.008, 0.145), "cream", 0.004, rot=(math.radians(-8), 0, 0))
    if "clock" in ex:
        cyl("clock_body", (w / 2 - 0.16, 0.0, top_z + 0.10), 0.085, 0.055, "wood_dark", 20, rot=(math.radians(90), 0, 0), bevel=0.01)
        cyl("clock_face", (w / 2 - 0.16, -0.03, top_z + 0.10), 0.07, 0.012, "cream", 20, rot=(math.radians(90), 0, 0), bevel=0.002)
        box("clock_hand", (w / 2 - 0.145, -0.039, top_z + 0.105), (0.012, 0.005, 0.055), "ink", 0.002, rot=(0, math.radians(35), 0))
    if "brushes" in ex:
        for i, cx in enumerate((w / 2 - 0.20, w / 2 - 0.06)):
            cyl("jar", (cx, 0.02, top_z + 0.075), 0.055, 0.15, "cream" if i == 0 else "blue", 14, bevel=0.01)
            for k in range(3):
                col = ["red", "amber", "teal", "ochre", "blue"][(i * 3 + k) % 5]
                cyl("brush", (cx - 0.025 + k * 0.025, 0.02, top_z + 0.19), 0.008, 0.20, col, 8, bevel=0.002, rot=(math.radians(8 - k * 7), math.radians(k * 6 - 5), 0))
    if "rolls" in ex:
        for k, cx in enumerate((-w / 2 + 0.16, -w / 2 + 0.30)):
            cyl("roll", (cx, 0.0, top_z + 0.075), 0.045, 0.50, "paper" if k == 0 else "cream", 12, rot=(0, math.radians(90), math.radians(18 - k * 22)), bevel=0.008)
    if "lockbox" in ex:
        box("lockbox", (w / 2 - 0.20, 0.0, top_z + 0.075), (0.32, 0.22, 0.15), "slate_dark", 0.018)
        box("lockbox_lid", (w / 2 - 0.20, 0.0, top_z + 0.155), (0.34, 0.24, 0.025), "slate", 0.012)
        box("lockbox_latch", (w / 2 - 0.20, -0.115, top_z + 0.09), (0.07, 0.02, 0.06), "brass", 0.008, metallic=0.6)
        _hstack(-w / 2 + 0.25, 0.0, top_z, 0.34, 0.23, ["wood_dark", "red_dark", "olive"])
    if "globe" in ex:
        cyl("globe_base", (-w / 2 + 0.24, 0.0, top_z + 0.02), 0.09, 0.04, "wood_dark", 16, bevel=0.008)
        cyl("globe_stand", (-w / 2 + 0.24, 0.0, top_z + 0.09), 0.018, 0.11, "brass", 10, bevel=0.004, metallic=0.6)
        sphere("globe", (-w / 2 + 0.24, 0.0, top_z + 0.24), 0.125, "teal_light")
        box("globe_band", (-w / 2 + 0.24, -0.122, top_z + 0.24), (0.20, 0.008, 0.028), "ochre", 0.004)


# --------------------------------------------------------------------------- dispatch
FAMILIES = {
    "bed_alex": lambda: build_bed(BED_VARIANTS["bed_alex"]),
    "bed_jordan": lambda: build_bed(BED_VARIANTS["bed_jordan"]),
    "bed_sam": lambda: build_bed(BED_VARIANTS["bed_sam"]),
    "bed_riley": lambda: build_bed(BED_VARIANTS["bed_riley"]),
    "bed_morgan": lambda: build_bed(BED_VARIANTS["bed_morgan"]),
    "bed_casey": lambda: build_bed(BED_VARIANTS["bed_casey"]),
    "bed_daniel": lambda: build_bed(BED_VARIANTS["bed_daniel"]),
    "bookshelf_alex": lambda: build_bookshelf(BOOKSHELF_VARIANTS["bookshelf_alex"]),
    "bookshelf_jordan": lambda: build_bookshelf(BOOKSHELF_VARIANTS["bookshelf_jordan"]),
    "bookshelf_sam": lambda: build_bookshelf(BOOKSHELF_VARIANTS["bookshelf_sam"]),
    "bookshelf_riley": lambda: build_bookshelf(BOOKSHELF_VARIANTS["bookshelf_riley"]),
    "bookshelf_morgan": lambda: build_bookshelf(BOOKSHELF_VARIANTS["bookshelf_morgan"]),
    "bookshelf_casey": lambda: build_bookshelf(BOOKSHELF_VARIANTS["bookshelf_casey"]),
    "bookshelf_daniel": lambda: build_bookshelf(BOOKSHELF_VARIANTS["bookshelf_daniel"]),
    "bookshelf_library": lambda: build_bookshelf(BOOKSHELF_VARIANTS["bookshelf_library"]),
    "bookshelf_university": lambda: build_bookshelf(BOOKSHELF_VARIANTS["bookshelf_university"]),
}


def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    names = args or sorted(FAMILIES.keys())
    for name in names:
        if name not in FAMILIES:
            print("unknown prop:", name, "available:", ", ".join(sorted(FAMILIES)))
            continue
        scene_clear()
        scene, cam = setup_scene()
        FAMILIES[name]()
        out = os.path.join(RAW_DIR, name + ".png")
        bpy.context.view_layer.update()
        render_auto(scene, cam, out, margin=1.16)
    print("PROP_FACTORY_DONE")


if __name__ == "__main__":
    main()
