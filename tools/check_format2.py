#!/usr/bin/env python3
import re
sd = open("C:/Users/aditya/Desktop/project-chimera/godot/scripts/interrogation/search_data.gd").read()

# Find the exact format around bedroom_4_bed
idx = sd.find("bedroom_4_bed")
print("Context:", repr(sd[idx-10:idx+100]))

# Check if there's whitespace between the key and the opening brace
# The issue might be that the regex expects {"room": but there might be a space or newline
# Let's try a more flexible regex
ids_v2 = set(re.findall(r'"([a-z_0-9]+)"\s*:\s*\{\s*"room"', sd))
print("IDs with flexible regex:", len(ids_v2))
print("bedroom_4_bed in ids_v2:", "bedroom_4_bed" in ids_v2)
