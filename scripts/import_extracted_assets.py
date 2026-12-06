#!/usr/bin/env python3
"""Import free assets from asset dump into Godot project structure."""
import os
import shutil
from pathlib import Path

PROJECT_ROOT = Path(r"C:\Users\aditya\Desktop\project-chimera\godot")
ASSET_DUMP = Path(r"C:\Users\aditya\Desktop\project-chimera\asset dump")
EXTRACTED = ASSET_DUMP / "free-packs" / "extracted"

IMPORT_MAP = {
    # Kenney Roguelike Indoor - dorm furniture sprites
    "kenney_roguelike_indoor": {
        "src": EXTRACTED / "kenney_roguelike_indoor" / "Spritesheet",
        "dst": PROJECT_ROOT / "assets" / "2d" / "kenney_indoor",
        "desc": "Roguelike indoor tiles (furniture, walls, floors)"
    },
    # Kenney Furniture Kit - isometric furniture
    "kenney_furniture": {
        "src": EXTRACTED / "kenney_furniture_kit" / "Isometric",
        "dst": PROJECT_ROOT / "assets" / "2d" / "kenney_furniture",
        "desc": "Isometric furniture sprites"
    },
    # Kenney City Builder - buildings, roads
    "kenney_city": {
        "src": EXTRACTED / "kenney_city_builder",
        "dst": PROJECT_ROOT / "assets" / "2d" / "kenney_city",
        "desc": "City builder tiles (buildings, roads)"
    },
    # Kenney City Suburban - suburban buildings
    "kenney_suburban": {
        "src": EXTRACTED / "kenney_city_suburban",
        "dst": PROJECT_ROOT / "assets" / "2d" / "kenney_suburban",
        "desc": "Suburban building sprites"
    },
    # Pipoya Character Sprites - NPC characters
    "pipoya_characters": {
        "src": EXTRACTED / "PIPOYA FREE RPG Character Sprites 32x32" / "PIPOYA FREE RPG Character Sprites 32x32",
        "dst": PROJECT_ROOT / "assets" / "2d" / "pipoya_characters",
        "desc": "32x32 RPG character sprites"
    },
    # Pipoya RPG Tileset - ground/wall tiles
    "pipoya_tileset": {
        "src": EXTRACTED / "Pipoya RPG Tileset 32x32" / "Pipoya RPG Tileset 32x32",
        "dst": PROJECT_ROOT / "assets" / "2d" / "pipoya_tileset",
        "desc": "32x32 RPG tileset"
    },
    # Ultimate House Interior - 3D furniture (FBX)
    "house_interior_fbx": {
        "src": EXTRACTED / "ultimate_house_interior" / "Ultimate House Interior Pack - June 2020" / "FBX",
        "dst": PROJECT_ROOT / "assets" / "3d" / "house_interior",
        "desc": "3D house interior models (FBX)"
    },
    # Ultimate Characters - 3D character models
    "ultimate_characters": {
        "src": EXTRACTED / "ultimate_characters",
        "dst": PROJECT_ROOT / "assets" / "3d" / "ultimate_characters",
        "desc": "3D character models"
    },
    # Kenney Animal Pack - decorative animals
    "kenney_animals": {
        "src": ASSET_DUMP / "kenney_animal-pack.zip",
        "dst": PROJECT_ROOT / "assets" / "2d" / "kenney_animals",
        "desc": "Animal sprites (needs extraction)",
        "zip": True
    },
    # Kenney Game Icons - UI icons
    "kenney_icons": {
        "src": ASSET_DUMP / "kenney_game-icons.zip",
        "dst": PROJECT_ROOT / "assets" / "2d" / "kenney_icons",
        "desc": "Game UI icons (needs extraction)",
        "zip": True
    },
}


def copy_folder(src: Path, dst: Path, desc: str) -> bool:
    """Copy a folder's contents to destination."""
    if not src.exists():
        print(f"  SKIP: {src} not found")
        return False
    dst.mkdir(parents=True, exist_ok=True)
    count = 0
    for item in src.rglob("*"):
        if item.is_file():
            rel = item.relative_to(src)
            target = dst / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            count += 1
    print(f"  OK: {count} files -> {dst.name}/ ({desc})")
    return True


def extract_zip(zip_path: Path, dst: Path, desc: str) -> bool:
    """Extract a zip file to destination."""
    if not zip_path.exists():
        print(f"  SKIP: {zip_path.name} not found")
        return False
    dst.mkdir(parents=True, exist_ok=True)
    import zipfile
    try:
        with zipfile.ZipFile(zip_path, 'r') as zf:
            zf.extractall(dst)
        count = sum(1 for _ in dst.rglob("*") if _.is_file())
        print(f"  OK: extracted {count} files from {zip_path.name} ({desc})")
        return True
    except Exception as e:
        print(f"  FAIL: {zip_path.name}: {e}")
        return False


def main():
    print("=== Asset Import ===")
    imported = 0
    skipped = 0

    for name, info in IMPORT_MAP.items():
        print(f"\n[{name}]")
        src = info["src"]
        dst = info["dst"]
        desc = info["desc"]

        if info.get("zip"):
            if extract_zip(src, dst, desc):
                imported += 1
            else:
                skipped += 1
        else:
            if copy_folder(src, dst, desc):
                imported += 1
            else:
                skipped += 1

    print(f"\n=== Done: {imported} imported, {skipped} skipped ===")


if __name__ == "__main__":
    main()
