"""Inside Blender: extra review renders after lf.render_review (straight top view, 3 silhouettes, 64 px strip).

The math and file names live in tools/prop/views.py (tested without Blender); this file only drives bpy.
Workbench like lf's views: 50 mm lens, camera at 3.2 x the bounding radius.
render_prop(objs, name, ...): the review views of a voxel prop (all its objects), see views.py.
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


def _rgb(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[..., :3]  # rows bottom-up, as _save_rgb writes them back


def _save_rgb(arr, path):
    h, w, _ = arr.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(arr, 0, 1)
    img = bpy.data.images.new("PropComposite", w, h)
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


def render_prop(objs, name, out_dir, transparency=0.0, size=512):
    """Review renders of a voxel prop (every object in `objs`): <name>_front, _three_quarter, straight _top (glass at
    `transparency`, neon bright), the three silhouettes and the 64 px strip. Returns {key: path}.
    The scene (settings, object colours and visibility) is restored afterwards, also on an error."""
    objs = list(objs)
    if not objs:
        raise ValueError(f"render_prop({name!r}): no objects to render")
    os.makedirs(out_dir, exist_ok=True)
    s = bpy.context.scene
    sh = s.display.shading
    vs = s.view_settings
    glass = [o for o in objs if o.name == f"{name}_Glass"]
    neon = [o for o in objs if o.name == f"{name}_Neon"]
    if s.world is None:
        s.world = bpy.data.worlds.new("PropReviewWorld")
    prev = (s.render.engine, s.camera, s.render.resolution_x, s.render.resolution_y, s.render.filepath,
            s.render.film_transparent)
    prev_view = (vs.view_transform, vs.look, vs.exposure, vs.gamma)
    prev_world = tuple(s.world.color)
    prev_sh = (sh.light, sh.color_type, tuple(sh.single_color), sh.show_cavity, sh.show_object_outline)
    prev_colour = {o.name: tuple(o.color) for o in objs}
    prev_hide = {o.name: o.hide_render for o in objs}
    hidden = [o for o in s.objects if o not in objs and not o.hide_render and o.type in {"MESH", "CURVE"}]
    tmp = os.path.join(out_dir, "_pass.png")
    cam = cam_data = None
    out = {}
    try:
        for o in hidden:
            o.hide_render = True
        for o in objs:
            o.hide_render = False
        s.render.engine = "BLENDER_WORKBENCH"
        s.render.resolution_x = s.render.resolution_y = size
        s.render.film_transparent = False
        # the ID colours must come out exactly
        vs.view_transform, vs.look, vs.exposure, vs.gamma = "Standard", "None", 0.0, 1.0
        s.world.color = V.BACKGROUND
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        ctr = (lo + hi) / 2
        dist = (((hi - lo) / 2).length or 1) * 3.2
        cam_data = bpy.data.cameras.new("PropReviewCam")
        cam_data.lens = 50
        cam = bpy.data.objects.new("PropReviewCam", cam_data)
        s.collection.objects.link(cam)
        s.camera = cam

        def shade(light, color_type, detail):
            sh.light, sh.color_type = light, color_type
            sh.show_cavity = sh.show_object_outline = detail

        def shoot(direction, up, path):
            cam.location = ctr + Vector(direction).normalized() * dist
            cam.rotation_euler = Matrix(V.look_rotation(direction, up)).to_euler()
            s.render.filepath = path
            bpy.ops.render.render(write_still=True)
            return path

        for o in objs:
            o.color = (*V.ID_GLASS, 1) if o in glass else (*V.ID_NEON, 1) if o in neon else (0, 0, 0, 1)
        for view, (d, up) in V.PROP_VIEWS.items():
            shade("STUDIO", "TEXTURE", True)
            lit = _rgb(shoot(d, up, tmp))
            behind = flat = gmask = nmask = None
            if glass or neon:
                shade("FLAT", "OBJECT", False)
                gmask, nmask = V.id_masks(_rgb(shoot(d, up, tmp)))
            if glass:
                for o in glass:
                    o.hide_render = True
                shade("STUDIO", "TEXTURE", True)
                behind = _rgb(shoot(d, up, tmp))
                if neon:  # neon behind the glass (a candle flame) is bright too
                    shade("FLAT", "OBJECT", False)
                    nmask_behind = V.id_masks(_rgb(shoot(d, up, tmp)))[1]
                    shade("FLAT", "TEXTURE", False)
                    behind = V.composite(behind, flat=_rgb(shoot(d, up, tmp)), neon=nmask_behind)
                for o in glass:
                    o.hide_render = False
            if neon:
                shade("FLAT", "TEXTURE", False)
                flat = _rgb(shoot(d, up, tmp))
            out[view] = os.path.join(out_dir, V.view_name(name, view))
            _save_rgb(V.composite(lit, behind, flat, gmask, nmask, transparency), out[view])
        shade("FLAT", "SINGLE", False)
        sh.single_color = (0, 0, 0)
        s.world.color = (1, 1, 1)
        for view, d in V.SILHOUETTES.items():
            out[f"silhouette_{view}"] = shoot(d, V.WORLD_UP, os.path.join(out_dir, V.silhouette_name(name, view)))
        strip = V.make_strip([_grey(out[f"silhouette_{v}"]) for v in V.SILHOUETTES])
        out["silhouettes_64"] = os.path.join(out_dir, V.strip_name(name))
        _save_grey(strip, out["silhouettes_64"])
    finally:
        Path(tmp).unlink(missing_ok=True)
        for o in objs:
            o.color = prev_colour[o.name]
            o.hide_render = prev_hide[o.name]
        for o in hidden:
            o.hide_render = False
        sh.light, sh.color_type, sh.single_color, sh.show_cavity, sh.show_object_outline = prev_sh
        (s.render.engine, s.camera, s.render.resolution_x, s.render.resolution_y, s.render.filepath,
         s.render.film_transparent) = prev
        vs.view_transform, vs.look, vs.exposure, vs.gamma = prev_view
        s.world.color = prev_world
        if cam is not None:
            bpy.data.objects.remove(cam, do_unlink=True)
        if cam_data is not None:
            bpy.data.cameras.remove(cam_data)
    return out
