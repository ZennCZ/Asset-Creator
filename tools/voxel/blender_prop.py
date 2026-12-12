"""Runs INSIDE Blender (headless):  Blender -b --factory-startup -P tools/voxel/blender_prop.py -- <out_dir> [--no-renders]

kind "prop" (rig.json "objects", written by voxlib.py): one mesh object per atlas page, joined from its parts:
<Id> (+ <Id>_P2 .. for big props), <Id>_Glass, <Id>_Neon. Every object has ONE material (its page) and the same
origin, the bottom centre of the whole prop, at the world origin (transforms applied: location 0, rotation 0,
scale 1). Saves <out_dir>/model.blend and exports <out_dir>/model.fbx (the FBX settings of tools/prop export, forward
+Z), then renders front / side / back / threequarter into <out_dir>/renders/ (the gate renders the review views).
Axis mapping: Roblox (x, y, z) -> Blender (-x, z, y); the prop faces Roblox -Z = Blender -Y.
"""
import json
import os
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0])
NO_RENDERS = "--no-renders" in argv

mesh_data = json.load(open(os.path.join(OUT, "mesh.json"), encoding="utf-8"))
rig = json.load(open(os.path.join(OUT, "rig.json"), encoding="utf-8"))
if rig.get("kind") != "prop":
    raise SystemExit("blender_prop.py: rig.json is not kind prop")


def r2b(v):
    return Vector((-v[0], v[2], v[1]))


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0

root = rig["root"]
c, s = root["center"], root["size"]
BASE = r2b([c[0], c[1] - s[1] / 2, c[2]])  # bottom centre of the whole prop, in Blender coordinates
parts = {p["name"]: p for p in mesh_data["parts"]}


def page_material(obj_name, page):
    img = bpy.data.images.load(os.path.join(OUT, page["file"]))
    img.pack()
    mat = bpy.data.materials.new(f"{obj_name}_Atlas")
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
    nt.nodes.active = tex
    return mat


objects = []
for spec_obj in rig["objects"]:
    page = rig["atlases"][spec_obj["page"] - 1]
    verts, faces, uvs = [], [], []
    for pname in spec_obj["parts"]:
        p = parts[pname]
        off = len(verts)
        verts += [tuple(r2b(v) - BASE) for v in p["verts"]]
        faces += [[i + off for i in f] for f in p["faces"]]
        uvs += p["uvs"]
    me = bpy.data.meshes.new(spec_obj["name"])
    me.from_pydata(verts, [], faces)
    me.update()
    uv = me.uv_layers.new(name="UVMap")
    for poly, fuv in zip(me.polygons, uvs):
        for k, loop_index in enumerate(poly.loop_indices):
            uv.data[loop_index].uv = fuv[k]
    for poly in me.polygons:
        poly.use_smooth = False
    me.materials.append(page_material(spec_obj["name"], page))
    ob = bpy.data.objects.new(spec_obj["name"], me)
    scene.collection.objects.link(ob)
    objects.append(ob)
bpy.context.view_layer.update()

# ---------------------------------------------------------------- model.fbx (all objects) + model.blend
bpy.ops.object.select_all(action="DESELECT")
for ob in objects:
    ob.select_set(True)
bpy.context.view_layer.objects.active = objects[0]
fbx_path = os.path.join(OUT, "model.fbx")
bpy.ops.export_scene.fbx(filepath=fbx_path, use_selection=True, object_types={"MESH"},
                         apply_scale_options="FBX_SCALE_UNITS", axis_forward="Z", axis_up="Y",
                         mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False,
                         path_mode="COPY", embed_textures=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "model.blend"))

if NO_RENDERS:
    print("BUILD_OK", fbx_path)
    sys.exit(0)

# ---------------------------------------------------------------- quick build renders (the gate renders review views)
os.makedirs(os.path.join(OUT, "renders"), exist_ok=True)
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.color_type = "TEXTURE"
scene.display.shading.show_object_outline = False
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 640
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"
centre = Vector((0, 0, s[1] / 2))
size = max(s)
target = bpy.data.objects.new("Target", None)
target.location = centre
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
VIEWS = {"front": Vector((0, -1, 0)), "side": Vector((-1, 0, 0)), "back": Vector((0, 1, 0)),
         "threequarter": Vector((-0.75, -0.9, 0.55)).normalized()}
for name, d in VIEWS.items():
    scene.display.shading.light = "STUDIO" if name == "threequarter" else "FLAT"
    cam.location = centre + d * (size * 4 + 5)
    scene.render.filepath = os.path.join(OUT, "renders", f"{name}.png")
    bpy.ops.render.render(write_still=True)
print("BUILD_OK", fbx_path)
