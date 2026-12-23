"""Render the Project Chimera world master-plan survey sheet.

Reads docs/world-map-plan.json (single source of truth for districts, plots,
doors, paths, seams, outdoor search points and the Crestwood Hall room graph)
and renders docs/world-map-plan.png (2200x1340).

Usage:
    python tools/make_world_map_plan.py

The diagram is a planning artifact: parchment-on-charcoal survey styling that
matches the J19 floor-plan dashboard palette (charcoal #1a1816, cream #ded4bc,
brass #c4a460, crimson #8f3b3f, teal #4e7470).
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PLAN_PATH = ROOT / "docs" / "world-map-plan.json"
OUT_PATH = ROOT / "docs" / "world-map-plan.png"

SS = 2  # supersampling factor

# --- palette -----------------------------------------------------------------
BG = (21, 19, 17)
CARD = (30, 27, 24)
CARD_HI = (37, 33, 29)
PANEL_LINE = (62, 54, 45)
CREAM = (239, 230, 208)
CREAM_SOFT = (215, 204, 180)
MUTED = (154, 143, 124)
DIM = (108, 99, 85)
BRASS = (201, 168, 106)
BRASS_HI = (232, 205, 142)
BRASS_DARK = (126, 102, 58)
TEAL = (95, 163, 150)
TEAL_DEEP = (47, 74, 70)
TEAL_BOX = (38, 61, 58)
CRIMSON = (168, 74, 79)
CRIMSON_DEEP = (92, 38, 42)
INK = (33, 28, 22)
GOLD_INK = (255, 232, 176)

DISTRICT_TINT = {
    "campus": (37, 33, 27),
    "courtyard": (33, 42, 34),
    "town": (38, 31, 28),
}
BLDG_FILL = (219, 207, 180)
BLDG_ROOF = (186, 169, 135)
BLDG_WINDOW = (70, 58, 45)
BLDG_DARK = (44, 39, 34)
STREET_FILL = (58, 50, 42)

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


def font(kind: str, size: float) -> ImageFont.FreeTypeFont:
    px = max(6, int(round(size * SS)))
    key = (kind, px)
    if key in _font_cache:
        return _font_cache[key]
    for path in FONT_CANDIDATES[kind]:
        try:
            f = ImageFont.truetype(path, px)
            _font_cache[key] = f
            return f
        except Exception:
            continue
    f = ImageFont.load_default()
    _font_cache[key] = f
    return f


def fit_font(kind: str, size: float, s: str, max_w: float) -> ImageFont.FreeTypeFont:
    cur = size
    while cur > 6.5:
        f = font(kind, cur)
        if f.getlength(s) / SS <= max_w:
            return f
        cur -= 0.5
    return font(kind, 6.5)


def mix(a, b, t: float):
    return tuple(int(round(a[i] * (1.0 - t) + b[i] * t)) for i in range(3))


# --- drawing surface ---------------------------------------------------------
class Sheet:
    def __init__(self, w: int, h: int):
        self.w = w
        self.h = h
        self.img = Image.new("RGB", (w * SS, h * SS), BG)
        self.d = ImageDraw.Draw(self.img, "RGBA")

    # coordinate helpers (1x -> SS canvas)
    @staticmethod
    def s(v: float) -> float:
        return v * SS

    def text(self, x, y, s, kind="sans", size=12, fill=CREAM_SOFT, anchor="la",
             tracking=0.0, shadow=False, shadow_off=(1.2, 1.4)):
        f = font(kind, size)
        if tracking:
            self.tracked(x, y, s, f, fill, anchor, tracking, shadow, shadow_off)
            return
        if isinstance(fill, tuple) and len(fill) == 3:
            fill = fill + (255,)
        if shadow:
            self.d.text((self.s(x + shadow_off[0]), self.s(y + shadow_off[1])), s, font=f,
                        fill=(0, 0, 0, 130), anchor=anchor)
        self.d.text((self.s(x), self.s(y)), s, font=f, fill=fill, anchor=anchor)

    def tracked(self, x, y, s, f, fill, anchor, tracking, shadow, shadow_off):
        if isinstance(fill, tuple) and len(fill) == 3:
            fill = fill + (255,)
        tr = tracking * SS
        widths = [f.getlength(ch) for ch in s]
        total = sum(widths) + tr * max(0, len(s) - 1)
        if anchor[0] == "m":
            cx = self.s(x) - total / 2.0
        elif anchor[0] == "r":
            cx = self.s(x) - total
        else:
            cx = self.s(x)
        # vertical anchor via first char bbox
        va = anchor[1] if len(anchor) > 1 else "a"
        for ch, cw in zip(s, widths):
            if shadow:
                self.d.text((cx + self.s(shadow_off[0]), self.s(y + shadow_off[1])), ch, font=f,
                            fill=(0, 0, 0, 130), anchor="l" + va)
            self.d.text((cx, self.s(y)), ch, font=f, fill=fill, anchor="l" + va)
            cx += cw + tr

    def text_w(self, s, kind, size, tracking=0.0):
        f = font(kind, size)
        if tracking:
            return (sum(f.getlength(ch) for ch in s) + tracking * SS * max(0, len(s) - 1)) / SS
        return f.getlength(s) / SS

    def rr(self, x0, y0, x1, y1, r, fill=None, outline=None, width=1.0):
        if fill is not None and len(fill) == 3:
            fill = fill + (255,)
        if outline is not None and len(outline) == 3:
            outline = outline + (255,)
        self.d.rounded_rectangle(
            [self.s(x0), self.s(y0), self.s(x1), self.s(y1)],
            radius=self.s(r), fill=fill, outline=outline, width=max(1, int(round(width * SS))),
        )

    def rect(self, x0, y0, x1, y1, fill=None, outline=None, width=1.0):
        if fill is not None and len(fill) == 3:
            fill = fill + (255,)
        if outline is not None and len(outline) == 3:
            outline = outline + (255,)
        self.d.rectangle(
            [self.s(x0), self.s(y0), self.s(x1), self.s(y1)],
            fill=fill, outline=outline, width=max(1, int(round(width * SS))),
        )

    def line(self, pts, fill=CREAM_SOFT, width=1.0):
        if len(fill) == 3:
            fill = fill + (255,)
        self.d.line([(self.s(x), self.s(y)) for x, y in pts], fill=fill,
                    width=max(1, int(round(width * SS))), joint="curve")

    def ellipse(self, cx, cy, rx, ry, fill=None, outline=None, width=1.0):
        if fill is not None and len(fill) == 3:
            fill = fill + (255,)
        if outline is not None and len(outline) == 3:
            outline = outline + (255,)
        self.d.ellipse([self.s(cx - rx), self.s(cy - ry), self.s(cx + rx), self.s(cy + ry)],
                       fill=fill, outline=outline, width=max(1, int(round(width * SS))))

    def circle(self, cx, cy, r, fill=None, outline=None, width=1.0):
        self.ellipse(cx, cy, r, r, fill=fill, outline=outline, width=width)

    def poly(self, pts, fill=None, outline=None, width=1.0):
        if fill is not None and len(fill) == 3:
            fill = fill + (255,)
        if outline is not None and len(outline) == 3:
            outline = outline + (255,)
        self.d.polygon([(self.s(x), self.s(y)) for x, y in pts], fill=fill, outline=outline,
                       width=max(1, int(round(width * SS))))

    def arc(self, cx, cy, rx, ry, a0, a1, fill=CREAM_SOFT, width=1.0):
        if len(fill) == 3:
            fill = fill + (255,)
        self.d.arc([self.s(cx - rx), self.s(cy - ry), self.s(cx + rx), self.s(cy + ry)],
                   a0, a1, fill=fill, width=max(1, int(round(width * SS))))

    def dashed_line(self, x0, y0, x1, y1, fill=CREAM_SOFT, width=1.0, dash=6.0, gap=4.0):
        if len(fill) == 3:
            fill = fill + (255,)
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length <= 0.01:
            return
        ux, uy = dx / length, dy / length
        pos = 0.0
        while pos < length:
            end = min(length, pos + dash)
            self.line([(x0 + ux * pos, y0 + uy * pos), (x0 + ux * end, y0 + uy * end)],
                      fill=fill, width=width)
            pos += dash + gap

    def dashed_rect(self, x0, y0, x1, y1, fill=BRASS, width=1.0, dash=6.0, gap=4.0):
        self.dashed_line(x0, y0, x1, y0, fill, width, dash, gap)
        self.dashed_line(x1, y0, x1, y1, fill, width, dash, gap)
        self.dashed_line(x1, y1, x0, y1, fill, width, dash, gap)
        self.dashed_line(x0, y1, x0, y0, fill, width, dash, gap)

    def pill(self, x, y, label, kind="sans_b", size=9.5, fg=INK, bg=TEAL, pad_x=8.0, h=20.0,
             anchor="l", outline=None, tracking=0.8):
        w = self.text_w(label, kind, size, tracking) + pad_x * 2
        if anchor == "m":
            x0 = x - w / 2.0
        elif anchor == "r":
            x0 = x - w
        else:
            x0 = x
        self.rr(x0, y, x0 + w, y + h, h / 2.0, fill=bg, outline=outline, width=1.0)
        self.text(x0 + w / 2.0, y + h / 2.0 - 0.4, label, kind, size, fg, anchor="mm", tracking=tracking)
        return w


SHEET = Sheet(2200, 1340)


def S(v: float) -> float:
    return v * SS


# --- sheet chrome ------------------------------------------------------------
def draw_background_and_cards():
    # subtle vignette + grain applied after downsample; here just cards.
    # Header rule
    SHEET.line([(56, 128), (2144, 128)], fill=(72, 63, 52, 255), width=1.2)
    SHEET.line([(56, 128), (340, 128)], fill=BRASS, width=2.0)

    # map frame card
    SHEET.rr(40, 140, 2160, 752, 18, fill=(24, 22, 19), outline=PANEL_LINE, width=1.2)

    # lower cards
    for (x0, x1) in ((56, 1010), (1034, 2144)):
        SHEET.rr(x0 + 2, 768, x1 + 2, 1270, 16, fill=(0, 0, 0, 70))
        SHEET.rr(x0, 766, x1, 1268, 16, fill=CARD, outline=PANEL_LINE, width=1.2)
        SHEET.line([(x0 + 24, 766), (x0 + 110, 766)], fill=BRASS, width=2.0)


def draw_header(plan):
    world = plan["world"]
    n_places = len(plan["buildings"]) + 1  # + courtyard garden
    SHEET.text(56, 34, "PROJECT CHIMERA  ·  WORLD MASTER SURVEY  ·  SHEET 1 / 1", "sans_b", 13,
               BRASS, anchor="la", tracking=2.2)
    SHEET.text(54, 58, "Crestwood Campus, Courtyard & Old Town", "serif_b", 42, CREAM, anchor="la",
               shadow=True, shadow_off=(2, 2.5))
    SHEET.text(57, 108, "Inside-out master plan  —  room cutaways  ·  building floor graph  ·  walkable districts",
               "serif_i", 15, MUTED, anchor="la")

    # right stat blocks
    stats = [
        (f"{n_places:02d}", "PLACES"),
        ("03", "DISTRICTS"),
        (f"{world['canvas_px'][0]} × {world['canvas_px'][1]}", "WORLD PX"),
        ("04", "GATE ANCHORS"),
    ]
    x = 2144.0
    for val, lab in reversed(stats):
        w_num = SHEET.text_w(val, "serif_b", 30)
        w_lab = SHEET.text_w(lab, "sans_b", 9.5, 1.6)
        w = max(w_num, w_lab)
        SHEET.text(x, 46, val, "serif_b", 30, BRASS_HI, anchor="ra")
        SHEET.text(x, 86, lab, "sans_b", 9.5, MUTED, anchor="ra", tracking=1.6)
        x -= w + 36
        if x > 1200:
            SHEET.line([(x + 18, 44), (x + 18, 102)], fill=(72, 63, 52, 255), width=1.0)


# --- map region --------------------------------------------------------------
MAP_X0 = 56.0
MAP_Y0 = 198.0
MAP_W = 2088.0
SCALE = MAP_W / 3800.0
MAP_H = 900.0 * SCALE
MAP_Y1 = MAP_Y0 + MAP_H


def mx(wx: float) -> float:
    return MAP_X0 + wx * SCALE


def my(wy: float) -> float:
    return MAP_Y0 + wy * SCALE


def draw_district_panel(did, district):
    # district rect is [x0, y0, x1, y1] in world px
    rect = district["rect"]
    x0, y0 = mx(rect[0]), my(rect[1])
    x1, y1 = mx(rect[2]), my(rect[3])
    fill = DISTRICT_TINT[did]
    SHEET.rect(x0, y0, x1, y1, fill=fill)

    # grid every 200 world px
    gx = rect[0]
    while gx <= rect[2]:
        px = mx(gx)
        SHEET.line([(px, y0), (px, y1)], fill=(255, 255, 255, 9), width=1.0)
        gx += 200
    gy = 0
    while gy <= 900:
        py = my(gy)
        SHEET.line([(x0, py), (x1, py)], fill=(255, 255, 255, 9), width=1.0)
        gy += 200

    # watermark district title (fitted inside its own panel)
    label = district["name"].upper()
    f = fit_font("serif_b", 30, label, (x1 - x0) - 70)
    px_size = f.size / SS
    SHEET.text((x0 + x1) / 2.0, y1 - 18, label, "serif_b", px_size, (255, 255, 255, 17),
               anchor="mm", tracking=2.4)


def draw_lawns_campus():
    # soft lawn blobs around the quad
    blobs = [
        (120, 470, 150, 110), (600, 330, 110, 80), (760, 720, 160, 90),
        (1170, 260, 150, 110), (1180, 700, 130, 90), (250, 620, 120, 80),
        (950, 190, 130, 70), (840, 350, 86, 60),
    ]
    for cx, cy, rx, ry in blobs:
        SHEET.ellipse(mx(cx), my(cy), rx * SCALE, ry * SCALE, fill=(46, 58, 42, 66))
    # fountain plaza ring
    fcx, fcy = mx(700), my(430)
    SHEET.ellipse(fcx, fcy, 108 * SCALE, 84 * SCALE, fill=(215, 200, 168, 26),
                  outline=(201, 168, 106, 120), width=1.2)
    SHEET.ellipse(fcx, fcy, 92 * SCALE, 72 * SCALE, outline=(201, 168, 106, 70), width=1.0)
    # survey ring ticks
    for deg in range(0, 360, 30):
        a = math.radians(deg)
        SHEET.circle(fcx + math.cos(a) * 108 * SCALE, fcy + math.sin(a) * 84 * SCALE, 1.6,
                     fill=(232, 205, 142, 190))


def draw_courtyard_garden():
    # walled lawn rectangle (inside the 1200x900 district, offset 1400)
    for rect, alpha in (((1400 + 62, 62, 1076, 776), 0.35),):
        x, y, w, h = rect
        SHEET.rr(mx(x), my(y), mx(x + w), my(y + h), 8, fill=(52, 70, 53, int(255 * alpha)))
    # hedge line hints
    SHEET.rr(mx(1400 + 62), my(62), mx(1400 + 1138), my(88), 6, fill=(38, 56, 40, 220))
    SHEET.rr(mx(1400 + 62), my(812), mx(1400 + 1138), my(838), 6, fill=(38, 56, 40, 220))
    # central planter ring (world 2060,360)
    pcx, pcy = mx(2060), my(360)
    SHEET.ellipse(pcx, pcy, 86 * SCALE, 66 * SCALE, fill=(215, 200, 168, 20),
                  outline=(201, 168, 106, 110), width=1.2)
    # planned east gate lane (dashed)
    SHEET.dashed_line(mx(1400), my(450), mx(1400 + 80), my(450), fill=(201, 168, 106, 120),
                      width=1.2, dash=4, gap=4)
    # floating island / pond hint at south-east
    SHEET.ellipse(mx(1400 + 860), my(716), 150 * SCALE, 86 * SCALE, fill=(47, 76, 82, 120),
                  outline=(95, 163, 150, 90), width=1.2)


def draw_town_ground():
    # south promenade
    SHEET.rr(mx(2620), my(610), mx(3780), my(868), 8, fill=(38, 48, 38, 150))
    # main street cobbles (walkable y 400..600)
    SHEET.rr(mx(2620), my(400), mx(3780), my(600), 4, fill=STREET_FILL, outline=(96, 82, 64, 255), width=1.2)
    # cobble courses
    yw = 420
    row = 0
    while yw < 596:
        SHEET.line([(mx(2624), my(yw)), (mx(3776), my(yw))], fill=(255, 255, 255, 12), width=1.0)
        xw = 2636 + (30 if row % 2 else 0)
        while xw < 3770:
            SHEET.line([(mx(xw), my(yw)), (mx(xw), my(yw - 18))], fill=(255, 255, 255, 9), width=1.0)
            xw += 56
        yw += 20
        row += 1
    # dashed lane centre
    SHEET.dashed_line(mx(2636), my(500), mx(3770), my(500), fill=(232, 205, 142, 95), width=1.4, dash=8, gap=6)
    # kerb lines
    for yw in (404, 596):
        SHEET.line([(mx(2622), my(yw)), (mx(3778), my(yw))], fill=(201, 168, 106, 140), width=1.4)


def draw_trees_campus():
    trees = [(146, 168), (134, 408), (142, 742), (1086, 124), (1288, 168), (1262, 748),
             (1088, 718), (252, 702), (552, 748), (910, 140), (1220, 400), (470, 740)]
    for tx, ty in trees:
        cx, cy = mx(tx), my(ty)
        r = 7.0
        SHEET.circle(cx + 1.4, cy + 1.8, r, fill=(0, 0, 0, 80))
        SHEET.circle(cx, cy, r, fill=(55, 82, 55, 235), outline=(32, 50, 33, 255), width=1.0)
        SHEET.circle(cx - 2.0, cy - 2.2, r * 0.42, fill=(96, 128, 82, 200))
    # compass tree row outside library plot is intentionally left clear for J33


def draw_trees_courtyard():
    trees_local = [(120, 190), (300, 214), (940, 196), (210, 560), (1000, 556), (452, 518),
                   (200, 790), (530, 832), (860, 786), (1110, 826)]
    for lx, ly in trees_local:
        wx, wy = 1400 + lx, ly
        cx, cy = mx(wx), my(wy)
        r = 7.0
        SHEET.circle(cx + 1.4, cy + 1.8, r, fill=(0, 0, 0, 80))
        SHEET.circle(cx, cy, r, fill=(57, 88, 58, 235), outline=(32, 52, 34, 255), width=1.0)
        SHEET.circle(cx - 2.0, cy - 2.2, r * 0.42, fill=(104, 140, 88, 200))


def draw_trees_town():
    planned = [(2700, 700), (2980, 790), (3320, 780), (3620, 740), (3740, 660), (3130, 660),
               (3480, 830), (2820, 840)]
    for tx, ty in planned:
        cx, cy = mx(tx), my(ty)
        r = 7.0
        SHEET.circle(cx, cy, r, fill=(50, 74, 52, 200), outline=(90, 112, 78, 150), width=1.0)
        SHEET.circle(cx - 2.0, cy - 2.2, r * 0.42, fill=(92, 122, 82, 160))


def draw_plan_paths(plan):
    for district_id, paths in plan["world"]["plan_paths"].items():
        dim = plan["world"]["districts"][district_id]["status"] == "planned"
        for path in paths:
            pts = [(mx(x), my(y)) for x, y in path["points"]]
            # soft wide underlay
            SHEET.line(pts, fill=(222, 208, 176, 50 if dim else 62), width=10.0)
            SHEET.line(pts, fill=(228, 214, 182, 170 if dim else 210), width=1.7)
            # joints
            for px, py in pts[1:-1]:
                SHEET.circle(px, py, 2.2, fill=(232, 205, 142, 200))
    # dashed overlay on planned district paths
    town = plan["world"]["districts"]["town"]
    if town["status"] == "planned":
        for path in plan["world"]["plan_paths"]["town"]:
            pts = [(mx(x), my(y)) for x, y in path["points"]]
            SHEET.dashed_line(pts[0][0], pts[0][1], pts[-1][0], pts[-1][1], fill=(232, 205, 142, 150),
                              width=1.1, dash=4, gap=5)


def draw_seams(plan):
    x0, y0, x1, y1 = MAP_X0, MAP_Y0, MAP_X0 + MAP_W, MAP_Y1
    for gate in plan["world"]["seam_gates"]:
        gx = mx(gate["x"])
        oy0, oy1 = gate["opening_y"]
        planned = gate["status"] != "built"
        col = BRASS if not planned else MUTED
        # border walls above/below opening
        SHEET.line([(gx, y0), (gx, my(oy0))], fill=(214, 199, 170, 120), width=1.6)
        SHEET.line([(gx, my(oy1)), (gx, y1)], fill=(214, 199, 170, 120), width=1.6)
        if planned:
            SHEET.dashed_line(gx, my(oy0), gx, my(oy1), fill=(232, 205, 142, 140), width=1.3, dash=5, gap=5)
        # gate posts
        for gy in (my(oy0), my(oy1)):
            SHEET.rr(gx - 4, gy - 4, gx + 4, gy + 4, 2, fill=BRASS_HI if not planned else CARD,
                     outline=INK, width=1.0)
        # gate label
        label = "GATE" if not planned else "GATE · PLANNED"
        SHEET.pill(gx, y1 + 10, label, "sans_b", 8.5, INK if not planned else MUTED,
                   bg=BRASS if not planned else CARD_HI, pad_x=7, h=18, anchor="m",
                   outline=None if not planned else PANEL_LINE)

    # map outer frame
    SHEET.rr(x0, y0, x1, y1, 10, fill=None, outline=(214, 199, 170, 95), width=1.4)


def draw_building(b):
    fx, fy, fw, fh = b["footprint"]
    x0, y0, x1, y1 = mx(fx), my(fy), mx(fx + fw), my(fy + fh)
    status = b["exterior_status"]
    cx = (x0 + x1) / 2.0
    cy = (y0 + y1) / 2.0
    h = y1 - y0
    w = x1 - x0

    if status == "built":
        SHEET.rr(x0 + 2.2, y0 + 3.0, x1 + 2.2, y1 + 3.4, 4, fill=(0, 0, 0, 110))
        SHEET.rr(x0, y0, x1, y1, 4, fill=BLDG_FILL, outline=INK, width=1.6)
        roof_h = h * 0.34
        SHEET.rr(x0 + 1, y0 + 1, x1 - 1, y0 + roof_h, 3, fill=BLDG_ROOF)
        SHEET.line([(x0 + 8, y0 + roof_h), (x1 - 8, y0 + roof_h)], fill=(112, 96, 70, 210), width=1.1)
        # roof crest / chimney ticks
        SHEET.line([(cx - w * 0.18, y0 + roof_h * 0.5), (cx + w * 0.18, y0 + roof_h * 0.5)],
                   fill=(143, 124, 92, 200), width=2.0)
        # windows along the facade bottom
        win_gap = 16.0
        n = max(1, int((w - 26) // win_gap))
        for i in range(n):
            wx = x0 + (w - (n - 1) * win_gap) / 2.0 + i * win_gap
            if abs(wx - mx(b["door"][0])) < 12:
                continue
            SHEET.rr(wx - 2.6, y1 - 12.5, wx + 2.6, y1 - 4.0, 1.2, fill=(88, 73, 56, 210))
        name_fill = INK
        sub_fill = (92, 78, 58)
    else:
        SHEET.rr(x0, y0, x1, y1, 4, fill=(BLDG_DARK[0], BLDG_DARK[1], BLDG_DARK[2], 200))
        SHEET.dashed_rect(x0, y0, x1, y1, fill=BRASS if status == "reserved" else MUTED, width=1.5,
                          dash=5, gap=4)
        roof_h = h * 0.34
        SHEET.line([(x0 + 6, y0 + roof_h), (x1 - 6, y0 + roof_h)], fill=(140, 124, 96, 80), width=1.0)
        name_fill = CREAM if status == "reserved" else (206, 194, 172)
        sub_fill = BRASS if status == "reserved" else MUTED

    # name + sub label
    name = b["name"]
    if b["id"] == "detective_room":
        name = "Ivy Court Apartments"
    name_y = y0 + h * 0.58
    _text_fitted(cx, name_y, name, "serif_b", 13.5, w - 14, name_fill, anchor="mm")
    _text_fitted(cx, name_y + 14, b["sign"], "sans_b", 8.5, w - 12, sub_fill, anchor="mm", tracking=0.8)

    # door marker
    dx, dy = mx(b["door"][0]), my(b["door"][1])
    SHEET.poly([(dx, dy - 6.5), (dx + 6.5, dy), (dx, dy + 6.5), (dx - 6.5, dy)],
               fill=BRASS_HI, outline=INK, width=1.3)
    SHEET.circle(dx, dy, 1.8, fill=INK)
    # door caption under marker (on a small dark plate so it stays legible over paths)
    cap = "→ %s" % b["dest_id"] if b["dest_id"] != "detective_room" else "→ your room"
    coords = "%d,%d" % (b["door"][0], b["door"][1])
    cap_w = max(SHEET.text_w(cap, "sans_b", 8.5), SHEET.text_w(coords, "sans", 7.5)) + 8
    SHEET.rr(dx - cap_w / 2.0, dy + 8, dx + cap_w / 2.0, dy + 31, 4, fill=(20, 18, 16, 165))
    SHEET.text(dx, dy + 10, cap, "sans_b", 8.5, BRASS_HI if status == "built" else MUTED, anchor="ma")
    SHEET.text(dx, dy + 20.5, coords, "sans", 7.5,
               (196, 182, 156) if status == "built" else DIM, anchor="ma")


def _text_fitted(cx, cy, s, kind, max_size, max_w, fill, anchor="mm", tracking=0.0):
    f = fit_font(kind, max_size, s, max_w)
    px = f.size / SS
    SHEET.text(cx, cy, s, kind, px, fill, anchor=anchor, tracking=tracking)


def draw_spawn_markers(plan):
    for did, district in plan["world"]["districts"].items():
        sx, sy = district["spawn"]
        px, py = mx(sx), my(sy)
        SHEET.circle(px, py, 7.5, fill=(32, 92, 74, 140), outline=TEAL, width=1.6)
        SHEET.circle(px, py, 4.0, fill=(124, 214, 166, 255), outline=INK, width=1.0)
        SHEET.text(px + 11, py - 1, "SPAWN", "sans_b", 8.0, (160, 226, 190), anchor="lm",
                   tracking=1.0, shadow=True, shadow_off=(1.0, 1.0))
        SHEET.text(px + 11, py + 9, "%d,%d" % (sx, sy), "sans", 7.5, (190, 204, 188), anchor="lm",
                   shadow=True, shadow_off=(1.0, 1.0))


def draw_sparkle(cx, cy, r=7.5, fill=BRASS_HI):
    pts = []
    for i in range(8):
        a = -math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.36
        pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    SHEET.circle(cx, cy, r + 2.6, fill=(0, 0, 0, 70))
    SHEET.poly(pts, fill=fill, outline=INK, width=1.0)
    SHEET.circle(cx, cy, 1.4, fill=(255, 250, 224, 255))


def draw_search_points(plan):
    for sp in plan["exterior_search_points"]:
        px, py = mx(sp["pos"][0]), my(sp["pos"][1])
        draw_sparkle(px, py, 8.0)
        if sp["id"] == "campus_fountain":
            SHEET.text(px, py + 12, "FOUNTAIN", "sans_b", 8.5, BRASS_HI, anchor="ma", tracking=0.8)
            SHEET.text(px, py + 22, "campus_fountain", "sans", 7.5, CREAM_SOFT, anchor="ma")
        elif sp["id"] == "campus_bench":
            SHEET.text(px + 12, py - 6, "BENCH", "sans_b", 8.5, BRASS_HI, anchor="lm", tracking=0.8)
            SHEET.text(px + 12, py + 5, "campus_bench", "sans", 7.5, CREAM_SOFT, anchor="lm")
        elif sp["id"] == "courtyard_bench":
            SHEET.text(px, py - 25, "BENCH", "sans_b", 8.5, BRASS_HI, anchor="ma", tracking=0.8)
            SHEET.text(px, py - 15, "courtyard_bench", "sans", 7.5, CREAM_SOFT, anchor="ma")


def draw_compass_and_scale(plan):
    world = plan["world"]
    # north compass top-right inside map
    cx, cy = mx(3770), my(90)
    SHEET.circle(cx, cy, 22, fill=(20, 18, 16, 190), outline=(201, 168, 106, 170), width=1.2)
    SHEET.poly([(cx, cy - 17), (cx + 5.5, cy + 2), (cx, cy - 2), (cx - 5.5, cy + 2)],
               fill=BRASS_HI, outline=INK, width=0.8)
    SHEET.text(cx, cy - 31, "N", "serif_b", 11, BRASS_HI, anchor="mm")

    # bottom annotation line under map (inside the map card, y ~ 705)
    y = 716
    SHEET.text(56, y, "TARGET WORLD %d × %d px" % tuple(world["canvas_px"]), "sans_b", 10.5, CREAM,
               anchor="la", tracking=1.4)
    SHEET.text(250, y, "·   built now %d × %d   ·   viewport %d × %d @ zoom %.1f   ·   character %d px" % (
        world["current_canvas_px"][0], world["current_canvas_px"][1],
        world["viewport_px"][0], world["viewport_px"][1], world["camera_zoom"], world["character_px"]),
        "sans", 10.5, MUTED, anchor="la")

    # scale bar right
    bar_w = 600 * SCALE
    bx1 = 2144.0
    bx0 = bx1 - bar_w
    by = y + 2
    SHEET.line([(bx0, by + 11), (bx1, by + 11)], fill=CREAM, width=1.4)
    for i, wxv in enumerate((0, 200, 400, 600)):
        px = bx0 + wxv * SCALE
        SHEET.line([(px, by + 4), (px, by + 13)], fill=CREAM, width=1.4)
        SHEET.text(px, by + 15, str(wxv), "sans_b", 8.5, MUTED, anchor="ma")
    SHEET.text(bx0 - 8, by + 15, "world px", "sans", 8.5, DIM, anchor="ra")


def draw_district_headers(plan):
    y = 158
    for did, d in plan["world"]["districts"].items():
        x0 = mx(d["rect"][0]) + 6
        x1 = mx(d["rect"][2]) - 6
        num = {"campus": "01", "courtyard": "02", "town": "03"}[did]
        SHEET.text(x0, y, num, "serif_b", 15, BRASS, anchor="la")
        title = d["name"].upper()
        SHEET.text(x0 + 26, y + 2, title, "sans_b", 12.5, CREAM, anchor="la", tracking=1.6)
        status = d["status"]
        label = "BUILT" if status == "built" else "PLANNED"
        bg = TEAL_DEEP if status == "built" else CRIMSON_DEEP
        fg = (168, 224, 210) if status == "built" else (244, 196, 192)
        outline = TEAL if status == "built" else CRIMSON
        pw = SHEET.pill(x1, y, label, "sans_b", 8.5, fg, bg, pad_x=7, h=18, anchor="r", outline=outline)
        SHEET.text(x1 - pw - 10, y + 9, "x %d–%d" % (d["rect"][0], d["rect"][2]),
                   "sans", 9.5, MUTED, anchor="rm")


# --- lower-left panel: Crestwood Hall room graph ----------------------------
def room_status_color(status):
    if status == "cutaway":
        return TEAL, TEAL_BOX, (176, 226, 216), "✓"
    return (120, 108, 90), (43, 38, 33), (192, 180, 158), "○"


def draw_room_box(x, y, w, h, name, job, status, sub=None):
    border, fill, txt, mark = room_status_color(status)
    SHEET.rr(x, y, x + w, y + h, 6, fill=fill, outline=border, width=1.3)
    # status glyph dot
    SHEET.circle(x + 11, y + h / 2.0, 3.2, fill=border)
    if status == "cutaway":
        SHEET.circle(x + 11, y + h / 2.0, 1.5, fill=(225, 250, 244, 255))
    maxw = w - 44 if job else w - 26
    _text_fitted(x + 20 + maxw / 2.0, y + h / 2.0 - (3 if sub else 0), name, "sans_b", 12, maxw, txt,
                 anchor="mm")
    if sub:
        _text_fitted(x + 20 + maxw / 2.0, y + h / 2.0 + 10, sub, "sans", 8.5, maxw, (160, 150, 130),
                     anchor="mm")
    if job:
        SHEET.text(x + w - 8, y + h / 2.0, job, "sans_b", 8.0, (150, 140, 120), anchor="rm")


def draw_room_graph(plan):
    ch = plan["crestwood_hall"]
    rooms = ch["rooms"]
    X0 = 82.0
    SHEET.text(X0, 786, "CRESTWOOD HALL — INSIDE-OUT ROOM GRAPH", "serif_b", 22, CREAM, anchor="la")
    SHEET.text(X0, 816, "We started inside: 13 single-room spaces wired by real doors; the campus front door is the only link out.",
               "sans", 10.5, MUTED, anchor="la")

    # legend (top right of card)
    SHEET.circle(792, 800, 4.0, fill=TEAL)
    SHEET.text(801, 800, "cutaway built", "sans", 9.5, CREAM_SOFT, anchor="lm")
    SHEET.circle(890, 800, 4.0, fill=(120, 108, 90), outline=(160, 146, 122), width=1.0)
    SHEET.text(899, 800, "legacy scene", "sans", 9.5, MUTED, anchor="lm")

    # ---- ground floor geometry ----
    SHEET.text(X0, 842, "GROUND FLOOR", "sans_b", 10.5, BRASS, anchor="la", tracking=1.8)
    SHEET.line([(X0 + 110, 850), (X0 + 910, 850)], fill=(86, 75, 60, 190), width=1.0)

    row_y = 878.0
    row_h = 38.0
    # external campus
    SHEET.dashed_rect(X0, row_y, X0 + 88, row_y + row_h, fill=BRASS, width=1.4, dash=5, gap=3.5)
    SHEET.text(X0 + 44, row_y + row_h / 2.0 - 4, "CAMPUS", "sans_b", 10, BRASS_HI, anchor="mm", tracking=0.8)
    SHEET.text(X0 + 44, row_y + row_h / 2.0 + 8, "exterior", "sans", 8, MUTED, anchor="mm")

    lobby_x, lobby_w = X0 + 136, 122.0
    lobby_y, lobby_h = row_y - 6, row_h + 12
    draw_room_box(lobby_x, lobby_y, lobby_w, lobby_h, "Lobby", "J06", "cutaway", sub="front doors ↔ campus")
    # campus -> lobby edge
    SHEET.line([(X0 + 88, row_y + row_h / 2.0), (lobby_x, row_y + row_h / 2.0)], fill=BRASS, width=1.8)
    SHEET.poly([(lobby_x, row_y + row_h / 2.0), (lobby_x - 6, row_y + row_h / 2.0 - 3.6),
                (lobby_x - 6, row_y + row_h / 2.0 + 3.6)], fill=BRASS)
    SHEET.text((X0 + 88 + lobby_x) / 2.0, row_y - 4, "front door", "sans", 8.5, MUTED, anchor="ma")

    corr_x, corr_w = lobby_x + lobby_w + 34, 150.0
    corr_y, corr_h = row_y - 6, row_h + 12
    draw_room_box(corr_x, corr_y, corr_w, corr_h, "Corridor", "J06b", "cutaway", sub="ROOMS door")
    SHEET.line([(lobby_x + lobby_w, row_y + row_h / 2.0), (corr_x, row_y + row_h / 2.0)], fill=CREAM_SOFT, width=1.8)
    SHEET.poly([(corr_x, row_y + row_h / 2.0), (corr_x - 6, row_y + row_h / 2.0 - 3.6),
                (corr_x - 6, row_y + row_h / 2.0 + 3.6)], fill=CREAM_SOFT)
    SHEET.text((lobby_x + lobby_w + corr_x) / 2.0, row_y - 4, "ROOMS door", "sans", 8.5, MUTED, anchor="ma")

    # ground floor branches from corridor
    bus_x = corr_x + corr_w + 24
    room_x, room_w, room_h = bus_x + 18, 150.0, 28.0
    ground_rooms = [("common_room", "Common Room"), ("kitchen", "Kitchen"),
                    ("bathroom", "Bathroom"), ("bedroom_1", "Alex's Room")]
    ys = [834.0 + i * 34.0 for i in range(4)]
    mid_ys = [y + room_h / 2.0 for y in ys]
    SHEET.line([(corr_x + corr_w, row_y + row_h / 2.0), (bus_x, row_y + row_h / 2.0)], fill=BRASS, width=1.6)
    SHEET.line([(bus_x, mid_ys[0]), (bus_x, mid_ys[-1])], fill=BRASS, width=1.6)
    for (rid, rname), ry, my_ in zip(ground_rooms, ys, mid_ys):
        r = rooms[rid]
        SHEET.line([(bus_x, my_), (room_x, my_)], fill=BRASS, width=1.5)
        SHEET.circle(bus_x, my_, 2.2, fill=BRASS_HI)
        draw_room_box(room_x, ry, room_w, room_h, rname, r["job"], r["cutaway_status"])

    # stairs connector corridor -> landing
    stair_x = corr_x + corr_w / 2.0
    upper_title_y = 982.0
    SHEET.dashed_line(stair_x, corr_y + corr_h, stair_x, 1074.0, fill=BRASS_HI, width=1.8, dash=5, gap=4)
    SHEET.poly([(stair_x, 1074.0), (stair_x - 4.0, 1066.0), (stair_x + 4.0, 1066.0)], fill=BRASS_HI)
    SHEET.pill(stair_x - 10, 1034, "STAIRS ↑↓", "sans_b", 8.4, INK, BRASS,
               pad_x=7, h=18, anchor="r")
    SHEET.text(stair_x - 10, 1063, "DoorToLanding / ExitDoor hallway", "sans", 8.0, MUTED, anchor="rm")

    # ---- upper floor geometry ----
    SHEET.text(X0, upper_title_y, "UPPER FLOOR", "sans_b", 10.5, BRASS, anchor="la", tracking=1.8)
    SHEET.line([(X0 + 100, upper_title_y + 8), (X0 + 910, upper_title_y + 8)], fill=(86, 75, 60, 190), width=1.0)

    land_x, land_w = corr_x, 150.0
    land_y, land_h = 1076.0, 50.0
    draw_room_box(land_x, land_y, land_w, land_h, "Upper Landing", "J06c", "cutaway", sub="stairs ↔ corridor")
    up_bus_x = bus_x
    up_room_x, up_room_w, up_room_h = room_x, room_w, 28.0
    upper_list = [("bedroom_2", "Jordan's Room"), ("bedroom_3", "Sam's Room"),
                  ("bedroom_4", "Riley's Room"), ("bedroom_5", "Morgan's Room"),
                  ("bedroom_6", "Casey's Room"), ("daniel_room", "Daniel's Room")]
    uys = [1000.0 + i * 34.0 for i in range(6)]
    umid = [y + up_room_h / 2.0 for y in uys]
    lane_y = land_y + land_h / 2.0
    SHEET.line([(land_x + land_w, lane_y), (up_bus_x, lane_y)], fill=BRASS, width=1.6)
    SHEET.line([(up_bus_x, umid[0]), (up_bus_x, umid[-1])], fill=BRASS, width=1.6)
    for (rid, rname), ry, my_ in zip(upper_list, uys, umid):
        r = rooms[rid]
        SHEET.line([(up_bus_x, my_), (up_room_x, my_)], fill=BRASS, width=1.5)
        SHEET.circle(up_bus_x, my_, 2.2, fill=BRASS_HI)
        draw_room_box(up_room_x, ry, up_room_w, up_room_h, rname, r["job"], r["cutaway_status"])

    # footer note inside card
    foot_y = 1242
    built = sum(1 for r in rooms.values() if r.get("cutaway_status") == "cutaway")
    SHEET.line([(X0, foot_y - 12), (986, foot_y - 12)], fill=(72, 63, 52, 255), width=1.0)
    SHEET.text(X0, foot_y, "%d / %d rooms are full 3D cutaways (teal)." % (built, len(rooms)), "sans_b", 10, CREAM_SOFT)
    SHEET.text(X0 + 240, foot_y, "Every edge is a real door in the game — no invisible travel triggers.",
               "sans", 10, MUTED)


# --- lower-right panel: place registry table ---------------------------------
def draw_registry(plan):
    X0, X1 = 1060.0, 2118.0
    SHEET.text(X0, 786, "PLACE REGISTRY — WHERE EVERY PLACE LIVES", "serif_b", 22, CREAM, anchor="la")
    SHEET.text(X0, 816, "Ten places, one coordinate space: every front door sits on a walkable path and maps back to its interior.",
               "sans", 10.5, MUTED, anchor="la")

    cols = [
        ("#", X0 + 2),
        ("PLACE", X0 + 40),
        ("DISTRICT", X0 + 342),
        ("DOOR px", X0 + 462),
        ("INTERIOR", X0 + 566),
        ("JOB", X0 + 800),
        ("STATUS", X0 + 1022),
    ]
    hy = 852
    for label, x in cols:
        SHEET.text(x, hy, label, "sans_b", 8.8, BRASS, anchor="la", tracking=1.4)
    SHEET.line([(X0, hy + 16), (X1, hy + 16)], fill=(96, 84, 66, 220), width=1.1)

    rows = []
    order = ["lobby", "university", "library", "server_room", "police_station",
             "hospital", "bar", "detective_room"]
    by_id = {b["id"]: b for b in plan["buildings"]}
    status_pill = {
        ("in_progress",): ("IN PROGRESS", TEAL_DEEP, (168, 224, 210), TEAL),
        ("built", "legacy"): ("EXT BUILT · LEGACY", TEAL_DEEP, (168, 224, 210), TEAL),
        ("reserved", "legacy"): ("PLOT RESERVED", (72, 58, 32), BRASS_HI, BRASS),
        ("planned", "legacy"): ("PLANNED", CRIMSON_DEEP, (244, 196, 192), CRIMSON),
    }
    ch = plan["crestwood_hall"]
    cut = sum(1 for r in ch["rooms"].values() if r.get("cutaway_status") == "cutaway")
    for idx, bid in enumerate(order, start=1):
        b = by_id[bid]
        district = plan["world"]["districts"][b["district"]]["name"]
        district_short = {"campus": "Campus", "town": "Old Town"}.get(b["district"], district)
        if bid == "lobby":
            interior = "room graph · %d floors · %d/%d cutaway" % (len(ch["floors"]), cut, len(ch["rooms"]))
        else:
            interior = "single cutaway · %s" % b["sign"].title()
        st_key = ("in_progress",) if b["interior_status"] == "in_progress" else (b["exterior_status"], b["interior_status"])
        pill = status_pill.get(st_key, (b["exterior_status"].upper(), CARD_HI, MUTED, PANEL_LINE))
        rows.append((idx, b["name"] if bid != "detective_room" else "Ivy Court — Your Room", district_short,
                     "%d, %d" % (b["door"][0], b["door"][1]), interior, b["job"], pill))
    # courtyard garden row
    rows.append((len(rows) + 1, "Walled Courtyard", "Courtyard", "gate 1400, 450",
                 "walled garden · bench + sparkle", "J18", ("BUILT", TEAL_DEEP, (168, 224, 210), TEAL)))

    ry = 878.0
    rh = 40.0
    for i, (idx, place, district, door, interior, job, pill) in enumerate(rows):
        y = ry + i * rh
        if i % 2 == 1:
            SHEET.rr(X0 - 8, y - 3, X1 + 8, y + rh - 4, 5, fill=(255, 255, 255, 7))
        SHEET.text(cols[0][1], y + 17, "%02d" % idx, "serif_b", 14, BRASS, anchor="lm")
        _text_fitted(cols[1][1] + 92, y + 17, place, "sans_b", 12.5, 200, CREAM, anchor="mm")
        SHEET.text(cols[2][1], y + 17, district.upper(), "cond_b", 10.5, MUTED, anchor="lm", tracking=0.8)
        SHEET.text(cols[3][1], y + 17, door, "sans", 11, CREAM_SOFT, anchor="lm")
        _text_fitted(cols[4][1] + 110, y + 17, interior, "sans", 10.5, 224, (188, 176, 155), anchor="mm")
        SHEET.text(cols[5][1], y + 17, job, "sans_b", 10.5, BRASS_HI if pill[0] != "PLANNED" else MUTED,
                   anchor="lm")
        SHEET.pill(cols[6][1], y + 17 - 10, pill[0], "sans_b", 8.2, pill[2], pill[1], pad_x=7, h=20,
                   anchor="l", outline=pill[3], tracking=0.6)
        if i < len(rows) - 1:
            SHEET.line([(X0, y + rh - 5), (X1, y + rh - 5)], fill=(60, 53, 44, 140), width=1.0)

    foot_y = 1250
    SHEET.line([(X0, foot_y - 12), (X1, foot_y - 12)], fill=(72, 63, 52, 255), width=1.0)
    SHEET.text(X0, foot_y, "Built = painted + portal now", "sans_b", 9.5, TEAL)
    SHEET.text(X0 + 174, foot_y, "·   Reserved = plot drawn on campus plan (J33)   ·   Planned = Old Town extension (J34)",
               "sans", 9.5, MUTED)


def draw_footer(plan):
    y = 1296
    SHEET.line([(56, 1280), (2144, 1280)], fill=(60, 53, 44, 200), width=1.0)
    items = [
        ("diamond", "doorstep portal / doorstep px"),
        ("sparkle", "search point + glint"),
        ("spawn", "area spawn"),
        ("dashed", "reserved / planned plot"),
        ("gate", "walkable seam gate"),
    ]
    x = 60.0
    for kind, label in items:
        if kind == "diamond":
            SHEET.poly([(x, y - 5), (x + 5, y), (x, y + 5), (x - 5, y)], fill=BRASS_HI, outline=INK, width=1.0)
        elif kind == "sparkle":
            draw_sparkle(x, y, 5.5, BRASS_HI)
        elif kind == "spawn":
            SHEET.circle(x, y, 5.5, fill=TEAL_DEEP, outline=TEAL, width=1.4)
            SHEET.circle(x, y, 2.6, fill=(124, 214, 166, 255))
        elif kind == "dashed":
            SHEET.dashed_rect(x - 7, y - 5, x + 7, y + 5, fill=BRASS, width=1.2, dash=3, gap=2.5)
        else:
            SHEET.rr(x - 2.5, y - 7, x + 2.5, y - 1, 1, fill=BRASS_HI)
            SHEET.rr(x - 2.5, y + 1, x + 2.5, y + 7, 1, fill=BRASS_HI)
        SHEET.text(x + 12, y, label, "sans", 10, MUTED, anchor="lm")
        x += 20 + SHEET.text_w(label, "sans", 10) + 22
    SHEET.text(2144, y, "source: docs/world-map-plan.json  ·  render: tools/make_world_map_plan.py  ·  gate: test_world_map_plan",
               "sans", 9.5, DIM, anchor="rm")
    SHEET.text(56, 1320, "PROJECT CHIMERA", "sans_b", 8.5, DIM, anchor="la", tracking=2.0)
    SHEET.text(2144, 1320, "INSIDE-OUT: ROOMS → FLOORS → BUILDINGS → DISTRICTS", "sans_b", 8.5, DIM,
               anchor="ra", tracking=2.0)


# --- post-processing ---------------------------------------------------------
def finish(img: Image.Image) -> Image.Image:
    rgb = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    h, w, _ = rgb.shape
    # soft vignette
    yy, xx = np.mgrid[0:h, 0:w]
    nx = (xx - w / 2.0) / (w / 2.0)
    ny = (yy - h / 2.0) / (h / 2.0)
    vig = 1.0 - 0.20 * np.clip(nx * nx * 0.75 + ny * ny * 0.75, 0.0, 1.0)
    rgb *= vig[..., None]
    # subtle paper grain
    rng = np.random.default_rng(7)
    grain = rng.normal(0.0, 0.012, (h, w, 1)).astype(np.float32)
    rgb = np.clip(rgb + grain, 0.0, 1.0)
    return Image.fromarray((rgb * 255.0 + 0.5).astype(np.uint8), "RGB")


def main() -> None:
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    assert (SHEET.w, SHEET.h) == (plan["diagram"]["width"], plan["diagram"]["height"]), "diagram size mismatch"

    draw_background_and_cards()
    draw_header(plan)

    # map layers
    draw_lawns_campus()
    draw_courtyard_garden()
    draw_town_ground()
    for did in ("campus", "courtyard", "town"):
        draw_district_panel(did, plan["world"]["districts"][did])
    draw_trees_campus()
    draw_trees_courtyard()
    draw_trees_town()
    draw_plan_paths(plan)
    draw_seams(plan)
    for b in plan["buildings"]:
        draw_building(b)
    draw_search_points(plan)
    draw_spawn_markers(plan)
    draw_district_headers(plan)
    draw_compass_and_scale(plan)

    draw_room_graph(plan)
    draw_registry(plan)
    draw_footer(plan)

    # downsample
    out = SHEET.img.resize((SHEET.w, SHEET.h), Image.Resampling.LANCZOS)
    out = finish(out)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT_PATH, "PNG", optimize=True)
    print("wrote %s (%dx%d)" % (OUT_PATH, out.width, out.height))


if __name__ == "__main__":
    main()
