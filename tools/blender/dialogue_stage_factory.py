"""Dialogue stage renders (J20): full-body + bust portrait renders of the cast.

Reuses the procedural cast models, outfits, palette, material helpers, PNG codec
and warm-key / cool-fill / ambient lighting from ``tools/blender/character_factory.py``
(imported as a sibling module; nothing in the sprite pipeline changes) but swaps
the steep true-iso sprite camera for a portrait camera:

  * perspective 85 mm (36 mm vertical sensor), ~eye level, front 3/4 pose
    (character yawed -14 deg toward the warm key light, camera straight front,
     slightly above: 7 deg elevation for stage, 4 deg for bust)
  * stage  : 512 x 768 RGBA, transparent film, full body auto-fitted to the
             character bounds over both poses with 5%% top/bottom margins
  * bust   : 384 x 384 RGBA, transparent film, head-and-shoulders window
             (0.66 * height_scale metres square, top 0.04 * height_scale above
             the highest head/hat vertex), identical framing for both poses
  * poses  : ``neutral`` (relaxed stance, eyes toward viewer) and ``talking``
             (raised open-hand gesture, head tilt, torso twist)
  * optional soft contact shadow under the feet on stage renders (``shadow=0``
    disables it); subtler than the sprite cell shadow because the camera is low.

Output (ONLY under %%TEMP%%/opencode/character_factory/):
    <char>/dialogue/stage_<char>_neutral.png     (stage)
    <char>/dialogue/stage_<char>_talking.png
    <char>/dialogue/bust_<char>_neutral.png      (bust)
    <char>/dialogue/bust_<char>_talking.png
    dialogue/<mode>/contact_sheet.png + manifest.json   (combined review sheet)
    dialogue/contact_sheet.png + manifest.json          (copy of final mode run)

Usage:
    blender -b --factory-startup --python tools/blender/dialogue_stage_factory.py -- all final
    blender -b --factory-startup --python tools/blender/dialogue_stage_factory.py -- detective draft
    blender -b --factory-startup --python tools/blender/dialogue_stage_factory.py -- alex,jordan final samples=12 only=stage
    blender -b --factory-startup --python tools/blender/dialogue_stage_factory.py -- all final threads=2 detail=1.75

Positional args after ``--``: <char_id|all|comma list> [draft|final] [views ignored]
Key=value tokens: samples=N, threads=N, detail=<seg multiplier>, only=both|stage|bust,
poses=neutral,talking, shadow=0|1, sheet=0|1.

NOTE: always redirect Blender stdout to a log file; piping it into
``Select-Object -First`` closes the pipe and blocks Blender.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import character_factory as cf  # noqa: E402

# --------------------------------------------------------------------------- config
OUT_ROOT = cf.OUT_ROOT                      # %TEMP%/opencode/character_factory
SHARED_DIR = OUT_ROOT / "dialogue"
CAST_ORDER = ["detective", "alex", "jordan", "sam", "riley", "morgan", "casey", "dean"]
POSES = ["neutral", "talking"]

STAGE_SIZES = {"draft": (256, 384), "final": (512, 768)}
BUST_SIZES = {"draft": (192, 192), "final": (384, 384)}
MODE_DEFAULT = {
    "draft": {"samples": 6, "threads": 2, "detail": 1.75, "denoise": False},
    "final": {"samples": 10, "threads": 2, "detail": 1.75, "denoise": True},
}
DENOISER = "OPENIMAGEDENOISE"
# FAST prefilter: silhouette-preserving and ~4x faster than ACCURATE on CPU for these flat-lit models.
DENOISE_PREFILTER = "FAST"

DIALOGUE_YAW_DEG = -14.0                    # root yaw: faces slightly screen-left / toward key
STAGE_EL_DEG = 7.0                          # portrait camera slightly above eye level
BUST_EL_DEG = 4.0
LENS_MM = 85.0
SENSOR_MM = 36.0
STAGE_MARGIN_X = 0.045
STAGE_MARGIN_Y = 0.050                      # 5% top/bottom margins on the fitted bounds
BUST_TOP_MARGIN_K = 0.040                   # * height scale, above highest head/hat vertex
BUST_SPAN_K = 0.66                          # * height scale, square window
SHADOW_ALPHA = 0.28


# --------------------------------------------------------------------------- poses
def dialogue_pose(name: str) -> dict:
    """Render pose parameters; arm tuples are (swing_x, extra_abduction, z_twist)."""
    if name == "neutral":
        return {
            "lift": 0.0, "lean": -0.010, "side_lean": 0.015, "twist": 0.020,
            "head_nod": 0.010, "head_turn": 0.110, "head_tilt": 0.020,
            "leg_l": (-0.010, 0.045, 0.0), "knee_l": 0.020,
            "leg_r": (-0.010, -0.035, 0.0), "knee_r": 0.020,
            "arm_l": (0.030, 0.015, 0.0), "elbow_l": -0.280,
            "arm_r": (-0.050, 0.010, 0.0), "elbow_r": -0.360,
        }
    if name == "talking":
        return {
            "lift": 0.004, "lean": -0.018, "side_lean": 0.008, "twist": 0.060,
            "head_nod": -0.030, "head_turn": 0.130, "head_tilt": 0.055,
            "leg_l": (-0.010, 0.045, 0.0), "knee_l": 0.020,
            "leg_r": (-0.010, -0.035, 0.0), "knee_r": 0.020,
            "arm_l": (-0.100, 0.015, 0.0), "elbow_l": -0.470,
            "arm_r": (-0.520, 0.150, -0.300), "elbow_r": -1.550,
        }
    raise ValueError("unknown pose %r" % name)


def apply_dialogue_pose(rig: dict, pose_name: str) -> dict:
    p = dialogue_pose(pose_name)
    rig["root"].rotation_euler = (0.0, 0.0, math.radians(DIALOGUE_YAW_DEG))
    rig["torso"].rotation_euler = (p["lean"], p["side_lean"], p["twist"])
    rig["head"].rotation_euler = (p["head_nod"], p["head_tilt"], p["head_turn"])
    for side, sign in (("l", 1.0), ("r", -1.0)):
        lx, ly, lz = p["leg_" + side]
        rig["leg_" + side].rotation_euler = (lx, ly, lz)
        rig["knee_" + side].rotation_euler = (p["knee_" + side], 0.0, 0.0)
        ax, aa, az = p["arm_" + side]
        rig["arm_" + side].rotation_euler = (ax, sign * (cf.ARM_ABD + aa), az)
        rig["elbow_" + side].rotation_euler = (p["elbow_" + side], 0.0, 0.0)
    low = min(cf.foot_low_z(p["leg_l"][0], p["knee_l"]), cf.foot_low_z(p["leg_r"][0], p["knee_r"]))
    rig["body"].location = (0.0, 0.0, -low + p["lift"])
    return p


# --------------------------------------------------------------------------- geometry sampling
def collect_points(only_under=None) -> np.ndarray:
    """World-space vertices of all evaluated meshes (optionally only descendants of an object)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    chunks = []
    for o in bpy.context.scene.objects:
        if o.type != "MESH":
            continue
        if only_under is not None:
            p = o
            ok = False
            while p is not None:
                if p == only_under:
                    ok = True
                    break
                p = p.parent
            if not ok:
                continue
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        n = len(me.vertices)
        if n:
            co = np.empty(n * 3, dtype=np.float64)
            me.vertices.foreach_get("co", co)
            co = co.reshape(n, 3)
            m = np.array(oe.matrix_world, dtype=np.float64)
            chunks.append(co @ m[:3, :3].T + m[:3, 3])
        oe.to_mesh_clear()
    if not chunks:
        return np.zeros((0, 3), dtype=np.float64)
    return np.concatenate(chunks, axis=0)


# --------------------------------------------------------------------------- portrait camera math
def _project_ndc(params: dict, pts: np.ndarray):
    """World points -> ndc (x right, y up) for a camera at T=(tx,0,tz), elevation el, distance dist."""
    el = math.radians(params["el_deg"])
    s, c = math.sin(el), math.cos(el)
    hv = (params["sensor"] * 0.5) / params["lens"]
    dx = pts[:, 0] - params["tx"]
    u = pts[:, 1] * s + (pts[:, 2] - params["tz"]) * c
    depth = params["dist"] + pts[:, 1] * c - (pts[:, 2] - params["tz"]) * s
    depth = np.maximum(depth, 1e-3)
    nx = dx / (depth * hv * params["aspect"])
    ny = u / (depth * hv)
    return nx, ny


def fit_camera_points(pts: np.ndarray, el_deg: float, aspect: float, mx: float, my: float,
                      lens: float = LENS_MM, sensor: float = SENSOR_MM, iters: int = 60, tx: float | None = None) -> dict:
    """Iteratively fit a perspective camera so the ndc bounds of ``pts`` sit at +-(1-2m).

    ``tx`` pins the aim to a fixed world x (e.g. 0.0 = character body axis); when
    None the horizontal centre of the point bounds is used.
    """
    el = math.radians(el_deg)
    half_v = (sensor * 0.5) / lens
    params = {
        "tx": float(tx) if tx is not None else 0.5 * (float(pts[:, 0].min()) + float(pts[:, 0].max())),
        "tz": 0.5 * (float(pts[:, 2].min()) + float(pts[:, 2].max())),
        "dist": max(2.0, float(pts[:, 2].max() - pts[:, 2].min()) * 3.0),
        "el_deg": el_deg, "aspect": aspect, "lens": lens, "sensor": sensor,
    }
    hu = 1.0 - 2.0 * mx
    hv = 1.0 - 2.0 * my
    recenter_x = tx is None
    for _ in range(iters):
        nx, ny = _project_ndc(params, pts)
        lo_u, hi_u = float(nx.min()), float(nx.max())
        cy = 0.5 * (float(ny.min()) + float(ny.max()))
        ey = 0.5 * (float(ny.max()) - float(ny.min()))
        if recenter_x:
            cx = 0.5 * (lo_u + hi_u)
            ex = 0.5 * (hi_u - lo_u)
            params["tx"] += cx * (params["dist"] * half_v * aspect)
        else:
            ex = max(abs(lo_u), abs(hi_u))
        params["tz"] += cy * (params["dist"] * half_v) / max(math.cos(el), 0.2)
        ratio = max(ex / hu, ey / hv, 1e-9)
        params["dist"] *= ratio
    nx, ny = _project_ndc(params, pts)
    params["ndc_points_bounds"] = [float(nx.min()), float(nx.max()), float(ny.min()), float(ny.max())]
    return params


def apply_camera(cam, params: dict) -> None:
    el = math.radians(params["el_deg"])
    d = params["dist"]
    cam.data.type = "PERSP"
    cam.data.lens = params["lens"]
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = params["sensor"]
    cam.data.sensor_width = params["sensor"]
    cam.data.clip_start = 0.05
    cam.data.clip_end = 100.0
    cam.location = (params["tx"], -d * math.cos(el), params["tz"] + d * math.sin(el))
    cam.rotation_euler = (math.radians(90.0 - params["el_deg"]), 0.0, 0.0)


def make_camera():
    cam_d = bpy.data.cameras.new("DialogueCam")
    cam = bpy.data.objects.new("DialogueCam", cam_d)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


# --------------------------------------------------------------------------- render config
def configure_dialogue_render(w: int, h: int, samples: int, threads: int, denoise: bool = False) -> None:
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = bool(denoise)
    if denoise:
        sc.cycles.denoiser = DENOISER
        sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        sc.cycles.denoising_prefilter = DENOISE_PREFILTER
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.max_bounces = 3
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 2
    sc.cycles.transmission_bounces = 0
    sc.cycles.transparent_max_bounces = 4
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.render.use_persistent_data = True
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    sc.render.image_settings.compression = 25
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0
    sc.render.threads_mode = "FIXED"
    sc.render.threads = threads


# --------------------------------------------------------------------------- image helpers
def alpha_stats(arr_u8: np.ndarray, clip_threshold: int = 8) -> dict:
    a = arr_u8[..., 3]
    h, w = a.shape
    ys, xs = np.where(a > 24)
    if len(xs) == 0:
        return {"empty": True, "bbox": [0, 0, 0, 0], "margins_px": {"left": 0, "right": 0, "top": 0, "bottom": 0},
                "alpha_min": int(a.min()), "alpha_max": int(a.max()),
                "touches_border": {"top": True, "bottom": True, "left": True, "right": True}}
    margins = {"left": int(xs.min()), "right": int(w - 1 - xs.max()), "top": int(ys.min()), "bottom": int(h - 1 - ys.max())}
    border = {
        "top": bool(a[0, :].max() > clip_threshold),
        "bottom": bool(a[-1, :].max() > clip_threshold),
        "left": bool(a[:, 0].max() > clip_threshold),
        "right": bool(a[:, -1].max() > clip_threshold),
    }
    return {
        "empty": False,
        "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
        "margins_px": margins,
        "alpha_min": int(a.min()),
        "alpha_max": int(a.max()),
        "touches_border": border,
    }


def composite_ground_shadow(img_u8: np.ndarray, params: dict, res: tuple[int, int], alpha: float = SHADOW_ALPHA) -> np.ndarray:
    """Soft elliptical contact shadow under the feet, projected with the stage camera."""
    w, h = res
    f = img_u8.astype(np.float32) / 255.0
    probe = np.array([[0.0, 0.0, 0.002], [0.30, 0.0, 0.002], [-0.30, 0.0, 0.002]], dtype=np.float64)
    nx, ny = _project_ndc(params, probe)
    cx = (float(nx[0]) * 0.5 + 0.5) * w
    cy = (1.0 - (float(ny[0]) * 0.5 + 0.5)) * h
    half_px = abs(float(nx[1]) - float(nx[0])) * 0.5 * w  # 0.30 m at the ground plane
    rx = max(8.0, half_px * 0.80)                          # ~0.24 m half-width
    ry = max(2.5, rx * 0.21)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    sa = np.clip(1.0 - d, 0.0, 1.0) ** 1.45 * alpha
    ca = f[..., 3]
    oa = sa + ca * (1.0 - sa)
    shadow_rgb = np.array([0.055, 0.048, 0.042], dtype=np.float32)
    rgb = (shadow_rgb[None, None, :] * sa[..., None] + f[..., :3] * (ca * (1.0 - sa))[..., None]) / np.maximum(oa, 1e-6)[..., None]
    out = np.concatenate([rgb, oa[..., None]], axis=2)
    return np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8)


# --------------------------------------------------------------------------- one character
def render_character(cid: str, mode: str, cfg: dict, only: str, poses: list[str], shadow: bool) -> dict:
    spec = cf.CHARACTERS[cid]
    k = spec["height"] / cf.MODEL_H
    out_dir = OUT_ROOT / cid / "dialogue"
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_raw = out_dir / "_raw_tmp.png"

    bpy.ops.wm.read_factory_settings(use_empty=True)
    cf._MATS.clear()
    cf.QUALITY["seg"] = float(cfg["detail"])
    cf.QUALITY["face_detail"] = bool(cfg.get("face_detail", True))
    try:
        rig = cf.build_character(spec)
        cf.setup_lights()
        cam = make_camera()
        scene = bpy.context.scene

        # close-up face extras: talking pose opens the mouth (base mouth hidden while talking)
        mouth_closed = bpy.data.objects.get("mouth")
        mouth_open = None
        if cf.QUALITY.get("face_detail"):
            mouth_open = cf.sphere(rig["head"], "dlg_mouth_open", 0.0, -0.1045, 0.0575, 0.0165, "#6f3434",
                                   scale=(1.0, 0.42, 0.60), rough=0.6, segs=14, rings=8)
            mouth_open.hide_render = True

        def set_pose(pose_name: str) -> None:
            apply_dialogue_pose(rig, pose_name)
            if mouth_open is not None:
                talking = pose_name == "talking"
                mouth_open.hide_render = not talking
                if mouth_closed is not None:
                    mouth_closed.hide_render = talking

        # ---- sample bounds in both poses (all vertices + head-only vertices)
        all_pts, head_pts = {}, {}
        for pose in POSES:
            set_pose(pose)
            all_pts[pose] = collect_points()
            head_pts[pose] = collect_points(only_under=rig["head"])
        pts_stage = np.concatenate([all_pts[p] for p in POSES], axis=0)
        z_head_top = float(max(head_pts[p][:, 2].max() for p in POSES))

        stage_w, stage_h = STAGE_SIZES[mode]
        bust_w, bust_h = BUST_SIZES[mode]
        records = {"display_name": spec.get("display_name", cid.title()), "height_m": spec["height"],
                   "out_dir": "%s/dialogue" % cid, "poses": {}}
        timings = {}
        for pose in poses:
            records["poses"][pose] = {}

        t0 = time.time()
        # ================================================================ STAGE pass
        if only in ("both", "stage"):
            stage_params = fit_camera_points(pts_stage, STAGE_EL_DEG, stage_w / stage_h,
                                             STAGE_MARGIN_X, STAGE_MARGIN_Y, tx=0.0)
            apply_camera(cam, stage_params)
            configure_dialogue_render(stage_w, stage_h, cfg["samples"], cfg["threads"], cfg.get("denoise", False))
            for pose in poses:
                tp = time.time()
                set_pose(pose)
                scene.render.filepath = str(tmp_raw)
                bpy.ops.render.render(write_still=True)
                arr = cf.png_read(tmp_raw)
                if shadow:
                    arr = composite_ground_shadow(arr, stage_params, (stage_w, stage_h))
                dest = out_dir / ("stage_%s_%s.png" % (cid, pose))
                cf.png_write(dest, arr)
                st = alpha_stats(arr)
                records["poses"][pose]["stage"] = {
                    "file": "%s/dialogue/%s" % (cid, dest.name),
                    "size": [stage_w, stage_h],
                    "bytes": dest.stat().st_size,
                    "alpha": st,
                    "render_sec": round(time.time() - tp, 2),
                }
            records["stage_camera"] = {
                "type": "perspective", "lens_mm": LENS_MM, "sensor_mm": SENSOR_MM, "sensor_fit": "VERTICAL",
                "elevation_deg": STAGE_EL_DEG, "yaw_character_deg": DIALOGUE_YAW_DEG,
                "distance_m": round(stage_params["dist"], 4), "target_world_m": [round(stage_params["tx"], 4), 0.0, round(stage_params["tz"], 4)],
                "margins": {"x": STAGE_MARGIN_X, "y": STAGE_MARGIN_Y},
                "ndc_bounds_points": [round(v, 4) for v in stage_params["ndc_points_bounds"]],
                "baked_contact_shadow": bool(shadow),
            }
            timings["stage"] = round(time.time() - t0, 2)

        # ================================================================ BUST pass
        t1 = time.time()
        if only in ("both", "bust"):
            top = z_head_top + BUST_TOP_MARGIN_K * k
            span = BUST_SPAN_K * k
            bottom = top - span
            corners = np.array([[x, 0.0, z] for x in (-0.5 * span, 0.5 * span) for z in (bottom, top)], dtype=np.float64)
            bust_params = fit_camera_points(corners, BUST_EL_DEG, bust_w / bust_h, 0.0, 0.0, tx=0.0)
            apply_camera(cam, bust_params)
            configure_dialogue_render(bust_w, bust_h, cfg["samples"], cfg["threads"], cfg.get("denoise", False))
            for pose in poses:
                tp = time.time()
                set_pose(pose)
                scene.render.filepath = str(tmp_raw)
                bpy.ops.render.render(write_still=True)
                arr = cf.png_read(tmp_raw)
                dest = out_dir / ("bust_%s_%s.png" % (cid, pose))
                cf.png_write(dest, arr)
                st = alpha_stats(arr)
                records["poses"][pose]["bust"] = {
                    "file": "%s/dialogue/%s" % (cid, dest.name),
                    "size": [bust_w, bust_h],
                    "bytes": dest.stat().st_size,
                    "alpha": st,
                    "render_sec": round(time.time() - tp, 2),
                }
            records["bust_camera"] = {
                "type": "perspective", "lens_mm": LENS_MM, "sensor_mm": SENSOR_MM, "sensor_fit": "VERTICAL",
                "elevation_deg": BUST_EL_DEG, "yaw_character_deg": DIALOGUE_YAW_DEG,
                "distance_m": round(bust_params["dist"], 4), "target_world_m": [round(bust_params["tx"], 4), 0.0, round(bust_params["tz"], 4)],
                "window_world_m": {"top": round(top, 4), "bottom": round(bottom, 4), "span": round(span, 4)},
                "head_top_z": round(z_head_top, 4),
            }
            timings["bust"] = round(time.time() - t1, 2)

        if tmp_raw.exists():
            tmp_raw.unlink()
        records["timing_sec"] = round(time.time() - t0, 2)
        records["timing_split_sec"] = timings
        # clip warnings: stage = any border; bust = top/left/right only (torso is
        # intentionally cut by the bottom edge of the head-and-shoulders frame).
        warns = []
        for pose in poses:
            for pass_name in ("stage", "bust"):
                entry = records["poses"][pose].get(pass_name)
                if not entry:
                    continue
                tb = entry["alpha"]["touches_border"]
                sides = ("top", "bottom", "left", "right") if pass_name == "stage" else ("top", "left", "right")
                if any(tb[s] for s in sides):
                    warns.append("%s %s %s %s" % (pass_name, cid, pose, [s for s in sides if tb[s]]))
        records["clip_warnings"] = warns
        print("  [dialogue/%s] %s %s done in %.1fs (%s)" % (
            mode, cid, "+".join(poses), records["timing_sec"],
            " ".join("%s=%.1fs" % (kk, vv) for kk, vv in timings.items())), flush=True)
        if warns:
            print("  WARN_CLIP dialogue %s" % warns, flush=True)
        return records
    finally:
        cf.QUALITY["seg"] = 1.0
        cf.QUALITY["face_detail"] = False


# --------------------------------------------------------------------------- contact sheet
def _box_matrix(n_in: int, n_out: int) -> np.ndarray:
    m = np.zeros((n_out, n_in), dtype=np.float32)
    scale = n_in / n_out
    for j in range(n_out):
        a = j * scale
        b = (j + 1) * scale
        i0 = int(math.floor(a))
        i1 = min(n_in, int(math.ceil(b)))
        for i in range(i0, i1):
            ov = min(b, i + 1.0) - max(a, float(i))
            if ov > 0:
                m[j, i] = ov / scale
    return m


def resize_rgba_premul(img_f: np.ndarray, out_w: int, out_h: int) -> np.ndarray:
    """Area-average (box) resample of straight-alpha float RGBA in premultiplied space."""
    a = img_f[..., 3:4]
    prem = np.concatenate([img_f[..., :3] * a, a], axis=2).astype(np.float32)
    wy = _box_matrix(img_f.shape[0], out_h)
    wx = _box_matrix(img_f.shape[1], out_w)
    tmp = (wy @ prem.reshape(img_f.shape[0], -1)).reshape(out_h, img_f.shape[1], 4)
    out = np.einsum("yxc,zx->yzc", tmp, wx, optimize=True)
    oa = out[..., 3:4]
    rgb = np.where(oa > 1e-6, out[..., :3] / np.maximum(oa, 1e-6), 0.0)
    return np.concatenate([rgb, oa], axis=2)


def _load_float(path: Path) -> np.ndarray:
    return cf.png_read(path).astype(np.float32) / 255.0


def _paste(sheet: np.ndarray, img_f: np.ndarray, x: int, y: int, bg_rgb) -> None:
    h, w = img_f.shape[:2]
    a = img_f[..., 3:4]
    bg = np.array(bg_rgb, dtype=np.float32) / 255.0
    sheet[y:y + h, x:x + w, :3] = img_f[..., :3] * a + bg[None, None, :] * (1.0 - a)


def build_contact_sheet(dest: Path, mode: str, chars: list[str]) -> list[str]:
    """Review sheet: one card per character [stage neutral | stage talking | bust neutral / talking]."""
    stage_w, stage_h = STAGE_SIZES[mode]
    bust_w, bust_h = BUST_SIZES[mode]
    TH_STAGE = (170, 255)
    TH_BUST = 125
    PAD, GAP_BLOCK, GAP_ROW = 12, 12, 12
    CARD_PAD, INNER_GAP = 8, 6
    CARD_W = CARD_PAD + TH_STAGE[0] + INNER_GAP + TH_STAGE[0] + INNER_GAP + TH_BUST + CARD_PAD
    TITLE_H = 20
    CARD_H = 6 + TITLE_H + TH_STAGE[1] + 6
    COLS = 4
    rows = max(1, (len(chars) + COLS - 1) // COLS)
    HEADER_H = 30
    sheet_w = PAD * 2 + COLS * CARD_W + (COLS - 1) * GAP_BLOCK
    sheet_h = PAD * 2 + HEADER_H + rows * CARD_H + (rows - 1) * GAP_ROW

    sheet = np.zeros((sheet_h, sheet_w, 4), dtype=np.float32)
    sheet[..., :3] = np.array([19, 22, 26], dtype=np.float32) / 255.0
    sheet[..., 3] = 1.0
    c_title = np.array([238, 228, 204], dtype=np.float32) / 255.0
    c_head = np.array([150, 158, 170], dtype=np.float32) / 255.0
    c_sub = np.array([120, 128, 140], dtype=np.float32) / 255.0
    card_bg = (33, 37, 44)
    cell_bg = (48, 53, 62)

    # column legend (layout repeats in every card)
    bx0 = PAD + CARD_PAD
    for label, dx in (("STAGE - NEUTRAL", 0), ("STAGE - TALKING", TH_STAGE[0] + INNER_GAP),
                      ("BUST N / T", 2 * TH_STAGE[0] + 2 * INNER_GAP)):
        cf.draw_text(sheet, bx0 + dx + 2, PAD + 2, label, c_head, 2)

    placed = []
    for i, cid in enumerate(chars):
        col = i % COLS
        row = i // COLS
        cx0 = PAD + col * (CARD_W + GAP_BLOCK)
        cy0 = PAD + HEADER_H + row * (CARD_H + GAP_ROW)
        # card
        sheet[cy0:cy0 + CARD_H, cx0:cx0 + CARD_W, :3] = np.array(card_bg, dtype=np.float32) / 255.0
        name = cf.CHARACTERS[cid].get("display_name", cid.title()).upper()
        cf.draw_text(sheet, cx0 + CARD_PAD + 1, cy0 + 8, name, c_title, 2)
        # thumbs
        paths = {
            "stage_n": OUT_ROOT / cid / "dialogue" / ("stage_%s_neutral.png" % cid),
            "stage_t": OUT_ROOT / cid / "dialogue" / ("stage_%s_talking.png" % cid),
            "bust_n": OUT_ROOT / cid / "dialogue" / ("bust_%s_neutral.png" % cid),
            "bust_t": OUT_ROOT / cid / "dialogue" / ("bust_%s_talking.png" % cid),
        }
        if not all(p.exists() for p in paths.values()):
            cf.draw_text(sheet, cx0 + CARD_PAD + 2, cy0 + 34, "MISSING FRAMES", c_sub, 2)
            placed.append(cid)
            continue
        img_y = cy0 + 6 + TITLE_H
        x_stage1 = cx0 + CARD_PAD
        x_stage2 = x_stage1 + TH_STAGE[0] + INNER_GAP
        x_bust = x_stage2 + TH_STAGE[0] + INNER_GAP
        # stage thumbnails
        for x0, key in ((x_stage1, "stage_n"), (x_stage2, "stage_t")):
            sheet[img_y:img_y + TH_STAGE[1], x0:x0 + TH_STAGE[0], :3] = np.array(cell_bg, dtype=np.float32) / 255.0
            th = resize_rgba_premul(_load_float(paths[key]), TH_STAGE[0], TH_STAGE[1])
            _paste(sheet, th, x0, img_y, cell_bg)
        # bust thumbnails stacked
        y_b1 = img_y
        y_b2 = img_y + TH_BUST + 5
        for y0, key in ((y_b1, "bust_n"), (y_b2, "bust_t")):
            sheet[y0:y0 + TH_BUST, x_bust:x_bust + TH_BUST, :3] = np.array(cell_bg, dtype=np.float32) / 255.0
            th = resize_rgba_premul(_load_float(paths[key]), TH_BUST, TH_BUST)
            _paste(sheet, th, x_bust, y0, cell_bg)
        # tiny captions on the inner bottom edges (N / T markers on busts)
        cf.draw_text(sheet, x_bust + 4, y_b1 + 4, "N", (150, 158, 170), 1)
        cf.draw_text(sheet, x_bust + 4, y_b2 + 4, "T", (150, 158, 170), 1)
        placed.append(cid)

    png_write_u8 = np.clip(sheet * 255.0 + 0.5, 0, 255).astype(np.uint8)
    cf.png_write(dest, png_write_u8)
    return placed


# --------------------------------------------------------------------------- CLI + main
def parse_cli(argv: list[str]) -> dict:
    pos, kv = [], {}
    for tok in argv:
        if "=" in tok:
            k, v = tok.split("=", 1)
            kv[k.strip().lower()] = v.strip()
        elif tok.strip():
            pos.append(tok.strip())
    char_arg = pos[0].lower() if pos else "all"
    mode = pos[1].lower() if len(pos) > 1 else "final"
    if mode not in ("draft", "final"):
        raise SystemExit("unknown mode %r (draft|final)" % mode)
    if char_arg == "all":
        chars = list(CAST_ORDER)
    else:
        chars = [c.strip() for c in char_arg.split(",") if c.strip()]
        bad = [c for c in chars if c not in cf.CHARACTERS]
        if not chars or bad:
            raise SystemExit("unknown character(s) %r (choose: %s, all)" % (bad or char_arg, ", ".join(CAST_ORDER)))
    cfg = dict(MODE_DEFAULT[mode])
    if "samples" in kv:
        cfg["samples"] = int(kv["samples"])
    if "threads" in kv:
        cfg["threads"] = int(kv["threads"])
    if "detail" in kv:
        cfg["detail"] = float(kv["detail"])
    if "denoise" in kv:
        cfg["denoise"] = kv["denoise"].lower() not in ("0", "false", "no")
    cfg["face_detail"] = kv.get("face_detail", "1").lower() not in ("0", "false", "no")
    only = kv.get("only", "both").lower()
    if only not in ("both", "stage", "bust"):
        raise SystemExit("only must be both|stage|bust")
    poses_tok = kv.get("poses", "neutral,talking").lower()
    poses = [p.strip() for p in poses_tok.split(",") if p.strip()]
    bad = [p for p in poses if p not in POSES]
    if bad or not poses:
        raise SystemExit("unknown poses %r (valid: %s)" % (bad, ", ".join(POSES)))
    return {
        "chars": chars, "mode": mode, "cfg": cfg, "only": only, "poses": poses,
        "shadow": kv.get("shadow", "1") not in ("0", "false", "no"),
        "sheet": kv.get("sheet", "1") not in ("0", "false", "no"),
    }


def _complete_chars(mode: str) -> list[str]:
    found = []
    for cid in CAST_ORDER:
        d = OUT_ROOT / cid / "dialogue"
        if all((d / ("stage_%s_%s.png" % (cid, p))).exists() and (d / ("bust_%s_%s.png" % (cid, p))).exists() for p in POSES):
            found.append(cid)
    return found


def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    opts = parse_cli(args)
    mode = opts["mode"]
    t_all = time.time()
    print("DIALOGUE_FACTORY_START chars=%s mode=%s poses=%s only=%s samples=%d threads=%d detail=%.2f out=%s" % (
        opts["chars"], mode, opts["poses"], opts["only"], opts["cfg"]["samples"], opts["cfg"]["threads"],
        opts["cfg"]["detail"], OUT_ROOT), flush=True)

    records = {}
    manifest_path = SHARED_DIR / mode / "manifest.json"
    if manifest_path.exists():
        try:
            old = json.loads(manifest_path.read_text(encoding="utf-8"))
            if old.get("mode") == mode:
                records.update(old.get("characters", {}))
        except Exception:
            pass

    for cid in opts["chars"]:
        records[cid] = render_character(cid, mode, opts["cfg"], opts["only"], opts["poses"], opts["shadow"])
        if opts["only"] != "both":
            # partial run: keep the merged manifest accurate only for full runs
            pass

    chars_on_disk = _complete_chars(mode) if opts["only"] == "both" and set(opts["poses"]) == set(POSES) else []
    sheet_rel = None
    if opts["sheet"] and chars_on_disk:
        sheet_dir = SHARED_DIR / mode
        sheet_dir.mkdir(parents=True, exist_ok=True)
        sheet_path = sheet_dir / "contact_sheet.png"
        build_contact_sheet(sheet_path, mode, chars_on_disk)
        sheet_rel = "dialogue/%s/contact_sheet.png" % mode
        print("CONTACT_SHEET %s chars=%s" % (sheet_path, ",".join(chars_on_disk)), flush=True)

    manifest = {
        "factory": "dialogue_stage_factory",
        "version": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "mode": mode,
        "poses": POSES,
        "pose_info": {
            "neutral": "Relaxed standing pose, arms at sides with slight elbow bend, eyes toward viewer.",
            "talking": "Friendly raised open-hand gesture (screen-right arm), head tilt, slight torso twist.",
        },
        "sizes": {"stage": list(STAGE_SIZES[mode]), "bust": list(BUST_SIZES[mode])},
        "settings": {"samples": opts["cfg"]["samples"], "threads": opts["cfg"]["threads"],
                     "detail_seg_multiplier": opts["cfg"]["detail"], "denoise": opts["cfg"].get("denoise", False),
                     "denoiser": DENOISER if opts["cfg"].get("denoise") else None,
                     "denoise_prefilter": DENOISE_PREFILTER if opts["cfg"].get("denoise") else None,
                     "face_detail": opts["cfg"].get("face_detail", True), "cycles_device": "CPU",
                     "film_transparent": True, "view_transform": "Standard", "engine": "CYCLES"},
        "camera": {
            "type": "perspective", "lens_mm": LENS_MM, "sensor_mm": SENSOR_MM, "sensor_fit": "VERTICAL",
            "character_yaw_deg": DIALOGUE_YAW_DEG, "stage_elevation_deg": STAGE_EL_DEG, "bust_elevation_deg": BUST_EL_DEG,
            "stage_margins": {"x": STAGE_MARGIN_X, "y": STAGE_MARGIN_Y},
            "bust_window_k": {"top_margin": BUST_TOP_MARGIN_K, "span": BUST_SPAN_K},
            "note": "Portrait camera (eye-level, front 3/4); NOT the steep true-iso room/sprite camera. Lighting matches character_factory (warm key + cool fill + cool world ambient).",
        },
        "contact_sheet": sheet_rel,
        "characters_in_sheet": chars_on_disk,
        "characters": records,
        "run_chars": opts["chars"],
        "run_sec": round(time.time() - t_all, 2),
    }
    if opts["only"] == "both" and opts["sheet"]:
        (SHARED_DIR / mode).mkdir(parents=True, exist_ok=True)
        (SHARED_DIR / mode / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        if mode == "final" and set(opts["poses"]) == set(POSES):
            # top-level copies for the final mode (obvious paths for review)
            SHARED_DIR.mkdir(parents=True, exist_ok=True)
            if (SHARED_DIR / mode / "contact_sheet.png").exists():
                (SHARED_DIR / "contact_sheet.png").write_bytes((SHARED_DIR / mode / "contact_sheet.png").read_bytes())
            (SHARED_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("DIALOGUE_FACTORY_DONE chars=%s mode=%s total_sec=%.1f" % (opts["chars"], mode, time.time() - t_all), flush=True)


if __name__ == "__main__":
    main()
