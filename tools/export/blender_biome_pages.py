"""Runs INSIDE headless Blender: checks the atlas pages of exported biome-pack files (GLB / FBX / OBJ).

    Blender -b --factory-startup -P blender_biome_pages.py -- <report.json> <file.glb|file.fbx|file.obj> [...]

Per file (imported back, as a buyer gets it):
  - one texture per atlas page: <Id>_Base(_p<k>) for every page of rig.json "atlases", each with the page's size;
  - every face (quad, or triangle in glTF) is matched to its source face in work/assets/animals/<Id>/mesh.json: each
    corner must be a corner of that face in the rest pose with the same UV (within 2e-3); its material's texture must
    be the page of the source part ("atlas"), and the texel under its UV centroid must be opaque and equal to the
    source page's texel at the same UV (pixels, UVs and page assignment survived the export).
Used by biome_engine_export.py after blender_verify.py (which checks rig, actions, skinning and axes).
"""
import json
import os
import re
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402

WORK = CFG.WORK

argv = sys.argv[sys.argv.index("--") + 1:]
REPORT, FILES = argv[0], argv[1:]
ANIMALS = str(WORK / "assets" / "animals")
PAGE_RE = re.compile(r"^(?P<stem>.+?_Base)(?:_p(?P<page>\d+))?(?:\.png)?(?:\.\d{3})?$")


def pixels(img):
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    return arr.reshape(h, w, 4), w, h


def texel(pix, u, v):
    h, w = pix.shape[:2]
    x = min(w - 1, max(0, int(u * w)))
    y = min(h - 1, max(0, int(v * h)))
    return pix[y, x]


def source(ident):
    """Source faces (Blender rest space) and page textures of one animal."""
    src = os.path.join(ANIMALS, ident)
    rig = json.load(open(os.path.join(src, "rig.json"), encoding="utf-8"))
    mesh = json.load(open(os.path.join(src, "mesh.json"), encoding="utf-8"))
    atlases = rig.get("atlases") or [{"file": "atlas.png", "width": None, "height": None}]
    pages = []
    for a in atlases:
        img = bpy.data.images.load(os.path.join(src, a["file"]), check_existing=False)
        pages.append(pixels(img)[0])
        bpy.data.images.remove(img)
    faces, corners = [], []
    for part in mesh["parts"]:
        page = part.get("atlas", 1)
        vs = [Vector((-v[0], v[2], v[1])) for v in part["verts"]]
        for f, fuv in zip(part["faces"], part["uvs"]):
            k = len(faces)
            faces.append({"part": part["name"], "page": page, "tris": len(f) - 2})
            corners += [(vs[i], tuple(uv), k) for i, uv in zip(f, fuv)]
    tree = KDTree(len(corners))
    for i, (co, _, _) in enumerate(corners):
        tree.insert(co, i)
    tree.balance()
    return atlases, pages, faces, (tree, corners)


def source_face(tree, corners, pts):
    """Index of the one source face that has every (position, uv) corner, else None."""
    common = None
    for co, uv in pts:
        hit = {corners[i][2] for _, i, _ in tree.find_range(co, 2e-3)
               if abs(corners[i][1][0] - uv[0]) + abs(corners[i][1][1] - uv[1]) <= 2e-3}
        common = hit if common is None else common & hit
        if not common:
            return None
    return next(iter(common)) if len(common) == 1 else None


def page_of(img, ident):
    m = PAGE_RE.match(img.name) or PAGE_RE.match(os.path.basename(img.filepath or ""))
    if not m or m.group("stem") != f"{ident}_Base":
        return None
    return int(m.group("page") or 1)


def check(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fmt = os.path.splitext(path)[1].lower()[1:]
    ident = os.path.splitext(os.path.basename(path))[0]
    rep = {"file": path, "format": fmt, "problems": []}
    atlases, src_pages, src_faces, (tree, corners) = source(ident)
    if fmt == "glb":
        bpy.ops.import_scene.gltf(filepath=path)
    elif fmt == "fbx":
        bpy.ops.import_scene.fbx(filepath=path, use_anim=False, automatic_bone_orientation=False)
    else:
        bpy.ops.wm.obj_import(filepath=path, forward_axis="NEGATIVE_Z", up_axis="Y")
    meshes = [o for o in bpy.data.objects if o.type == "MESH"
              and (fmt == "obj" or any(m.type == "ARMATURE" for m in o.modifiers))]
    if len(meshes) != 1:
        rep["problems"].append(f"meshes {len(meshes)}")
        rep["ok"] = False
        return rep
    ob = meshes[0]
    me = ob.data
    # material slot -> page texture
    slot_img = []
    for slot in ob.material_slots:
        imgs = [n.image for n in (slot.material.node_tree.nodes if slot.material and slot.material.node_tree else [])
                if n.type == "TEX_IMAGE" and n.image]
        slot_img.append(imgs[0] if imgs else None)
    images = {}
    for img in {i for i in slot_img if i}:
        pg = page_of(img, ident)
        if pg is None:
            rep["problems"].append(f"texture {img.name!r} is not an atlas page of {ident}")
            continue
        images[img.name] = pg
    rep["materials"] = {s.material.name: (slot_img[k].name if slot_img[k] else None)
                        for k, s in enumerate(ob.material_slots) if s.material}
    rep["textures"] = {name: pg for name, pg in sorted(images.items(), key=lambda kv: kv[1])}
    want = set(range(1, len(atlases) + 1))
    if set(images.values()) != want:
        rep["problems"].append(f"pages {sorted(set(images.values()))}, expected {sorted(want)}")
    pix = {}
    for img in {i for i in slot_img if i and i.name in images}:
        p, w, h = pixels(img)
        a = atlases[images[img.name] - 1]
        if a.get("width") and (w, h) != (a["width"], a["height"]):
            rep["problems"].append(f"{img.name} is {w}x{h}, page is {a['width']}x{a['height']}")
        pix[img.name] = p
    # every face: source match, page, texel
    uvl = me.uv_layers.active.data
    mw = ob.matrix_world
    unmatched = wrong_page = texel_diff = transparent = 0
    per_part = {}
    for poly in me.polygons:
        pts = [(mw @ me.vertices[v].co, tuple(uvl[li].uv)) for v, li in zip(poly.vertices, poly.loop_indices)]
        k = source_face(tree, corners, pts)
        if k is None:
            unmatched += 1
            continue
        sf = src_faces[k]
        img = slot_img[poly.material_index] if poly.material_index < len(slot_img) else None
        pg = images.get(img.name) if img else None
        per_part.setdefault(sf["part"], set()).add(pg)
        if pg != sf["page"]:
            wrong_page += 1
            continue
        u = sum(uv[0] for _, uv in pts) / len(pts)
        v = sum(uv[1] for _, uv in pts) / len(pts)
        t = texel(pix[img.name], u, v)
        if t[3] <= 0.0:
            transparent += 1
        if float(np.max(np.abs(t - texel(src_pages[sf["page"] - 1], u, v)))) > 1.5 / 255:
            texel_diff += 1
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    src_tris = sum(f["tris"] for f in src_faces)
    rep.update({"faces": len(me.polygons), "tris": tris, "sourceFaces": len(src_faces), "sourceTris": src_tris,
                "unmatched": unmatched,
                "wrongPage": wrong_page, "texelMismatch": texel_diff, "transparent": transparent,
                "partPages": {k: sorted(v, key=lambda x: (x is None, x)) for k, v in sorted(per_part.items())}})
    if tris != src_tris:
        rep["problems"].append(f"tris {tris}, source {src_tris}")
    for key in ("unmatched", "wrongPage", "texelMismatch", "transparent"):
        if rep[key]:
            rep["problems"].append(f"{key} {rep[key]}")
    rep["ok"] = not rep["problems"]
    return rep


reports = []
for p in FILES:
    try:
        reports.append(check(p))
    except Exception as e:  # keep going, report it
        reports.append({"file": p, "ok": False, "problems": [f"exception: {e!r}"]})
with open(REPORT, "w", encoding="utf-8") as f:
    json.dump(reports, f, indent=1)
print("PAGES_DONE", sum(r["ok"] for r in reports), "/", len(reports))
