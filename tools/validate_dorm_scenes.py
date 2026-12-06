#!/usr/bin/env python3
"""Validate generated dorm scenes match search_data.gd point_ids."""
import re
from pathlib import Path

DORM_DIR = Path("C:/Users/aditya/Desktop/project-chimera/godot/scenes/dorm")
SEARCH_DATA = Path("C:/Users/aditya/Desktop/project-chimera/godot/scripts/interrogation/search_data.gd")

# Extract all point_ids from search_data.gd
sd_text = SEARCH_DATA.read_text(encoding="utf-8")
# Use a more flexible regex that handles whitespace and nested objects
sd_ids = set(re.findall(r'"([a-z_0-9]+)"\s*:\s*\{\s*"room"', sd_text))
print(f"search_data.gd defines {len(sd_ids)} search point IDs:")
for sid in sorted(sd_ids):
    print(f"  {sid}")
print()

# Check each scene
all_scene_ids = set()
for tscn in sorted(DORM_DIR.glob("*.tscn")):
    content = tscn.read_text(encoding="utf-8")
    point_ids = re.findall(r'point_id = "([^"]+)"', content)
    all_scene_ids.update(point_ids)
    
    has_floor = "TileMapLayer" in content
    has_walls = "Walls" in content
    has_furniture = "Furniture" in content
    has_search = "SearchPoints" in content
    has_spawn = "PlayerSpawn" in content
    
    status = "OK" if all([has_floor, has_walls, has_furniture, has_search, has_spawn]) else "INCOMPLETE"
    print(f"{tscn.name}: {status} | {len(point_ids)} search points | IDs: {point_ids}")

print()
print(f"Scene search point IDs ({len(all_scene_ids)}):")
for sid in sorted(all_scene_ids):
    marker = "OK" if sid in sd_ids else "MISSING from search_data.gd"
    print(f"  {sid} -> {marker}")

# Check for IDs in search_data.gd but NOT in any scene
missing = sd_ids - all_scene_ids
if missing:
    print(f"\nWARNING: {len(missing)} IDs in search_data.gd not in any generated scene:")
    for m in sorted(missing):
        print(f"  {m}")
else:
    print("\nAll search_data.gd IDs are covered by generated scenes!")
