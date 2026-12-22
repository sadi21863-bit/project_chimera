"""Render the dorm furniture GLBs to 320x320 isometric sprite PNGs.

The previous version sorted triangles by mean screen Y (wrong overdraw: faces
drew through each other) and stroked a white outline on every triangle, which
made every prop look like a crumpled wireframe diagram. This renderer:

  * traverses the glTF node hierarchy and bakes every node transform,
  * rasterises triangles with a per-pixel z-buffer (orthographic isometric),
  * shades faces with a warm key light + cool fill + ambient from the face
    normal, using the GLB's vertex colours (linear -> sRGB),
  * supersamples 3x and downsamples with Lanczos for clean edges,
  * keeps one shared scale per model and adds a soft contact shadow.

Run from the repo root:  python tools/render_glb_sprites.py
"""

from pathlib import Path
import json
import math
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / "godot" / "assets" / "3d" / "dorm"
OUT_DIR = ROOT / "godot" / "assets" / "2d" / "dorm_props"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SIZE = 320          # final sprite size
SS = 3              # supersampling factor
FIT = 0.80          # model occupies at most this fraction of the canvas
FLOOR_Y = 0.86      # model bottom sits at this fraction of the canvas (room for shadow)
BG = None

# Orthographic isometric from the front-right (Blender front = -Y, Z-up).
# Camera sits toward (+X, -Y, +Z): furniture fronts and tops both face the viewer.
# screen_x = (x + y) / sqrt(2)
# screen_y = (x - y) / sqrt(6) - 2z / sqrt(6)   (screen y grows downward)
# depth    = (x - y + z) / sqrt(3)               (larger = closer to camera)
_RX = np.array([1.0 / math.sqrt(2.0), 1.0 / math.sqrt(2.0), 0.0])
_RY = np.array([1.0 / math.sqrt(6.0), -1.0 / math.sqrt(6.0), -2.0 / math.sqrt(6.0)])
_RZ = np.array([1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0)])

# Light rig (world space, Z-up): warm key upper-left, cool fill from the right.
_LIGHTS = [
    (np.array([-0.28, -0.18, 0.86]), 0.50, np.array([1.00, 0.94, 0.84])),
    (np.array([0.46, 0.39, 0.28]), 0.16, np.array([0.70, 0.80, 1.00])),
]
_AMBIENT = 0.34


# --------------------------------------------------------------------------- glTF
_CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _load_glb(path: Path):
    data = path.read_bytes()
    jlen, _ = struct.unpack_from("<I4s", data, 12)
    j = json.loads(data[20:20 + jlen])
    off = 20 + jlen
    blen, _ = struct.unpack_from("<I4s", data, off)
    return j, data[off + 8:off + 8 + blen]


def _accessor(j, binc, idx):
    a = j["accessors"][idx]
    bv = j["bufferViews"][a["bufferView"]]
    dt = np.dtype(_CT[a["componentType"]])
    n = _NC[a["type"]]
    start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = bv.get("byteStride", 0) or (dt.itemsize * n)
    count = a["count"]
    if stride == dt.itemsize * n:
        arr = np.frombuffer(binc, dtype=dt, count=count * n, offset=start).reshape(count, n)
    else:
        arr = np.stack([
            np.frombuffer(binc, dtype=dt, count=n, offset=start + i * stride)
            for i in range(count)
        ])
    arr = arr.astype(np.float64)
    if a.get("normalized"):
        info = np.iinfo(_CT[a["componentType"]])
        arr = arr / info.max
    return arr


def _node_matrix(node):
    if "matrix" in node:
        return np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
    m = np.eye(4)
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    R = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])
    m[:3, :3] = R * np.array(node.get("scale", [1, 1, 1]), dtype=np.float64)[None, :]
    m[:3, 3] = node.get("translation", [0, 0, 0])
    return m


def _triangles(path: Path):
    """Return (tris [N,3,3] world, colors [N,3] linear)."""
    j, binc = _load_glb(path)
    tris, cols = [], []
    scenes = j.get("scenes", [])
    roots = scenes[j.get("scene", 0)].get("nodes", []) if scenes else list(range(len(j.get("nodes", []))))

    def visit(idx, parent):
        node = j["nodes"][idx]
        world = parent @ _node_matrix(node)
        if "mesh" in node:
            for prim in j["meshes"][node["mesh"]].get("primitives", []):
                if prim.get("mode", 4) != 4:
                    continue
                pos = _accessor(j, binc, prim["attributes"]["POSITION"])
                pos = np.concatenate([pos, np.ones((len(pos), 1))], axis=1) @ world.T
                pos = pos[:, :3]
                if "indices" in prim:
                    idxs = _accessor(j, binc, prim["indices"]).astype(np.int64).reshape(-1)
                else:
                    idxs = np.arange(len(pos), dtype=np.int64)
                if "COLOR_0" in prim["attributes"]:
                    col = _accessor(j, binc, prim["attributes"]["COLOR_0"])[:, :3]
                else:
                    col = np.full((len(pos), 3), 0.5)
                for i in range(0, len(idxs) - 2, 3):
                    a, b, c = idxs[i], idxs[i + 1], idxs[i + 2]
                    tris.append([pos[a], pos[b], pos[c]])
                    cols.append([col[a], col[b], col[c]])
        for child in node.get("children", []):
            visit(child, world)

    for r in roots:
        visit(r, np.eye(4))
    return np.array(tris), np.array(cols)


# --------------------------------------------------------------------------- render
def _linear_to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)


def _shade(base_linear, normal):
    """Lambert shading in linear space from the world-space face normal (camera-facing)."""
    n = normal / (np.linalg.norm(normal) + 1e-12)
    if float(n @ _RZ) < 0.0:
        n = -n
    acc = base_linear * _AMBIENT
    for direction, energy, tint in _LIGHTS:
        l = direction / np.linalg.norm(direction)
        acc = acc + base_linear * (max(0.0, float(n @ l)) * energy) * tint
    return np.clip(acc, 0.0, 1.0)


def _render(path: Path, size: int = SIZE) -> Image.Image:
    tris, cols = _triangles(path)
    if len(tris) == 0:
        return Image.new("RGBA", (size, size), (0, 0, 0, 0))

    # Project every vertex: [N,3,3] -> screen xy [N,3,2] + depth [N,3]
    sx = tris @ _RX
    sy = tris @ _RY
    depth = tris @ _RZ
    flat_x = sx.reshape(-1)
    flat_y = sy.reshape(-1)

    ss_size = size * SS
    margin = 0.06 * size
    span_x = max(1e-6, flat_x.max() - flat_x.min())
    span_y = max(1e-6, flat_y.max() - flat_y.min())
    scale = min((size - 2 * margin) * FIT_EXTRA / span_x, (size - 2 * margin) * FIT / span_y)
    # Center horizontally, anchor the model's bottom at FLOOR_Y.
    cx = (flat_x.max() + flat_x.min()) * 0.5
    bottom = flat_y.max()
    px = (sx - cx) * scale + size * 0.5
    py = (sy - bottom) * scale + size * FLOOR_Y

    # Supersample coordinates.
    X = px * SS
    Y = py * SS
    W = ss_size

    # Per-face normals + colours (flat facets look right on this low-poly kit).
    e1 = tris[:, 1] - tris[:, 0]
    e2 = tris[:, 2] - tris[:, 0]
    normals = np.cross(e1, e2)
    base_lin = cols.mean(axis=1)
    face_rgb = np.zeros((len(tris), 3))
    for i in range(len(tris)):
        face_rgb[i] = _linear_to_srgb(_shade(base_lin[i], normals[i]))

    color_buf = np.zeros((W, W, 4), dtype=np.float32)
    z_buf = np.full((W, W), -1e9, dtype=np.float32)

    for i in range(len(tris)):
        x0, x1, x2 = X[i]
        y0, y1, y2 = Y[i]
        min_x = max(0, int(math.floor(min(x0, x1, x2))))
        max_x = min(W - 1, int(math.ceil(max(x0, x1, x2))))
        min_y = max(0, int(math.floor(min(y0, y1, y2))))
        max_y = min(W - 1, int(math.ceil(max(y0, y1, y2))))
        if min_x > max_x or min_y > max_y:
            continue
        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-9:
            continue
        gx = np.arange(min_x, max_x + 1, dtype=np.float32) + 0.5
        gy = np.arange(min_y, max_y + 1, dtype=np.float32) + 0.5
        PX, PY = np.meshgrid(gx, gy)
        w0 = ((y1 - y2) * (PX - x2) + (x2 - x1) * (PY - y2)) / denom
        w1 = ((y2 - y0) * (PX - x2) + (x0 - x2) * (PY - y2)) / denom
        w2 = 1.0 - w0 - w1
        mask = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not mask.any():
            continue
        # Slight depth bias along the 2D plane (orthographic depth is linear).
        z = w0 * depth[i, 0] + w1 * depth[i, 1] + w2 * depth[i, 2]
        sub_z = z_buf[min_y:max_y + 1, min_x:max_x + 1]
        better = mask & (z > sub_z)
        if not better.any():
            continue
        sub_z[better] = z[better]
        sub_c = color_buf[min_y:max_y + 1, min_x:max_x + 1]
        sub_c[better, 0] = face_rgb[i, 0]
        sub_c[better, 1] = face_rgb[i, 1]
        sub_c[better, 2] = face_rgb[i, 2]
        sub_c[better, 3] = 1.0

    # Downsample the supersampled buffer (premultiplied to avoid dark fringes).
    a = color_buf[:, :, 3:4]
    premul = np.concatenate([color_buf[:, :, :3] * a, a], axis=2)
    small = np.zeros((size, size, 4), dtype=np.float64)
    blocks = premul.reshape(size, SS, size, SS, 4).mean(axis=(1, 3))
    sa = blocks[:, :, 3:4]
    small[:, :, :3] = np.where(sa > 1e-6, blocks[:, :, :3] / np.maximum(sa, 1e-6), 0.0)
    small[:, :, 3] = sa[:, :, 0]
    # Gentle grade: warm archival saturation + contrast so props sit with the plate.
    rgb = small[:, :, :3]
    lum = rgb @ np.array([0.299, 0.587, 0.114])
    rgb = np.clip(lum[:, :, None] + (rgb - lum[:, :, None]) * 1.22, 0.0, 1.0)
    rgb = np.clip((rgb - 0.5) * 1.08 + 0.5, 0.0, 1.0)
    small[:, :, :3] = rgb
    model = Image.fromarray(np.clip(small * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    # Soft contact shadow under the footprint.
    shadow_w = int(size * 0.52)
    shadow_h = int(size * 0.13)
    shadow = Image.new("RGBA", (shadow_w, shadow_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse((0, 0, shadow_w - 1, shadow_h - 1), fill=(22, 18, 14, 96))
    shadow = shadow.filter(ImageFilter.GaussianBlur(max(1, size // 28)))
    canvas.alpha_composite(shadow, (int(size * 0.5 - shadow_w / 2), int(size * FLOOR_Y) - shadow_h // 2 + size // 40))

    # Ground the model slightly with a faint bounce shadow under its bbox.
    canvas.alpha_composite(model)
    return canvas


# Allow the model to use a bit more width for wide furniture while keeping height sane.
FIT_EXTRA = 1.0


def main():
    for p in sorted(ASSET_DIR.glob("*.glb")):
        if p.name.startswith("."):
            continue
        img = _render(p)
        out = OUT_DIR / (p.stem + ".png")
        img.save(out)
        print("rendered", p.name, "->", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
