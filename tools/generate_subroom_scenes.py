#!/usr/bin/env python3
"""Generate minimal scene files for dorm sub-rooms (hallway, kitchen, common_room, bathroom)."""
from pathlib import Path

PROJECT = Path("C:/Users/aditya/Desktop/project-chimera/godot")
SCENES_DIR = PROJECT / "scenes" / "dorm"

class Vector2:
    def __init__(self, x, y):
        self.x = x
        self.y = y
    def __repr__(self):
        return f"Vector2({self.x}, {self.y})"

# Room configs: (scene_name, display_name, width, height, search_point_positions)
ROOMS = [
    {
        "scene_name": "hallway",
        "display_name": "Crestwood Hallway",
        "width": 600,
        "height": 200,
        "search_points": {
            "dorm_entrance": Vector2(300, 150),
            "hall_board": Vector2(100, 100),
            "hallway_vending": Vector2(500, 100),
            "hallway_stairs": Vector2(300, 50),
        },
    },
    {
        "scene_name": "kitchen",
        "display_name": "Kitchen",
        "width": 400,
        "height": 300,
        "search_points": {
            "kitchen_counter": Vector2(200, 150),
        },
    },
    {
        "scene_name": "common_room",
        "display_name": "Common Room",
        "width": 500,
        "height": 400,
        "search_points": {
            "common_room_couch": Vector2(250, 200),
        },
    },
    {
        "scene_name": "bathroom",
        "display_name": "Bathroom",
        "width": 300,
        "height": 250,
        "search_points": {
            "bathroom_cabinet": Vector2(150, 125),
        },
    },
]

def generate_scene(room):
    w, h = room["width"], room["height"]
    nav_w, nav_h = w - 80, h - 80
    
    search_point_nodes = ""
    for pid, pos in room["search_points"].items():
        search_point_nodes += f'''
[node name="SearchPoint_{pid}" type="Area2D" parent="."]
position = Vector2({pos.x}, {pos.y})
script = ExtResource("1_sp")

[node name="CollisionShape2D" type="CollisionShape2D" parent="SearchPoint_{pid}"]
shape = SubResource("1_circle")

[node name="Label" type="Label" parent="SearchPoint_{pid}"]
offset_left = -40.0
offset_top = -25.0
offset_right = 40.0
offset_bottom = -5.0
text = "{room['display_name']}"
horizontal_alignment = 1
'''

    scene = f'''[gd_scene load_steps=7 format=4]

[ext_resource type="Script" path="res://scenes/dorm/bedroom.gd" id="1_bed"]
[ext_resource type="Script" path="res://scripts/player/door_trigger.gd" id="2_door"]
[ext_resource type="Script" path="res://scripts/player/search_point.gd" id="1_sp"]
[ext_resource type="TileSet" path="res://resources/tilesets/floor.tres" id="3_floor"]

[sub_resource type="NavigationPolygon" id="1_nav"]
vertices = PackedVector2Array(40, 40, {nav_w + 40}, 40, {nav_w + 40}, {nav_h + 40}, 40, {nav_h + 40})
polygons = Array[PackedInt32Array]([PackedInt32Array(0, 1, 2, 3)])

[sub_resource type="RectangleShape2D" id="1_rect"]
size = Vector2({w - 20}, 10)

[sub_resource type="CircleShape2D" id="1_circle"]
radius = 20.0

[node name="Room" type="Node2D"]
script = ExtResource("1_bed")
room_id = "{room['scene_name']}"
display_name = "{room['display_name']}"

[node name="Floor" type="TileMapLayer" parent="."]
modulate = Color(0.8, 0.82, 0.85, 1)
tile_set = ExtResource("3_floor")

[node name="NameLabel" type="Label" parent="."]
offset_left = {w/2 - 60}
offset_top = 8
text = "{room['display_name']}"

[node name="NavigationRegion2D" type="NavigationRegion2D" parent="."]
navigation_polygon = SubResource("1_nav")

[node name="Walls" type="StaticBody2D" parent="."]
collision_mask = 0

[node name="North" type="CollisionShape2D" parent="Walls"]
position = Vector2({w/2}, 5)
shape = SubResource("1_rect")

[node name="South" type="CollisionShape2D" parent="Walls"]
position = Vector2({w/2}, {h - 5})
shape = SubResource("1_rect")

[node name="ExitDoor" type="Area2D" parent="."]
position = Vector2({w/2}, {h - 20})
script = ExtResource("2_door")
dest_id = "dorm"
dest_label = "the dorm"
{search_point_nodes}
'''
    return scene

# Generate scenes
for room in ROOMS:
    scene_content = generate_scene(room)
    out_path = SCENES_DIR / f"{room['scene_name']}.tscn"
    out_path.write_text(scene_content, encoding="utf-8")
    print(f"Generated {room['scene_name']}.tscn")

print("Done!")
