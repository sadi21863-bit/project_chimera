"""Generate the NLT-style Crestwood Hall floor-plan dashboard plate (J19).

Reads docs/crestwood_layout.json and renders a parchment-on-charcoal survey
plate with room furniture, door swings, a teal corridor spine, a stylised
stair / upper-landing block and a front-entrance forecourt.

Palette: charcoal #1a1816, cream #ded4bc, brass #c4a460, crimson #8f3b3f,
teal #4e7470.  Output: godot/assets/2d/ui/crestwood_floor_plan.png (1400x800).

Geometry contract shared with godot/scenes/ui/travel_map_v2.gd:
    x_px = 156 + x_m * 34
    y_px = 112 + (18 - y_m) * 34       (north up, front entrance south)
Layout scale: 34 logical px per metre, supersampled 2x for clean linework.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
LAYOUT_PATH = ROOT / "docs" / "crestwood_layout.json"
OUT_PATH = ROOT / "godot" / "assets" / "2d" / "ui" / "crestwood_floor_plan.png"

W, H = 1400, 800
SS = 2  # supersampling factor -> 2800x1600 working canvas

# --- shared geometry contract -------------------------------------------------
OX, OY = 156.0, 112.0
PPM = 34.0
BUILDING_M = (32.0, 18.0)


def X(xm: float) -> float:
    return OX + xm * PPM


def Y(ym: float) -> float:
    return OY + (BUILDING_M[1] - ym) * PPM


# --- palette ---------------------------------------------------------------
BG = (26, 24, 22)            # #1a1816 charcoal
CREAM = (222, 212, 188)      # #ded4bc
CREAM_HI = (244, 237, 218)
BRASS = (196, 164, 96)       # #c4a460
BRASS_HI = (228, 200, 134)
BRASS_DARK = (126, 102, 58)
CRIMSON = (143, 59, 63)      # #8f3b3f
CRIMSON_HI = (188, 92, 92)
TEAL = (78, 116, 112)        # #4e7470
TEAL_DEEP = (52, 82, 79)
TEAL_HI = (120, 152, 144)
INK = (40, 33, 27)
INK_SOFT = (98, 83, 65)
WALL = (46, 40, 33)
WALL_HATCH = (66, 57, 46)

CORRIDOR = (61, 91, 87)
STAIRS = (70, 101, 96)
LOBBY = (234, 225, 203)
COMMON = (225, 213, 184)
KITCHEN = (187, 197, 181)
BATH = (174, 184, 167)
ROOM_A = (217, 203, 174)
ROOM_B = (210, 196, 166)
DANIEL = (205, 188, 157)


def mix(c1, c2, t: float):
    return tuple(int(round(c1[i] * (1.0 - t) + c2[i] * t)) for i in range(3))


def rgba(c, a: int = 255):
    return (c[0], c[1], c[2], a)


# --- fonts -----------------------------------------------------------------
FONT_CANDIDATES = {
    "serif_b": ["C:/Windows/Fonts/georgiab.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"],
    "serif": ["C:/Windows/Fonts/georgia.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"],
    "sans_b": ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/trebucbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "sans": ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/trebuc.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    "cond_b": ["C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
}
_font_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font(kind: str, size: float):
    px = max(1, int(round(size * SS)))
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
    """Width in logical px."""
    if not s:
        return 0.0
    if tracking == 0.0:
        return f.getlength(s) / SS
    return sum(f.getlength(ch) for ch in s) / SS + tracking * (len(s) - 1)


def fit_font(kind: str, size: float, s: str, max_w: float, tracking: float = 0.0):
    cur = float(size)
    while cur > 9.0:
        f = font(kind, cur)
        if text_w(s, f, tracking) <= max_w:
            return f
        cur -= 0.5
    return font(kind, 9.0)


# --- drawing wrapper (logical coordinates) ---------------------------------
class Canvas:
    def __init__(self, img: Image.Image):
        self.img = img
        self.d = ImageDraw.Draw(img, "RGBA")

    def _w(self, width: float) -> int:
        return max(1, int(round(width * SS)))

    def rect(self, x0, y0, x1, y1, fill=None, outline=None, width=1.0):
        self.d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=fill, outline=outline, width=self._w(width))

    def rrect(self, x0, y0, x1, y1, fill=None, outline=None, width=1.0, radius=3.0):
        self.d.rounded_rectangle(
            [x0 * SS, y0 * SS, x1 * SS, y1 * SS],
            radius=max(0.0, radius * SS),
            fill=fill, outline=outline, width=self._w(width),
        )

    def line(self, x0, y0, x1, y1, fill, width=1.0):
        self.d.line([(x0 * SS, y0 * SS), (x1 * SS, y1 * SS)], fill=fill, width=self._w(width))

    def dashed(self, x0, y0, x1, y1, fill, width=1.0, dash=5.0, gap=4.0):
        dx, dy = x1 - x0, y1 - y0
        length = (dx * dx + dy * dy) ** 0.5
        if length <= 0.0:
            return
        ux, uy = dx / length, dy / length
        pos = 0.0
        while pos < length:
            end = min(length, pos + dash)
            self.line(x0 + ux * pos, y0 + uy * pos, x0 + ux * end, y0 + uy * end, fill, width)
            pos += dash + gap

    def circle(self, cx, cy, r, fill=None, outline=None, width=1.0):
        self.d.ellipse(
            [(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS],
            fill=fill, outline=outline, width=self._w(width),
        )

    def ellipse(self, cx, cy, rx, ry, fill=None, outline=None, width=1.0):
        self.d.ellipse(
            [(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS],
            fill=fill, outline=outline, width=self._w(width),
        )

    def arc(self, cx, cy, r, start, end, fill, width=1.0):
        self.d.arc(
            [(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS],
            start=start, end=end, fill=fill, width=self._w(width),
        )

    def poly(self, pts, fill=None, outline=None):
        self.d.polygon([(x * SS, y * SS) for x, y in pts], fill=fill, outline=outline)

    def text(self, x, y, s, f, fill, anchor="la", shadow=None, shadow_off=(1.6, 1.6)):
        if shadow is not None:
            self.d.text(((x + shadow_off[0]) * SS, (y + shadow_off[1]) * SS), s, font=f, fill=shadow, anchor=anchor)
        self.d.text((x * SS, y * SS), s, font=f, fill=fill, anchor=anchor)

    def tracked(self, x, y, s, f, fill, tracking=1.5, align="left", shadow=None, shadow_off=(1.5, 1.5)):
        total = text_w(s, f, tracking)
        cx = x - total if align == "right" else (x - total * 0.5 if align == "center" else x)
        for ch in s:
            if shadow is not None:
                self.d.text(((cx + shadow_off[0]) * SS, (y + shadow_off[1]) * SS), ch, font=f, fill=shadow, anchor="la")
            self.d.text((cx * SS, y * SS), ch, font=f, fill=fill, anchor="la")
            cx += f.getlength(ch) / SS + tracking
        return total


# ---------------------------------------------------------------------------
# Background: warm vignette + paper grain + blueprint grid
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
    # gentle corner darkening
    vig = np.clip(dist - 0.55, 0.0, 1.0)
    base *= (1.0 - vig[..., None] * 0.45)
    rng = np.random.default_rng(1904)
    grain = rng.normal(0.0, 2.0, size=(H * SS, W * SS, 1)).astype(np.float32)
    base = np.clip(base + grain, 0, 255).astype(np.uint8)
    alpha = np.full((H * SS, W * SS, 1), 255, dtype=np.uint8)
    return Image.fromarray(np.concatenate([base, alpha], axis=2), "RGBA")


def draw_blueprint_grid(c: Canvas) -> None:
    x_lo, x_hi, y_lo, y_hi = 24.0, W - 24.0, 24.0, H - 24.0
    minor = mix(BG, BRASS, 0.055)
    major = mix(BG, BRASS, 0.11)
    # vertical lines aligned to the building origin every metre
    k = -5
    while X(k) <= x_hi:
        gx = X(k)
        if gx >= x_lo:
            c.line(gx, y_lo, gx, y_hi, major if k % 5 == 0 else minor, 1.0)
        k += 1
    k = -3
    while Y(k) <= y_hi:
        gy = Y(k)
        if gy >= y_lo:
            c.line(x_lo, gy, x_hi, gy, major if k % 5 == 0 else minor, 1.0)
        k += 1
    # small registration crosses at major intersections in the margins
    cross = mix(BG, BRASS, 0.38)
    for gx in (OX, X(10), X(20), X(30)):
        for gy in (Y(18), Y(12), Y(6), Y(0)):
            if x_lo + 6 < gx < x_hi - 6 and y_lo + 6 < gy < y_hi - 6:
                pass  # grid is visible through the plan; no crosses needed inside
    for gx in (54.0, W - 54.0):
        for gy in (58.0, H - 58.0):
            c.line(gx - 5, gy, gx + 5, gy, cross, 1.2)
            c.line(gx, gy - 5, gx, gy + 5, cross, 1.2)


# ---------------------------------------------------------------------------
# Frame, header, compass, footer
# ---------------------------------------------------------------------------
def draw_frame(c: Canvas) -> None:
    outer = mix(BG, BRASS, 0.62)
    inner = mix(BG, BRASS, 0.28)
    c.rect(14, 14, W - 14, H - 14, outline=outer, width=1.6)
    c.rect(22, 22, W - 22, H - 22, outline=inner, width=1.0)
    # brass corner brackets
    arm = 34.0
    for cx, cy, sx, sy in ((22, 22, 1, 1), (W - 22, 22, -1, 1), (22, H - 22, 1, -1), (W - 22, H - 22, -1, -1)):
        c.line(cx, cy, cx + sx * arm, cy, BRASS, 2.4)
        c.line(cx, cy, cx, cy + sy * arm, BRASS, 2.4)
        c.poly([(cx + sx * 8, cy + sy * 8), (cx + sx * 12, cy + sy * 4), (cx + sx * 16, cy + sy * 8), (cx + sx * 12, cy + sy * 12)], fill=BRASS_HI)
    # midpoint ticks
    for mx in (W * 0.5,):
        c.line(mx - 16, 14, mx + 16, 14, BRASS, 2.0)
        c.line(mx - 16, H - 14, mx + 16, H - 14, BRASS, 2.0)
    for my in (H * 0.5,):
        c.line(14, my - 16, 14, my + 16, BRASS, 2.0)
        c.line(W - 14, my - 16, W - 14, my + 16, BRASS, 2.0)


def draw_compass(c: Canvas, cx: float, cy: float, r: float) -> None:
    c.circle(cx, cy, r + 2.5, fill=rgba(mix(BG, BRASS, 0.05)), outline=rgba(BRASS, 190), width=1.2)
    c.circle(cx, cy, r - 5.0, outline=rgba(mix(BG, BRASS, 0.40), 210), width=1.0)
    # 8-point star: minor points first
    for ang in range(45, 360, 90):
        a = np.deg2rad(ang)
        tip = (cx + np.cos(a) * (r - 7), cy + np.sin(a) * (r - 7))
        l = (cx + np.cos(a - 0.55) * 5.5, cy + np.sin(a - 0.55) * 5.5)
        rr = (cx + np.cos(a + 0.55) * 5.5, cy + np.sin(a + 0.55) * 5.5)
        c.poly([tip, l, rr], fill=rgba(mix(BRASS, BG, 0.30)))
    # cardinal points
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
    # overline
    f_over = font("sans_b", 10.5)
    c.tracked(48, 30, "NLT FIELD ARCHIVE  ·  CRESTWOOD SURVEY  ·  PLATE 01", f_over, BRASS, tracking=2.3)
    # title
    title_f = font("serif_b", 42)
    c.text(46, 42, "Crestwood Hall", title_f, CREAM, shadow=rgba((0, 0, 0), 150))
    # subtitle
    sub_f = font("sans_b", 11)
    c.tracked(50, 92, "GROUND FLOOR PLAN  ·  32 × 18 M  ·  13 SPACES  ·  NORTH UP", sub_f, mix(CREAM, BRASS, 0.55), tracking=2.0)
    # title underline flourish
    c.line(48, 108, 430, 108, rgba(mix(BG, BRASS, 0.55), 200), 1.2)
    c.poly([(436, 108), (442, 104.5), (448, 108), (442, 111.5)], fill=BRASS)
    # sheet meta block (right, before compass)
    f_meta = font("sans_b", 11.5)
    f_meta2 = font("sans_b", 10)
    c.tracked(1258, 48, "SHEET 01  ·  GROUND FLOOR", f_meta, CREAM, tracking=2.0, align="right")
    c.tracked(1258, 67, "RESIDENCE WING  ·  OPEN-WORLD MAP", f_meta2, mix(CREAM, BG, 0.42), tracking=1.7, align="right")
    c.line(1258 - 208, 84, 1258, 84, rgba(mix(BG, BRASS, 0.5), 190), 1.0)
    draw_compass(c, 1314, 64, 23)


def draw_footer(c: Canvas) -> None:
    f_leg = font("sans_b", 10.5)
    col = mix(CREAM, BG, 0.22)
    y_text = 758.0
    y_mid = y_text + 6.5
    x = 48.0

    def swatch_room(x0):
        c.rect(x0, y_mid - 6, x0 + 12, y_mid + 6, fill=ROOM_A, outline=INK, width=1.0)

    def swatch_shared(x0):
        c.rect(x0, y_mid - 6, x0 + 12, y_mid + 6, fill=TEAL, outline=INK, width=1.0)

    def swatch_door(x0):
        c.line(x0, y_mid, x0 + 20, y_mid, BRASS_HI, 3.0)
        c.line(x0 + 2, y_mid - 4, x0 + 2, y_mid + 4, INK, 1.2)
        c.line(x0 + 18, y_mid - 4, x0 + 18, y_mid + 4, INK, 1.2)

    def swatch_stair(x0):
        c.rect(x0, y_mid - 6, x0 + 12, y_mid + 6, fill=STAIRS, outline=mix(BG, BRASS, 0.5), width=1.0)
        for k in range(1, 4):
            c.line(x0 + 1, y_mid - 6 + k * 3, x0 + 11, y_mid - 6 + k * 3, rgba(CREAM, 190), 0.9)

    def swatch_crimson(x0):
        c.rect(x0, y_mid - 6, x0 + 12, y_mid + 6, fill=CRIMSON, outline=BRASS, width=1.0)

    items = [
        (swatch_room, 12, "ROOM"),
        (swatch_shared, 12, "SHARED SPACE"),
        (swatch_door, 20, "DOORWAY"),
        (swatch_stair, 12, "STAIR / UPPER LANDING"),
        (swatch_crimson, 12, "ENTRANCE"),
    ]
    for fn, sw_w, label in items:
        fn(x)
        c.tracked(x + sw_w + 9, y_text, label, f_leg, col, tracking=1.5)
        x += sw_w + 9 + text_w(label, f_leg, 1.5) + 30.0

    # scale bar: 5 m = 170 px at 34 px/m
    bar_x1 = 1322.0
    bar_x0 = bar_x1 - 5 * PPM
    bar_y0, bar_y1 = 763.0, 769.5
    f_small = font("sans_b", 9.5)
    c.tracked(bar_x0, 750, "0", f_small, col, tracking=1.0)
    c.tracked(bar_x1, 750, "5 M", f_small, col, tracking=1.0, align="right")
    c.tracked(bar_x0 - 44, 750, "SCALE", f_small, mix(CREAM, BG, 0.45), tracking=1.4)
    for k in range(5):
        seg_col = BRASS if k % 2 == 0 else mix(BRASS, BG, 0.55)
        c.rect(bar_x0 + k * PPM, bar_y0, bar_x0 + (k + 1) * PPM, bar_y1, fill=seg_col)
    c.rect(bar_x0, bar_y0, bar_x1, bar_y1, outline=mix(BRASS, BG, 0.15), width=1.0)
    for k in range(6):
        tx = bar_x0 + k * PPM
        c.line(tx, bar_y1, tx, bar_y1 + (4 if k % 5 == 0 else 2.5), col, 1.0)


# ---------------------------------------------------------------------------
# Building shell, rooms, furniture, doors, labels
# ---------------------------------------------------------------------------
def draw_shell(c: Canvas, img: Image.Image, rooms: dict) -> None:
    # soft glow + drop shadow beneath the footprint
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gc = ImageDraw.Draw(glow)
    pad = 22 * SS
    gc.rounded_rectangle([OX * SS - pad, OY * SS - pad, X(32) * SS + pad, Y(0) * SS + pad], radius=14 * SS, fill=rgba(BRASS, 34))
    glow = glow.filter(ImageFilter.GaussianBlur(11 * SS))
    img.alpha_composite(glow)

    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sp = 6 * SS
    sd.rounded_rectangle([OX * SS - sp + 2 * SS, OY * SS - sp + 9 * SS, X(32) * SS + sp + 2 * SS, Y(0) * SS + sp + 9 * SS], radius=10 * SS, fill=(0, 0, 0, 170))
    shadow = shadow.filter(ImageFilter.GaussianBlur(7 * SS))
    img.alpha_composite(shadow)

    # outer wall band
    c.rect(OX, OY, X(32), Y(0), fill=WALL)
    # diagonal wall hatching (clipped to the 0.8 m perimeter ring)
    inner = (X(0.8), Y(17.2), X(31.2), Y(0.8))
    hatch = Image.new("RGBA", img.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(hatch)
    for k in range(-40, 120):
        off = k * 9 * SS
        hd.line([(OX * SS + off, OY * SS), (OX * SS + off - (Y(0) - OY) * SS, Y(0) * SS)], fill=rgba(WALL_HATCH, 180), width=SS)
    # mask out the interior so hatch stays on the ring only
    mask = Image.new("L", img.size, 255)
    md = ImageDraw.Draw(mask)
    md.rectangle([inner[0] * SS, inner[1] * SS, inner[2] * SS, inner[3] * SS], fill=0)
    hatch.putalpha(Image.composite(hatch.getchannel("A"), Image.new("L", img.size, 0), mask))
    img.alpha_composite(hatch)

    # interior rooms + corridor fills
    room_fill = {
        "daniel": DANIEL, "alex": ROOM_A, "jordan": ROOM_B, "lobby": LOBBY, "sam": ROOM_B,
        "riley": ROOM_A, "casey": ROOM_B, "kitchen": KITCHEN, "common": COMMON,
        "bathroom": BATH, "morgan": ROOM_A, "stairs": STAIRS,
    }
    for rid, r in rooms.items():
        x0, y0, x1, y1 = X(r["x0"]), Y(r["y1"]), X(r["x1"]), Y(r["y0"])
        c.rect(x0, y0, x1, y1, fill=room_fill.get(rid, ROOM_A))
    c.rect(X(0.8), Y(10.0), X(31.2), Y(7.5), fill=CORRIDOR)

    # outer framing lines (cream + brass)
    c.rect(OX, OY, X(32), Y(0), outline=mix(BG, BRASS, 0.35), width=4.5)
    c.rect(OX, OY, X(32), Y(0), outline=CREAM, width=2.2)
    c.rect(OX + 4.5, OY + 4.5, X(32) - 4.5, Y(0) - 4.5, outline=rgba(mix(CREAM, BRASS, 0.5), 160), width=1.0)


def draw_floor_texture(c: Canvas, rooms: dict) -> None:
    """Subtle metre grid clipped to each interior room, plus tile/plank motifs."""
    grid_col = rgba(INK, 26)
    for rid, r in rooms.items():
        x0, y0, x1, y1 = X(r["x0"]), Y(r["y1"]), X(r["x1"]), Y(r["y0"])
        if rid in ("stairs",):
            continue
        gx = OX + np.ceil((x0 - OX) / PPM) * PPM
        while gx < x1 - 1.0:
            if gx > x0 + 1.0:
                c.line(gx, y0 + 1, gx, y1 - 1, grid_col, 0.9)
            gx += PPM
        gy = OY + np.ceil((y0 - OY) / PPM) * PPM
        while gy < y1 - 1.0:
            if gy > y0 + 1.0:
                c.line(x0 + 1, gy, x1 - 1, gy, grid_col, 0.9)
            gy += PPM

    # corridor plank seams
    plank = rgba(mix(CORRIDOR, CREAM, 0.75), 20)
    y = Y(10.0) + 14.0
    while y < Y(7.5) - 6.0:
        c.line(X(0.8) + 2, y, X(31.2) - 2, y, plank, 0.9)
        y += 14.0
    # lobby checker tiles
    r = rooms["lobby"]
    lx0, ly0, lx1, ly1 = X(r["x0"]), Y(r["y1"]), X(r["x1"]), Y(r["y0"])
    tile = 18.0
    rows = int((ly1 - ly0) / tile) + 2
    cols = int((lx1 - lx0) / tile) + 2
    tint = rgba(mix(LOBBY, TEAL, 0.35), 26)
    for j in range(rows):
        for i in range(cols):
            if (i + j) % 2 == 0:
                continue
            tx0 = max(lx0, lx0 + i * tile)
            ty0 = max(ly0, ly0 + j * tile)
            tx1 = min(lx1, lx0 + (i + 1) * tile)
            ty1 = min(ly1, ly0 + (j + 1) * tile)
            if tx1 - tx0 > 1 and ty1 - ty0 > 1:
                c.rect(tx0, ty0, tx1, ty1, fill=tint)
    # bathroom small tiles
    r = rooms["bathroom"]
    bx0, by0, bx1, by1 = X(r["x0"]), Y(r["y1"]), X(r["x1"]), Y(r["y0"])
    tcol = rgba(mix(BATH, INK, 0.45), 44)
    tx = bx0 + 12.0
    while tx < bx1 - 2:
        c.line(tx, by0 + 2, tx, by1 - 2, tcol, 0.8)
        tx += 12.0
    ty = by0 + 12.0
    while ty < by1 - 2:
        c.line(bx0 + 2, ty, bx1 - 2, ty, tcol, 0.8)
        ty += 12.0
    # kitchen tiled splash band look: subtle unglazed squares
    r = rooms["kitchen"]
    kx0, ky0, kx1, ky1 = X(r["x0"]), Y(r["y1"]), X(r["x1"]), Y(r["y0"])
    kt = rgba(mix(KITCHEN, INK, 0.45), 26)
    tx = kx0 + 16.0
    while tx < kx1 - 2:
        c.line(tx, ky0 + 2, tx, ky1 - 2, kt, 0.8)
        tx += 16.0
    ty = ky0 + 16.0
    while ty < ky1 - 2:
        c.line(kx0 + 2, ty, kx1 - 2, ty, kt, 0.8)
        ty += 16.0


def draw_windows(c: Canvas) -> None:
    """Glazed windows set into the dark perimeter wall band."""
    glass = mix(CREAM, TEAL, 0.38)
    top_specs = [("kitchen", 3.0, 1.2), ("kitchen", 5.1, 1.2),
                 ("common", 9.3, 1.7), ("common", 12.8, 1.7), ("common", 16.3, 1.7),
                 ("bathroom", 21.65, 1.3), ("morgan", 25.4, 1.3)]
    bot_specs = [("daniel", 3.8, 1.7), ("alex", 8.8, 1.3), ("jordan", 12.8, 1.3),
                 ("sam", 21.2, 1.3), ("riley", 25.2, 1.3), ("casey", 29.2, 1.3)]
    for _rid, xm, wm in top_specs:
        x0, x1 = X(xm - wm / 2), X(xm + wm / 2)
        c.rect(x0, OY + 3.5, x1, Y(17.2) + 1.0, fill=glass)
        c.rect(x0, OY + 3.5, x1, Y(17.2) + 1.0, outline=INK, width=1.0)
        c.line(x0 + 2, OY + 9.0, x1 - 2, OY + 9.0, mix(glass, TEAL_DEEP, 0.55), 1.2)
        c.line(x0 + 2, OY + 16.0, x1 - 2, OY + 16.0, mix(glass, TEAL_DEEP, 0.55), 1.2)
    for _rid, xm, wm in bot_specs:
        x0, x1 = X(xm - wm / 2), X(xm + wm / 2)
        c.rect(x0, Y(0.8) - 1.0, x1, Y(0) - 3.5, fill=glass)
        c.rect(x0, Y(0.8) - 1.0, x1, Y(0) - 3.5, outline=INK, width=1.0)
        c.line(x0 + 2, Y(0.8) + 5.0, x1 - 2, Y(0.8) + 5.0, mix(glass, TEAL_DEEP, 0.55), 1.2)
        c.line(x0 + 2, Y(0.8) + 12.0, x1 - 2, Y(0.8) + 12.0, mix(glass, TEAL_DEEP, 0.55), 1.2)


# --- furniture (drawn on a translucent overlay) ----------------------------
def draw_furniture(fc: Canvas, rooms: dict) -> None:
    ink = rgba(INK, 130)
    ink_soft = rgba(INK, 72)
    ink_faint = rgba(INK, 40)
    wood = rgba(mix(CREAM, BRASS_DARK, 0.55), 70)
    metal = rgba(TEAL_DEEP, 120)
    porcelain = rgba((238, 232, 216), 190)

    def box(rid):
        r = rooms[rid]
        return X(r["x0"]), Y(r["y1"]), X(r["x1"]), Y(r["y0"])

    def rug(x0, y0, x1, y1, col=(78, 116, 112), a=42, border=None):
        fc.rrect(x0, y0, x1, y1, fill=rgba(col, a), outline=border or rgba(mix(TEAL, INK, 0.35), 110), width=1.2, radius=4)
        fc.rrect(x0 + 5, y0 + 5, x1 - 5, y1 - 5, outline=rgba(mix(TEAL, INK, 0.2), 80), width=0.9, radius=3)

    def plant(cx, cy, s=1.0):
        fc.poly([(cx - 7 * s, cy + 2 * s), (cx + 7 * s, cy + 2 * s), (cx + 5 * s, cy + 12 * s), (cx - 5 * s, cy + 12 * s)],
                fill=rgba(mix(CRIMSON, INK, 0.35), 150), outline=rgba(INK, 120))
        for ang, ln in ((-110, 12), (-60, 14), (-10, 10), (-150, 8)):
            a = np.deg2rad(ang)
            tx, ty = cx + np.cos(a) * ln * s, cy - 1 * s + np.sin(a) * ln * s
            fc.line(cx, cy + 1 * s, tx, ty, rgba(mix(TEAL_DEEP, INK, 0.25), 170), 1.6 * s)
            fc.circle(tx, ty, 3.0 * s, fill=rgba(TEAL, 155))

    def lamp(cx, cy, r=5.0):
        fc.circle(cx, cy, r, fill=rgba(BRASS, 115), outline=rgba(INK, 80), width=0.9)
        fc.circle(cx, cy, r * 0.35, fill=rgba(CREAM_HI, 180))

    def bed(x, y, w, h, blanket_col, pillows=1):
        fc.rrect(x, y, x + w, y + h, fill=rgba(mix(CREAM_HI, BRASS_DARK, 0.20), 105), outline=ink, width=1.5, radius=3.5)
        # headboard
        fc.line(x + 3, y + 2.2, x + w - 3, y + 2.2, rgba(INK, 150), 2.0)
        # blanket
        by0 = y + h * 0.34
        fc.rrect(x + 3, by0, x + w - 3, y + h - 3, fill=rgba(blanket_col, 86), outline=None, radius=3)
        fc.line(x + 3, by0, x + w - 3, by0, ink, 1.1)
        # turned-down fold highlight
        fc.line(x + 5, by0 + 5, x + w - 5, by0 + 5, rgba(CREAM_HI, 90), 1.2)
        # pillows
        if pillows == 2:
            pw = (w - 12) / 2
            for k in range(2):
                px = x + 4 + k * (pw + 4)
                fc.rrect(px, y + 5, px + pw, y + 18, fill=rgba(CREAM_HI, 170), outline=ink_soft, width=1.1, radius=3)
        else:
            fc.rrect(x + 5, y + 5, x + w - 5, y + 18, fill=rgba(CREAM_HI, 170), outline=ink_soft, width=1.1, radius=3)

    def nightstand(x, y, w=16, h=13):
        fc.rrect(x, y, x + w, y + h, fill=wood, outline=ink_soft, width=1.1, radius=2)
        lamp(x + w * 0.5, y + h * 0.45, 3.6)

    def desk(x, y, w, h, chair="below"):
        fc.rrect(x, y, x + w, y + h, fill=wood, outline=ink_soft, width=1.2, radius=2)
        fc.line(x + 4, y + 4, x + w - 4, y + 4, ink_faint, 1.0)
        # paper + pencil
        fc.rrect(x + 6, y + h * 0.35, x + 6 + min(14, w * 0.35), y + h * 0.35 + 9, fill=rgba(CREAM_HI, 150), outline=ink_faint, width=0.8, radius=1)
        fc.line(x + 9, y + h * 0.35 + 3, x + 9 + min(8, w * 0.25), y + h * 0.35 + 3, ink_faint, 0.9)
        if chair == "below":
            cx, cy = x + w * 0.5, y + h + 8
            fc.circle(cx, cy, 6.0, fill=rgba(mix(TEAL, INK, 0.25), 70), outline=ink_soft, width=1.1)
        elif chair == "above":
            cx, cy = x + w * 0.5, y - 8
            fc.circle(cx, cy, 6.0, fill=rgba(mix(TEAL, INK, 0.25), 70), outline=ink_soft, width=1.1)
        elif chair == "left":
            cx, cy = x - 8, y + h * 0.5
            fc.circle(cx, cy, 6.0, fill=rgba(mix(TEAL, INK, 0.25), 70), outline=ink_soft, width=1.1)

    def wardrobe(x, y, w, h):
        fc.rrect(x, y, x + w, y + h, fill=wood, outline=ink_soft, width=1.2, radius=2)
        fc.line(x + w * 0.5, y + 3, x + w * 0.5, y + h - 3, ink_soft, 1.0)
        fc.circle(x + w * 0.5 - 3, y + h * 0.5, 1.0, fill=ink)
        fc.circle(x + w * 0.5 + 3, y + h * 0.5, 1.0, fill=ink)

    def sofa(x0, y0, x1, y1, back="left"):
        fill_c = rgba(mix(COMMON, TEAL, 0.42), 150)
        fc.rrect(x0, y0, x1, y1, fill=fill_c, outline=ink_soft, width=1.2, radius=5)
        if back == "left":
            fc.rrect(x0 + 2, y0 + 3, x0 + 11, y1 - 3, fill=rgba(mix(TEAL, INK, 0.2), 90), outline=None, radius=3)
            mid = (y0 + y1) * 0.5
            fc.line(x0 + 12, mid, x1 - 4, mid, ink_faint, 1.0)
            fc.rrect(x0 + 1, y0, x0 + 14, y0 + 7, fill=fill_c, outline=ink_soft, width=1.0, radius=3)
            fc.rrect(x0 + 1, y1 - 7, x0 + 14, y1, fill=fill_c, outline=ink_soft, width=1.0, radius=3)
        else:
            fc.rrect(x1 - 11, y0 + 3, x1 - 2, y1 - 3, fill=rgba(mix(TEAL, INK, 0.2), 90), outline=None, radius=3)
            mid = (y0 + y1) * 0.5
            fc.line(x0 + 4, mid, x1 - 12, mid, ink_faint, 1.0)
            fc.rrect(x1 - 14, y0, x1 - 1, y0 + 7, fill=fill_c, outline=ink_soft, width=1.0, radius=3)
            fc.rrect(x1 - 14, y1 - 7, x1 - 1, y1, fill=fill_c, outline=ink_soft, width=1.0, radius=3)

    def shelf(x0, y0, x1, y1):
        fc.rrect(x0, y0, x1, y1, fill=wood, outline=ink_soft, width=1.1, radius=1)
        n = max(2, int((x1 - x0) / 14))
        step = (x1 - x0) / n
        rng = np.random.default_rng(int(x0) + int(y0))
        for i in range(1, n):
            sx = x0 + i * step
            fc.line(sx, y0 + 2, sx, y1 - 2, ink_soft, 0.9)
        for i in range(n):
            bx = x0 + i * step + 3
            bw = min(step - 6, 6.0)
            if bw < 2.0:
                continue
            bh = 4.0 + rng.random() * 3.5
            fc.rect(bx, y1 - 2 - bh, bx + bw, y1 - 2,
                    fill=rgba(mix(TEAL, CRIMSON, rng.random() * 0.7), 105))

    # ---- daniel (larger private room, bottom-left) -------------------------
    x0, y0, x1, y1 = box("daniel")
    cx = (x0 + x1) * 0.5
    rug(x0 + 62, y0 + 132, x1 - 22, y1 - 62, col=TEAL, a=34)
    bed(x0 + 16, y0 + 46, 66, 92, mix(TEAL, INK, 0.15), pillows=2)
    nightstand(x0 + 86, y0 + 50)
    desk(x1 - 70, y0 + 56, 54, 28, chair="below")
    fc.line(x1 - 62, y0 + 66, x1 - 30, y0 + 66, rgba(INK, 60), 1.0)
    shelf(x0 + 16, y1 - 34, x0 + 86, y1 - 14)
    # reading armchair bottom-right
    ax, ay = x1 - 48, y1 - 56
    fc.rrect(ax - 17, ay - 15, ax + 17, ay + 15, fill=rgba(mix(CRIMSON, CREAM, 0.35), 95), outline=ink_soft, width=1.2, radius=6)
    fc.rrect(ax - 17, ay - 15, ax - 6, ay + 15, fill=rgba(mix(CRIMSON, INK, 0.2), 95), outline=None, radius=4)
    plant(x0 + 30, y1 - 60, 0.9)

    # ---- guest bedrooms: alex, jordan, sam, riley, casey (bottom) ----------
    guest_specs = [
        ("alex", (78, 116, 112)),
        ("jordan", (143, 59, 63)),
        ("sam", (78, 116, 112)),
        ("riley", (143, 59, 63)),
        ("casey", (132, 118, 92)),
    ]
    for rid, blanket in guest_specs:
        x0, y0, x1, y1 = box(rid)
        cx = (x0 + x1) * 0.5
        w = x1 - x0
        bed(x0 + 13, y0 + 44, 46, 76, blanket, pillows=1)
        nightstand(x0 + 63, y0 + 48, 15, 12)
        # rug under the label area
        rug(cx - 38, y0 + 132, cx + 38, y0 + 192, col=mix(TEAL, blanket, 0.35), a=28)
        desk(x1 - 54, y1 - 72, 38, 22, chair="below")
        plant(x0 + 22, y1 - 40, 0.85)
        # small wardrobe strip on the left bottom
        wardrobe(x0 + 13, y1 - 54, 30, 36)

    # ---- morgan (top row, right of bathroom) -------------------------------
    x0, y0, x1, y1 = box("morgan")
    cx = (x0 + x1) * 0.5
    bed(x0 + 12, y0 + 28, 46, 80, mix(TEAL, INK, 0.15), pillows=1)
    nightstand(x0 + 62, y0 + 32, 15, 12)
    rug(cx - 36, y0 + 118, cx + 36, y0 + 188, col=(78, 116, 112), a=30)
    desk(x0 + 12, y1 - 86, 40, 22, chair="below")
    wardrobe(x1 - 38, y1 - 54, 26, 36)
    plant(x1 - 22, y1 - 75, 0.85)

    # ---- lobby (entrance hall, bottom centre) ------------------------------
    x0, y0, x1, y1 = box("lobby")
    cx = (x0 + x1) * 0.5
    # crimson runner rug
    rug(cx - 20, y0 + 52, cx + 20, y1 - 36, col=CRIMSON, a=205, border=rgba(BRASS, 220))
    fc.rrect(cx - 14, y0 + 58, cx + 14, y1 - 42, outline=rgba(BRASS_HI, 150), width=1.0, radius=3)
    # runner diamond motif
    for k in range(5):
        dy = y0 + 84 + k * 34
        if dy > y1 - 86:
            break
        fc.poly([(cx, dy - 8), (cx + 6, dy), (cx, dy + 8), (cx - 6, dy)], fill=rgba(BRASS, 120))
    # medallion / chandelier above the runner
    fc.circle(cx, y0 + 66, 10.5, outline=rgba(BRASS, 210), width=1.4)
    fc.circle(cx, y0 + 66, 4.5, fill=rgba(CRIMSON, 190), outline=rgba(BRASS_HI, 200), width=1.0)
    # benches against both side walls
    for bx in (x0 + 10, x1 - 26):
        fc.rrect(bx, y0 + 84, bx + 16, y0 + 170, fill=rgba(mix(LOBBY, TEAL, 0.55), 160), outline=ink_soft, width=1.2, radius=4)
        fc.line(bx + 3, y0 + 98, bx + 13, y0 + 98, ink_soft, 1.0)
        fc.line(bx + 3, y0 + 156, bx + 13, y0 + 156, ink_soft, 1.0)
        fc.circle(bx + 8, y0 + 92, 2.2, fill=rgba(BRASS, 170))
    plant(x0 + 22, y1 - 42, 0.95)
    plant(x1 - 24, y1 - 42, 0.95)
    # welcome mat at front door
    fc.rrect(cx - 26, y1 - 20, cx + 26, y1 - 6, fill=rgba(mix(CRIMSON, INK, 0.25), 170), outline=rgba(BRASS, 190), width=1.0, radius=2)

    # ---- kitchen (top-left) ------------------------------------------------
    x0, y0, x1, y1 = box("kitchen")
    cx = (x0 + x1) * 0.5
    # counter along the north wall
    cy0, cy1 = y0 + 14, y0 + 46
    fc.rrect(x0 + 14, cy0, x1 - 14, cy1, fill=rgba(mix(CREAM, BRASS_DARK, 0.42), 150), outline=ink_soft, width=1.3, radius=2)
    fc.line(x0 + 14, cy0 + 6, x1 - 14, cy0 + 6, rgba(CREAM_HI, 90), 1.0)
    # stove burners
    for bx, by in ((x0 + 38, cy0 + 18), (x0 + 54, cy0 + 18), (x0 + 38, cy0 + 32), (x0 + 54, cy0 + 32)):
        fc.circle(bx, by, 5.2, outline=ink_soft, width=1.2)
        fc.circle(bx, by, 1.6, fill=rgba(INK, 85))
    # sink double basin
    sx0 = x1 - 96
    fc.rrect(sx0, cy0 + 11, sx0 + 42, cy1 - 7, fill=porcelain, outline=ink_soft, width=1.1, radius=4)
    fc.rrect(sx0 + 36, cy0 + 11, sx0 + 78, cy1 - 7, fill=porcelain, outline=ink_soft, width=1.1, radius=4)
    fc.line(sx0 + 36, cy0 + 10, sx0 + 36, cy1 - 6, ink_soft, 1.2)
    fc.circle(sx0 + 36, cy0 + 13, 2.2, fill=rgba(INK, 110))
    # upper shelf lines
    fc.line(x0 + 70, cy0 + 5, sx0 - 12, cy0 + 5, rgba(INK, 55), 1.0)
    # island with stools
    ix0, ix1 = cx - 54, cx + 54
    iy0, iy1 = y0 + 86, y0 + 126
    fc.rrect(ix0, iy0, ix1, iy1, fill=rgba(mix(CREAM, BRASS_DARK, 0.48), 165), outline=ink_soft, width=1.3, radius=4)
    fc.line(ix0 + 5, iy0 + 5, ix1 - 5, iy0 + 5, rgba(CREAM_HI, 95), 1.0)
    # bowls / prep items on the island
    fc.circle(ix0 + 24, (iy0 + iy1) * 0.5, 7.5, fill=porcelain, outline=ink_faint, width=1.0)
    fc.rrect(ix0 + 46, (iy0 + iy1) * 0.5 - 6, ix0 + 68, (iy0 + iy1) * 0.5 + 6, fill=rgba(CRIMSON, 60), outline=ink_faint, width=0.9, radius=2)
    fc.circle(ix1 - 22, (iy0 + iy1) * 0.5, 5.0, fill=rgba(TEAL, 110), outline=ink_faint, width=0.9)
    for sx in (cx - 30, cx, cx + 30):
        fc.circle(sx, iy1 + 9, 5.4, fill=rgba(mix(BRASS, INK, 0.25), 140), outline=ink_soft, width=1.0)
    # fridge (bottom-left) and breakfast table (bottom-right)
    fc.rrect(x0 + 14, y1 - 64, x0 + 46, y1 - 14, fill=rgba(mix(CREAM, TEAL, 0.35), 140), outline=ink_soft, width=1.3, radius=3)
    fc.line(x0 + 16, y1 - 46, x0 + 44, y1 - 46, ink_soft, 1.0)
    fc.line(x0 + 40, y1 - 56, x0 + 40, y1 - 48, ink, 1.4)
    fc.line(x0 + 40, y1 - 41, x0 + 40, y1 - 32, ink, 1.4)
    tx, ty = x1 - 48, y1 - 40
    fc.circle(tx, ty, 17, fill=rgba(mix(CREAM, BRASS_DARK, 0.36), 140), outline=ink_soft, width=1.2)
    fc.circle(tx - 22, ty, 5.5, fill=rgba(TEAL, 75), outline=ink_soft, width=1.0)
    fc.circle(tx + 22, ty, 5.5, fill=rgba(TEAL, 75), outline=ink_soft, width=1.0)
    fc.circle(tx, ty - 22, 5.5, fill=rgba(TEAL, 75), outline=ink_soft, width=1.0)
    fc.circle(tx, ty, 3.0, fill=porcelain)

    # ---- common room (top-centre) ------------------------------------------
    x0, y0, x1, y1 = box("common")
    cx = (x0 + x1) * 0.5
    # large lounge rug
    rug(x0 + 46, y0 + 78, x1 - 46, y0 + 188, col=(78, 116, 112), a=48, border=rgba(mix(TEAL, INK, 0.25), 130))
    # bookshelves along the north wall
    shelf(x0 + 22, y0 + 12, x0 + 142, y0 + 34)
    shelf(x0 + 300, y0 + 12, x0 + 420, y0 + 34)
    # sofas facing each other across the coffee table
    sofa(x0 + 40, y0 + 92, x0 + 80, y0 + 176, back="left")
    sofa(x1 - 80, y0 + 92, x1 - 40, y0 + 176, back="right")
    # coffee table
    tcx, tcy = cx, y0 + 133
    fc.rrect(tcx - 32, tcy - 20, tcx + 32, tcy + 20, fill=rgba(mix(CREAM, BRASS_DARK, 0.42), 160), outline=ink_soft, width=1.3, radius=5)
    fc.rrect(tcx - 22, tcy - 12, tcx - 4, tcy + 2, fill=rgba(CREAM_HI, 120), outline=ink_faint, width=0.8, radius=1)
    fc.circle(tcx + 14, tcy + 6, 5.0, fill=porcelain, outline=ink_faint, width=0.9)
    # two armchairs on the right side near windows
    for ay in (y0 + 96, y0 + 146):
        fc.rrect(x1 - 128, ay, x1 - 100, ay + 28, fill=rgba(mix(CRIMSON, CREAM, 0.4), 105), outline=ink_soft, width=1.1, radius=5)
        fc.rrect(x1 - 128, ay, x1 - 120, ay + 28, fill=rgba(mix(CRIMSON, INK, 0.2), 85), outline=None, radius=4)
    # floor lamp and plants in corners
    lamp(x0 + 26, y1 - 34, 6.0)
    fc.line(x0 + 26, y1 - 28, x0 + 26, y1 - 16, ink_soft, 1.4)
    plant(x1 - 28, y1 - 48, 1.0)
    plant(x0 + 28, y0 + 62, 0.9)
    # small side table near left sofa
    fc.circle(x0 + 26, y0 + 150, 8.0, fill=wood, outline=ink_soft, width=1.1)
    fc.circle(x0 + 26, y0 + 150, 2.4, fill=rgba(BRASS, 170))

    # ---- bathroom (top row) ------------------------------------------------
    x0, y0, x1, y1 = box("bathroom")
    cx = (x0 + x1) * 0.5
    # bathtub along north wall
    fc.rrect(x0 + 12, y0 + 14, x1 - 12, y0 + 62, fill=porcelain, outline=ink_soft, width=1.4, radius=12)
    fc.rrect(x0 + 18, y0 + 20, x1 - 18, y0 + 56, fill=rgba(mix(TEAL, CREAM, 0.70), 120), outline=rgba(TEAL_DEEP, 130), width=1.0, radius=9)
    fc.circle(x1 - 26, y0 + 42, 2.2, fill=rgba(INK, 120))
    # faucet
    fc.line(x0 + 16, y0 + 36, x0 + 24, y0 + 36, ink_soft, 2.0)
    fc.circle(x0 + 15, y0 + 36, 2.6, fill=rgba(BRASS, 170))
    # vanity + basin on the left
    fc.rrect(x0 + 9, y0 + 82, x0 + 42, y0 + 124, fill=wood, outline=ink_soft, width=1.2, radius=2)
    fc.ellipse(x0 + 25.5, y0 + 103, 11, 14, fill=porcelain, outline=ink_soft, width=1.1)
    fc.circle(x0 + 25.5, y0 + 87, 2.0, fill=rgba(BRASS, 170))
    fc.line(x0 + 25.5, y0 + 88, x0 + 25.5, y0 + 94, ink_soft, 1.4)
    # toilet on the right
    fc.rrect(x1 - 34, y0 + 84, x1 - 12, y0 + 97, fill=porcelain, outline=ink_soft, width=1.2, radius=2)
    fc.ellipse(x1 - 23, y0 + 110, 11, 14, fill=porcelain, outline=ink_soft, width=1.2)
    fc.ellipse(x1 - 23, y0 + 111, 6, 8, outline=ink_faint, width=0.9)
    # bath mat + towel rail
    fc.rrect(cx - 24, y1 - 36, cx + 24, y1 - 22, fill=rgba(mix(TEAL, CREAM, 0.45), 140), outline=ink_faint, width=0.9, radius=2)
    fc.line(x0 + 50, y0 + 72, x0 + 80, y0 + 72, ink_soft, 1.6)
    fc.rect(x0 + 57, y0 + 72, x0 + 73, y0 + 96, fill=rgba(CRIMSON, 55), outline=ink_faint, width=0.8)

    # ---- stairs / upper landing (top-right) --------------------------------
    x0, y0, x1, y1 = box("stairs")
    cx = (x0 + x1) * 0.5
    # landing platform at the top
    fc.rect(x0 + 12, y0 + 12, x1 - 12, y0 + 38, fill=rgba(mix(STAIRS, CREAM, 0.24), 190), outline=rgba(BRASS, 190), width=1.2)
    for k in range(8):
        hx = x0 + 16 + k * 13
        if hx < x1 - 14:
            fc.line(hx, y0 + 15, hx - 8, y0 + 35, rgba(CREAM, 70), 0.9)
    # stair flight well
    fx0, fx1 = x0 + 12, x1 - 12
    fy0, fy1 = y0 + 46, y1 - 18
    fc.rrect(fx0, fy0, fx1, fy1, fill=rgba(mix(STAIRS, INK, 0.28), 170), outline=rgba(mix(CREAM, STAIRS, 0.4), 170), width=1.3, radius=3)
    step = 9.5
    ty = fy0 + step
    while ty < fy1 - 2:
        fc.line(fx0 + 6, ty, fx1 - 6, ty, rgba(CREAM, 135), 1.3)
        ty += step
    # centre handrail
    midx = (fx0 + fx1) * 0.5
    fc.rrect(midx - 2.4, fy0 + 8, midx + 2.4, fy1 - 8, fill=rgba(mix(STAIRS, INK, 0.5), 220), outline=rgba(BRASS, 120), width=0.8, radius=2)
    # up arrow on the left flight
    ax = (fx0 + midx) * 0.5
    fc.line(ax, fy1 - 16, ax, fy0 + 22, rgba(BRASS_HI, 220), 2.0)
    fc.line(ax, fy0 + 22, ax - 7, fy0 + 33, rgba(BRASS_HI, 220), 2.0)
    fc.line(ax, fy0 + 22, ax + 7, fy0 + 33, rgba(BRASS_HI, 220), 2.0)

    # ---- corridor furnishings (plants / runner markers) ---------------------
    # small floor plants and benches tucked along walls between doors
    for px, py, s in ((X(9.75), Y(7.75), 0.75), (X(23.95), Y(7.72), 0.75), (X(19.35), Y(9.72), 0.7)):
        plant(px, py, s)


def draw_walls(c: Canvas, rooms: dict) -> None:
    wall_col = rgba(INK, 235)
    for rid, r in rooms.items():
        x0, y0, x1, y1 = X(r["x0"]), Y(r["y1"]), X(r["x1"]), Y(r["y0"])
        c.rect(x0, y0, x1, y1, outline=wall_col, width=2.6)
    # corridor walls
    c.rect(X(0.8), Y(10.0), X(31.2), Y(7.5), outline=wall_col, width=2.6)
    # thin warm highlight inside the wall stroke to lift the ink lines
    hl = rgba(CREAM_HI, 28)
    c.line(X(0.8) + 2.5, Y(10.0) + 2.2, X(31.2) - 2.5, Y(10.0) + 2.2, hl, 1.0)
    c.line(X(0.8) + 2.5, Y(7.5) + 2.2, X(31.2) - 2.5, Y(7.5) + 2.2, hl, 1.0)


def draw_doors(c: Canvas, layout: dict) -> None:
    corridor = CORRIDOR
    leaf_col = mix(INK, BRASS_DARK, 0.45)
    arc_col = rgba(mix(INK, BRASS_DARK, 0.3), 190)
    jam_col = INK
    thresh = BRASS_HI

    def single_door(cx, wy, w, inward: float, fill_gap):
        # gap in wall
        c.rect(cx - w * 0.5, wy - 3.2, cx + w * 0.5, wy + 3.2, fill=fill_gap)
        # threshold + jamb ticks
        c.line(cx - w * 0.5 + 1, wy, cx + w * 0.5 - 1, wy, thresh, 1.2)
        c.line(cx - w * 0.5, wy - 3.8, cx - w * 0.5, wy + 3.8, jam_col, 2.0)
        c.line(cx + w * 0.5, wy - 3.8, cx + w * 0.5, wy + 3.8, jam_col, 2.0)
        # leaf hinged at left jamb
        hx = cx - w * 0.5
        c.line(hx, wy, hx, wy + inward * w, leaf_col, 1.8)
        if inward > 0:  # opens downward: arc 0..90 from hinge
            c.arc(hx, wy, w, 0, 90, arc_col, 1.2)
        else:           # opens upward
            c.arc(hx, wy, w, 270, 360, arc_col, 1.2)

    def double_door(cx, wy, w, inward: float, fill_gap):
        leaf = w * 0.5
        c.rect(cx - w * 0.5, wy - 3.2, cx + w * 0.5, wy + 3.2, fill=fill_gap)
        c.line(cx - w * 0.5 + 2, wy, cx + w * 0.5 - 2, wy, thresh, 1.4)
        c.line(cx - w * 0.5, wy - 3.8, cx - w * 0.5, wy + 3.8, jam_col, 2.0)
        c.line(cx + w * 0.5, wy - 3.8, cx + w * 0.5, wy + 3.8, jam_col, 2.0)
        lx, rx = cx - w * 0.5, cx + w * 0.5
        c.line(lx, wy, lx, wy + inward * leaf, leaf_col, 1.8)
        c.line(rx, wy, rx, wy + inward * leaf, leaf_col, 1.8)
        if inward > 0:
            c.arc(lx, wy, leaf, 0, 90, arc_col, 1.2)
            c.arc(rx, wy, leaf, 90, 180, arc_col, 1.2)
        else:
            c.arc(lx, wy, leaf, 270, 360, arc_col, 1.2)
            c.arc(rx, wy, leaf, 180, 270, arc_col, 1.2)

    for door in layout["doors"]:
        dx = X(door["pos_m"][0])
        wy = Y(door["pos_m"][1])
        w = door["width"] * PPM
        top_row = abs(door["pos_m"][1] - 10.0) < 0.01
        inward = -1.0 if top_row else 1.0
        room = door["room"]
        if room == "stairs":
            # keep the stair flight clean: stair door swings out into the corridor
            double_door(dx, wy, w, -inward, corridor)
        elif door.get("kind") == "entrance" or w > 56.0:
            double_door(dx, wy, w, inward, corridor)
        else:
            single_door(dx, wy, w, inward, corridor)


def draw_front_door(c: Canvas, layout: dict) -> None:
    fd = layout["front_door"]
    cx = X(fd["pos_m"][0])
    w = fd["width"] * PPM
    wy = Y(0.8)  # interior edge of the south wall / lobby front wall
    # lobby floor visible in the wall opening
    c.rect(cx - w * 0.5, wy, cx + w * 0.5, Y(0.0), fill=mix(LOBBY, INK, 0.22))
    c.line(cx - w * 0.5, wy - 1.5, cx - w * 0.5, Y(0.0), INK, 2.0)
    c.line(cx + w * 0.5, wy - 1.5, cx + w * 0.5, Y(0.0), INK, 2.0)
    # outer frame + threshold
    c.rect(cx - w * 0.5, wy - 1.5, cx + w * 0.5, Y(0.0) + 1.5, outline=BRASS_HI, width=1.6)
    c.line(cx - w * 0.5 + 2, wy, cx + w * 0.5 - 2, wy, BRASS_HI, 1.8)
    # two leaves swinging into the lobby (upward)
    leaf = w * 0.5
    leaf_col = mix(INK, BRASS_DARK, 0.45)
    arc_col = rgba(mix(INK, BRASS_DARK, 0.3), 190)
    lx, rx = cx - w * 0.5, cx + w * 0.5
    c.line(lx, wy, lx, wy - leaf, leaf_col, 2.0)
    c.line(rx, wy, rx, wy - leaf, leaf_col, 2.0)
    c.arc(lx, wy, leaf, 270, 360, arc_col, 1.3)
    c.arc(rx, wy, leaf, 180, 270, arc_col, 1.3)
    # crimson welcome bar in the doorway
    c.rect(cx - w * 0.5 + 3, Y(0.0) - 6, cx + w * 0.5 - 3, Y(0.0) - 2, fill=rgba(CRIMSON, 220))
    # exterior steps + forecourt
    step_cols = [mix(CREAM, BG, 0.52), mix(CREAM, BG, 0.64), mix(CREAM, BG, 0.74)]
    for k, (half_w, y0, y1) in enumerate(((48, 724, 731), (60, 731, 738), (74, 738, 745))):
        c.rrect(cx - half_w, y0, cx + half_w, y1, fill=step_cols[k], outline=rgba(mix(BG, BRASS, 0.45), 200), width=1.0, radius=2)
    # landing apron
    c.rrect(cx - 90, 745, cx + 90, 751, fill=mix(BG, CREAM, 0.22), outline=rgba(mix(BG, BRASS, 0.35), 150), width=1.0, radius=3)
    # hedges flanking the steps
    for hx, r in ((cx - 112, 11), (cx - 138, 8), (cx + 112, 11), (cx + 138, 8)):
        c.circle(hx, 734, r, fill=mix(BG, TEAL, 0.55), outline=rgba(mix(BG, BRASS, 0.38), 180), width=1.1)
        c.circle(hx - r * 0.25, 734 - r * 0.25, r * 0.35, fill=rgba(TEAL_HI, 70))
    draw_forecourt_labels(c, cx)


def draw_forecourt_labels(c: Canvas, cx: float) -> None:
    f = font("sans_b", 10.5)
    col = mix(BG, BRASS, 0.92)
    col_muted = mix(BG, CREAM, 0.62)
    # left annotation block: outdoor world continuation
    c.tracked(cx - 212, 727, "CAMPUS PATH", f, col, tracking=1.8, align="right")
    c.tracked(cx - 212, 741, "OUTDOOR WORLD  ·  CAMPUS & COURTYARD", font("sans_b", 9.2), col_muted, tracking=1.4, align="right")
    # chevron pointing left
    ax = cx - 200
    c.line(ax, 732.5, ax + 10, 727.5, col, 1.6)
    c.line(ax, 732.5, ax + 10, 737.5, col, 1.6)
    # right annotation: front entrance / south lawn
    c.tracked(cx + 216, 728, "FRONT ENTRANCE  ·  SOUTH LAWN", f, col, tracking=1.6)
    c.circle(cx + 207, 734, 1.8, fill=CRIMSON_HI)


def draw_corridor(c: Canvas) -> None:
    y_mid = (Y(10.0) + Y(7.5)) * 0.5
    x_mid = (X(0.8) + X(31.2)) * 0.5
    f_main = font("sans_b", 15.5)
    tw = c.tracked(x_mid, y_mid - 9.5, "CORRIDOR", f_main, CREAM_HI, tracking=6.2, align="center", shadow=rgba((0, 0, 0), 110))
    # flanking rules and diamonds
    rule = rgba(BRASS, 200)
    lx1 = x_mid - tw * 0.5 - 16
    lx0 = lx1 - 74
    rx0 = x_mid + tw * 0.5 + 16
    rx1 = rx0 + 74
    c.line(lx0, y_mid, lx1, y_mid, rule, 1.4)
    c.line(rx0, y_mid, rx1, y_mid, rule, 1.4)
    for px in (lx0 - 6, rx1 + 6):
        c.poly([(px, y_mid - 4), (px + 4, y_mid), (px, y_mid + 4), (px - 4, y_mid)], fill=BRASS_HI)
    # westward / eastward wing labels
    f_small = font("sans_b", 9.5)
    c.tracked(X(1.5), y_mid - 5.5, "WEST WING", f_small, mix(CREAM, CORRIDOR, 0.35), tracking=2.0)
    c.tracked(X(30.5), y_mid - 5.5, "EAST WING", f_small, mix(CREAM, CORRIDOR, 0.35), tracking=2.0, align="right")
    # sconces along both corridor walls (avoiding doors)
    door_xs = [(3.8, 0.7), (8.8, 0.8), (12.8, 0.9), (17.0, 1.5), (21.2, 0.8), (25.2, 0.8), (29.2, 0.9),
               (6.0, 0.8), (12.8, 1.2), (21.65, 0.8), (25.4, 0.8), (29.2, 1.3)]
    for gy, base in ((Y(10.0) + 6.5, 0), (Y(7.5) - 6.5, 1)):
        for xm in np.arange(1.6, 30.8, 1.9):
            if any(abs(xm - dxm) < (dw * 0.5 + 0.35) for dxm, dw in door_xs):
                continue
            if abs(xm - 13.4) < 1.8:
                continue
            gx = X(float(xm))
            c.circle(gx, gy, 2.6, fill=rgba(BRASS, 170))
            c.circle(gx, gy, 1.1, fill=rgba(CREAM_HI, 220))


def draw_room_labels(c: Canvas) -> None:
    ink = INK
    ink_soft = INK_SOFT
    sub_col = mix(INK_SOFT, BRASS_DARK, 0.35)

    def plate_and_label(cx, top, name, sub, base_fill, max_w, name_size=20.0, sub_size=10.5,
                        dark=False, name_col=None, sub_col_override=None, plate_alpha_light=0.45):
        f_name = fit_font("serif_b", name_size, name, max_w - 22)
        f_sub = fit_font("sans_b", sub_size, sub, max_w - 16, tracking=1.6)
        nw = text_w(name, f_name)
        sw = text_w(sub, f_sub, 1.6)
        pw = min(max_w, max(nw, sw) + 24.0)
        actual_name_size = f_name.size / SS
        ph = actual_name_size + 27.0
        if dark:
            p_fill = rgba(mix(STAIRS, INK, 0.48), 238)
            p_out = rgba(BRASS, 220)
            n_col = CREAM_HI if name_col is None else name_col
            s_col = BRASS_HI if sub_col_override is None else sub_col_override
        else:
            p_fill = rgba(mix(base_fill, CREAM_HI, plate_alpha_light), 236)
            p_out = rgba(mix(BRASS_DARK, base_fill, 0.15), 215)
            n_col = ink if name_col is None else name_col
            s_col = sub_col if sub_col_override is None else sub_col_override
        c.rrect(cx - pw * 0.5, top, cx + pw * 0.5, top + ph, fill=p_fill, outline=p_out, width=1.2, radius=4)
        # tiny brass corner ticks on the plate
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            txx = cx + dx * (pw * 0.5 - 3.5)
            tyy = top + (3.5 if dy < 0 else ph - 3.5)
            c.circle(txx, tyy, 1.1, fill=rgba(BRASS, 170))
        c.text(cx, top + 6.0, name, f_name, n_col, anchor="ma")
        c.tracked(cx, top + 6.0 + actual_name_size + 2.6, sub, f_sub, s_col, tracking=1.6, align="center")
        return top + ph

    def box(rid):
        r = ROOMS[rid]
        return X(r["x0"]), Y(r["y1"]), X(r["x1"]), Y(r["y0"])

    # daniel
    x0, y0, x1, y1 = box("daniel")
    plate_and_label((x0 + x1) * 0.5, y0 + 140, "DANIEL'S ROOM", "PRIVATE ROOM", DANIEL, x1 - x0 - 12, name_size=21, sub_size=10.5)

    # guest bedrooms
    guest = [
        ("alex", ROOM_A, "ALEX'S ROOM", "BEDROOM 01"),
        ("jordan", ROOM_B, "JORDAN'S ROOM", "BEDROOM 02"),
        ("sam", ROOM_B, "SAM'S ROOM", "BEDROOM 03"),
        ("riley", ROOM_A, "RILEY'S ROOM", "BEDROOM 04"),
        ("casey", ROOM_B, "CASEY'S ROOM", "BEDROOM 06"),
    ]
    for rid, fill_c, name, sub in guest:
        x0, y0, x1, y1 = box(rid)
        cx = (x0 + x1) * 0.5
        # split occupant from "ROOM" so it reads as a card at narrow widths
        plate_and_label(cx, y0 + 138, name.replace(" ROOM", ""), sub, fill_c, x1 - x0 - 8, name_size=19.5, sub_size=10.5)

    # morgan
    x0, y0, x1, y1 = box("morgan")
    cx = (x0 + x1) * 0.5
    plate_and_label(cx, y0 + 110, "MORGAN'S", "BEDROOM 05", ROOM_A, x1 - x0 - 8, name_size=19.5, sub_size=10.5)

    # lobby (label on the runner)
    x0, y0, x1, y1 = box("lobby")
    cx = (x0 + x1) * 0.5
    plate_and_label(cx, y0 + 92, "LOBBY", "MAIN ENTRANCE", LOBBY, x1 - x0 - 14, name_size=25.0, sub_size=10.5, plate_alpha_light=0.62)

    # kitchen
    x0, y0, x1, y1 = box("kitchen")
    cx = (x0 + x1) * 0.5
    plate_and_label(cx, y0 + 141, "KITCHEN", "SHARED  ·  COMMON", KITCHEN, x1 - x0 - 18, name_size=23.0, sub_size=10.5)

    # common room
    x0, y0, x1, y1 = box("common")
    cx = (x0 + x1) * 0.5
    plate_and_label(cx, y0 + 38, "COMMON ROOM", "LOUNGE  ·  STUDY  ·  SOCIAL", COMMON, 250.0, name_size=25.0, sub_size=10.5, plate_alpha_light=0.55)

    # bathroom
    x0, y0, x1, y1 = box("bathroom")
    cx = (x0 + x1) * 0.5
    plate_and_label(cx, y0 + 150, "BATHROOM", "SHARED BATH", BATH, x1 - x0 - 8, name_size=19.0, sub_size=10.0)

    # stairs / upper landing (dark plate)
    x0, y0, x1, y1 = box("stairs")
    cx = (x0 + x1) * 0.5
    plate_and_label(cx, y0 + 104, "STAIRS", "UPPER LANDING  ↑", STAIRS, x1 - x0 - 14, name_size=21.0, sub_size=10.0, dark=True)
    # small sign on the landing platform
    f_sign = font("sans_b", 9.0)
    c.tracked(cx, y0 + 21.5, "UPPER LANDING", f_sign, rgba(mix(STAIRS, INK, 0.55), 255), tracking=1.4, align="center")

    # corridor label over the teal spine
    draw_corridor(c)


def draw_margin_annotations(c: Canvas) -> None:
    # compass / axis labels along the left margin
    f = font("sans_b", 9.2)
    col = mix(BG, BRASS, 0.62)
    # metre ticks along both building sides (outside the wall band)
    for k in range(0, 19):
        gy = Y(k)
        major = (k % 3 == 0)
        c.line(OX - 10, gy, OX - 4, gy, col, 1.6 if major else 1.0)
        c.line(X(32) + 4, gy, X(32) + 10, gy, col, 1.6 if major else 1.0)
    # vertical side labels
    def vlabel(x, y, text):
        # render rotated text on a temp transparent image
        fnt = font("sans_b", 9.2)
        tw = int(text_w(text, fnt, 1.8) * SS) + 8
        th = int(14 * SS)
        tmp = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        dc = Canvas(tmp)
        dc.tracked(4, 2.0, text, fnt, col, tracking=1.8)
        rot = tmp.rotate(90, expand=True)
        c.img.alpha_composite(rot, (int(x * SS - rot.width / 2), int(y * SS - rot.height / 2)))

    vlabel(OX - 24, (OY + Y(0)) * 0.5 - 40, "GROUND FLOOR  ·  RESIDENCE WING")
    vlabel(X(32) + 24, (OY + Y(0)) * 0.5 - 30, "SURVEY 1:100  ·  CRESTWOOD CAMPUS")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main() -> None:
    global ROOMS
    layout = json.loads(LAYOUT_PATH.read_text(encoding="utf-8"))
    ROOMS = layout["rooms"]

    img = build_background()
    c = Canvas(img)
    draw_blueprint_grid(c)
    draw_frame(c)
    draw_header(c)

    draw_shell(c, img, ROOMS)
    draw_floor_texture(c, ROOMS)
    draw_windows(c)

    # furniture + plants on translucent overlay (engraved line-art feel)
    furn = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw_furniture(Canvas(furn), ROOMS)
    img.alpha_composite(furn)

    draw_walls(c, ROOMS)
    draw_doors(c, layout)
    draw_front_door(c, layout)
    draw_room_labels(c)
    draw_margin_annotations(c)

    draw_footer(c)

    # gentle print texture + final downsample
    out = img.convert("RGB").resize((W, H), Image.LANCZOS)
    arr = np.asarray(out).astype(np.float32)
    rng = np.random.default_rng(77)
    grain = rng.normal(0.0, 1.1, size=(H, W, 1)).astype(np.float32)
    arr = np.clip(arr + grain, 0, 255).astype(np.uint8)
    out = Image.fromarray(arr, "RGB")
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT_PATH, optimize=True)
    print(f"floor plan saved: {OUT_PATH} ({out.size[0]}x{out.size[1]}, {OUT_PATH.stat().st_size} bytes)")


ROOMS: dict = {}

if __name__ == "__main__":
    main()
