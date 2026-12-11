"""Helpers for smooth, calm clips (the Deep Blue feel).

    import smooth
    smooth.TIMING[smooth.size_class(SIZE)]["Walk"]      # recommended clip length (s)
    smooth.loop(ID, rig_path, "Walk", length, fn, "Movement", markers=[(0.4, "Fx", "FxDust")])
    smooth.oneshot(ID, rig_path, "Celebrate", [(0.0, {}), (0.6, pose, [("Fx", "FxBurst")]), (1.8, {})])
    smooth.chain(["Tail1", "Tail2"], amp=7, u=u, k=1, lag=0.13, axis=1)   # follow-through, 0.13 cycle per link
    smooth.hold(t, t0, t1, t2, t3)                                        # 0 -> 1 (hold) -> 0, C2 smooth
    smooth.legs_from_rig(rig)                     # gait.legs table: pivots from rig.json, soles from spec.json
    smooth.fit_gait(rig, legs, length=.., duty=.., stride=.., lift=.., ramp=.., phase={..})   # dict(...), stride capped

Loops get dense Linear keys (Idle every 1/30 s, others 64 per cycle) so speed and jerk stay inside
tools/anim/motion_limits.json; one-shots get few CubicV2 InOut keys (editable in the Animation Editor).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import gait as _gait
from gait import wave
from kfs import Clip

LOOP_KEYS = 64            # Walk / Run / Eat keys per cycle (limit: >= 48)
IDLE_KEY_STEP = 1 / 30    # Idle: a key at least every 1/30 s (limit: key gap <= 0.0345 s)
# size class bounds (studs): S <= CLASSES["S"] < M <= CLASSES["M"] < L, the same table motioncheck.py uses
CLASSES = json.loads((Path(__file__).resolve().parent / "motion_limits.json").read_text(encoding="utf-8"))["classes"]

# recommended clip lengths (s) per size class (spec 2026-11-24 section 2; limits in motion_limits.json)
TIMING = {
    "S": {"Idle": 8.0, "Walk": 1.1, "Run": 0.67, "Eat": 1.1, "Celebrate": 1.7, "Spawn": 1.1},
    "M": {"Idle": 8.0, "Walk": 1.2, "Run": 0.75, "Eat": 1.1, "Celebrate": 1.8, "Spawn": 1.1},
    "L": {"Idle": 8.0, "Walk": 1.33, "Run": 0.85, "Eat": 1.2, "Celebrate": 1.9, "Spawn": 1.2},
}
# flyers: a whole wing beat per Walk / Run cycle (butterfly <= 1.2 / 2.0 Hz, owl <= 0.9 / 1.5 Hz)
FLY_TIMING = {"S": {"Walk": 1.0, "Run": 0.6}, "M": {"Walk": 1.2, "Run": 0.75}, "L": {"Walk": 1.33, "Run": 0.85}}


def size_class(size: float) -> str:
    return "S" if size <= CLASSES["S"] else ("M" if size <= CLASSES["M"] else "L")


def smoother(x: float) -> float:
    """C2 smoothstep 0..1 (zero speed and acceleration at both ends)"""
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


def hold(t: float, t0: float, t1: float, t2: float, t3: float) -> float:
    """0 before t0, eases to 1 by t1, holds to t2, eases back to 0 by t3"""
    if t <= t0 or t >= t3:
        return 0.0
    if t < t1:
        return smoother((t - t0) / (t1 - t0))
    if t <= t2:
        return 1.0
    return 1.0 - smoother((t - t2) / (t3 - t2))


def chain(links, amp: float, u: float, k: int = 1, lag: float = 0.13, axis: int = 1, grow: float = 0.25) -> dict:
    """follow-through of a chain (tails, antennae, ears): link i swings amp * (1 + grow * i) on `axis`
    (0 = rx, 1 = ry, 2 = rz), lag * (i + 1) cycles behind the cycle u"""
    out = {}
    for i, name in enumerate(links):
        r = [0.0, 0.0, 0.0]
        r[axis] = amp * (1 + grow * i) * wave(u, k, lag * (i + 1))
        out[name] = {"r": tuple(r)}
    return out


def loop(aid: str, rig_path, name: str, length: float, fn, priority: str, markers=()) -> Clip:
    """looped clip from a periodic pose function fn(t); markers = [(time, name, value)] land on the nearest key"""
    keys = max(LOOP_KEYS, math.ceil(length / IDLE_KEY_STEP)) if name == "Idle" else LOOP_KEYS
    c = Clip(f"{aid}_{name}", rig_path, loop=True, priority=priority)
    for i in range(keys + 1):
        t = length * i / keys
        mk = [(n, v) for (tm, n, v) in markers if round(tm / length * keys) % keys == i] if i < keys else []
        c.key(t, fn(t if i < keys else 0.0), style="Linear", markers=mk)
    return c


def oneshot(aid: str, rig_path, name: str, beats, priority: str = "Action2", loop_clip: bool = False) -> Clip:
    """clip from beats [(time, poses) or (time, poses, markers)], CubicV2 InOut between them"""
    c = Clip(f"{aid}_{name}", rig_path, loop=loop_clip, priority=priority)
    last = -1.0
    for b in beats:
        t, poses = b[0], b[1]
        if t <= last:
            raise ValueError(f"{name}: beat times must increase ({t} after {last})")
        last = t
        c.key(t, poses, style="CubicV2", dir="InOut", markers=b[2] if len(b) > 2 else ())
    return c


class Legs(dict):
    """gait.legs table {leg: ((x, y, z) hip pivot, toe z offset, heel z offset)} (a plain dict to gait.legs /
    gait.lateral). .rows {leg: [(y0, y1, z0, z1), ...]} = the leg's side profile per voxel row (studs, rest pose,
    for fit_gait); .source = the spec.json the soles came from (None: the leg boxes of rig.json)."""
    rows: dict
    source = None


def _load_spec(rig: dict, spec, caller):
    """(spec dict, path) for legs_from_rig, or (None, None). spec: a dict, a spec.json path or its folder; None =
    spec.json next to the calling anims.py (caller = its __file__), used only when its id is the rig's."""
    explicit = spec is not None
    if spec is None:
        if not caller:
            return None, None
        spec = Path(caller).resolve().parent / "spec.json"
    path = None
    if not isinstance(spec, dict):
        path = Path(spec)
        if path.is_dir():
            path = path / "spec.json"
        if not path.is_file():
            if explicit:
                raise FileNotFoundError(path)
            return None, None
        spec = json.loads(path.read_text(encoding="utf-8"))
    if rig.get("id") and spec.get("id") and rig["id"] != spec["id"]:
        if explicit:
            raise ValueError(f"spec {spec['id']!r} is not the rig's animal {rig['id']!r}")
        return None, None
    return spec, path


def legs_from_rig(rig: dict, spec=None) -> Legs:
    """{leg: ((x, y, z) hip pivot, toe z offset, heel z offset)} for gait.legs, from the parts named Leg*.

    Pivots come from rig.json; toe / heel from the leg's LOWEST ROW OF VOXELS in spec.json (default: spec.json next
    to the anims.py that calls this, if it is the same animal), because a thigh wider than the hoof makes the leg's
    box longer than its sole: leg_ik then plants a box corner without a voxel and the real sole hovers (2026-11-24:
    an example compact quadruped: hind leg box z 7..18 cells, sole 11..16; Run stance 11 % -> 29 %). Without a spec (synthetic
    rigs) the leg's box in rig.json is used."""
    data, path = _load_spec(rig, spec, sys._getframe(1).f_globals.get("__file__"))
    vox = {}
    if data is not None:
        vdir = str(Path(__file__).resolve().parents[1] / "voxel")
        if vdir not in sys.path:
            sys.path.insert(0, vdir)
        import voxlib
        g = data["grid"]
        for part in voxlib.load_parts(data):
            if part.name.startswith("Leg") and part.cells:
                rows = {}
                for (_, j, k) in part.cells:
                    lo, hi = rows.get(j, (k, k))
                    rows[j] = (min(lo, k), max(hi, k))
                vox[part.name] = [(j * g, (j + 1) * g, k0 * g, (k1 + 1) * g) for j, (k0, k1) in sorted(rows.items())]
    out = Legs()
    out.rows = {}
    out.source = path if vox else None
    grid = rig.get("grid", 0.1)
    for n, p in rig["parts"].items():
        if not n.startswith("Leg"):
            continue
        pv = tuple(p["pivot"])
        if n in vox:
            y0, y1, z0, z1 = vox[n][0]
            out[n] = (pv, round(z0 - pv[2], 6), round(z1 - pv[2], 6))
            out.rows[n] = vox[n]
        else:
            out[n] = (pv, p["min"][2] - pv[2], p["max"][2] - pv[2])
            out.rows[n] = _box_rows(p, grid)
    return out


def _box_rows(p: dict, grid: float) -> list:
    """side profile of a rig.json part box, one row per voxel layer"""
    k = max(1, round((p["max"][1] - p["min"][1]) / grid))
    h = (p["max"][1] - p["min"][1]) / k
    return [(p["min"][1] + i * h, p["min"][1] + (i + 1) * h, p["min"][2], p["max"][2]) for i in range(k)]


# ----------------------------------------------------------------------------- stride vs same-side leg clearance
FIT_SAMPLES = 96          # cycle samples of the clearance test


def _rows_of(rig: dict, legs) -> dict:
    """legs.rows (legs_from_rig), or the rig.json boxes for a hand-made legs table"""
    rows = getattr(legs, "rows", None) or {}
    return {n: rows[n] if n in rows else _box_rows(rig["parts"][n], rig.get("grid", 0.1)) for n in legs}


def _outline(rows):
    """(y, z) cell centres along the profile edge: both ends of every row, the whole first and last row"""
    pts = []
    for i, (y0, y1, z0, z1) in enumerate(rows):
        c = y1 - y0
        y = (y0 + y1) / 2
        n = max(1, round((z1 - z0) / c))
        zs = [z0 + c * (m + 0.5) for m in range(n)] if i in (0, len(rows) - 1) else [z0 + c / 2, z1 - c / 2]
        pts.extend((y, z) for z in zs)
    return pts


def _pose(leg, g, stride, u):
    w = (u - g["phase"][leg[0]]) % 1.0
    r = _gait.leg_ik(leg[1], stride * _gait.stride(w, g["duty"], g.get("ramp", 0.3)),
                     g["lift"] * _gait.lift_curve(w, g["duty"]), {"r": (0, 0, 0), "t": (0, 0, 0)}, (0, 0, 0))
    a = math.radians(r["r"][0])
    return math.cos(a), math.sin(a), r["t"][1], r["t"][2]


def _inside(y, z, rows, m):
    c = rows[0][1] - rows[0][0]
    j = math.floor((y - rows[0][0]) / c)
    for r in rows[max(0, j - 1 - int(m / c)):j + 2 + int(m / c)]:
        if r[0] - m <= y <= r[1] + m and r[2] - m <= z <= r[3] + m:
            return True
    return False


def _touch(a, b, rows, pts, g, stride, clear):
    """do legs a and b (name, table entry) come closer than clear (studs) anywhere in the cycle?"""
    for i in range(FIT_SAMPLES):
        u = i / FIT_SAMPLES
        P = {n: (leg[0], _pose((n, leg), g, stride, u)) for n, leg in (a, b)}
        for (na, la), (nb, lb) in ((a, b), (b, a)):
            (pay, paz), (ca, sa, tya, tza) = (la[0][1], la[0][2]), P[na][1]
            (pby, pbz), (cb, sb, tyb, tzb) = (lb[0][1], lb[0][2]), P[nb][1]
            for y, z in pts[na]:
                dy, dz = y - pay, z - paz
                wy, wz = pay + tya + dy * ca - dz * sa, paz + tza + dy * sa + dz * ca     # world (Rx about the hip)
                ey, ez = wy - pby - tyb, wz - pbz - tzb
                if _inside(pby + ey * cb + ez * sb, pbz - ey * sb + ez * cb, rows[nb], clear):   # into b's rest frame
                    return True
    return False


def fit_gait(rig: dict, legs, clear=None, **g) -> dict:
    """dict(**g) for gait.legs (length, duty, stride, lift, ramp, phase) with the stride capped so that the front and
    hind leg on each side stay at least `clear` studs apart (default one voxel, rig grid) all cycle long.

    The legs are rigid side profiles (legs.rows from legs_from_rig: one rectangle per voxel row), posed by gait.leg_ik
    under a still Body; the margin covers the Body's bob and rock. A long stride on a compact rig makes the front leg
    swing back into the hind one (2026-11-24: a compact quadruped Run 0.85 * HIP: LegFL / LegBL 40 cells deep; capped
    0.70 * HIP is CLEAN). A stride that already keeps clear is returned unchanged; a pair that touches even with
    stride 0 is not the stride's fault and is skipped."""
    out = dict(g)
    want = g["stride"]
    if want <= 0:
        return out
    clear = rig.get("grid", 0.1) if clear is None else clear
    rows = _rows_of(rig, legs)
    pts = {n: _outline(rows[n]) for n in legs}
    pairs = []
    for left in (True, False):
        side = sorted((n for n in legs if n in g["phase"] and (legs[n][0][0] < 0) == left), key=lambda n: legs[n][0][2])
        pairs += [((a, legs[a]), (b, legs[b])) for a, b in zip(side, side[1:])]
    pairs = [p for p in pairs if not _touch(*p, rows, pts, g, 0.0, clear)]
    if not any(_touch(*p, rows, pts, g, want, clear) for p in pairs):
        return out
    lo, hi = 0.0, want
    for _ in range(14):
        mid = (lo + hi) / 2
        if any(_touch(*p, rows, pts, g, mid, clear) for p in pairs):
            hi = mid
        else:
            lo = mid
    out["stride"] = math.floor(lo * 1000) / 1000
    return out
