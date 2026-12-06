"""Split PIPOYA sprite sheets into individual frames for Godot."""

import struct
from pathlib import Path

PROJECT_ROOT = Path(r"C:\Users\aditya\Desktop\project-chimera")
PIPOYA_DIR = PROJECT_ROOT / "asset dump" / "free-packs" / "extracted" / "PIPOYA FREE RPG Character Sprites 32x32" / "PIPOYA FREE RPG Character Sprites 32x32"
CHAR_OUT = PROJECT_ROOT / "godot" / "assets" / "characters"

# Map NPC IDs to PIPOYA character files
# Format: "Character NN-V.png" where NN=number, V=variant (1-4 color variants)
CHAR_MAP = {
    "alex":    ("Female", "Female 01-1.png"),   # Organized RA
    "jordan":  ("Male",   "Male 02-1.png"),     # Theater kid
    "sam":     ("Male",   "Male 03-1.png"),     # Hacker
    "riley":   ("Female", "Female 03-1.png"),   # Pre-med
    "morgan":  ("Male",   "Male 01-1.png"),     # Athlete
    "casey":   ("Female", "Female 04-1.png"),   # Artist
    "detective": ("Male", "Male 05-1.png"),     # Detective
}

# RPG Maker standard layout: 3 cols x 4 rows at 32x32
# Rows: down, left, right, up
# Each row has 3 walk frames
FRAME_SIZE = 32
COLS = 3
ROWS = 4
ROW_NAMES = ["walk_down", "walk_left", "walk_right", "walk_up"]


def read_png_header(filepath):
    """Read width/height from PNG IHDR chunk."""
    with open(filepath, 'rb') as f:
        header = f.read(24)
        if header[:8] == b'\x89PNG\r\n\x1a\n':
            width = struct.unpack('>I', header[16:20])[0]
            height = struct.unpack('>I', header[20:24])[0]
            return width, height
    return None, None


def split_sheet(sheet_path: Path, out_dir: Path):
    """Split a sprite sheet into individual frame PNGs."""
    w, h = read_png_header(sheet_path)
    if w is None:
        print(f"  ERROR: Could not read {sheet_path}")
        return False

    cols = w // FRAME_SIZE
    rows = h // FRAME_SIZE

    out_dir.mkdir(parents=True, exist_ok=True)

    # For each row (direction), extract frames
    for row_idx, row_name in enumerate(ROW_NAMES):
        anim_dir = out_dir / row_name
        anim_dir.mkdir(exist_ok=True)

        for col_idx in range(cols):
            frame_num = col_idx  # 0, 1, 2

            # We need to extract the frame from the PNG
            # Since we can't use PIL, we'll use a raw approach
            # For now, we'll note the coordinates and use Godot to import
            x = col_idx * FRAME_SIZE
            y = row_idx * FRAME_SIZE

            # Create a reference file with coordinates
            frame_path = anim_dir / f"frame_{frame_num}.txt"
            frame_path.write_text(f"{sheet_path.name},{x},{y},{FRAME_SIZE},{FRAME_SIZE}")

    return True


def main():
    print("Splitting PIPOYA sprite sheets...")
    print(f"Source: {PIPOYA_DIR}")
    print(f"Output: {CHAR_OUT}")

    for npc_id, (folder, filename) in CHAR_MAP.items():
        sheet_path = PIPOYA_DIR / folder / filename
        out_dir = CHAR_OUT / npc_id

        print(f"\n[{npc_id}] {filename} -> {npc_id}/")

        if not sheet_path.exists():
            print(f"  SKIP: {sheet_path} not found")
            continue

        w, h = read_png_header(sheet_path)
        print(f"  Sheet: {w}x{h} ({w//FRAME_SIZE}x{h//FRAME_SIZE} frames)")

        # For now, just copy the sheet and note it needs splitting
        # We'll use a Godot tool script to do the actual splitting
        out_dir.mkdir(parents=True, exist_ok=True)

        # Copy the original sheet
        import shutil
        dest = out_dir / f"sheet.png"
        shutil.copy2(sheet_path, dest)
        print(f"  Copied: {dest}")

    print("\nDone! Run build_pipoya_sprite_frames.gd in Godot to split sheets and build SpriteFrames.")


if __name__ == "__main__":
    main()
