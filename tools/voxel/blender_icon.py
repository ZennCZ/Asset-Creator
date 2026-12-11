"""Runs INSIDE Blender (headless): renders the UI icon of a built animal.

    Blender -b <out_dir>/<Id>.blend -P tools/voxel/blender_icon.py -- <out_dir> [atlas_variant.png ...] [--hide=Part,Part]

Writes <out_dir>/icon.png (512x512, transparent, 3/4 front view, EEVEE, soft sun + sky light) and, for every
extra atlas given (e.g. atlas_Golden.png), icon_<Variant>.png with that atlas swapped in.
With atlas pages (rig.json "atlases") every page's material gets the variant's page file (atlas_Golden_p2.png ...).
The camera frames the rest-pose bounding box so every animal fills the icon the same way.
"""
import math
import os
import re
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0])
# --hide=Vest,Cape leaves those parts out of the icon (GuardDog skins); other args are atlas variants
HIDE = {n for a in argv[1:] if a.startswith("--hide=") for n in a[7:].split(",") if n}
VARIANTS = [a for a in argv[1:] if not a.startswith("--")]

scene = bpy.context.scene
for ob in list(bpy.data.objects):
    if ob.type not in ("MESH",) or ob.name in HIDE:
        bpy.data.objects.remove(ob, do_unlink=True)

meshes = [ob for ob in bpy.data.objects if ob.type == "MESH"]
for ob in meshes:  # rest pose
    ob.rotation_euler = (0, 0, 0)
bpy.context.view_layer.update()

mn = Vector((1e9, 1e9, 1e9))
mx = Vector((-1e9, -1e9, -1e9))
for ob in meshes:
    for v in ob.data.vertices:
        w = ob.matrix_world @ v.co
        mn = Vector((min(mn.x, w.x), min(mn.y, w.y), min(mn.z, w.z)))
        mx = Vector((max(mx.x, w.x), max(mx.y, w.y), max(mx.z, w.z)))
center = (mn + mx) / 2
size = max(mx - mn)

engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys() else "BLENDER_EEVEE"
scene.render.engine = engine
scene.render.film_transparent = True
scene.render.resolution_x = 512
scene.render.resolution_y = 512
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"

world = bpy.data.worlds.new("IconWorld")
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.82, 0.88, 1.0, 1.0)
bg.inputs["Strength"].default_value = 0.55
scene.world = world

sun_data = bpy.data.lights.new("Sun", "SUN")
sun_data.energy = 2.1
sun_data.angle = math.radians(12)
sun = bpy.data.objects.new("Sun", sun_data)
sun.rotation_euler = (math.radians(40), math.radians(-18), math.radians(-35))
scene.collection.objects.link(sun)

target = bpy.data.objects.new("Target", None)
target.location = center
scene.collection.objects.link(target)
direction = Vector((-0.62, -1.0, 0.42)).normalized()  # animal faces Blender -Y; slightly from its right
# frame: the old rule (largest bbox side x 1.18) unless the bbox seen from the camera is bigger
# (2026-11-08: wide / deep animals like the Silverback were cropped at the bottom edge)
right = direction.cross(Vector((0, 0, 1))).normalized()
up = right.cross(direction).normalized()
half = 0.0
for cx in (mn.x, mx.x):
    for cy in (mn.y, mx.y):
        for cz in (mn.z, mx.z):
            d = Vector((cx, cy, cz)) - center
            half = max(half, abs(d.dot(right)), abs(d.dot(up)))
cam_data = bpy.data.cameras.new("IconCam")
cam_data.type = "ORTHO"
cam_data.ortho_scale = max(size * 1.18, half * 2 * 1.08)
cam = bpy.data.objects.new("IconCam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
con = cam.constraints.new("TRACK_TO")
con.target = target
con.track_axis = "TRACK_NEGATIVE_Z"
con.up_axis = "UP_Y"
cam.location = center + direction * (size * 4 + 5)

# one material per atlas page (blender_build.py: <Id>_Atlas = page 1, <Id>_Atlas<k> = page k)
page_tex = {}
for ob in meshes:
    for mat in ob.data.materials:
        if mat is None or mat.name in page_tex:
            continue
        m = re.search(r"_Atlas(\d*)$", mat.name)
        page = int(m.group(1)) if m and m.group(1) else 1
        page_tex[mat.name] = (page, next(n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"))
        mat.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = 0.9


def render(path):
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


render(os.path.join(OUT, "icon.png"))
for variant in VARIANTS:
    stem = os.path.splitext(variant)[0]  # atlas_Golden
    for page, tex in page_tex.values():
        tex.image = bpy.data.images.load(os.path.join(OUT, variant if page == 1 else f"{stem}_p{page}.png"))
        tex.interpolation = "Closest"
    render(os.path.join(OUT, f"icon_{stem.replace('atlas_', '')}.png"))
print("ICON_OK")
