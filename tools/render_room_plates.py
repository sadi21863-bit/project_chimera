"""Generate per-room isometric "empty room shell" plates for ArchivalBackdrop.

Each room gets its own day + night plate at the exact aspect ratio of its
walled enclosure, so ArchivalBackdrop's cover-fit is 1:1. The plate draws:
  - two walls meeting at a far corner (28-34 px per 600 px height wainscot),
  - a floor plane with planks / tiles / carpet and a rug,
  - a window with curtains and a light pool (optional, per theme),
  - soft vignette, wall contact shadow and paper grain.

The geometry uses the same isometric basis as the Blender prop factory
(directions (0.866, +/-0.5) for the floor axes) so the props sit correctly.

Usage: python tools/render_room_plates.py bedroom_1 [room_id ...] | all
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "godot" / "assets" / "2d" / "room_plates"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SLOPE = 0.5773502691896257  # tan(30 deg)
E1 = np.array([0.8660254, 0.5])    # +X floor axis (right-down)
E2 = np.array([0.8660254, -0.5])   # +Y floor axis (right-up)
H_TARGET = 600
SS = 2


def rgb(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


# --------------------------------------------------------------------------- themes
THEMES = {
    "bedroom_1": dict(aspect=1.20, floor=("planks", "#b58a63"), wall="#d9cdb6", wall2="#c9bda5",
                      wainscot="#4e7470", trim="#3a3129",
                      window=dict(side="left", sky="#cfe0e8", glow="#fff2d2", curtain="#4e7470", bottom=0.16, height=0.24),
                      rug=dict(color="#9f5145", border="#e2d6be", stripe="#c68e4e", center=(0.42, 0.79), size=(0.075, 0.085))),
    "bedroom_2": dict(aspect=1.20, floor=("planks", "#8f6a4c"), wall="#d6c6ae", wall2="#c4b39b",
                      wainscot="#7a3b3c", trim="#33261f", corner_x=0.52,
                      window=dict(side="right", sky="#d7e3ea", glow="#ffe9c8", curtain="#8f3b3f", bottom=0.16, height=0.24),
                      rug=dict(color="#4e7470", border="#e2d6be", stripe="#c68e4e", center=(0.56, 0.79), size=(0.075, 0.085))),
    "bedroom_3": dict(aspect=1.20, floor=("planks", "#858a8a"), wall="#d3d6d2", wall2="#c1c5c0",
                      wainscot="#3b5266", trim="#262b30",
                      window=dict(side="right", sky="#cfe0ea", glow="#e8f1ff", curtain="#3b5266", bottom=0.16, height=0.24),
                      rug=dict(color="#3b5266", border="#e2d6be", stripe="#688488", center=(0.44, 0.79), size=(0.075, 0.085))),
    "bedroom_4": dict(aspect=1.20, floor=("tiles", "#cfd2cb"), wall="#e2e5df", wall2="#d2d6cf",
                      wainscot="#7fa6a0", trim="#3a4644",
                      window=dict(side="left", sky="#d8e8ee", glow="#f2fbff", curtain="#a9c0c8", bottom=0.16, height=0.24),
                      rug=dict(color="#a9c0c8", border="#f0ece2", stripe="#667980", center=(0.56, 0.79), size=(0.075, 0.085))),
    "bedroom_5": dict(aspect=1.20, floor=("planks", "#a07c5a"), wall="#d3c4aa", wall2="#c0b198",
                      wainscot="#55574f", trim="#2e2a24",
                      window=dict(side="left", sky="#d7e1e6", glow="#ffedc6", curtain="#b8924a", bottom=0.16, height=0.24),
                      rug=dict(color="#4f5357", border="#ded4bc", stripe="#b8924a", center=(0.42, 0.79), size=(0.08, 0.09))),
    "bedroom_6": dict(aspect=1.20, floor=("planks", "#b78c5c"), wall="#dcd0b6", wall2="#c9bca2",
                      wainscot="#5d8680", trim="#332c22",
                      window=dict(side="right", sky="#d6e4ea", glow="#fff1cf", curtain="#c68e4e", bottom=0.16, height=0.24),
                      rug=dict(color="#4e7470", border="#ebe1cb", stripe="#c68e4e", center=(0.50, 0.80), size=(0.08, 0.09))),
    "daniel_room": dict(aspect=1.24, floor=("planks", "#70573f"), wall="#94856c", wall2="#81735c",
                        wainscot="#4a3a34", trim="#241c18", corner_x=0.52,
                        window=dict(side="right", sky="#aab7c0", glow="#f0dcc0", curtain="#6d2f2c", bottom=0.17, height=0.26),
                        rug=dict(color="#5d6543", border="#cdbf9f", stripe="#b8924a", center=(0.46, 0.78), size=(0.085, 0.10))),
}


# --------------------------------------------------------------------------- nightify
def night_colors(theme):
    def n(c, k=0.52):
        return (int(min(255, c[0] * k * 0.88)), int(min(255, c[1] * k * 0.92)), int(min(255, c[2] * k * 1.18 + 8)))
    t = dict(theme)
    kind, col = theme["floor"]
    t["floor"] = (kind, night_colors_hex(theme["floor"][1]))
    t["wall"] = night_colors_hex(theme["wall"], 0.48)
    t["wall2"] = night_colors_hex(theme["wall2"], 0.44)
    t["wainscot"] = night_colors_hex(theme["wainscot"], 0.5)
    t["trim"] = night_colors_hex(theme["trim"], 0.5)
    if "window" in theme:
        w = dict(theme["window"])
        w["sky"] = "#152640"
        w["glow"] = "#7fa7d8"
        w["night"] = True
        t["window"] = w
    if "rug" in theme:
        r = dict(theme["rug"])
        r["color"] = night_colors_hex(r["color"], 0.5)
        r["border"] = night_colors_hex(r["border"], 0.5)
        r["stripe"] = night_colors_hex(r["stripe"], 0.5)
        t["rug"] = r
    return t


def night_colors_hex(h, k=0.5):
    r, g, b = rgb(h)
    return "#%02x%02x%02x" % (int(min(255, r * k * 0.88)), int(min(255, g * k * 0.92)), int(min(255, b * k * 1.18 + 8)))


# --------------------------------------------------------------------------- drawing
def _floor_x(x, cx, cy):
    return cy + (x - cx) * SLOPE if x < cx else cy + (x - cx) * SLOPE


def _base_y(x, cx, cy):
    """Y of the wall/floor junction (V shape) at screen x."""
    return cy + abs(x - cx) * SLOPE


def render_plate(room_id: str, theme: dict, night: bool = False, height: int = H_TARGET) -> Image.Image:
    if night:
        theme = night_colors(theme)
    aspect = theme["aspect"]
    w = int(round(height * aspect))
    W, H = w * SS, height * SS
    sc = SS

    floor_kind, floor_hex = theme["floor"]
    floor_c = rgb(floor_hex)
    wall_c, wall2_c = rgb(theme["wall"]), rgb(theme["wall2"])
    wain_c, trim_c = rgb(theme["wainscot"]), rgb(theme["trim"])
    night_flag = bool(theme.get("window", {}).get("night", False))

    # layout in supersampled px
    cx = 0.50 * W
    cy = max(0.10 * H, min(0.34 * H, 0.42 * H - 0.14 * aspect * H))
    # allow per-theme override
    cy = float(theme.get("corner_y", cy / H)) * H
    cx = float(theme.get("corner_x", 0.5)) * W

    def base(x):
        return cy + abs(x - cx) * SLOPE

    img = Image.new("RGB", (W, H), shade(wall_c, 0.9))
    draw = ImageDraw.Draw(img)

    # ---------------- walls
    left_poly = [(0, 0), (cx, 0), (cx, cy), (0, base(0))]
    right_poly = [(cx, 0), (W, 0), (W, base(W)), (cx, cy)]
    # wall gradients: vertical darker lower
    _grad_poly(img, left_poly, shade(wall_c, 1.04), shade(wall_c, 0.84))
    _grad_poly(img, right_poly, shade(wall2_c, 0.98), shade(wall2_c, 0.78))

    # wall panel seams (subtle vertical lines every ~0.14 of width)
    panel = wall_c if False else None
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    n_panels = max(4, int(aspect * 5))
    for i in range(1, n_panels):
        fx = i / n_panels * W
        if fx < cx:
            top = 0
            bot = base(fx)
        else:
            top = 0
            bot = base(fx)
        od.line([(fx, top), (fx, bot)], fill=(30, 26, 20, 22), width=max(1, SS))
    img = Image.alpha_composite(img.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(img)
    wall_alpha_comp = True

    # wainscot band along both walls
    band_h = 0.105 * H * float(theme.get("wainscot_h", 1.0))
    for pts, col in ((left_poly, wain_c), (right_poly, shade(wain_c, 0.9))):
        x0, x1 = pts[0][0], pts[2][0]
        poly = [(x0, base(x0) - band_h), (x1, base(x1) - band_h), (x1, base(x1)), (x0, base(x0))]
        draw.polygon(poly, fill=col)
        # top rail
        draw.line([(x0, base(x0) - band_h), (x1, base(x1) - band_h)], fill=shade(trim_c, 1.1), width=max(2, 3 * SS))
    # baseboard
    draw.line([(0, base(0)), (cx, cy), (W, base(W))], fill=shade(trim_c, 0.9), width=max(3, 5 * SS))

    # ---------------- window
    win = theme.get("window")
    if win:
        _draw_window(img, draw, win, cx, cy, W, H, base, SS)

    # ---------------- floor
    floor_poly = [(0, base(0)), (cx, cy), (W, base(W)), (W, H), (0, H)]
    floor_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(floor_mask).polygon(floor_poly, fill=255)
    floor_layer = Image.new("RGB", (W, H), floor_c)
    fd = ImageDraw.Draw(floor_layer)
    _draw_floor_texture(fd, floor_kind, floor_c, W, H, SS, cx, cy, base)
    img.paste(floor_layer, (0, 0), floor_mask)
    draw = ImageDraw.Draw(img)

    # contact shadow under walls on the floor
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.line([(0, base(0)), (cx, cy), (W, base(W))], fill=(16, 14, 12, 120), width=int(26 * SS))
    shadow = shadow.filter(ImageFilter.GaussianBlur(16 * SS))
    # keep shadow only below the wall line (on the floor)
    shadow_masked = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow_masked.paste(shadow, (0, 0), floor_mask)
    img = Image.alpha_composite(img.convert("RGBA"), shadow_masked)
    draw = ImageDraw.Draw(img)

    # ---------------- window light pool on floor
    if win:
        _light_pool(img, win, cx, cy, W, H, base, floor_mask, SS)
        draw = ImageDraw.Draw(img)

    # ---------------- rug
    rug = theme.get("rug")
    if rug:
        _draw_rug(img, draw, rug, W, H, SS)
        draw = ImageDraw.Draw(img)

    # ---------------- vignette + paper grain
    img = _vignette(img, 0.22 if not night_flag else 0.34)
    img = _grain(img, 5.0 if not night_flag else 3.0)

    out = img.convert("RGB").resize((w, height), Image.LANCZOS)
    return out


def _grad_poly(img, poly, top_col, bot_col):
    """Fill polygon with a vertical gradient top_col -> bot_col."""
    W, H = img.size
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    ys = [p[1] for p in poly]
    y0, y1 = int(min(ys)) - 1, int(max(ys)) + 1
    grad = np.zeros((H, W, 3), dtype=np.float64)
    t = np.clip((np.arange(H) - y0) / max(1, (y1 - y0)), 0, 1)
    for ch in range(3):
        grad[:, :, ch] = (top_col[ch] * (1 - t) + bot_col[ch] * t)[:, None]
    layer = Image.fromarray(grad.astype(np.uint8))
    img.paste(layer, (0, 0), mask)


def _draw_floor_texture(d, kind, base_c, W, H, SS, cx, cy, base):
    rng = np.random.default_rng(7)
    if kind == "planks":
        # planks run along X (screen slope +0.5/0.866)
        spacing = 0.135 * H  # perpendicular distance ~ plank width
        # build lines of constant v: points along E1 direction. Use screen param:
        # lines parallel to E1: y = k*slope? draw lines with slope +0.5/0.866 across canvas
        slope = 0.5 / 0.866
        step_y = spacing / 0.866
        y = -H
        idx = 0
        while y < 2 * H:
            # strip between this line and next (fill alternate tone)
            if idx % 2 == 0:
                d.polygon([(0, y), (W, y + W * slope), (W, y + W * slope + step_y), (0, y + step_y)], fill=shade(base_c, 1.035))
            else:
                d.polygon([(0, y), (W, y + W * slope), (W, y + W * slope + step_y), (0, y + step_y)], fill=shade(base_c, 0.965))
            d.line([(0, y), (W, y + W * slope)], fill=shade(base_c, 0.72), width=max(1, SS))
            # staggered plank joints (short segments along the other axis)
            off = (idx * 137) % 420 - 120
            for j in range(6):
                x0 = off + j * 420
                if -50 < x0 < W + 50:
                    y0 = y + x0 * slope
                    d.line([(x0, y0), (x0 + 26 * SS, y0 - 15 * SS)], fill=shade(base_c, 0.78), width=max(1, SS))
            y += step_y
            idx += 1
    elif kind == "tiles":
        # diamond tile grid: lines both iso directions
        step = 0.10 * H
        for sign in (+1, -1):
            slope = sign * 0.5 / 0.866
            y = -2 * H
            while y < 3 * H:
                d.line([(0, y), (W, y + W * slope)], fill=shade(base_c, 0.80), width=max(1, SS))
                y += step / 0.866
        # checker subtle variation: squares drawn via iso grid cells - keep simple translucent overlay
        d.rectangle([0, 0, W, H], outline=None)
    else:  # carpet
        pass


def _draw_window(img, draw, win, cx, cy, W, H, base, SS):
    side = win.get("side", "left")
    if side == "left":
        x_a, x_b = cx - float(win.get("span", 0.30)) * W, cx - 0.06 * W
    else:
        x_a, x_b = cx + 0.06 * W, cx + float(win.get("span", 0.30)) * W
    x_a = max(0.02 * W, x_a)
    x_b = min(0.98 * W, x_b)
    win_bot_h = float(win.get("bottom", 0.235)) * H
    win_top_h = float(win.get("height", 0.30)) * H

    def quad(x0, x1, b0, b1, t0, t1):
        return [(x0, base(x0) - b0), (x1, base(x1) - b1), (x1, base(x1) - t1), (x0, base(x0) - t0)]

    # frame
    fr = 7 * SS
    outer = quad(x_a - fr, x_b + fr, win_bot_h - fr, win_bot_h - fr, win_top_h + fr, win_top_h + fr)
    draw.polygon(outer, fill=rgb("#4a3a2b") if not win.get("night") else rgb("#2a2c34"))
    inner = quad(x_a, x_b, win_bot_h, win_bot_h, win_top_h, win_top_h)
    # sky gradient inside the window
    sky_top = rgb(win["sky"])
    sky_bot = mix(sky_top, (255, 255, 255), 0.35)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).polygon(inner, fill=255)
    ys = [p[1] for p in inner]
    y0, y1 = int(min(ys)), int(max(ys))
    grad = np.zeros((img.size[1], img.size[0], 3), dtype=np.float64)
    t = np.clip((np.arange(img.size[1]) - y0) / max(1, y1 - y0), 0, 1)
    for ch in range(3):
        grad[:, :, ch] = (sky_top[ch] * (1 - t) + sky_bot[ch] * t)[:, None]
    img.paste(Image.fromarray(grad.astype(np.uint8)), (0, 0), mask)
    draw = ImageDraw.Draw(img)
    # moon / sun disc
    if win.get("night"):
        mcx = (x_a + x_b) * 0.5 + 0.02 * W
        mcy = base(mcx) - (win_bot_h + win_top_h) * 0.55
        draw.ellipse([mcx - 16 * SS, mcy - 16 * SS, mcx + 16 * SS, mcy + 16 * SS], fill=(226, 232, 240))
        draw.ellipse([mcx - 4 * SS, mcy - 22 * SS, mcx + 22 * SS, mcy - 2 * SS], fill=sky_top)
    # mullions
    bar = max(2, 4 * SS)
    for fx in (0.33, 0.66):
        mx = x_a + (x_b - x_a) * fx
        draw.line([(mx, base(mx) - win_bot_h), (mx, base(mx) - win_top_h)], fill=rgb("#3a3129") if not win.get("night") else rgb("#1c222c"), width=bar)
    my = (win_bot_h + win_top_h) * 0.5
    # horizontal mullion follows the base slope: interpolate between points at same heights
    draw.line([(x_a, base(x_a) - my), (x_b, base(x_b) - my)], fill=rgb("#3a3129") if not win.get("night") else rgb("#1c222c"), width=bar)
    # curtains (optional)
    cur = win.get("curtain")
    if cur:
        cc = rgb(cur)
        cw = 0.035 * W
        for side_x, sign in ((x_a - fr, -1), (x_b + fr, +1)):
            x0 = side_x - cw if sign < 0 else side_x
            x1 = side_x if sign < 0 else side_x + cw
            top_h = win_top_h + 0.03 * H
            poly = [(x0, base(x0) - win_bot_h + 8 * SS), (x1, base(x1) - win_bot_h + 8 * SS),
                    (x1, base(x1) - top_h), (x0, base(x0) - top_h)]
            draw.polygon(poly, fill=shade(cc, 0.92))
            draw.line([(x0, base(x0) - top_h), (x0, base(x0) - win_bot_h + 8 * SS)], fill=shade(cc, 0.72), width=max(1, SS))
            draw.line([(x1, base(x1) - top_h), (x1, base(x1) - win_bot_h + 8 * SS)], fill=shade(cc, 0.72), width=max(1, SS))
            # curtain rod line
        rod_y = win_top_h + 0.03 * H
        rod_x0 = x_a - fr - cw * 1.3
        rod_x1 = x_b + fr + cw * 1.3
        # The rod lies in the wall plane, so both ends follow the wall's slope.
        draw.line([(rod_x0, base(rod_x0) - rod_y), (rod_x1, base(rod_x1) - rod_y)],
                  fill=shade(rgb("#3a3129"), 0.9), width=max(3, 4 * SS))
        r = 4.5 * SS
        for rx in (rod_x0, rod_x1):
            ry = base(rx) - rod_y
            draw.ellipse([rx - r, ry - r, rx + r, ry + r], fill=shade(rgb("#3a3129"), 0.85))
    # soft outer frame shadow
    return img


def _light_pool(img, win, cx, cy, W, H, base, floor_mask, SS):
    side = win.get("side", "left")
    glow = rgb(win["glow"])
    alpha = 62 if not win.get("night") else 46
    pool = Image.new("RGBA", img.size, (0, 0, 0, 0))
    pd = ImageDraw.Draw(pool)
    # a parallelogram of light slanting from the window onto the floor
    if side == "left":
        cx0, cy0 = 0.10 * W, 0.80 * H
        cx1, cy1 = 0.62 * W, 0.98 * H
    else:
        cx0, cy0 = 0.90 * W, 0.80 * H
        cx1, cy1 = 0.38 * W, 0.98 * H
    pd.polygon([(cx0, cy0 - 0.12 * H), (cx1, cy1 - 0.24 * H), (cx1 + 0.08 * W, cy1 + 0.10 * H), (cx0 + 0.10 * W, cy0 + 0.14 * H)],
               fill=glow + (alpha,))
    pool = pool.filter(ImageFilter.GaussianBlur(38 * SS))
    pool_masked = Image.new("RGBA", img.size, (0, 0, 0, 0))
    pool_masked.paste(pool, (0, 0), floor_mask)
    out = Image.alpha_composite(img.convert("RGBA"), pool_masked)
    img.paste(out.convert("RGB"))


def _draw_rug(img, draw, rug, W, H, SS):
    cc = rgb(rug["color"])
    bc = rgb(rug["border"])
    sc = rgb(rug["stripe"])
    c = np.array([rug["center"][0] * W, rug["center"][1] * H])
    a = float(rug["size"][0]) * W   # half extent along E1
    b = float(rug["size"][1]) * H   # half extent along E2
    d1, d2 = E1 * SS * 0.5, E2 * SS * 0.5
    # actually size is in pixels of the axis vectors directly:
    d1 = E1 * a
    d2 = E2 * b
    def poly(scale=1.0, off=(0, 0)):
        o = np.array(off)
        return [tuple(c + o + d1 * scale + d2 * scale * s1) for s1 in ()]  # placeholder
    pts = [tuple(c - d1 - d2), tuple(c + d1 - d2), tuple(c + d1 + d2), tuple(c - d1 + d2)]
    # soft shadow
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([(p[0] + 5 * SS, p[1] + 7 * SS) for p in pts], fill=(10, 8, 6, 70))
    sh = sh.filter(ImageFilter.GaussianBlur(5 * SS))
    img.paste(Image.alpha_composite(img.convert("RGBA"), sh).convert("RGB"))
    draw = ImageDraw.Draw(img)
    draw.polygon(pts, fill=cc)
    # border: inset strips drawn as reduced polygon outline
    def inset(pts, k):
        c0 = np.mean(np.array(pts), axis=0)
        return [tuple(c0 + (np.array(p) - c0) * (1 - k)) for p in pts]
    inner = inset(pts, 0.14)
    draw.line(pts + [pts[0]], fill=bc, width=max(2, 4 * SS), joint="curve")
    draw.line(inner + [inner[0]], fill=sc, width=max(1, 2 * SS), joint="curve")
    # centre stripes
    for k in (-0.28, 0.0, 0.28):
        p1 = c + d1 * k - d2 * 0.72
        p2 = c + d1 * k + d2 * 0.72
        draw.line([tuple(p1), tuple(p2)], fill=sc, width=max(1, 2 * SS))


def _vignette(img, strength):
    arr = np.asarray(img).astype(np.float64)
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    nx = (xx / w - 0.5) * 2
    ny = (yy / h - 0.5) * 2
    r = np.sqrt(nx * nx * 0.75 + ny * ny * 0.75)
    v = np.clip(1 - strength * np.clip(r - 0.45, 0, 2) ** 1.5, 0.4, 1)
    arr *= v[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def _grain(img, amount):
    arr = np.asarray(img).astype(np.float64)
    rng = np.random.default_rng(3)
    n = rng.normal(0, amount, arr.shape[:2])[:, :, None]
    arr = np.clip(arr + n, 0, 255)
    return Image.fromarray(arr.astype(np.uint8))


def main():
    args = sys.argv[1:]
    names = list(THEMES.keys()) if (not args or args == ["all"]) else args
    for name in names:
        if name not in THEMES:
            print("unknown room theme:", name, "(available:", ", ".join(THEMES) + ")")
            continue
        theme = THEMES[name]
        day = render_plate(name, theme, night=False)
        day.save(OUT_DIR / f"{name}_day.png")
        night = render_plate(name, theme, night=True)
        night.save(OUT_DIR / f"{name}_night.png")
        print(f"{name}: {day.size[0]}x{day.size[1]} day+night -> {OUT_DIR.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
