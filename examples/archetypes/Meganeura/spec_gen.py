#!/usr/bin/env python3
"""Tarwing Dragonfly spec generator -> spec.json (vault archetype: flying insect).

    copy this folder to assets/animals/Meganeura/, then
    python3 "assets/animals/Meganeura/spec_gen.py" && python3 tools/voxel/build.py "assets/animals/Meganeura/spec.json"

Cells: x = right (L parts at -X), y = up, z = back; the dragonfly faces -Z; origin = bottom centre (claw tips on
y = 0; the game adds the hover). Every part is built as {cell: colour} and emitted as merged boxes. Shapes on the +X
side are mirrored to -X (x -> -x-1), so the model is exactly symmetric; tone noise hashes mirrored coordinates.

Rig (flyer): Root -> Body (thorax, pivot in its centre) -> Head (pivot at the neck) -> Jaw (scissor mandibles,
pivot at the mouth hinge), Eyes (the glowing compound eyes only = Neon candidate); Body -> WingL/WingR (front
wings, pivot at the shoulder inside the thorax), Wing2L/Wing2R (hind wings, same), LegL/LegR (the three hooked
legs of one side, pivot inside the thorax underside), Tail1 -> Tail2 (segmented abdomen; bone stinger on Tail2).
Rest pose = gliding: the four wings spread to the sides in a slight upward V (front pair 20 deg, hind pair 9 deg),
thin 2-cell slabs whose vein pattern is painted through the slab (same from above and below).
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

GRID = 0.1  # 70 cells wingspan -> 7.0 studs at model scale (the game scales the largest dimension to 13 studs)

# sheet MATERIAL COLORS: #1B1A22 tar body, #3A3350 tar sheen, #0E0D12 body shadow, #FFB52E amber wings,
# #FFD98A wing light, #E63A2E red eyes, #EFE6D0 bone stinger + mandibles, #5A4332 wing veins.
# Extra tones: a lighter gloss of the sheen, a deeper amber near the veins, a brighter eye core and dark facet seams,
# a shadow tone of the bone, the dark mouth inside.
PALETTE = {
    "tar": [27, 26, 34], "shadow": [14, 13, 18], "sheen": [58, 51, 80], "gloss": [86, 76, 114],
    "amber": [255, 181, 46], "amberDark": [232, 140, 34], "wingLight": [255, 217, 138],
    "vein": [90, 67, 50],
    "eye": [230, 58, 46], "eyeCore": [255, 112, 60], "eyeHot": [255, 150, 64], "eyeDark": [160, 28, 26],
    "bone": [239, 230, 208], "boneDark": [196, 182, 150],
    "mouth": [74, 22, 28], "mouthDark": [42, 12, 16],
}
# hide = the tar cuticle (body, shadow, sheen, gloss) and the wing veins (the same cuticle, the wing frame): the Fossil
# dragonfly is a stone statue whose wings are pale bone panes in a stone vein frame; mandibles, fangs, claws and the
# stinger turn to bone. (Tested 2026-11-15: membranes in the list -> the body falls to near-black stone, because the
# bright amber shares the skin normalisation; veins out of the list -> flat white wings without a pattern.)
FOSSIL_SKIN = ["tar", "shadow", "sheen", "gloss", "vein"]
# keep their colour in every mutation: the glowing red compound eyes and the mouth inside
KEEP = ["eye", "eyeCore", "eyeHot", "eyeDark", "mouth", "mouthDark"]


# ----------------------------------------------------------------------------- helpers
def mx(i: int) -> int:
    return i if i >= 0 else -i - 1


def mir(cells):
    return {(-x - 1, y, z) for (x, y, z) in cells}


def hsh(*a) -> float:
    return hashlib.md5(repr(a).encode()).digest()[0] / 255.0


def box(x0, y0, z0, x1, y1, z1):
    return {(x, y, z) for x in range(x0, x1) for y in range(y0, y1) for z in range(z0, z1)}


def rbox(x0, y0, z0, x1, y1, z1, cut=1, axes="xyz"):
    return set(voxlib._shape_cells({"rbox": [x0, y0, z0, x1, y1, z1], "cut": cut, "axes": axes}))


def ell(c, r):
    return set(voxlib._shape_cells({"ellipsoid": {"c": list(c), "r": list(r)}}))


def seg3(a, b, r):
    """Capsule from point a to point b (cell coordinates), radius r: cells whose centre is within r."""
    out = set()
    lo = [math.floor(min(a[i], b[i]) - r) - 1 for i in range(3)]
    hi = [math.ceil(max(a[i], b[i]) + r) + 1 for i in range(3)]
    d = [b[i] - a[i] for i in range(3)]
    L2 = sum(v * v for v in d) or 1e-9
    for x in range(lo[0], hi[0]):
        for y in range(lo[1], hi[1]):
            for z in range(lo[2], hi[2]):
                p = (x + 0.5 - a[0], y + 0.5 - a[1], z + 0.5 - a[2])
                t = max(0.0, min(1.0, sum(p[i] * d[i] for i in range(3)) / L2))
                e = [p[i] - t * d[i] for i in range(3)]
                if sum(v * v for v in e) <= r * r:
                    out.add((x, y, z))
    return out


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


N6 = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def exposed_up(cells, c):
    return (c[0], c[1] + 1, c[2]) not in cells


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
            for d in N6:
                n = (q[0] + d[0], q[1] + d[1], q[2] + d[2])
                if n in cells and n not in seen:
                    seen.add(n)
                    stack.append(n)
        if len(comp) < min_cells:
            P.erase(comp)


def tar_tone(P: Part, key: str, yc_of, block=2):
    """Glossy tar cuticle: sheen plates on the upper half, tar below, gloss flecks on the top, all in 2-cell
    blocks (symmetric hash)."""
    cells = set(P.c)
    for c in list(P.c):
        if P.c[c] != "tar":
            continue
        x, y, z = c
        yc = yc_of(z)
        r = hsh(key, mx(x) // block, y // block, z // block)
        if y >= yc:
            col = "sheen"
            if exposed_up(cells, c) and r > 0.5:
                col = "gloss"
        elif y >= yc - 2:
            col = "sheen" if r > 0.4 else "tar"
        else:
            col = "tar" if r > 0.15 else "shadow"
        P.c[c] = col


# ----------------------------------------------------------------------------- head, eyes, jaw
NECK = (0.0, 15.5, -10.0)       # Head pivot (back of the head, inside the thorax front)
JAW_PIVOT = (0.0, 11.5, -16.5)  # mandible hinge
EYE_C = (6.5, 17.5, -14.5)      # +X eye centre (mirrored)
EYE_R = (3.5, 4.5, 4.5)


def brow_y(x: int) -> float:
    """Underside of the angry brow plate: low on the inside, rising to the outside."""
    return 19.8 + max(0, x - 2) * 0.55


def eye_cells_r():
    e = rbox(3, 13, -19, 10, 22, -10, cut=3)
    # angry brow cuts the top-inner corner of the eye
    e = {c for c in e if not (c[1] + 0.5 > brow_y(c[0]) and c[2] < -12 and c[0] < 7)}
    return e


def build_head() -> Part:
    H = Part()
    H.add(rbox(-5, 11, -19, 5, 22, -9, cut=2, axes="xyz"), "tar")            # head capsule between the eyes
    H.add(box(-3, 12, -12, 3, 19, -8), "tar")                                 # neck plug inside the thorax
    H.add(rbox(-4, 10, -20, 4, 14, -15, cut=1, axes="xy"), "tar")             # face plate / clypeus
    # top plates + angry brows overhanging the inner top of each eye
    H.add(box(-4, 21, -18, 4, 23, -12), "tar")
    brow = set()
    for x in range(2, 7):
        y0 = math.floor(brow_y(x))
        for z in range(-19, -12):
            brow |= {(x, y0, z), (x, y0 + 1, z)}
    H.add(brow, "tar", sym=True)
    tar_tone(H, "head", lambda z: 17.0)
    H.paint(brow, "tar", sym=True)
    H.paint({c for c in brow if c[1] == math.floor(brow_y(c[0])) + 1}, "sheen", sym=True)
    H.paint({c for c in brow if c[2] == -19}, "shadow", sym=True)
    H.paint(box(-1, 14, -20, 1, 21, -18), "sheen")                              # frons ridge
    H.paint(box(-1, 18, -20, 1, 21, -18), "gloss")
    H.paint({(x, 13, -20) for x in range(-4, 4)}, "shadow")                       # clypeus seam
    # antennae: two segmented stalks rising from the top of the head, bending forward at the tip
    ant = box(1, 23, -16, 3, 28, -14) | box(1, 27, -19, 3, 29, -16) | box(1, 28, -21, 3, 29, -19)
    H.add(ant, "tar", sym=True)
    H.paint({c for c in ant if c[1] in (24, 26) or c[2] in (-18, -20)}, "sheen", sym=True)
    H.paint({c for c in ant if c[2] == -21}, "sheen", sym=True)
    # dark mouth behind the fang row, small fangs hanging from the clypeus
    H.add(box(-3, 9, -18, 3, 11, -15), "mouthDark")
    H.paint(box(-3, 10, -20, 3, 11, -18), "mouth")
    H.add(box(-3, 10, -19, 3, 11, -16), "mouth")
    for x in (0, 2):
        H.add(box(x, 8, -20, x + 1, 10, -19), "bone", sym=True)
    H.add({(3, 9, -20)}, "bone", sym=True)
    H.paint({(0, 8, -20), (2, 8, -20)}, "boneDark", sym=True)
    return H


def build_eyes() -> Part:
    """Octagonal gem domes (sheet HEAD panel): bright orange-red facets facing up-front-out, red front / side
    faces, deep red facets underneath and at the back, a 2x2 hot core on the upper front facet."""
    E = Part()
    cells = eye_cells_r()
    cx, cy, cz = EYE_C
    rx, ry, rz = EYE_R
    for c in cells:
        x, y, z = c
        nx, ny, nz = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry, (z + 0.5 - cz) / rz
        lit = 0.6 * ny - 0.5 * nz + 0.25 * nx
        col = "eyeCore" if lit > 0.5 else ("eyeDark" if lit < -0.45 else "eye")
        E.add({c}, col, sym=True)
    E.add({(6, 17, -19), (6, 18, -19), (7, 17, -18), (7, 18, -18)} & cells, "eyeHot", sym=True)
    return E


def build_jaw() -> Part:
    J = Part()
    # labium plate (dark mouth floor) between the mandibles
    J.add(box(-3, 9, -18, 3, 10, -14), "mouth")
    J.add(box(-2, 9, -18, 2, 10, -15), "mouthDark")
    # hooked scissor mandibles: thick at the hinge, flaring out and forward-down, then hooking in to a sharp point
    m = (box(3, 9, -19, 6, 12, -15) | box(4, 7, -21, 7, 9, -16) | box(4, 5, -22, 6, 7, -18)
         | box(3, 4, -22, 5, 5, -19) | box(2, 3, -21, 4, 4, -19) | box(1, 2, -21, 2, 3, -20))
    J.add(m, "bone", sym=True)
    J.paint({c for c in m if c[2] >= -16 or (c[2] >= -18 and c[1] < 7) or c[0] == 6 and c[1] < 9}, "boneDark", sym=True)
    # serrated inner edge (two teeth pointing in)
    J.add({(3, 7, -20), (3, 5, -21)}, "bone", sym=True)
    return J


# ----------------------------------------------------------------------------- thorax
BODY_PIVOT = (0.0, 15.0, -4.0)


def build_body() -> Part:
    B = Part()
    B.add(rbox(-6, 9, -11, 6, 21, 5, cut=2, axes="xyz"), "tar")               # thorax block
    B.add(rbox(-5, 20, -9, 5, 23, 3, cut=1, axes="xz"), "tar")                 # dorsal hump (wing base)
    B.add(rbox(-7, 12, -8, 7, 18, 2, cut=1, axes="yz"), "tar")                 # side plates
    B.add(rbox(-4, 8, -9, 4, 10, 2, cut=1, axes="xz"), "tar")                  # sternum (leg roots)
    B.add(box(2, 23, -7, 5, 24, -3) | box(1, 23, 0, 4, 24, 3), "tar", sym=True)   # raised shoulder plates
    tar_tone(B, "body", lambda z: 15.0)
    tar_drip(B, 0, 3, 8, 1)                                                     # tar drop under the thorax
    # plate seams (shadow) across the top and down the flanks
    B.paint({c for c in B.c if c[2] == -4 and c[1] >= 18}, "shadow")
    B.paint({c for c in B.c if c[2] == 1 and c[1] >= 17}, "shadow")
    B.paint({c for c in B.c if abs(c[0] + 0.5) >= 6 and c[1] in (12,)}, "shadow")
    # glossy ridge on the hump
    B.paint({c for c in B.c if c[1] == 22 and -2 <= c[0] <= 1 and c[2] in (-8, -7, -2, -1, 3)}, "gloss")
    return B


# ----------------------------------------------------------------------------- abdomen
SEGS = [3, 7, 10.5, 14, 17.5, 21, 24.5, 27.5, 30.5]   # segment boundaries (z); Tail1 = first 4, Tail2 = the rest
TAIL2_Z = 17


def abd_yc(z: float) -> float:
    return 15.6 - 0.07 * max(0.0, z - 4)


def abd_half(z: float):
    t = max(0.0, min(1.0, (z - 3) / 28))
    return 4.2 - 2.0 * t, 3.6 - 1.5 * t


def build_abdomen(z_from: int, z_to: int, key: str) -> Part:
    A = Part()
    for i in range(len(SEGS) - 1):
        s0, s1 = SEGS[i], SEGS[i + 1]
        for z in range(math.floor(s0), math.ceil(s1)):
            if not (z_from <= z < z_to):
                continue
            ring = z >= s1 - 1
            w, h = abd_half(z)
            if not ring:
                w += 0.6
                h += 0.5
            else:
                w -= 0.4
                h -= 0.4
            yc = abd_yc(z)
            for x in range(-6, 6):
                for y in range(5, 25):
                    dx = (x + 0.5) / w
                    dy = (y + 0.5 - yc) / h
                    if dx ** 4 + dy ** 4 <= 1.0:            # squarish (superellipse) blocky section
                        A.c[(x, y, z)] = "shadow" if ring else "tar"
    tar_tone(A, key, abd_yc)
    # keep the joint rings dark, a gloss fleck on the front top edge of every plate
    for i in range(len(SEGS) - 1):
        s0, s1 = SEGS[i], SEGS[i + 1]
        zr = math.ceil(s1) - 1
        for c in list(A.c):
            if c[2] == zr:
                A.c[c] = "shadow" if c[1] < abd_yc(c[2]) + 1 else "tar"
            elif c[2] == math.floor(s0) + (1 if s0 % 1 else 0) and exposed_up(set(A.c), c) and abs(c[0] + 0.5) < 2:
                A.c[c] = "gloss"
    return A


def tar_drip(P: Part, x0: int, z: int, y_top: int, length: int):
    """Thick tar drop hanging from the underside: 2-wide string then a 2x2x2 drop (symmetric about x0 = -1..0)."""
    P.add(box(-1, y_top - length, z, 1, y_top + 1, z + 1), "tar")
    P.add(box(-1, y_top - length - 2, z, 1, y_top - length, z + 2), "tar")
    P.paint({(0, y_top - length - 1, z), (-1, y_top - length - 1, z)}, "gloss")


def build_tail1() -> Part:
    T = build_abdomen(0, TAIL2_Z + 1, "tail1")
    T.add(rbox(-3, 13, 1, 3, 19, 5, cut=1, axes="xy"), "tar")                   # plug into the thorax
    tar_drip(T, 0, 9, 12, 1)
    return T


STING_TIP = (0.0, 9.0, 40.0)


def build_tail2() -> Part:
    T = build_abdomen(TAIL2_Z - 1, 40, "tail2")
    tar_drip(T, 0, 22, 12, 2)
    tar_drip(T, 0, 27, 12, 1)
    # barbed bone stinger: socket on the last segment, a tapering spike angled back-down, barbs on top / below
    yc = abd_yc(30)
    T.add(rbox(-2, math.floor(yc) - 2, 29, 2, math.floor(yc) + 2, 32, cut=1, axes="xy"), "boneDark")
    spike = (seg3((0.0, yc, 31.0), (0.0, yc - 1.5, 35.0), 1.9) | seg3((0.0, yc - 1.5, 35.0), STING_TIP, 1.1))
    T.add(spike, "bone")
    T.paint({c for c in spike if c[1] < yc - 1.6 and c[2] < 35}, "boneDark")
    # barbs (1-cell wide blades pointing forward), two on top, one underneath
    for z0, y0, up in ((32, math.floor(yc) + 1, 1), (35, math.floor(yc) - 1, 1), (33, math.floor(yc) - 3, -1)):
        for k in range(2):
            T.add({(-1, y0 + up * k, z0 + k), (0, y0 + up * k, z0 + k)}, "bone")
        T.add({(-1, y0 + up * 2, z0 + 2), (0, y0 + up * 2, z0 + 2)}, "boneDark")
    return T


# ----------------------------------------------------------------------------- legs (built on +X, mirrored)
LEG_PIVOT_R = (4.0, 9.5, -4.5)


def leg_boxes(L: Part, fem, tib, claw, tip, knee):
    """One hooked leg from boxes: femur boxes (tar, sheen top), tibia (tar), bone claw + sharp hooked tip."""
    for bx in fem:
        L.add(box(*bx), "tar")
    for bx in tib:
        L.add(box(*bx), "tar")
    top = {}
    for c in L.c:
        k = (c[0], c[2])
        top[k] = max(top.get(k, -99), c[1])
    for c in list(L.c):
        if L.c[c] == "tar" and (c[1] == top[(c[0], c[2])] or hsh("leg", c[1] // 2, c[2] // 2) > 0.6) and c[1] >= 5:
            L.c[c] = "sheen"
    L.paint(box(*knee), "gloss")
    L.add(box(*claw), "bone")
    L.add(box(*tip), "bone")
    L.paint({c for c in box(*claw) if c[1] == claw[4] - 1}, "boneDark")


def build_legR() -> Part:
    """Spider-like hooked legs: thin femur rising out to a high knee beside the body, tibia stepping down and out,
    bone claw with a sharp tip hooking in / back."""
    L = Part()
    # front leg: reaches forward beside the mandibles, claw hooking back
    leg_boxes(L, [(3, 8, -10, 5, 10, -8), (4, 9, -12, 7, 11, -9), (6, 10, -14, 9, 12, -11)],
              [(7, 10, -16, 10, 13, -13), (8, 6, -18, 10, 10, -15), (8, 3, -19, 10, 6, -17)],
              (8, 1, -20, 10, 3, -18), (8, 0, -18, 9, 1, -16), (7, 12, -16, 10, 13, -13))
    # middle leg: straight out, high knee, claw hooking in
    leg_boxes(L, [(3, 8, -5, 5, 10, -3), (5, 9, -5, 8, 11, -3), (8, 10, -5, 11, 12, -3)],
              [(11, 10, -5, 13, 13, -3), (12, 6, -5, 14, 10, -3), (13, 3, -5, 15, 6, -3)],
              (13, 1, -5, 15, 3, -3), (12, 0, -5, 13, 1, -4), (11, 12, -5, 13, 13, -3))
    # hind leg: out and back, claw hooking back
    leg_boxes(L, [(3, 8, -1, 5, 10, 1), (5, 9, 0, 8, 11, 2), (7, 10, 1, 10, 12, 4)],
              [(9, 10, 3, 11, 13, 6), (10, 6, 5, 12, 10, 8), (10, 3, 7, 12, 6, 10)],
              (10, 1, 8, 12, 3, 11), (10, 0, 10, 11, 1, 12), (9, 12, 3, 11, 13, 6))
    return L


# ----------------------------------------------------------------------------- wings (built on +X, mirrored)
def wing_planform(x_root, x_tip, le0, le1, c0, cm, um, ut, tip_bias=0.25):
    """{(x, z): (u, v, LE, chord)} for one wing (u = span fraction, v = chord fraction 0 at the leading edge)."""
    span = x_tip + 1 - x_root

    def chord(u):
        if u <= ut:
            return c0 + (cm - c0) * math.sin(min(u / um, 1.0) * math.pi / 2)
        cu = c0 + (cm - c0) * math.sin(min(ut / um, 1.0) * math.pi / 2)
        return cu * math.sqrt(max(0.0, 1 - ((u - ut) / (1 - ut)) ** 2))

    cut = chord(ut)
    out = {}
    for x in range(x_root - 2, x_tip + 1):
        u = max(0.0, (x + 0.5 - x_root) / span)
        c = max(chord(u), 1.2)
        le = le0 + le1 * u + (max(0.0, cut - c) * tip_bias if u > ut else 0.0)
        for z in range(math.floor(le) - 1, math.ceil(le + c) + 1):
            if le <= z + 0.5 <= le + c:
                out[(x, z)] = (u, (z + 0.5 - le) / c, le, c)
    return out


def paint_wing(plan, x_root, main, thin_long, cross_dark, cross_thin, key):
    """Vein network on a planform (sheet WING panels): thick dark costa along the leading edge, dark main veins
    running out to the tip with a few dark cross links, thin orange cell borders (secondary cross veins, the
    trailing-edge rim) making big polygonal cells; membrane amber with light-yellow cell centres, deeper amber
    at the root."""
    dark, thin = set(), set()
    for (x, z), (u, v, le, c) in plan.items():
        nb = [(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)]
        outline = any(n not in plan for n in nb if n[0] >= x_root)
        costa = (z + 0.5 - le) < (2.0 if u < 0.85 else 1.0)
        if x < x_root + 1 or costa:
            dark.add((x, z))
            continue
        if outline:
            # leading part of the tip stays dark (costa wraps round the tip), the rest is a glowing orange rim
            (dark if v < 0.2 else thin).add((x, z))
            continue
        for b, umax in main:
            if u < umax and abs(v - b * (1 - 0.35 * u ** 2)) * c < 0.55:
                dark.add((x, z))
        for b, umax in thin_long:
            if u < umax and abs(v - b) * c < 0.5:
                thin.add((x, z))
        bands = [0.0] + [b for b, _ in main] + [1.0]
        band = sum(1 for bb in bands[1:-1] if v > bb)
        frac = (v - bands[band]) / max(0.05, bands[band + 1] - bands[band])
        for xc in cross_dark[band]:
            if abs(x + 0.5 - (x_root + xc + frac * 1.5)) < 0.55:
                dark.add((x, z))
        for xc in cross_thin[band]:
            if abs(x + 0.5 - (x_root + xc + (frac - 0.5) * 3.0)) < 0.55:
                thin.add((x, z))
    thin -= dark
    dist = {k: (0 if (k in dark or k in thin) else 99) for k in plan}
    frontier = list(dark | thin)
    while frontier:
        nxt = []
        for (x, z) in frontier:
            for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if n in dist and dist[n] > dist[(x, z)] + 1:
                    dist[n] = dist[(x, z)] + 1
                    nxt.append(n)
        frontier = nxt
    col = {}
    for k, (u, v, le, c) in plan.items():
        d = dist[k]
        if k in dark:
            col[k] = "vein"
        elif k in thin:
            col[k] = "amberDark"
        elif u < 0.12:
            col[k] = "amberDark" if d == 1 else "amber"
        elif d == 1:
            col[k] = "amber"
        else:
            col[k] = "wingLight" if (u > 0.3 or hsh(key, k) > 0.5) else "amber"
    return col


def build_wing(plan_args, paint_args, y_root, slope, key) -> Part:
    W = Part()
    plan = wing_planform(**plan_args)
    cols = paint_wing(plan, plan_args["x_root"], *paint_args, key)
    x_root = plan_args["x_root"]
    for (x, z), col in cols.items():
        yc = y_root + max(0.0, x + 0.5 - x_root) * slope
        y0 = math.floor(yc - 0.5)
        for y in (y0, y0 + 1):
            W.c[(x, y, z)] = col
    return W


FORE = dict(x_root=6, x_tip=34, le0=-9.0, le1=-6.0, c0=5.5, cm=12.0, um=0.55, ut=0.78)
# main dark veins (v at the root, last u), thin longitudinal veins, dark / thin cross veins per band (x offsets)
FORE_PAINT = ([(0.42, 0.88)], [(0.74, 0.74)], [[10, 20], [15]], [[5, 15, 24], [8, 21, 26]])
FORE_Y, FORE_SLOPE = 19.5, math.tan(math.radians(20))
FORE_PIVOT_R = (5.5, 20.0, -6.5)
HIND = dict(x_root=6, x_tip=32, le0=-0.5, le1=6.0, c0=6.0, cm=13.0, um=0.35, ut=0.72, tip_bias=0.35)
HIND_PAINT = ([(0.4, 0.88)], [(0.72, 0.68)], [[9, 19], [13]], [[4, 14, 23], [7, 19, 24]])
HIND_Y, HIND_SLOPE = 18.8, math.tan(math.radians(9))
HIND_PIVOT_R = (5.5, 19.0, 1.5)


# ----------------------------------------------------------------------------- assemble
PRIORITY = ["Eyes", "Jaw", "Head", "WingL", "WingR", "Wing2L", "Wing2R", "LegL", "LegR", "Tail2", "Tail1", "Body"]


def main():
    head, eyes, jaw, body = build_head(), build_eyes(), build_jaw(), build_body()
    tail1, tail2 = build_tail1(), build_tail2()
    legR = build_legR()
    wingR = build_wing(FORE, FORE_PAINT, FORE_Y, FORE_SLOPE, "fore")
    wing2R = build_wing(HIND, HIND_PAINT, HIND_Y, HIND_SLOPE, "hind")
    legL, wingL, wing2L = legR.mirrored(), wingR.mirrored(), wing2R.mirrored()
    parts = {"Body": body, "Head": head, "Eyes": eyes, "Jaw": jaw, "WingL": wingL, "WingR": wingR,
             "Wing2L": wing2L, "Wing2R": wing2R, "LegL": legL, "LegR": legR, "Tail1": tail1, "Tail2": tail2}
    taken: set = set()
    for name in PRIORITY:
        P = parts[name]
        P.erase(set(P.c) & taken)
        taken |= set(P.c)
    for name in ("Head", "Body", "Tail1", "Tail2"):
        drop_islands(parts[name], 6)

    def piv(p, flip=False):
        return [-p[0] if flip else p[0], p[1], p[2]]

    spec = {
        "id": "Meganeura",
        "grid": GRID,
        "pixelsPerCell": 5,
        "sheet": None,
        "notes": ("GENERATED by spec_gen.py (edit that, not this file). Tarwing Dragonfly (vault archetype: flying insect). "
                  "Faces -Z, L parts at -X. Flyer rig, rest pose = gliding with the four amber wings spread in a "
                  "slight V. Signature: four wide amber wings with a dark vein network (WingL/WingR front, "
                  "Wing2L/Wing2R hind), huge glowing red compound eyes under angry brow plates (Eyes = Neon "
                  "candidate, only the eye domes), bone scissor mandibles (Jaw), long segmented glossy tar abdomen "
                  "(Tail1 -> Tail2) ending in a barbed bone stinger, six hooked legs (LegL/LegR, three each), "
                  "tar drops hanging from the abdomen."),
        "shading": {"ao": [1.0, 0.9, 0.8, 0.7], "cellEdge": 0.05, "jitter": 0.025, "topLight": 0.06},
        "limits": {"tris": 5000, "parts": 12},
        "asymmetric": [],
        "mutationKeep": KEEP,
        "fossilSkin": FOSSIL_SKIN,
        "palette": PALETTE,
        "parts": [
            {"name": "Body", "parent": "Root", "pivot": list(BODY_PIVOT), "shapes": body.emit()},
            {"name": "Head", "parent": "Body", "pivot": list(NECK), "shapes": head.emit()},
            {"name": "Eyes", "parent": "Head", "pivot": [0, EYE_C[1], EYE_C[2]], "shapes": eyes.emit()},
            {"name": "Jaw", "parent": "Head", "pivot": list(JAW_PIVOT), "shapes": jaw.emit()},
            {"name": "WingL", "parent": "Body", "pivot": piv(FORE_PIVOT_R, True), "shapes": wingL.emit()},
            {"name": "WingR", "parent": "Body", "pivot": piv(FORE_PIVOT_R), "shapes": wingR.emit()},
            {"name": "Wing2L", "parent": "Body", "pivot": piv(HIND_PIVOT_R, True), "shapes": wing2L.emit()},
            {"name": "Wing2R", "parent": "Body", "pivot": piv(HIND_PIVOT_R), "shapes": wing2R.emit()},
            {"name": "LegL", "parent": "Body", "pivot": piv(LEG_PIVOT_R, True), "shapes": legL.emit()},
            {"name": "LegR", "parent": "Body", "pivot": piv(LEG_PIVOT_R), "shapes": legR.emit()},
            {"name": "Tail1", "parent": "Body", "pivot": [0, 15.5, 3.0], "shapes": tail1.emit()},
            {"name": "Tail2", "parent": "Tail1", "pivot": [0, round(abd_yc(TAIL2_Z), 2), TAIL2_Z + 0.5],
             "shapes": tail2.emit()},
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
