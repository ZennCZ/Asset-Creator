"""Voxel library (pure Python + Pillow, runs with system python3).

spec.json  ->  voxels per part  ->  greedy-meshed quads  ->  texture atlas with baked voxel AO
           ->  mesh.json (for Blender), atlas.png, rig.json (pivots/parents for Motor6D rigs in Roblox)

Coordinates (cells): x = right, y = up, z = back (the animal FACES -Z, like Roblox LookVector).
Cell (i, j, k) spans [i, i+1] x [j, j+1] x [k, k+1]; studs = cells * grid. Origin = bottom centre.

Spec shapes (applied in order inside a part):
  {"box": [x0, y0, z0, x1, y1, z1], "color": "fur"}            half-open cell range
  {"ellipsoid": {"c": [x, y, z], "r": [rx, ry, rz]}, ...}      cells whose centre is inside
  {"cylinder": {"axis": "y", "c": [x, y, z], "r": [ra, rb], "len": [a0, a1]}, ...}
  "op": "add" (default) | "paint" (recolour existing cells only) | "erase"
  "mirror": "x"   also apply the shape mirrored across x = 0
A part may be {"name": "LegFR", "mirrorOf": "LegFL"}: voxels and pivot mirrored across x = 0.
Atlas pages (biome packs, 2026-11-23): "maxAtlas": 1024 groups the parts onto atlas pages of at most 1024 x 1024
(Roblox shrinks bigger mesh textures): atlas.png, atlas_p2.png ...; rig.json "atlases" + part "atlas" (page).
A part may set its own "pixelsPerCell" (a part too big for one page at the spec's value).
Without "maxAtlas" the output is one atlas of any size, exactly as before.
Face expressions (optional, 2026-12-02; "03 Voxel Model/Face expressions.md"): a part with "ownPage": true sits alone
on its own atlas page (only with "maxAtlas"; the other parts are grouped as without it, own pages come last).
Top-level "expressions": {"part": "Face", "default": "Neutral", "sets": {"Blink": [shapes], ...}}: every set's shapes
("op": "paint", palette colour names, "mirror" allowed, the part's own coordinates) are applied on top of the part's
own shapes; they may only recolour its cells. The part's own paint is the default expression. Each set re-renders only
that part's texels on its page (same packing, AO, jitter) -> face_<Name>.png + face_<Name>_keep.png (+ _skin with
"fossilSkin"), and rig.json gets "expressions" {part, page, default, names, files}. Without "expressions" and
"ownPage" every output is exactly as before.
Props (2026-12-12): "kind": "prop" builds one static prop, no rig. Parts need only "name" and "shapes" (parent
defaults to Root, pivot to [0, 0, 0]); a part may set "glass": true or "neon": true (a mirrorOf part inherits it).
Top-level "prop": {"sizeStuds", "class", "collision", "symmetric"?, "glass": {"transparency"}?, "light"?, "fx"?}
comes from the approved brief ("fx": effects as data, checked by the prop gate). The build: longest side 32-96
cells (fails with the grid that fits; aim 40-80), "maxAtlas" is always 1024, pixelsPerCell is tried 12 -> 8 (the
spec's value is the first try) until every part fits and the opaque parts need at most 4 pages; all glass parts
share one page, all neon parts one page. Glass parts cast no AO, neon parts take none. rig.json gets "kind", part
"role", page "role" and "objects" ([{name, page, role, parts}]: <Id>, <Id>_P2.., <Id>_Glass, <Id>_Neon);
write_outputs merges name, sizeStuds, class, collision, symmetric, model, glass, light, fx into the folder's
asset.json. Without "kind" every output is exactly as before.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

Cell = tuple[int, int, int]
AXES = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


# ----------------------------------------------------------------------------- spec -> voxels
def _shape_cells(shape: dict):
    if "box" in shape:
        x0, y0, z0, x1, y1, z1 = shape["box"]
        for i in range(min(x0, x1), max(x0, x1)):
            for j in range(min(y0, y1), max(y0, y1)):
                for k in range(min(z0, z1), max(z0, z1)):
                    yield (i, j, k)
    elif "rbox" in shape:
        # box with chamfered edges: a cell is dropped when, for some pair of axes, its distances to the
        # nearest boundary on both axes add up to less than "cut" (cut 1 = edges, 2 = 45 deg bevel).
        # "axes": "xyz" limits which axes take part (e.g. "xz" = only vertical edges are cut).
        x0, y0, z0, x1, y1, z1 = shape["rbox"]
        lo = (min(x0, x1), min(y0, y1), min(z0, z1))
        hi = (max(x0, x1), max(y0, y1), max(z0, z1))
        cut = int(shape.get("cut", 1))
        axes = ["xyz".index(a) for a in shape.get("axes", "xyz")]
        for i in range(lo[0], hi[0]):
            for j in range(lo[1], hi[1]):
                for k in range(lo[2], hi[2]):
                    c = (i, j, k)
                    d = [min(c[a] - lo[a], hi[a] - 1 - c[a]) for a in range(3)]
                    if any(d[a] + d[b] < cut for ai, a in enumerate(axes) for b in axes[ai + 1:]):
                        continue
                    yield c
    elif "ellipsoid" in shape:
        e = shape["ellipsoid"]
        cx, cy, cz = e["c"]
        rx, ry, rz = e["r"]
        for i in range(math.floor(cx - rx) - 1, math.ceil(cx + rx) + 1):
            for j in range(math.floor(cy - ry) - 1, math.ceil(cy + ry) + 1):
                for k in range(math.floor(cz - rz) - 1, math.ceil(cz + rz) + 1):
                    dx, dy, dz = (i + 0.5 - cx) / rx, (j + 0.5 - cy) / ry, (k + 0.5 - cz) / rz
                    if dx * dx + dy * dy + dz * dz <= 1.0 + 1e-9:
                        yield (i, j, k)
    elif "cylinder" in shape:
        c = shape["cylinder"]
        axis = "xyz".index(c["axis"])
        cx, cy, cz = c["c"]
        centre = [cx, cy, cz]
        ra, rb = c["r"] if isinstance(c["r"], list) else (c["r"], c["r"])
        a0, a1 = c["len"]
        others = [a for a in range(3) if a != axis]
        lo = [0, 0, 0]
        hi = [0, 0, 0]
        lo[axis], hi[axis] = int(a0), int(a1)
        lo[others[0]], hi[others[0]] = math.floor(centre[others[0]] - ra) - 1, math.ceil(centre[others[0]] + ra) + 1
        lo[others[1]], hi[others[1]] = math.floor(centre[others[1]] - rb) - 1, math.ceil(centre[others[1]] + rb) + 1
        for i in range(lo[0], hi[0]):
            for j in range(lo[1], hi[1]):
                for k in range(lo[2], hi[2]):
                    p = (i, j, k)
                    da = (p[others[0]] + 0.5 - centre[others[0]]) / ra
                    db = (p[others[1]] + 0.5 - centre[others[1]]) / rb
                    if da * da + db * db <= 1.0 + 1e-9:
                        yield p
    else:
        raise ValueError(f"unknown shape: {shape}")


def _mirror_shape(shape: dict) -> dict:
    s = json.loads(json.dumps(shape))
    for key in ("box", "rbox"):
        if key in s:
            x0, y0, z0, x1, y1, z1 = s[key]
            s[key] = [-x1, y0, z0, -x0, y1, z1]
    if "box" in s or "rbox" in s:
        pass
    elif "ellipsoid" in s:
        s["ellipsoid"]["c"][0] = -s["ellipsoid"]["c"][0]
    elif "cylinder" in s:
        s["cylinder"]["c"][0] = -s["cylinder"]["c"][0]
        if s["cylinder"]["axis"] == "x":
            a0, a1 = s["cylinder"]["len"]
            s["cylinder"]["len"] = [-a1, -a0]
    s.pop("mirror", None)
    return s


def voxelize_part(shapes: list[dict]) -> dict[Cell, str]:
    cells: dict[Cell, str] = {}
    for shape in shapes:
        variants = [shape] + ([_mirror_shape(shape)] if shape.get("mirror") == "x" else [])
        op = shape.get("op", "add")
        for v in variants:
            for c in _shape_cells(v):
                if op == "add":
                    cells[c] = shape["color"]
                elif op == "paint":
                    if c in cells:
                        cells[c] = shape["color"]
                elif op == "erase":
                    cells.pop(c, None)
    return cells


@dataclass
class Part:
    name: str
    parent: str
    pivot: tuple[float, float, float]  # cells
    cells: dict[Cell, str] = field(default_factory=dict)


def load_parts(spec: dict) -> list[Part]:
    parts: dict[str, Part] = {}
    order: list[str] = []
    for p in spec["parts"]:
        if "mirrorOf" in p:
            src = parts[p["mirrorOf"]]
            cells = {(-i - 1, j, k): col for (i, j, k), col in src.cells.items()}
            px, py, pz = src.pivot
            parent = p.get("parent", src.parent)
            if parent.endswith("L") and parent[:-1] + "R" in parts:
                parent = parent[:-1] + "R"
            part = Part(p["name"], parent, (-px, py, pz), cells)
        else:
            part = Part(p["name"], p["parent"], tuple(p["pivot"]), voxelize_part(p["shapes"]))
        parts[part.name] = part
        order.append(part.name)
    return [parts[n] for n in order]


# ----------------------------------------------------------------------------- greedy meshing
@dataclass
class Quad:
    corners: list[tuple[float, float, float]]  # 4 corners in cells, CCW seen from outside
    axis: int
    sign: int
    plane: int
    u: int
    v: int
    p0: int
    q0: int
    w: int
    h: int
    cells: list[Cell]  # covered cells (behind the face)


def greedy_mesh(cells: set[Cell]) -> list[Quad]:
    quads: list[Quad] = []
    if not cells:
        return quads
    for axis in range(3):
        u, v = [a for a in range(3) if a != axis]
        for sign in (1, -1):
            slices: dict[int, set[tuple[int, int]]] = {}
            for c in cells:
                n = list(c)
                n[axis] += sign
                if tuple(n) not in cells:
                    slices.setdefault(c[axis], set()).add((c[u], c[v]))
            for t, mask in slices.items():
                remaining = set(mask)
                for (p, q) in sorted(mask, key=lambda pq: (pq[1], pq[0])):
                    if (p, q) not in remaining:
                        continue
                    w = 1
                    while (p + w, q) in remaining:
                        w += 1
                    h = 1
                    while all((p + x, q + h) in remaining for x in range(w)):
                        h += 1
                    covered = []
                    for y in range(h):
                        for x in range(w):
                            remaining.discard((p + x, q + y))
                            cell = [0, 0, 0]
                            cell[axis], cell[u], cell[v] = t, p + x, q + y
                            covered.append(tuple(cell))
                    plane = t + (1 if sign > 0 else 0)

                    def corner(pp, qq):
                        c3 = [0.0, 0.0, 0.0]
                        c3[axis], c3[u], c3[v] = plane, pp, qq
                        return tuple(c3)

                    cs = [corner(p, q), corner(p + w, q), corner(p + w, q + h), corner(p, q + h)]
                    # orient CCW so the normal points along axis*sign
                    e1 = [cs[1][i] - cs[0][i] for i in range(3)]
                    e2 = [cs[2][i] - cs[0][i] for i in range(3)]
                    nrm = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
                    if nrm[axis] * sign < 0:
                        cs = [cs[0], cs[3], cs[2], cs[1]]
                    quads.append(Quad(cs, axis, sign, plane, u, v, p, q, w, h, covered))
    return quads


# ----------------------------------------------------------------------------- AO + atlas
def _ao_corner(occ: set[Cell], front: list[int], u: int, v: int, du: int, dv: int) -> int:
    s1 = list(front); s1[u] += du
    s2 = list(front); s2[v] += dv
    cc = list(front); cc[u] += du; cc[v] += dv
    a, b, c = tuple(s1) in occ, tuple(s2) in occ, tuple(cc) in occ
    if a and b:
        return 3
    return int(a) + int(b) + int(c)


def _hash01(cell: Cell, salt: str) -> float:
    h = hashlib.md5(f"{salt}{cell}".encode()).digest()
    return h[0] / 255.0


@dataclass
class Packed:
    quad: Quad
    part: str
    x: int
    y: int
    wpx: int
    hpx: int


def pack(rects: list[tuple[int, int]], pad: int) -> tuple[int, int, list[tuple[int, int]]]:
    """Shelf packer. Returns atlas (W, H) (powers of two) and top-left positions."""
    order = sorted(range(len(rects)), key=lambda i: (-rects[i][1], -rects[i][0]))
    area = sum((w + 2 * pad) * (h + 2 * pad) for w, h in rects)
    width = 64
    while width * width < area * 1.15 or width < max(w + 2 * pad for w, _ in rects):
        width *= 2
    while True:
        pos = [(0, 0)] * len(rects)
        x = y = shelf = 0
        for i in order:
            w, h = rects[i][0] + 2 * pad, rects[i][1] + 2 * pad
            if x + w > width:
                x, y, shelf = 0, y + shelf, 0
            pos[i] = (x, y)
            x += w
            shelf = max(shelf, h)
        height = y + shelf
        hpow = 64
        while hpow < height:
            hpow *= 2
        if hpow <= width * 2:
            return width, hpow, pos
        width *= 2


def page_name(base: str, page: int) -> str:
    """File name of atlas page `page` (1-based): atlas.png, atlas_p2.png, atlas_Golden_p3.png ..."""
    return f"{base}.png" if page == 1 else f"{base}_p{page}.png"


def pack_capped(rects: list[tuple[int, int]], pad: int, max_side: int):
    """The shelf packer of pack(), but the atlas may not exceed max_side x max_side.
    Returns (W, H, positions) or None when the rectangles do not fit."""
    if not rects:
        return 64, 64, []
    order = sorted(range(len(rects)), key=lambda i: (-rects[i][1], -rects[i][0]))
    area = sum((w + 2 * pad) * (h + 2 * pad) for w, h in rects)
    widest = max(w + 2 * pad for w, _ in rects)
    if widest > max_side:
        return None
    width = 64
    while width * width < area * 1.15 or width < widest:
        width *= 2
    while width <= max_side:
        pos = [(0, 0)] * len(rects)
        x = y = shelf = 0
        for i in order:
            w, h = rects[i][0] + 2 * pad, rects[i][1] + 2 * pad
            if x + w > width:
                x, y, shelf = 0, y + shelf, 0
            pos[i] = (x, y)
            x += w
            shelf = max(shelf, h)
        height = y + shelf
        hpow = 64
        while hpow < height:
            hpow *= 2
        if hpow <= max_side and (hpow <= width * 2 or width == max_side):
            return width, hpow, pos
        width *= 2
    return None


def _part_ppc(spec: dict, default: int) -> dict[str, int]:
    """pixelsPerCell per part: its own value, a mirrored part inherits its source's, else the spec's."""
    out: dict[str, int] = {}
    for p in spec["parts"]:
        inherited = out.get(p.get("mirrorOf", ""), default)
        out[p["name"]] = int(p.get("pixelsPerCell", inherited))
    return out


def _group_pages(meshed: list, part_ppc: dict[str, int], pad: int, max_side: int,
                 own: frozenset[str] | set[str] = frozenset()) -> list[list[str]]:
    """First-fit decreasing: parts (largest texel area first) go onto the first page they fit on.
    Inside a page the spec order is kept (a change in one part moves as little as possible).
    Parts in `own` (spec "ownPage": true) get a page of their own each, after the other pages in spec order; the
    other parts are grouped exactly as without them."""
    rects_of = {p.name: [(q.w * part_ppc[p.name], q.h * part_ppc[p.name]) for q in qs] for p, qs in meshed}
    spec_order = [p.name for p, _ in meshed]

    def area(n: str) -> int:
        return sum((w + 2 * pad) * (h + 2 * pad) for w, h in rects_of[n])

    pages: list[list[str]] = []
    for n in sorted(spec_order, key=lambda m: -area(m)):
        if pack_capped(rects_of[n], pad, max_side) is None:
            quads = next(qs for p, qs in meshed if p.name == n)
            fits = next((k for k in range(part_ppc[n], 0, -1)
                         if pack_capped([(q.w * k, q.h * k) for q in quads], pad, max_side) is not None), 0)
            fix = (f"give it \"pixelsPerCell\": {fits} in the spec (or split the part)" if fits
                   else "split the part (it does not fit even at 1 pixel per cell)")
            raise ValueError(f"part {n} does not fit one {max_side}x{max_side} atlas at pixelsPerCell "
                             f"{part_ppc[n]}: {fix}")
        if n in own:
            continue
        for page in pages:
            if pack_capped([r for m in page + [n] for r in rects_of[m]], pad, max_side) is not None:
                page.append(n)
                break
        else:
            pages.append([n])
    return [[m for m in spec_order if m in page] for page in pages] + [[m] for m in spec_order if m in own]


def _remove_stale_pages(out_dir: Path, pages: int):
    """A rebuild with fewer pages (an unpaged build has 1) would leave atlas*_p<k>.png of the old build behind:
    remove k > pages for every family (atlas, atlas_keep, atlas_skin, atlas_Golden / Crystal / Tint / Spectral /
    Fossil, atlas_emit ...)."""
    for f in out_dir.glob("atlas*_p*.png"):
        m = re.fullmatch(r"atlas.*_p(\d+)\.png", f.name)
        if m and int(m.group(1)) > pages:
            f.unlink()


def _remove_skin_outputs(out_dir: Path):
    """A spec without "fossilSkin": skin masks of an older build would still make mutations.py write a Fossil
    variant, and its Fossil atlases no longer match the model: remove atlas_skin*.png and atlas_Fossil*.png."""
    for f in out_dir.glob("atlas_*.png"):
        if re.fullmatch(r"atlas_(skin|Fossil)(_p\d+)?\.png", f.name):
            f.unlink()


EXPR_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]*")  # becomes part of file names and Roblox attributes: no "_"
FACE_FILE = re.compile(r"face_([A-Za-z][A-Za-z0-9]*)(?:_(keep|skin|Golden|Crystal|Fossil|Spectral|Tint))?\.png")


def face_name(name: str, variant: str = "") -> str:
    """File name of an expression texture: face_Blink.png, face_Blink_keep.png, face_Blink_Golden.png ..."""
    return f"face_{name}.png" if not variant else f"face_{name}_{variant}.png"


def _remove_stale_faces(out_dir: Path, names: set[str], skin: bool):
    """A rebuild that dropped an expression (or all of them, or "fossilSkin") would leave its face_<Name>*.png
    (masks and mutation variants too) behind: remove them. A folder without face files is not touched."""
    for f in out_dir.glob("face_*.png"):
        m = FACE_FILE.fullmatch(f.name)
        if m and (m.group(1) not in names or (not skin and m.group(2) in ("skin", "Fossil"))):
            f.unlink()


def _expression_cells(spec: dict, parts: list[Part], palette: dict, paged: bool) -> tuple[str, str, dict]:
    """Validates spec "expressions" and voxelizes every set: (part, default, {name: cells}). Each set = the part's own
    shapes + the set's paint shapes; a set may only recolour the part's cells (ValueError otherwise)."""
    e = spec["expressions"]
    if not isinstance(e, dict):
        raise ValueError('expressions: want {"part": ..., "default": ..., "sets": {name: [shapes]}}')
    part, default, sets = e.get("part"), e.get("default"), e.get("sets", {})
    pspec = next((p for p in spec["parts"] if p.get("name") == part), None)
    if pspec is None:
        raise ValueError(f"expressions: part {part!r} is not a part of the spec")
    if not pspec.get("ownPage"):
        raise ValueError(f'expressions: part {part} needs "ownPage": true (its own atlas page is the expression '
                         "texture)")
    if not paged:
        raise ValueError('expressions need atlas pages: set "maxAtlas" in the spec ("ownPage" works only with pages)')
    if "mirrorOf" in pspec:
        raise ValueError(f"expressions: part {part} must have its own shapes, not mirrorOf")
    if not isinstance(default, str) or not EXPR_NAME.fullmatch(default):
        raise ValueError(f"expressions: default {default!r} must be a name of letters and digits (e.g. Neutral)")
    if not isinstance(sets, dict):
        raise ValueError("expressions: sets must be {name: [shapes]}")
    seen = {default.lower(): default}
    base = next(p for p in parts if p.name == part).cells
    out: dict[str, dict[Cell, str]] = {}
    for name, shapes in sets.items():
        if not EXPR_NAME.fullmatch(name):
            raise ValueError(f"expressions: set name {name!r} must be letters and digits only (it becomes a file name "
                             "and a Roblox attribute)")
        if name.lower() in seen:
            raise ValueError(f"expressions: set {name} clashes with {seen[name.lower()]} (names must differ, also in "
                             "upper / lower case: the file names would collide)")
        seen[name.lower()] = name
        if not isinstance(shapes, list):
            raise ValueError(f"expressions: set {name} must be a list of shapes")
        for i, sh in enumerate(shapes):
            if not isinstance(sh, dict) or sh.get("op") != "paint":
                raise ValueError(f'expressions.sets.{name}[{i}]: "op" must be "paint" (an expression only recolours '
                                 "the part's cells)")
            if sh.get("color") not in palette:
                raise ValueError(f"expressions.sets.{name}[{i}]: unknown palette colour {sh.get('color')!r}")
        cells = voxelize_part(list(pspec["shapes"]) + shapes)
        if set(cells) != set(base):
            raise ValueError(f"expressions.sets.{name}: the cells of {part} changed ({len(set(cells) - set(base))} "
                             f"added, {len(set(base) - set(cells))} removed); an expression may only recolour cells")
        out[name] = cells
    return part, default, out


# ----------------------------------------------------------------------------- props ("kind": "prop")
PROP_ATLAS = 1024              # Roblox shrinks every mesh texture above 1024 x 1024 [Measured, Catching Animals]
PROP_MAX_PAGES = 4             # opaque pages (= opaque MeshParts); more fails: split the prop or raise the grid
PROP_PPC = (12, 11, 10, 9, 8)  # pixelsPerCell tried in this order
PROP_CELLS = (32, 96)          # longest side in cells; aim 40-80 (Catching Animals animals: 50-80)
PROP_AIM = 60                  # cells the suggested grid aims at
PROP_LIMITS = {"tris": 8000, "parts": 40}  # check() defaults for props (voxel style budget)
PROP_GLASS_DEFAULT = 0.4
PROP_GLASS_RANGE = (0.2, 0.7)  # glass transparency allowed (design 2026-12-12 §3)
PROP_FORBIDDEN = ("expressions", "mutationKeep", "fossilSkin", "clips", "mutations")
PROP_REQUIRED = ("sizeStuds", "class", "collision")
PROP_SIZE_TOL = 0.05


def prop_roles(spec: dict) -> dict[str, str]:
    """Part -> "opaque" | "glass" | "neon" ("glass": true / "neon": true; a mirrorOf part inherits its source's)."""
    by_name = {p["name"]: p for p in spec["parts"]}
    roles: dict[str, str] = {}
    for p in spec["parts"]:
        flags = {**by_name.get(p.get("mirrorOf", ""), {}), **p}
        glass, neon = bool(flags.get("glass")), bool(flags.get("neon"))
        if glass and neon:
            raise ValueError(f"part {p['name']}: glass and neon at once; pick one")
        roles[p["name"]] = "glass" if glass else "neon" if neon else "opaque"
    return roles


class PropFit(ValueError):
    """The prop's texels do not fit its pages at one pixelsPerCell (prop_layout then tries a smaller one)."""


def prop_block_problems(block: dict) -> list[str]:
    """One actionable line per bad value in the spec's "prop" block (sizeStuds, glass.transparency, fx shape)."""
    out = []
    size = block.get("sizeStuds")
    if isinstance(size, bool) or not isinstance(size, (int, float)) or not size > 0:
        out.append(f"prop.sizeStuds must be a number > 0 (studs of the longest side, from the approved brief), "
                   f"got {size!r}")
    glass = block.get("glass")
    if glass is not None:
        t = glass.get("transparency", PROP_GLASS_DEFAULT) if isinstance(glass, dict) else None
        lo, hi = PROP_GLASS_RANGE
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not lo <= t <= hi:
            out.append(f'prop.glass must be {{"transparency": {lo}–{hi}}} (0.4 if unsure), got {glass!r}')
    fx = block.get("fx")
    if fx is not None and not (isinstance(fx, list) and all(isinstance(e, dict) for e in fx)):
        out.append(f"prop.fx must be a list of effect objects (fields: packs/animal/06 VFX/Effect kinds.md; "
                   f"the gate checks them), got {fx!r}")
    return out


def prop_spec(spec: dict) -> dict:
    """kind "prop": refuse rig keys, fill parent Root / pivot 0, force maxAtlas 1024, check the "prop" block."""
    bad = [k for k in PROP_FORBIDDEN if k in spec]
    if bad:
        raise ValueError(f"kind prop: remove {', '.join(bad)} (props have no rig, clips, mutations or expressions)")
    if spec.get("maxAtlas", PROP_ATLAS) != PROP_ATLAS:
        raise ValueError(f"kind prop: maxAtlas is always {PROP_ATLAS} (Roblox shrinks bigger textures); remove it")
    block = spec.get("prop")
    if not isinstance(block, dict):
        raise ValueError('kind prop needs "prop": {"sizeStuds", "class", "collision"} (from the approved brief)')
    missing = [k for k in PROP_REQUIRED if k not in block]
    if missing:
        raise ValueError(f"prop: missing {', '.join(missing)}")
    problems = prop_block_problems(block)
    if problems:
        raise ValueError("; ".join(problems))
    parts = []
    for p in spec["parts"]:
        if p.get("ownPage"):
            raise ValueError(f"part {p['name']}: ownPage is for animal faces; props group pages by role")
        q = dict(p)
        if "mirrorOf" not in q:
            q.setdefault("parent", "Root")
            q.setdefault("pivot", [0, 0, 0])
        parts.append(q)
    out = dict(spec, parts=parts, maxAtlas=PROP_ATLAS)
    if "opaque" not in prop_roles(out).values():
        raise ValueError("kind prop: at least one part must be opaque (neither glass nor neon)")
    return out


def prop_grid_problem(parts: list[Part], grid: float) -> str | None:
    """None when the longest side is 32-96 cells, else one line with the grid that gives ~60 cells."""
    cells = [c for p in parts for c in p.cells]
    if not cells:
        return "kind prop: the parts have no cells"
    longest = max(max(c[a] for c in cells) - min(c[a] for c in cells) + 1 for a in range(3))
    lo, hi = PROP_CELLS
    if lo <= longest <= hi:
        return None
    studs = longest * grid
    return (f"prop is {longest} cells long at grid {grid} ({studs:.2f} studs); allowed {lo}–{hi} cells "
            f"(aim 40–80): use \"grid\": {round(studs / PROP_AIM, 3)} and redraw the shapes in spec_gen.py")


def _prop_groups(meshed: list, roles: dict[str, str], part_ppc: dict[str, int], pad: int,
                 ppc: int) -> tuple[list[list[str]], list[str]]:
    """Pages at one pixelsPerCell: opaque parts first-fit onto <= 4 pages, then one glass page, one neon page.
    Raises PropFit when they do not fit."""
    try:
        groups = _group_pages([m for m in meshed if roles[m[0].name] == "opaque"], part_ppc, pad, PROP_ATLAS)
    except ValueError as e:  # a part does not fit one page at this pixelsPerCell
        raise PropFit(str(e)) from None
    if len(groups) > PROP_MAX_PAGES:
        raise PropFit(f"prop needs {len(groups)} atlas pages of {PROP_ATLAS} at pixelsPerCell {ppc} "
                      f"(max {PROP_MAX_PAGES}): split the prop or raise the grid")
    page_roles = ["opaque"] * len(groups)
    for role in ("glass", "neon"):
        names = [p.name for p, _ in meshed if roles[p.name] == role]
        if not names:
            continue
        quads = [(p.name, q) for p, qs in meshed if p.name in names for q in qs]
        if pack_capped([(q.w * part_ppc[n], q.h * part_ppc[n]) for n, q in quads], pad, PROP_ATLAS) is None:
            top = max(part_ppc[n] for n in names)
            fits = next((k for k in range(top - 1, 0, -1)
                         if pack_capped([(q.w * k, q.h * k) for _, q in quads], pad, PROP_ATLAS) is not None), 0)
            fix = (f'give each of them "pixelsPerCell": {fits} in the spec (or split them / raise the grid)' if fits
                   else "split them (they do not fit even at 1 pixel per cell)")
            raise PropFit(f"the {role} parts ({', '.join(names)}) do not fit one {PROP_ATLAS} page at "
                          f"pixelsPerCell {ppc}: {fix}")
        groups.append(names)
        page_roles.append(role)
    return groups, page_roles


def prop_layout(spec: dict) -> tuple[int, list[list[str]], list[str]]:
    """(pixelsPerCell, page groups, page roles): the largest of 12 -> 8 (from the spec's value down) that fits.
    Only fit problems (PropFit) step pixelsPerCell down; any other spec error surfaces as itself."""
    parts = load_parts(spec)
    roles = prop_roles(spec)
    pad = int(spec.get("padding", 2))
    meshed = [(p, greedy_mesh(set(p.cells))) for p in parts]  # meshing does not depend on pixelsPerCell
    start = int(spec.get("pixelsPerCell", PROP_PPC[0]))
    tries = [k for k in PROP_PPC if k <= start] or [start]
    err: PropFit | None = None
    for k in tries:
        try:
            groups, page_roles = _prop_groups(meshed, roles, _part_ppc(spec, k), pad, k)
            return k, groups, page_roles
        except PropFit as e:
            err = e
    raise PropFit(f"{err} (props tried pixelsPerCell {tries[0]} -> {tries[-1]})")


def prop_objects(rig: dict) -> list[dict]:
    """The prop's objects, one per atlas page: <Id> / <Id>_P<k> (opaque), <Id>_Glass, <Id>_Neon."""
    out, opaque = [], 0
    for k, page in enumerate(rig["atlases"], start=1):
        role = page["role"]
        if role == "opaque":
            opaque += 1
            name = rig["id"] if opaque == 1 else f"{rig['id']}_P{opaque}"
        else:
            name = f"{rig['id']}_{role.capitalize()}"
        out.append({"name": name, "page": k, "role": role, "parts": list(page["parts"])})
    return out


def prop_asset_fields(spec: dict, rig: dict) -> dict:
    """The asset.json keys a voxel prop build owns (the gate reads them)."""
    block = spec["prop"]
    problems = prop_block_problems(block)
    if problems:
        raise ValueError("; ".join(problems))
    fields = {"name": rig["id"], "sizeStuds": float(block["sizeStuds"]), "class": block["class"],
              "collision": block["collision"], "model": "model.blend"}
    if block.get("symmetric") is not None:
        fields["symmetric"] = block["symmetric"]
    if any(o["role"] == "glass" for o in rig["objects"]):
        fields["glass"] = {"transparency": float((block.get("glass") or {}).get("transparency",
                                                                                PROP_GLASS_DEFAULT))}
    if block.get("light") is not None:
        fields["light"] = dict(block["light"])
    if block.get("fx") is not None:
        fields["fx"] = [dict(e) for e in block["fx"]]
    return fields


def write_prop_asset(out_dir: Path, spec: dict, rig: dict) -> list[str]:
    """Merge prop_asset_fields into <out_dir>/asset.json (keeps pack / style / slug; drops a stale glass / light / fx).
    Returns warnings (built size vs prop.sizeStuds)."""
    f = out_dir / "asset.json"
    meta = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    if not isinstance(meta, dict):
        raise ValueError(f"{f}: must hold a JSON object")
    meta = {k: v for k, v in meta.items() if k not in ("glass", "light", "fx")}
    meta.update(prop_asset_fields(spec, rig))
    f.write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    built, want = max(rig["root"]["size"]), meta["sizeStuds"]
    if abs(built - want) > want * PROP_SIZE_TOL:
        return [f"SIZE WARNING: built {built:.2f} studs, prop.sizeStuds {want:.2f} (±5 %): change the grid "
                f"({rig['grid']} -> {want / built * rig['grid']:.4f}) or the shapes"]
    return []


def build(spec: dict) -> dict:
    prop = spec.get("kind") == "prop"
    roles: dict[str, str] = {}
    if prop:  # props: defaults, grid check and page layout before anything is painted
        spec = prop_spec(spec)
        problem = prop_grid_problem(load_parts(spec), float(spec.get("grid", 0.25)))
        if problem:
            raise ValueError(problem)
        prop_ppc, prop_groups, page_roles = prop_layout(spec)
        spec = dict(spec, pixelsPerCell=prop_ppc)
        roles = prop_roles(spec)
    grid = float(spec.get("grid", 0.25))
    ppc = int(spec.get("pixelsPerCell", 8))
    pad = int(spec.get("padding", 2))
    max_atlas = spec.get("maxAtlas")  # None = one atlas of any size (the behaviour before atlas pages)
    paged = max_atlas is not None
    sh = spec.get("shading", {})
    ao_curve = sh.get("ao", [1.0, 0.9, 0.8, 0.7])
    cell_edge = float(sh.get("cellEdge", 0.06))
    jitter = float(sh.get("jitter", 0.025))
    top_light = float(sh.get("topLight", 0.04))
    palette = {k: tuple(v) for k, v in spec["palette"].items()}

    parts = load_parts(spec)
    part_ppc = _part_ppc(spec, ppc)
    # "overlay": true marks accessory parts the game shows/hides (GuardDog skins): they take AO from the
    # base model but cast none on it, so the fur under a hidden accessory is not left with a baked shadow
    overlay = {p["name"] for p in spec["parts"] if p.get("overlay")}
    overlay |= {n for n, r in roles.items() if r == "glass"}  # props: glass is see-through, it casts no AO
    # props: neon glows: no AO, cell edge or top light (the colour jitter stays)
    flat_parts = {n for n, r in roles.items() if r == "neon"}
    occ_all: set[Cell] = set()
    for p in parts:
        if p.name not in overlay:
            occ_all |= set(p.cells)
    occ_of = {p.name: (occ_all | set(p.cells)) if p.name in overlay else occ_all for p in parts}
    colour_of: dict[Cell, str] = {}
    for p in parts:
        colour_of.update(p.cells)
    cells_of = {p.name: p.cells for p in parts}

    # keep mask: texels of palette colours that mutations must not recolour (eyes by default)
    keep_names = set(spec.get("mutationKeep", [k for k in palette
                                               if any(t in k.lower() for t in ("eye", "pupil", "iris"))]))
    # skin mask ("Fossil" stone-skin mutation, tools/voxel/mutations.py): texels of the palette colours listed
    # in spec "fossilSkin" (hide / scales / fur / feathers) turn to stone, everything else to pale bone
    skin_names = set(spec.get("fossilSkin", []))
    unknown = skin_names - set(palette)
    if unknown:
        raise ValueError(f"fossilSkin: unknown palette colours {sorted(unknown)}")

    # face expressions (optional): validated and voxelized before anything is painted
    expr = _expression_cells(spec, parts, palette, paged) if spec.get("expressions") is not None else None
    own_page = {p["name"] for p in spec["parts"] if p.get("ownPage")} if paged else set()

    # mesh every part, then group the parts onto atlas pages
    meshed: list[tuple[Part, list[Quad]]] = [(p, greedy_mesh(set(p.cells))) for p in parts]
    if prop:
        groups = prop_groups
    else:
        groups = (_group_pages(meshed, part_ppc, pad, int(max_atlas), own_page) if paged
                  else [[p.name for p in parts]])
    page_of = {n: i + 1 for i, g in enumerate(groups) for n in g}

    part_meshes: dict[str, dict] = {p.name: {"name": p.name, "verts": [], "faces": [], "uvs": []} for p in parts}
    if paged:
        for p in parts:
            part_meshes[p.name]["atlas"] = page_of[p.name]

    def paint_quad(px, mpx, spx, pname: str, q: Quad, rx: int, ry: int, part_cells: dict[Cell, str]):
        """Texels of one quad at (rx, ry) (colour with baked AO, keep and skin masks) and its bled padding."""
        pc = part_ppc[pname]
        # paint every covered cell block
        for cell in q.cells:
            cname = part_cells.get(cell, colour_of.get(cell))
            colour = palette[cname]
            keep = 255 if cname in keep_names else 0
            skin = 255 if cname in skin_names else 0
            front = list(cell)
            front[q.axis] += q.sign
            flat = pname in flat_parts
            ao = {}
            for du in (-1, 1):
                for dv in (-1, 1):
                    ao[(du, dv)] = 1.0 if flat else ao_curve[_ao_corner(occ_of[pname], front, q.u, q.v, du, dv)]
            jit = 1.0 + (_hash01(cell, pname) * 2 - 1) * jitter
            lit = 1.0 + (top_light if (q.axis == 1 and q.sign > 0 and not flat) else 0.0)
            bx = rx + (cell[q.u] - q.p0) * pc
            by = ry + (cell[q.v] - q.q0) * pc
            for jy in range(pc):
                fy = (jy + 0.5) / pc
                for jx in range(pc):
                    fx = (jx + 0.5) / pc
                    a = (ao[(-1, -1)] * (1 - fx) * (1 - fy) + ao[(1, -1)] * fx * (1 - fy)
                         + ao[(-1, 1)] * (1 - fx) * fy + ao[(1, 1)] * fx * fy)
                    edge = (1 - cell_edge) if (not flat and (jx == 0 or jy == 0 or jx == pc - 1
                                                             or jy == pc - 1)) else 1.0
                    k = a * edge * jit * lit
                    px[bx + jx, by + jy] = (
                        max(0, min(255, round(colour[0] * k))),
                        max(0, min(255, round(colour[1] * k))),
                        max(0, min(255, round(colour[2] * k))),
                        255,
                    )
                    mpx[bx + jx, by + jy] = keep
                    spx[bx + jx, by + jy] = skin
        # bleed the padding (edge extension)
        wpx, hpx = q.w * pc, q.h * pc
        for yy in range(-pad, hpx + pad):
            for xx in range(-pad, wpx + pad):
                if 0 <= xx < wpx and 0 <= yy < hpx:
                    continue
                sx = min(max(xx, 0), wpx - 1)
                sy = min(max(yy, 0), hpx - 1)
                px[rx + xx, ry + yy] = px[rx + sx, ry + sy]
                mpx[rx + xx, ry + yy] = mpx[rx + sx, ry + sy]
                spx[rx + xx, ry + yy] = spx[rx + sx, ry + sy]

    pages = []
    for names in groups:
        quads = [(p.name, q) for p, qs in meshed if p.name in names for q in qs]
        rects = [(q.w * part_ppc[n], q.h * part_ppc[n]) for n, q in quads]
        W, H, positions = pack_capped(rects, pad, int(max_atlas)) if paged else pack(rects, pad)
        atlas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        px = atlas.load()
        mask = Image.new("L", (W, H), 0)
        mpx = mask.load()
        skin_mask = Image.new("L", (W, H), 0)
        spx = skin_mask.load()
        placed = []

        for (pname, q), (ax, ay) in zip(quads, positions):
            pc = part_ppc[pname]
            rx, ry = ax + pad, ay + pad
            paint_quad(px, mpx, spx, pname, q, rx, ry, cells_of[pname])
            placed.append((pname, q, rx, ry))
            # geometry + UVs
            m = part_meshes[pname]
            base = len(m["verts"])
            face_uvs = []
            for c in q.corners:
                m["verts"].append([round(c[0] * grid, 5), round(c[1] * grid, 5), round(c[2] * grid, 5)])
                pu = (c[q.u] - q.p0) * pc
                pv = (c[q.v] - q.q0) * pc
                face_uvs.append([(rx + pu) / W, 1.0 - (ry + pv) / H])
            m["faces"].append([base, base + 1, base + 2, base + 3])
            m["uvs"].append(face_uvs)
        pages.append({"atlas": atlas, "keep": mask, "skin": skin_mask if skin_names else None,
                      "width": W, "height": H, "parts": names, "_skin": skin_mask, "_placed": placed})

    # face expressions: every set re-renders only the expression part's texels on a copy of its page
    faces = []
    if expr is not None:
        epart, _, sets = expr
        page = pages[page_of[epart] - 1]
        for name, cells in sets.items():
            atlas, keep_im, skin_im = page["atlas"].copy(), page["keep"].copy(), page["_skin"].copy()
            px, mpx, spx = atlas.load(), keep_im.load(), skin_im.load()
            for pname, q, rx, ry in page["_placed"]:
                if pname == epart:
                    paint_quad(px, mpx, spx, pname, q, rx, ry, cells)
            faces.append({"name": name, "atlas": atlas, "keep": keep_im, "skin": skin_im if skin_names else None})

    # rig.json
    rig_parts = {}
    for p in parts:
        xs = [c[0] for c in p.cells]; ys = [c[1] for c in p.cells]; zs = [c[2] for c in p.cells]
        mn = [min(xs) * grid, min(ys) * grid, min(zs) * grid]
        mx = [(max(xs) + 1) * grid, (max(ys) + 1) * grid, (max(zs) + 1) * grid]
        rig_parts[p.name] = {
            "parent": p.parent,
            "pivot": [round(v * grid, 5) for v in p.pivot],
            "min": [round(v, 5) for v in mn],
            "max": [round(v, 5) for v in mx],
            "center": [round((a + b) / 2, 5) for a, b in zip(mn, mx)],
            "size": [round(b - a, 5) for a, b in zip(mn, mx)],
            "voxels": len(p.cells),
            "tris": 2 * len(part_meshes[p.name]["faces"]),
        }
        if paged:
            rig_parts[p.name]["atlas"] = page_of[p.name]
            if part_ppc[p.name] != ppc:
                rig_parts[p.name]["pixelsPerCell"] = part_ppc[p.name]
    allx = [r["min"][0] for r in rig_parts.values()] + [r["max"][0] for r in rig_parts.values()]
    ally = [r["min"][1] for r in rig_parts.values()] + [r["max"][1] for r in rig_parts.values()]
    allz = [r["min"][2] for r in rig_parts.values()] + [r["max"][2] for r in rig_parts.values()]
    mn = [min(allx), min(ally), min(allz)]
    mx = [max(allx), max(ally), max(allz)]
    first = pages[0]
    rig = {
        "id": spec["id"],
        "grid": grid,
        "facing": "-Z",
        "root": {
            "name": "Root",
            "center": [round((a + b) / 2, 5) for a, b in zip(mn, mx)],
            "size": [round(b - a, 5) for a, b in zip(mn, mx)],
        },
        "order": [p.name for p in parts],
        "parts": rig_parts,
        "atlas": {"width": first["width"], "height": first["height"], "pixelsPerCell": ppc},
        "tris": sum(r["tris"] for r in rig_parts.values()),
    }
    if paged:
        rig["maxAtlas"] = int(max_atlas)
        rig["atlases"] = [{"file": page_name("atlas", i + 1), "width": pg["width"], "height": pg["height"],
                           "parts": pg["parts"]} for i, pg in enumerate(pages)]
    if expr is not None:
        epart, edefault, sets = expr
        rig["expressions"] = {"part": epart, "page": page_of[epart], "default": edefault,
                              "names": [edefault] + list(sets), "files": {n: face_name(n) for n in sets}}
    if prop:
        rig["kind"] = "prop"
        for entry, role in zip(rig["atlases"], page_roles):
            entry["role"] = role
        for n, r in roles.items():
            rig["parts"][n]["role"] = r
        rig["objects"] = prop_objects(rig)
    return {"mesh": {"id": spec["id"], "parts": list(part_meshes.values())}, "atlas": first["atlas"], "rig": rig,
            "keep": first["keep"], "skin": first["skin"], "pages": pages, "faces": faces}


def check(spec: dict, rig: dict) -> list[str]:
    """Quality gate numbers that do not need a render."""
    issues = []
    limits = spec.get("limits", {})
    prop = rig.get("kind") == "prop"
    max_tris = limits.get("tris", PROP_LIMITS["tris"] if prop else 5000)
    max_parts = limits.get("parts", PROP_LIMITS["parts"] if prop else 12)
    if rig["tris"] > max_tris:
        issues.append(f"too many triangles: {rig['tris']} > {max_tris}")
    if len(rig["parts"]) > max_parts:
        issues.append(f"too many parts: {len(rig['parts'])} > {max_parts}")
    names = set(rig["parts"]) | {"Root"}
    for n, r in rig["parts"].items():
        if r["parent"] not in names:
            issues.append(f"{n}: unknown parent {r['parent']}")
    # symmetry: compare left/right pairs and self-symmetric parts
    asym = set(spec.get("asymmetric", []))
    for n, r in rig["parts"].items():
        if n in asym:
            continue
        if n.endswith("L") and n[:-1] + "R" in rig["parts"]:
            o = rig["parts"][n[:-1] + "R"]
            if abs(r["voxels"] - o["voxels"]) > 0:
                issues.append(f"asymmetric pair {n}/{n[:-1]}R: {r['voxels']} vs {o['voxels']} voxels")
    return issues


def write_outputs(spec_path: Path, out_dir: Path) -> dict:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    res = build(spec)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "mesh.json").write_text(json.dumps(res["mesh"], separators=(",", ":")), encoding="utf-8")
    for i, page in enumerate(res["pages"], start=1):
        page["atlas"].save(out_dir / page_name("atlas", i))
        page["keep"].save(out_dir / page_name("atlas_keep", i))
        if page["skin"] is not None:
            page["skin"].save(out_dir / page_name("atlas_skin", i))
    _remove_stale_pages(out_dir, len(res["pages"]))  # also unpaged: a spec that dropped "maxAtlas" keeps page 1
    if res["skin"] is None:
        _remove_skin_outputs(out_dir)
    for face in res["faces"]:
        face["atlas"].save(out_dir / face_name(face["name"]))
        face["keep"].save(out_dir / face_name(face["name"], "keep"))
        if face["skin"] is not None:
            face["skin"].save(out_dir / face_name(face["name"], "skin"))
    _remove_stale_faces(out_dir, {face["name"] for face in res["faces"]}, res["skin"] is not None)
    (out_dir / "rig.json").write_text(json.dumps(res["rig"], indent=2), encoding="utf-8")
    issues = check(spec, res["rig"])
    warnings = write_prop_asset(out_dir, spec, res["rig"]) if res["rig"].get("kind") == "prop" else []
    return {"rig": res["rig"], "issues": issues, "warnings": warnings}
