"""Runs INSIDE headless Blender 5.2: one animal of a BIOME PACK exported for other engines (the zip).

    Blender -b --factory-startup -P blender_biome_pack.py -- <Id> <stats.json> --biome <Biome> --nominal <walk>,<run>
            [--formats fbx,glb,obj,blend]

Blender pack builder for biome packs (2026-11-23):
  - metadata from work/biomes/<Biome>/animals.json (rig type, neon bones);
  - all six actions (Idle, Walk, Run, Eat, Celebrate, Spawn) come from work/assets/animals/<Id>/anims/<Id>_<Clip>.rbxmx;
  - one material per atlas page (rig.json "atlases"), textures work/exports/<Biome>/textures/<Id>/<Id>_Base(_p<k>).png;
  - output work/exports/<Biome>/models/{fbx,glb,blend}/<Id>.* and models/obj/<Id>/ (no world / biome sub-folders).
Armature, rigid skinning, NLA tracks (one muted track per clip), FBX takes, axes and the privacy rules are those of
the free pack's exporter: Roblox (x, y, z) -> Blender (-x, z, y), 1 unit = 1 stud at model scale.
"""
import json
import math
import os
import shutil
import sys
from pathlib import Path

import bpy
from bpy_extras import anim_utils
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "anim"))
sys.dont_write_bytecode = True  # no __pycache__ next to the build scripts
import anim_port as AP  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402

WORK = CFG.WORK

argv = sys.argv[sys.argv.index("--") + 1:]
IDENT = argv[0]
STATS_OUT = os.path.abspath(argv[1])
BIOME = argv[argv.index("--biome") + 1]
NOMINAL = [float(v) for v in argv[argv.index("--nominal") + 1].split(",")]  # anims.py NOMINAL Walk, Run (studs/s)
FORMATS = {"fbx", "glb", "obj", "blend"}
if "--formats" in argv:
    FORMATS = set(argv[argv.index("--formats") + 1].split(","))

BIOMES = str(WORK / "exports")
DATA = str(WORK / "biomes")
PACK = os.path.join(BIOMES, BIOME)  # work/exports/<Biome>/ with models/ and textures/
MODELS = os.path.join(PACK, "models")
TEXTURES = os.path.join(PACK, "textures")
SRC = os.path.join(AP.ANIMALS, IDENT)
FPS = AP.FPS

rig = json.load(open(os.path.join(SRC, "rig.json"), encoding="utf-8"))
mesh_data = json.load(open(os.path.join(SRC, "mesh.json"), encoding="utf-8"))
animals = json.load(open(os.path.join(DATA, BIOME, "animals.json"), encoding="utf-8"))["animals"]
meta = next(a for a in animals if a["id"] == IDENT)
vis = {"neon": meta.get("neon", [])}
KIND = meta["rig"]
JOINTS = AP.joints_of(rig)
PAGES = len(rig.get("atlases") or [None])
FOLDER = ""  # one biome per pack: models/fbx/<Id>.fbx, models/glb/<Id>.glb


def tex_name(base, page):
    """Texture file stem of an atlas page: <Id>_Base, <Id>_Base_p2, ..."""
    return base if page == 1 else f"{base}_p{page}"


def r2b(v):
    return Vector((-v[0], v[2], v[1]))


def q_r2b(q):
    w, x, y, z = q
    return Quaternion((w, -x, z, y))


# ------------------------------------------------------------------------------------------------ scene
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0  # never write .blend1
scene = bpy.context.scene
scene.render.fps = FPS
scene.render.fps_base = 1.0
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0

# ------------------------------------------------------------------------------------------------ armature
arm = bpy.data.armatures.new(f"{IDENT}_Skeleton")
arm.display_type = "OCTAHEDRAL"
arm_ob = bpy.data.objects.new("Armature", arm)
arm_ob.show_in_front = True
scene.collection.objects.link(arm_ob)
bpy.context.view_layer.objects.active = arm_ob
arm_ob.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
grid = rig.get("grid", 0.1)
height = rig["root"]["size"][1]
eb_root = arm.edit_bones.new("Root")
eb_root.head = (0, 0, 0)
eb_root.tail = (0, 0, max(0.2, height * 0.15))
eb_root.use_deform = True
ebs = {"Root": eb_root}
for name in JOINTS:
    p = rig["parts"][name]
    head = r2b(p["pivot"])
    d = r2b(p["center"]) - head
    length = max(d.length, 0.25 * max(p["size"]), 2 * grid)
    direction = d.normalized() if d.length > 2 * grid else Vector((0, 0, 1))
    eb = arm.edit_bones.new(name)
    eb.head = head
    eb.tail = head + direction * length
    eb.roll = 0.0
    eb.use_deform = True
    ebs[name] = eb
for name in JOINTS:
    ebs[name].parent = ebs[rig["parts"][name]["parent"]]
    ebs[name].use_connect = False
bpy.ops.object.mode_set(mode="OBJECT")
REST_Q = {b.name: b.matrix_local.to_quaternion() for b in arm.bones}  # bone rest rotation in armature space
for pb in arm_ob.pose.bones:
    pb.rotation_mode = "QUATERNION"


# ------------------------------------------------------------------------------------------------ actions
def to_basis(name, cf):
    """Roblox Transform (q, p) of joint `name` -> pose bone (quaternion, location) in bone space."""
    q, p = cf
    B = REST_Q[name]
    Bi = B.inverted()
    qb = Bi @ q_r2b(q) @ B
    loc = Bi @ r2b(p)
    return qb, loc


def make_action(clip_name, frames, loop, markers=()):
    act = bpy.data.actions.new(clip_name)
    act.use_fake_user = True
    slot = act.slots.new(id_type="OBJECT", name="Armature")
    bag = anim_utils.action_ensure_channelbag_for_slot(act, slot)
    n = len(frames)
    for name in ["Root"] + JOINTS:
        quats, locs = [], []
        prev = None
        for fr in frames:
            if name == "Root":
                qb, loc = Quaternion(), Vector()
            else:
                qb, loc = to_basis(name, fr.get(name, AP.IDENT))
            if prev is not None and prev.dot(qb) < 0:
                qb = -qb  # keep the quaternion track continuous
            prev = qb
            quats.append(qb)
            locs.append(loc)
        grp = bag.groups.new(name)
        for path, count, vals in ((f'pose.bones["{name}"].rotation_quaternion', 4, quats),
                                  (f'pose.bones["{name}"].location', 3, locs)):
            for i in range(count):
                fc = bag.fcurves.new(path, index=i)
                fc.group = grp
                fc.keyframe_points.add(n)
                co = []
                for f, v in enumerate(vals):
                    co += [float(f), float(v[i])]
                fc.keyframe_points.foreach_set("co", co)
                fc.keyframe_points.foreach_set("interpolation", [1] * n)  # LINEAR
                fc.update()
    act.use_frame_range = True
    act.frame_start = 0
    act.frame_end = n - 1
    act.use_cyclic = loop
    for mk in markers:
        pm = act.pose_markers.new(mk["name"] + (f":{mk['value']}" if mk["value"] else ""))
        pm.frame = int(round(mk["time"] * FPS))
    return act, slot


hover_amp = 0.0  # biome pack animals stand on the ground
clip_info = {}
actions = {}
# all six clips are KeyframeSequence files written by tools/anim/kfs.py (nothing procedural)
for clip_name in AP.CLIP_ORDER:
    path = os.path.join(SRC, "anims", f"{IDENT}_{clip_name}.rbxmx")
    clip = AP.load_clip(path)
    missing = [j for j in clip["tracks"] if j not in JOINTS]
    frames = AP.bake_clip(clip, JOINTS)
    actions[clip_name] = make_action(clip_name, frames, clip["loop"], clip["markers"])
    clip_info[clip_name] = {"length": round(clip["length"], 4), "frames": len(frames), "loop": clip["loop"],
                            "markers": clip["markers"], "unknownJoints": missing}

adt = arm_ob.animation_data_create()
# one NLA track per clip (muted): keeps every action alive in the .blend and lets the FBX exporter write one take
# per strip named after the clip ("Idle", not "Armature|Idle")
for clip_name in AP.CLIP_ORDER:
    act, slot = actions[clip_name]
    track = adt.nla_tracks.new()
    track.name = clip_name
    strip = track.strips.new(clip_name, 0, act)
    strip.action_slot = slot
    track.mute = True


def set_active_idle():
    adt.action = actions["Idle"][0]
    adt.action_slot = actions["Idle"][1]
    for tr in adt.nla_tracks:
        tr.mute = True


set_active_idle()
scene.frame_start = 0
scene.frame_end = clip_info["Idle"]["frames"] - 1

# ------------------------------------------------------------------------------------------------ variants
VARIANTS = [{"stem": IDENT, "texture": f"{IDENT}_Base", "parts": [p["name"] for p in mesh_data["parts"]],
             "neon": set(vis["neon"]), "look": None}]


def part_alpha(name):
    if name in vis.get("clear", {}):
        return 1.0 - vis["clear"][name]
    if vis.get("ghost") and name not in vis.get("solid", []):
        return 1.0 - vis["ghost"]
    return 1.0


mat_cache = {}


def material(stem, image, neon, alpha, page):
    key = (stem, page, neon, round(alpha, 2))
    if key in mat_cache:
        return mat_cache[key]
    suffix = ("Glow" if neon else "") + (f"Glass{int(round(alpha * 100)):02d}" if alpha < 0.999 else "")
    mat = bpy.data.materials.new(f"{stem}_{suffix or 'Atlas'}" + ("" if page == 1 else f"_p{page}"))
    if mat.node_tree is None:
        mat.use_nodes = True
    mat.use_backface_culling = True  # closed voxel meshes, single-sided like Roblox MeshParts
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.interpolation = "Closest"
    tex.location = (-400, 200)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.1
    if neon:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.0
    if alpha < 0.999:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.surface_render_method = "BLENDED"
    mat_cache[key] = mat
    return mat


def build_mesh(var):
    stem = var["stem"]
    images = []
    for page in range(1, PAGES + 1):
        name = tex_name(var["texture"], page)
        img = bpy.data.images.load(os.path.join(TEXTURES, IDENT, name + ".png"))
        img.name = name
        images.append(img)
    verts, faces, uvs, mat_idx, groups = [], [], [], [], {}
    mats = []
    by_name = {p["name"]: p for p in mesh_data["parts"]}
    for pname in var["parts"]:
        part = by_name[pname]
        if pname not in JOINTS:
            raise RuntimeError(f"part {pname} has no joint")
        neon = pname in var["neon"]
        alpha = part_alpha(pname)
        page = part.get("atlas", 1)
        mat = material(stem, images[page - 1], neon, alpha, page)
        if mat not in mats:
            mats.append(mat)
        mi = mats.index(mat)
        base = len(verts)
        verts += [tuple(r2b(v)) for v in part["verts"]]
        groups[pname] = list(range(base, len(verts)))
        for f, fuv in zip(part["faces"], part["uvs"]):
            faces.append([base + i for i in f])
            uvs += [c for uv in fuv for c in uv]
            mat_idx.append(mi)
    me = bpy.data.meshes.new(stem)
    me.from_pydata(verts, [], faces)
    me.update()
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", uvs)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", mat_idx)
    me.polygons.foreach_set("use_smooth", [False] * len(faces))
    me.validate(verbose=False)
    ob = bpy.data.objects.new(stem, me)
    scene.collection.objects.link(ob)
    ob.parent = arm_ob
    for pname, idx in groups.items():
        vg = ob.vertex_groups.new(name=pname)
        vg.add(idx, 1.0, "REPLACE")
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_ob
    return ob, images, mats


def ensure_dir(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def select_only(objs):
    for o in bpy.data.objects:
        o.select_set(o in objs)
    bpy.context.view_layer.objects.active = objs[0]


stats = {"id": IDENT, "rig": KIND, "folder": FOLDER.replace(os.sep, "/"), "clips": clip_info,
         "bones": len(JOINTS) + 1, "joints": len(JOINTS), "hoverDrift": round(hover_amp, 4),
         "height": height, "size": rig["root"]["size"], "variants": []}
h = height
stats["nominal"] = {"Walk": {"speed": NOMINAL[0]}, "Run": {"speed": NOMINAL[1]}}  # ground speed of the clips at 1x
stats["pages"] = PAGES

for var in VARIANTS:
    stem = var["stem"]
    ob, images, mats = build_mesh(var)
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    out = {"stem": stem, "look": var["look"], "parts": len(var["parts"]), "tris": tris,
           "verts": len(ob.data.vertices), "materials": [m.name for m in mats],
           "textures": [img.name + ".png" for img in images],
           "files": {}}
    rel = FOLDER
    arm.pose_position = "POSE"
    if "glb" in FORMATS:
        path = ensure_dir(os.path.join(MODELS, "glb", rel, f"{stem}.glb"))
        select_only([arm_ob, ob])
        bpy.ops.export_scene.gltf(
            filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
            export_texcoords=True, export_normals=True, export_tangents=False, export_materials="EXPORT",
            export_image_format="AUTO", export_cameras=False, export_lights=False, export_extras=False,
            export_skins=True, export_influence_nb=4, export_def_bones=False, export_leaf_bone=False,
            export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True,
            export_frame_step=1, export_anim_slide_to_zero=False, export_optimize_animation_size=True,
            export_reset_pose_bones=True, export_rest_position_armature=True, export_morph=False)
        out["files"]["glb"] = os.path.relpath(path, PACK)
    if "fbx" in FORMATS:
        path = ensure_dir(os.path.join(MODELS, "fbx", rel, f"{stem}.fbx"))
        # the FBX exporter writes the texture's absolute path ("FileName") next to the relative one; keep only the
        # relative one so no local folder ends up in a shipped file (the texture itself is embedded)
        import io_scene_fbx.export_fbx_bin as fbx_bin
        if not getattr(fbx_bin, "_ca_patched", False):
            _orig = fbx_bin._gen_vid_path
            fbx_bin._gen_vid_path = lambda img, sd: (_orig(img, sd)[1],) * 2
            fbx_bin._ca_patched = True
        select_only([arm_ob, ob])
        adt.action = None
        for tr in adt.nla_tracks:
            tr.mute = False
        bpy.ops.export_scene.fbx(
            filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"}, global_scale=1.0,
            apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", bake_space_transform=False,
            axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE", use_mesh_modifiers=False,
            add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", use_armature_deform_only=False,
            armature_nodetype="NULL", bake_anim=True, bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
            bake_anim_step=1.0, bake_anim_simplify_factor=0.0, path_mode="COPY", embed_textures=True,
            use_custom_props=False)
        set_active_idle()
        out["files"]["fbx"] = os.path.relpath(path, PACK)
    if "obj" in FORMATS:
        odir = os.path.join(MODELS, "obj", stem)
        path = ensure_dir(os.path.join(odir, f"{stem}.obj"))
        arm.pose_position = "REST"
        bpy.context.view_layer.update()
        select_only([ob])
        bpy.ops.wm.obj_export(
            filepath=path, export_selected_objects=True, forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=1.0,
            apply_modifiers=True, export_eval_mode="DAG_EVAL_VIEWPORT", export_uv=True, export_normals=True,
            export_colors=False, export_materials=True, export_pbr_extensions=True, path_mode="STRIP",
            export_triangulated_mesh=False, export_object_groups=False, export_material_groups=False,
            export_vertex_groups=False, export_smooth_groups=False, export_animation=False)
        for img in images:
            shutil.copyfile(bpy.path.abspath(img.filepath), os.path.join(odir, img.name + ".png"))
        out["files"]["obj"] = os.path.relpath(path, PACK)
        arm.pose_position = "POSE"
    if "blend" in FORMATS:
        path = ensure_dir(os.path.join(MODELS, "blend", f"{stem}.blend"))
        # packed from memory under a pack-relative path (models/blend -> textures), written without UI data
        # (bpy.data.libraries.write), so the file carries no local folders
        for img in images:
            src_png = bpy.path.abspath(img.filepath)
            img.filepath_raw = f"//../../textures/{IDENT}/{img.name}.png"
            with open(src_png, "rb") as f:
                png = f.read()
            img.pack(data=png, data_len=len(png))
        arm.pose_position = "POSE"
        blocks = {scene, arm_ob, ob} | {a for a, _ in actions.values()}
        bpy.data.libraries.write(path, blocks, path_remap="NONE", fake_user=False, compress=True)
        out["files"]["blend"] = os.path.relpath(path, PACK)
    stats["variants"].append(out)
    # remove this mesh, its materials and its textures completely
    me = ob.data
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    for m in mats:
        bpy.data.materials.remove(m)
    for img in images:
        bpy.data.images.remove(img)
    mat_cache.clear()

with open(STATS_OUT, "w", encoding="utf-8") as f:
    json.dump(stats, f, indent=1)
print("PACK_OK", IDENT, [v["stem"] for v in VARIANTS])
