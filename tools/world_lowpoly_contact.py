"""Project Chimera - low-poly world contact sheet (pure Python / Pillow).

Reads docs/world-lowpoly/manifest.json + the Workbench previews it lists and
writes docs/world-lowpoly/contact_sheet.png (2200 px wide charcoal survey
sheet): title block, world master overview + facts panel, the 3 district
previews (buildings placed), and a 6x2 grid of the 12 place previews with
tri counts and "BLOCKOUT - polish one by one" status.  No Blender needed.

Usage (from the repo root):
    python tools/world_lowpoly_contact.py
    python tools/world_lowpoly_contact.py --manifest docs/world-lowpoly/manifest.json --out docs/world-lowpoly/contact_sheet.png
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]

W = 2200
MARGIN = 44
CONTENT_W = W - 2 * MARGIN

# palette (mirrors the art-style contract)
C_BG_TOP = (23, 21, 19)
C_BG_BOT = (15, 14, 13)
C_PANEL = (27, 25, 22)
C_PANEL_2 = (32, 29, 25)
C_LINE = (92, 80, 56)
C_GOLD = (196, 164, 96)
C_GOLD_DIM = (142, 120, 76)
C_CREAM = (222, 212, 188)
C_MUTED = (146, 136, 120)
C_FAINT = (92, 86, 76)
C_TEAL = (111, 148, 140)
C_GREEN = (110, 158, 122)
C_CRIMSON = (168, 86, 82)

FONT_DIRS = [Path("C:/Windows/Fonts"), Path("/usr/share/fonts"), Path("/Library/Fonts"), Path.home() / ".fonts"]
SERIF_CANDIDATES = ["GeorgiaPro-Bold.ttf", "georgiab.ttf", "Georgia.ttf", "DejaVuSerif-Bold.ttf", "timesbd.ttf"]
SERIF_REG_CANDIDATES = ["GeorgiaPro-Regular.ttf", "georgia.ttf", "DejaVuSerif.ttf"]
SERIF_IT_CANDIDATES = ["GeorgiaPro-Italic.ttf", "georgiai.ttf", "DejaVuSerif-Italic.ttf"]
SANS_CANDIDATES = ["segoeui.ttf", "DejaVuSans.ttf", "arial.ttf"]
SANS_BOLD_CANDIDATES = ["segoeuib.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"]
SANS_SEMI_CANDIDATES = ["seguisb.ttf", "segoeuisl.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf"]
MONO_CANDIDATES = ["consola.ttf", "DejaVuSansMono.ttf", "cour.ttf"]
MONO_BOLD_CANDIDATES = ["consolab.ttf", "DejaVuSansMono-Bold.ttf", "courbd.ttf"]


def _find_font(candidates):
    for name in candidates:
        for d in FONT_DIRS:
            p = d / name
            if p.exists():
                return str(p)
    return None


_FONT_FILES = {
    "serif": _find_font(SERIF_CANDIDATES),
    "serif_reg": _find_font(SERIF_REG_CANDIDATES),
    "serif_it": _find_font(SERIF_IT_CANDIDATES),
    "sans": _find_font(SANS_CANDIDATES),
    "sans_bold": _find_font(SANS_BOLD_CANDIDATES),
    "sans_semi": _find_font(SANS_SEMI_CANDIDATES),
    "mono": _find_font(MONO_CANDIDATES),
    "mono_bold": _find_font(MONO_BOLD_CANDIDATES),
}
_FONT_CACHE: dict = {}


def font(key, size):
    ck = (key, int(size))
    if ck not in _FONT_CACHE:
        path = _FONT_FILES.get(key) or _FONT_FILES.get("sans")
        try:
            _FONT_CACHE[ck] = ImageFont.truetype(path, int(size)) if path else ImageFont.load_default(int(size))
        except Exception:
            _FONT_CACHE[ck] = ImageFont.load_default()
    return _FONT_CACHE[ck]


def spaced(draw, x, y, text, fnt, fill, spacing=2.0, anchor_right=False):
    """Letter-spaced label (survey-sheet small caps look). Returns end x."""
    widths = [draw.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + spacing * max(0, len(text) - 1)
    if anchor_right:
        x -= total
    cx = x
    for ch, w in zip(text, widths):
        draw.text((cx, y), ch, font=fnt, fill=fill)
        cx += w + spacing
    return x + total


def rrect(draw, box, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def load_rgb(path: Path):
    im = Image.open(path)
    if im.mode == "RGBA":
        bg = Image.new("RGB", im.size, (22, 20, 18))
        bg.paste(im, mask=im.split()[3])
        return bg
    return im.convert("RGB")


def paste_tile(base: Image.Image, draw: ImageDraw.ImageDraw, img_path: Path, x, y, w, h, radius=8):
    im = load_rgb(img_path).resize((int(w), int(h)), Image.LANCZOS)
    mask = Image.new("L", (int(w), int(h)), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, int(w) - 1, int(h) - 1), radius=radius, fill=255)
    base.paste(im, (int(x), int(y)), mask)
    draw.rounded_rectangle((int(x), int(y), int(x + w - 1), int(y + h - 1)), radius=radius, outline=C_LINE, width=1)


def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


KIND_LABEL = {"building": "BUILDING MASSING", "ground": "DISTRICT GROUND", "interior": "CUTAWAY INTERIOR"}


def build_sheet(manifest_path: Path, out_path: Path):
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    root = manifest_path.resolve().parents[2]
    places = m["places"]
    order = m.get("order") or list(places.keys())
    master = m["master"]
    overviews = m["overviews"]
    pal = m.get("palette", {})

    def absf(rel):
        return root / rel

    # ------------------------------------------------------------------ layout budget
    HEADER_H = 92
    HERO_H = 492
    DIST_H = 388
    PLACE_CAPTION = 46
    PLACE_IMG_H = 250
    PLACE_ROW_H = PLACE_IMG_H + PLACE_CAPTION
    FOOTER_H = 30
    gap_a, gap_b, gap_c = 12, 14, 14
    H = MARGIN + HEADER_H + gap_a + HERO_H + gap_b + DIST_H + gap_c + (PLACE_ROW_H * 2 + 12) + 12 + FOOTER_H + MARGIN

    base = Image.new("RGB", (W, int(H)), C_BG_TOP)
    # subtle vertical gradient
    grad = ImageDraw.Draw(base)
    for row in range(int(H)):
        t = row / max(1, H - 1)
        col = tuple(int(C_BG_TOP[i] + (C_BG_BOT[i] - C_BG_TOP[i]) * t) for i in range(3))
        grad.line([(0, row), (W, row)], fill=col)
    d = ImageDraw.Draw(base)
    # thin gold frame
    d.rectangle((MARGIN - 16, MARGIN - 16, W - MARGIN + 15, int(H) - MARGIN + 15), outline=(52, 46, 36), width=1)

    x0 = MARGIN
    y = MARGIN

    # ------------------------------------------------------------------ header
    spaced(d, x0, y, "PROJECT CHIMERA  ·  LOW-POLY WORLD MASSING  ·  SURVEY SHEET 1 / 1", font("sans_semi", 13), C_GOLD, 2.2)
    d.text((x0 - 2, y + 22), "World Blockout Survey — Campus, Courtyard & Old Town", font=font("serif", 43), fill=C_CREAM)
    sub = "12 places  ·  8 building massings + 3 district grounds + 1 cutaway interior  ·  orthographic 3/4 Workbench previews on #1a1816"
    d.text((x0, y + 72), sub, font=font("sans", 14), fill=C_MUTED)

    # right stats
    total_place_tris = sum(int(places[p]["counts"]["tris"]) for p in order if p in places)
    master_tris = int(master["counts"]["tris"])
    stats = [("12", "PLACES"), ("8", "BUILDINGS"), ("3", "GROUNDS"), ("1", "INTERIOR")]
    sx = W - MARGIN
    for val, lab in reversed(stats):
        lw = max(d.textlength(lab, font=font("sans", 10)) + 3 * len(lab), 44)
        sx -= max(56, lw)
        d.text((sx + 2, y - 2), val, font=font("serif", 32), fill=C_CREAM)
        spaced(d, sx + 3, y + 40, lab, font("sans", 10), C_GOLD, 2.0)
        sx -= 18
    d.line([(x0, y + HEADER_H - 6), (W - MARGIN, y + HEADER_H - 6)], fill=(70, 60, 44), width=1)
    y += HEADER_H + gap_a

    # ------------------------------------------------------------------ hero: world overview + facts panel
    hero_left_w = 1228
    hero_right_x = x0 + hero_left_w + 18
    hero_right_w = W - MARGIN - hero_right_x
    world_file = absf(master["files"]["preview"])
    world_w = hero_left_w
    world_h = int(round(world_w * 760.0 / 2000.0))  # 467
    paste_tile(base, d, world_file, x0, y, world_w, world_h, radius=10)
    # caption row under the world image
    cy = y + world_h + 8
    spaced(d, x0 + 2, cy, "WORLD MASTER  ·  380 × 90 M AT PLAN COORDINATES", font("sans_semi", 12), C_CREAM, 1.8)
    d.text((x0 + world_w - 2, cy - 2), f"{master_tris:,} tris  ·  {master['counts']['objects']:,} objects  ·  ortho az 30° / el 30°",
           font=font("mono", 12), fill=C_GOLD, anchor="ra")

    # facts panel
    px0, py0, px1, py1 = hero_right_x, y, W - MARGIN, y + HERO_H
    rrect(d, (px0, py0, px1, py1), 10, fill=C_PANEL, outline=C_LINE, width=1)
    fx = px0 + 22
    fy = py0 + 16
    spaced(d, fx, fy, "WORLD MASTER — FACTS & CONVENTION", font("sans_semi", 12), C_GOLD, 2.0)
    fy += 24
    d.text((fx, fy), "One 380 × 90 m canvas", font=font("serif", 24), fill=C_CREAM)
    d.text((fx, fy + 32), "10 world px = 1 m  ·  X = px/10, Y = (900 − py)/10  ·  +Y = north, doors face −Y", font=font("sans", 12), fill=C_MUTED)
    fy += 60
    # mini stat cards
    card_w = (hero_right_w - 44 - 2 * 10) / 3.0
    cards = [("MASTER TRIS", f"{master_tris:,}"), ("PLACE TRIS", f"{total_place_tris:,}"),
             ("TRIS BUDGET", "≤ 100k master")]
    for i, (lab, val) in enumerate(cards):
        cx0 = fx + i * (card_w + 10)
        rrect(d, (cx0, fy, cx0 + card_w, fy + 54), 6, fill=C_PANEL_2, outline=(64, 56, 44), width=1)
        spaced(d, cx0 + 10, fy + 8, lab, font("sans", 9), C_GOLD_DIM, 1.6)
        d.text((cx0 + 10, fy + 22), val, font=font("mono_bold", 17), fill=C_CREAM)
    fy += 68
    spaced(d, fx, fy, "DISTRICTS  ·  GROUND + PLACED BUILDINGS", font("sans_semi", 11), C_GOLD, 1.8)
    fy += 22
    for dname in ("campus", "courtyard", "town"):
        gid = {"campus": "campus_ground", "courtyard": "courtyard_garden", "town": "town_street"}[dname]
        ov = overviews.get(f"district_{dname}", {})
        gp = places.get(gid, {})
        dcol = {"campus": C_TEAL, "courtyard": C_GREEN, "town": C_GOLD}[dname]
        rrect(d, (fx, fy + 3, fx + 8, fy + 15), 2, fill=dcol)
        d.text((fx + 16, fy), dname.upper(), font=font("sans_bold", 12), fill=C_CREAM)
        bcount = sum(1 for p in order if p in places and places[p].get("kind") == "building" and places[p].get("district") == dname)
        info = f"{'140' if dname == 'campus' else '120'} × 90 m  ·  {bcount} buildings  ·  ground {int(gp.get('counts', {}).get('tris', 0)):,} tris  ·  preview {ov.get('width', '?')}×{ov.get('height', '?')}"
        d.text((fx + 128, fy + 1), info, font=font("mono", 11), fill=C_MUTED)
        fy += 22
    fy += 8
    spaced(d, fx, fy, "SEAM GATES  ·  EXACT OPENINGS", font("sans_semi", 11), C_GOLD, 1.8)
    fy += 22
    seam_lines = [
        ("Campus ↔ Courtyard", "X = 140 m  ·  Y 36.8 .. 53.2 m", "open arch", C_TEAL),
        ("Courtyard ↔ Town", "X = 260 m  ·  Y 31.0 .. 47.0 m", "iron gate (planned)", C_GOLD),
    ]
    for title, pos, st, col in seam_lines:
        d.text((fx, fy), title, font=font("sans_bold", 12), fill=C_CREAM)
        d.text((fx + 150, fy + 1), pos, font=font("mono", 11), fill=C_MUTED)
        tp = d.textlength(st, font=font("sans", 11))
        d.text((px1 - 20 - tp, fy + 1), st, font=font("sans", 11), fill=col)
        fy += 21
    fy += 8
    spaced(d, fx, fy, "PALETTE  ·  #1a1816 CHARCOAL / #ded4bc CREAM / #c4a460 BRASS / #4e7470 TEAL", font("sans_semi", 11), C_GOLD, 1.4)
    fy += 22
    sw_keys = ["void", "charcoal", "slate_dark", "brick", "brick_dark", "crimson", "teal", "teal_dark", "cream", "stone",
               "brass", "amber", "wood_dark", "grass", "leaf_gold", "path", "cobble", "water"]
    n_sw = len(sw_keys)
    sw_w = (hero_right_w - 44 - (n_sw - 1) * 5) / n_sw
    for i, key in enumerate(sw_keys):
        hx = pal.get(key, "#000000")
        rrect(d, (fx + i * (sw_w + 5), fy, fx + i * (sw_w + 5) + sw_w, fy + 18), 3, fill=hex_to_rgb(hx), outline=(60, 54, 44), width=1)
    y += HERO_H + gap_b

    # ------------------------------------------------------------------ district previews row
    dist_names = ["campus", "courtyard", "town"]
    dt_w = (CONTENT_W - 2 * 14) / 3.0
    dt_img_h = 338
    for i, dname in enumerate(dist_names):
        ov = overviews.get(f"district_{dname}")
        if not ov:
            continue
        dx0 = x0 + i * (dt_w + 14)
        paste_tile(base, d, absf(ov["file"]), dx0, y, dt_w, dt_img_h, radius=10)
        d.text((dx0 + 2, y + dt_img_h + 8), f"0{i + 1}", font=font("mono_bold", 12), fill=C_GOLD)
        d.text((dx0 + 30, y + dt_img_h + 5), {"campus": "Crestwood Campus", "courtyard": "Walled Courtyard", "town": "Old Town — Wharf Street"}[dname],
               font=font("serif", 17), fill=C_CREAM)
        nb = sum(1 for p in order if p in places and places[p].get("kind") == "building" and places[p].get("district") == dname)
        meta = f"ground + {nb} buildings  ·  {ov.get('width')}×{ov.get('height')}"
        d.text((dx0 + dt_w - 2, y + dt_img_h + 10), meta, font=font("mono", 11), fill=C_MUTED, anchor="ra")
    y += DIST_H + gap_c

    # ------------------------------------------------------------------ places grid 6 x 2
    COLS = 6
    GAP = 12
    tw = (CONTENT_W - (COLS - 1) * GAP) / COLS
    for idx, pid in enumerate(order[:12]):
        p = places.get(pid)
        if not p:
            continue
        col = idx % COLS
        row = idx // COLS
        px = x0 + col * (tw + GAP)
        py = y + row * (PLACE_ROW_H + 12)
        prev = absf(p["files"]["preview"])
        if prev.exists():
            paste_tile(base, d, prev, px, py, tw, PLACE_IMG_H, radius=8)
        else:
            rrect(d, (px, py, px + tw, py + PLACE_IMG_H), 8, fill=C_PANEL, outline=C_LINE, width=1)
            d.text((px + tw / 2, py + PLACE_IMG_H / 2), "preview missing", font=font("sans", 11), fill=C_CRIMSON, anchor="mm")
        # caption block
        cy = py + PLACE_IMG_H + 7
        d.text((px + 1, cy - 1), f"{idx + 1:02d}", font=font("mono_bold", 11), fill=C_GOLD)
        name = p.get("name", pid)
        # shorten long names for tile captions
        short = {"Crestwood Hall": "Crestwood Hall", "Crestwood University": "Crestwood University", "University Library": "University Library",
                 "Computing Annex": "Computing Annex", "Police Station": "Police Station", "St. Mercy Hospital": "St. Mercy Hospital",
                 "The Rusty Anchor": "The Rusty Anchor", "Ivy Court Apartments — Your Room": "Ivy Court Apartments",
                 "Crestwood Campus Grounds": "Campus Grounds", "Walled Courtyard Garden": "Courtyard Garden",
                 "Old Town - Wharf Street": "Town — Wharf Street", "Crestwood Hall - Ground Floor Cutaway": "Crestwood Hall Interior"}
        title = short.get(name, name)
        # fit title in tile width
        for fs in (15, 14, 13, 12):
            if d.textlength(title, font=font("serif", fs)) <= tw - 68:
                break
        d.text((px + 24, cy - 2), title, font=font("serif", fs), fill=C_CREAM)
        d.text((px + tw - 1, cy + 1), f"{p['counts']['tris']:,} tris", font=font("mono_bold", 11), fill=C_GOLD, anchor="ra")
        sub = f"{KIND_LABEL.get(p.get('kind', ''), p.get('kind', '').upper())}  ·  {p.get('district', '')}  ·  {p.get('job', '')}"
        d.text((px + 24, cy + 17), sub, font=font("sans", 10), fill=C_MUTED)
        st = p.get("status", "blockout").upper()
        stw = d.textlength(st, font=font("sans_bold", 9))
        rrect(d, (px + tw - stw - 14, cy + 15, px + tw, cy + 31), 8, fill=(46, 40, 30), outline=C_GOLD_DIM, width=1)
        d.text((px + tw - 7 - stw / 2, cy + 17), st, font=font("sans_bold", 9), fill=C_GOLD)
    y += PLACE_ROW_H * 2 + 12 + 12

    # ------------------------------------------------------------------ footer
    d.line([(x0, y), (W - MARGIN, y)], fill=(64, 56, 44), width=1)
    d.text((x0, y + 8), "All 12 places: BLOCKOUT — polish one by one.  Edit builder  →  blender -b --factory-startup --python tools/blender/world_lowpoly_factory.py -- place <id>  →  review previews/<id>.png  →  iterate.",
           font=font("sans", 12), fill=C_MUTED)
    d.text((W - MARGIN, y + 8), "low-poly massing models · not final in-game art", font=font("serif_it", 12), fill=C_GOLD, anchor="ra")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    base.save(out_path, optimize=True)
    print(f"CONTACT_SHEET {out_path} {base.size[0]}x{base.size[1]}")
    return base.size


def main():
    ap = argparse.ArgumentParser(description="Build the low-poly world contact sheet from manifest.json + previews.")
    ap.add_argument("--manifest", default=str(ROOT / "docs" / "world-lowpoly" / "manifest.json"))
    ap.add_argument("--out", default=str(ROOT / "docs" / "world-lowpoly" / "contact_sheet.png"))
    args = ap.parse_args()
    build_sheet(Path(args.manifest), Path(args.out))


if __name__ == "__main__":
    sys.exit(main())
