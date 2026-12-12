"""Review views for props, bpy-free: view directions, camera rotations, file names and the 64 px silhouette strip.

blender_views.py (inside Blender) renders with these; the math is tested here without Blender.
Files in <asset>/renders/ (next to lf.render_review's <name>_front.png and <name>_three_quarter.png):
  <name>_top.png                     straight top view, camera up = +Y (back): a box edge is horizontal
  <name>_silhouette_<view>.png       black on white, flat, no outline; view = front, side, three_quarter
  <name>_silhouettes_64.png          the three silhouettes cropped, each 64 px tall, side by side
lf's own <name>_silhouette.png (three-quarter only) is removed so there is one silhouette naming.
Voxel props (render_prop in blender_views.py): <name>_front / _three_quarter / _top
composited from Workbench passes: glass at its asset.json transparency, neon flat-lit and brightened.
"""
from __future__ import annotations

WORLD_UP = (0.0, 0.0, 1.0)
# view direction = where the camera sits, seen from the object's centre
SILHOUETTES = {"front": (0.0, -1.0, 0.15), "side": (1.0, 0.0, 0.15), "three_quarter": (0.8, -1.0, 0.6)}
TOP = ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0))  # (direction, camera up)
STRIP_HEIGHT = 64
MAX_TILE_ASPECT = 4  # a strip tile is at most 4x as wide as tall
# voxel props (render_prop): views of the whole prop, ID colours of the object-colour pass, neon gain
PROP_VIEWS = {"front": ((0.0, -1.0, 0.15), WORLD_UP), "three_quarter": ((0.8, -1.0, 0.6), WORLD_UP), "top": TOP}
ID_GLASS = (1.0, 0.0, 1.0)
ID_NEON = (0.0, 1.0, 0.0)
BACKGROUND = (0.20, 0.36, 0.67)   # review background (the voxel review sheet's blue)
NEON_GAIN = 1.4


def _norm(v):
    n = sum(x * x for x in v) ** 0.5
    if n < 1e-12:
        raise ValueError("zero vector")
    return tuple(x / n for x in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def look_rotation(direction, up):
    """3x3 rotation (rows) of a camera placed along `direction` from the target, looking at it, with `up` on top.
    Columns are the camera X (image right), Y (image up) and Z (backwards, Blender cameras look down -Z)."""
    z = _norm(direction)
    try:
        x = _norm(_cross(up, z))
    except ValueError:
        raise ValueError(f"camera up {up} is parallel to the view direction {direction}") from None
    y = _cross(z, x)
    return [[x[r], y[r], z[r]] for r in range(3)]


def silhouette_name(name: str, view: str) -> str:
    return f"{name}_silhouette_{view}.png"


def top_name(name: str) -> str:
    return f"{name}_top.png"


def strip_name(name: str) -> str:
    return f"{name}_silhouettes_{STRIP_HEIGHT}.png"


def lf_silhouette_name(name: str) -> str:
    return f"{name}_silhouette.png"


def _box_matrix(n_in: int, n_out: int):
    """(n_out, n_in) area-averaging resample matrix."""
    import numpy as np
    m = np.zeros((n_out, n_in))
    scale = n_in / n_out
    for o in range(n_out):
        lo, hi = o * scale, (o + 1) * scale
        for i in range(int(lo), min(n_in, int(-(-hi // 1)))):
            m[o, i] = min(hi, i + 1) - max(lo, i)
        m[o] /= m[o].sum()
    return m


def make_strip(images, height: int = STRIP_HEIGHT, margin: int = 2, gap: int = 4):
    """Grey images (1 = white, rows top-down) -> one strip: each cropped to its dark shape, scaled to `height`
    px tall (area average, so it reads as the shape would at that size; at most MAX_TILE_ASPECT x as wide) with `margin` white px, `gap` px apart."""
    import numpy as np
    tiles = []
    for img in images:
        img = np.asarray(img, dtype=float)
        rows, cols = np.nonzero(img < 0.5)
        if len(rows):
            img = img[rows.min():rows.max() + 1, cols.min():cols.max() + 1]
        inner = height - 2 * margin
        w = min(max(1, round(img.shape[1] * inner / img.shape[0])), MAX_TILE_ASPECT * inner)  # thin crops
        tile = _box_matrix(img.shape[0], inner) @ img @ _box_matrix(img.shape[1], w).T
        tiles.append(np.pad(tile, margin, constant_values=1.0))
    parts = []
    for i, t in enumerate(tiles):
        if i:
            parts.append(np.ones((height, gap)))
        parts.append(t)
    return np.hstack(parts)


def color_source(maps: list[str], has_vertex_colors: bool) -> str:
    """Workbench colour for the review renders: the colour map when the prop has one (what Roblox shows), else its
    vertex colours, else the flat material colour."""
    if "color" in maps:
        return "TEXTURE"
    return "VERTEX" if has_vertex_colors else "MATERIAL"


def view_name(name: str, view: str) -> str:
    return f"{name}_{view}.png"


def id_masks(rgb):
    """(glass, neon) boolean masks from the object-colour pass (glass magenta, neon green, the rest not)."""
    import numpy as np
    a = np.asarray(rgb, dtype=float)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return (r > 0.5) & (b > 0.5) & (g < 0.35), (g > 0.5) & (r < 0.35) & (b < 0.35)


def neon_boost(rgb):
    import numpy as np
    return np.clip(np.asarray(rgb, dtype=float) * NEON_GAIN, 0.0, 1.0)


def composite(lit, behind=None, flat=None, glass=None, neon=None, transparency: float = 0.0):
    """The review image: `lit` with `behind` (glass hidden) mixed in at `transparency` where glass is in front,
    and the brightened `flat` render where neon is in front. Arrays (h, w, 3), masks (h, w)."""
    import numpy as np
    lit = np.asarray(lit, dtype=float)
    out = lit.copy()
    if behind is not None and glass is not None:
        t = float(transparency)
        out[glass] = lit[glass] * (1 - t) + np.asarray(behind, dtype=float)[glass] * t
    if flat is not None and neon is not None:
        out[neon] = neon_boost(np.asarray(flat, dtype=float)[neon])
    return out
