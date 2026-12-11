"""Synthetic rigs and clips for the animation tool tests.

A rig here is the rig.json shape tools/voxel writes (root size, order, parts with parent / pivot / min / max), small
enough to reason about. write_animal() makes a folder <tmp>/<Id> with rig.json and anims/<Id>_<Clip>.rbxmx.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from kfs import Clip  # noqa: E402

TAU = math.pi * 2


def part(parent, pivot, lo=None, hi=None, boxes=None):
    """a rig.json part; boxes=[(lo, hi), ...] makes a part of several boxes (rig min / max = their union, spec.json
    one "box" shape each), e.g. a leg whose thigh is wider than its sole"""
    if boxes:
        lo = [min(b[0][i] for b in boxes) for i in range(3)]
        hi = [max(b[1][i] for b in boxes) for i in range(3)]
    c = [(a + b) / 2 for a, b in zip(lo, hi)]
    out = {"parent": parent, "pivot": list(pivot), "min": list(lo), "max": list(hi), "center": c,
           "size": [b - a for a, b in zip(lo, hi)]}
    if boxes:
        out["boxes"] = [[list(a), list(b)] for a, b in boxes]
    return out


def rig(parts: dict, height: float) -> dict:
    return {"id": "Synthetic", "grid": 0.1, "facing": "-Z",
            "root": {"name": "Root", "center": [0, height / 2, 0], "size": [2.0, height, 6.0]},
            "order": list(parts), "parts": parts}


CHAIN = rig({
    "Body": part("Root", (0, 1, 0), (-0.5, 0.5, -1), (0.5, 1.5, 1)),
    "Tail1": part("Body", (0, 1, 1), (-0.1, 0.9, 1), (0.1, 1.1, 1.5)),
    "Tail2": part("Tail1", (0, 1, 1.5), (-0.1, 0.9, 1.5), (0.1, 1.1, 2.0)),
}, 2.0)

QUADRUPED = rig({
    "Body": part("Root", (0, 3.0, 0), (-1, 2.0, -2), (1, 4.0, 2)),
    "Neck": part("Body", (0, 3.6, -1.8), (-0.4, 3.4, -2.6), (0.4, 4.6, -1.6)),
    "Head": part("Neck", (0, 4.5, -2.4), (-0.6, 4.2, -3.6), (0.6, 5.6, -2.2)),
    "EarL": part("Head", (-0.4, 5.5, -2.8), (-0.6, 5.5, -3.0), (-0.3, 6.0, -2.7)),
    "EarR": part("Head", (0.4, 5.5, -2.8), (0.3, 5.5, -3.0), (0.6, 6.0, -2.7)),
    "LegFL": part("Body", (-0.7, 2.4, -1.5), (-1.0, 0.0, -1.8), (-0.4, 2.6, -1.2)),
    "LegFR": part("Body", (0.7, 2.4, -1.5), (0.4, 0.0, -1.8), (1.0, 2.6, -1.2)),
    "LegBL": part("Body", (-0.7, 2.4, 1.5), (-1.0, 0.0, 1.2), (-0.4, 2.6, 1.8)),
    "LegBR": part("Body", (0.7, 2.4, 1.5), (0.4, 0.0, 1.2), (1.0, 2.6, 1.8)),
    "Tail1": part("Body", (0, 3.4, 2.0), (-0.2, 3.2, 2.0), (0.2, 3.6, 2.8)),
    "Tail2": part("Tail1", (0, 3.4, 2.8), (-0.2, 3.2, 2.8), (0.2, 3.6, 3.6)),
}, 6.0)

FLYER = rig({
    "Body": part("Root", (0, 1.5, 0), (-0.5, 1.0, -1.0), (0.5, 2.0, 1.0)),
    "Head": part("Body", (0, 1.8, -1.0), (-0.6, 1.4, -2.0), (0.6, 2.6, -0.9)),
    "AntennaL": part("Head", (-0.3, 2.6, -1.6), (-0.6, 2.6, -2.0), (-0.2, 3.4, -1.5)),
    "AntennaR": part("Head", (0.3, 2.6, -1.6), (0.2, 2.6, -2.0), (0.6, 3.4, -1.5)),
    "WingFL": part("Body", (-0.5, 1.8, -0.4), (-3.0, 1.0, -1.4), (-0.5, 3.6, 0.2)),
    "WingFR": part("Body", (0.5, 1.8, -0.4), (0.5, 1.0, -1.4), (3.0, 3.6, 0.2)),
    "WingBL": part("Body", (-0.5, 1.4, 0.4), (-2.2, 0.4, 0.2), (-0.5, 1.8, 1.4)),
    "WingBR": part("Body", (0.5, 1.4, 0.4), (0.5, 0.4, 0.2), (2.2, 1.8, 1.4)),
}, 3.6)

BIRD = rig({
    "Body": part("Root", (0, 2.4, 0), (-1.4, 1.0, -1.2), (1.4, 3.8, 1.2)),
    "Head": part("Body", (0, 3.8, -0.2), (-1.3, 3.6, -1.3), (1.3, 5.6, 0.9)),
    "WingL": part("Body", (-1.4, 3.2, 0), (-1.8, 1.4, -0.8), (-1.2, 3.4, 1.0)),
    "WingR": part("Body", (1.4, 3.2, 0), (1.2, 1.4, -0.8), (1.8, 3.4, 1.0)),
    "LegL": part("Body", (-0.6, 1.0, 0), (-0.9, 0.0, -0.6), (-0.3, 1.1, 0.2)),
    "LegR": part("Body", (0.6, 1.0, 0), (0.3, 0.0, -0.6), (0.9, 1.1, 0.2)),
    "Tail": part("Body", (0, 1.6, 1.1), (-0.6, 1.2, 1.1), (0.6, 1.8, 2.0)),
}, 5.6)


# a quadruped without a Neck: the Head hangs on the Body, so the template's head() puts the whole look into the Head
QUADRUPED_NO_NECK = rig({
    "Body": part("Root", (0, 3.0, 0), (-1, 2.0, -2), (1, 4.0, 2)),
    "Head": part("Body", (0, 3.5, -1.9), (-0.7, 3.0, -3.2), (0.7, 4.4, -1.8)),
    "EarL": part("Head", (-0.4, 4.4, -2.6), (-0.6, 4.4, -2.8), (-0.3, 4.9, -2.5)),
    "EarR": part("Head", (0.4, 4.4, -2.6), (0.3, 4.4, -2.8), (0.6, 4.9, -2.5)),
    "LegFL": part("Body", (-0.7, 2.4, -1.5), (-1.0, 0.0, -1.8), (-0.4, 2.6, -1.2)),
    "LegFR": part("Body", (0.7, 2.4, -1.5), (0.4, 0.0, -1.8), (1.0, 2.6, -1.2)),
    "LegBL": part("Body", (-0.7, 2.4, 1.5), (-1.0, 0.0, 1.2), (-0.4, 2.6, 1.8)),
    "LegBR": part("Body", (0.7, 2.4, 1.5), (0.4, 0.0, 1.2), (1.0, 2.6, 1.8)),
    "Tail1": part("Body", (0, 3.4, 2.0), (-0.2, 3.2, 2.0), (0.2, 3.6, 2.8)),
}, 6.0)


# a compact quadruped shaped like a compact stag, a bit tighter: same-side legs 2.4 studs
# apart with a 1.4 stud gap, thighs wider than the soles (the hind thigh box is z 0.5..1.7, its sole 1.0..1.6). A
# sole taken from the leg's whole box floats above the ground, and a long Run stride makes the same-side legs collide.
def _leg(x, pivot, rows):
    """rows [(y0, y1, z0, z1)] -> boxes of a leg 0.6 studs wide centred on x"""
    return part("Body", (x,) + pivot, boxes=[((x - 0.3, y0, z0), (x + 0.3, y1, z1)) for y0, y1, z0, z1 in rows])


_FRONT = [(0.0, 1.7, -1.6, -1.1), (1.7, 2.9, -1.6, -0.9)]
_HIND = [(0.0, 1.4, 1.0, 1.6), (1.4, 2.1, 0.7, 1.4), (2.1, 3.1, 0.5, 1.7)]
QUADRUPED_THIGHS = rig({
    "Body": part("Root", (0, 3.1, 0), (-0.9, 2.2, -2.1), (0.9, 4.8, 2.0)),
    "Neck": part("Body", (0, 3.0, -1.9), (-0.5, 3.2, -2.5), (0.5, 4.8, -0.9)),
    "Head": part("Neck", (0, 4.6, -1.9), (-0.5, 4.3, -3.6), (0.5, 5.4, -2.4)),
    "LegFL": _leg(-0.5, (2.7, -1.3), _FRONT),
    "LegFR": _leg(0.5, (2.7, -1.3), _FRONT),
    "LegBL": _leg(-0.5, (2.9, 1.1), _HIND),
    "LegBR": _leg(0.5, (2.9, 1.1), _HIND),
    "Tail1": part("Body", (0, 3.4, 1.95), (-0.3, 3.1, 1.8), (0.3, 4.3, 2.5)),
}, 5.4)


def write_rig(folder: Path, r: dict) -> Path:
    """rig.json as tools/voxel writes it (the parts' "boxes" stay in spec.json only)"""
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / "rig.json"
    out = dict(r, parts={n: {k: v for k, v in q.items() if k != "boxes"} for n, q in r["parts"].items()})
    p.write_text(json.dumps(out), encoding="utf-8")
    return p


def write_spec(folder: Path, r: dict) -> Path:
    """spec.json whose voxels are the rig's part boxes (one "box" shape per part, or per entry of its "boxes";
    cells = studs / grid), so tools/anim/clipcheck.py (load_model -> voxlib.load_parts) can pose and test a
    synthetic rig."""
    g = r["grid"]

    def cells(v):
        return [int(round(x / g)) for x in v]

    parts = [{"name": n, "parent": p["parent"], "pivot": [round(x / g, 6) for x in p["pivot"]],
              "shapes": [{"box": cells(lo) + cells(hi), "color": "c"} for lo, hi in p.get("boxes", [(p["min"], p["max"])])]}
             for n, p in r["parts"].items()]
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / "spec.json"
    f.write_text(json.dumps({"id": r["id"], "grid": g, "palette": {"c": [200, 160, 120]}, "parts": parts}),
                 encoding="utf-8")
    return f


def dense(rig_path, aid, name, length, fn, loop=True, keys=64, priority="Movement"):
    """looped clip from fn(t) -> poses with `keys` Linear keys; the last key repeats t = 0"""
    c = Clip(f"{aid}_{name}", rig_path, loop=loop, priority=priority)
    for i in range(keys + 1):
        t = length * i / keys
        c.key(t, fn(t if (i < keys or not loop) else 0.0), style="Linear")
    return c


def sparse(rig_path, aid, name, beats, loop=False, priority="Action2"):
    """one-shot clip from [(time, poses)] with CubicV2 InOut keys"""
    c = Clip(f"{aid}_{name}", rig_path, loop=loop, priority=priority)
    for t, poses in beats:
        c.key(t, poses, style="CubicV2", dir="InOut")
    return c


def write_clip(folder: Path, clip) -> Path:
    return clip.write(folder / "anims" / f"{clip.name}.rbxmx")


def calm_animal(folder: Path, aid: str = "Calm", walk: float = 1.2, run: float = 0.8) -> Path:
    """an animal folder whose six clips are all inside the land limits of class S-L (CHAIN rig)"""
    d = folder / aid
    rp = write_rig(d, CHAIN)
    def sway(amp, k, length):
        return lambda t: {"Body": {"r": (amp * 0.2 * math.sin(TAU * k * t / length), 0, 0)},
                          "Tail1": {"r": (0, amp * math.sin(TAU * k * t / length), 0)},
                          "Tail2": {"r": (0, amp * math.sin(TAU * (k * t / length - 0.13)), 0)}}
    write_clip(d, dense(rp, aid, "Idle", 8.0, sway(6, 2, 8.0), keys=240, priority="Idle"))
    write_clip(d, dense(rp, aid, "Walk", walk, sway(10, 1, walk)))
    write_clip(d, dense(rp, aid, "Run", run, sway(16, 1, run)))
    write_clip(d, dense(rp, aid, "Eat", 1.1, sway(8, 2, 1.1), priority="Action"))
    write_clip(d, sparse(rp, aid, "Celebrate", [(0.0, {}), (0.6, {"Body": {"r": (12, 0, 0)}}), (1.1, {"Body": {"r": (-4, 0, 0)}}), (1.7, {})]))
    write_clip(d, sparse(rp, aid, "Spawn", [(0.0, {"Body": {"t": (0, -0.6, 0)}}), (0.7, {"Body": {"t": (0, 0.05, 0)}}), (1.1, {})]))
    return d
