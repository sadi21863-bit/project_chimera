#!/usr/bin/env python3
"""
Integrates pixelinterior furniture sprites and Pipoya RPG tileset into the
Godot project. Copies assets into the project tree and patches bedroom .tscn
files with Sprite2D furniture nodes.

Usage:
    python scripts/integrate_furniture.py
"""
from __future__ import annotations

import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GODOT = PROJECT_ROOT / "godot"
ASSETS_DUMP = PROJECT_ROOT / "asset dump" / "free-packs" / "extracted"

FURNITURE_ASSETS = GODOT / "assets" / "furniture"
TILESETS_ASSETS = GODOT / "assets" / "tilesets"

PIXELINTERIOR_BR = ASSETS_DUMP / "pixelinterior_BR_v1.1"
PIXELINTERIOR_LRK = ASSETS_DUMP / "pixelinterior_LRK_v1.1"
PIXELINTERIOR_BA = ASSETS_DUMP / "pixelinterior_BA_v1.0"
PIPOYA_TILESET = ASSETS_DUMP / "Pipoya RPG Tileset 32x32"

BEDROOM_SCENE = GODOT / "scenes" / "dorm" / "bedroom_1.tscn"


def copy_file(src: Path, dst: Path) -> None:
    if dst.exists():
        print(f"  [skip] {dst.name} already exists")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    print(f"  [copy] {dst.name}")


def copy_pixelinterior() -> None:
    print("\n=== Copying pixelinterior bedroom furniture ===")
    for f in PIXELINTERIOR_BR.glob("*.png"):
        copy_file(f, FURNITURE_ASSETS / "bedroom" / f.name)

    print("\n=== Copying pixelinterior living room / kitchen furniture ===")
    for f in PIXELINTERIOR_LRK.glob("*.png"):
        copy_file(f, FURNITURE_ASSETS / "living_kitchen" / f.name)

    print("\n=== Copying pixelinterior bathroom furniture ===")
    for f in PIXELINTERIOR_BA.glob("*.png"):
        copy_file(f, FURNITURE_ASSETS / "bathroom" / f.name)


def copy_pipoya_tileset() -> None:
    print("\n=== Copying Pipoya RPG Tileset ===")
    for f in PIPOYA_TILESET.glob("*.png"):
        copy_file(f, TILESETS_ASSETS / "pipoya" / f.name)


FURNITURE_NODES = """[node name="Furniture" type="Node2D" parent="."]

[node name="Bed" type="Sprite2D" parent="Furniture"]
position = Vector2(420, 180)
texture = ExtResource("furniture_bed")

[node name="Desk" type="Sprite2D" parent="Furniture"]
position = Vector2(160, 160)
texture = ExtResource("furniture_desk")

[node name="Wardrobe" type="Sprite2D" parent="Furniture"]
position = Vector2(160, 320)
texture = ExtResource("furniture_wardrobe")
"""

EXT_RESOURCES = """[ext_resource type="Texture2D" path="res://assets/furniture/bedroom/beds_BR.png" id="furniture_bed"]
[ext_resource type="Texture2D" path="res://assets/furniture/bedroom/decorations_BR.png" id="furniture_desk"]
[ext_resource type="Texture2D" path="res://assets/furniture/bedroom/wardrobes_BR.png" id="furniture_wardrobe"]
"""


def patch_bedroom_scene() -> None:
    print(f"\n=== Patching {BEDROOM_SCENE.name} with furniture nodes ===")
    content = BEDROOM_SCENE.read_text(encoding="utf-8")

    if "Furniture" in content:
        print("  [skip] Furniture nodes already present")
        return

    # Insert ext_resources after first line
    lines = content.split("\n")
    insert_idx = 1  # after [gd_scene format=4]
    for idx, line in enumerate(lines):
        if line.startswith("[ext_resource"):
            insert_idx = idx + 1
    for idx, line in enumerate(lines[insert_idx:], start=insert_idx):
        if not line.startswith("[ext_resource"):
            insert_idx = idx
            break

    lines.insert(insert_idx, EXT_RESOURCES.rstrip())

    # Append furniture nodes before the last node or at end
    lines.append("")
    lines.append(FURNITURE_NODES.rstrip())

    BEDROOM_SCENE.write_text("\n".join(lines), encoding="utf-8")
    print("  [patch] Added furniture Sprite2D nodes")


def main() -> None:
    copy_pixelinterior()
    copy_pipoya_tileset()
    patch_bedroom_scene()
    print("\nDone!")


if __name__ == "__main__":
    main()
