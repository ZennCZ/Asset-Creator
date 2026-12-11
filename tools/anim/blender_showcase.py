"""Runs INSIDE Blender (headless): renders the showcase timeline of tools/anim/showcase.py as RGBA frames.

    Blender -b <animal_dir>/<Id>.blend -P tools/anim/blender_showcase.py -- <animal_dir> <timeline.json> <out_dir>

Clip sampling is the same as tools/anim/blender_preview.py (Roblox-style: rotation slerp + translation lerp, easing of
the pose at the start key). A segment fades in from the previous segment's pose (which keeps playing: a loop wraps,
a one-shot holds its last pose) over "fade" seconds. A perspective camera looks along the fixed direction "view" and
follows the pose smoothly (see the camera section), so nothing leaves the frame. "light": flat (default) | studio |
shadows. Writes <out_dir>/f_0001.png ...
Axis mapping matches tools/voxel/blender_build.py: Roblox (x, y, z) -> Blender (-x, z, y).
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
ANIMAL_DIR, TIMELINE, OUT = (os.path.abspath(a) for a in argv[:3])
os.makedirs(OUT, exist_ok=True)

rig = json.load(open(os.path.join(ANIMAL_DIR, "rig.json"), encoding="utf-8"))
tl = json.load(open(TIMELINE, encoding="utf-8"))
FPS, (W, H), FADE, TOTAL = tl["fps"], tl["size"], tl["fade"], tl["total"]
M = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))  # Roblox -> Blender (proper rotation, det = +1)


def r2b(v):
    return Vector((-v[0], v[2], v[1]))


def cf_to_qt(cf):
    R = Matrix(((cf[3], cf[4], cf[5]), (cf[6], cf[7], cf[8]), (cf[9], cf[10], cf[11])))
    return (M @ R @ M.inverted()).to_quaternion(), r2b(cf[0:3])


def bounce_out(t):
    n, d = 7.5625, 2.75
    if t < 1 / d:
        return n * t * t
    if t < 2 / d:
        t -= 1.5 / d
        return n * t * t + 0.75
    if t < 2.5 / d:
        t -= 2.25 / d
        return n * t * t + 0.9375
    t -= 2.625 / d
    return n * t * t + 0.984375


def elastic_out(t):
    if t in (0, 1):
        return t
    return 2 ** (-10 * t) * math.sin((t - 0.075) * (2 * math.pi) / 0.3) + 1


def ease(style, direction, t):
    if style == "Constant":
        return 0.0
    if style == "Linear":
        return t
    base = {"Cubic": lambda x: x ** 3, "CubicV2": lambda x: x ** 3,
            "Bounce": lambda x: 1 - bounce_out(1 - x), "Elastic": lambda x: 1 - elastic_out(1 - x)}[style]
    if direction == "In":
        return base(t)
    if direction == "Out":
        return 1 - base(1 - t)
    return base(2 * t) / 2 if t < 0.5 else 1 - base(2 - 2 * t) / 2


# --- rig: parent objects (origins are at joint pivots) ------------------------------------
objs = {o.name: o for o in bpy.data.objects if o.type == "MESH" and o.name in rig["parts"]}
rest = {n: o.matrix_world.copy() for n, o in objs.items()}
for name, ob in objs.items():
    parent = rig["parts"][name]["parent"]
    if parent in objs:
        ob.parent = objs[parent]
        ob.matrix_parent_inverse = rest[parent].inverted()
        ob.matrix_basis = rest[name]
bpy.context.view_layer.update()
PIVOT = {n: r2b(rig["parts"][n]["pivot"]) for n in objs}

for seg in tl["segments"]:
    seg["keys"] = sorted(seg["keyframes"], key=lambda k: k["time"])


def sample_clip(keys, t):
    """{joint: (quaternion, translation)} of one clip at local time t (clamped to the clip)"""
    t = min(max(t, keys[0]["time"]), keys[-1]["time"])
    for a, b in zip(keys, keys[1:]):
        if a["time"] <= t <= b["time"]:
            u = (t - a["time"]) / max(1e-6, b["time"] - a["time"])
            out = {}
            for j in objs:
                pa, pb = a["poses"].get(j), b["poses"].get(j)
                if pa is None or pb is None:
                    continue
                al = ease(pa["style"], pa["dir"], u)
                qa, ta = cf_to_qt(pa["cf"])
                qb, tb = cf_to_qt(pb["cf"])
                out[j] = (qa.slerp(qb, al), ta.lerp(tb, al))
            return out
    return {j: cf_to_qt(p["cf"]) for j, p in keys[-1]["poses"].items() if j in objs}


def seg_pose(seg, local):
    """the segment's clip at its local time: loops wrap, one-shots hold the last pose"""
    length = seg["length"]
    t = (local % length) if seg["loop"] and length > 0 else min(local, length)
    return sample_clip(seg["keys"], t)


def blend(pa, pb, w):
    out = {}
    for j in objs:
        qa, ta = pa.get(j, (Quaternion(), Vector()))
        qb, tb = pb.get(j, (Quaternion(), Vector()))
        out[j] = (qa.slerp(qb, w), ta.lerp(tb, w))
    return out


def pose_at(T):
    segs = tl["segments"]
    i = max(k for k, s in enumerate(segs) if s["start"] <= T + 1e-9) if T > 0 else 0
    seg = segs[i]
    local = T - seg["start"]
    cur = seg_pose(seg, local)
    if i > 0 and local < FADE:
        prev = segs[i - 1]
        x = local / FADE
        w = x * x * (3 - 2 * x)  # smoothstep
        return blend(seg_pose(prev, prev["dur"] + local), cur, w)
    return cur


def apply(pose):
    for name, ob in objs.items():
        q, t = pose.get(name, (Quaternion(), Vector()))
        ob.matrix_basis = Matrix.Translation(PIVOT[name] + t) @ q.to_matrix().to_4x4()
    bpy.context.view_layer.update()


def corners():
    for ob in objs.values():
        for c in ob.bound_box:
            yield ob.matrix_world @ Vector(c)


# --- render setup -------------------------------------------------------------------------
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
LIGHT = tl.get("light", "flat")
scene.display.shading.light = "FLAT" if LIGHT == "flat" else "STUDIO"
scene.display.shading.color_type = "TEXTURE"
scene.display.shading.show_shadows = LIGHT == "shadows"
scene.display.shading.shadow_intensity = 0.3
scene.display.render_aa = "16"
scene.render.film_transparent = True
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"

LENS, SENSOR, MARGIN = 70.0, 36.0, 0.07
cam = bpy.data.objects.new("ShowcaseCam", bpy.data.cameras.new("ShowcaseCam"))
scene.collection.objects.link(cam)
cam.data.lens, cam.data.sensor_width, cam.data.sensor_fit = LENS, SENSOR, "HORIZONTAL"
scene.camera = cam

# --- camera: a fixed direction; it follows the pose smoothly and keeps it in the frame -------
# A static camera fitted to the whole timeline makes the animal small when one clip rises or spreads (a roar, a
# flight). Per sample: the pose's box centre and the smallest distance that keeps every corner inside the frame
# (analytic, pinhole camera); centres are averaged over +-1 s, distances take the max over +-1 s and are then averaged
# over +-0.5 s, so every frame still fits and the dolly is smooth.
N = int(round(TOTAL * FPS))
times = [i / FPS for i in range(N)]
D = Vector(tl["view"]).normalized()              # from the animal towards the camera
FWD = -D
RIGHT = FWD.cross(Vector((0, 0, 1))).normalized()
UP = RIGHT.cross(FWD).normalized()
TX = (SENSOR / 2 / LENS) * (1 - 2 * MARGIN)
TY = (SENSOR / 2 / LENS) * (H / W) * (1 - 2 * MARGIN)
STEP = 2
idx = sorted(set(list(range(0, N, STEP)) + [N - 1]))
boxes, centres = [], []
for i in idx:
    apply(pose_at(times[i]))
    pts = list(corners())
    boxes.append(pts)
    lo = Vector([min(p[k] for p in pts) for k in range(3)])
    hi = Vector([max(p[k] for p in pts) for k in range(3)])
    c = (lo + hi) / 2
    # centre the silhouette as the camera sees it, not the 3D box (a long tail or a raised wing shifts it)
    xs = [(p - c).dot(RIGHT) for p in pts]
    ys = [(p - c).dot(UP) for p in pts]
    centres.append(c + RIGHT * (max(xs) + min(xs)) / 2 + UP * (max(ys) + min(ys)) / 2)


def window(values, i, seconds, how):
    t0 = times[idx[i]]
    sel = [v for j, v in enumerate(values) if abs(times[idx[j]] - t0) <= seconds]
    if how == "max":
        return max(sel)
    if how == "mean_vec":
        return sum(sel, Vector()) / len(sel)
    return sum(sel) / len(sel)


ctr = [window(centres, i, 1.0, "mean_vec") for i in range(len(idx))]
need = []
for pts, c in zip(boxes, ctr):
    d = 0.0
    for p in pts:
        rel = p - c
        k = rel.dot(D)
        d = max(d, k + abs(rel.dot(RIGHT)) / TX, k + abs(rel.dot(UP)) / TY)
    need.append(d)
dmax = [window(need, i, 1.0, "max") for i in range(len(idx))]
dist = [window(dmax, i, 0.5, "mean") * 1.02 for i in range(len(idx))]
print("SHOWCASE_CAM dist", round(min(dist), 2), "..", round(max(dist), 2))


def camera_at(i):
    """centre and distance of frame i, linear between the samples"""
    j = max(k for k, f in enumerate(idx) if f <= i)
    if idx[j] == i or j == len(idx) - 1:
        return ctr[j], dist[j]
    u = (i - idx[j]) / (idx[j + 1] - idx[j])
    return ctr[j].lerp(ctr[j + 1], u), dist[j] + (dist[j + 1] - dist[j]) * u


cam.data.clip_start, cam.data.clip_end = 0.05, max(dist) * 4
only = tl.get("only")  # debug: render just these frame numbers (1-based)
for i, T in enumerate(times):
    if only and (i + 1) not in only:
        continue
    c, d = camera_at(i)
    cam.location = c + D * d
    cam.rotation_euler = FWD.to_track_quat("-Z", "Y").to_euler()
    apply(pose_at(T))
    scene.render.filepath = os.path.join(OUT, f"f_{i + 1:04d}.png")
    bpy.ops.render.render(write_still=True)
print("SHOWCASE_OK", N)
