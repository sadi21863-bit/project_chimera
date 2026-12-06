from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import trimesh

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / 'godot' / 'assets' / '3d' / 'dorm'
OUT_DIR = ROOT / 'godot' / 'assets' / '2d' / 'dorm_props'
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Warm hand-painted / low-poly-ish palette derived from the asset vertex colors.
LIGHT = np.array([0.92, 0.95, 1.0])
ISO = np.array([[1/math.sqrt(2), -1/math.sqrt(2), 0.0],
                [1/math.sqrt(6), 1/math.sqrt(6), -2/math.sqrt(6)]])

def project(v):
    p = v @ ISO.T
    return p

def render_glb(path: Path, size=320):
    scene = trimesh.load(path, force='scene')
    meshes = scene.dump(concatenate=False)
    allv = []
    faces = []
    colors = []
    # bake transforms are already present in Scene.dump meshes
    for mesh in meshes:
        if not isinstance(mesh, trimesh.Trimesh):
            continue
        base_cols = mesh.visual.vertex_colors
        verts = np.asarray(mesh.vertices, float)
        proj = project(verts)
        for fi, f in enumerate(np.asarray(mesh.faces, int)):
            tri3 = verts[f]
            tri2 = proj[f]
            # face normal in source coords
            n = np.cross(tri3[1]-tri3[0], tri3[2]-tri3[0])
            nn = np.linalg.norm(n)
            if nn < 1e-9:
                continue
            n /= nn
            # camera-facing-ish; cull backfaces only when strongly away
            # Keep both sides because some simple props contain flat panels.
            shade = 0.62 + 0.38 * max(0.0, float(np.dot(n, np.array([0.45, -0.35, 0.82]))))
            c = base_cols[f].mean(axis=0)[:3] if base_cols is not None else np.array([150,150,150])
            c = np.clip(c * shade, 0, 255).astype(np.uint8)
            depth = float(tri2[:,1].mean())
            faces.append((depth, tri2, tuple(c.tolist())))

    if not faces:
        return Image.new('RGBA', (size,size), (0,0,0,0))
    pts = np.concatenate([x[1] for x in faces], axis=0)
    mn, mx = pts.min(0), pts.max(0)
    span = max(mx-mn)
    pad = 0.12 * span
    center = (mn+mx)/2
    scale = (size-2*18) / (span + 2*pad)
    img = Image.new('RGBA', (size,size), (0,0,0,0))
    d = ImageDraw.Draw(img)

    # Ground shadow
    shadow_w = max(20, int(size*0.55))
    shadow_h = max(8, int(size*0.16))
    shadow = Image.new('RGBA', (shadow_w, shadow_h), (0,0,0,0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse((0,0,shadow_w,shadow_h), fill=(25,22,20,75))
    shadow = shadow.filter(ImageFilter.GaussianBlur(max(1, size//40)))
    img.alpha_composite(shadow, (size//2-shadow_w//2, size-shadow_h//2-12))

    origin = np.array([size/2, size/2+8])
    for depth, tri, c in sorted(faces, key=lambda x:x[0], reverse=True):
        q = (tri-center)*scale + origin
        q = [(float(x), float(y)) for x,y in q]
        d.polygon(q, fill=c+(255,))
        # subtle edge highlight
        d.line(q+[q[0]], fill=(255,255,255,38), width=max(1,size//180), joint='curve')
    return img

for p in sorted(ASSET_DIR.glob('*.glb')):
    if p.name.startswith('.'):
        continue
    out = OUT_DIR / (p.stem + '.png')
    render_glb(p).save(out)
    print('rendered', p.name, '->', out.relative_to(ROOT))
