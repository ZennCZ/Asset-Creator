"""Inside Blender: blender -b --factory-startup --python tools/prop/blender_export.py -- <model.blend> <Name> <out> <report.json>

Writes <Name>.fbx / .glb / .obj (+ .mtl, textures copied next to it, relative paths) and re-imports the GLB into an
empty scene to count its triangles and list its objects. The report is {"tris", "objects", "glbTris", "glbObjects",
"textures"}.
The OBJ .mtl references only the maps Blender's OBJ exporter knows (the colour map); a PBR prop's other maps are
copied next to it for SurfaceAppearance. Axes: FBX (the settings of fwjelaa export_fbx, forward +Z) follows the vault convention
Roblox (x, y, z) = Blender (-x, z, y); GLB and OBJ use the glTF default (forward -Z), a 180° turn about Y.
The prop's objects (<Name> and, for voxel props, <Name>_P<k> / _Glass / _Neon, tools/prop/voxel_prop.py) are
appended into an unsaved scene and the FBX texture path is kept relative, so no local folder ends up
in a shipped file (the FBX stores the open .blend path and each texture's absolute path otherwise).
"""
import json
import shutil
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "prop"))
import voxel_prop as VP  # noqa: E402

model, name, out, report_file = sys.argv[sys.argv.index("--") + 1:][:4]
out = Path(out)
with bpy.data.libraries.load(model, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if VP.object_role(name, n) is not None]
objs = [o for o in dst.objects if o is not None and o.type == "MESH"]
if not any(o.name == name for o in objs):
    raise SystemExit(f"no object named {name} in {model}")
for o in objs:
    bpy.context.scene.collection.objects.link(o)


def select(objects):
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]

import io_scene_fbx.export_fbx_bin as fbx_bin  # noqa: E402  keep only the relative texture path (as the biome pack)
_orig_vid_path = fbx_bin._gen_vid_path
fbx_bin._gen_vid_path = lambda img, sd: (_orig_vid_path(img, sd)[1],) * 2


def tris(o):
    deps = bpy.context.evaluated_depsgraph_get()
    mesh = o.evaluated_get(deps).to_mesh()
    n = sum(len(p.vertices) - 2 for p in mesh.polygons)
    o.evaluated_get(deps).to_mesh_clear()
    return n


report = {"tris": sum(tris(o) for o in objs), "objects": sorted(o.name for o in objs)}
select(objs)  # the settings of lf.export_fbx / lf.export_glb, for several objects
bpy.ops.export_scene.fbx(filepath=str(out / f"{name}.fbx"), use_selection=True,
                         apply_scale_options="FBX_SCALE_UNITS", axis_forward="Z", axis_up="Y",
                         add_leaf_bones=False, bake_anim=False, path_mode="COPY", embed_textures=True,
                         use_mesh_modifiers=True)
bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB", use_selection=True,
                          export_apply=True, export_yup=True, export_normals=True,
                          export_vertex_color="ACTIVE", export_draco_mesh_compression_enable=False)
report["textures"] = []
for img in bpy.data.images:  # textures next to the OBJ, under their own file names
    if img.source != "FILE":
        continue
    src = Path(bpy.path.abspath(img.filepath)) if img.filepath else None
    fname = src.name if src is not None else f"{bpy.path.clean_name(img.name)}.png"
    if fname in report["textures"]:
        raise SystemExit(f"two textures named {fname}: rename one image file")
    if img.packed_file:  # packed data is what the model uses
        img.save(filepath=str(out / fname))
    elif src is not None and src.is_file():
        shutil.copyfile(src, out / fname)
    else:
        raise SystemExit(f"texture {img.name} has no file and is not packed")
    report["textures"].append(fname)
select(objs)
bpy.ops.wm.obj_export(filepath=str(out / f"{name}.obj"), export_selected_objects=True, export_materials=True,
                      path_mode="STRIP", forward_axis="NEGATIVE_Z", up_axis="Y")
bpy.ops.wm.read_homefile(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(out / f"{name}.glb"))
report["glbTris"] = sum(tris(o) for o in bpy.context.scene.objects if o.type == "MESH")
report["glbObjects"] = sorted(o.name for o in bpy.context.scene.objects if o.type == "MESH")
Path(report_file).write_text(json.dumps(report), encoding="utf-8")
