"""Template clips of a hovering flyer such as a butterfly.

Copy to work/assets/animals/<Id>/anims.py, set ID and SIZE, tune the TUNE numbers and the signature beats. Pivots come from
rig.json next to this file: Body, Head, wings named Wing* ending in L / R (WingFL / WingFR / WingBL / WingBR or
WingL / WingR), optional Antenna* / Tail*. The left wing is the one whose name ends in "L" (-X); if a wing flaps the
wrong way in the preview, flip FLAP_SIGN. Walk / Run are flight: one wing beat per cycle.

Wing angle a: 0 = the wings as modelled (spread), a > 0 closes them. The hinge follows the wing plate in rig.json
(WING_AXIS): an upright wing (thinnest in z, e.g. a butterfly) opens / closes about the vertical axis (tips go
back), a flat wing (thinnest in y) about the forward axis (tips go up). Keep a >= 0 (WING_MIN): opening past the model
swings the wing root into the Head / Body, and about WING_MAX the closing wings start to meet (re-review I-b
2026-11-24). Upright wings sit right behind the Head, so the Head looks around with a small yaw and a tilt (LOOK_YAW /
LOOK_TILT) and never pitches far back: its back corners would swing into the wings.

    python3 tools/anim/kfs.py "work/assets/animals/<Id>" && python3 tools/anim/motioncheck.py "work/assets/animals/<Id>"
    python3 tools/anim/clipcheck.py "work/assets/animals/<Id>"    # CLEAN (no wing / Head / Body intersections)
"""
import json
from pathlib import Path

import smooth
from gait import wave

ID = "Template"
SIZE = 28
FX = {"Celebrate": [], "Spawn": []}     # one-shot beat markers: [("Fx", "<FxName from animals.json>")]
FLAP_SIGN = 1                                   # TUNE: -1 if the wings flap the wrong way

HERE = Path(__file__).resolve().parent
RIG = json.loads((HERE / "rig.json").read_text(encoding="utf-8"))
P = RIG["parts"]
H = RIG["root"]["size"][1]
CLS = smooth.size_class(SIZE)
T = dict(smooth.TIMING[CLS], **smooth.FLY_TIMING[CLS])
WINGS = [n for n in P if n.startswith("Wing")]
ANTENNAE = sorted(n for n in P if n.startswith("Antenna"))
HOVER = 0.18 * H                                # TUNE: how high it floats (studs at model scale)
NOMINAL = {"Walk": 0.9 * H, "Run": 1.8 * H}     # flying speed (studs/s at model scale); no paws to slide
WING_MIN, WING_MAX = 2.0, 34.0                  # deg: the wing beats stay inside this (0 = as modelled, + = closed)
LOOK_YAW, LOOK_TILT = 4.0, 8.0                  # TUNE: Idle head look, deg (a big yaw hits upright wings)


def wing_axis(name):
    """"y" (upright wing, thinnest in z: hinge on the vertical axis) or "z" (flat wing: hinge on the forward axis)"""
    lo, hi = P[name]["min"], P[name]["max"]
    return "y" if hi[2] - lo[2] <= hi[1] - lo[1] else "z"


WING_AXIS = {n: wing_axis(n) for n in WINGS}    # TUNE: force {"WingFL": "y", ...} if the preview hinges wrongly


def side(name):
    return -1 if name.endswith("L") else 1


def wing_r(n, a):
    """rotation of wing n closed by a deg: upright wings fold their tips back, flat wings lift them"""
    if WING_AXIS[n] == "y":
        return (0, -FLAP_SIGN * side(n) * a, 0)
    return (0, 0, FLAP_SIGN * side(n) * a)


def wings(p, u, k, amp, lag_back=0.08, rest=0.0):
    """a = rest + amp * wave, keep rest - amp >= WING_MIN and rest + amp <= WING_MAX; hind wings (…B…) trail the
    front ones"""
    for n in WINGS:
        behind = lag_back if "B" in n[4:] else 0.0
        p[n] = {"r": wing_r(n, rest + amp * wave(u, k, behind))}


def antennae(p, u, k, amp):
    for i, n in enumerate(ANTENNAE):
        p[n] = {"r": (amp * wave(u, k, 0.15 + 0.05 * i), 0, 0)}


def idle(t):
    u = t / T["Idle"]                           # beats = shares of the loop (8 s: look R 2.0-4.4 s, L 5.4-7.6 s)
    p = {"Body": {"t": (0, HOVER + 0.03 * H * wave(u, 2, 0.25), 0), "r": (2.0 * wave(u, 2, 0.4), 0, 1.0 * wave(u, 1))}}
    look = smooth.hold(u, 0.25, 0.35, 0.45, 0.55) - smooth.hold(u, 0.675, 0.775, 0.85, 0.95)
    p["Head"] = {"r": (1.5 * wave(u, 2, 0.5), LOOK_YAW * look, LOOK_TILT * look)}
    wings(p, u, 4, 16, rest=18)                 # TUNE: slow open / close, 0.5 Hz, 2..34 deg
    antennae(p, u, 2, 5)
    return p


def fly(t, length, amp, bob, pitch):
    u = t / length
    p = {"Body": {"t": (0, HOVER + bob * H * wave(u, 1, 0.25), 0), "r": (pitch + 2.0 * wave(u, 1, 0.3), 0, 0)}}
    p["Head"] = {"r": (-1.5 * wave(u, 1, 0.35), 0, 0)}
    wings(p, u, 1, amp, rest=WING_MIN + amp)    # one beat per cycle, WING_MIN .. WING_MIN + 2 * amp
    antennae(p, u, 1, 6)
    return p


def eat(t):
    u = t / T["Eat"]
    p = {"Body": {"t": (0, 0.6 * HOVER, 0), "r": (8.0, 0, 0)}}
    p["Head"] = {"r": (-12 + 2.0 * wave(u, 2), 0, 0)}                                                 # TUNE sip nectar
    wings(p, u, 1, 10, rest=12)
    antennae(p, u, 2, 4)
    return p


def still(body_t, body_r=(0, 0, 0), wing=10.0, head_rx=0.0):
    """one-shot beat; wing in WING_MIN .. WING_MAX, head_rx <= 0 (a Head pitched back hits upright wings)"""
    p = {"Body": {"t": body_t, "r": body_r}, "Head": {"r": (head_rx, 0, 0)}}
    for n in WINGS:
        p[n] = {"r": wing_r(n, wing)}
    return p


def clips(rig_path):
    L, S = T["Celebrate"], T["Spawn"]
    out = [smooth.loop(ID, rig_path, "Idle", T["Idle"], idle, "Idle"),
           smooth.loop(ID, rig_path, "Walk", T["Walk"], lambda t: fly(t, T["Walk"], 16, 0.03, -4), "Movement"),
           smooth.loop(ID, rig_path, "Run", T["Run"], lambda t: fly(t, T["Run"], 15, 0.025, -8), "Movement"),
           smooth.loop(ID, rig_path, "Eat", T["Eat"], eat, "Action")]
    out.append(smooth.oneshot(ID, rig_path, "Celebrate", [                                           # TUNE signature
        (0.0, still((0, HOVER, 0), wing=8)),
        (0.35 * L / 1.7, still((0, HOVER + 0.04 * H, 0), (-4, 0, 0), wing=34, head_rx=-6)),
        (0.70 * L / 1.7, still((0, HOVER + 0.06 * H, 0), (-2, 0, 0), wing=2, head_rx=-4), FX["Celebrate"]),
        (1.05 * L / 1.7, still((0, HOVER + 0.02 * H, 0), (2, 0, 0), wing=28, head_rx=0)),
        (L, still((0, HOVER, 0), wing=8)),
    ]))
    out.append(smooth.oneshot(ID, rig_path, "Spawn", [                                               # TUNE signature
        (0.0, still((0, 0.0, 0), (10, 0, 0), wing=2, head_rx=-4), FX["Spawn"]),
        (0.55 * S / 1.1, still((0, HOVER + 0.05 * H, 0), (-4, 0, 0), wing=30)),
        (0.85 * S / 1.1, still((0, HOVER - 0.01 * H, 0), (1, 0, 0), wing=4)),
        (S, still((0, HOVER, 0), wing=8)),
    ]))
    return out


if __name__ == "__main__":
    print(NOMINAL)
