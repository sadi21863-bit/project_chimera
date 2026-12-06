#!/usr/bin/env python3
import re
sd = open("C:/Users/aditya/Desktop/project-chimera/godot/scripts/interrogation/search_data.gd").read()
ids = set(re.findall(r'"([a-z_]+)":\s*\{"room":', sd))
print("bedroom_4_bed in ids:", "bedroom_4_bed" in ids)
print("Total IDs:", len(ids))
