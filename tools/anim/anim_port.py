"""Engine export, animation side (pure Python, no bpy; Blender imports it too).

1. Reads the clip files work/assets/animals/<Id>/anims/<Id>_<Clip>.rbxmx (Roblox KeyframeSequence XML) and samples
   them the way the Roblox Animator does (engine-verified easing table):
     - each joint interpolates on its own between the keys that carry it; the easing of the key at the START of
       a segment shapes the segment k -> k+1; poses with Weight 0 (the Root container) are ignored;
     - rotation = normalized quaternion lerp (nlerp), translation = lerp;
     - PoseEasingStyle Linear 0 / Constant 1 / Elastic 2 / Cubic 3 (legacy) / Bounce 4 / CubicV2 5,
       PoseEasingDirection In 0 / Out 1 / InOut 2. Legacy Cubic In/Out run REVERSED at runtime (bug kept by
       Roblox), CubicV2 / Bounce follow TweenService. Constant In jumps to the next key, Constant Out holds.
   A Pose CFrame is the joint's Motor6D.Transform: an offset in a frame at the joint pivot whose axes are
   parallel to the world at rest (InstallAnimal: C0 = parent^-1 * CFrame.new(pivot), C1 = part^-1 * same).
   Everything is in Roblox space (Y up, the animal faces -Z, studs at model scale). blender_biome_pack.py converts.
Quaternions are (w, x, y, z); a CFrame here is (q, p).
"""
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402

TAU = math.pi * 2
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.normpath(os.path.join(HERE, "..", ".."))
WORK = CFG.WORK
ANIMALS = str(WORK / "assets" / "animals")

FPS = 30
CLIPS_PROC = ("Idle", "Walk", "Run")
CLIPS_FILE = ("Eat", "Celebrate", "Spawn")
CLIP_ORDER = CLIPS_PROC + CLIPS_FILE

# Roblox rig constants
IDLE_RATE = {"swimmer": 0.45, "floater": 0.4, "serpent": 0.3, "flyer": 0.85}
WAVE_PERIOD = 1.2
# export choices
IDLE_LAND = 7.2          # s, two breaths (3.6 s) and six statue waves (1.2 s)
IDLE_TARGET = 8.0        # s, sea rigs / flyers: whole idle beats closest to this
CROSSFADE = 1.2          # s
WALK_HZ, RUN_HZ = 1.25, 2.5          # land rigs: 0.8 s / 0.4 s per cycle (game clamp 1.2..3.2 / 2.2..5.5)
SEA_WALK_HZ, SEA_RUN_HZ = 1.0, 2.0   # rigs with an idle beat (game clamp 0.8..1.6 / 1.3..2.6)
SNAP_IDLE_MIN = 2.5      # cycles in the idle loop from which a time term is snapped


# ----------------------------------------------------------------------------------------------- math
def qmul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)


def qnorm(q):
    n = math.sqrt(sum(c * c for c in q)) or 1.0
    return tuple(c / n for c in q)


def qconj(q):
    return (q[0], -q[1], -q[2], -q[3])


def qrot(q, v):
    r = qmul(qmul(q, (0.0, v[0], v[1], v[2])), qconj(q))
    return (r[1], r[2], r[3])


def qaxis(axis, angle):
    n = math.sqrt(sum(c * c for c in axis)) or 1.0
    s = math.sin(angle / 2) / n
    return (math.cos(angle / 2), axis[0] * s, axis[1] * s, axis[2] * s)


def qdot(a, b):
    return sum(x * y for x, y in zip(a, b))


def nlerp(a, b, u):
    if qdot(a, b) < 0:
        b = tuple(-c for c in b)
    return qnorm(tuple(x + (y - x) * u for x, y in zip(a, b)))


def q_from_rows(r):
    """Rotation matrix (row-major 3x3 list of rows) -> quaternion."""
    m00, m01, m02 = r[0]
    m10, m11, m12 = r[1]
    m20, m21, m22 = r[2]
    tr = m00 + m11 + m22
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = (0.25 * s, (m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s)
    elif m00 > m11 and m00 > m22:
        s = math.sqrt(1.0 + m00 - m11 - m22) * 2
        q = ((m21 - m12) / s, 0.25 * s, (m01 + m10) / s, (m02 + m20) / s)
    elif m11 > m22:
        s = math.sqrt(1.0 + m11 - m00 - m22) * 2
        q = ((m02 - m20) / s, (m01 + m10) / s, 0.25 * s, (m12 + m21) / s)
    else:
        s = math.sqrt(1.0 + m22 - m00 - m11) * 2
        q = ((m10 - m01) / s, (m02 + m20) / s, (m12 + m21) / s, 0.25 * s)
    q = qnorm(q)
    return q if q[0] >= 0 else tuple(-c for c in q)


IDENT = ((1.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0))


def cf_mul(a, b):
    qa, pa = a
    qb, pb = b
    rp = qrot(qa, pb)
    return (qnorm(qmul(qa, qb)), (pa[0] + rp[0], pa[1] + rp[1], pa[2] + rp[2]))


def angles(rx, ry, rz):
    """CFrame.Angles(rx, ry, rz) in radians = Rx * Ry * Rz (fromEulerAnglesXYZ)."""
    return qmul(qmul(qaxis((1, 0, 0), rx), qaxis((0, 1, 0), ry)), qaxis((0, 0, 1), rz))


def pose(x, y, z, rx, ry, rz):
    """Roblox rig pose(): CFrame.new(x, y, z) * CFrame.Angles(rad(rx), rad(ry), rad(rz))."""
    return (angles(math.radians(rx), math.radians(ry), math.radians(rz)), (x, y, z))


def blend(a, b, w):
    return (nlerp(a[0], b[0], w), tuple(x + (y - x) * w for x, y in zip(a[1], b[1])))


# ----------------------------------------------------------------------------------------------- easing
def bounce_out(t):
    n, d = 7.5625, 2.75
    if t < 1 / d:
        return n * t * t
    if t < 2 / d:
        t -= 1.5 / d
        return n * t * t + 0.75
    if t < 2.5 / d:
        t -= 2.25 / d
        return n * t * t + 0.9375
    t -= 2.625 / d
    return n * t * t + 0.984375


def elastic_out(t):  # TweenService-like; Roblox's pose Elastic differs and no clip uses it
    if t <= 0 or t >= 1:
        return t
    return 2 ** (-10 * t) * math.sin((t - 0.075) * TAU / 0.3) + 1


def _dir(base_in, direction, u):
    if direction == 0:
        return base_in(u)
    if direction == 1:
        return 1 - base_in(1 - u)
    return base_in(2 * u) / 2 if u < 0.5 else 1 - base_in(2 - 2 * u) / 2


def ease(style, direction, u):
    u = min(1.0, max(0.0, u))
    if style == 0:
        return u
    if style == 1:  # Constant: In jumps to the next key, Out holds; InOut (unverified) switches half way
        if direction == 0:
            return 1.0 if u > 0 else 0.0
        if direction == 1:
            return 0.0
        return 1.0 if u >= 0.5 else 0.0
    if style == 2:
        return _dir(lambda x: 1 - elastic_out(1 - x), direction, u)
    if style == 3:  # legacy Cubic: In and Out swapped at runtime
        return _dir(lambda x: x ** 3, {0: 1, 1: 0}.get(direction, direction), u)
    if style == 4:
        return _dir(lambda x: 1 - bounce_out(1 - x), direction, u)
    if style == 5:
        return _dir(lambda x: x ** 3, direction, u)
    return u


# ----------------------------------------------------------------------------------------------- rbxmx clips
def _cf(node):
    g = {c.tag: float(c.text) for c in node}
    rows = ((g["R00"], g["R01"], g["R02"]), (g["R10"], g["R11"], g["R12"]), (g["R20"], g["R21"], g["R22"]))
    return (q_from_rows(rows), (g["X"], g["Y"], g["Z"]))


def load_clip(path):
    root = ET.parse(path).getroot()
    ks = root.find("Item[@class='KeyframeSequence']")
    props = ks.find("Properties")
    name = props.find("string[@name='Name']").text
    loop_node = props.find("bool[@name='Loop']")
    loop = loop_node is not None and loop_node.text == "true"
    tracks, markers, length = {}, [], 0.0
    for kf in ks.findall("Item[@class='Keyframe']"):
        t = float(kf.find("Properties/float[@name='Time']").text)
        length = max(length, t)
        for it in kf.iter("Item"):
            cls = it.get("class")
            pr = it.find("Properties")
            if cls == "KeyframeMarker":
                val = pr.find("string[@name='Value']")
                markers.append({"time": t, "name": pr.find("string[@name='Name']").text,
                                "value": val.text if val is not None and val.text else ""})
            elif cls == "Pose":
                w = pr.find("float[@name='Weight']")
                if w is not None and float(w.text) == 0:
                    continue  # container pose (Root): ignored by the Animator
                joint = pr.find("string[@name='Name']").text
                style = int(pr.find("token[@name='EasingStyle']").text)
                direction = int(pr.find("token[@name='EasingDirection']").text)
                tracks.setdefault(joint, []).append((t, _cf(pr.find("CoordinateFrame[@name='CFrame']")), style, direction))
    for keys in tracks.values():
        keys.sort(key=lambda k: k[0])
    return {"name": name, "loop": loop, "length": length, "tracks": tracks, "markers": markers}


def sample_track(keys, t):
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    for a, b in zip(keys, keys[1:]):
        if a[0] <= t <= b[0]:
            span = b[0] - a[0]
            if span <= 1e-9:
                return b[1]
            return blend(a[1], b[1], ease(a[2], a[3], (t - a[0]) / span))
    return keys[-1][1]


def bake_clip(clip, joints, fps=FPS):
    """Dense frames of a file clip: [{joint: (q, p)}], frame i at i / fps, the last frame at the clip length."""
    n = max(1, int(round(clip["length"] * fps)))
    frames = []
    for i in range(n + 1):
        t = min(clip["length"], i / fps)
        frames.append({j: (sample_track(clip["tracks"][j], t) if j in clip["tracks"] else IDENT) for j in joints})
    return frames


# ----------------------------------------------------------------------------------------------- jointPose port
class Clock:
    """Angular frequencies of time terms; mode 'exact' (as in the game), 'idle' or 'cycle' (see module doc)."""

    def __init__(self, mode="exact", length=None):
        self.mode, self.L = mode, length

    def om(self, omega, spin=False):
        if self.mode == "exact" or not self.L:
            return omega
        cycles = omega * self.L / TAU
        if self.mode == "idle":
            if spin:
                return max(1, math.floor(cycles + 0.5)) * TAU / self.L
            return math.floor(cycles + 0.5) * TAU / self.L if abs(cycles) >= SNAP_IDLE_MIN else omega
        return math.floor(cycles + 0.5) * TAU / self.L  # cycle: may be 0

    def s(self, t, omega, phase=0.0):
        w = self.om(omega)
        if w == 0 and self.mode == "cycle":
            return 0.0  # slower than half a cycle per gait cycle: its mean
        return math.sin(w * t + phase)


def side_of(name):
    return -1 if name.endswith("L") else (1 if name.endswith("R") else 0)


def leg_offset(name):
    return {"LegBL": 0, "LegFL": 0.25, "LegBR": 0.5, "LegFR": 0.75, "LegL": 0, "FootL": 0, "LegR": 0.5,
            "FootR": 0.5}.get(name, 0)


def lua_num(name, i, default=1):
    """tonumber(string.sub(name, i, i)) or default (1-based i)."""
    ch = name[i - 1:i]
    return int(ch) if ch.isdigit() else default


# ----------------------------------------------------------------------------------------------- config readers


def joints_of(rig):
    names = set(rig["parts"])
    return [n for n in rig["order"] if rig["parts"][n]["parent"] == "Root" or rig["parts"][n]["parent"] in names]


if __name__ == "__main__":  # quick self-test on one animal: python3 anim_port.py <AnimalId>
    import sys
    if len(sys.argv) < 2:
        print("usage: python3 anim_port.py <AnimalId>")
        sys.exit(2)
    ident = sys.argv[1]
    rig = json.load(open(os.path.join(ANIMALS, ident, "rig.json"), encoding="utf-8"))
    joints = joints_of(rig)
    for c in CLIPS_FILE:
        clip = load_clip(os.path.join(ANIMALS, ident, "anims", f"{ident}_{c}.rbxmx"))
        print(c, clip["length"], clip["loop"], len(clip["tracks"]), len(bake_clip(clip, joints)), clip["markers"][:2])
    print("ease check (deg of 90 at .25/.5/.75):")
    for st, d, lab in [(5, 0, "CubicV2 In"), (5, 1, "CubicV2 Out"), (5, 2, "CubicV2 InOut"), (3, 0, "Cubic In"),
                       (4, 1, "Bounce Out"), (4, 0, "Bounce In"), (1, 0, "Const In"), (1, 1, "Const Out")]:
        print(" ", lab, [round(ease(st, d, u) * 90, 1) for u in (0.25, 0.5, 0.75)])
