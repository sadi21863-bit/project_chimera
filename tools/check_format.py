#!/usr/bin/env python3
import re
sd = open("C:/Users/aditya/Desktop/project-chimera/godot/scripts/interrogation/search_data.gd").read()

# Find all IDs that start with "bedroom_4"
b4_matches = re.findall(r'"(bedroom_4[^"]*)"', sd)
print("All bedroom_4* matches:", b4_matches)

# Check the exact format around bedroom_4_bed
idx = sd.find("bedroom_4_bed")
if idx >= 0:
    print("Context:", repr(sd[idx-20:idx+60]))
else:
    print("bedroom_4_bed not found")

# Check Riley's bed search point
riley_bed = sd.find("bedroom_4_bed")
print("riley_bed index:", riley_bed)

# Let's look at the actual format
lines = sd.split("\n")
for i, line in enumerate(lines):
    if "bedroom_4" in line:
        print(f"Line {i+1}: {line.strip()}")
