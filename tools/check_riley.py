#!/usr/bin/env python3
import re
sd = open("C:/Users/aditya/Desktop/project-chimera/godot/scripts/interrogation/search_data.gd").read()
matches = re.findall(r'"(bedroom_4[^"]*)":\s*\{[^}]*"room"', sd)
print("bedroom_4* IDs:", matches)

# Also check what Riley-related IDs exist
riley = re.findall(r'"([^"]*riley[^"]*)":\s*\{', sd, re.IGNORECASE)
print("riley* IDs:", riley)

# And bedroom_4 exact
b4 = re.findall(r'"(bedroom_4)":\s*\{[^}]*"room":\s*"([^"]+)"', sd)
print("bedroom_4 exact:", b4)

# bedroom_4_bed
b4b = re.findall(r'"(bedroom_4_bed)":', sd)
print("bedroom_4_bed:", b4b)
