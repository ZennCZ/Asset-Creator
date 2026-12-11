"""Runs INSIDE Blender (headless):  Blender -b --factory-startup -P tools/voxel/blender_build.py -- <out_dir> [--no-renders]

Reads <out_dir>/mesh.json, atlas.png, rig.json (written by voxlib.py) and:
  1. builds one mesh object per part (origin at the joint pivot), material = atlas (closest filtering)
  2. exports <out_dir>/<Id>.fbx (+Y up, one object per part, no hierarchy; imports facing Roblox -Z)
  3. renders review views into <out_dir>/renders/: front, side, back, threequarter (rest) + stress (posed)
  4. saves <out_dir>/<Id>.blend

Axis mapping: Roblox (x, y, z) -> Blender (-x, z, y). The animal faces Roblox -Z = Blender -Y (Blender's front).
Measured 2026-11-07: Roblox ignores the FBX axis metadata; with this mapping the imported MeshParts land exactly
on rig.json (checked by InstallAnimal's maxImportOffset).
"""
import json
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0])
NO_RENDERS = "--no-renders" in argv

mesh_data = json.load(open(os.path.join(OUT, "mesh.json"), encoding="utf-8"))
rig = json.load(open(os.path.join(OUT, "rig.json"), encoding="utf-8"))
ANIMAL = rig["id"]


def r2b(v):
    return Vector((-v[0], v[2], v[1]))


# ---------------------------------------------------------------- clean scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0

# ---------------------------------------------------------------- materials (one per atlas page)
# rig.json "atlases" (spec "maxAtlas", biome packs 2026-11-23): page k -> material <Id>_Atlas (k = 1) / <Id>_Atlas<k>.
# Without pages: one material <Id>_Atlas with atlas.png, as before.
pages = rig.get("atlases") or [{"file": "atlas.png"}]
mats = []
for k, page in enumerate(pages, start=1):
    img = bpy.data.images.load(os.path.join(OUT, page["file"]))
    img.pack()
    mat = bpy.data.materials.new(f"{ANIMAL}_Atlas" if k == 1 else f"{ANIMAL}_Atlas{k}")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Closest"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.1
    mats.append(mat)

# ---------------------------------------------------------------- objects
objs = {}
for part in mesh_data["parts"]:
    name = part["name"]
    pivot = r2b(rig["parts"][name]["pivot"])
    me = bpy.data.meshes.new(name)
    verts = [tuple(r2b(v) - pivot) for v in part["verts"]]
    me.from_pydata(verts, [], part["faces"])
    me.update()
    uv = me.uv_layers.new(name="UVMap")
    li = 0
    for poly, fuv in zip(me.polygons, part["uvs"]):
        for k, loop_index in enumerate(poly.loop_indices):
            uv.data[loop_index].uv = fuv[k]
            li += 1
    for poly in me.polygons:
        poly.use_smooth = False
    me.materials.append(mats[part.get("atlas", 1) - 1])
    ob = bpy.data.objects.new(name, me)
    ob.location = pivot
    scene.collection.objects.link(ob)
    objs[name] = ob

bpy.context.view_layer.update()

# ---------------------------------------------------------------- FBX export (rest pose, flat hierarchy)
for ob in bpy.data.objects:
    ob.select_set(ob.type == "MESH")
fbx_path = os.path.join(OUT, f"{ANIMAL}.fbx")
bpy.ops.export_scene.fbx(
    filepath=fbx_path,
    use_selection=True,
    object_types={"MESH"},
    axis_forward="-Z",
    axis_up="Y",
    apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_UNITS",
    global_scale=1.0,
    mesh_smooth_type="FACE",
    use_mesh_modifiers=True,
    add_leaf_bones=False,
    bake_anim=False,
    path_mode="COPY",
    embed_textures=True,
)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{ANIMAL}.blend"))

if NO_RENDERS:
    print("BUILD_OK", fbx_path)
    sys.exit(0)

# ---------------------------------------------------------------- render setup
os.makedirs(os.path.join(OUT, "renders"), exist_ok=True)
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "FLAT"
scene.display.shading.color_type = "TEXTURE"
scene.display.shading.show_object_outline = False
scene.render.film_transparent = True
scene.render.resolution_x = 640
scene.render.resolution_y = 640
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"

root = rig["root"]
center = r2b(root["center"])
size = max(root["size"]) * 1.0
target = bpy.data.objects.new("Target", None)
target.location = center
scene.collection.objects.link(target)

cam_data = bpy.data.cameras.new("Cam")
cam_data.type = "ORTHO"
cam_data.ortho_scale = size * 1.3
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
con = cam.constraints.new("TRACK_TO")
con.target = target
con.track_axis = "TRACK_NEGATIVE_Z"
con.up_axis = "UP_Y"

VIEWS = {
    "front": Vector((0, -1, 0)),       # animal faces Blender -Y
    "side": Vector((-1, 0, 0)),        # animal's right side (Roblox +X = Blender -X)
    "back": Vector((0, 1, 0)),
    "threequarter": Vector((-0.75, -0.9, 0.55)).normalized(),
}


def render(name, direction, light="FLAT"):
    scene.display.shading.light = light
    if light == "STUDIO":
        scene.display.shading.studio_light = "Default"
    cam.location = center + direction * (size * 4 + 5)
    scene.render.filepath = os.path.join(OUT, "renders", f"{name}.png")
    bpy.ops.render.render(write_still=True)


for name, d in VIEWS.items():
    render(name, d, "STUDIO" if name == "threequarter" else "FLAT")

# ---------------------------------------------------------------- stress pose (joint gaps)
for name, ob in objs.items():
    parent = rig["parts"][name]["parent"]
    if parent in objs:
        mw = ob.matrix_world.copy()
        ob.parent = objs[parent]
        ob.matrix_world = mw
bpy.context.view_layer.update()

stress = {}
for name in objs:
    low = name.lower()
    if low.startswith("leg") or "flipper" in low or "wing" in low or low.startswith("foot"):
        sign = 1 if ("f" in low[3:4] or name.endswith("L")) else -1
        stress[name] = Euler((math.radians(35 * sign), 0, 0))
    elif low.startswith("arm"):  # biped arms (2026-11-08): swing like front legs
        stress[name] = Euler((math.radians(35 if name.endswith("L") else -35), 0, 0))
    elif low.startswith("hand"):  # biped hands follow the arm, plus a smaller wrist bend
        stress[name] = Euler((math.radians(-20 if name.endswith("L") else 20), 0, 0))
    elif low.startswith("head"):
        stress[name] = Euler((math.radians(-20), 0, math.radians(30)))
    elif low.startswith("tail"):
        stress[name] = Euler((math.radians(25), 0, math.radians(25)))
    elif low.startswith("ear"):
        stress[name] = Euler((math.radians(-25), 0, 0))
for name, e in stress.items():
    objs[name].rotation_euler = e
bpy.context.view_layer.update()
render("stress", Vector((-0.85, -0.6, 0.45)).normalized(), "STUDIO")
render("stress_side", Vector((-1, 0, 0.15)).normalized(), "STUDIO")
print("BUILD_OK", fbx_path)
