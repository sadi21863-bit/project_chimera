#!/usr/bin/env python3
from pathlib import Path

scenes_dir = Path("C:/Users/aditya/Desktop/project-chimera/godot/scenes/locations")
scenes_to_fix = ["server_room.tscn", "library.tscn", "hospital.tscn", "courtyard.tscn", "bar.tscn"]

for scene_file in scenes_to_fix:
    fpath = scenes_dir / scene_file
    content = fpath.read_text(encoding="utf-8")
    
    lines = content.split("\n")
    new_lines = []
    in_search_point = False
    
    for line in lines:
        if '[node name="SearchPoint"' in line:
            in_search_point = True
            continue
        
        if in_search_point:
            if line.startswith("[node ") or line.startswith("[ext_resource") or line.startswith("[sub_resource"):
                in_search_point = False
            else:
                continue
        
        new_lines.append(line)
    
    fpath.write_text("\n".join(new_lines), encoding="utf-8")
    print(f"Removed SearchPoint from {scene_file}")
