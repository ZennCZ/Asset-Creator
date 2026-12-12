"""Inside Blender: blender -b --factory-startup --python tools/prop/blender_export.py -- <model.blend> <Name> <out> <report.json>

Writes <Name>.fbx / .glb / .obj (+ .mtl, textures copied next to it, relative paths) and re-imports the GLB into an
empty scene to count its triangles. The report is {"tris", "glbTris", "textures"}.
The OBJ .mtl references only the maps Blender's OBJ exporter knows (the colour map); a PBR prop's other maps are
copied next to it for SurfaceAppearance. Axes: FBX (fwjelaa export_fbx, forward +Z) follows the vault convention
Roblox (x, y, z) = Blender (-x, z, y); GLB and OBJ use the glTF default (forward -Z), a 180° turn about Y.
The object is appended into an unsaved scene and the FBX texture path is kept relative, so no local folder ends up
in a shipped file (the FBX stores the open .blend path and each texture's absolute path otherwise).
"""
import json
import shutil
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "third_party" / "fwjelaa" / "blender-modeling" / "scripts"))
import fwjelaa_bpy as lf  # noqa: E402

model, name, out, report_file = sys.argv[sys.argv.index("--") + 1:][:4]
out = Path(out)
with bpy.data.libraries.load(model, link=False) as (src, dst):
    dst.objects = [name]
ob = dst.objects[0]
bpy.context.scene.collection.objects.link(ob)

import io_scene_fbx.export_fbx_bin as fbx_bin  # noqa: E402  keep only the relative texture path (as the biome pack)
_orig_vid_path = fbx_bin._gen_vid_path
fbx_bin._gen_vid_path = lambda img, sd: (_orig_vid_path(img, sd)[1],) * 2


def tris(o):
    deps = bpy.context.evaluated_depsgraph_get()
    mesh = o.evaluated_get(deps).to_mesh()
    n = sum(len(p.vertices) - 2 for p in mesh.polygons)
    o.evaluated_get(deps).to_mesh_clear()
    return n


report = {"tris": tris(ob)}
lf.export_fbx(ob, str(out / f"{name}.fbx"))
lf.export_glb(ob, str(out / f"{name}.glb"))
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
bpy.ops.object.select_all(action="DESELECT")
ob.select_set(True)
bpy.context.view_layer.objects.active = ob
bpy.ops.wm.obj_export(filepath=str(out / f"{name}.obj"), export_selected_objects=True, export_materials=True,
                      path_mode="STRIP", forward_axis="NEGATIVE_Z", up_axis="Y")
bpy.ops.wm.read_homefile(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(out / f"{name}.glb"))
report["glbTris"] = sum(tris(o) for o in bpy.context.scene.objects if o.type == "MESH")
Path(report_file).write_text(json.dumps(report), encoding="utf-8")
