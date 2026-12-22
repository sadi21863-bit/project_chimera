"""Clean isometric prop sprites rendered from procedural low-poly models.

The dorm GLBs in assets/3d/dorm were exported from
tools/blender/generate_chimera_assets.py as solid boxes with their detail
geometry *inside* the box (shelf boards inside a closed body, locker doors
recessed inside the body, board notes inside the slab), so they render as
blank slabs. This module builds purpose-shaped models directly in Python and
renders them with a z-buffered orthographic isometric renderer using the
Archival Cutaway palette sampled from archival_cutaway_room_day_inked.png.

Usage:
    python tools/render_prop_sprites.py bed          # one model
    python tools/render_prop_sprites.py all         # every model
    python tools/render_prop_sprites.py --sheet     # contact sheet preview
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "godot" / "assets" / "2d" / "dorm_props"
PREVIEW_DIR = Path(r"C:/Users/aditya/AppData/Local/Temp/opencode")

SIZE = 320
SS = 3              # supersampling
FIT = 0.82          # max fraction of canvas used by the model
FLOOR_Y = 0.86      # model bottom sits here (room for the contact shadow)

# --------------------------------------------------------------------------- palette
# sRGB, sampled from the live cutaway plate so props sit in the same light.
def c(r, g, b):
    return np.array([r, g, b], dtype=np.float64) / 255.0

PAL = {
    "wood": c(176, 132, 98),        # table-top brown
    "wood_light": c(201, 163, 122),
    "wood_dark": c(126, 90, 62),
    "wood_deep": c(88, 62, 44),
    "leg": c(52, 44, 38),
    "teal": c(78, 116, 112),
    "teal_light": c(112, 148, 140),
    "teal_dark": c(48, 88, 94),
    "cream": c(222, 212, 188),
    "paper": c(234, 226, 206),
    "sheet": c(216, 208, 190),
    "cork": c(138, 98, 68),
    "red": c(166, 88, 76),
    "red_dark": c(124, 62, 56),
    "blue": c(104, 132, 132),
    "slate": c(102, 114, 120),
    "slate_light": c(140, 152, 156),
    "slate_dark": c(62, 74, 82),
    "amber": c(198, 142, 78),
    "brass": c(196, 164, 96),
    "sage": c(128, 142, 133),
    "white": c(226, 222, 214),
    "screen": c(28, 38, 46),
    "green_led": c(140, 214, 128),
}


# --------------------------------------------------------------------------- geometry
def _tri(a, b, d, rgb):
    return (np.array([a, b, d], dtype=np.float64), rgb)


def box(center, size, color, yaw: float = 0.0, rot_x: float = 0.0):
    """Axis-aligned box (optional yaw around Z / tilt around X) -> list of triangles."""
    cx, cy, cz = center
    sx, sy, sz = size
    hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
    corners = np.array([
        [-hx, -hy, -hz], [hx, -hy, -hz], [hx, hy, -hz], [-hx, hy, -hz],
        [-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz],
    ], dtype=np.float64)
    if rot_x:
        ca, sa = math.cos(rot_x), math.sin(rot_x)
        Rx = np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]])
        corners = corners @ Rx.T
    if yaw:
        ca, sa = math.cos(yaw), math.sin(yaw)
        Rz = np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]])
        corners = corners @ Rz.T
    corners = corners + np.array([cx, cy, cz], dtype=np.float64)
    faces = [
        (0, 1, 2, 3),  # bottom (normal -Z)
        (4, 7, 6, 5),  # top (+Z)
        (0, 4, 5, 1),  # -Y
        (2, 6, 7, 3),  # +Y
        (0, 3, 7, 4),  # -X
        (1, 5, 6, 2),  # +X
    ]
    out = []
    rgb = _col(color)
    for f in faces:
        p = corners[list(f)]
        out.append(_tri(p[0], p[1], p[2], rgb))
        out.append(_tri(p[0], p[2], p[3], rgb))
    return out


def cyl(center, radius, height, color, segments: int = 16, axis: str = "z", top_color=None, rot_x: float = 0.0):
    """Cylinder / disc. `center` is the geometric centre. axis in x,y,z."""
    cx, cy, cz = center
    rgb = _col(color)
    trgb = _col(top_color) if top_color is not None else rgb
    ring_a, ring_b = [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        if axis == "z":
            ring_a.append([radius * ca, radius * sa, -height / 2.0])
            ring_b.append([radius * ca, radius * sa, height / 2.0])
        elif axis == "y":
            ring_a.append([radius * ca, -height / 2.0, radius * sa])
            ring_b.append([radius * ca, height / 2.0, radius * sa])
        else:
            ring_a.append([-height / 2.0, radius * ca, radius * sa])
            ring_b.append([height / 2.0, radius * ca, radius * sa])
    ring_a = np.array(ring_a) + np.array([cx, cy, cz])
    ring_b = np.array(ring_b) + np.array([cx, cy, cz])
    out = []
    for i in range(segments):
        j = (i + 1) % segments
        out.append(_tri(ring_a[i], ring_a[j], ring_b[j], rgb))
        out.append(_tri(ring_a[i], ring_b[j], ring_b[i], rgb))
    # caps (fan)
    ca_pt = np.array([cx, cy, cz])
    for i in range(segments):
        j = (i + 1) % segments
        out.append(_tri(ca_pt, ring_a[i], ring_a[j], rgb))
        out.append(_tri(ca_pt, ring_b[i], ring_b[j], trgb))
    return out


def _col(color):
    if isinstance(color, str):
        return PAL[color].copy()
    if isinstance(color, (tuple, list)):
        return np.array(color, dtype=np.float64)
    return np.array(color, dtype=np.float64)


def merge(*parts):
    out = []
    for p in parts:
        out.extend(p)
    return out


# --------------------------------------------------------------------------- renderer
_RX = np.array([1.0 / math.sqrt(2.0), 1.0 / math.sqrt(2.0), 0.0])
_RY = np.array([1.0 / math.sqrt(6.0), -1.0 / math.sqrt(6.0), -2.0 / math.sqrt(6.0)])
_RZ = np.array([1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0)])
_LIGHTS = [
    (np.array([-0.28, -0.18, 0.86]), 0.46, np.array([1.00, 0.95, 0.86])),
    (np.array([0.46, 0.39, 0.28]), 0.14, np.array([0.72, 0.82, 1.00])),
]
_AMBIENT = 0.44


def _srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _lin_to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)


def render_model(parts, size: int = SIZE) -> Image.Image:
    """Rasterise model triangles into an isometric sprite with z-buffer + AO."""
    tris = np.array([p[0] for p in parts], dtype=np.float64)
    cols = np.array([p[1] for p in parts], dtype=np.float64)  # (N,3) sRGB per face
    if len(tris) == 0:
        return Image.new("RGBA", (size, size), (0, 0, 0, 0))

    sx = tris @ _RX
    sy = tris @ _RY
    depth = tris @ _RZ
    flat_x = sx.reshape(-1)
    flat_y = sy.reshape(-1)
    margin = 0.05 * size
    span_x = max(1e-6, flat_x.max() - flat_x.min())
    span_y = max(1e-6, flat_y.max() - flat_y.min())
    scale = min((size - 2 * margin) / span_x, (size - 2 * margin) * FIT / span_y)
    cx = (flat_x.max() + flat_x.min()) * 0.5
    px = (sx - cx) * scale + size * 0.5
    py = (sy - flat_y.max()) * scale + size * FLOOR_Y
    zmin, zmax = float(tris[:, :, 2].min()), float(tris[:, :, 2].max())
    zspan = max(1e-6, zmax - zmin)

    W = size * SS
    X = px * SS
    Y = py * SS
    Zpix = tris[:, :, 2]  # per-vertex z for AO

    e1 = tris[:, 1] - tris[:, 0]
    e2 = tris[:, 2] - tris[:, 0]
    normals = np.cross(e1, e2)
    base_lin = _srgb_to_lin(cols)
    face_rgb = np.zeros((len(tris), 3))
    for i in range(len(tris)):
        n = normals[i]
        ln = np.linalg.norm(n)
        if ln < 1e-12:
            face_rgb[i] = cols[i]
            continue
        n = n / ln
        if float(n @ _RZ) < 0.0:
            n = -n
        acc = base_lin[i] * _AMBIENT
        for direction, energy, tint in _LIGHTS:
            l = direction / np.linalg.norm(direction)
            acc = acc + base_lin[i] * (max(0.0, float(n @ l)) * energy) * tint
        # gentle warm top boost (reads as soft studio lighting like the plate)
        if n[2] > 0.85:
            acc = acc * 1.04
        face_rgb[i] = _lin_to_srgb(np.clip(acc, 0.0, 1.0))

    color_buf = np.zeros((W, W, 4), dtype=np.float32)
    z_buf = np.full((W, W), -1e9, dtype=np.float32)
    ao_buf = np.ones((W, W), dtype=np.float32)

    for i in range(len(tris)):
        x0, x1, x2 = X[i]
        y0, y1, y2 = Y[i]
        min_x = max(0, int(math.floor(min(x0, x1, x2))))
        max_x = min(W - 1, int(math.ceil(max(x0, x1, x2))))
        min_y = max(0, int(math.floor(min(y0, y1, y2))))
        max_y = min(W - 1, int(math.ceil(max(y0, y1, y2))))
        if min_x > max_x or min_y > max_y:
            continue
        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-9:
            continue
        gx = np.arange(min_x, max_x + 1, dtype=np.float32) + 0.5
        gy = np.arange(min_y, max_y + 1, dtype=np.float32) + 0.5
        PX, PY = np.meshgrid(gx, gy)
        w0 = ((y1 - y2) * (PX - x2) + (x2 - x1) * (PY - y2)) / denom
        w1 = ((y2 - y0) * (PX - x2) + (x0 - x2) * (PY - y2)) / denom
        w2 = 1.0 - w0 - w1
        mask = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not mask.any():
            continue
        z = w0 * depth[i, 0] + w1 * depth[i, 1] + w2 * depth[i, 2]
        zw = w0 * Zpix[i, 0] + w1 * Zpix[i, 1] + w2 * Zpix[i, 2]
        sub_z = z_buf[min_y:max_y + 1, min_x:max_x + 1]
        better = mask & (z > sub_z)
        if not better.any():
            continue
        sub_z[better] = z[better]
        sub_c = color_buf[min_y:max_y + 1, min_x:max_x + 1]
        sub_c[better, 0] = face_rgb[i, 0]
        sub_c[better, 1] = face_rgb[i, 1]
        sub_c[better, 2] = face_rgb[i, 2]
        sub_c[better, 3] = 1.0
        # contact AO: lower geometry slightly darker
        sub_a = ao_buf[min_y:max_y + 1, min_x:max_x + 1]
        ao = 0.76 + 0.24 * np.clip((zw - zmin) / (0.45 * zspan), 0.0, 1.0)
        sub_a[better] = ao[better]

    color_buf[:, :, :3] *= ao_buf[:, :, None]
    a = color_buf[:, :, 3:4]
    premul = np.concatenate([color_buf[:, :, :3] * a, a], axis=2)
    blocks = premul.reshape(size, SS, size, SS, 4).mean(axis=(1, 3))
    sa = blocks[:, :, 3:4]
    out = np.zeros((size, size, 4), dtype=np.float64)
    out[:, :, :3] = np.where(sa > 1e-6, blocks[:, :, :3] / np.maximum(sa, 1e-6), 0.0)
    out[:, :, 3] = sa[:, :, 0]
    model = Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    # soft contact shadow beneath the model's footprint
    shadow_w = int(size * 0.56)
    shadow_h = int(size * 0.14)
    shadow = Image.new("RGBA", (shadow_w, shadow_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse((0, 0, shadow_w - 1, shadow_h - 1), fill=(20, 17, 13, 92))
    shadow = shadow.filter(ImageFilter.GaussianBlur(max(1, size // 30)))
    canvas.alpha_composite(shadow, (int(size * 0.5 - shadow_w / 2), int(size * FLOOR_Y) - shadow_h // 2 + size // 44))
    canvas.alpha_composite(model)
    return canvas


# --------------------------------------------------------------------------- models
def model_bed():
    """Single dorm bed: dark legs, wood frame, cream sheet, teal blanket, pillow,
    warm wood headboard at the back (+Y)."""
    parts = []
    # legs
    for x in (-0.44, 0.44):
        for y in (-0.92, 0.92):
            parts += box((x, y, 0.07), (0.09, 0.09, 0.14), "leg")
    # frame
    parts += box((0, 0, 0.20), (1.00, 2.04, 0.16), "wood_dark")
    # mattress / sheet
    parts += box((0, 0, 0.37), (0.90, 1.94, 0.18), "sheet")
    # blanket over the lower 2/3 with side + foot drapes (clear of the footboard)
    parts += box((0, -0.27, 0.475), (0.94, 1.24, 0.06), "teal")
    parts += box((0.472, -0.27, 0.375), (0.036, 1.24, 0.21), "teal")
    parts += box((-0.472, -0.27, 0.375), (0.036, 1.24, 0.21), "teal")
    parts += box((0, -0.985, 0.375), (0.94, 0.036, 0.21), "teal")
    # amber throw folded across the foot
    parts += box((0, -0.62, 0.512), (0.955, 0.24, 0.022), "amber")
    parts += box((0.49, -0.62, 0.44), (0.024, 0.24, 0.16), "amber")
    parts += box((-0.49, -0.62, 0.44), (0.024, 0.24, 0.16), "amber")
    # folded sheet band at the blanket's top edge
    parts += box((0, 0.315, 0.495), (0.94, 0.12, 0.065), "cream")
    # pillow
    parts += box((0, 0.70, 0.505), (0.62, 0.38, 0.11), "white")
    parts += box((0, 0.705, 0.565), (0.52, 0.28, 0.035), "cream")
    # headboard: posts + panel + cap rail
    for x in (-0.47, 0.47):
        parts += box((x, 0.99, 0.56), (0.08, 0.08, 0.92), "wood_dark")
    parts += box((0, 1.00, 0.70), (0.88, 0.06, 0.74), "wood")
    parts += box((0, 1.00, 0.44), (0.80, 0.075, 0.22), "wood_dark")
    parts += box((0, 1.00, 1.05), (1.04, 0.12, 0.08), "wood_light")
    # footboard low rail (outside the blanket drape, no interpenetration)
    parts += box((0, -1.055, 0.34), (1.00, 0.06, 0.24), "wood")
    parts += box((0, -1.055, 0.47), (1.04, 0.10, 0.06), "wood_light")
    return parts


def model_desk():
    """Writing desk: thick wood top, drawer pedestal with knobs on the left,
    square legs on the right, modesty panel, and a laptop / paper / mug set."""
    parts = []
    # top slab
    parts += box((0, 0, 0.765), (1.60, 0.78, 0.065), "wood")
    # thin darker lip under the top
    parts += box((0, 0, 0.722), (1.52, 0.72, 0.025), "wood_dark")
    # left drawer pedestal
    parts += box((-0.55, 0.02, 0.36), (0.44, 0.68, 0.70), "wood_dark")
    for i, z in enumerate((0.17, 0.36, 0.55)):
        parts += box((-0.55, -0.325, z), (0.38, 0.035, 0.155), "wood_light")
        parts += box((-0.55, -0.35, z), (0.075, 0.025, 0.035), "brass")
    # right legs
    for y in (-0.31, 0.31):
        parts += box((0.66, y, 0.36), (0.075, 0.075, 0.70), "wood_dark")
    # modesty panel at the back
    parts += box((0.08, 0.30, 0.47), (1.20, 0.04, 0.30), "wood_deep")
    # foot rails connecting legs
    parts += box((0.66, 0, 0.10), (0.06, 0.64, 0.05), "wood_dark")
    # === desktop set ===
    # laptop: base + open screen tilted back
    parts += box((0.10, -0.06, 0.803), (0.46, 0.32, 0.018), "slate")
    parts += box((0.10, -0.06, 0.814), (0.36, 0.22, 0.006), "slate_dark")
    parts += box((0.10, 0.125, 0.93), (0.46, 0.022, 0.28), "slate", rot_x=math.radians(-14))
    parts += box((0.10, 0.111, 0.932), (0.39, 0.008, 0.215), "blue", rot_x=math.radians(-14))
    # paper sheet + pen
    parts += box((0.42, -0.20, 0.800), (0.34, 0.26, 0.008), "paper")
    parts += box((0.38, -0.205, 0.8085), (0.19, 0.018, 0.008), "wood_deep")
    # mug (amber body, cream rim, handle)
    parts += cyl((0.56, 0.16, 0.842), 0.052, 0.115, "amber", 14, top_color="cream")
    parts += box((0.615, 0.16, 0.845), (0.035, 0.022, 0.07), "amber")
    # small stack of books at the far right corner? keep uncluttered: one book
    parts += box((0.12, 0.245, 0.812), (0.34, 0.22, 0.035), "teal_dark")
    parts += box((0.11, 0.245, 0.831), (0.30, 0.20, 0.012), "cream")
    return parts


def model_chair():
    """Wooden side chair: square legs + stretchers, wood seat with teal pad,
    uprights and slatted backrest (+Y is the back)."""
    parts = []
    # front legs
    for x in (-0.20, 0.20):
        parts += box((x, -0.20, 0.225), (0.055, 0.055, 0.45), "wood_dark")
    # back legs / uprights (run full height to the top rail)
    for x in (-0.20, 0.20):
        parts += box((x, 0.20, 0.44), (0.055, 0.055, 0.88), "wood_dark")
    # side + front/back stretchers
    for x in (-0.20, 0.20):
        parts += box((x, 0.0, 0.14), (0.035, 0.37, 0.035), "wood")
    parts += box((0, -0.20, 0.17), (0.38, 0.035, 0.035), "wood")
    # seat frame + seat top
    parts += box((0, 0, 0.455), (0.48, 0.48, 0.055), "wood")
    parts += box((0, 0, 0.497), (0.415, 0.415, 0.032), "teal")
    # backrest top rail + two slats
    parts += box((0, 0.20, 0.875), (0.50, 0.065, 0.095), "wood_light")
    parts += box((0, 0.20, 0.715), (0.42, 0.04, 0.085), "wood")
    parts += box((0, 0.20, 0.595), (0.42, 0.04, 0.055), "wood")
    return parts


def model_bookshelf():
    """Open bookcase: wood carcass with back panel, 3 shelves (4 bays), rows of
    coloured books, a box file, and a small plant + book stack on top."""
    parts = []
    W, D, H = 1.20, 0.34, 1.80
    # back panel + sides + plinth + top
    parts += box((0, D / 2 - 0.02, H / 2), (W, 0.035, H), "wood_deep")
    for x in (-W / 2 + 0.022, W / 2 - 0.022):
        parts += box((x, 0, H / 2), (0.05, D, H), "wood")
    parts += box((0, 0, 0.065), (W - 0.05, D - 0.04, 0.13), "wood_dark")
    parts += box((0, 0, H + 0.03), (W + 0.08, D + 0.07, 0.06), "wood_light")
    # shelves
    shelf_z = (0.50, 0.90, 1.30)
    for z in shelf_z:
        parts += box((0, -0.012, z), (W - 0.09, D - 0.07, 0.035), "wood_light")
    bays = [(0.145, 0.4825), (0.5175, 0.8825), (0.9175, 1.2825), (1.3175, 1.77)]

    def row_books(x0, x1, z_floor, z_ceil, colors, gaps=()):
        x = x0
        idx = 0
        while x < x1 - 0.05:
            t = 0.05 + (idx % 3) * 0.012
            if idx in gaps or x + t > x1:
                x += 0.04
                idx += 1
                continue
            h = min(z_ceil - z_floor - 0.012, 0.24 + ((idx * 37) % 10) * 0.011)
            col = colors[idx % len(colors)]
            parts_local = box((x + t / 2, 0.0, z_floor + h / 2 + 0.002), (t, 0.20, h), col)
            parts.extend(parts_local)
            x += t + 0.008
            idx += 1

    book_palette = ["teal", "red_dark", "amber", "cream", "blue", "wood_dark", "teal_dark", "red"]

    # bay 0 (bottom): books left + box file right
    row_books(-0.52, 0.08, bays[0][0], bays[0][1], book_palette)
    parts += box((0.34, -0.01, bays[0][0] + 0.155), (0.30, 0.24, 0.31), "cream")
    parts += box((0.34, -0.135, bays[0][0] + 0.20), (0.16, 0.012, 0.075), "wood_deep")
    parts += box((0.34, -0.14, bays[0][0] + 0.065), (0.30, 0.02, 0.23), "wood_light")

    # bay 1: full row with a small gap + leaning look
    row_books(-0.52, 0.50, bays[1][0], bays[1][1], book_palette[3:] + book_palette[:3], gaps=(6,))

    # bay 2: books left, horizontal stack right
    row_books(-0.52, 0.06, bays[2][0], bays[2][1], ["blue", "amber", "teal", "red", "cream", "wood_dark"], gaps=(4,))
    parts += box((0.30, -0.01, bays[2][0] + 0.055), (0.34, 0.24, 0.07), "teal_dark")
    parts += box((0.29, -0.01, bays[2][0] + 0.125), (0.30, 0.21, 0.06), "red")
    parts += box((0.31, -0.01, bays[2][0] + 0.185), (0.25, 0.19, 0.05), "cream")

    # bay 3 (top): books left + small jar
    row_books(-0.52, 0.10, bays[3][0], bays[3][1], ["wood_dark", "amber", "teal", "red_dark", "cream", "blue", "teal"], gaps=(3, 5))
    parts += cyl((0.34, 0.0, bays[3][0] + 0.10), 0.085, 0.20, "teal_light", 14, top_color="slate_dark")

    # === on top of the bookcase ===
    top_z = H + 0.06
    # two stacked books
    parts += box((-0.30, -0.01, top_z + 0.025), (0.40, 0.24, 0.05), "teal_dark")
    parts += box((-0.28, -0.01, top_z + 0.068), (0.34, 0.21, 0.038), "amber")
    # small potted plant
    parts += cyl((0.30, 0.0, top_z + 0.075), 0.095, 0.15, "amber", 14, top_color="wood_deep")
    parts += cyl((0.30, 0.0, top_z + 0.18), 0.03, 0.09, "wood_dark", 8)
    leaf = (0.36, 0.50, 0.32)
    parts += cyl((0.30, 0.0, top_z + 0.29), 0.15, 0.19, leaf, 10)
    parts += cyl((0.24, -0.02, top_z + 0.235), 0.10, 0.13, (0.30, 0.43, 0.27), 10)
    return parts


MODELS = {
    "bed": model_bed,
    "desk": model_desk,
    "chair": model_chair,
    "bookshelf": model_bookshelf,
}


# --------------------------------------------------------------------------- CLI
def _contact_sheet(names):
    cols = 5
    rows = (len(names) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * SIZE, rows * SIZE), (58, 56, 52, 255))
    for i, n in enumerate(names):
        p = OUT_DIR / f"{n}.png"
        if p.exists():
            sheet.alpha_composite(Image.open(p).convert("RGBA"), ((i % cols) * SIZE, (i // cols) * SIZE))
    sheet.save(PREVIEW_DIR / "props_sheet.png")
    print("sheet ->", PREVIEW_DIR / "props_sheet.png")


def _preview(names):
    """Side-by-side preview on plate-like sage and dark backgrounds."""
    sheet = Image.new("RGBA", (len(names) * 2 * SIZE, SIZE), (0, 0, 0, 255))
    for i, n in enumerate(names):
        im = Image.open(OUT_DIR / f"{n}.png").convert("RGBA")
        for j, col in enumerate(((128, 142, 133, 255), (44, 42, 38, 255))):
            cell = Image.new("RGBA", (SIZE, SIZE), col)
            cell.alpha_composite(im)
            sheet.paste(cell, ((i * 2 + j) * SIZE, 0))
    out = PREVIEW_DIR / ("prop_preview_" + "_".join(names) + ".png")
    sheet.save(out)
    print("preview ->", out)


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    sheet = "--sheet" in argv
    names = list(MODELS.keys()) if (not args or args == ["all"]) else args
    for n in names:
        if n not in MODELS:
            print("unknown model:", n, "  (available:", ", ".join(MODELS.keys()) + ")")
            return 2
        img = render_model(MODELS[n]())
        path = OUT_DIR / f"{n}.png"
        img.save(path)
        print("rendered", n, "->", path.relative_to(ROOT))
    if "--preview" in argv:
        _preview(names)
    if sheet:
        _contact_sheet(names)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
