"""Generate the J19+ "Campus & Town" world inset plate for the travel-map dashboard.

Reads docs/world-map-plan.json (the single source of truth for districts,
building plots, doors, paths, gates, spawns and exterior search points) and
renders godot/assets/2d/ui/world_plan_inset.png (1400x800) in the same
parchment-on-charcoal survey style as the J19 floor plan and the world plan
sheet.

Palette: charcoal #1a1816, cream #ded4bc, brass #c4a460, crimson #8f3b3f,
teal #4e7470.

Geometry contract shared with godot/scenes/ui/travel_map_v2.gd
(WORLD_PLATE_ORIGIN / WORLD_PLATE_SCALE / WORLD_SIZE):
    WORLD_W, WORLD_H = 3800, 900                  (world pixels, origin top-left)
    INSET_OX, INSET_OY = 40, 172                  (map band origin on the 1400x800 plate)
    INSET_SCALE = (1400 - 2*40) / 3800 = 1320/3800  (~0.3473684211 px per world px)
    x_px = INSET_OX + world_x * INSET_SCALE
    y_px = INSET_OY + world_y * INSET_SCALE
The map band therefore spans x 40..1360, y 172..484.63; the header sits above
it, the ruler labels + gate pills just below it, and the legend card + footer
below y=540 (clear of every clickable plot on the inset).  Layout is drawn at
2x supersampling (2800x1600) and downsampled with LANCZOS.

Usage:
    python tools/make_world_inset.py
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PLAN_PATH = ROOT / "docs" / "world-map-plan.json"
OUT_PATH = ROOT / "godot" / "assets" / "2d" / "ui" / "world_plan_inset.png"

W, H = 1400, 800
SS = 2  # supersampling factor -> 2800x1600 working canvas

# --- shared geometry contract (mirror in travel_map_v2.gd) -------------------
WORLD_W, WORLD_H = 3800.0, 900.0
INSET_OX, INSET_OY = 40.0, 172.0
INSET_W = W - 2.0 * INSET_OX            # 1320.0
INSET_SCALE = INSET_W / WORLD_W         # 1320 / 3800 = 0.3473684210526316
INSET_H = WORLD_H * INSET_SCALE         # 312.63157894736844
INSET_X1 = INSET_OX + INSET_W           # 1360.0
INSET_Y1 = INSET_OY + INSET_H           # 484.63157894736844


def WX(world_x: float) -> float:
    return INSET_OX + world_x * INSET_SCALE


def WY(world_y: float) -> float:
    return INSET_OY + world_y * INSET_SCALE


# --- palette (floor-plan / survey sheet family) ------------------------------
BG = (26, 24, 22)             # #1a1816
CREAM = (222, 212, 188)       # #ded4bc
CREAM_HI = (244, 237, 218)
CREAM_SOFT = (205, 194, 170)
MUTED = (152, 141, 122)
DIM = (108, 99, 85)
BRASS = (196, 164, 96)        # #c4a460
BRASS_HI = (228, 200, 134)
BRASS_DARK = (126, 102, 58)
CRIMSON = (143, 59, 63)       # #8f3b3f
CRIMSON_HI = (188, 92, 92)
ROSE = (178, 86, 88)
TEAL = (78, 116, 112)         # #4e7470
TEAL_DEEP = (52, 82, 79)
TEAL_HI = (120, 152, 144)
INK = (40, 33, 27)
INK_SOFT = (98, 83, 65)
CARD = (30, 27, 23)
PANEL_LINE = (68, 59, 48)

DISTRICT_FILL = {
    "campus": (38, 34, 28),
    "courtyard": (31, 41, 33),
    "town": (40, 32, 29),
}
STATUS_STYLE = {
    "built": {
        "fill": (219, 207, 180, 255),
        "roof": (186, 169, 135, 255),
        "roof_line": (112, 96, 70, 220),
        "outline": (40, 33, 27, 255),
        "name": INK,
        "sign": (92, 78, 58),
        "dash": False,
    },
    "reserved": {
        "fill": (46, 40, 34, 238),
        "roof": (56, 48, 39, 238),
        "roof_line": (132, 110, 66, 200),
        "outline": (196, 164, 96, 255),
        "name": CREAM_HI,
        "sign": BRASS_HI,
        "dash": True,
    },
    "planned": {
        "fill": (42, 34, 31, 232),
        "roof": (52, 42, 38, 232),
        "roof_line": (128, 92, 90, 190),
        "outline": (178, 86, 88, 240),
        "name": (228, 217, 196),
        "sign": (196, 156, 148),
        "dash": True,
    },
}

# --- fonts -------------------------------------------------------------------
FONT_CANDIDATES = {
    "serif_b": ["C:/Windows/Fonts/georgiab.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"],
    "serif": ["C:/Windows/Fonts/georgia.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"],
    "serif_i": ["C:/Windows/Fonts/georgiai.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"],
    "sans_b": ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/trebucbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "sans": ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/trebuc.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    "cond_b": ["C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
}
_font_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font(kind: str, size: float):
    px = max(6, int(round(size * SS)))
    key = (kind, px)
    if key in _font_cache:
        return _font_cache[key]
    for path in FONT_CANDIDATES[kind]:
        if os.path.exists(path):
            try:
                f = ImageFont.truetype(path, px)
                _font_cache[key] = f
                return f
            except OSError:
                continue
    f = ImageFont.load_default()
    _font_cache[key] = f
    return f


def text_w(s: str, f, tracking: float = 0.0) -> float:
    if not s:
        return 0.0
    if tracking == 0.0:
        return f.getlength(s) / SS
    return sum(f.getlength(ch) for ch in s) / SS + tracking * (len(s) - 1)


def fit_font(kind: str, max_size: float, s: str, max_w: float, min_size: float = 7.0, tracking: float = 0.0):
    cur = float(max_size)
    while cur > min_size:
        f = font(kind, cur)
        if text_w(s, f, tracking) <= max_w:
            return f
        cur -= 0.25
    return font(kind, min_size)


def mix(a, b, t: float):
    return tuple(int(round(a[i] * (1.0 - t) + b[i] * t)) for i in range(3))


def rgba(c, a: int = 255):
    return (c[0], c[1], c[2], a)


# --- drawing wrapper (logical plate coordinates, SS-supersampled) ------------
class Canvas:
    def __init__(self, img: Image.Image):
        self.img = img
        self.d = ImageDraw.Draw(img, "RGBA")

    @staticmethod
    def _w(width: float) -> int:
        return max(1, int(round(width * SS)))

    @staticmethod
    def _p(v: float) -> float:
        return v * SS

    def rect(self, x0, y0, x1, y1, fill=None, outline=None, width=1.0):
        self.d.rectangle([self._p(x0), self._p(y0), self._p(x1), self._p(y1)], fill=fill, outline=outline, width=self._w(width))

    def rrect(self, x0, y0, x1, y1, fill=None, outline=None, width=1.0, radius=3.0):
        self.d.rounded_rectangle(
            [self._p(x0), self._p(y0), self._p(x1), self._p(y1)],
            radius=max(0.0, self._p(radius)), fill=fill, outline=outline, width=self._w(width),
        )

    def line(self, x0, y0, x1, y1, fill, width=1.0):
        self.d.line([(self._p(x0), self._p(y0)), (self._p(x1), self._p(y1))], fill=fill, width=self._w(width))

    def polyline(self, pts, fill, width=1.0):
        if len(pts) < 2:
            return
        w = self._w(width)
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            self.d.line([(self._p(x0), self._p(y0)), (self._p(x1), self._p(y1))], fill=fill, width=w)
        for px, py in pts[1:-1]:
            r = w * 0.5
            self.d.ellipse([self._p(px) - r, self._p(py) - r, self._p(px) + r, self._p(py) + r], fill=fill)

    def dashed(self, x0, y0, x1, y1, fill, width=1.0, dash=5.0, gap=3.5):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length <= 0.001:
            return
        ux, uy = dx / length, dy / length
        pos = 0.0
        while pos < length:
            end = min(length, pos + dash)
            self.line(x0 + ux * pos, y0 + uy * pos, x0 + ux * end, y0 + uy * end, fill, width)
            pos += dash + gap

    def dashed_polyline(self, pts, fill, width=1.0, dash=4.0, gap=3.0):
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            self.dashed(x0, y0, x1, y1, fill, width, dash, gap)

    def dashed_rect(self, x0, y0, x1, y1, fill, width=1.0, dash=5.0, gap=3.5):
        self.dashed(x0, y0, x1, y0, fill, width, dash, gap)
        self.dashed(x1, y0, x1, y1, fill, width, dash, gap)
        self.dashed(x1, y1, x0, y1, fill, width, dash, gap)
        self.dashed(x0, y1, x0, y0, fill, width, dash, gap)

    def circle(self, cx, cy, r, fill=None, outline=None, width=1.0):
        self.d.ellipse(
            [self._p(cx - r), self._p(cy - r), self._p(cx + r), self._p(cy + r)],
            fill=fill, outline=outline, width=self._w(width),
        )

    def ellipse(self, cx, cy, rx, ry, fill=None, outline=None, width=1.0):
        self.d.ellipse(
            [self._p(cx - rx), self._p(cy - ry), self._p(cx + rx), self._p(cy + ry)],
            fill=fill, outline=outline, width=self._w(width),
        )

    def poly(self, pts, fill=None, outline=None, width=1.0):
        self.d.polygon([(self._p(x), self._p(y)) for x, y in pts], fill=fill)
        if outline is not None:
            self.polyline(list(pts) + [pts[0]], outline, width)

    def text(self, x, y, s, f, fill, anchor="la", shadow=None, shadow_off=(1.0, 1.0)):
        if shadow is not None:
            self.d.text((self._p(x + shadow_off[0]), self._p(y + shadow_off[1])), s, font=f, fill=shadow, anchor=anchor)
        self.d.text((self._p(x), self._p(y)), s, font=f, fill=fill, anchor=anchor)

    def tracked(self, x, y, s, f, fill, tracking=1.5, align="left", shadow=None, shadow_off=(1.0, 1.0)):
        total = text_w(s, f, tracking)
        cx = x - total if align == "right" else (x - total * 0.5 if align == "center" else x)
        for ch in s:
            if shadow is not None:
                self.d.text((self._p(cx + shadow_off[0]), self._p(y + shadow_off[1])), ch, font=f, fill=shadow, anchor="la")
            self.d.text((self._p(cx), self._p(y)), ch, font=f, fill=fill, anchor="la")
            cx += f.getlength(ch) / SS + tracking
        return total

    def pill(self, x, y, label, f, fg, bg, pad_x=8.0, h=17.0, anchor="l", outline=None, tracking=0.7):
        w = text_w(label, f, tracking) + pad_x * 2.0
        if anchor == "m":
            x0 = x - w * 0.5
        elif anchor == "r":
            x0 = x - w
        else:
            x0 = x
        self.rrect(x0, y, x0 + w, y + h, fill=rgba(bg), outline=outline, width=1.0, radius=h * 0.5)
        # vertical centering using font metrics
        fh = f.getbbox("Ag")
        fh_h = (fh[3] - fh[1]) / SS
        ty = y + (h - fh_h) * 0.5 - fh[1] / SS
        self.tracked(x0 + w * 0.5, ty, label, f, fg, tracking=tracking, align="center")
        return w

    def hatch_rect(self, x0, y0, x1, y1, spacing, fill, width=1.0, slope=1):
        w = x1 - x0
        h = y1 - y0
        if w <= 0 or h <= 0:
            return
        if slope > 0:
            k = -h
            while k <= w:
                ya = y0 + max(0.0, -k)
                yb = y0 + min(h, w - k)
                if yb > ya:
                    self.line(x0 + k + (ya - y0), ya, x0 + k + (yb - y0), yb, fill, width)
                k += spacing
        else:
            k = 0.0
            while k <= w + h:
                ya = y0 + max(0.0, k - w)
                yb = y0 + min(h, k)
                if yb > ya:
                    self.line(x0 + k - (ya - y0), ya, x0 + k - (yb - y0), yb, fill, width)
                k += spacing


# ---------------------------------------------------------------------------
# Background (warm vignette + grain) and frame
# ---------------------------------------------------------------------------
def build_background() -> Image.Image:
    yy, xx = np.mgrid[0:H * SS, 0:W * SS].astype(np.float32)
    xx /= SS
    yy /= SS
    nx = (xx - W * 0.5) / (W * 0.5)
    ny = (yy - H * 0.47) / (H * 0.5)
    dist = np.sqrt(nx * nx + ny * ny)
    glow = np.clip(1.0 - dist * 0.92, 0.0, 1.0) ** 2.0
    base = np.zeros((H * SS, W * SS, 3), dtype=np.float32)
    base[..., 0] = BG[0] + glow * 13.0
    base[..., 1] = BG[1] + glow * 10.5
    base[..., 2] = BG[2] + glow * 7.0
    vig = np.clip(dist - 0.55, 0.0, 1.0)
    base *= (1.0 - vig[..., None] * 0.45)
    rng = np.random.default_rng(1904)
    grain = rng.normal(0.0, 2.0, size=(H * SS, W * SS, 1)).astype(np.float32)
    base = np.clip(base + grain, 0, 255).astype(np.uint8)
    alpha = np.full((H * SS, W * SS, 1), 255, dtype=np.uint8)
    return Image.fromarray(np.concatenate([base, alpha], axis=2), "RGBA")


def draw_frame(c: Canvas) -> None:
    outer = mix(BG, BRASS, 0.62)
    inner = mix(BG, BRASS, 0.28)
    c.rect(14, 14, W - 14, H - 14, outline=rgba(outer), width=1.6)
    c.rect(22, 22, W - 22, H - 22, outline=rgba(inner), width=1.0)
    arm = 34.0
    for cx, cy, sx, sy in ((22, 22, 1, 1), (W - 22, 22, -1, 1), (22, H - 22, 1, -1), (W - 22, H - 22, -1, -1)):
        c.line(cx, cy, cx + sx * arm, cy, BRASS, 2.4)
        c.line(cx, cy, cx, cy + sy * arm, BRASS, 2.4)
        c.poly([(cx + sx * 8, cy + sy * 8), (cx + sx * 12, cy + sy * 4), (cx + sx * 16, cy + sy * 8), (cx + sx * 12, cy + sy * 12)], fill=BRASS_HI)
    for mx in (W * 0.5,):
        c.line(mx - 16, 14, mx + 16, 14, BRASS, 2.0)
        c.line(mx - 16, H - 14, mx + 16, H - 14, BRASS, 2.0)
    for my in (H * 0.5,):
        c.line(14, my - 16, 14, my + 16, BRASS, 2.0)
        c.line(W - 14, my - 16, W - 14, my + 16, BRASS, 2.0)


def draw_compass(c: Canvas, cx: float, cy: float, r: float) -> None:
    c.circle(cx, cy, r + 2.5, fill=rgba(mix(BG, BRASS, 0.05)), outline=rgba(BRASS, 190), width=1.2)
    c.circle(cx, cy, r - 5.0, outline=rgba(mix(BG, BRASS, 0.40), 210), width=1.0)
    for ang in range(45, 360, 90):
        a = np.deg2rad(ang)
        tip = (cx + np.cos(a) * (r - 7), cy + np.sin(a) * (r - 7))
        l = (cx + np.cos(a - 0.55) * 5.5, cy + np.sin(a - 0.55) * 5.5)
        rr = (cx + np.cos(a + 0.55) * 5.5, cy + np.sin(a + 0.55) * 5.5)
        c.poly([tip, l, rr], fill=rgba(mix(BRASS, BG, 0.30)))
    for ang, col, length in ((0, BRASS, r - 8), (90, BRASS, r - 8), (180, BRASS, r - 8), (270, CRIMSON_HI, r - 3)):
        a = np.deg2rad(ang)
        tip = (cx + np.cos(a) * length, cy + np.sin(a) * length)
        l = (cx + np.cos(a + 1.5708) * 4.6, cy + np.sin(a + 1.5708) * 4.6)
        rr = (cx + np.cos(a - 1.5708) * 4.6, cy + np.sin(a - 1.5708) * 4.6)
        c.poly([tip, l, rr], fill=col)
    c.circle(cx, cy, 4.2, fill=BRASS_HI, outline=INK, width=1.0)
    c.circle(cx, cy, 1.6, fill=BG)
    c.text(cx, cy - r - 19, "N", font("serif_b", 14), BRASS_HI, anchor="ma")


def draw_header(c: Canvas) -> None:
    f_over = font("sans_b", 10.5)
    c.tracked(48, 30, "NLT FIELD ARCHIVE  ·  CRESTWOOD SURVEY  ·  PLATE 02", f_over, BRASS, tracking=2.3)
    c.text(46, 42, "Campus & Town", font("serif_b", 42), CREAM, shadow=rgba((0, 0, 0), 150))
    f_sub = font("sans_b", 10.5)
    c.tracked(50, 93, "WORLD INSET  ·  CRESTWOOD CAMPUS  ·  WALLED COURTYARD  ·  OLD TOWN  ·  3800 × 900 WORLD PX",
              f_sub, mix(CREAM, BRASS, 0.55), tracking=1.9)
    ul_w = 392.0
    c.line(48, 112, 48 + ul_w, 112, rgba(mix(BG, BRASS, 0.55), 200), 1.2)
    c.poly([(48 + ul_w + 6, 112), (48 + ul_w + 12, 108.5), (48 + ul_w + 18, 112), (48 + ul_w + 12, 115.5)], fill=BRASS)

    f_meta = font("sans_b", 11.5)
    f_meta2 = font("sans_b", 9.8)
    c.tracked(1258, 46, "SHEET 02  ·  WORLD INSET", f_meta, CREAM, tracking=2.0, align="right")
    c.tracked(1258, 65, "THREE DISTRICTS  ·  ONE CONTINUOUS CANVAS", f_meta2, mix(CREAM, BG, 0.42), tracking=1.6, align="right")
    c.line(1258 - 240, 82, 1258, 82, rgba(mix(BG, BRASS, 0.5), 190), 1.0)
    draw_compass(c, 1314, 62, 23)


def draw_bg_grid(c: Canvas) -> None:
    x_lo, x_hi, y_lo, y_hi = 24.0, W - 24.0, 24.0, H - 24.0
    minor = mix(BG, BRASS, 0.045)
    major = mix(BG, BRASS, 0.09)
    for gx in range(28, int(W) - 20, 34):
        c.line(gx, y_lo, gx, y_hi, rgba(major if (gx - 28) % 170 == 0 else minor), 1.0)
    for gy in range(28, int(H) - 20, 34):
        c.line(x_lo, gy, x_hi, gy, rgba(major if (gy - 28) % 170 == 0 else minor), 1.0)
    cross = mix(BG, BRASS, 0.38)
    for gx in (54.0, W - 54.0):
        for gy in (58.0, H - 58.0):
            c.line(gx - 5, gy, gx + 5, gy, cross, 1.2)
            c.line(gx, gy - 5, gx, gy + 5, cross, 1.2)


# ---------------------------------------------------------------------------
# Map layer (clipped to the map band)
# ---------------------------------------------------------------------------
def tree(c: Canvas, wx: float, wy: float, planned: bool = False, r: float = 2.9) -> None:
    cx, cy = WX(wx), WY(wy)
    c.circle(cx + 0.7, cy + 0.9, r, fill=(0, 0, 0, 80))
    if planned:
        c.circle(cx, cy, r, fill=(50, 74, 52, 210), outline=(92, 114, 80, 160), width=0.8)
        c.circle(cx - 0.8, cy - 0.9, r * 0.42, fill=(98, 128, 86, 170))
    else:
        c.circle(cx, cy, r, fill=(55, 82, 55, 238), outline=(32, 50, 33, 255), width=0.8)
        c.circle(cx - 0.8, cy - 0.9, r * 0.42, fill=(96, 128, 82, 205))


def draw_district_bases(c: Canvas, plan: dict) -> None:
    districts = plan["world"]["districts"]
    for did, d in districts.items():
        x0, y0, x1, y1 = d["rect"]
        c.rect(WX(x0), WY(y0), WX(x1), WY(y1), fill=rgba(DISTRICT_FILL[did]))
    # town planned hatch (rose, subtle)
    tx0, ty0, tx1, ty1 = districts["town"]["rect"]
    c.hatch_rect(WX(tx0), WY(ty0), WX(tx1), WY(ty1), 9.0, (196, 120, 118, 14), 1.0, slope=1)
    # courtyard softer inner panel glow
    cx0, cy0, cx1, cy1 = districts["courtyard"]["rect"]
    c.rect(WX(cx0) + 0.5, WY(cy0) + 0.5, WX(cx1) - 0.5, WY(cy1) - 0.5, fill=(60, 92, 68, 20))

    # world grid every 100 world px (major every 500)
    for gx in range(100, 3800, 100):
        major = gx % 500 == 0
        c.line(WX(gx), INSET_OY, WX(gx), INSET_Y1, (255, 255, 255, 15 if major else 7), 1.0)
    for gy in range(100, 900, 100):
        major = gy % 500 == 0
        c.line(INSET_OX, WY(gy), INSET_X1, WY(gy), (255, 255, 255, 15 if major else 7), 1.0)

    # district watermarks (sitting just above the map band's bottom edge)
    for did, d in districts.items():
        x0, y0, x1, y1 = d["rect"]
        label = d["name"].upper()
        px0, px1 = WX(x0), WX(x1)
        f = fit_font("serif_b", 22, label, (px1 - px0) - 34, min_size=10, tracking=2.0)
        c.tracked((px0 + px1) * 0.5, INSET_Y1 - 8.0 - bbox_h(f), label, f, (255, 255, 255, 32), tracking=2.0, align="center")


def draw_campus_ground(c: Canvas) -> None:
    blobs = [
        (120, 470, 150, 110), (600, 330, 110, 80), (760, 720, 160, 90),
        (1170, 260, 150, 110), (1180, 700, 130, 90), (250, 620, 120, 80),
        (950, 190, 130, 70), (840, 350, 86, 60), (420, 760, 150, 70),
        (1300, 420, 90, 110),
    ]
    for cx, cy, rx, ry in blobs:
        c.ellipse(WX(cx), WY(cy), rx * INSET_SCALE, ry * INSET_SCALE, fill=(46, 60, 43, 80))
    # fountain plaza ring + ticks
    fcx, fcy = WX(700), WY(430)
    rx, ry = 108 * INSET_SCALE, 84 * INSET_SCALE
    c.ellipse(fcx, fcy, rx, ry, fill=(215, 200, 168, 32), outline=(201, 168, 106, 150), width=1.3)
    c.ellipse(fcx, fcy, 92 * INSET_SCALE, 72 * INSET_SCALE, outline=(201, 168, 106, 85), width=1.0)
    c.ellipse(fcx, fcy, 14 * INSET_SCALE, 12 * INSET_SCALE, fill=(66, 108, 122, 150), outline=(201, 168, 106, 130), width=0.9)
    for deg in range(0, 360, 30):
        a = math.radians(deg)
        c.circle(fcx + math.cos(a) * rx, fcy + math.sin(a) * ry, 0.9, fill=(232, 205, 142, 200))


def draw_courtyard_ground(c: Canvas) -> None:
    # walled garden interior (local 62,62 + 1400 offset -> world 1462..2538, 62..838)
    gx0, gy0, gx1, gy1 = WX(1462), WY(62), WX(2538), WY(838)
    c.rrect(gx0, gy0, gx1, gy1, fill=(52, 70, 53, 150), radius=5)
    # hedge walls with gaps at the west gate (y 368..532) and planned east gate (430..590)
    hedge = (38, 56, 40, 235)
    hedge_hi = (60, 86, 56, 130)
    band = 26.0  # world px thickness -> 9 px plate
    # top & bottom hedges
    c.rrect(WX(1462), WY(62), WX(2538), WY(88), fill=hedge, radius=2)
    c.rrect(WX(1462), WY(812), WX(2538), WY(838), fill=hedge, radius=2)
    # side hedges, segmented around gate openings
    for (ya, yb) in ((62, 368), (532, 812)):
        c.rrect(WX(1462), WY(ya), WX(1488), WY(yb), fill=hedge, radius=2)
        c.line(WX(1488), WY(ya), WX(1488), WY(yb), hedge_hi, 0.9)
    for (ya, yb) in ((62, 430), (590, 812)):
        c.rrect(WX(2512), WY(ya), WX(2538), WY(yb), fill=(38, 56, 40, 200), radius=2)
    # west gate opening highlight (built): brass threshold across the hedge gap
    c.line(WX(1462), WY(450), WX(1530), WY(450), rgba(BRASS_HI, 100), 2.0)
    # central planter ring / oak at (2060, 360)
    pcx, pcy = WX(2060), WY(360)
    c.ellipse(pcx, pcy, 86 * INSET_SCALE, 66 * INSET_SCALE, fill=(215, 200, 168, 28), outline=(201, 168, 106, 130), width=1.2)
    c.ellipse(pcx, pcy, 68 * INSET_SCALE, 50 * INSET_SCALE, outline=(201, 168, 106, 70), width=0.9)
    c.circle(pcx, pcy, 5.6, fill=(66, 98, 60, 240), outline=(32, 50, 33, 255), width=0.9)
    c.circle(pcx - 1.6, pcy - 1.8, 2.4, fill=(108, 140, 90, 210))
    # pond hint south-east (world 2260, 716)
    c.ellipse(WX(2260), WY(716), 150 * INSET_SCALE, 86 * INSET_SCALE, fill=(47, 76, 82, 150), outline=(95, 163, 150, 110), width=1.1)
    c.ellipse(WX(2260), WY(716), 110 * INSET_SCALE, 58 * INSET_SCALE, outline=(95, 163, 150, 55), width=0.9)


def draw_town_ground(c: Canvas, plan: dict) -> None:
    # south promenade y 610..868
    c.rrect(WX(2620), WY(610), WX(3780), WY(868), fill=(38, 48, 38, 160), radius=4)
    # wharf/river hint along the very bottom of the district (y 872..900)
    c.rect(WX(2610), WY(874), WX(3790), WY(900), fill=(34, 54, 62, 150))
    for wy in (882, 892):
        x = 2630.0
        while x < 3770:
            c.dashed(WX(x), WY(wy), WX(x + 34), WY(wy), (120, 170, 170, 60), 1.0, dash=3.2, gap=3.4)
            x += 80.0
    # main street cobbles from JSON street_rects
    for sx, sy, sw, sh in plan["world"].get("street_rects", {}).get("town", []):
        x0, y0, x1, y1 = WX(sx), WY(sy), WX(sx + sw), WY(sy + sh)
        c.rrect(x0, y0, x1, y1, fill=(58, 50, 42, 238), outline=(120, 102, 76, 255), width=1.2, radius=2)
        yw = sy + 20
        row = 0
        while yw < sy + sh - 4:
            c.line(x0 + 1, WY(yw), x1 - 1, WY(yw), (255, 255, 255, 13), 0.9)
            xw = sx + 16 + (28 if row % 2 else 0)
            while xw < sx + sw - 6:
                c.line(WX(xw), WY(yw), WX(xw), WY(yw - 18), (255, 255, 255, 10), 0.9)
                xw += 56
            yw += 20
            row += 1
        c.dashed(WX(sx + 16), WY(500), WX(sx + sw - 10), WY(500), (232, 205, 142, 100), 1.5, dash=5, gap=4)
        for yk in (404, 596):
            c.line(WX(sx + 2), WY(yk), WX(sx + sw - 2), WY(yk), (201, 168, 106, 150), 1.3)


def draw_trees(c: Canvas) -> None:
    campus = [(146, 168), (134, 408), (142, 742), (1086, 124), (1288, 168), (1262, 748),
              (1088, 718), (252, 702), (552, 748), (910, 140), (1220, 400), (470, 740)]
    for wx, wy in campus:
        tree(c, wx, wy)
    courtyard = [(120, 190), (300, 214), (940, 196), (210, 560), (1000, 556), (452, 518),
                 (200, 790), (530, 832), (860, 786), (1110, 826)]
    for lx, ly in courtyard:
        tree(c, 1400 + lx, ly)
    town = [(2700, 700), (2980, 790), (3320, 780), (3620, 740), (3740, 660), (3130, 660),
            (3480, 830), (2820, 840)]
    for wx, wy in town:
        tree(c, wx, wy, planned=True)


def draw_paths(c: Canvas, plan: dict) -> None:
    for did, paths in plan["world"]["plan_paths"].items():
        planned = plan["world"]["districts"][did]["status"] == "planned"
        for path in paths:
            pts = [(WX(x), WY(y)) for x, y in path["points"]]
            c.polyline(pts, (222, 208, 176, 40 if planned else 58), 5.6)
            if planned:
                c.dashed_polyline(pts, (228, 214, 182, 130), 1.3, dash=3.6, gap=3.0)
            else:
                c.polyline(pts, (228, 214, 182, 205), 1.7)
            for px, py in pts[1:-1]:
                c.circle(px, py, 1.5, fill=(232, 205, 142, 215 if not planned else 150))
            c.circle(pts[0][0], pts[0][1], 1.2, fill=(232, 205, 142, 150))
            c.circle(pts[-1][0], pts[-1][1], 1.2, fill=(232, 205, 142, 150))


def draw_seams_in_map(c: Canvas, plan: dict) -> None:
    for gate in plan["world"]["seam_gates"]:
        gx = WX(gate["x"])
        oy0, oy1 = gate["opening_y"]
        planned = gate["status"] != "built"
        wall_col = (214, 199, 170, 165 if not planned else 105)
        c.line(gx, INSET_OY, gx, WY(oy0), wall_col, 1.6)
        c.line(gx, WY(oy1), gx, INSET_Y1, wall_col, 1.6)
        # faint full-height seam rule to separate districts
        c.line(gx, INSET_OY, gx, INSET_Y1, (214, 199, 170, 28), 1.0)
        if planned:
            c.dashed(gx, WY(oy0), gx, WY(oy1), (232, 205, 142, 170), 1.4, dash=4.0, gap=3.2)
        else:
            c.line(gx, WY(oy0), gx, WY(oy1), (232, 205, 142, 60), 2.2)
        for gy in (WY(oy0), WY(oy1)):
            post_fill = BRASS_HI if not planned else (34, 30, 26)
            c.rrect(gx - 3.2, gy - 3.2, gx + 3.2, gy + 3.2, fill=rgba(post_fill), outline=rgba(BRASS_HI if not planned else BRASS, 220), width=1.1, radius=1.2)


# --- building labels ---------------------------------------------------------
NAME_SPLITS = {
    "lobby": ["Crestwood", "Hall"],
    "university": ["Crestwood", "University"],
    "library": ["University", "Library"],
    "server_room": ["Computing", "Annex"],
    "police_station": ["Police", "Station"],
    "hospital": ["St. Mercy", "Hospital"],
    "bar": ["The Rusty", "Anchor"],
    "detective_room": ["Ivy Court", "Apartments"],
}


def choose_name_layout(b: dict, max_w: float):
    """Pick a legible single-line or two-line name layout for a plot."""
    name = b["name"]
    if b["id"] == "detective_room":
        name = "Ivy Court Apartments"
    max_single = 14.5 if b["exterior_status"] == "built" else 13.5
    # try single line down to 11.2 px (below that, two lines read better)
    cur = max_single
    while cur >= 11.2:
        f = font("serif_b", cur)
        w = text_w(name, f)
        if w <= max_w:
            return [name], f, cur
        cur -= 0.25
    # two-line split
    lines = NAME_SPLITS.get(b["id"], name.split(" ", 1))
    cur = 12.2 if b["exterior_status"] == "built" else 12.5
    while cur >= 7.5:
        f = font("serif_b", cur)
        if all(text_w(ln, f) <= max_w for ln in lines):
            return lines, f, cur
        cur -= 0.25
    f = font("serif_b", 7.5)
    return lines, f, 7.5


def bbox_h(f) -> float:
    bb = f.getbbox("Ag")
    return (bb[3] - bb[1]) / SS


def draw_building(c: Canvas, b: dict) -> None:
    fx, fy, fw, fh = b["footprint"]
    x0, y0, x1, y1 = WX(fx), WY(fy), WX(fx + fw), WY(fy + fh)
    w, h = x1 - x0, y1 - y0
    cx = (x0 + x1) * 0.5
    status = b["exterior_status"]
    st = STATUS_STYLE[status]
    door_band = 7.2  # plate px reserved above the bottom edge so labels clear the door marker
    max_w = w - 9.0 if status == "built" else w - 5.0
    lines, f_name, size = choose_name_layout(b, max_w)
    nlines = len(lines)
    if status == "built":
        roof_h = max(6.5, h * 0.25) if nlines == 1 else max(5.5, h * 0.15)
    else:
        roof_h = max(5.6, h * 0.20)

    if status == "built":
        c.rrect(x0 + 1.4, y0 + 2.0, x1 + 1.4, y1 + 2.2, fill=(0, 0, 0, 115), radius=2.5)
        c.rrect(x0, y0, x1, y1, fill=st["fill"], outline=st["outline"], width=1.7, radius=2.5)
        c.rrect(x0 + 0.8, y0 + 0.8, x1 - 0.8, y0 + roof_h, fill=st["roof"], radius=2.2)
        c.line(x0 + 4.0, y0 + roof_h, x1 - 4.0, y0 + roof_h, st["roof_line"], 1.0)
        c.line(cx - w * 0.16, y0 + roof_h * 0.52, cx + w * 0.16, y0 + roof_h * 0.52, (143, 124, 92, 200), 1.2)
        # facade windows hugging the bottom corners (kept off the label + door centre)
        if w >= 84.0:
            win_gap = 7.5
            n = max(1, int((w - 14.0) // win_gap))
            door_x = WX(b["door"][0])
            for i in range(n):
                wx = x0 + (w - (n - 1) * win_gap) * 0.5 + i * win_gap
                if abs(wx - door_x) < 11.0 or abs(wx - cx) < w * 0.28:
                    continue
                c.rrect(wx - 1.4, y1 - 4.6, wx + 1.4, y1 - 1.6, fill=(88, 73, 56, 205), radius=0.7)
    else:
        c.rrect(x0 + 1.2, y0 + 1.8, x1 + 1.2, y1 + 1.8, fill=(0, 0, 0, 95), radius=2.5)
        c.rrect(x0, y0, x1, y1, fill=st["fill"], radius=2.5)
        c.hatch_rect(x0 + 1.2, y0 + 1.2, x1 - 1.2, y1 - 1.2, 6.0, (255, 255, 255, 9), 0.9, slope=-1)
        c.line(x0 + 3.0, y0 + roof_h, x1 - 3.0, y0 + roof_h, st["roof_line"], 0.9)
        c.dashed_rect(x0, y0, x1, y1, st["outline"], 1.5, dash=4.2, gap=2.8)

    # --- label layout: name (1 or 2 lines) + tiny sign, all above the door band
    sign = b["sign"]
    f_sign = fit_font("sans_b", 6.9 if status == "built" else 6.5, sign, w - 12.0, min_size=5.2)
    sign_size = f_sign.size / SS
    top_zone = y0 + roof_h + 1.2
    bot_zone = y1 - door_band
    avail = max(4.0, bot_zone - top_zone)

    if nlines == 1:
        line_h = size * 1.08
        block_with_sign = line_h + 1.8 + sign_size
        with_sign = block_with_sign <= avail
        block_h = block_with_sign if with_sign else line_h
        top = top_zone + max(0.0, (avail - block_h) * 0.36)
        c.text(cx, top + line_h * 0.5, lines[0], f_name, st["name"], anchor="mm",
               shadow=rgba((0, 0, 0), 60) if status == "built" else None, shadow_off=(0.5, 0.7))
        if with_sign:
            c.text(cx, top + line_h + 1.8, sign, f_sign, st["sign"], anchor="ma")
    else:
        line_h = size * 1.1 + 1.5
        total_names = line_h * 2.0
        block_with_sign = total_names + 1.6 + sign_size
        with_sign = block_with_sign <= avail
        block_h = block_with_sign if with_sign else total_names
        top = top_zone + max(0.0, (avail - block_h) * 0.38)
        for i, ln in enumerate(lines):
            c.text(cx, top + line_h * (i + 0.5), ln, f_name, st["name"], anchor="mm",
                   shadow=rgba((0, 0, 0), 60) if status == "built" else None, shadow_off=(0.5, 0.7))
        if with_sign:
            c.text(cx, top + total_names + 1.6, sign, f_sign, st["sign"], anchor="ma")

    # door marker (south face / doorstep)
    dx, dy = WX(b["door"][0]), WY(b["door"][1])
    c.circle(dx, dy, 6.0, fill=(18, 16, 14, 150))
    r = 4.4
    pts = [(dx, dy - r), (dx + r, dy), (dx, dy + r), (dx - r, dy)]
    c.poly(pts, fill=rgba(BRASS_HI), outline=rgba(INK), width=1.15)
    c.circle(dx, dy, 1.0, fill=rgba(INK))


def draw_sparkle(c: Canvas, x: float, y: float, r: float = 5.2) -> None:
    # soft halo
    c.circle(x, y, r + 2.8, fill=(232, 205, 142, 26))
    c.circle(x, y, r + 1.1, fill=(0, 0, 0, 95))
    pts = []
    for i in range(8):
        a = -math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.34
        pts.append((x + math.cos(a) * rad, y + math.sin(a) * rad))
    c.poly(pts, fill=(246, 226, 172), outline=rgba(INK), width=1.0)
    c.circle(x, y, 1.15, fill=(255, 250, 226, 255))


def draw_markers(c: Canvas, plan: dict) -> None:
    for sp in plan["exterior_search_points"]:
        px, py = WX(sp["pos"][0]), WY(sp["pos"][1])
        draw_sparkle(c, px, py, 5.2)
    for did, d in plan["world"]["districts"].items():
        sx, sy = d["spawn"]
        px, py = WX(sx), WY(sy)
        planned = d["status"] == "planned"
        c.circle(px, py, 5.4, fill=(32, 92, 74, 150 if not planned else 110), outline=rgba(TEAL_HI if not planned else TEAL), width=1.5)
        c.circle(px, py, 2.6, fill=(124, 214, 166, 255) if not planned else (160, 198, 178, 235), outline=rgba(INK), width=0.8)


def draw_map_layer(img: Image.Image, plan: dict) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    c = Canvas(layer)
    draw_district_bases(c, plan)
    draw_campus_ground(c)
    draw_courtyard_ground(c)
    draw_town_ground(c, plan)
    draw_trees(c)
    draw_paths(c, plan)
    draw_seams_in_map(c, plan)
    for b in plan["buildings"]:
        draw_building(c, b)
    draw_markers(c, plan)
    # clip to the map band with rounded corners
    mask = Image.new("L", img.size, 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle(
        [INSET_OX * SS, INSET_OY * SS, INSET_X1 * SS, INSET_Y1 * SS],
        radius=7 * SS, fill=255,
    )
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), mask))
    img.alpha_composite(layer)


# ---------------------------------------------------------------------------
# Chrome around the map: district headers, gate pills, ruler, legend, footer
# ---------------------------------------------------------------------------
def draw_district_headers(c: Canvas, plan: dict) -> None:
    order = {"campus": "01", "courtyard": "02", "town": "03"}
    for did in ("campus", "courtyard", "town"):
        d = plan["world"]["districts"][did]
        x0, x1 = WX(d["rect"][0]) + 3.0, WX(d["rect"][2]) - 3.0
        num = order[did]
        c.text(x0, 126, num, font("serif_b", 15), BRASS, anchor="la")
        title = d["name"].upper().replace("—", "·")
        ft = fit_font("sans_b", 12.4, title, (x1 - x0) - 16.0, min_size=8.5, tracking=1.5)
        c.tracked(x0 + 25, 129, title, ft, CREAM, tracking=1.5)
        # status pill on the second row (right), clear of the title and the range text
        built = d["status"] == "built"
        label = "BUILT" if built else "PLANNED"
        f_pill = font("sans_b", 8.0)
        if built:
            c.pill(x1, 139.5, label, f_pill, (168, 224, 210), TEAL_DEEP, pad_x=6.5, h=15.5, anchor="r", outline=rgba(TEAL), tracking=0.8)
        else:
            c.pill(x1, 139.5, label, f_pill, (244, 196, 192), (72, 32, 35), pad_x=6.5, h=15.5, anchor="r", outline=rgba(CRIMSON), tracking=0.8)
        sub = "x %d–%d  ·  spawn %d, %d" % (d["rect"][0], d["rect"][2], d["spawn"][0], d["spawn"][1])
        c.text(x0 + 25, 143.5, sub, font("sans", 8.4), MUTED, anchor="la")


def draw_map_chrome(c: Canvas, plan: dict) -> None:
    # outer map frame
    c.rrect(INSET_OX, INSET_OY, INSET_X1, INSET_Y1, outline=rgba(mix(BG, BRASS, 0.52), 210), width=1.5, radius=7)
    c.rrect(INSET_OX + 3.0, INSET_OY + 3.0, INSET_X1 - 3.0, INSET_Y1 - 3.0, outline=rgba((214, 199, 170), 46), width=0.9, radius=5)

    # ruler ticks + labels just under the map
    f_r = font("sans_b", 7.2)
    for wx in range(0, 3801, 100):
        px = WX(wx)
        major = wx % 500 == 0
        tick_len = 4.2 if major else 2.2
        c.line(px, INSET_Y1, px, INSET_Y1 + tick_len, rgba(mix(BG, BRASS, 0.66), 210), 1.0)
    for wx in range(0, 3801, 500):
        px = WX(wx)
        label = str(wx)
        align = "center"
        tx = px
        if wx == 0:
            align, tx = "left", INSET_OX
        elif wx == 3800:
            align, tx = "right", INSET_X1
        c.tracked(tx, INSET_Y1 + 7.5, label, f_r, MUTED, tracking=0.4, align=align)

    # gate pills below the ruler
    for gate in plan["world"]["seam_gates"]:
        gx = WX(gate["x"])
        built = gate["status"] == "built"
        if built:
            label = "OPEN GATE  ·  x %d" % gate["x"]
            c.pill(gx, INSET_Y1 + 23.0, label, font("sans_b", 8.0), INK, BRASS, pad_x=8.0, h=17.0, anchor="m", outline=rgba(mix(BRASS, BG, 0.25)), tracking=0.7)
        else:
            label = "GATE PLANNED  ·  x %d  ·  J34" % gate["x"]
            c.pill(gx, INSET_Y1 + 23.0, label, font("sans_b", 8.0), (216, 196, 172), (46, 36, 32), pad_x=8.0, h=17.0, anchor="m", outline=rgba(ROSE, 190), tracking=0.7)


# --- legend card --------------------------------------------------------------
def _legend_swatch_built(c: Canvas, x: float, y: float) -> None:
    c.rrect(x, y, x + 28, y + 16, fill=(219, 207, 180, 255), outline=rgba(INK), width=1.2, radius=2)
    c.rrect(x + 0.8, y + 0.8, x + 27.2, y + 5.4, fill=(186, 169, 135, 255), radius=1.6)
    c.line(x + 6, y + 11.2, x + 22, y + 11.2, (112, 96, 70, 190), 0.9)


def _legend_swatch_reserved(c: Canvas, x: float, y: float) -> None:
    c.rrect(x, y, x + 28, y + 16, fill=(46, 40, 34, 238), radius=2)
    c.dashed_rect(x, y, x + 28, y + 16, rgba(BRASS), 1.3, dash=3.6, gap=2.4)
    c.line(x + 5, y + 4.2, x + 23, y + 4.2, (132, 110, 66, 190), 0.8)


def _legend_swatch_planned(c: Canvas, x: float, y: float) -> None:
    c.rrect(x, y, x + 28, y + 16, fill=(42, 34, 31, 232), radius=2)
    c.dashed_rect(x, y, x + 28, y + 16, rgba(ROSE), 1.3, dash=3.6, gap=2.4)
    c.line(x + 5, y + 4.2, x + 23, y + 4.2, (128, 92, 90, 180), 0.8)


def _legend_swatch_door(c: Canvas, x: float, y: float) -> None:
    dx, dy, r = x + 14, y + 8, 5.6
    c.circle(dx, dy, r + 1.4, fill=(18, 16, 14, 130))
    c.poly([(dx, dy - r), (dx + r, dy), (dx, dy + r), (dx - r, dy)], fill=BRASS_HI, outline=rgba(INK), width=1.1)
    c.circle(dx, dy, 1.2, fill=rgba(INK))


def _legend_swatch_sparkle(c: Canvas, x: float, y: float) -> None:
    draw_sparkle(c, x + 14, y + 8, 5.6)


def _legend_swatch_spawn(c: Canvas, x: float, y: float) -> None:
    cx, cy = x + 14, y + 8
    c.circle(cx, cy, 5.8, fill=(32, 92, 74, 150), outline=rgba(TEAL_HI), width=1.4)
    c.circle(cx, cy, 2.8, fill=(124, 214, 166, 255), outline=rgba(INK), width=0.8)


def _legend_swatch_path(c: Canvas, x: float, y: float) -> None:
    yc = y + 8
    c.line(x, yc, x + 28, yc, (222, 208, 176, 70), 5.0)
    c.line(x, yc, x + 28, yc, (228, 214, 182, 215), 1.8)
    c.circle(x + 14, yc, 1.6, fill=(232, 205, 142, 225))


def _legend_swatch_gate(c: Canvas, x: float, y: float) -> None:
    gx = x + 14
    c.line(gx, y, gx, y + 5.2, (214, 199, 170, 200), 1.4)
    c.line(gx, y + 10.8, gx, y + 16, (214, 199, 170, 200), 1.4)
    c.line(gx, y + 5.2, gx, y + 10.8, rgba(BRASS_HI, 130), 1.3)
    for gy in (y + 5.2, y + 10.8):
        c.rrect(gx - 2.6, gy - 2.6, gx + 2.6, gy + 2.6, fill=BRASS_HI, outline=rgba(INK), width=0.9, radius=1)


def draw_legend(c: Canvas, plan: dict) -> None:
    x0, y0, x1, y1 = 40.0, 540.0, 1360.0, 744.0
    c.rrect(x0 + 2, y0 + 3, x1 + 2, y1 + 3, fill=(0, 0, 0, 80), radius=10)
    c.rrect(x0, y0, x1, y1, fill=rgba(CARD), outline=rgba(mix(BG, BRASS, 0.40), 220), width=1.2, radius=10)
    # corner accents
    for cx, cy, sx, sy in ((x0 + 8, y0 + 8, 1, 1), (x1 - 8, y0 + 8, -1, 1), (x0 + 8, y1 - 8, 1, -1), (x1 - 8, y1 - 8, -1, -1)):
        c.line(cx, cy, cx + sx * 12, cy, rgba(BRASS, 190), 1.4)
        c.line(cx, cy, cx, cy + sy * 12, rgba(BRASS, 190), 1.4)

    # ----- left block: symbol legend (4 columns x 2 rows)
    f_leg = font("serif_b", 17)
    c.tracked(64, 557, "LEGEND", f_leg, CREAM, tracking=1.2)
    c.tracked(64 + text_w("LEGEND", f_leg, 1.2) + 16, 562, "MAP SYMBOLS  ·  PLOT STATE", font("sans_b", 8.6), BRASS, tracking=1.5)

    items = [
        (_legend_swatch_built, "BUILT", "painted + portal"),
        (_legend_swatch_reserved, "PLOT RESERVED", "campus infill (J33)"),
        (_legend_swatch_planned, "PLANNED", "Old Town strip (J34)"),
        (_legend_swatch_door, "DOORSTEP", "front door portal"),
        (_legend_swatch_sparkle, "SEARCH POINT", "glint + clue spot"),
        (_legend_swatch_spawn, "AREA SPAWN", "district entry point"),
        (_legend_swatch_path, "WALKWAY", "plan_paths route"),
        (_legend_swatch_gate, "SEAM GATE", "walkable district link"),
    ]
    cols = [64.0, 270.0, 476.0, 682.0]
    rows = [586.0, 630.0]
    for idx, (fn, label, sub) in enumerate(items):
        col = idx % 4
        row = idx // 4
        x = cols[col]
        y = rows[row]
        c.rrect(x - 4, y - 4, x + 32, y + 20, fill=(255, 255, 255, 8), outline=rgba((255, 255, 255), 16), width=0.8, radius=3)
        fn(c, x, y)
        c.text(x + 40, y - 0.5, label, font("sans_b", 10.2), CREAM, anchor="la")
        c.text(x + 40, y + 11.2, sub, font("sans", 8.8), MUTED, anchor="la")

    c.text(64, 671, "District tint:  warm charcoal = Crestwood Campus  ·  deep green = Walled Courtyard  ·  rose-hatched dark = Old Town (planned).",
           font("sans", 9.3), CREAM_SOFT, anchor="la")
    c.text(64, 688, "Every plot is drawn from its world footprint in docs/world-map-plan.json; front doors sit on the south face on a planned walkable path.",
           font("sans", 9.3), MUTED, anchor="la")
    c.text(64, 705, "Click a plot on the inset to travel.  Crestwood Hall's front door enters the Lobby; interior rooms stay on the Crestwood Hall tab.",
           font("sans", 9.3), MUTED, anchor="la")

    # vertical divider
    c.line(902, 556, 902, 728, rgba(mix(BG, BRASS, 0.34), 200), 1.0)

    # ----- right block: districts + scale bar
    c.tracked(926, 557, "DISTRICTS & SCALE", font("sans_b", 9.6), BRASS, tracking=1.6)
    order = [("campus", "01"), ("courtyard", "02"), ("town", "03")]
    ry = 584.0
    for did, num in order:
        d = plan["world"]["districts"][did]
        c.text(926, ry, num, font("serif_b", 12.5), BRASS, anchor="la")
        name = d["name"].replace("—", "·")
        f_name = fit_font("sans_b", 10.4, name, 178.0, min_size=8.2)
        c.text(950, ry + 1.5, name, f_name, CREAM, anchor="la")
        c.text(1146, ry + 1.0, "x %d–%d" % (d["rect"][0], d["rect"][2]), font("sans", 8.8), MUTED, anchor="la")
        built = d["status"] == "built"
        label = "BUILT" if built else "PLANNED"
        if built:
            c.pill(1338, ry - 1.5, label, font("sans_b", 7.2), (168, 224, 210), TEAL_DEEP, pad_x=6.0, h=15.0, anchor="r", outline=rgba(TEAL), tracking=0.7)
        else:
            c.pill(1338, ry - 1.5, label, font("sans_b", 7.2), (244, 196, 192), (72, 32, 35), pad_x=6.0, h=15.0, anchor="r", outline=rgba(CRIMSON), tracking=0.7)
        if did != "town":
            c.line(926, ry + 18.5, 1338, ry + 18.5, rgba((72, 63, 52), 150), 0.8)
        ry += 21.5

    # scale bar (0..600 world px)
    by = 670.0
    c.tracked(926, by - 15, "SCALE  ·  0 – 600 WORLD PX", font("sans_b", 8.4), BRASS, tracking=1.3)
    bx0 = 926.0
    bar_w = 600 * INSET_SCALE  # 208.42 px
    seg = 100 * INSET_SCALE
    for k in range(6):
        col = BRASS if k % 2 == 0 else (98, 82, 56)
        c.rect(bx0 + k * seg, by, bx0 + (k + 1) * seg, by + 6.0, fill=rgba(col))
    c.rect(bx0, by, bx0 + bar_w, by + 6.0, outline=rgba(mix(BRASS, BG, 0.2)), width=1.0)
    f_t = font("sans_b", 7.6)
    for k, wv in enumerate((0, 200, 400, 600)):
        tx = bx0 + wv * INSET_SCALE
        c.line(tx, by + 6.0, tx, by + 10.0, rgba(CREAM_SOFT), 1.0)
        align = "left" if k == 0 else ("right" if k == 3 else "center")
        c.tracked(tx, by + 11.5, str(wv), f_t, CREAM_SOFT, tracking=0.5, align=align)
    c.text(1150, by - 4.0, "1 world px = %.4f inset px" % INSET_SCALE, font("sans", 8.8), CREAM_SOFT, anchor="la")
    c.text(1150, by + 8.5, "map band  x 40–1360  ·  y 172–%.1f" % INSET_Y1, font("sans", 8.8), MUTED, anchor="la")
    c.text(926, 722, "Plate 1400 × 800  ·  world 3800 × 900  ·  north up", font("sans", 8.6), DIM, anchor="la")


def draw_footer(c: Canvas) -> None:
    y = 762.0
    c.line(48, y - 21, W - 48, y - 21, rgba((72, 63, 52), 170), 1.0)
    c.tracked(48, y, "PROJECT CHIMERA  ·  CAMPUS & TOWN INSET  ·  PLATE 02", font("sans_b", 8.6), mix(BG, CREAM, 0.55), tracking=1.8)
    c.tracked(W - 48, y, "source: docs/world-map-plan.json  ·  render: tools/make_world_inset.py  ·  x = 40 + wx·0.3474, y = 172 + wy·0.3474",
              font("sans_b", 8.2), mix(BG, CREAM, 0.42), tracking=1.0, align="right")


# ---------------------------------------------------------------------------
def render(plan: dict) -> Image.Image:
    img = build_background()
    c = Canvas(img)
    draw_bg_grid(c)
    draw_frame(c)
    draw_header(c)
    draw_district_headers(c, plan)
    draw_map_layer(img, plan)
    c = Canvas(img)
    draw_map_chrome(c, plan)
    draw_legend(c, plan)
    draw_footer(c)
    return img.resize((W, H), Image.Resampling.LANCZOS)


def main() -> None:
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    assert tuple(plan["world"]["canvas_px"]) == (int(WORLD_W), int(WORLD_H)), "world canvas size drift"
    out = render(plan)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT_PATH, "PNG", optimize=True)
    print("wrote %s (%dx%d)  inset origin=(%.1f, %.1f) scale=%.10f" % (
        OUT_PATH, out.width, out.height, INSET_OX, INSET_OY, INSET_SCALE))


if __name__ == "__main__":
    main()
