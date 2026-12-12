"""Inside Blender: extra review renders after lf.render_review (straight top view, 3 silhouettes, 64 px strip).

The math and file names live in tools/prop/views.py (tested without Blender); this file only drives bpy.
Workbench like lf's views: 50 mm lens, camera at 3.2 x the bounding radius.
"""
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import views as V  # noqa: E402


def _grey(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1, :, :3].mean(axis=2)  # rows top-down


def _save_grey(arr, path):
    h, w = arr.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(arr[::-1], 0, 1)[..., None]
    img = bpy.data.images.new("PropStrip", w, h)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()
    bpy.data.images.remove(img)


def render_extra(ob, out_dir, size=512, color=None):
    """Overwrites <name>_top.png with a straight top view, writes the three silhouettes and the 64 px strip,
    removes lf's <name>_silhouette.png. Returns {key: path}."""
    os.makedirs(out_dir, exist_ok=True)
    s = bpy.context.scene
    sh = s.display.shading
    if color is None:
        ca = getattr(ob.data, "color_attributes", None)
        color = "VERTEX" if ca is not None and len(ca) else "MATERIAL"
    prev = (s.render.engine, s.camera, s.render.resolution_x, s.render.resolution_y, s.render.filepath)
    prev_sh = (sh.light, sh.color_type, tuple(sh.single_color), sh.show_cavity, sh.show_object_outline)
    if s.world is None:
        s.world = bpy.data.worlds.new("PropReviewWorld")
    prev_world = tuple(s.world.color)
    prev_transparent = s.render.film_transparent
    hidden = [o for o in s.objects if o is not ob and not o.hide_render and o.type in {"MESH", "CURVE"}]
    for o in hidden:
        o.hide_render = True
    s.render.engine = "BLENDER_WORKBENCH"
    s.render.resolution_x = s.render.resolution_y = size
    bpy.context.view_layer.update()
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    ctr = sum(pts, Vector()) / 8
    dist = (max((p - ctr).length for p in pts) or 1) * 3.2
    cam_data = bpy.data.cameras.new("PropReviewCam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("PropReviewCam", cam_data)
    s.collection.objects.link(cam)
    s.camera = cam
    out = {}

    def shoot(direction, up, fname):
        cam.location = ctr + Vector(direction).normalized() * dist
        cam.rotation_euler = Matrix(V.look_rotation(direction, up)).to_euler()
        s.render.filepath = os.path.join(out_dir, fname)
        bpy.ops.render.render(write_still=True)
        return s.render.filepath

    try:
        sh.light, sh.color_type, sh.show_cavity, sh.show_object_outline = "STUDIO", color, True, True
        out["top"] = shoot(*V.TOP, V.top_name(ob.name))
        sh.light, sh.color_type, sh.single_color = "FLAT", "SINGLE", (0, 0, 0)
        sh.show_cavity = sh.show_object_outline = False
        s.world.color = (1, 1, 1)
        s.render.film_transparent = False  # else the silhouette background is transparent/black
        for view, d in V.SILHOUETTES.items():
            out[f"silhouette_{view}"] = shoot(d, V.WORLD_UP, V.silhouette_name(ob.name, view))
        strip = V.make_strip([_grey(out[f"silhouette_{v}"]) for v in V.SILHOUETTES])
        out["silhouettes_64"] = os.path.join(out_dir, V.strip_name(ob.name))
        _save_grey(strip, out["silhouettes_64"])
        Path(out_dir, V.lf_silhouette_name(ob.name)).unlink(missing_ok=True)
    finally:
        s.world.color = prev_world
        s.render.film_transparent = prev_transparent
        sh.light, sh.color_type, sh.single_color, sh.show_cavity, sh.show_object_outline = prev_sh
        bpy.data.objects.remove(cam, do_unlink=True)
        for o in hidden:
            o.hide_render = False
        s.render.engine, s.camera, s.render.resolution_x, s.render.resolution_y, s.render.filepath = prev
    return out
