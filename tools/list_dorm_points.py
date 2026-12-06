#!/usr/bin/env python3
import re
from pathlib import Path

sd = Path("C:/Users/aditya/Desktop/project-chimera/godot/scripts/interrogation/search_data.gd").read_text()
dorm_rooms = {"bedroom_1", "bedroom_2", "bedroom_3", "bedroom_4", "bedroom_5", "bedroom_6", "common_room", "kitchen", "hallway", "bathroom", "daniel_room"}

points = re.findall(r'"([a-z_]+)":\s*\{"room":\s*"([^"]+)"', sd)
print("Dorm-related search points in search_data.gd:")
for pid, room in sorted(points):
    if room in dorm_rooms:
        print(f"  {pid} -> {room}")
