#!/usr/bin/env python3
"""Clipping check of a voxel animal's clips (pure Python, no Blender): do parts intersect while the clips play?

    python3 tools/anim/clipcheck.py "work/assets/animals/<Id>" [--config <json>] [--fps 40] [--clip Walk] [--verbose]

Generalised 2026-11-23 from a per-animal clipcheck.py. Clips = anims/<Id>_<Clip>.rbxmx (what the model
ships), sampled like the Roblox Animator (anim_port.py: per-joint keys, easing,
nlerp). Every part's voxels (voxlib.load_parts(spec.json)) are posed with the Motor6D chain:
world(P) = world(parent) * T(pivot) * Transform * T(-pivot). Rest pose = axis aligned.
Config (default <animal>/clipcheck.json): {"static": [[part, its parent] ...] pairs never checked,
"ground": [parts whose lowest voxels must stay on the ground] (default: parts named Leg*), "pcDepthLeg": 5,
"emerge": {clip: seconds} - the ground check of that clip starts only at that time (a Spawn that pops up
out of the ground starts with the paws below y 0 on purpose; biome packs 2026-11-23)}.
"slip": false turns the paw-slip and stance checks off (an explicit opt-out: printed as "slip check disabled by
clipcheck.json", the verdict is unchanged). Otherwise they run whenever there are ground parts, and a land rig whose
anims.py has no NOMINAL ground speed for Walk / Run is a finding (it used to be skipped silently).
Paw slip: in Walk / Run every stance paw (sole cells within CONTACT of y 0 in two
neighbouring frames) must move back at the clip's NOMINAL ground speed: |v - nominal| / nominal, median <= 5 %,
p95 <= 15 %. Land animals (animals.json rig not "flyer"; unknown animals: land unless a part is named Wing*) must
also stand: paws planted in >= STANCE_MIN of the paw-frames and every ground part planted at least once (a clip
whose paws hover has no slip to measure, which used to pass). Flyers may fly with the paws tucked.
Reported per clip:
  - pairs that are NOT parent-child: surface cells of one part whose centre falls inside a cell of the other;
  - parent-child pairs: only "deep" new burial (>= PC_DEPTH cells, legs pcDepthLeg) of cells outside at rest;
  - ground: lowest voxel of the ground parts below y 0 (paw sinking).
Face expressions (only when rig.json has "expressions", 2026-12-02; "03 Voxel Model/Face expressions.md"): every
KeyframeMarker "Face" names a known expression, at most one Face marker per time, a looped clip ends with the face it
starts with (its marker at 0, else the default), the build's face_<Name>.png / face_<Name>_keep.png exist at the size
of the Face page, the Face part sits alone on that page and no clip moves it (it is a static bone). An animal without
"expressions" gets none of these checks.
Exit code 1 when anything is over the limits or nothing was checked (no anims/<Id>_<Clip>.rbxmx, or --clip matches
none of them), 0 when clean (prints CLEAN).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "voxel"))
sys.path.insert(0, str(ROOT / "tools" / "anim"))
sys.dont_write_bytecode = True
import anim_port as AP  # noqa: E402  (Roblox-accurate KeyframeSequence sampling)
import voxlib  # noqa: E402

PC_DEPTH = 3          # parent-child: burial depth (cells) that counts for surface cells that were outside at rest
PC_DEPTH_LEG = 5      # legs have no knee: swing lift + the rotation compensation slide the rigid leg up to 4 cells
                      # into the belly; 5+ would mean the thigh bulge pops out above the flank
GROUND_TOL = 0.6      # cells a paw voxel may dip below y 0 (cell centre based)
SLIP_MEDIAN = 0.05    # paw slip: median of |stance paw velocity - nominal| / nominal (Walk / Run)
SLIP_P95 = 0.15
CONTACT = 0.12        # cells: a sole cell this close to y 0 counts as planted
SLIP_FPS = 120
STANCE_MIN = 0.2      # land Walk / Run: share of paw-frames planted (templates: Walk 0.59, Run 0.29; measured biome
                      # Walk 0.38-0.53, Run 0.15-0.29)
STATIC: set = set()  # filled from the config "static"
N6 = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
BUCKET = 6


# ----------------------------------------------------------------------------- math
def mat_mul(a, b):
    return [[a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] for j in range(3)] for i in range(3)]


def mat_vec(a, v):
    return (a[0][0] * v[0] + a[0][1] * v[1] + a[0][2] * v[2],
            a[1][0] * v[0] + a[1][1] * v[1] + a[1][2] * v[2],
            a[2][0] * v[0] + a[2][1] * v[1] + a[2][2] * v[2])


def transpose(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def compose(A, B):
    """affine A after B: x -> A.R (B.R x + B.t) + A.t"""
    return (mat_mul(A[0], B[0]), tuple(x + y for x, y in zip(mat_vec(A[0], B[1]), A[1])))


def inverse(A):
    Rt = transpose(A[0])
    t = mat_vec(Rt, A[1])
    return (Rt, (-t[0], -t[1], -t[2]))


def to_quat(m):
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        return ((m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, 0.25 * s)
    if m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        return (0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s, (m[2][1] - m[1][2]) / s)
    if m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        return ((m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s, (m[0][2] - m[2][0]) / s)
    s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
    return ((m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s, (m[1][0] - m[0][1]) / s)


def from_quat(q):
    x, y, z, w = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def slerp(a, b, u):
    d = sum(x * y for x, y in zip(a, b))
    if d < 0:
        b, d = tuple(-x for x in b), -d
    if d > 0.9995:
        q = tuple(x + (y - x) * u for x, y in zip(a, b))
    else:
        th = math.acos(d)
        sa, sb = math.sin((1 - u) * th) / math.sin(th), math.sin(u * th) / math.sin(th)
        q = tuple(sa * x + sb * y for x, y in zip(a, b))
    n = math.sqrt(sum(x * x for x in q))
    return tuple(x / n for x in q)


# ----------------------------------------------------------------------------- model
class Vox:
    def __init__(self, part, grid):
        self.name, self.parent = part.name, part.parent
        self.pivot = tuple(part.pivot)                       # cells
        self.cells = set(part.cells)
        depth = {}
        q = deque()
        for c in self.cells:
            if any((c[0] + d[0], c[1] + d[1], c[2] + d[2]) not in self.cells for d in N6):
                depth[c] = 1
                q.append(c)
        while q:
            c = q.popleft()
            for d in N6:
                n = (c[0] + d[0], c[1] + d[1], c[2] + d[2])
                if n in self.cells and n not in depth:
                    depth[n] = depth[c] + 1
                    q.append(n)
        self.depth = depth
        self.surface = [c for c, k in depth.items() if k == 1]
        self.buckets = {}
        for c in self.surface:
            self.buckets.setdefault((c[0] // BUCKET, c[1] // BUCKET, c[2] // BUCKET), []).append(c)
        xs, ys, zs = zip(*self.cells)
        self.lo = (min(xs), min(ys), min(zs))
        self.hi = (max(xs) + 1, max(ys) + 1, max(zs) + 1)
        self.centre = tuple((a + b) / 2 for a, b in zip(self.lo, self.hi))
        self.radius = math.dist(self.lo, self.hi) / 2

    def near(self, c, r):
        """surface cells within ~r of local point c (bucket granularity)"""
        lo = [math.floor((c[i] - r) / BUCKET) for i in range(3)]
        hi = [math.floor((c[i] + r) / BUCKET) for i in range(3)]
        out = []
        for bx in range(lo[0], hi[0] + 1):
            for by in range(lo[1], hi[1] + 1):
                for bz in range(lo[2], hi[2] + 1):
                    out.extend(self.buckets.get((bx, by, bz), ()))
        return out


def load_model(animal: Path):
    spec = json.loads((animal / "spec.json").read_text(encoding="utf-8"))
    grid = spec["grid"]
    parts = {p.name: Vox(p, grid) for p in voxlib.load_parts(spec)}
    return parts, grid


def load_clips(animal: Path):
    """Every clip the animal ships: anims/<Id>_<Clip>.rbxmx -> {Clip: anim_port clip dict}."""
    out = {}
    for f in sorted((animal / "anims").glob(f"{animal.name}_*.rbxmx")):
        out[f.stem.split("_", 1)[1]] = AP.load_clip(str(f))
    return out


def nominal_speeds(animal: Path) -> dict:
    """NOMINAL {"Walk": studs/s, "Run": studs/s} of the animal's anims.py (model scale), {} when it has none."""
    import importlib.util
    sys.path.insert(0, str(ROOT / "tools" / "anim"))
    spec = importlib.util.spec_from_file_location(f"anims_{animal.name}", animal / "anims.py")
    if spec is None or not (animal / "anims.py").exists():
        return {}
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return dict(getattr(mod, "NOMINAL", {}) or {})


def paw_slip(parts, grid, clip, legs, nominal):
    """Stance-paw speed against the nominal ground speed over one loop of a Walk / Run clip.
    Returns {"median", "p95", "stance_share"} as fractions and "unplanted" (legs never planted), or None when no
    paw is ever planted."""
    if not nominal or nominal <= 0:
        return None
    low = {lg: [c for c in parts[lg].surface if c[1] < parts[lg].lo[1] + 3] for lg in legs}
    L = clip["length"]
    n = max(2, int(round(L * SLIP_FPS)))
    dt = L / n
    W = [world(parts, sample(clip, L * i / n), grid) for i in range(n + 1)]

    def pos(Wi, lg, c):
        R, t = Wi[lg]
        x = (c[0] + 0.5, c[1] + 0.5, c[2] + 0.5)
        return tuple(sum(R[k][m] * x[m] for m in range(3)) + t[k] for k in range(3))

    slips, stance, total, unplanted = [], 0, 0, []
    for lg in legs:
        before = stance
        for i in range(n):
            pa = {c: pos(W[i], lg, c) for c in low[lg]}
            con = [c for c, p in pa.items() if p[1] - 0.5 < CONTACT]
            total += 1
            if not con:
                continue
            pb = {c: pos(W[i + 1], lg, c) for c in con}
            if not all(pb[c][1] - 0.5 < CONTACT for c in con):
                continue
            stance += 1
            vx = sum(pb[c][0] - pa[c][0] for c in con) / len(con) * grid / dt
            vz = sum(pb[c][2] - pa[c][2] for c in con) / len(con) * grid / dt
            slips.append(math.hypot(vx, vz - nominal) / nominal)
        if stance == before:
            unplanted.append(lg)
    if not slips:
        return None
    slips.sort()
    return {"median": round(slips[len(slips) // 2], 4), "p95": round(slips[int(0.95 * (len(slips) - 1))], 4),
            "stance_share": round(stance / total, 3), "unplanted": unplanted}


def slip_issues(slip, family: str = "land") -> list[str]:
    """findings of a Walk / Run paw_slip() result (None = no paw ever planted); flyers need not stand"""
    land = family != "flyer"
    if slip is None:
        return [f"no paw is ever planted (the paws hover; want a stance share >= {STANCE_MIN:g})"] if land else []
    out = []
    if slip["median"] > SLIP_MEDIAN or slip["p95"] > SLIP_P95:
        out.append(f"paws slide: median {100 * slip['median']:.1f} %, p95 {100 * slip['p95']:.1f} % "
                   f"(limits {100 * SLIP_MEDIAN:.0f} / {100 * SLIP_P95:.0f} %)")
    if land and slip["stance_share"] < STANCE_MIN:
        out.append(f"paws planted in {100 * slip['stance_share']:.1f} % of the frames < {100 * STANCE_MIN:.0f} % "
                   f"(they barely touch the ground)")
    if land:
        out += [f"{lg} never planted" for lg in slip.get("unplanted", ())]
    return out


def nominal_of(nominal: dict, clip_name: str) -> float | None:
    """the clip's NOMINAL ground speed when it is a positive number, else None"""
    v = nominal.get(clip_name)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else None


def missing_nominal(clip_name: str, nominal: dict, family: str = "land") -> list[str]:
    """a land Walk / Run without a NOMINAL ground speed cannot be checked for paw slip and stance: a finding, not a
    silent skip (flyers may fly with the paws tucked)"""
    if clip_name not in ("Walk", "Run") or family == "flyer" or nominal_of(nominal, clip_name) is not None:
        return []
    return [f"no NOMINAL[{clip_name!r}] ground speed (studs/s > 0) in anims.py: the paw-slip and stance checks of "
            "a land rig need it (gait.ground_speed of the clip)"]


def slip_family(animal: Path, parts) -> str:
    """"flyer" or "land" for the stance rule: the rig of work/biomes/*/animals.json (motioncheck), else a
    part named Wing* means flyer"""
    sys.path.insert(0, str(ROOT / "tools" / "anim"))
    import motioncheck  # noqa: E402  (animal_data / family: one source for both gates)
    data = motioncheck.animal_data(Path(animal).name)
    if data and data.get("rig"):
        return motioncheck.family(data["rig"])
    return "flyer" if any(n.startswith("Wing") for n in parts) else "land"


def sample(clip, t):
    """joint -> (translation in studs, rotation matrix) at time t, sampled like the Roblox Animator."""
    pose = {}
    for j, keys in clip["tracks"].items():
        (w, x, y, z), p = AP.sample_track(keys, t)
        pose[j] = (tuple(p), from_quat((x, y, z, w)))
    return pose


IDENT = ([[1, 0, 0], [0, 1, 0], [0, 0, 1]], (0.0, 0.0, 0.0))


def world(parts, pose, grid):
    """part -> affine (rest cells -> posed world cells)"""
    W = {}

    def get(n):
        if n in W:
            return W[n]
        p = parts[n]
        par = get(p.parent) if p.parent in parts else IDENT
        t, R = pose.get(n, ((0, 0, 0), IDENT[0]))
        pv = p.pivot
        tc = tuple(v / grid for v in t)
        # T(pv) * (R, tc) * T(-pv):  x -> R (x - pv) + pv + tc
        Rpv = mat_vec(R, pv)
        local = (R, (pv[0] - Rpv[0] + tc[0], pv[1] - Rpv[1] + tc[1], pv[2] - Rpv[2] + tc[2]))
        W[n] = compose(par, local)
        return W[n]

    for n in parts:
        get(n)
    return W


def related(parts, a, b):
    return parts[a].parent == b or parts[b].parent == a


def ancestors(parts, n):
    out = []
    while n in parts:
        n = parts[n].parent
        out.append(n)
    return out


# ----------------------------------------------------------------------------- overlap
def inside_hits(A, B, M_AB, rest_hits=None, min_depth=1):
    """surface cells of A (posed by M_AB into B's rest frame) that land in B with depth >= min_depth"""
    R, t = M_AB
    Rt = transpose(R)
    # B's bounding sphere expressed in A's frame -> only test nearby A cells
    cB = B.centre
    cA = mat_vec(Rt, (cB[0] - t[0], cB[1] - t[1], cB[2] - t[2]))
    hits = []
    lo, hi = B.lo, B.hi
    dep = B.depth
    for c in A.near(cA, B.radius + 1.5):
        x, y, z = c[0] + 0.5, c[1] + 0.5, c[2] + 0.5
        px = R[0][0] * x + R[0][1] * y + R[0][2] * z + t[0]
        if px < lo[0] or px >= hi[0]:
            continue
        py = R[1][0] * x + R[1][1] * y + R[1][2] * z + t[1]
        if py < lo[1] or py >= hi[1]:
            continue
        pz = R[2][0] * x + R[2][1] * y + R[2][2] * z + t[2]
        if pz < lo[2] or pz >= hi[2]:
            continue
        k = dep.get((math.floor(px), math.floor(py), math.floor(pz)))
        if k is not None and k >= min_depth and (rest_hits is None or c not in rest_hits):
            hits.append((c, k))
    return hits


def hidden(c, M, B, depth=2):
    R, t = M
    p = mat_vec(R, (c[0] + 0.5, c[1] + 0.5, c[2] + 0.5))
    k = B.depth.get((math.floor(p[0] + t[0]), math.floor(p[1] + t[1]), math.floor(p[2] + t[2])))
    return k is not None and k >= depth


def rest_overlap(A, B):
    return {c for c in A.surface if c in B.cells}


# ----------------------------------------------------------------------------- face expressions
FACE_STILL_DEG = 0.01     # a static Face may not rotate more than this (deg) ...
FACE_STILL_SHIFT = 1e-4   # ... or move more than this (studs) in any key of any clip


def _png_size(path: Path):
    head = path.read_bytes()[:24]
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def face_check(animal: Path, clips: dict) -> tuple[str | None, list[str]]:
    """(summary line, issues) of the face expressions (rig.json "expressions"); (None, []) without them."""
    rig_path = animal / "rig.json"
    rig = json.loads(rig_path.read_text(encoding="utf-8")) if rig_path.exists() else {}
    e = rig.get("expressions")
    if not e:
        return None, []
    part, default, names = e.get("part"), e.get("default"), list(e.get("names") or [])
    issues = []
    if part not in rig.get("parts", {}):
        return None, [f"face: expressions part {part!r} is not a part of rig.json"]
    # the Face page holds only the Face (its texture is swapped per expression)
    page, atlases, size = e.get("page"), rig.get("atlases") or [], None
    if (isinstance(page, int) and 1 <= page <= len(atlases) and atlases[page - 1].get("parts") == [part]
            and rig["parts"][part].get("atlas") == page):
        size = (atlases[page - 1]["width"], atlases[page - 1]["height"])
    else:
        issues.append(f'face: {part} is not alone on its atlas page {page} (spec "ownPage": true, then rebuild)')
    for n in names:
        if n == default:
            continue
        for variant in ("", "keep"):
            f = animal / voxlib.face_name(n, variant)
            got = _png_size(f) if f.exists() else None
            if not f.exists():
                issues.append(f"face: {f.name} is missing (rebuild with tools/voxel/build.py)")
            elif size and got != size:
                issues.append(f"face: {f.name} is {got}, the Face page is {size} (rebuild)")
    markers = 0
    for clip_name, clip in clips.items():
        face = sorted((m["time"], m["value"]) for m in clip.get("markers", []) if m["name"] == "Face")
        markers += len(face)
        for t, v in face:
            if v not in names:
                issues.append(f"face: {clip_name}: Face marker {v!r} at {t:g} s is not an expression "
                              f"({', '.join(names)})")
        times = [t for t, _ in face]
        for t in sorted({t for t in times if times.count(t) > 1}):
            issues.append(f"face: {clip_name}: {times.count(t)} Face markers at {t:g} s (one per time)")
        if clip.get("loop") and face:
            start = next((v for t, v in face if t <= 1e-4), default)
            if face[-1][1] != start:
                issues.append(f"face: {clip_name} loops from {face[-1][1]} (last marker, {face[-1][0]:g} s) back to "
                              f"{start} at 0 s: end the loop with a Face marker {start}")
        for t, (q, pos), _, _ in clip["tracks"].get(part, []):
            ang = math.degrees(2 * math.acos(min(1.0, abs(q[0]))))
            if ang > FACE_STILL_DEG or math.sqrt(sum(c * c for c in pos)) > FACE_STILL_SHIFT:
                issues.append(f"face: {clip_name} moves the static {part} at {t:g} s ({ang:.2f} deg); keep it at rest "
                              "and move its parent")
                break
    return (f"face: {len(names)} expressions ({', '.join(names)}), {markers} Face markers in "
            f"{len(clips)} clip(s)"), issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("animal", help='animal folder, e.g. "work/assets/animals/<AnimalId>"')
    ap.add_argument("--config", help="default: <animal>/clipcheck.json")
    ap.add_argument("--fps", type=float, default=40.0)
    ap.add_argument("--clip", action="append")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--json", help="write the full report here")
    ap.add_argument("--pc-depth", type=int, default=PC_DEPTH, help="parent-child burial depth that counts")
    args = ap.parse_args()
    animal = Path(args.animal).resolve()
    cfg_path = Path(args.config) if args.config else animal / "clipcheck.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
    STATIC.update(tuple(p) for p in cfg.get("static", []))
    pc_depth_leg = int(cfg.get("pcDepthLeg", PC_DEPTH_LEG))
    parts, grid = load_model(animal)
    clips = load_clips(animal)
    names = list(parts)
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]
             if (a, b) not in STATIC and (b, a) not in STATIC]
    rest = {}
    for a, b in pairs:
        rest[(a, b)] = rest_overlap(parts[a], parts[b])
        rest[(b, a)] = rest_overlap(parts[b], parts[a])
    report = {"rest": {}, "clips": {}, "issues": []}
    bad = False
    checked = [c for c in clips if not args.clip or c in args.clip]
    if not checked:
        report["issues"].append(f"no clips anims/{animal.name}_<Clip>.rbxmx: nothing was checked" if not clips else
                                f"no clip matches --clip {', '.join(args.clip)} (clips: {', '.join(clips)}): "
                                "nothing was checked")
        bad = True
    face_line, face_issues = face_check(animal, {c: clips[c] for c in checked})
    if face_issues:
        report["issues"] += face_issues
        bad = True
    for a, b in pairs:
        if not related(parts, a, b) and (rest[(a, b)] or rest[(b, a)]):
            report["rest"][f"{a}/{b}"] = len(rest[(a, b)]) + len(rest[(b, a)])
    if report["rest"]:
        bad = True
    legs = cfg.get("ground") or [n for n in names if n.startswith("Leg")]
    emerge = {k: float(v) for k, v in cfg.get("emerge", {}).items()}
    low = {lg: [c for c in parts[lg].surface if c[1] < parts[lg].lo[1] + 8] for lg in legs}
    slip_on = bool(cfg.get("slip", True))
    nominal = nominal_speeds(animal) if slip_on and legs else {}
    fam = slip_family(animal, parts) if slip_on and legs else "land"
    for clip_name, clip in clips.items():
        if args.clip and clip_name not in args.clip:
            continue
        L = clip["length"]
        n = max(2, int(round(L * args.fps)))
        worst = {}
        ground = (0.0, None)
        for i in range(n if clip["loop"] else n + 1):  # a one-shot clip also checks its last pose
            tt = L * i / n
            W = world(parts, sample(clip, tt), grid)
            inv = {k: inverse(v) for k, v in W.items()}
            for a, b in pairs:
                A, B = parts[a], parts[b]
                # cheap sphere test in world space
                ca = mat_vec(W[a][0], A.centre)
                ca = tuple(x + y for x, y in zip(ca, W[a][1]))
                cb = mat_vec(W[b][0], B.centre)
                cb = tuple(x + y for x, y in zip(cb, W[b][1]))
                if math.dist(ca, cb) > A.radius + B.radius + 1:
                    continue
                rel = related(parts, a, b)
                cnt = 0
                deep = 0
                for X, Y, key in ((A, B, (a, b)), (B, A, (b, a))):
                    M = compose(inv[Y.name], W[X.name])
                    if rel:
                        md = pc_depth_leg if (a.startswith("Leg") or b.startswith("Leg")) and args.pc_depth == PC_DEPTH \
                            else args.pc_depth
                        h = inside_hits(X, Y, M, rest_hits=rest[key], min_depth=md)
                    else:
                        h = inside_hits(X, Y, M)
                        if h and "Body" not in (a, b):
                            # intersections buried >= 2 cells inside the Body (e.g. hip vs branch base) are invisible
                            MB = compose(inv["Body"], W[X.name])
                            h = [(c, k) for c, k in h if not hidden(c, MB, parts["Body"])]
                    cnt += len(h)
                    deep = max([deep] + [k for _, k in h])
                if cnt:
                    w = worst.setdefault(f"{a}/{b}", {"max": 0, "t": 0, "frames": 0, "depth": 0, "rel": rel})
                    w["frames"] += 1
                    w["depth"] = max(w["depth"], deep)
                    if cnt > w["max"]:
                        w["max"], w["t"] = cnt, round(tt, 3)
            for lg in (legs if tt >= emerge.get(clip_name, 0.0) else ()):
                R, t = W[lg]
                ymin = min(R[1][0] * (c[0] + 0.5) + R[1][1] * (c[1] + 0.5) + R[1][2] * (c[2] + 0.5) + t[1]
                           for c in low[lg])
                if ymin - 0.5 < ground[0]:
                    ground = (ymin - 0.5, (lg, round(tt, 3)))
        sink = -ground[0]
        report["clips"][clip_name] = {"frames": n, "pairs": worst, "paw_sink_cells": round(sink, 2), "sink_at": ground[1]}
        if clip_name in ("Walk", "Run") and slip_on and legs:
            if nominal_of(nominal, clip_name) is not None:
                slip = paw_slip(parts, grid, clip, legs, nominal_of(nominal, clip_name))
                report["clips"][clip_name]["slip"] = slip
                report["clips"][clip_name]["slip_issues"] = slip_issues(slip, fam)
            elif missing_nominal(clip_name, nominal, fam):
                report["clips"][clip_name]["slip_issues"] = missing_nominal(clip_name, nominal, fam)
            if report["clips"][clip_name].get("slip_issues"):
                bad = True
        if worst or sink > GROUND_TOL:
            bad = True
    # ---- print
    if report["rest"]:
        print("REST overlaps between unrelated parts (cells):", report["rest"])
    for clip, r in report["clips"].items():
        items = sorted(r["pairs"].items(), key=lambda kv: -kv[1]["max"])
        print(f"{clip}: {r['frames']} frames, paw sink {r['paw_sink_cells']} cells at {r['sink_at']}"
              + (f" (ground from {emerge[clip]} s)" if clip in emerge else "")
              + ("" if items else ", no part intersections"))
        if r.get("slip"):
            s = r["slip"]
            flag = "" if s["median"] <= SLIP_MEDIAN and s["p95"] <= SLIP_P95 else "  SLIDING"
            print(f"   paw slip median {100 * s['median']:.1f} %, p95 {100 * s['p95']:.1f} % "
                  f"(limits {100 * SLIP_MEDIAN:.0f} / {100 * SLIP_P95:.0f} %), stance {100 * s['stance_share']:.0f} %"
                  f"{flag}")
        for i in r.get("slip_issues", ()):
            if i.startswith("no NOMINAL"):
                print(f"   paw slip: {i}  NOT CHECKED")
            elif not i.startswith("paws slide"):
                print(f"   paw slip: {i}  NOT STANDING")
        for k, w in items if args.verbose else items[:14]:
            tag = "parent-child deep" if w["rel"] else "INTERSECT"
            print(f"   {k:20s} {tag:18s} max {w['max']:4d} cells @t={w['t']:<6} in {w['frames']:3d}/{r['frames']} "
                  f"frames, depth {w['depth']}")
    if face_line:
        print(face_line)
    for i in report["issues"]:
        print(i)
    if not slip_on:
        print(f"slip check disabled by {cfg_path.name} (\"slip\": false): paw slip and stance not checked")
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("CLEAN" if not bad else "ISSUES")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
