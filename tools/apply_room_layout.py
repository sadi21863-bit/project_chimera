"""Wire a 3D room-cutaway layout JSON into its Godot bedroom scene (J07+).

Reads docs/room_layouts/<room_id>.json (written by tools/blender/room_factory.py)
and updates godot/scenes/dorm/<room_id>.tscn:
  - ExitDoor position  -> drawn door threshold (logical coords)
  - PlayerSpawn        -> layout spawn
  - static SearchPoints -> layout search point positions
  - Furniture subtree  -> fresh StaticBody2D colliders (ConvexPolygonShape2D)
                          matching the rendered furniture footprints; legacy flat
                          ColorRect furniture is dropped (furniture is baked in
                          the plate now)
  - Walls subtree      -> 4 noise-free rotated RectangleShape2D colliders along
                          the isometric floor diamond (back walls + open front
                          edges), keeping the 4 hidden ColorRects that
                          ArchivalBackdrop uses for the plate cover-fit rect.
Unused old sub_resources are removed; load_steps is recomputed.

Usage: python tools/apply_room_layout.py <room_id> [<room_id> ...]
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYOUT_DIR = ROOT / "docs" / "room_layouts"
SCENE_DIR = ROOT / "godot" / "scenes" / "dorm"
## Off-campus interiors (J22-J28) keep their scenes under scenes/locations/.
LOCATION_SCENE_DIR = ROOT / "godot" / "scenes" / "locations"
LOCATION_SCENE_IDS = {"university", "library", "police_station", "hospital", "bar", "server_room", "detective_room"}


def scene_dir_for(room_id: str) -> Path:
    return LOCATION_SCENE_DIR if room_id in LOCATION_SCENE_IDS else SCENE_DIR


def num(v: float) -> str:
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def vec2(p) -> str:
    return f"Vector2({num(p[0])}, {num(p[1])})"


def parse_scene(text: str):
    parts = re.split(r"(?=\n\[node )", text)
    head = parts[0]
    nodes = []
    for raw in parts[1:]:
        block = raw.lstrip("\n")
        lines = block.split("\n")
        header = lines[0]
        m = re.match(r'\[node name="([^"]+)"(?: type="([^"]+)")?(?: parent="([^"]+)")?', header)
        if not m:
            raise SystemExit(f"unparsable node header: {header}")
        body = [ln for ln in lines[1:] if ln.strip() != ""]
        nodes.append({
            "name": m.group(1), "type": m.group(2) or "", "parent": m.group(3) or ".",
            "header": header, "body": body,
        })
    # head: gd_scene line + ext_resource / sub_resource blocks
    head_blocks = [b for b in re.split(r"\n(?=\[(?:ext_resource|sub_resource) )", head.strip()) if b.strip()]
    gd_line = head_blocks[0].split("\n")[0]
    exts, subs = [], []
    for b in head_blocks[1:]:
        b = b.strip()
        m = re.match(r'\[(ext_resource|sub_resource) type="([^"]+)"(?: path="([^"]*)")? id="([^"]+)"\]', b)
        if not m:
            continue
        kind = "ext" if m.group(1) == "ext_resource" else "sub"
        item = {"kind": kind, "type": m.group(2), "path": m.group(3), "id": m.group(4),
                "header": b.split("\n")[0], "lines": b.split("\n")[1:]}
        (exts if kind == "ext" else subs).append(item)
    return gd_line, exts, subs, nodes


def block_text(header: str, body: list[str]) -> str:
    return "\n".join([header] + body)


def set_prop(body: list[str], key: str, value: str) -> None:
    for i, ln in enumerate(body):
        if ln.startswith(key + " = "):
            body[i] = f"{key} = {value}"
            return
    # Script properties must follow the `script = ...` assignment or Godot
    # reads them as unknown built-in/Node properties and drops the values.
    idx = 0
    for i, ln in enumerate(body):
        if ln.startswith("script = "):
            idx = i + 1
            break
    body.insert(idx, f"{key} = {value}")


def get_prop(body: list[str], key: str):
    for ln in body:
        if ln.startswith(key + " = "):
            return ln[len(key) + 3:].strip()
    return None


def make_visual_rect(name: str, x0, y0, x1, y1) -> dict:
    return {
        "name": name, "type": "ColorRect", "parent": "Walls",
        "header": f'[node name="{name}" type="ColorRect" parent="Walls"]',
        "body": [
            f"offset_left = {num(x0)}", f"offset_top = {num(y0)}",
            f"offset_right = {num(x1)}", f"offset_bottom = {num(y1)}",
            "mouse_filter = 2", "color = Color(0.1, 0.09, 0.08, 1)",
        ],
    }


def apply_room(room_id: str) -> int:
    layout = json.loads((LAYOUT_DIR / f"{room_id}.json").read_text(encoding="utf-8"))
    scene_path = scene_dir_for(room_id) / f"{room_id}.tscn"
    original = scene_path.read_text(encoding="utf-8")
    gd_line, exts, old_subs, nodes = parse_scene(original)
    plate = layout["plate"]
    log_w, log_h = plate["logical_w"], plate["logical_h"]

    new_subs: list[dict] = []

    def add_sub(type_name: str, sid: str, body_lines: list[str]) -> str:
        new_subs.append({"kind": "sub", "type": type_name, "id": sid,
                         "header": f'[sub_resource type="{type_name}" id="{sid}"]',
                         "lines": body_lines})
        return sid

    # wall colliders (diamond edges)
    wall_blocks = []
    for i, wall in enumerate(layout["walls"]):
        sid = add_sub("RectangleShape2D", f"layout_wall_{i}",
                      [f"size = Vector2({num(wall['length'])}, {num(wall['thickness'])})"])
        wall_blocks.append({
            "name": wall["name"], "type": "CollisionShape2D", "parent": "Walls",
            "header": f'[node name="{wall["name"]}" type="CollisionShape2D" parent="Walls"]',
            "body": [
                f"position = {vec2(wall['center'])}",
                f"rotation = {num(math.radians(wall['angle_deg']))}",
                f'shape = SubResource("{sid}")',
            ],
        })

    # furniture colliders
    col_blocks = []
    for col in layout["colliders"]:
        pts = col["polygon"]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        rel = "PackedVector2Array(" + ", ".join(
            f"{num(p[0] - cx)}, {num(p[1] - cy)}" for p in pts) + ")"
        sid = add_sub("ConvexPolygonShape2D", f"layout_col_{col['name'].lower()}", [f"points = {rel}"])
        col_blocks.append({
            "name": col["name"], "type": "StaticBody2D", "parent": "Furniture",
            "header": f'[node name="{col["name"]}" type="StaticBody2D" parent="Furniture"]',
            "body": [f"position = Vector2({num(cx)}, {num(cy)})"],
        })
        col_blocks.append({
            "name": "CollisionShape2D", "type": "CollisionShape2D",
            "parent": f"Furniture/{col['name']}",
            "header": f'[node name="CollisionShape2D" type="CollisionShape2D" parent="Furniture/{col["name"]}"]',
            "body": [f'shape = SubResource("{sid}")'],
        })

    exit_l = layout["exit"]
    spawn_l = layout["spawn"]
    search_l = layout["search_points"]
    extra_doors = {str(d["node"]): d for d in layout.get("extra_doors", [])}
    walls_rects = [
        make_visual_rect("NorthVisual", 0, 0, log_w, 10),
        make_visual_rect("SouthVisual", 0, log_h - 10, log_w, log_h),
        make_visual_rect("WestVisual", 0, 10, 10, log_h - 10),
        make_visual_rect("EastVisual", log_w - 10, 10, log_w, log_h - 10),
    ]

    out_nodes: list[dict] = []
    for n in nodes:
        parent = n["parent"]
        if parent == "Furniture" or parent.startswith("Furniture/"):
            continue
        if parent == "Walls" or parent.startswith("Walls/"):
            continue
        if n["name"] == "Furniture" and parent == ".":
            out_nodes.append(n)
            out_nodes.extend(col_blocks)
            continue
        if n["name"] == "Walls" and parent == ".":
            set_prop(n["body"], "collision_mask", "0")
            out_nodes.append(n)
            out_nodes.extend(wall_blocks)
            out_nodes.extend(walls_rects)
            continue
        if n["name"] == exit_l.get("node", "ExitDoor") and n["type"] == "Area2D" and parent == ".":
            set_prop(n["body"], "position", vec2(exit_l["pos_logical"]))
            if exit_l.get("dest_id"):
                set_prop(n["body"], "dest_id", f'"{exit_l["dest_id"]}"')
            if exit_l.get("dest_label"):
                set_prop(n["body"], "dest_label", f'"{exit_l["dest_label"]}"')
        elif n["name"] in extra_doors and n["type"] == "Area2D" and parent == ".":
            ed = extra_doors[n["name"]]
            set_prop(n["body"], "position", vec2(ed["pos_logical"]))
            set_prop(n["body"], "dest_id", f'"{ed["dest_id"]}"')
            set_prop(n["body"], "dest_label", f'"{ed["dest_label"]}"')
        elif n["name"] == "PlayerSpawn" and parent == ".":
            set_prop(n["body"], "position", vec2(spawn_l["pos_logical"]))
        elif parent == "SearchPoints" and n["type"] == "Area2D":
            pid = (get_prop(n["body"], "point_id") or "").strip('"')
            if pid in search_l:
                set_prop(n["body"], "position", vec2(search_l[pid]["pos_logical"]))
        out_nodes.append(n)

    node_text = "\n\n".join(block_text(n["header"], n["body"]) for n in out_nodes) + "\n"
    used_sub_ids = set(re.findall(r'SubResource\("([^"]+)"\)', node_text))
    kept_subs = [s for s in old_subs if s["id"] in used_sub_ids]
    all_subs = new_subs + kept_subs

    ext_blocks = [block_text(e["header"], e["lines"]) for e in exts]
    sub_blocks = [block_text(s["header"], s["lines"]) for s in all_subs]
    load_steps = len(exts) + len(all_subs) + 1
    gd_line = re.sub(r"load_steps=\d+", f"load_steps={load_steps}", gd_line)
    parts = [gd_line] + ext_blocks + sub_blocks
    text = "\n\n".join(parts) + "\n\n" + node_text
    text = "\n".join(ln.rstrip() for ln in text.split("\n"))
    if not text.endswith("\n"):
        text += "\n"
    scene_path.write_text(text, encoding="utf-8", newline="\n")
    print(f"patched {scene_path.relative_to(ROOT)}: "
          f"{len(wall_blocks)} wall shapes, {len(layout['colliders'])} furniture colliders, "
          f"exit {exit_l['pos_logical']}, spawn {spawn_l['pos_logical']}, "
          f"search {[(k, v['pos_logical']) for k, v in search_l.items()]}")
    return 0


def main() -> int:
    rooms = sys.argv[1:]
    if not rooms:
        print("usage: apply_room_layout.py <room_id> [...]")
        return 2
    for r in rooms:
        apply_room(r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
