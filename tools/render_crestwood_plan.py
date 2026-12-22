"""Render the Crestwood Hall floor-plan image for the map dashboard.

Reads docs/crestwood_layout.json and draws a blueprint-style plan:
  - charcoal background, rooms filled with their color-bible floor hues
  - orange outline for accessible/current areas, gold hairline grid
  - doors as gold gaps/arcs, labels for every room, legend, entrance arrow
Output: godot/assets/2d/world/crestwood_hall_plan.png (1280x720)
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
layout = json.loads((ROOT / "docs" / "crestwood_layout.json").read_text(encoding="utf-8"))
OUT = ROOT / "godot" / "assets" / "2d" / "world"
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1280, 720
BG = (22, 21, 20)
PANEL = (32, 30, 27)
LINE = (196, 164, 96)
ACCENT = (242, 210, 122)
MUTED = (150, 140, 122)

FLOOR = {
    "alex": (120, 92, 66), "jordan": (91, 68, 50), "sam": (86, 88, 89), "riley": (126, 128, 124),
    "morgan": (110, 86, 62), "casey": (122, 94, 64), "daniel": (76, 60, 45),
    "lobby": (104, 100, 92), "kitchen": (112, 108, 94), "common": (116, 90, 68),
    "bathroom": (102, 112, 116), "stairs": (70, 76, 82),
}
NAMES = {
    "alex": "ALEX", "jordan": "JORDAN", "sam": "SAM", "riley": "RILEY", "morgan": "MORGAN",
    "casey": "CASEY", "daniel": "DANIEL", "lobby": "LOBBY", "kitchen": "KITCHEN",
    "common": "COMMON ROOM", "bathroom": "BATHROOM", "stairs": "STAIRS",
}

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)
# scale: building 32x18 m -> plan area x 60..1220, y 70..650
sx0, sy0 = 60.0, 70.0
sx = (1220.0 - 60.0) / 32.0
sy = (650.0 - 70.0) / 18.0

def px(xm): return sx0 + xm * sx
def py(ym): return sy0 + (18.0 - ym) * sy  # north at top, entrance at bottom (matches render)

def rect(room):
    ys = sorted((py(room["y0"]), py(room["y1"])))
    return [px(room["x0"]), ys[0], px(room["x1"]), ys[1]]

# subtle grid
for i in range(0, 33, 2):
    d.line([(px(i), py(0)), (px(i), py(18))], fill=(44, 41, 36))
for j in range(0, 19, 2):
    d.line([(px(0), py(j)), (px(32), py(j))], fill=(44, 41, 36))

# corridor
cy0, cy1 = sorted((py(7.5), py(10.0)))
d.rectangle([px(0.8), cy0, px(31.2), cy1], fill=(60, 46, 38), outline=LINE, width=2)
d.text((px(2.0), py(8.15) - 6), "CORRIDOR", fill=ACCENT)

# rooms
for rid, room in layout["rooms"].items():
    col = FLOOR.get(rid, (80, 74, 64))
    d.rectangle(rect(room), fill=col, outline=LINE, width=3)
    # inner highlight
    r = rect(room)
    d.rectangle([r[0] + 4, r[1] + 4, r[2] - 4, r[3] - 4], outline=tuple(min(255, c + 30) for c in col), width=1)
    label = NAMES.get(rid, rid.upper())
    tw = d.textlength(label)
    cx = (r[0] + r[2]) / 2 - tw / 2
    cy = (r[1] + r[3]) / 2 - 8
    d.rectangle([cx - 8, cy - 4, cx + tw + 8, cy + 16], fill=(20, 19, 18))
    d.text((cx, cy), label, fill=ACCENT)

# doors (gold bars) from layout (metres positions)
for door in layout["doors"] + [layout["front_door"]]:
    xm, ym = door["pos_m"]
    w = door.get("width", 1.0)
    if door["room"] == "campus":
        d.rectangle([px(xm - w / 2), py(ym) - 5, px(xm + w / 2), py(ym) + 5], fill=ACCENT)
        d.text((px(xm) - 36, py(ym) + 12), "FRONT DOOR", fill=ACCENT)
    else:
        d.rectangle([px(xm - w / 2), py(ym) - 3, px(xm + w / 2), py(ym) + 3], fill=ACCENT)

# stair treads
st = layout["rooms"].get("stairs")
if st:
    x0, y0, x1, y1 = st["x0"], st["y0"], st["x1"], st["y1"]
    for k in range(9):
        yy = y0 + 0.8 + k * 0.5
        if yy < y1 - 0.4:
            d.line([(px(x0 + 0.8), py(yy)), (px(x1 - 0.8), py(yy))], fill=(180, 190, 200), width=2)

# legend + title
d.rectangle([60, 18, 1220, 52], fill=PANEL, outline=(90, 74, 48))
d.text((76, 28), "CRESTWOOD HALL  ·  GROUND FLOOR PLAN", fill=ACCENT)
d.text((960, 28), "FLOOR 1  ·  12 SPACES", fill=MUTED)
legend = [("ROOM", (120, 92, 66)), ("CORRIDOR", (60, 46, 38)), ("DOOR", ACCENT), ("STAIRS", (180, 190, 200))]
lx = 76
for name, col in legend:
    d.rectangle([lx, 676, lx + 16, 692], fill=col, outline=LINE)
    d.text((lx + 24, 678), name, fill=MUTED)
    lx += 130
d.text((1040, 678), "N ↑  FRONT ENTRANCE (SOUTH)", fill=MUTED)

img.save(OUT / "crestwood_hall_plan.png")
print("plan saved", OUT / "crestwood_hall_plan.png")
