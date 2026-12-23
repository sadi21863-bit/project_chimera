"""Pack character_factory frames into a Godot SpriteFrames .tres (J21 helper).

Reads ``%TEMP%/opencode/character_factory/<char>/<mode>/metadata.json`` plus the
96x96 RGBA frames written by ``tools/blender/character_factory.py`` and writes a
SpriteFrames resource using the same embedded-Image layout as the existing
``godot/resources/sprite_frames/*.tres`` files (RGBA8 Image + ImageTexture per
frame, animations named ``<anim>_<direction>``).

This script is intentionally NOT wired into the repo resources yet.  It refuses
to write into ``godot/resources/sprite_frames/`` unless you pass
``--allow-existing-overwrite`` explicitly, and by default it writes the .tres
next to the source frames.

Usage:
    python tools/character_frames_to_godot.py --char detective --mode draft
    python tools/character_frames_to_godot.py --char detective --mode final --out C:/tmp/detective_new.tres
    python tools/character_frames_to_godot.py --char alex --mode final --diagonals
    python tools/character_frames_to_godot.py --char detective --mode final --dirs cardinal --anims idle,walk

Options:
    --src DIR     directory holding metadata.json + frames/ (overrides --char/--mode lookup)
    --char ID     character id (default: detective)
    --mode NAME   draft|final (default: final)
    --out PATH    output .tres (default: <src>/<char>_sprite_frames.tres)
    --dirs LIST   comma list of directions or "cardinal" (down,left,right,up) or "all" (8 dirs)
    --diagonals   include the 4 diagonal directions in addition to the cardinals
    --anims LIST  comma list of animations (default: every animation in metadata)
    --allow-existing-overwrite  permit overwriting a file under godot/resources/sprite_frames/
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(os.environ.get("TEMP", os.environ.get("TMP", "/tmp"))) / "opencode"
FACTORY_ROOT = TMP / "character_factory"
RESOURCE_DIR_DEFAULT = ROOT / "godot" / "resources" / "sprite_frames"

CARDINAL = ["down", "left", "right", "up"]
ALL_DIRS = ["down", "down_left", "left", "up_left", "up", "up_right", "right", "down_right"]


def frame_name(anim: str, direction: str, index: int) -> str:
    return f"{anim}_{direction}_{index}"


def load_frames(src: Path, anim: str, direction: str, count: int, cell: tuple[int, int]):
    out = []
    for i in range(count):
        name = frame_name(anim, direction, i)
        p = src / "frames" / f"{name}.png"
        if not p.exists():
            raise SystemExit(f"missing frame: {p}")
        im = Image.open(p).convert("RGBA")
        if im.size != cell:
            raise SystemExit(f"frame {p.name} is {im.size}, expected {cell} (metadata cell_size)")
        out.append((name, im))
    return out


def build_tres(char: str, metadata: dict, anim_blocks: list[tuple[str, dict, list[tuple[str, Image.Image]]]]) -> str:
    lines: list[str] = ['[gd_resource type="SpriteFrames" format=3]', ""]
    # sub_resources first (Image + ImageTexture per unique frame), in emission order
    frame_ids: dict[str, tuple[str, str]] = {}
    idx = 0
    for anim_name, info, frames in anim_blocks:
        for name, im in frames:
            if name in frame_ids:
                continue
            img_id = f"Image_{char}_{idx}"
            tex_id = f"ImageTexture_{char}_{idx}"
            frame_ids[name] = (img_id, tex_id)
            w, h = im.size
            raw = im.tobytes()  # RGBA8, row-major
            nums = ", ".join(str(b) for b in raw)
            lines.append(f'[sub_resource type="Image" id="{img_id}"]')
            lines.append("data = {")
            lines.append(f'"data": PackedByteArray({nums}),')
            lines.append('"format": "RGBA8",')
            lines.append(f'"height": {h},')
            lines.append('"mipmaps": false,')
            lines.append(f'"width": {w}')
            lines.append("}")
            lines.append("")
            lines.append(f'[sub_resource type="ImageTexture" id="{tex_id}"]')
            lines.append(f'image = SubResource("{img_id}")')
            lines.append("")
            idx += 1
    lines.append("[resource]")
    lines.append("animations = [{")
    for bi, (anim_name, info, frames) in enumerate(anim_blocks):
        lines.append('"frames": [{')
        for fi, (name, _im) in enumerate(frames):
            lines.append('"duration": 1.0,')
            lines.append(f'"texture": SubResource("{frame_ids[name][1]}")')
            lines.append("}, {" if fi < len(frames) - 1 else "}],")
        loop = 1 if info.get("loop", True) else 0
        speed = float(info.get("fps", 8.0))
        lines.append(f'"loop": {loop},')
        lines.append(f'"name": &"{anim_name}",')
        lines.append(f'"speed": {speed}')
        lines.append("}, {" if bi < len(anim_blocks) - 1 else "}]")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Pack character_factory frames into a Godot SpriteFrames .tres")
    ap.add_argument("--src", default="", help="directory containing metadata.json and frames/")
    ap.add_argument("--char", default="detective")
    ap.add_argument("--mode", default="final", choices=["draft", "final"])
    ap.add_argument("--out", default="")
    ap.add_argument("--dirs", default="cardinal", help="comma list, 'cardinal' or 'all'")
    ap.add_argument("--diagonals", action="store_true", help="add the 4 diagonal directions")
    ap.add_argument("--anims", default="all", help="comma list or 'all'")
    ap.add_argument("--allow-existing-overwrite", action="store_true")
    args = ap.parse_args(argv)

    if args.src:
        src = Path(args.src).resolve()
        metadata = json.loads((src / "metadata.json").read_text(encoding="utf-8"))
        char = metadata.get("character", args.char)
    else:
        char = args.char
        src = FACTORY_ROOT / char / args.mode
        meta_path = src / "metadata.json"
        if not meta_path.exists():
            raise SystemExit(
                f"metadata not found: {meta_path}\nRun tools/blender/character_factory.py for '{char}' ({args.mode}) first."
            )
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))

    available_dirs = list(metadata.get("directions", []))
    available_anims = list(metadata.get("animations", {}).keys())
    anim_specs = metadata.get("animations", {})
    cell = tuple(metadata.get("cell_size", [96, 96]))

    diagonals = [d for d in ALL_DIRS if d not in CARDINAL]
    if args.dirs == "all":
        wanted_dirs = [d for d in ALL_DIRS if d in available_dirs]
    elif args.dirs == "cardinal":
        wanted_dirs = [d for d in CARDINAL if d in available_dirs]
    else:
        wanted_dirs = [d.strip() for d in args.dirs.split(",") if d.strip()]
    if args.diagonals:
        for d in diagonals:
            if d in available_dirs and d not in wanted_dirs:
                wanted_dirs.append(d)
    bad = [d for d in wanted_dirs if d not in available_dirs]
    if bad:
        raise SystemExit(f"directions not present in {src}: {bad} (available: {available_dirs})")

    if args.anims == "all":
        wanted_anims = [a for a in available_anims]
    else:
        wanted_anims = [a.strip() for a in args.anims.split(",") if a.strip()]
        bad = [a for a in wanted_anims if a not in available_anims]
        if bad:
            raise SystemExit(f"animations not present in {src}: {bad} (available: {available_anims})")

    # Emit per-direction blocks (down first), idle -> walk -> talk inside each block.
    # This keeps `idle_down` first like the legacy resources while adding every
    # other direction/animation with the usual `<anim>_<dir>` names.
    anim_blocks: list[tuple[str, dict, list[tuple[str, Image.Image]]]] = []
    for d in wanted_dirs:
        for a in wanted_anims:
            info = anim_specs[a]
            frames = load_frames(src, a, d, int(info["frames"]), cell)
            anim_blocks.append((f"{a}_{d}", info, frames))

    out_path = Path(args.out).resolve() if args.out else (src / f"{char}_sprite_frames.tres")
    try:
        out_resolved = out_path.resolve()
        res_dir = RESOURCE_DIR_DEFAULT.resolve()
        under_godot_resources = res_dir == out_resolved.parent or res_dir in out_resolved.parents
    except OSError:
        under_godot_resources = False
    if under_godot_resources and not args.allow_existing_overwrite:
        raise SystemExit(
            f"refusing to write into {RESOURCE_DIR_DEFAULT} without --allow-existing-overwrite (out={out_path})"
        )

    tres = build_tres(char, metadata, anim_blocks)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(tres, encoding="utf-8", newline="\n")
    n_frames = len({name for _, _, frames in anim_blocks for name, _ in frames})
    print(
        f"WROTE {out_path} | char={char} mode={metadata.get('mode')} cell={cell[0]}x{cell[1]} "
        f"animations={len(anim_blocks)} unique_frames={n_frames} animations={[b[0] for b in anim_blocks]}"
    )
    if not under_godot_resources:
        print("NOTE: wrote outside godot/resources/sprite_frames; existing resources were not touched.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
