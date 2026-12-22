"""Normalize Blender prop renders into 320x320 anchored sprites.

Input : <raw_dir>/<name>.png   (640x640 RGBA, orthographic, transparent film)
Output: godot/assets/2d/dorm_props/<name>.png (320x320 RGBA, bottom-anchored)

Steps: downsample 2x (Lanczos), crop to alpha bbox, scale down only if the
sprite would not fit the 320 canvas, center horizontally at 160 and place the
lowest opaque pixel at 0.87 * 320 (the shared ground anchor used by every dorm
prop sprite).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "godot" / "assets" / "2d" / "dorm_props"
RAW_DIR = Path(os.environ.get("TEMP", "/tmp")) / "chimera_blender_raw"

SIZE = 320
ANCHOR_Y = 0.87 * SIZE
MAX_W = 0.94 * SIZE
MAX_H = 0.86 * SIZE


def normalize(raw_path: Path) -> Image.Image:
    im = Image.open(raw_path).convert("RGBA")
    if im.size != (SIZE, SIZE):
        im = im.resize((SIZE, SIZE), Image.LANCZOS)
    a = np.asarray(im)[:, :, 3]
    ys, xs = np.where(a > 10)
    if len(xs) == 0:
        raise SystemExit(f"empty alpha in {raw_path}")
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    crop = im.crop((x0, y0, x1, y1))
    cw, ch = crop.size
    scale = min(1.0, MAX_W / cw, MAX_H / ch)
    if scale < 1.0:
        crop = crop.resize((max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))), Image.LANCZOS)
        cw, ch = crop.size
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    px = int(round(SIZE / 2 - cw / 2))
    py = int(round(ANCHOR_Y - ch))
    # alpha_composite offset handling for negative px/py
    src_x = max(0, -px)
    src_y = max(0, -py)
    dst_x = max(0, px)
    dst_y = max(0, py)
    w = min(cw - src_x, SIZE - dst_x)
    h = min(ch - src_y, SIZE - dst_y)
    if w > 0 and h > 0:
        canvas.alpha_composite(crop.crop((src_x, src_y, src_x + w, src_y + h)), (dst_x, dst_y))
    return canvas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--raw-dir", default=str(RAW_DIR))
    a = ap.parse_args()
    raw = Path(a.raw_dir)
    names = a.names or sorted(p.stem for p in raw.glob("*.png"))
    if not names:
        print("no raw renders in", raw)
        return 1
    for n in names:
        src = raw / f"{n}.png"
        if not src.exists():
            print("missing raw:", src)
            continue
        out = normalize(src)
        dst = OUT_DIR / f"{n}.png"
        out.save(dst)
        arr = np.asarray(out)[:, :, 3]
        ys, xs = np.where(arr > 10)
        print(f"{n}: bbox=({xs.min()},{ys.min()})-({xs.max()},{ys.max()}) -> {dst.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
