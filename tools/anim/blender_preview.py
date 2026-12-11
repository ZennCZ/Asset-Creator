"""Runs INSIDE Blender (headless): renders a KeyframeSequence clip on the voxel rig as a frame strip.

    Blender -b <animal_dir>/<Id>.blend -P tools/anim/blender_preview.py -- <animal_dir> <clip.json> <out_dir> [fps]

<clip.json> is written by tools/anim/preview.py (keyframes with joint CFrames + easing). Frames are sampled with
Roblox-style interpolation (rotation slerp + translation lerp, easing of the pose at the start key) and
rendered from a 3/4 and a side camera into <out_dir>/f_<view>_<n>.png.
Axis mapping matches tools/voxel/blender_build.py: Roblox (x, y, z) -> Blender (-x, z, y).
Face expressions (rig.json "expressions", 2026-12-02): the Face page's image is swapped at every frame to the
expression active at its time: the last KeyframeMarker "Face" at or before t (the keyframes' markers in clip.json),
else the default (so a loop starts with the default unless a Face marker sits at 0). Without "expressions" nothing
changes.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
ANIMAL_DIR, CLIP_JSON, OUT = (os.path.abspath(a) for a in argv[:3])
FPS = int(argv[3]) if len(argv) > 3 else 12
os.makedirs(OUT, exist_ok=True)

rig = json.load(open(os.path.join(ANIMAL_DIR, "rig.json"), encoding="utf-8"))
clip = json.load(open(CLIP_JSON, encoding="utf-8"))
M = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))  # Roblox -> Blender (proper rotation, det = +1)


def r2b(v):
    return Vector((-v[0], v[2], v[1]))


def cf_to_qt(cf):
    R = Matrix(((cf[3], cf[4], cf[5]), (cf[6], cf[7], cf[8]), (cf[9], cf[10], cf[11])))
    Rb = M @ R @ M.inverted()
    return Rb.to_quaternion(), r2b(cf[0:3])


# --- easing (Roblox PoseEasingStyle / Direction) ---------------------------------------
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
objs = {o.name: o for o in bpy.data.objects if o.type == "MESH"}
rest = {n: o.matrix_world.copy() for n, o in objs.items()}
for name, ob in objs.items():
    parent = rig["parts"][name]["parent"]
    if parent in objs:
        ob.parent = objs[parent]
        ob.matrix_parent_inverse = rest[parent].inverted()
        ob.matrix_basis = rest[name]
bpy.context.view_layer.update()

keys = sorted(clip["keyframes"], key=lambda k: k["time"])
length = keys[-1]["time"]

# --- face expressions: the Face page's image node and one image per expression ------------------------------------
EXPR = rig.get("expressions")
face_node, face_images, face_marks = None, {}, []
if EXPR:
    face_mat = objs[EXPR["part"]].active_material
    face_node = next(nd for nd in face_mat.node_tree.nodes if nd.type == "TEX_IMAGE")
    face_images[EXPR["default"]] = face_node.image
    for fname, ffile in EXPR["files"].items():
        img = bpy.data.images.load(os.path.join(ANIMAL_DIR, ffile))
        img.colorspace_settings.name = face_node.image.colorspace_settings.name
        face_images[fname] = img
    face_marks = sorted((k["time"], mk[1]) for k in keys for mk in k.get("markers", []) if mk[0] == "Face")
    unknown = sorted({v for _, v in face_marks if v not in face_images})
    if unknown:
        raise RuntimeError(f"Face markers name unknown expressions {unknown} (known: {sorted(face_images)})")


def face_at(t):
    """the expression active at time t: the last Face marker at or before t, else the default"""
    name = EXPR["default"]
    for tm, value in face_marks:
        if tm > t + 1e-4:
            break
        name = value
    return name



def sample(t):
    for a, b in zip(keys, keys[1:]):
        if a["time"] <= t <= b["time"]:
            span = max(1e-6, b["time"] - a["time"])
            u = (t - a["time"]) / span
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
    last = keys[-1]["poses"]
    return {j: cf_to_qt(last[j]["cf"]) for j in objs if j in last}


def apply(pose):
    for name, ob in objs.items():
        q, t = pose.get(name, (Quaternion(), Vector()))
        pivot = r2b(rig["parts"][name]["pivot"])
        ob.matrix_basis = Matrix.Translation(pivot + t) @ q.to_matrix().to_4x4()
    bpy.context.view_layer.update()


# --- render setup -------------------------------------------------------------------------
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "TEXTURE"
scene.render.film_transparent = True
scene.render.resolution_x = 360
scene.render.resolution_y = 360
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"

root = rig["root"]
center = r2b(root["center"])
size = max(root["size"])
target = bpy.data.objects.get("Target") or bpy.data.objects.new("Target", None)
if target.name not in scene.collection.objects:
    scene.collection.objects.link(target)
target.location = center + Vector((0, 0, size * 0.15))
cam = bpy.data.objects.get("Cam")
if cam is None:
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    scene.collection.objects.link(cam)
cam.data.type = "ORTHO"
cam.data.ortho_scale = size * 1.7
cam.constraints.clear()
con = cam.constraints.new("TRACK_TO")
con.target = target
con.track_axis = "TRACK_NEGATIVE_Z"
con.up_axis = "UP_Y"
scene.camera = cam
VIEWS = {"tq": Vector((-0.75, -0.9, 0.5)).normalized(), "side": Vector((-1, 0, 0.12)).normalized()}

n = max(2, int(round(length * FPS)) + 1)
shown = {}
for view, d in VIEWS.items():
    cam.location = target.location + d * (size * 4 + 5)
    for i in range(n):
        t = min(length, i / FPS)
        apply(sample(t))
        if face_node is not None:
            face = face_at(t)
            face_node.image = face_images[face]
            shown[face] = shown.get(face, 0) + 1
        scene.render.filepath = os.path.join(OUT, f"f_{view}_{i:03d}.png")
        bpy.ops.render.render(write_still=True)
if face_node is not None:
    print("PREVIEW_FACES", json.dumps(shown))
print("PREVIEW_OK", n)
