"""Inside Blender: blender -b model.blend --python tools/prop/blender_check.py -- <asset> <report.json>

Writes the report check.py evaluates (objects, lf gate, tris, classTarget/classCeiling from lf.BUDGETS, dims,
origin, images, maps, materials) and the review renders in <asset>/renders/: lf.render_review's front and
three-quarter views, then blender_views.render_extra (straight top view, 3 silhouettes, 64 px strip; see views.py).
"""
import json
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "third_party" / "fwjelaa" / "blender-modeling" / "scripts"))
import fwjelaa_bpy as lf  # noqa: E402

sys.path.insert(0, str(ROOT / "tools" / "prop"))
import blender_views as BV  # noqa: E402

asset, out = Path(sys.argv[sys.argv.index("--") + 1]), Path(sys.argv[sys.argv.index("--") + 2])
meta = json.loads((asset / "asset.json").read_text(encoding="utf-8"))
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
ob = next((o for o in meshes if o.name == meta["name"]), None)  # no fallback: check.py fails a missing name
report = {"objects": [o.name for o in meshes], "lf": {"passed": False, "failures": []}, "tris": 0,
          "dims": [0, 0, 0], "origin_offset": [0, 0, 0], "images": [], "maps": [], "materials": 0}
if ob is not None:
    report["materials"] = len(ob.material_slots)
    cls = meta.get("class", "small")
    report["classTarget"], report["classCeiling"] = lf.BUDGETS.get(cls, (lf.HARD_TRIS, lf.HARD_TRIS))
    passed, failures, _ = lf.gate(ob, cls, symmetric=meta.get("symmetric"))
    report["lf"] = {"passed": passed, "failures": [str(f) for f in failures]}
    deps = bpy.context.evaluated_depsgraph_get()
    ob_eval = ob.evaluated_get(deps)
    mesh = ob_eval.to_mesh()
    report["tris"] = sum(len(p.vertices) - 2 for p in mesh.polygons)
    if len(mesh.vertices):
        xs, ys, zs = zip(*[(ob.matrix_world @ v.co)[:] for v in mesh.vertices])
        report["dims"] = [max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)]
        centre = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, min(zs))
        report["origin_offset"] = [ob.matrix_world.translation[i] - centre[i] for i in range(3)]
    ob_eval.to_mesh_clear()
    for slot in ob.material_slots:
        if slot.material and slot.material.use_nodes:
            for node in slot.material.node_tree.nodes:
                if node.type == "TEX_IMAGE" and node.image:
                    report["images"].append(list(node.image.size))
                    report["maps"].append(node.label.lower() or node.image.name.split("_")[-1].split(".")[0].lower())
    lf.render_review(ob, str(asset / "renders"))
    BV.render_extra(ob, str(asset / "renders"))
out.write_text(json.dumps(report, indent=1), encoding="utf-8")
