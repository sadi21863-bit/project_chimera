"""Composite raw RGBA room renders onto the charcoal diorama background.

J07+ room plates are rendered by tools/blender/room_factory.py with a transparent
film (so the diorama floats on charcoal per the art style contract) into
%TEMP%/opencode/raw_<room>_<view>_<mode>.png. This script adds:
  - charcoal #1e1c19 background with a soft centre lift + vignette,
  - a soft drop shadow + tight contact shadow under the diorama,
  - PNG optimisation.

Draft composites go to %TEMP%/opencode/room_preview/ (never touch assets);
final composites go to godot/assets/2d/rooms/<room>_<view>.png.

Usage: python tools/finish_room_plate.py <room_id> [draft|final]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(os.environ.get("TEMP", "/tmp")) / "opencode"
PREVIEW_DIR = TMP / "room_preview"
OUT_DIR = ROOT / "godot" / "assets" / "2d" / "rooms"
VIEWS = ("day", "night", "overhead")


def finish_plate(raw_path: Path, out_path: Path) -> None:
    im = Image.open(raw_path).convert("RGBA")
    w, h = im.size
    s = h / 600.0  # design was authored for 720x600

    # --- charcoal background: subtle centre lift then radial vignette
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.5) / (w * 0.5)
    ny = (yy - h * 0.5) / (h * 0.5)
    r = np.sqrt(nx * nx + ny * ny * 0.82)
    # keep the outer border at exactly the base charcoal so the in-engine
    # CutawayVoid surround (Color8(26,24,22) = #1a1816) blends seamlessly
    base = np.array([0x1A, 0x18, 0x16], np.float32)
    lift = np.array([0x2C, 0x28, 0x23], np.float32)
    t = np.clip(1.0 - r / 1.12, 0.0, 1.0) ** 2.0
    bg = base[None, None, :] + (lift - base)[None, None, :] * (0.62 * t[..., None])
    rng = np.random.default_rng(3)
    bg = bg + rng.normal(0.0, 0.8, bg.shape).astype(np.float32)
    bg = np.clip(bg, 0, 255)

    # --- alpha
    alpha = np.asarray(im.getchannel("A"), dtype=np.float32) / 255.0

    # soft offset drop shadow under the diorama
    dy = max(1, int(round(9 * s)))
    a = np.zeros_like(alpha)
    if dy < h:
        a[dy:, :] = alpha[:-dy, :]
    a_img = Image.fromarray(np.clip(a * 255.0, 0, 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(max(1.0, 12.0 * s))
    )
    shadow = np.asarray(a_img, dtype=np.float32) / 255.0
    bg = bg * (1.0 - 0.58 * shadow[..., None])

    # tight contact shade
    c_img = Image.fromarray(np.clip(alpha * 255.0, 0, 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(max(1.0, 3.5 * s))
    )
    contact = np.asarray(c_img, dtype=np.float32) / 255.0
    bg = bg * (1.0 - 0.22 * contact[..., None])

    rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
    a3 = alpha[..., None]
    out = rgb * a3 + bg * (1.0 - a3)
    out = np.clip(out, 0, 255).astype(np.uint8)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out, "RGB").save(out_path, optimize=True)


def main() -> int:
    argv = sys.argv[1:]
    if not argv:
        print("usage: finish_room_plate.py <room_id> [draft|final]")
        return 2
    room = argv[0]
    mode = argv[1] if len(argv) > 1 else "final"
    out_dir = PREVIEW_DIR if mode == "draft" else OUT_DIR
    done = 0
    for view in VIEWS:
        raw = TMP / f"raw_{room}_{view}_{mode}.png"
        if not raw.exists():
            print(f"skip (missing raw): {raw}")
            continue
        out = out_dir / f"{room}_{view}.png"
        finish_plate(raw, out)
        print(f"wrote {out} ({out.stat().st_size:,} bytes)")
        done += 1
    return 0 if done else 1


if __name__ == "__main__":
    raise SystemExit(main())
