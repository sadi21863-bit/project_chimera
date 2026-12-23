"""Project Chimera - in-game top-down diorama plates for the outdoor world.

Renders the code-generated 3D low-poly world (same builders as
tools/blender/world_lowpoly_factory.py) from a straight-down orthographic camera
so that plan pixels map 1:1 to plate pixels (at 1x) with zero perspective drift:

    world px (wx, wy)  ->  plate 2x px (2*wx, 2*wy)  ->  plate 1x px (wx, wy)
    campus plate:    world px 0..1400  x 0..900   -> 2x 2800x1800 -> 1400x900
    courtyard plate: world px 1400..2600 x 0..900 -> 2x 2400x1800 -> 1200x900

Camera: orthographic, straight down (-Z), Blender camera rotation (0,0,0) so
image right = +X (east), image up = +Y (north / map top).
    campus    camera centre (70, 45) m,  ortho_scale 140 m
    courtyard camera centre (200, 45) m, ortho_scale 120 m
Metres follow docs/world-map-plan.json: X = wx/10, Y = (900 - wy)/10.

The scene is the full world master subset at exact plan coordinates: all 3
grounds + 8 buildings + SeamGates, plus PLATE-ONLY dressing (never written to
the low-poly master or places):
  * seam rim fill so the campus/courtyard plate boundary at X=140 m has lawn
    and path right up to the pixel edge (no dark seam line across the gate),
  * subtler mowed lawn bands, extra autumn trees, flower drifts and shrubs
    scattered in verified free lawn with fixed seeds (richer top-down diorama).

Rendered with BLENDER_WORKBENCH (STUDIO light `paint.sl` rotated -25 deg,
MATERIAL colour, shadows + cavity) at 2x, then downsampled LANCZOS to 1x with
a gentle brightness/contrast/colour grade via the system Python + Pillow (also
writes the soft amber `glint_halo.png` used behind outdoor SearchGlints).

Outputs:
    godot/assets/2d/outdoor/campus_ground.png    1400x900
    godot/assets/2d/outdoor/courtyard_ground.png 1200x900
    godot/assets/2d/outdoor/glint_halo.png       128x128 RGBA
    docs/world-lowpoly/previews/ingame_campus_2x.png     2800x1800 raw
    docs/world-lowpoly/previews/ingame_courtyard_2x.png  2400x1800 raw

Usage:
    blender -b --factory-startup --python tools/blender/outdoor_diorama.py [-- campus|courtyard] *> log
"""
from __future__ import annotations

import importlib.util
import math
import os
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT_DIR = ROOT / "godot" / "assets" / "2d" / "outdoor"
PREV_DIR = ROOT / "docs" / "world-lowpoly" / "previews"

# load the shared factory module (palette, helpers, plan data, builders)
_spec = importlib.util.spec_from_file_location("world_lowpoly_factory", HERE / "world_lowpoly_factory.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

PLATES = {
    "campus": {
        "raw": "ingame_campus_2x.png", "out": "campus_ground.png",
        "res": (2800, 1800), "final": (1400, 900),
        "cx": 70.0, "cy": 45.0, "ortho": 140.0, "world_rect_px": (0, 0, 1400, 900),
    },
    "courtyard": {
        "raw": "ingame_courtyard_2x.png", "out": "courtyard_ground.png",
        "res": (2400, 1800), "final": (1200, 900),
        "cx": 200.0, "cy": 45.0, "ortho": 120.0, "world_rect_px": (1400, 0, 2600, 900),
    },
}

# in-game label plaques (world px top-left, size) - kept free of trees/dressing.
# These are the generation-time keep-clear reservation boxes; the actual Label rects in
# campus.tscn / courtyard.tscn are inset within them (Label_dorm starts a little further
# left on verified clear lawn: 846,644,132,26).
LABEL_RECTS_PX = {
    "Label_university": (460, 265, 140, 30),
    "Label_server_room": (582, 273, 140, 30),
    "Label_library": (95, 389, 150, 30),
    "Label_police_station": (361, 615, 154, 30),
    "Label_dorm": (885, 641, 154, 30),
    "NameLabel_courtyard": (1501, 499, 130, 30),
}

GRADE = {"campus": (1.04, 1.07, 1.14), "courtyard": (1.04, 1.07, 1.14)}  # brightness, contrast, saturation


# --------------------------------------------------------------------------- scene build
def build_master_scene():
    M.reset_scene()
    for gid, spec in M.GROUND_SPECS.items():
        col = M.new_collection("Place_" + gid)
        M.set_collection(col)
        M.set_origin(spec["x_off"], 0.0)
        M.BUILDERS[gid]()
    for bid in M.BUILDING_IDS:
        b = M.BUILDINGS[bid]
        dx, dy = b["door"]
        col = M.new_collection("Place_" + bid)
        M.set_collection(col)
        M.set_origin(dx / 10.0, M.wy(dy))
        M.BUILDERS[bid]()
    col = M.new_collection("SeamGates")
    M.set_collection(col)
    M.set_origin(0.0, 0.0)
    M.build_seam_gates()
    return col


def add_seam_patches(col):
    """Fill the 0.6 m dark diorama rim at the campus/courtyard seam (world X=140 m) with lawn + path."""
    M.set_collection(col)
    M.set_origin(0.0, 0.0)
    M.boxm("plate_seam_lawn_w", 139.25, 0.12, 140.35, 89.88, 0.0, 0.10, "grass")
    M.boxm("plate_seam_lawn_e", 139.65, 0.12, 140.78, 89.88, 0.0, 0.10, "grass")
    M.ribbon("plate_seam_path_w", [(139.05, 45.0), (140.25, 45.0)], 2.6, 0.0, 0.165, "path")
    M.ribbon("plate_seam_path_e", [(139.75, 45.0), (140.95, 45.0)], 2.6, 0.0, 0.165, "path")


# --------------------------------------------------------------------------- plate-only dressing helpers
def clip_poly_rect(poly, xmin, ymin, xmax, ymax):
    def clip(p, inside, inter):
        out = []
        n = len(p)
        for i in range(n):
            a, b = p[i], p[(i + 1) % n]
            ia, ib = inside(a), inside(b)
            if ia:
                out.append(a)
            if ia != ib:
                out.append(inter(a, b))
        return out

    def ix(xc):
        def f(a, b):
            t = (xc - a[0]) / (b[0] - a[0])
            return (xc, a[1] + t * (b[1] - a[1]))
        return f

    def iy(yc):
        def f(a, b):
            t = (yc - a[1]) / (b[1] - a[1])
            return (a[0] + t * (b[0] - a[0]), yc)
        return f

    poly = clip(poly, lambda p: p[0] >= xmin, ix(xmin))
    poly = clip(poly, lambda p: p[0] <= xmax, ix(xmax))
    poly = clip(poly, lambda p: p[1] >= ymin, iy(ymin))
    poly = clip(poly, lambda p: p[1] <= ymax, iy(ymax))
    return poly


def add_mow_stripes(name, xmin, xmax, ymin, ymax, angle_deg, spacing=6.4, width=3.1, mat="grass_light",
                    every=2, offset=0.0):
    """Subtle diagonal mowed-lawn bands clipped to the lawn rectangle (z 0.10..0.1035)."""
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    nx, ny = -dy, dx
    cx0, cy0 = (xmin + xmax) / 2.0, (ymin + ymax) / 2.0
    span = math.hypot(xmax - xmin, ymax - ymin)
    k = 0
    for i in range(-14, 15):
        if (i + 100) % every != 0:
            continue
        off = i * spacing + offset
        ccx, ccy = cx0 + nx * off, cy0 + ny * off
        poly = [
            (ccx - dx * span / 2 - nx * width / 2, ccy - dy * span / 2 - ny * width / 2),
            (ccx + dx * span / 2 - nx * width / 2, ccy + dy * span / 2 - ny * width / 2),
            (ccx + dx * span / 2 + nx * width / 2, ccy + dy * span / 2 + ny * width / 2),
            (ccx - dx * span / 2 + nx * width / 2, ccy - dy * span / 2 + ny * width / 2),
        ]
        poly = clip_poly_rect(poly, xmin, ymin, xmax, ymax)
        if len(poly) >= 3:
            M.extrude_poly(f"{name}_Mow{k}", poly, "z", 0.10, 0.1035, mat)
            k += 1


def aabb_xy(o):
    xs = [v.co.x for v in o.data.vertices]
    ys = [v.co.y for v in o.data.vertices]
    ox, oy = o.location.x, o.location.y
    return (min(xs) + ox, min(ys) + oy, max(xs) + ox, max(ys) + oy)


def dist_pt_seg(px, py, ax, ay, bx, by):
    abx, aby = bx - ax, by - ay
    L2 = abx * abx + aby * aby
    if L2 <= 1e-9:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / L2))
    return math.hypot(px - (ax + abx * t), py - (ay + aby * t))


def collect_obstacles():
    """World-space XY AABBs of existing ground dressing (trees / beds / benches / lamps / hedges / parterre...)."""
    solids, trees = [], []
    keys_solid = ("Bed", "Bench", "Lamp", "Fountain", "Arch", "Sundial", "Parterre", "Crate", "Barrel", "Bollard",
                  "Planter", "bloom", "Bloom", "Hedge", "Junction")
    keys_tree = ("Tree",)
    for col_name in ("Place_campus_ground", "Place_courtyard_garden"):
        col = bpy.data.collections.get(col_name)
        if col is None:
            continue
        for o in col.objects:
            if o.type != "MESH":
                continue
            if any(k in o.name for k in keys_tree):
                trees.append(aabb_xy(o))
            elif any(k in o.name for k in keys_solid):
                solids.append(aabb_xy(o))
    return solids, trees


def build_obstacle_tables():
    solids, trees = collect_obstacles()
    hard = list(solids)
    # building pads (+ margin 1.0 m)
    for bid in M.BUILDING_IDS:
        b = M.BUILDINGS[bid]
        fx, fy, fw, fh = b["footprint"]
        x0, x1 = fx / 10.0 - 1.0, (fx + fw) / 10.0 + 1.0
        y0, y1 = M.wy(fy + fh) - 1.0, M.wy(fy) + 1.0
        hard.append((x0, y0, x1, y1))
    # in-game label plaques
    for nm, (lx, ly, lw, lh) in LABEL_RECTS_PX.items():
        hard.append((lx / 10.0 - 0.4, M.wy(ly + lh) - 0.4, (lx + lw) / 10.0 + 0.4, M.wy(ly) + 0.4))
    # path segments (world metres)
    segs = []
    for dname, xoff in (("campus", 0.0), ("courtyard", 140.0)):
        for _, pts in M.district_local_paths(dname):
            for i in range(len(pts) - 1):
                segs.append((pts[i][0] + xoff, pts[i][1], pts[i + 1][0] + xoff, pts[i + 1][1]))
    circles = [(70.0, 47.0, 9.4), (34.2, 58.0, 2.5), (59.9, 53.6, 2.1), (174.6, 61.2, 3.3), (180.0, 54.0, 3.7)]
    return hard, trees, segs, circles


def is_free(x, y, clr, boxes, segs, circles, path_clr, path_half=1.35):
    for (x0, y0, x1, y1) in boxes:
        if x0 - clr <= x <= x1 + clr and y0 - clr <= y <= y1 + clr:
            return False
    for (cx, cy, r) in circles:
        if math.hypot(x - cx, y - cy) < r + clr:
            return False
    for (ax, ay, bx, by) in segs:
        if dist_pt_seg(x, y, ax, ay, bx, by) < path_half + path_clr:
            return False
    return True


def scatter(rng, count, bounds, hard, trees, segs, circles, placed, clr=0.8, path_clr=1.2, spacing=3.2,
            tries=9000, avoid_trees=True, tree_clr=0.9):
    out = []
    x0, y0, x1, y1 = bounds
    for _ in range(tries):
        if len(out) >= count:
            break
        x = rng.uniform(x0, x1)
        y = rng.uniform(y0, y1)
        if not is_free(x, y, clr, hard, segs, circles, path_clr):
            continue
        if avoid_trees:
            ok = True
            for (tx0, ty0, tx1, ty1) in trees:
                if tx0 - tree_clr <= x <= tx1 + tree_clr and ty0 - tree_clr <= y <= ty1 + tree_clr:
                    ok = False
                    break
            if not ok:
                continue
        if any(math.hypot(x - px, y - py) < spacing for px, py in placed):
            continue
        out.append((x, y))
        placed.append((x, y))
    return out


def add_flower_drift(rng, prefix, idx, cx, cy):
    cols = ["flower_red", "flower_gold", "flower_cream", "flower_lilac", "flower_teal"]
    n = rng.randint(7, 11)
    spread = rng.uniform(0.85, 1.35)
    base_col = cols[rng.randrange(len(cols))]
    sec_col = cols[rng.randrange(len(cols))]
    for k in range(n):
        a = rng.uniform(0, math.tau)
        r = spread * math.sqrt(rng.random())
        px, py = cx + math.cos(a) * r, cy + math.sin(a) * r * 0.85
        rr = rng.uniform(0.19, 0.32)
        mat = base_col if k % 3 else sec_col
        M.ico(f"{prefix}_Blossom{idx}_{k}", px, py, 0.10 + rr * 0.75, rr, rr, rr * 0.85, mat, 1)
        if k % 4 == 0:
            M.ico(f"{prefix}_Leaf{idx}_{k}", px + rr * 1.1, py - rr * 0.8, 0.10 + rr * 0.5, rr * 1.3, rr * 1.2, rr * 0.7,
                  "leaf_light" if (k // 4) % 2 == 0 else "leaf", 1)


def add_dressing(col):
    rng = random.Random(20261224)
    M.set_collection(col)
    M.set_origin(0.0, 0.0)
    t0 = time.time()
    hard, trees, segs, circles = build_obstacle_tables()
    hard = list(hard)
    trees = list(trees)

    # subtle mowed lawn bands
    add_mow_stripes("plate_campus_mow", 2.4, 137.6, 2.4, 87.6, 24.0, spacing=6.2, width=3.0, mat="grass_light", every=2)
    add_mow_stripes("plate_court_mow", 142.6, 257.4, 2.4, 87.6, -20.0, spacing=6.4, width=3.0, mat="grass_light", every=2)

    round_pairs = [("leaf", "leaf_light"), ("leaf_light", "leaf"), ("leaf_gold", "leaf_amber"),
                   ("leaf_amber", "leaf_gold"), ("leaf_rust", "leaf_amber"), ("leaf_olive", "leaf_gold"),
                   ("leaf", "leaf_gold"), ("leaf_gold", "leaf_light")]
    cone_pairs = [("leaf_dark", "leaf"), ("leaf", "leaf_light"), ("leaf_dark", "leaf_light")]

    def plant_trees(prefix, count, bounds, pl_pairs_round, pl_pairs_cone):
        placed = []
        pts = scatter(rng, count, bounds, hard, trees, segs, circles, placed, clr=0.7, path_clr=2.3, spacing=4.3,
                      avoid_trees=True, tree_clr=1.15)
        for k, (x, y) in enumerate(pts):
            s = rng.uniform(1.2, 1.72)
            if rng.random() < 0.28:
                lf, lf2 = pl_pairs_cone[rng.randrange(len(pl_pairs_cone))]
                M.tree_cone(f"{prefix}_Tree{k}", x, y, s, leaf=lf, leaf2=lf2, z0=0.10)
            else:
                lf, lf2 = pl_pairs_round[rng.randrange(len(pl_pairs_round))]
                M.tree_round(f"{prefix}_Tree{k}", x, y, s, leaf=lf, leaf2=lf2, z0=0.10, seed=4000 + k * 13)
            trees.append((x - 1.9 * s, y - 1.9 * s, x + 1.9 * s, y + 1.9 * s))
        return pts

    def plant_drifts(prefix, count, bounds):
        placed = []
        pts = scatter(rng, count, bounds, hard, trees, segs, circles, placed, clr=0.75, path_clr=0.5, spacing=2.5,
                      avoid_trees=False, tries=7000)
        for k, (x, y) in enumerate(pts):
            add_flower_drift(rng, prefix, k, x, y)
        return pts

    def plant_bushes(prefix, count, bounds):
        placed = []
        pts = scatter(rng, count, bounds, hard, trees, segs, circles, placed, clr=0.6, path_clr=1.0, spacing=2.6,
                      avoid_trees=False, tries=6000)
        leaf_opts = ["hedge", "hedge_light", "leaf", "leaf_light", "leaf_olive", "ivy"]
        for k, (x, y) in enumerate(pts):
            M.bush(f"{prefix}_Bush{k}", x, y, rng.uniform(1.25, 1.85), leaf_opts[rng.randrange(len(leaf_opts))], z0=0.10)
        return pts

    # --- campus dressing (world X 0..140)
    cb = (3.6, 3.6, 136.4, 86.4)
    plant_trees("plate_campus", 26, cb, round_pairs, cone_pairs)
    plant_drifts("plate_campus", 24, cb)
    plant_bushes("plate_campus", 12, cb)

    # --- courtyard dressing (world X 140..260)
    yb = (143.8, 3.6, 256.2, 86.4)
    plant_trees("plate_court", 22, yb, round_pairs, cone_pairs)
    # formal rose beds in free lawn
    bed_pts = scatter(rng, 5, yb, hard, trees, segs, circles, [], clr=2.4, path_clr=1.6, spacing=7.0,
                      avoid_trees=True, tree_clr=2.0, tries=7000)
    bed_cols = [("flower_red", "flower_cream", "flower_red"), ("flower_gold", "flower_cream", "flower_lilac"),
                ("flower_teal", "flower_cream", "flower_gold"), ("flower_lilac", "flower_red", "flower_cream"),
                ("flower_cream", "flower_gold", "flower_red")]
    for k, (x, y) in enumerate(bed_pts):
        M.flower_bed(f"plate_court_RoseBed{k}", x, y, 3.2, 2.2, z0=0.10, cols=bed_cols[k % len(bed_cols)],
                     seed=700 + k, border="hedge")
        hard.append((x - 1.85, y - 1.35, x + 1.85, y + 1.35))
    plant_drifts("plate_court", 30, yb)
    plant_bushes("plate_court", 14, yb)
    print("DRESSING_DONE objects_now=%d in %.1fs" % (len(bpy.data.objects), time.time() - t0))


# --------------------------------------------------------------------------- render
def configure_workbench():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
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
    sh.studiolight_rotate_z = math.radians(-25.0)
    sh.color_type = "MATERIAL"
    sh.show_shadows = True
    sh.shadow_intensity = 0.42
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_specular_highlight = False
    sh.show_object_outline = False
    sh.background_type = "VIEWPORT"
    bg = M.lin_rgb(M.PALETTE["void"])
    sh.background_color = (bg[0], bg[1], bg[2])
    scene.display.light_direction = (0.55, 0.42, 0.72)
    return scene


def render_topdown(which):
    spec = PLATES[which]
    scene = configure_workbench()
    # remove old preview camera if present
    for o in list(scene.objects):
        if o.type == "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)
    cam_d = bpy.data.cameras.new("PlateCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = spec["ortho"]
    cam_d.clip_start = 1.0
    cam_d.clip_end = 500.0
    cam = bpy.data.objects.new("PlateCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = (spec["cx"], spec["cy"], 300.0)
    cam.rotation_euler = (0.0, 0.0, 0.0)
    scene.render.resolution_x, scene.render.resolution_y = spec["res"]
    raw_path = PREV_DIR / spec["raw"]
    PREV_DIR.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(raw_path)
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    print("PLATE_RENDERED %s raw=%s res=%dx%d ortho=%.1f m in %.1fs" % (
        which, raw_path, spec["res"][0], spec["res"][1], spec["ortho"], time.time() - t1))
    return raw_path


POST_CODE = r'''
import math, sys
from pathlib import Path
from PIL import Image, ImageEnhance
raw, out, w, h, halo_out, b, c, s = sys.argv[1:9]
im = Image.open(raw).convert("RGB").resize((int(w), int(h)), Image.LANCZOS)
b, c, s = float(b), float(c), float(s)
if b != 1.0:
    im = ImageEnhance.Brightness(im).enhance(b)
if c != 1.0:
    im = ImageEnhance.Contrast(im).enhance(c)
if s != 1.0:
    im = ImageEnhance.Color(im).enhance(s)
Path(out).parent.mkdir(parents=True, exist_ok=True)
im.save(out, optimize=True)
# soft amber halo behind outdoor SearchGlint sparkles
size = 128
halo = Image.new("RGBA", (size, size), (0, 0, 0, 0))
px = halo.load()
for y in range(size):
    for x in range(size):
        dx = (x + 0.5) / size * 2.0 - 1.0
        dy = (y + 0.5) / size * 2.0 - 1.0
        r = math.hypot(dx, dy)
        a = max(0.0, 1.0 - r) ** 2.1 * 0.50
        core = max(0.0, 1.0 - r * 2.4) ** 2 * 0.38
        alpha = int(max(0.0, min(1.0, a + core)) * 255)
        px[x, y] = (255, int(210 + 24 * core), int(132 + 60 * core), alpha)
Path(halo_out).parent.mkdir(parents=True, exist_ok=True)
halo.save(halo_out, optimize=True)
print("PLATE_POST", out, im.size, "halo", halo_out)
'''


def post_process(which, raw_path):
    spec = PLATES[which]
    py = shutil.which("python") or shutil.which("python3")
    if not py:
        raise RuntimeError("system python with Pillow not found for plate post-processing")
    out_path = OUT_DIR / spec["out"]
    halo_path = OUT_DIR / "glint_halo.png"
    b, c, s = GRADE[which]
    cmd = [py, "-c", POST_CODE, str(raw_path), str(out_path), str(spec["final"][0]), str(spec["final"][1]),
           str(halo_path), str(b), str(c), str(s)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError("plate post failed: %s\n%s" % (res.stdout, res.stderr))
    print(res.stdout.strip())


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    which_list = [a for a in args if a in PLATES] or list(PLATES.keys())
    for a in args:
        if a not in PLATES:
            raise SystemExit("unknown argument: %s (expected campus / courtyard)" % a)
    t0 = time.time()
    col = build_master_scene()
    add_seam_patches(col)
    col_dress = M.new_collection("PlateDressing")
    add_dressing(col_dress)
    print("SCENE_READY objects=%d in %.1fs" % (len(bpy.data.objects), time.time() - t0))
    for which in which_list:
        raw = render_topdown(which)
        post_process(which, raw)
    print("OUTDOOR_DIORAMA_DONE plates=%s total=%.1fs" % (",".join(which_list), time.time() - t0))


if __name__ == "__main__":
    main()
