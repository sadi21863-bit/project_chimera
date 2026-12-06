#!/usr/bin/env python3
from pathlib import Path

dorm_dir = Path("C:/Users/aditya/Desktop/project-chimera/godot/scenes/dorm")

fixes = {
    "kitchen.tscn": [('dest_id = "hallway"', 'dest_id = "dorm"')],
    "hallway.tscn": [
        ('dest_id = "common_room"', 'dest_id = "dorm"'),
        ('dest_id = "kitchen"', 'dest_id = "dorm"'),
    ],
    "common_room.tscn": [('dest_id = "hallway"', 'dest_id = "dorm"')],
}

for fname, replacements in fixes.items():
    fpath = dorm_dir / fname
    content = fpath.read_text(encoding="utf-8")
    for old, new in replacements:
        content = content.replace(old, new)
    fpath.write_text(content, encoding="utf-8")
    print(f"Fixed {fname}")
