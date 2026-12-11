"""Runs INSIDE headless Blender: imports exported GLB / FBX files back and checks them.

    Blender -b --factory-startup -P blender_verify.py -- <report.json> <file.glb|file.fbx> [...]
            [--render <out_dir> --clips Idle,Walk,Celebrate --frames 6]

Per file: armature + bone count, the six actions (names, frame ranges), one skinned mesh with every vertex on
exactly one bone (weight 1.0), a material whose image is loaded, and the orientation: the Head (or the part
farthest forward) must sit at Blender -Y of the Body, i.e. the animal faces Roblox -Z / glTF +Z.
With --render: Workbench frame strips of the given clips from the IMPORTED file (what a buyer gets), 3/4 view,
written as <out_dir>/<stem>_<fmt>_<clip>_<n>.png (one PNG per sampled frame).
"""
import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402

WORK = CFG.WORK

argv = sys.argv[sys.argv.index("--") + 1:]
REPORT = argv[0]
files, render_dir, clips, nframes, view = [], None, ["Idle", "Walk", "Celebrate"], 6, "tq"
i = 1
while i < len(argv):
    a = argv[i]
    if a == "--render":
        render_dir = argv[i + 1]
        i += 2
    elif a == "--clips":
        clips = argv[i + 1].split(",")
        i += 2
    elif a == "--view":
        view = argv[i + 1]
        i += 2
    elif a == "--frames":
        nframes = int(argv[i + 1])
        i += 2
    else:
        files.append(a)
        i += 1

EXPECTED = ["Idle", "Walk", "Run", "Eat", "Celebrate", "Spawn"]
ANIMALS = str(WORK / "assets" / "animals")


def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30


def clip_name(action_name):
    # FBX takes come back as "Armature|Idle"
    return action_name.split("|")[-1]


def check_obj(path):
    """Static OBJ: one mesh, textured materials, bounds = rig.json root box mapped to Blender axes."""
    bpy.ops.wm.obj_import(filepath=path, forward_axis="NEGATIVE_Z", up_axis="Y")
    rep = {"file": path, "format": "obj", "problems": []}
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if len(meshes) != 1:
        rep["problems"].append(f"meshes {len(meshes)}")
    me = meshes[0]
    rep["verts"] = len(me.data.vertices)
    rep["tris"] = sum(len(p.vertices) - 2 for p in me.data.polygons)
    imgs = [n.image for s_ in me.material_slots if s_.material and s_.material.node_tree
            for n in s_.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
    rep["materials"] = [s_.material.name for s_ in me.material_slots if s_.material]
    if not imgs or any(i.size[0] == 0 for i in imgs):
        rep["problems"].append("texture missing")
    stem = os.path.splitext(os.path.basename(path))[0]
    species = stem.split("_")[0] if stem.startswith("GuardDog") else stem
    rig = json.load(open(os.path.join(ANIMALS, species, "rig.json"), encoding="utf-8"))
    pts = [me.matrix_world @ v.co for v in me.data.vertices]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c, sz = rig["root"]["center"], rig["root"]["size"]
    want_c = Vector((-c[0], c[2], c[1]))
    want_s = Vector((sz[0], sz[2], sz[1]))
    err = max(((lo + hi) / 2 - want_c).length, (hi - lo - want_s).length)
    rep["boundsError"] = round(err, 5)
    if species != "GuardDog" and err > 1e-3:  # dog looks drop gear parts, so their box differs
        rep["problems"].append(f"bounds off the rig box by {err:.4f}")
    rep["ok"] = not rep["problems"]
    return rep


def check(path):
    clean()
    fmt = os.path.splitext(path)[1].lower()[1:]
    if fmt == "obj":
        return check_obj(path)
    if fmt == "glb":
        bpy.ops.import_scene.gltf(filepath=path)
    else:
        bpy.ops.import_scene.fbx(filepath=path, use_anim=True, automatic_bone_orientation=False)
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    # skinned meshes only (the glTF importer adds an "Icosphere" bone-shape helper)
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)]
    rep = {"file": path, "format": fmt, "ok": True, "problems": []}
    if len(arms) != 1 or len(meshes) != 1:
        rep["problems"].append(f"armatures {len(arms)} meshes {len(meshes)}")
    arm, me = arms[0], meshes[0]
    rep["bones"] = len(arm.data.bones)
    names = sorted({clip_name(a.name) for a in bpy.data.actions})
    rep["actions"] = names
    for e in EXPECTED:
        if e not in names:
            rep["problems"].append(f"missing action {e}")
    rep["actionFrames"] = {clip_name(a.name): [round(a.frame_range[0], 2), round(a.frame_range[1], 2)] for a in bpy.data.actions}
    # skinning: every vertex exactly one group with weight 1
    bad = 0
    for v in me.data.vertices:
        ws = [g.weight for g in v.groups if g.weight > 1e-4]
        if len(ws) != 1 or abs(ws[0] - 1.0) > 1e-3:
            bad += 1
    rep["verts"] = len(me.data.vertices)
    rep["tris"] = sum(len(p.vertices) - 2 for p in me.data.polygons)
    rep["badWeights"] = bad
    if bad:
        rep["problems"].append(f"{bad} vertices not rigidly weighted")
    mod = [m for m in me.modifiers if m.type == "ARMATURE"]
    if not mod or mod[0].object != arm:
        rep["problems"].append("mesh not skinned to the armature")
    imgs = []
    for slot in me.material_slots:
        m = slot.material
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    imgs.append((m.name, n.image.name, tuple(n.image.size), n.interpolation))
    rep["materials"] = [s.material.name for s in me.material_slots if s.material]
    rep["images"] = imgs
    if not imgs or any(sz[0] == 0 for _, _, sz, _ in imgs):
        rep["problems"].append("texture missing")
    # orientation in the rest pose (armature space -> world)
    bpy.context.view_layer.update()
    bones = {b.name: (arm.matrix_world @ b.head_local) for b in arm.data.bones}
    body = bones.get("Body") or bones.get("BodyFront")
    if body is not None:
        front = bones.get("Head") or min(bones.values(), key=lambda p: p.y)
        rep["headMinusBody"] = [round(c, 3) for c in (front - body)]
    # mesh bounds: up = +Z, ground at 0
    zs = [(me.matrix_world @ v.co).z for v in me.data.vertices]
    rep["zRange"] = [round(min(zs), 3), round(max(zs), 3)]
    # exact check against the source rig: every bone head = rig.json pivot mapped Roblox (x, y, z) ->
    # Blender (-x, z, y); proves axes, facing (Roblox -Z = Blender -Y) and scale (1 unit = 1 stud)
    stem = os.path.splitext(os.path.basename(path))[0]
    species = stem.split("_")[0] if stem.startswith("GuardDog") else stem
    rig_path = os.path.join(ANIMALS, species, "rig.json")
    if os.path.exists(rig_path):
        rig = json.load(open(rig_path, encoding="utf-8"))
        worst = 0.0
        missing = [n for n in rig["parts"] if n not in bones]
        if missing:
            rep["problems"].append(f"bones missing: {missing}")
        for name, part in rig["parts"].items():
            if name in bones:
                pv = part["pivot"]
                worst = max(worst, (bones[name] - Vector((-pv[0], pv[2], pv[1]))).length)
        rep["pivotError"] = round(worst, 5)
        if worst > 1e-3:
            rep["problems"].append(f"bone heads off the rig pivots by {worst:.4f} (axes / facing / scale)")
    else:
        rep["problems"].append("no rig.json to compare")
    if abs(min(zs)) > 0.05:
        rep["problems"].append(f"feet not on the ground (min z {min(zs):.3f})")
    rep["ok"] = not rep["problems"]
    if render_dir:
        render(arm, me, path, fmt)
    return rep


def render(arm, me, path, fmt):
    os.makedirs(render_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(path))[0]
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.render.film_transparent = True
    scene.render.resolution_x = 320
    scene.render.resolution_y = 320
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0.6
    zs = [(me.matrix_world @ v.co) for v in me.data.vertices]
    lo = Vector((min(p.x for p in zs), min(p.y for p in zs), min(p.z for p in zs)))
    hi = Vector((max(p.x for p in zs), max(p.y for p in zs), max(p.z for p in zs)))
    center = (lo + hi) / 2
    size = max(hi - lo)
    target = bpy.data.objects.new("Target", None)
    target.location = center
    scene.collection.objects.link(target)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = size * 1.45
    scene.collection.objects.link(cam)
    scene.camera = cam
    con = cam.constraints.new("TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    # tq: 3/4 from the animal's front right; side: its right side (Roblox +X = Blender -X)
    d = Vector((-0.75, -0.9, 0.5)) if view == "tq" else Vector((-1, 0, 0.12))
    cam.location = center + d.normalized() * (size * 4 + 5)
    adt = arm.animation_data or arm.animation_data_create()
    by_clip = {clip_name(a.name): a for a in bpy.data.actions}
    for c in clips:
        act = by_clip.get(c)
        if act is None:
            continue
        adt.action = act
        if hasattr(adt, "action_slot") and act.slots:
            adt.action_slot = act.slots[0]
        f0, f1 = act.frame_range
        for k in range(nframes):
            fr = f0 + (f1 - f0) * k / max(1, nframes - 1)
            scene.frame_set(int(math.floor(fr)), subframe=fr - math.floor(fr))
            scene.render.filepath = os.path.join(render_dir, f"{stem}_{fmt}_{c}_{k}.png")
            bpy.ops.render.render(write_still=True)


reports = []
for p in files:
    try:
        reports.append(check(p))
    except Exception as e:  # keep going, report it
        reports.append({"file": p, "ok": False, "problems": [f"exception: {e!r}"]})
with open(REPORT, "w", encoding="utf-8") as f:
    json.dump(reports, f, indent=1)
print("VERIFY_DONE", sum(r["ok"] for r in reports), "/", len(reports))
