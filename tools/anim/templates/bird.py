"""Template clips of a standing bird such as an owl: stands in Idle / Eat,
flies in Walk / Run (legs tucked, wings beating), lands for Celebrate / Spawn.

Copy to work/assets/animals/<Id>/anims.py, set ID and SIZE, tune the TUNE numbers and the signature beats. Pivots come from
rig.json: Body, Head, WingL / WingR, LegL / LegR, optional Tail and ornaments (Glasses, Wisps … follow the Head).
In the motion gate a bird is a "flyer" (animals.json "rig": "flyer").
Copy EMERGE into <Id>/clipcheck.json ("emerge": {"Spawn": <seconds>}): the Spawn starts below the ground on purpose.

    python3 tools/anim/kfs.py "work/assets/animals/<Id>" && python3 tools/anim/motioncheck.py "work/assets/animals/<Id>"
    python3 tools/anim/clipcheck.py "work/assets/animals/<Id>"    # CLEAN (no burial, feet never sink)

Wings: a = 0 is the rest pose (folded at the sides), a > 0 spreads them out / up. Never go below 0: folding in past the
rest pose swings the wing through the Body (clipcheck deep burial; re-review I-b 2026-11-24).
Feet: standing poses (Idle, Eat, one-shot beats with the Body at or below its rest height) plant the feet with
gait.leg_ik (+ gait.lateral), so a crouch or a bob does not push them into the ground; above the rest height (a hop,
a wing flap) the legs ride with the Body, below the ground (Spawn) they ride with it tucked.
"""
import json
from pathlib import Path

import gait
import smooth
from gait import wave

ID = "Template"
SIZE = 28
FX = {"Idle": [], "Celebrate": [], "Spawn": []}   # Idle (loop): [(time, "Fx", "<FxName>")]; one-shots: [("Fx", "<FxName>")]
FLAP_SIGN = 1                                   # TUNE: -1 if the wings flap the wrong way

HERE = Path(__file__).resolve().parent
RIG = json.loads((HERE / "rig.json").read_text(encoding="utf-8"))
P = RIG["parts"]
H = RIG["root"]["size"][1]
CLS = smooth.size_class(SIZE)
T = dict(smooth.TIMING[CLS], **smooth.FLY_TIMING[CLS])
BODY_PIVOT = tuple(P["Body"]["pivot"])
LEGS = smooth.legs_from_rig(RIG)
LIFT = 0.25 * H                                 # TUNE: flying height (studs at model scale)
NOMINAL = {"Walk": 0.8 * H, "Run": 1.6 * H}     # flying speed (studs/s at model scale)
WING_MIN = 2.0                                  # deg: lowest wing angle in flight (0 = folded rest pose; never < 0)
TUCK = 40                                       # TUNE: deg the legs tuck in flight / under the ground
HEAD_RISE = 0.012 * H                           # TUNE: the head rises a little as it swivels (its base stays out of the Body)
SPAWN_LAND = 0.60 / 1.1                         # Spawn: share of the clip at which the feet are back on the ground
EMERGE = {"Spawn": round(SPAWN_LAND * T["Spawn"], 3)}   # -> clipcheck.json "emerge"


def wing_pose(p, a):
    for n, s in (("WingL", -1), ("WingR", 1)):
        if n in P:
            p[n] = {"r": (0, 0, FLAP_SIGN * s * a)}


def legs(p, tuck):
    """legs ride with the Body, swung forward by tuck deg (in flight / under the ground)"""
    for n in LEGS:
        p[n] = {"r": (tuck, 0, 0)}
    return p


def planted(p):
    """feet stay on their rest spots whatever the Body does (p["Body"] must be set)"""
    for n, leg in LEGS.items():
        p[n] = gait.leg_ik(leg, 0.0, 0.0, p["Body"], BODY_PIVOT)
    return gait.lateral(p, LEGS, BODY_PIVOT)


def idle(t):
    u = t / T["Idle"]
    # beats = shares of the loop (8 s: look R 0.8-3.0 s, doze 3.0-5.25 s, look L 6.0-7.9 s)
    doze = smooth.hold(u, 0.375, 0.575, 0.625, 0.65625)            # nods off slowly, jolts awake fast
    look = smooth.hold(u, 0.1, 0.2, 0.3, 0.375) - smooth.hold(u, 0.75, 0.85, 0.9125, 0.9875)
    p = {"Body": {"t": (0, 0.006 * H * wave(u, 2), 0), "r": (1.0 * wave(u, 2, 0.1) + 3 * doze, 0, 0)}}
    p["Head"] = {"t": (0, HEAD_RISE * abs(look), 0),
                 "r": (1.5 * wave(u, 2, 0.15) + 12 * doze, 24 * look, 3 * look)}                      # TUNE
    wing_pose(p, 2.0 + 1.0 * wave(u, 2, 0.2))
    if "Tail" in P:
        p["Tail"] = {"r": (2.0 * wave(u, 2, 0.3), 0, 0)}
    return planted(p)


def fly(t, length, amp, pitch):
    """one wing beat per cycle between WING_MIN and WING_MIN + 2 * amp deg (outside the Body)"""
    u = t / length
    p = {"Body": {"t": (0, LIFT + 0.03 * H * wave(u, 1, 0.25), 0), "r": (pitch + 2.0 * wave(u, 1, 0.3), 0, 0)}}
    p["Head"] = {"r": (-pitch * 0.8 - 1.5 * wave(u, 1, 0.35), 0, 0)}
    wing_pose(p, WING_MIN + amp * (1 + wave(u, 1)))
    legs(p, TUCK)
    if "Tail" in P:
        p["Tail"] = {"r": (4.0 * wave(u, 1, 0.2), 0, 0)}
    return p


def walk(t):
    return fly(t, T["Walk"], 28, -8)            # TUNE: beat amplitude (deg), Body pitch (deg)


def run(t):
    return fly(t, T["Run"], 24, -12)


def eat(t):
    u = t / T["Eat"]
    p = {"Body": {"r": (6.0, 0, 0)}, "Head": {"r": (-18 + 4.0 * wave(u, 2), 0, 0)}}                 # TUNE peck
    wing_pose(p, 3.0)
    return planted(p)


def stand(body_t=(0, 0, 0), body_r=(0, 0, 0), head_r=(0, 0, 0), wing=2.0, tuck=None):
    """one-shot beat; tuck=None: feet planted while the Body is at or below its rest height (y <= 0), else the legs ride
    with it (feet leave the ground); a number tucks the legs by that many deg and lets them ride (under the ground)"""
    p = {"Body": {"t": body_t, "r": body_r}, "Head": {"r": head_r}}
    wing_pose(p, wing)
    if tuck is not None:
        return legs(p, tuck)
    return planted(p) if body_t[1] <= 0 else legs(p, 0.0)


def clips(rig_path):
    L, S = T["Celebrate"], T["Spawn"]
    out = [smooth.loop(ID, rig_path, "Idle", T["Idle"], idle, "Idle", markers=FX["Idle"]),
           smooth.loop(ID, rig_path, "Walk", T["Walk"], walk, "Movement"),
           smooth.loop(ID, rig_path, "Run", T["Run"], run, "Movement"),
           smooth.loop(ID, rig_path, "Eat", T["Eat"], eat, "Action")]
    out.append(smooth.oneshot(ID, rig_path, "Celebrate", [                                           # TUNE signature
        (0.0, stand()),
        (0.40 * L / 1.8, stand((0, -0.02 * H, 0), (4, 0, 0), (6, 0, 0), wing=6)),                     # crouch: planted
        (0.80 * L / 1.8, stand((0, 0.03 * H, 0), (-4, 0, 0), (-8, 0, 0), wing=60), FX["Celebrate"]),  # flap: feet up
        (1.30 * L / 1.8, stand((0, 0.01 * H, 0), (-1, 0, 0), (-3, 0, 0), wing=50)),
        (L, stand()),
    ]))
    out.append(smooth.oneshot(ID, rig_path, "Spawn", [                                               # TUNE signature
        (0.0, stand((0, -0.45 * H, 0), (10, 0, 0), (12, 0, 0), wing=0, tuck=TUCK), FX["Spawn"]),       # underground
        (EMERGE["Spawn"], stand((0, 0.03 * H, 0), (-3, 0, 0), (-4, 0, 0), wing=30)),                  # out, feet down
        (0.88 * S / 1.1, stand((0, -0.004 * H, 0), (1, 0, 0), (1, 0, 0), wing=6)),
        (S, stand()),
    ]))
    return out


if __name__ == "__main__":
    print(NOMINAL, EMERGE)
