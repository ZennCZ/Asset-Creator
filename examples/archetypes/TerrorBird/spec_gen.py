#!/usr/bin/env python3
"""Axebeak Terror Bird spec generator -> spec.json (vault archetype: bird).

    copy this folder to assets/animals/TerrorBird/, then
    python3 "assets/animals/TerrorBird/spec_gen.py" && python3 tools/voxel/build.py "assets/animals/TerrorBird/spec.json"

Cells: x = right (L parts at -X), y = up, z = back; the bird faces -Z; origin = bottom centre (feet on y = 0).
Every part is built as {cell: colour} and emitted as merged boxes (greedy meshing ignores colour, so the painted
feather pattern costs no triangles). Shapes on the +X side are mirrored to -X (x -> -x-1): exactly symmetric.

Rig (bird, sheet assembly key ROOT -> BODY -> NECK -> HEAD -> AXE BEAK UPPER / BEAK LOWER / RED CREST;
BODY -> WING L/R, LEG L/R, TAIL FEATHERS): Root -> Body (pivot on the hip axis) -> Neck -> Head (skull + the
bone axe beak) -> Jaw (lower beak), Crest (red mohawk, decorative), Eyes (glowing cells only = Neon candidate);
Body -> WingL / WingR (tiny clawed wings), LegL / LegR (whole leg + foot, pivot at the hip on the Body pivot
axis), Tail1 (tail feather fan).
Triangle economy: feathers are flat pointed blades drawn in the side plane (z, y) and extruded over an x slab,
so only their outline steps; the feather shingles on the body core are painted (zig-zag rows with tar tips).
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2] if (HERE.parents[2] / "tools" / "voxel").is_dir() else Path.cwd()
sys.path.insert(0, str(ROOT / "tools" / "voxel"))
import voxlib  # noqa: E402

GRID = 0.1  # ~66 cells long -> ~6.6 studs at model scale (the game scales the largest dimension to 26 studs)

# sheet MATERIAL COLORS: #5A3A26 feathers, #3A2416 feathers shadow, #7F5638 feathers light, #EFE6D0 bone beak,
# #3A3A42 beak edge + talons, #D8322E red crest, #E0A82E scaly legs, #FFE03D glowing eyes (3 tones each).
# The tar-black feather tips and the black crest tips are separate names (hide); the iron edge / talons are not.
PALETTE = {
    "feather": [90, 58, 38], "featherDark": [58, 36, 22], "featherLight": [127, 86, 56],
    "tarTip": [50, 43, 52], "tarTipDark": [32, 27, 34],
    "throat": [226, 204, 166], "throatDark": [192, 168, 128], "throatLight": [240, 226, 198],
    "bone": [239, 230, 208], "boneDark": [204, 191, 162], "boneLight": [252, 248, 236],
    "iron": [58, 58, 66], "ironDark": [36, 36, 42], "ironLight": [100, 100, 112],
    "crest": [216, 50, 46], "crestDark": [156, 28, 30], "crestLight": [242, 94, 74], "crestTip": [44, 32, 38],
    "leg": [224, 168, 46], "legDark": [178, 122, 28], "legLight": [246, 202, 92],
    "eye": [255, 224, 61], "eyeCore": [255, 251, 200], "eyeDark": [34, 20, 14],
    "mouth": [112, 30, 40], "mouthDark": [60, 16, 24], "tongue": [170, 60, 74],
}
# hide = feathers (+ shadow / light, tar tips), the cream throat skin, the red crest feathers, the scaly legs
FOSSIL_SKIN = ["feather", "featherDark", "featherLight", "tarTip", "tarTipDark", "throat", "throatDark",
               "throatLight", "crest", "crestDark", "crestLight", "crestTip", "leg", "legDark", "legLight"]
# keep their colour in every mutation: glowing eyes (+ the dark socket that frames them) and the mouth inside
KEEP = ["eye", "eyeCore", "eyeDark", "mouth", "mouthDark", "tongue"]


# ----------------------------------------------------------------------------- helpers
def sc(shape: dict) -> set:
    return set(voxlib._shape_cells(shape))


def box(x0, y0, z0, x1, y1, z1):
    return sc({"box": [x0, y0, z0, x1, y1, z1]})


def rbox(x0, y0, z0, x1, y1, z1, cut=1, axes="xyz"):
    return sc({"rbox": [x0, y0, z0, x1, y1, z1], "cut": cut, "axes": axes})


def mx(i: int) -> int:
    return i if i >= 0 else -i - 1


def mir(cells):
    return {(-x - 1, y, z) for (x, y, z) in cells}


def hsh(*a) -> float:
    return hashlib.md5(repr(a).encode()).digest()[0] / 255.0


class Part:
    def __init__(self):
        self.c: dict = {}

    def add(self, cells, col, sym=False):
        for k in cells:
            self.c[k] = col
        if sym:
            for k in mir(cells):
                self.c[k] = col

    def paint(self, cells, col, sym=False):
        cs = set(cells) | (mir(cells) if sym else set())
        for k in cs:
            if k in self.c:
                self.c[k] = col

    def erase(self, cells, sym=False):
        cs = set(cells) | (mir(cells) if sym else set())
        for k in cs:
            self.c.pop(k, None)

    def mirrored(self) -> "Part":
        P = Part()
        P.c = {(-x - 1, y, z): col for (x, y, z), col in self.c.items()}
        return P

    def symmetrize(self):
        """Copy the +X half (x >= 0) onto -X exactly."""
        self.c = {k: v for k, v in self.c.items() if k[0] >= 0}
        self.c.update({(-x - 1, y, z): v for (x, y, z), v in list(self.c.items())})

    def emit(self) -> list:
        """Merge cells into boxes: x-runs per (y, z, colour), then stack identical runs along y."""
        rows: dict = {}
        for (x, y, z), col in self.c.items():
            rows.setdefault((y, z, col), []).append(x)
        runs = []
        for (y, z, col), xs in rows.items():
            xs.sort()
            s = p = xs[0]
            for x in xs[1:] + [None]:
                if x is not None and x == p + 1:
                    p = x
                    continue
                runs.append((s, p + 1, y, z, col))
                if x is not None:
                    s = p = x
        runs.sort(key=lambda r: (r[0], r[1], r[3], r[4], r[2]))
        out = []
        i = 0
        while i < len(runs):
            x0, x1, y, z, col = runs[i]
            y1 = y + 1
            j = i + 1
            while j < len(runs) and runs[j][:2] == (x0, x1) and runs[j][3:] == (z, col) and runs[j][2] == y1:
                y1 += 1
                j += 1
            out.append({"box": [x0, y, z, x1, y1, z + 1], "color": col})
            i = j
        return out


def poly_in(pts, u, v):
    """Point-in-polygon for the cell centre (u + 0.5, v + 0.5); pts = [(u, v), ...]."""
    pu, pv = u + 0.5, v + 0.5
    inside = False
    n = len(pts)
    for i in range(n):
        u1, v1 = pts[i]
        u2, v2 = pts[(i + 1) % n]
        if (v1 > pv) != (v2 > pv):
            uc = u1 + (pv - v1) * (u2 - u1) / (v2 - v1)
            if pu < uc:
                inside = not inside
    return inside


def blade2d(root, tip, w0, wexp=0.85, wtip=0.5):
    """Pointed feather blade in a 2D plane from root to tip, half-width w0 at the root.
    Returns {(u, v): (t, lateral / width)}."""
    du, dv = tip[0] - root[0], tip[1] - root[1]
    L = math.hypot(du, dv)
    uu, uv = du / L, dv / L
    out = {}
    pad = w0 + 1
    for u in range(math.floor(min(root[0], tip[0]) - pad), math.ceil(max(root[0], tip[0]) + pad)):
        for v in range(math.floor(min(root[1], tip[1]) - pad), math.ceil(max(root[1], tip[1]) + pad)):
            pu, pv = u + 0.5 - root[0], v + 0.5 - root[1]
            t = (pu * uu + pv * uv) / L
            if t < -0.1 or t > 1.0:
                continue
            lat = -pu * uv + pv * uu
            w = w0 * (1.0 - max(t, 0.0)) ** wexp + wtip
            if abs(lat) <= w:
                out[(u, v)] = (t, lat / max(w, 0.5))
    return out


def blades_zy(P: Part, blades, x0, x1, shade=True):
    """Draw side-plane blades [(root(z, y), tip(z, y), w, base, tipColour, tipFrom)] extruded over x in [x0, x1)."""
    for bl in blades:
        root, tip, w, base, tipc, tf = bl[:6]
        tip2, tf2 = (bl[6], bl[7]) if len(bl) > 6 else (None, 2.0)
        for (z, y), (t, lat) in blade2d(root, tip, w).items():
            col = tip2 if t >= tf2 else (tipc if t >= tf else base)
            if shade and col == base and lat < -0.55:
                col = DARKER.get(base, base)
            for x in range(x0, x1):
                P.c[(x, y, z)] = col


DARKER = {"featherLight": "feather", "feather": "featherDark", "featherDark": "tarTip",
          "crestLight": "crest", "crest": "crestDark", "crestDark": "crestDark"}


def drop_islands(P: Part, min_cells: int):
    cells = set(P.c)
    seen = set()
    for c in list(cells):
        if c in seen:
            continue
        comp, stack = [], [c]
        seen.add(c)
        while stack:
            q = stack.pop()
            comp.append(q)
            x, y, z = q
            for nb in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)):
                if nb in cells and nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        if len(comp) < min_cells:
            P.erase(comp)


def tone(P: Part, key: str, base: str, dark: str, light: str, pd=0.18, pl=0.2, block=2):
    for c in list(P.c):
        if P.c[c] != base:
            continue
        x, y, z = c
        r = hsh(key, mx(x) // block, y // block, z // block)
        if r < pd:
            P.c[c] = dark
        elif r > 1 - pl:
            P.c[c] = light


def tri(a: float, period: float) -> float:
    """Triangle wave 0..1..0 with the given period."""
    f = (a / period) % 1.0
    return 1.0 - abs(2.0 * f - 1.0)


def shingle_colour(key, r, k, f, low: bool, top: bool):
    """Colour of a painted feather shingle (row r, column k) at height f (0 = the pointed tip)."""
    h = hsh(key, r, k)
    if top:
        base = "featherLight" if h > 0.4 else "feather"
    elif low:
        base = "featherDark" if h > 0.6 else "feather"
    else:
        base = "feather" if h > 0.55 else ("featherLight" if h > 0.1 else "featherDark")
    if f < 1.0:
        if low:
            return "tarTip" if h > 0.3 else "tarTipDark"
        return "featherDark" if base != "featherDark" else "tarTip"
    return base


def paint_shingles(P: Part, key: str, only=("feather", "featherDark", "featherLight"), y_low=22, row=4.0,
                   col=5.0, amp=2.0):
    """Paint pointed feather shingles on the exposed feather cells: side faces use rows in y (zig-zag along z),
    top faces rows along z (zig-zag along x), back / front faces rows in y (zig-zag along x)."""
    cells = set(P.c)
    for c in list(P.c):
        if P.c[c] not in only:
            continue
        x, y, z = c
        side = (x + 1, y, z) not in cells or (x - 1, y, z) not in cells
        top = (x, y + 1, z) not in cells
        back = (x, y, z + 1) not in cells or (x, y, z - 1) not in cells
        if not (side or top or back):
            continue
        ax = mx(x) + 0.5
        if top and not side:
            # rows run back along z: the pointed tips face back (+z)
            r0 = math.floor(z / row)
            off = col / 2 if r0 % 2 else 0.0
            zz = z + amp * tri(ax + off, col)
            r = math.floor(zz / row)
            f = row - (zz - r * row)
            k = math.floor((ax + off) / col)
            P.c[c] = shingle_colour(key + "t", r, k, f, False, True)
            continue
        u = z if side else ax
        r0 = math.floor(y / row)
        off = col / 2 if r0 % 2 else 0.0
        yy = y + amp * tri(u + off, col)
        r = math.floor(yy / row)
        f = yy - r * row
        k = math.floor((u + off) / col)
        P.c[c] = shingle_colour(key + ("s" if side else "b"), r, k, f, y < y_low, y >= 31)


# ----------------------------------------------------------------------------- pivots
HIP = (0.0, 20.0, 0.0)                 # Body pivot = hip axis (LegL / LegR pivots share y and z)
LEG_PIVOT_R = (10.0, 20.0, 0.0)
NECK_PIVOT = (0.0, 27.0, -10.5)
HEAD_PIVOT = (0.0, 38.5, -12.5)
JAW_PIVOT = (0.0, 35.5, -12.5)
WING_PIVOT_R = (10.5, 29.0, -3.0)
TAIL_PIVOT = (0.0, 27.0, 11.0)
CREST_PIVOT = (0.0, 46.5, -15.0)


# ----------------------------------------------------------------------------- head: skull + axe beak
def beak_w(z: int) -> int:
    """Cell width of the upper beak at slice z (even, centred on x = 0)."""
    if z >= -22:
        return 10
    if z >= -28:
        return 8
    if z >= -31:
        return 6
    return 4


BEAK_PTS = [(-19.0, 47.2), (-22.0, 48.3), (-26.0, 47.7), (-29.5, 45.9), (-32.0, 43.0), (-33.4, 39.0),
            (-33.4, 34.5), (-32.4, 31.0), (-31.0, 27.6), (-30.0, 28.2), (-29.6, 31.4), (-28.2, 33.4),
            (-24.0, 34.8), (-19.0, 35.4)]


def beak_cells():
    """{cell: (top, bottom, half width)} of the upper beak."""
    out = {}
    for z in range(-34, -16):
        ys = [y for y in range(26, 50) if poly_in(BEAK_PTS, z, y)]
        if not ys:
            continue
        top, bot = max(ys), min(ys)
        hw = beak_w(z) // 2
        for y in ys:
            h = hw
            if y == top:
                h = max(1, hw - 2)                                      # rounded culmen ridge
            elif y == top - 1:
                h = max(1, hw - 1)
            for x in range(-h, h):
                out[(x, y, z)] = (top, bot, hw)
    return out


def build_head() -> Part:
    H = Part()
    # upper beak (axe): pale bone, dark iron hook + cutting edge, mouth roof inside
    beak = beak_cells()
    for (x, y, z), (top, bot, hw) in beak.items():
        outer = mx(x) >= hw - 1
        col = "bone"
        if y >= top - 1 and mx(x) <= 0:
            col = "boneLight"
        elif outer and y <= bot + 2 and z > -29:
            col = "boneDark"
        if z <= -31 and y <= 38:
            col = "iron"
        if z <= -30 and y <= 36:
            col = "iron"
        if y == bot:
            col = "iron" if (outer or z <= -29) else "mouth"
        if y == bot + 1 and outer and z <= -26:
            col = "iron"
        H.c[(x, y, z)] = col
    for c in [c for c in H.c if c[2] <= -30 and c[1] <= 30 and mx(c[0]) >= 1]:
        H.c.pop(c)
    # bone plate seams (blocky skull-bone beak like the sheet) + iron highlight on the hook
    for z in (-23, -27):
        H.paint({c for c in H.c if c[2] == z and H.c[c] == "bone" and mx(c[0]) >= beak_w(z) // 2 - 1}, "boneDark")
    H.paint({c for c in H.c if H.c[c] == "iron" and c[2] <= -32 and 34 <= c[1] <= 37}, "ironLight")
    # serrated tomial "teeth" hanging from the cutting edge
    for z in (-28, -25, -22):
        xo = beak_w(z) // 2 - 1
        bots = [c[1] for c in H.c if c[2] == z and c[0] == xo and H.c[c] in ("iron", "mouth")]
        if bots:
            H.add({(xo, min(bots) - 1, z)}, "boneLight", sym=True)
    # skull (wins over the beak base: brown feathers cover the top of the beak like the sheet) + cheeks
    skull = rbox(-8, 35, -21, 8, 48, -7, cut=2) | rbox(-7, 33, -18, 7, 37, -9, cut=1, axes="xy")
    for c in skull:
        H.c[c] = "feather"
    tone(H, "skull", "feather", "featherDark", "featherLight", pd=0.22, pl=0.24)
    # cheek feather blades pointing back (shaggy head), 1 cell proud of the skull sides
    cheek = [((-16.0, 43.5), (-5.5, 41.5), 1.8, "featherLight", "featherDark", 0.8),
             ((-16.0, 40.0), (-6.0, 37.5), 1.8, "feather", "featherDark", 0.8),
             ((-15.0, 37.0), (-8.0, 33.5), 1.6, "featherDark", "tarTip", 0.7)]
    ck = Part()
    blades_zy(ck, cheek, 7, 9)
    for c, col in ck.c.items():
        H.c[c] = col
        H.c[(-c[0] - 1, c[1], c[2])] = col
    # dark open mouth: fills the gape between the upper beak and the lower beak (seen from the side)
    for z in range(-27, -11):
        bots = [c[1] for c in beak if c[2] == z]
        ytop = min(bots) if bots else 36
        hi = max(1, beak_w(z) // 2 - 2) if z <= -19 else 3
        for y in range(jaw_top(z) - 1, ytop):
            for x in range(-hi, hi):
                if (x, y, z) not in H.c:
                    H.c[(x, y, z)] = "mouthDark" if z > -24 else "mouth"
    # eye sockets (dark frame) + heavy angry brows: low at the front / inside, rising back and out (V from the front)
    H.paint({(5, 40, -21), (6, 40, -20), (7, 41, -19), (7, 41, -18), (7, 42, -17), (7, 43, -17)}, "eyeDark", sym=True)
    # brow ridge: a thick dark shelf over each eye, proud of the face, low beside the beak and rising outwards
    brow = {(4, 43, -22), (4, 44, -22), (5, 44, -22), (5, 45, -22), (6, 44, -22), (6, 45, -22), (7, 45, -21),
            (7, 46, -21), (6, 46, -21), (8, 45, -20), (8, 46, -20), (7, 46, -20), (8, 45, -19), (8, 46, -19),
            (8, 45, -18), (8, 46, -18), (8, 45, -17)}
    H.add(brow, "featherDark", sym=True)
    H.paint({(4, 43, -22), (4, 44, -22), (5, 44, -22), (6, 44, -22), (7, 45, -21), (8, 45, -20)}, "tarTip", sym=True)
    return H


EYE_R = {(5, 41, -21), (5, 42, -21), (6, 41, -20), (6, 42, -20), (6, 43, -20), (7, 42, -19), (7, 43, -19),
         (7, 44, -19), (7, 43, -18), (7, 44, -18)}
EYE_CORE_R = {(5, 42, -21), (6, 42, -20), (7, 43, -19)}


def build_eyes() -> Part:
    E = Part()
    E.add(EYE_R, "eye", sym=True)
    E.add(EYE_CORE_R, "eyeCore", sym=True)
    return E


def jaw_top(z: int) -> int:
    return int(round(30.4 + (z + 28) * (35.0 - 30.4) / 16.0))


def build_jaw() -> Part:
    """Lower beak: cream bone with a dark iron underside edge, pointed axe tip, serrated rim, tongue in the tray."""
    J = Part()
    for z in range(-28, -11):
        top = jaw_top(z)
        thick = 4 if z < -24 else 3
        hw = beak_w(z) // 2 - 1
        for y in range(top - thick, top + 1):
            for x in range(-hw, hw):
                J.c[(x, y, z)] = "bone"
        if z <= -26:
            J.add({(x, top - thick - 1, z) for x in range(-2, 2)}, "bone")    # axe point hanging down
        bottom = min(c[1] for c in J.c if c[2] == z)
        for c in [c for c in J.c if c[2] == z]:
            x, y, _ = c
            outer = mx(x) >= hw - 1
            if y == bottom:
                J.c[c] = "iron"
            elif y == top and not outer and z > -27:
                J.c.pop(c)                                                      # tray
            elif y == top - 1 and not outer and z > -27:
                J.c[c] = "tongue" if mx(x) <= 0 and z > -24 else "mouth"
            elif outer and y == bottom + 1:
                J.c[c] = "boneDark"
    # serrated teeth on the rim
    for z in (-26, -23, -20, -17):
        xo = beak_w(z) // 2 - 2
        J.add({(xo, jaw_top(z) + 1, z)}, "boneLight", sym=True)
    J.symmetrize()
    return J


def build_crest() -> Part:
    """Red mohawk: three slabs of side-plane feather blades (stepped tower from the front), fanning from the
    forehead up and back; the back blades darken to black tips and hang down behind the neck."""
    C = Part()
    centre = [
        ((-19.5, 46.0), (-23.0, 55.0), 2.6, "crestLight", "crestLight", 1.1),
        ((-17.5, 46.0), (-17.0, 61.0), 3.4, "crest", "crest", 1.1),
        ((-15.0, 46.0), (-8.5, 60.0), 3.4, "crestLight", "crest", 0.85),
        ((-13.0, 45.5), (-1.0, 56.0), 3.3, "crest", "crestDark", 0.68, "crestTip", 0.86),
        ((-11.5, 45.0), (5.0, 50.5), 3.0, "crest", "crestDark", 0.58, "crestTip", 0.78),
        ((-10.0, 43.5), (8.5, 42.0), 2.6, "crestDark", "crestTip", 0.62),
    ]
    mid = [
        ((-18.5, 46.0), (-20.0, 56.5), 2.6, "crest", "crest", 1.1),
        ((-16.0, 46.0), (-11.0, 57.5), 3.0, "crestLight", "crest", 1.1),
        ((-13.5, 45.0), (-3.5, 53.5), 3.0, "crest", "crestDark", 0.7, "crestTip", 0.88),
        ((-11.5, 44.0), (3.5, 46.5), 2.6, "crestLight", "crestDark", 0.6, "crestTip", 0.8),
    ]
    outer = [
        ((-16.5, 45.0), (-14.0, 51.5), 2.2, "crestDark", "crestDark", 1.1),
        ((-14.5, 44.0), (-6.5, 49.5), 2.4, "crest", "crestDark", 0.7, "crestTip", 0.85),
    ]
    base_c = [(-20.5, 45.5), (-21.0, 51.0), (-18.5, 57.0), (-13.0, 58.5), (-6.0, 55.5), (0.0, 51.0), (4.0, 46.5),
              (5.0, 43.0), (-2.0, 42.5), (-9.0, 43.0)]
    base_m = [(-19.5, 45.5), (-19.5, 51.0), (-17.0, 55.0), (-12.0, 55.5), (-6.0, 52.5), (-1.0, 48.0), (1.0, 44.0),
              (-9.0, 43.0)]
    for poly, x0, x1 in ((base_c, 0, 2), (base_m, 2, 4)):
        for z in range(-23, 8):
            for y in range(41, 61):
                if poly_in(poly, z, y):
                    col = "crestLight" if (y > 53 and z < -12) else ("crestDark" if z > -4 else "crest")
                    for x in range(x0, x1):
                        C.c[(x, y, z)] = col
    blades_zy(C, centre, 0, 2)
    blades_zy(C, mid, 2, 4)
    blades_zy(C, outer, 4, 6)
    C.symmetrize()
    return C


# ----------------------------------------------------------------------------- neck
def build_neck() -> Part:
    N = Part()
    segs = [(24, 31, -15, -5), (30, 37, -16, -6), (36, 43, -17, -7)]
    for y0, y1, z0, z1 in segs:
        N.add(rbox(-5, y0, z0, 5, y1, z1, cut=1, axes="xz"), "feather")
    tone(N, "neck", "feather", "featherDark", "featherLight", pd=0.25, pl=0.2)
    # cream throat: stacked plates stepping forward (the sheet's blocky cream neck front)
    for y0, y1, z0, z1 in segs:
        for c in list(N.c):
            x, y, z = c
            if y0 <= y < y1 and z <= z0 + 2 and abs(x + 0.5) < 4.5:
                N.c[c] = "throat"
    for y in range(24, 43, 3):
        zf = min(z for (x, yy, z) in N.c if yy == y) - 1
        N.add(box(-4, y, zf, 4, y + 2, zf + 1), "throat")
    for c in list(N.c):
        x, y, z = c
        if N.c[c] == "throat":
            if y % 3 == 2:
                N.c[c] = "throatDark"
            elif hsh("thr", mx(x) // 2, y // 3) > 0.72:
                N.c[c] = "throatLight"
    # hackles: blades on the back of the neck pointing down and back, tar tips
    hack = [((-9.0, 42.0), (-3.0, 34.5), 2.4, "feather", "tarTip", 0.75),
            ((-7.0, 37.0), (-1.5, 29.5), 2.4, "featherDark", "tarTip", 0.72)]
    blades_zy(N, hack, -4, 4)
    side = [((-10.0, 40.0), (-5.0, 33.0), 2.0, "featherLight", "featherDark", 0.75),
            ((-9.0, 35.0), (-4.0, 28.5), 2.0, "feather", "tarTip", 0.72)]
    sd = Part()
    blades_zy(sd, side, 4, 6)
    for c, col in sd.c.items():
        N.c[c] = col
    N.symmetrize()
    return N


# ----------------------------------------------------------------------------- body: core + skirts
BODY_PTS = [(-15.0, 17.0), (-15.5, 24.0), (-13.5, 28.5), (-9.0, 31.5), (-4.0, 33.8), (3.0, 34.6), (9.0, 33.6),
            (14.0, 30.5), (16.5, 25.5), (15.0, 20.0), (10.0, 15.4), (2.0, 14.0), (-8.0, 14.0), (-13.0, 15.0)]


def body_hw(y: int, z: int) -> int:
    """Half width: narrow shoulders, widest at the wing roots / flanks, narrower belly (diamond from the front)."""
    if 18 <= y <= 27:
        hw = 11
    elif 15 <= y <= 30:
        hw = 9
    else:
        hw = 7
    if z < -10:
        hw = min(hw, 5)
    return hw


def build_body() -> Part:
    B = Part()
    for z in range(-18, 18):
        for y in range(12, 37):
            if poly_in(BODY_PTS, z, y):
                hw = body_hw(y, z)
                for x in range(-hw, hw):
                    B.c[(x, y, z)] = "feather"
    paint_shingles(B, "body", row=5.0, col=6.0, amp=2.5, y_low=20)
    # cream chest column under the throat, wrapping round the sides (ragged dark lower edge)
    for c in list(B.c):
        x, y, z = c
        if z <= -11:
            edge = y <= 16 + (1 if (mx(x) + z) % 3 == 1 else 0)
            B.c[c] = "featherDark" if edge else ("throatDark" if y % 3 == 2 else "throat")
            if not edge and B.c[c] == "throat" and hsh("bib", mx(x) // 2, y // 3, z // 2) > 0.75:
                B.c[c] = "throatLight"
    # skirt blades on the flanks hanging below the core (jagged lower edge), +X then mirrored
    skirt = [((z, 21.5), (z + 3.5, 12.0), 2.8, "featherDark" if i % 2 else "feather", "tarTip", 0.55)
             for i, z in enumerate((-11.0, -6.0, -1.0, 4.0, 9.0))]
    sk = Part()
    blades_zy(sk, skirt, 9, 12)
    # dark feathers hanging between the legs at the front
    belly = [((-13.0, 18.0), (-10.5, 11.0), 2.4, "featherDark", "tarTip", 0.5),
             ((-7.0, 17.0), (-4.0, 11.5), 2.4, "featherDark", "tarTipDark", 0.5)]
    blades_zy(sk, belly, 0, 4)
    for c, col in sk.c.items():
        B.c[c] = col
    B.symmetrize()
    return B


# ----------------------------------------------------------------------------- wings, tail (fans)
def build_wingR() -> Part:
    W = Part()
    inner = [((-5.0, 30.5), (3.0, 25.5), 3.0, "featherLight", "feather", 0.8),
             ((-3.0, 30.0), (7.0, 22.5), 3.0, "feather", "featherDark", 0.75),
             ((-2.5, 28.5), (6.0, 18.0), 2.8, "featherDark", "tarTip", 0.6),
             ((1.0, 28.0), (12.5, 20.0), 2.6, "feather", "tarTip", 0.55)]
    blades_zy(W, inner, 9, 13)
    outer = [((-3.5, 28.0), (4.0, 19.5), 2.8, "featherDark", "tarTip", 0.6)]
    blades_zy(W, outer, 13, 15)
    tipf = [((-2.5, 25.5), (3.0, 19.0), 2.0, "feather", "tarTip", 0.55)]
    blades_zy(W, tipf, 15, 17)
    # tiny hooked claw at the wrist (front of the wing)
    W.add({(13, 27, -7), (14, 27, -7), (13, 26, -8), (14, 26, -8), (13, 25, -8), (14, 25, -8), (13, 24, -8)},
          "iron")
    W.add({(13, 28, -6), (14, 28, -6), (13, 27, -6), (14, 27, -6), (13, 26, -7), (14, 26, -7)}, "featherLight")
    return W


def build_tail() -> Part:
    T = Part()
    centre = [((10.5, 29.0), (30.0, 32.5), 3.4, "featherLight", "featherDark", 0.78),
              ((11.0, 26.5), (33.0, 23.0), 3.4, "feather", "tarTip", 0.62),
              ((11.0, 24.5), (29.0, 15.5), 3.0, "featherDark", "tarTip", 0.55)]
    side = [((10.5, 28.0), (29.0, 28.5), 3.2, "feather", "featherDark", 0.75),
            ((11.0, 25.5), (30.0, 18.0), 3.0, "featherDark", "tarTip", 0.58)]
    outer = [((10.0, 26.5), (25.0, 22.5), 2.8, "featherLight", "tarTip", 0.66)]
    blades_zy(T, centre, 0, 2)
    blades_zy(T, side, 2, 5)
    blades_zy(T, outer, 5, 7)
    T.symmetrize()
    return T


# ----------------------------------------------------------------------------- legs (built on +X, mirrored)
def build_legR() -> Part:
    L = Part()
    # feathered thigh ("pants") under the shaggy body skirt, jagged lower edge
    L.add(rbox(6, 15, -4, 14, 24, 5, cut=2), "featherDark")
    for z in range(-4, 5):
        if z % 3 == 1:
            L.add({(x, 14, z) for x in range(7, 13)}, "tarTip")
    tone(L, "thigh", "featherDark", "tarTip", "feather", pd=0.18, pl=0.3)
    # scaly leg with the bird zig-zag: shin down and back to the ankle, metatarsus down and forward to the foot
    L.add(box(7, 12, -2, 13, 17, 4), "leg")
    L.add(box(7, 8, 0, 13, 13, 6), "leg")
    L.add(box(7, 4, -1, 13, 9, 5), "leg")
    L.add(box(7, 1, -3, 13, 5, 3), "leg")
    L.add(box(6, 0, -5, 14, 3, 3), "leg")
    for c in list(L.c):
        x, y, z = c
        if L.c[c] == "leg" and y >= 3:
            if y % 3 == 0:
                L.c[c] = "legDark"
            elif y % 3 == 2 and z < 2:
                L.c[c] = "legLight"
    L.paint(box(6, 8, 0, 14, 10, 7), "legDark")                                 # ankle band
    # three forward toes (mid, outer, inner) of stepped boxes, each with a big scythe talon
    for b in (box(8, 0, -13, 12, 3, -4), box(11, 0, -8, 14, 3, -3), box(13, 0, -11, 17, 3, -7),
              box(6, 0, -8, 9, 3, -3), box(3, 0, -11, 7, 3, -7)):
        L.add(b, "leg")
    L.paint({c for c in L.c if c[1] < 3 and c[2] in (-6, -10) and L.c[c] == "leg"}, "legDark")
    L.paint({c for c in L.c if c[1] == 2 and c[2] in (-5, -9) and L.c[c] == "leg"}, "legLight")
    # talons: rise over the toe tip, then hook down to the ground in front
    for x0, x1, zt in ((9, 11, -13), (14, 16, -11), (4, 6, -11)):
        prof = [(zt, 3, 6), (zt - 1, 2, 6), (zt - 2, 1, 5), (zt - 3, 0, 4), (zt - 4, 0, 2)]
        for z, y0, y1 in prof:
            for x in range(x0, x1):
                for y in range(y0, y1):
                    col = "ironLight" if y == y1 - 1 and z >= zt - 1 else ("ironDark" if y == 0 else "iron")
                    L.c[(x, y, z)] = col
    # hallux (back toe) with a hooked talon pointing back
    L.add(box(9, 0, 3, 11, 2, 5), "leg")
    L.add({(9, 1, 5), (10, 1, 5), (9, 2, 5), (10, 2, 5), (9, 0, 6), (10, 0, 6), (9, 1, 6), (10, 1, 6),
           (9, 0, 7), (10, 0, 7)}, "iron")
    return L


# ----------------------------------------------------------------------------- assemble
PRIORITY = ["Eyes", "Jaw", "Head", "Crest", "Neck", "WingL", "WingR", "LegL", "LegR", "Tail1", "Body"]


def main():
    head, jaw, eyes, crest, neck = build_head(), build_jaw(), build_eyes(), build_crest(), build_neck()
    body, tail = build_body(), build_tail()
    legR, wingR = build_legR(), build_wingR()
    legL, wingL = legR.mirrored(), wingR.mirrored()
    parts = {"Body": body, "Neck": neck, "Head": head, "Jaw": jaw, "Eyes": eyes, "Crest": crest,
             "WingL": wingL, "WingR": wingR, "LegL": legL, "LegR": legR, "Tail1": tail}
    taken: set = set()
    for name in PRIORITY:
        P = parts[name]
        P.erase(set(P.c) & taken)
        taken |= set(P.c)
    for name in ("Crest", "Body", "Tail1", "Neck", "Head"):
        drop_islands(parts[name], 6)

    def piv(p, flip=False):
        return [-p[0] if flip else p[0], p[1], p[2]]

    spec = {
        "id": "TerrorBird",
        "grid": GRID,
        "pixelsPerCell": 5,
        "sheet": None,
        "notes": ("GENERATED by spec_gen.py (edit that, not this file). Axebeak Terror Bird (vault archetype: "
                  "bird). Faces -Z, L parts at -X. Bird rig: Body pivot = hip axis, LegL/LegR = whole leg + "
                  "foot with scythe talons, Neck -> Head (bone axe beak with iron hook) -> Jaw (lower beak), "
                  "Crest (red mohawk, decorative), Eyes (glowing cells only = Neon candidate), WingL/WingR "
                  "(tiny clawed wings), Tail1 (tail feather fan)."),
        "shading": {"ao": [1.0, 0.9, 0.8, 0.7], "cellEdge": 0.05, "jitter": 0.025, "topLight": 0.05},
        "limits": {"tris": 6000, "parts": 12},
        "asymmetric": [],
        "mutationKeep": KEEP,
        "fossilSkin": FOSSIL_SKIN,
        "palette": PALETTE,
        "parts": [
            {"name": "Body", "parent": "Root", "pivot": list(HIP), "shapes": body.emit()},
            {"name": "Neck", "parent": "Body", "pivot": list(NECK_PIVOT), "shapes": neck.emit()},
            {"name": "Head", "parent": "Neck", "pivot": list(HEAD_PIVOT), "shapes": head.emit()},
            {"name": "Jaw", "parent": "Head", "pivot": list(JAW_PIVOT), "shapes": jaw.emit()},
            {"name": "Eyes", "parent": "Head", "pivot": [0, 43.0, -18.5], "shapes": eyes.emit()},
            {"name": "Crest", "parent": "Head", "pivot": list(CREST_PIVOT), "shapes": crest.emit()},
            {"name": "WingL", "parent": "Body", "pivot": piv(WING_PIVOT_R, True), "shapes": wingL.emit()},
            {"name": "WingR", "parent": "Body", "pivot": piv(WING_PIVOT_R), "shapes": wingR.emit()},
            {"name": "LegL", "parent": "Body", "pivot": piv(LEG_PIVOT_R, True), "shapes": legL.emit()},
            {"name": "LegR", "parent": "Body", "pivot": piv(LEG_PIVOT_R), "shapes": legR.emit()},
            {"name": "Tail1", "parent": "Body", "pivot": list(TAIL_PIVOT), "shapes": tail.emit()},
        ],
    }
    out = HERE / "spec.json"
    parts_json = ",\n".join(json.dumps(p, separators=(",", ":")) for p in spec["parts"])
    head_json = json.dumps({k: v for k, v in spec.items() if k != "parts"}, separators=(",", ":"))
    out.write_text(head_json[:-1] + ',"parts":[\n' + parts_json + "]}\n", encoding="utf-8")
    allc = set().union(*[set(P.c) for P in parts.values()])
    xs, ys, zs = [c[0] for c in allc], [c[1] for c in allc], [c[2] for c in allc]
    dims = (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1, max(zs) - min(zs) + 1)
    print(json.dumps({"spec": str(out), "cells": dims, "studs": [round(d * GRID, 2) for d in dims],
                      "x": [min(xs), max(xs)], "y": [min(ys), max(ys)], "z": [min(zs), max(zs)],
                      "voxels": {n: len(P.c) for n, P in parts.items()}}))


if __name__ == "__main__":
    main()
