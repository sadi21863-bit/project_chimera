"""Inspect PIPOYA sprite sheet dimensions and layout."""

from pathlib import Path
import struct

# PIPOYA sprite sheets are 32x32 per frame
# Standard RPG Maker format: 4 columns (down, left, right, up) x 4 rows (walk frames)
# Total sheet: 128x128 pixels

PIPOYA_DIR = Path(r"C:\Users\aditya\Desktop\project-chimera\asset dump\free-packs\extracted\PIPOYA FREE RPG Character Sprites 32x32\PIPOYA FREE RPG Character Sprites 32x32")

# Read PNG header to get dimensions
def get_png_dimensions(filepath):
    """Read width/height from PNG header."""
    with open(filepath, 'rb') as f:
        header = f.read(24)
        if header[:8] == b'\x89PNG\r\n\x1a\n':
            # IHDR chunk starts at byte 8
            width = struct.unpack('>I', header[16:20])[0]
            height = struct.unpack('>I', header[20:24])[0]
            return width, height
    return None, None

# Check a sample of files
for folder in ["Female", "Male"]:
    folder_path = PIPOYA_DIR / folder
    files = sorted(folder_path.glob("*.png"))[:5]
    print(f"\n=== {folder} ===")
    for f in files:
        w, h = get_png_dimensions(f)
        # Standard RPG Maker 32x32: 4 cols x 4 rows = 128x128
        # Or 3 cols x 4 rows = 96x128
        cols = w // 32 if w else "?"
        rows = h // 32 if h else "?"
        print(f"  {f.name}: {w}x{h} ({cols} cols x {rows} rows)")
