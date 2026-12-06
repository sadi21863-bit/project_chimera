#!/usr/bin/env python3
"""Final validation of map connectivity and search point coverage."""
import re
from pathlib import Path

PROJECT = Path("C:/Users/aditya/Desktop/project-chimera/godot")
SCENES_DIR = PROJECT / "scenes"
SEARCH_DATA = PROJECT / "scripts" / "interrogation" / "search_data.gd"
LOCATION_MGR = PROJECT / "autoload" / "location_manager.gd"

print("=" * 60)
print("MAP CONNECTIVITY VALIDATION")
print("=" * 60)

# 1. Check all location_manager scene paths exist
print("\n1. Location Manager Scene Paths")
print("-" * 40)
lm_text = LOCATION_MGR.read_text(encoding="utf-8")
paths = re.findall(r'"scene":\s*"(res://[^"]+)"', lm_text)
all_exist = True
for path in paths:
    fs_path = PROJECT / path.replace("res://", "")
    exists = fs_path.exists()
    status = "OK" if exists else "MISSING"
    if not exists:
        all_exist = False
    print(f"  {path}: {status}")
print(f"\n  Result: {'ALL OK' if all_exist else 'SOME MISSING'}")

# 2. Check all door trigger dest_ids exist in LOCATIONS
print("\n2. Door Trigger Destinations")
print("-" * 40)
loc_ids = set(re.findall(r'"(\w+)":\s*\{"name":', lm_text))
door_errors = []
for tscn in SCENES_DIR.rglob("*.tscn"):
    content = tscn.read_text(encoding="utf-8")
    dests = re.findall(r'dest_id = "([^"]+)"', content)
    for dest in dests:
        if dest not in loc_ids:
            door_errors.append(f"{tscn.name} -> {dest}")
if door_errors:
    for e in door_errors:
        print(f"  BROKEN: {e}")
else:
    print("  All door destinations are valid!")

# 3. Check search_data.gd coverage
print("\n3. Search Point Coverage")
print("-" * 40)
sd_text = SEARCH_DATA.read_text(encoding="utf-8")
# Flexible regex to find all point_ids with room assignments
sd_points = {}
for match in re.finditer(r'"([a-z_0-9]+)"\s*:\s*\{\s*"room"\s*:\s*"([^"]+)"', sd_text):
    sd_points[match.group(1)] = match.group(2)

print(f"  Total search_data.gd points: {len(sd_points)}")

# Check which points are covered by dynamic spawning in .gd scripts
gd_files = list(PROJECT.rglob("*.gd"))
spawned_points = set()
for gd_file in gd_files:
    content = gd_file.read_text(encoding="utf-8")
    if "_spawn_search_points" in content:
        # Method 1: Hardcoded room_id in if statement
        room_match = re.search(r'if str\(data\.get\("room", ""\)\) != "([^"]+)"', content)
        if room_match:
            room_id = room_match.group(1)
            for pid, room in sd_points.items():
                if room == room_id:
                    spawned_points.add(pid)
        # Method 2: Variable-based room_id (bedroom.gd pattern)
        elif "room_id" in content and "!= room_id" in content:
            # This script spawns points for whatever room_id is set
            # Find room_id from @export or const
            room_var_match = re.search(r'room_id\s*=\s*"([^"]+)"', content)
            if room_var_match:
                room_id = room_var_match.group(1)
                for pid, room in sd_points.items():
                    if room == room_id:
                        spawned_points.add(pid)
            else:
                # Script uses variable - check .tscn files for room_id values
                for tscn in SCENES_DIR.rglob("*.tscn"):
                    tscn_content = tscn.read_text(encoding="utf-8")
                    if gd_file.name in tscn_content:
                        room_match = re.search(r'room_id\s*=\s*"([^"]+)"', tscn_content)
                        if room_match:
                            room_id = room_match.group(1)
                            for pid, room in sd_points.items():
                                if room == room_id:
                                    spawned_points.add(pid)
        # Method 3: crestwood_hall.gd - now skips owned_rooms (hallway/kitchen/common_room/bathroom/daniel_room)
        # No longer counts as covering those; they are covered via static + bedroom.gd
        elif "hallway" in content and "room_markers" in content:
            pass  # intentionally not counting - those rooms have own scenes

# Check which points are in .tscn files with search_point.gd
static_points = set()
for tscn in SCENES_DIR.rglob("*.tscn"):
    content = tscn.read_text(encoding="utf-8")
    if "search_point.gd" in content:
        points = re.findall(r'point_id = "([^"]+)"', content)
        static_points.update(points)

all_covered = spawned_points | static_points
missing = set(sd_points.keys()) - all_covered

print(f"  Points with dynamic spawning: {len(spawned_points)}")
print(f"  Points with static placement: {len(static_points)}")
print(f"  Total covered: {len(all_covered)}")
print(f"  Missing coverage: {len(missing)}")
if missing:
    for m in sorted(missing):
        print(f"    - {m} (room: {sd_points[m]})")

# 4. Check scene files exist
print("\n4. Scene Files")
print("-" * 40)
dorm_scenes = list((SCENES_DIR / "dorm").glob("*.tscn"))
loc_scenes = list((SCENES_DIR / "locations").glob("*.tscn"))
print(f"  Dorm scenes: {len(dorm_scenes)}")
print(f"  Location scenes: {len(loc_scenes)}")

# Check for dead scene files (only truly dead names, not the generated sub-rooms)
dead_files = ["bedroom_new.tscn", "bedroom_proper.tscn"]
for dead in dead_files:
    exists = (SCENES_DIR / "dorm" / dead).exists()
    if exists:
        print(f"  WARNING: Dead file still exists: {dead}")

# 5. Summary
print("\n" + "=" * 60)
print("SUMMARY")
print("=" * 60)
issues = []
if not all_exist:
    issues.append("Some location_manager scene paths are missing")
if door_errors:
    issues.append(f"{len(door_errors)} broken door destinations")
if missing:
    issues.append(f"{len(missing)} search points without coverage")

if issues:
    for issue in issues:
        print(f"  ISSUE: {issue}")
else:
    print("  ALL CHECKS PASSED!")
print("=" * 60)
