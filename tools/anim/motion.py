#!/usr/bin/env python3
"""Motion metrics of a voxel animal's clips: how fast and how smooth it moves.

    import motion
    rig = motion.Rig.load("work/assets/animals/<Id>")
    m = motion.metrics(rig, motion.load_clip("work/assets/animals/<Id>/anims/<Id>_Walk.rbxmx"), chains=[("Tail1", "Tail2")])

Clips are sampled like the Roblox Animator (anim_port.py). The definitions are those
of the 2026-11-24 measurement of Deep Blue vs a measured biome, so motion_limits.json and deep_blue_baseline.json
compare directly:
  w_p95 / w_max   local angular speed of every joint (deg/s) at 240 fps, pooled over the joints;
  jerk_ang_p95    angular jerk (deg/s^3): second difference of the angular velocity of consecutive frames at 60 fps;
  keys            distinct key times (a loop's closing key repeats t = 0 and is not counted twice);
  key_gap_max     largest gap between neighbouring key times (s);
  seam_jump       loops: largest change of a joint's angular velocity across the loop seam (deg/s), else None;
  f_main          dominant frequency (Hz) of the Body's vertical bob, else of its largest rotation;
  f_joint_max     highest dominant frequency of any joint that rotates >= 2 deg;
  lag             loops: {child: lag in cycles behind its parent} for the chains asked for (None = flat or not a
                  joint). A cycle is one swing of the parent (its dominant frequency), not the whole loop: an Idle
                  that swings twice per loop still reads 0.13. The swing direction is free (a child swinging the
                  other way round follows just as well), so the lag is read modulo half a cycle in the window
                  (top - 0.5, top] with top = motion_limits.json chainLag[1]; negative = the child leads.
                  Sub-sample (parabolic) peak, so a 0.6 s Run (18 samples) resolves better than 1/18 cycle;
  end_rest_deg / end_rest_shift   one-shots: how far the last pose is from the rest pose (largest joint
                  rotation in deg, largest joint shift as a fraction of the rig height H);
  end_idle_deg / end_idle_shift   one-shots, when the Idle clip is given: how far the last pose lies outside the
                  range the Idle moves through (per joint and rotation / shift axis; 0 = inside), so a hovering
                  flyer that ends in its hover pose hands over to Idle at any phase without a pop;
  travel_deg / travel_shift       one-shots: largest distance of any pose from the last pose (how much it moves).
Frequencies and lags use rotation signals sampled at 30 fps over the clip (evenly, also for odd frame counts).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "anim"))
sys.dont_write_bytecode = True
import anim_port as AP  # noqa: E402

TAU = math.pi * 2
FPS_HI = 240           # speeds
FPS_LO = 60            # jerk: what a 60 Hz screen shows
FPS_SIG = 30           # frequencies and chain lag
CHAIN_MIN_DEG = 2.0    # a chain link that rotates less has no lag to measure
try:                   # top of the lag window: every lag the gate allows is read as itself
    LAG_TOP = float(json.loads((Path(__file__).resolve().parent / "motion_limits.json")
                               .read_text(encoding="utf-8"))["chainLag"][1])
except (OSError, KeyError, IndexError, ValueError):
    LAG_TOP = 0.3


def _qconj(q):
    return (q[0], -q[1], -q[2], -q[3])


def _qlog(q):
    """rotation vector (rad) of a unit quaternion (w, x, y, z), the short way round"""
    w, x, y, z = q
    if w < 0:
        w, x, y, z = -w, -x, -y, -z
    s = math.sqrt(x * x + y * y + z * z)
    if s < 1e-12:
        return (0.0, 0.0, 0.0)
    a = 2 * math.atan2(s, w)
    return (x / s * a, y / s * a, z / s * a)


def pct(values, q: float) -> float:
    """nearest-rank percentile (the rule of the 2026-11-24 measurement)"""
    s = sorted(values)
    return s[int(q * (len(s) - 1))] if s else 0.0


class Rig:
    def __init__(self, rig: dict):
        self.rig = rig
        self.parts = rig["parts"]
        self.joints = AP.joints_of(rig)
        self.h = float(rig["root"]["size"][1])

    @classmethod
    def load(cls, animal) -> "Rig":
        return cls(json.loads((Path(animal) / "rig.json").read_text(encoding="utf-8")))


def load_clip(path) -> dict:
    return AP.load_clip(str(path))


def sampler(clip: dict, joints):
    L = clip["length"]

    def at(t: float) -> dict:
        if clip["loop"] and L > 0:
            t = t % L
        t = min(max(t, 0.0), L)
        return {j: (AP.sample_track(clip["tracks"][j], t) if j in clip["tracks"] else AP.IDENT) for j in joints}
    return at


def frames(at, length: float, fps: float, loop: bool):
    n = max(3, int(round(length * fps)))
    dt = length / n
    return [at(i * dt) for i in (range(n) if loop else range(n + 1))], dt


def omega(F, dt: float, joint: str, loop: bool):
    """angular velocity vectors (deg/s) of a joint between consecutive frames"""
    N = len(F)
    out = []
    for i in range(N if loop else N - 1):
        dq = AP.qmul(_qconj(F[i][joint][0]), F[(i + 1) % N][joint][0])
        out.append(tuple(math.degrees(v) / dt for v in _qlog(dq)))
    return out


def dft_peak(sig, dt: float, periodic: bool = True, fmin: float = 0.15, fmax: float = 12.0):
    n = len(sig)
    mean = sum(sig) / n
    x = [v - mean for v in sig]
    if not periodic:
        x = [v * (0.5 - 0.5 * math.cos(TAU * i / (n - 1))) for i, v in enumerate(x)]
    T = n * dt
    best, bf = 0.0, None
    for k in range(1, n // 2):
        f = k / T
        if f < fmin or f > fmax:
            continue
        re = sum(v * math.cos(TAU * k * i / n) for i, v in enumerate(x))
        im = sum(v * math.sin(TAU * k * i / n) for i, v in enumerate(x))
        p = re * re + im * im
        if p > best:
            best, bf = p, f
    return round(bf, 3) if bf is not None else None


def dominant(rv: dict, joint: str):
    """(signal in deg, range in deg) of the joint's rotation-vector axis that moves most"""
    seq = rv[joint]
    rng = [max(s[k] for s in seq) - min(s[k] for s in seq) for k in range(3)]
    k = max(range(3), key=lambda i: rng[i])
    return [s[k] for s in seq], rng[k]


def chain_lag(rv: dict, parent: str, child: str, dt: float):
    """lag (cycles of the parent's swing) of the child's main rotation behind the parent's, by circular
    cross-correlation; the swing direction is free (|correlation|), negative = the child leads; None if flat"""
    if parent not in rv or child not in rv:
        return None
    ps, pr = dominant(rv, parent)
    cs, cr = dominant(rv, child)
    if cr < CHAIN_MIN_DEG or pr < CHAIN_MIN_DEG:
        return None
    f = dft_peak(ps, dt, True, fmin=0.0)
    if not f:
        return None
    n = len(cs)
    Pf = 1.0 / (f * dt)                 # samples per swing of the parent
    P = max(2, round(Pf))
    pm, cm = sum(ps) / n, sum(cs) / n
    norm = math.sqrt(sum((v - pm) ** 2 for v in ps) * sum((v - cm) ** 2 for v in cs)) or 1.0

    def corr(L):
        return abs(sum((ps[i] - pm) * (cs[(i + L) % n] - cm) for i in range(n))) / norm

    top = math.ceil(LAG_TOP * P - 1e-9)
    best, lag = -1.0, 0
    for L in range(top - P // 2 + 1, top + 1):      # half a cycle: with a free direction lag and lag + 0.5 look alike
        c = corr(L)
        if c > best:
            best, lag = c, L
    a, b = corr(lag - 1), corr(lag + 1)
    den = a - 2 * best + b
    d = min(0.5, max(-0.5, 0.5 * (a - b) / den)) if den < 0 else 0.0
    return round((lag + d) / Pf, 3)


def pose_gap(joints, a: dict, b: dict):
    """(largest joint rotation in deg, largest joint shift in studs) between two poses {joint: (q, p)}"""
    deg = shift = 0.0
    for j in joints:
        (qa, pa), (qb, pb) = a[j], b[j]
        deg = max(deg, math.degrees(math.sqrt(sum(v * v for v in _qlog(AP.qmul(_qconj(qa), qb))))))
        shift = max(shift, math.dist(pa, pb))
    return deg, shift


def outside(joints, pose: dict, F):
    """(deg, studs): how far a pose lies outside the per-axis range of the frames F, the largest joint excess"""
    deg = shift = 0.0
    for j in joints:
        rv = [[math.degrees(v) for v in _qlog(f[j][0])] for f in F]
        ps = [f[j][1] for f in F]
        r0, p0 = [math.degrees(v) for v in _qlog(pose[j][0])], pose[j][1]
        er = [max(0.0, min(s[k] for s in rv) - r0[k], r0[k] - max(s[k] for s in rv)) for k in range(3)]
        ep = [max(0.0, min(s[k] for s in ps) - p0[k], p0[k] - max(s[k] for s in ps)) for k in range(3)]
        deg = max(deg, math.sqrt(sum(v * v for v in er)))
        shift = max(shift, math.sqrt(sum(v * v for v in ep)))
    return deg, shift


def metrics(rig: Rig, clip: dict, chains=(), idle: dict | None = None) -> dict:
    """motion metrics of a clip; idle = the animal's Idle clip (one-shots: end pose against the Idle's range)"""
    L, loop = clip["length"], clip["loop"]
    out = {"length": round(L, 4), "loop": loop}
    times = sorted({round(k[0], 5) for keys in clip["tracks"].values() for k in keys})
    closing = loop and len(times) > 1 and abs(times[0]) < 1e-4 and abs(times[-1] - L) < 1e-4
    out["keys"] = len(times) - (1 if closing else 0)
    out["key_gap_max"] = round(max((b - a for a, b in zip(times, times[1:])), default=L), 4)
    if L <= 0:
        return out
    at = sampler(clip, rig.joints)
    # speeds at 240 fps
    F, dt = frames(at, L, FPS_HI, loop)
    allw, seam = [], 0.0
    for j in rig.joints:
        om = omega(F, dt, j, loop)
        allw.extend(math.sqrt(sum(c * c for c in w)) for w in om)
        if loop and len(om) > 1:
            seam = max(seam, math.dist(om[0], om[-1]))
    out["w_p95"] = round(pct(allw, 0.95), 1)
    out["w_max"] = round(max(allw), 1)
    out["seam_jump"] = round(seam, 1) if loop else None
    # jerk at 60 fps
    F2, dt2 = frames(at, L, FPS_LO, loop)
    jerks = []
    for j in rig.joints:
        om = omega(F2, dt2, j, loop)
        M = len(om)
        for i in (range(M) if loop else range(M - 2)):
            a, b, c = om[i], om[(i + 1) % M], om[(i + 2) % M]
            jerks.append(math.sqrt(sum((c[k] - 2 * b[k] + a[k]) ** 2 for k in range(3))) / dt2 ** 2)
    out["jerk_ang_p95"] = round(pct(jerks, 0.95))
    # frequencies and chains on 30 fps rotation signals (sampled evenly, not every second 60 fps frame)
    F3, dt3 = frames(at, L, FPS_SIG, loop)
    rv = {j: [[math.degrees(v) for v in _qlog(f[j][0])] for f in F3] for j in rig.joints}
    body = "Body" if "Body" in rig.joints else rig.joints[0]
    bob = [f[body][1][1] for f in F3]
    if max(bob) - min(bob) > 1e-4 * rig.h:
        out["f_main"] = dft_peak(bob, dt3, loop)
    else:
        sig, r = dominant(rv, body)
        out["f_main"] = dft_peak(sig, dt3, loop) if r > 0.05 else None
    fj = 0.0
    for j in rig.joints:
        sig, r = dominant(rv, j)
        if r >= CHAIN_MIN_DEG:
            f = dft_peak(sig, dt3, loop)
            fj = max(fj, f or 0.0)
    out["f_joint_max"] = round(fj, 3)
    out["lag"] = {c: chain_lag(rv, p, c, dt3) for p, c in chains} if loop else {}
    if not loop:
        # one-shots hand over to Idle: where they end, and how much they move on the way
        end = at(L)
        rest = {j: AP.IDENT for j in rig.joints}
        h = rig.h or 1.0
        deg, shift = pose_gap(rig.joints, end, rest)
        out["end_rest_deg"], out["end_rest_shift"] = round(deg, 2), round(shift / h, 4)
        if idle is not None and idle["length"] > 0:
            deg, shift = outside(rig.joints, end, frames(sampler(idle, rig.joints), idle["length"], FPS_SIG, True)[0])
            out["end_idle_deg"], out["end_idle_shift"] = round(deg, 2), round(shift / h, 4)
        tdeg = tshift = 0.0
        for f in F:
            deg, shift = pose_gap(rig.joints, f, end)
            tdeg, tshift = max(tdeg, deg), max(tshift, shift)
        out["travel_deg"], out["travel_shift"] = round(tdeg, 2), round(tshift / h, 4)
    return out
