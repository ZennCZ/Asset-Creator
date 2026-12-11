"""Shared gait maths for voxel animal clips (extracted 2026-11-23 from a per-animal anims.py v2).

Conventions (rig faces -Z, studs, degrees, R = Rx * Ry * Rz as in tools/anim/kfs.py):
  - stride(w, duty): paw forward displacement in [-0.5, 0.5] over one gait cycle w (0 = touchdown); the stance
    paw moves back at constant speed, the swing uses a Tukey (raised-cosine ramp) velocity window, so the
    position is C2 and loops without a seam;
  - ground_speed(g): studs per second the stance paw moves back at 1x playback = how fast the animal must move
    for the paws not to slide (VoxelAnimalKit v1.1 attributes WalkClipSpeed / RunClipSpeed);
  - leg_ik(leg, fwd, lift, body, body_pivot): rigid leg without a knee: rotate it about the hip so the sole centre
    sits fwd studs ahead of its rest spot, then shift it so the lowest sole corner is lift studs above the ground.
    It holds the paw in y and z only: a Body roll (rz) or yaw (ry) still slides the paw sideways (x);
  - lateral(pose, legs_table, body_pivot): run after legs() / leg_ik whenever the Body rolls or yaws: counter-rolls
    each leg (it stays upright) and shifts it so its sole centre keeps its rest x in the world (from
    a per-animal anims.py, 2026-11-24; a 1.5 deg Walk roll alone slid the paws ~20 %).
A gait dict: length (s), duty (stance share), stride (studs), lift (studs), ramp (Tukey share), phase {leg: offset}.
A leg: ((x, y, z) hip pivot in studs = rig.json pivot, toe z offset, heel z offset from the pivot).
"""
import math

from kfs import _rot

TAU = math.pi * 2


def wave(u, k=1, lag=0.0):
    """sin over k periods per cycle u, delayed by lag cycles (follow-through)"""
    return math.sin(TAU * (k * u - lag))


def bump(t, t0, width, period):
    """smooth 0..1..0 pulse centred on t0, periodic (C-infinity)"""
    d = ((t - t0 + period / 2) % period - period / 2) / width
    return math.exp(-d * d * 4)


def _tukey_int(x, W, r):
    """integral over [0, x] of a Tukey window on [0, W]: raised-cosine ramps of width r*W, flat 1 between"""
    rw = r * W
    if x <= 0:
        return 0.0
    if x <= rw:
        return 0.5 * (x - rw / math.pi * math.sin(math.pi * x / rw))
    if x <= W - rw:
        return rw / 2 + (x - rw)
    if x < W:
        return (W - rw) - _tukey_int(W - x, W, r)
    return W - rw


def _stride_raw(w, duty, r):
    W = 1 - duty
    k = 1 / (W - r * W)
    return -w + k * _tukey_int(w - duty, W, r)


def _stride_extent(duty, r):
    W = 1 - duty
    rw = r * W
    x1 = rw / math.pi * math.acos(max(-1.0, 1 - 2 * (W - rw)))
    lo = _stride_raw(duty + x1, duty, r)
    hi = _stride_raw(1 - x1, duty, r)
    return lo, hi


def stride(w, duty, r=0.3):
    lo, hi = _stride_extent(duty, r)
    return (_stride_raw(w % 1.0, duty, r) - (lo + hi) / 2) / (hi - lo)


def lift_curve(w, duty):
    if w < duty:
        return 0.0
    s = (w - duty) / (1 - duty)
    return math.sin(math.pi * s) ** 2


def ground_speed(g):
    lo, hi = _stride_extent(g["duty"], g.get("ramp", 0.3))
    return g["stride"] / (hi - lo) / g["length"]


def leg_ik(leg, fwd, lift, body, body_pivot):
    (px, py, pz), toe, heel = leg
    R = _rot(*body.get("r", (0, 0, 0)))
    bt = body.get("t", (0, 0, 0))
    d = (px - body_pivot[0], py - body_pivot[1], pz - body_pivot[2])
    wy = body_pivot[1] + R[1][0] * d[0] + R[1][1] * d[1] + R[1][2] * d[2] + bt[1]
    wz = body_pivot[2] + R[2][0] * d[0] + R[2][1] * d[1] + R[2][2] * d[2] + bt[2]
    L = py
    zc = (toe + heel) / 2
    c = (pz + zc - fwd) - wz
    rr = math.hypot(L, zc)
    phi = math.atan2(zc, -L)
    T = math.pi - math.asin(max(-1.0, min(1.0, c / rr))) - phi
    T = (T + math.pi) % TAU - math.pi
    lowest = min(-L * math.cos(T) - z * math.sin(T) for z in (toe, heel))
    dy = lift - (wy + lowest)
    rx = math.degrees(T) - body.get("r", (0, 0, 0))[0]
    t = (R[1][0] * dy, R[1][1] * dy, R[1][2] * dy)
    return {"t": t, "r": (rx, 0, 0)}


def legs(pose, u, g, legs_table, body_pivot):
    """Writes every leg of gait g at cycle u into pose (pose["Body"] must already be set)."""
    for name, ph in g["phase"].items():
        w = (u - ph) % 1.0
        pose[name] = leg_ik(legs_table[name], g["stride"] * stride(w, g["duty"], g.get("ramp", 0.3)),
                            g["lift"] * lift_curve(w, g["duty"]), pose["Body"], body_pivot)


def _mv(A, v):
    return tuple(A[i][0] * v[0] + A[i][1] * v[1] + A[i][2] * v[2] for i in range(3))


def lateral(pose, legs_table, body_pivot, names=None):
    """Keeps the paws from sliding sideways under a rolling / yawing Body (call after legs() or leg_ik).

    leg_ik plants a paw in y and z only. Each leg in names (default: every leg of legs_table that is in pose) is
    counter-rolled by the Body's rz (stays upright) and shifted along the Body's frame so its sole centre (rest x,
    y 0, mid sole z) keeps its rest x in the world. Changes pose in place and returns it."""
    body = pose["Body"]
    bt = body.get("t", (0, 0, 0))
    br = body.get("r", (0, 0, 0))
    Rb = _rot(*br)
    Rt = [[Rb[j][i] for j in range(3)] for i in range(3)]
    for n in (names if names is not None else [k for k in legs_table if k in pose]):
        hip, toe, heel = legs_table[n]
        rx, ry, rz = pose[n].get("r", (0, 0, 0))
        pose[n]["r"] = (rx, ry, rz - br[2])
        Rl = _rot(*pose[n]["r"])
        tl = pose[n].get("t", (0, 0, 0))
        sole = (hip[0], 0.0, hip[2] + (toe + heel) / 2)
        xl = _mv(Rl, tuple(sole[i] - hip[i] for i in range(3)))
        xb = tuple(xl[i] + hip[i] + tl[i] - body_pivot[i] for i in range(3))
        xw = _mv(Rb, xb)[0] + body_pivot[0] + bt[0]
        corr = _mv(Rt, (sole[0] - xw, 0.0, 0.0))
        pose[n]["t"] = tuple(round(tl[i] + corr[i], 6) for i in range(3))
    return pose
