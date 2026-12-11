"""Template clips of a quadruped (calm and smooth like Deep Blue).

Copy to work/assets/animals/<Id>/anims.py, set ID and SIZE (animals.json), then tune the numbers marked TUNE and replace the
Eat / Celebrate / Spawn beats with the animal's signature. Pivots come from rig.json next to this file, so it runs on
any rig with Body, Head and LegFL / LegFR / LegBL / LegBR (optional Neck, EarL / EarR, Tail1..Tail3).
Copy EMERGE into <Id>/clipcheck.json ("emerge": {"Spawn": <seconds>}): the Spawn starts below the ground on purpose.

    python3 tools/anim/kfs.py "work/assets/animals/<Id>"          # -> anims/<Id>_<Clip>.rbxmx
    python3 tools/anim/motioncheck.py "work/assets/animals/<Id>"  # CLEAN
    python3 tools/anim/clipcheck.py "work/assets/animals/<Id>"    # CLEAN (paw slip, leg burial, paw sink)

Legs: smooth.legs_from_rig takes the pivots from rig.json and each sole from the leg's lowest voxel row in spec.json
next to this file (a thigh wider than the hoof no longer makes the paws hover); smooth.fit_gait = dict(...) with the
stride capped where the front and hind leg of a side would collide (compact rigs, e.g. Run 0.75 HIP).
Paws: gait.legs / gait.leg_ik plant them in y and z, gait.lateral keeps their x under a rolling / yawing Body (walk(),
run(), planted() call it; keep it there when you add roll or yaw). One-shot beats (pose_at) plant the paws only while
the Body stays within PLANT_MAX of its rest height; below the ground or in the air the legs ride with the Body, tucked.
Idle beats are fractions of T["Idle"], so the Idle length can change without breaking the loop.
"""
import json
from pathlib import Path

import gait
import smooth
from gait import wave

ID = "Template"
SIZE = 28
FX = {"Celebrate": [], "Spawn": []}     # one-shot beat markers: [("Fx", "<FxName from animals.json>")]

HERE = Path(__file__).resolve().parent
RIG = json.loads((HERE / "rig.json").read_text(encoding="utf-8"))
P = RIG["parts"]
H = RIG["root"]["size"][1]
T = smooth.TIMING[smooth.size_class(SIZE)]
BODY_PIVOT = tuple(P["Body"]["pivot"])
LEGS = smooth.legs_from_rig(RIG)
HIP = sum(v[0][1] for v in LEGS.values()) / len(LEGS)
TAILS = [n for n in ("Tail1", "Tail2", "Tail3") if n in P]
# fit_gait = dict(...) with the stride capped where the front and hind leg of a side would collide (compact rigs)
WALK = smooth.fit_gait(RIG, LEGS, length=T["Walk"], duty=0.62, stride=0.50 * HIP, lift=0.08 * HIP, ramp=0.3,  # TUNE
                       phase={"LegBL": 0.0, "LegFL": 0.25, "LegBR": 0.5, "LegFR": 0.75})
RUN = smooth.fit_gait(RIG, LEGS, length=T["Run"], duty=0.40, stride=0.80 * HIP, lift=0.13 * HIP, ramp=0.3,     # TUNE
                      phase={"LegBL": 0.0, "LegBR": 0.08, "LegFL": 0.42, "LegFR": 0.50})
NOMINAL = {"Walk": gait.ground_speed(WALK), "Run": gait.ground_speed(RUN)}
STILL = dict(phase={k: 0.0 for k in LEGS}, stride=0.0, lift=0.0, duty=0.5)
# without a Neck the whole turn goes into the Head and digs it into the Body: smaller defaults
# (a head set deep in the Body needs even less)
GRAZE = -26 if "Neck" in P else -14         # TUNE Eat head pitch (deg)
LOOK = (13, 4) if "Neck" in P else (10, 3)  # TUNE Idle look R / L: (yaw, roll) deg
PLANT_MAX = 0.04 * H        # TUNE: a one-shot beat plants the paws while |Body y| <= this (studs)
FOLD = 10                   # TUNE: deg the legs tuck in off the ground (front paws back, hind paws forward)
SPAWN_LAND = 0.65 / 1.1     # Spawn: share of the clip at which the paws reach the ground
EMERGE = {"Spawn": round(SPAWN_LAND * T["Spawn"], 3)}   # -> clipcheck.json "emerge"


def planted(p):
    """paws stay on their rest spots whatever the Body does"""
    gait.legs(p, 0.0, STILL, LEGS, BODY_PIVOT)
    return gait.lateral(p, LEGS, BODY_PIVOT)


def tucked(p, fold=FOLD):
    """legs ride with the Body (in the air or below the ground), folded under it"""
    for n, (pivot, _, _) in LEGS.items():
        p[n] = {"r": (-fold if pivot[2] < BODY_PIVOT[2] else fold, 0, 0)}
    return p


def head(p, rx, ry, rz):
    """turn split between Neck and Head when there is a neck"""
    if "Neck" in P:
        p["Neck"] = {"r": (rx * 0.5, ry * 0.45, rz * 0.3)}
        p["Head"] = {"r": (rx * 0.5, ry * 0.55, rz * 0.7)}
    else:
        p["Head"] = {"r": (rx, ry, rz)}


def idle(t):
    u = t / T["Idle"]                   # every beat below is a share of the loop (8 s: look R 1.0-4.3 s, L 4.6-7.8 s)
    p = {"Body": {"t": (0, 0.008 * H * wave(u, 2), 0), "r": (0.8 * wave(u, 2, 0.1), 0, 0)}}          # TUNE breath
    # look R, then a smaller glance L; 1.3 s eases keep the Head inside the Idle jerk limit even without a Neck
    look = smooth.hold(u, 0.125, 0.2875, 0.375, 0.5375) - 0.75 * smooth.hold(u, 0.575, 0.7375, 0.8125, 0.975)
    head(p, 2.0 * wave(u, 2, 0.15), LOOK[0] * look, LOOK[1] * look)
    for ear, f0, s in (("EarL", 0.3375, 1), ("EarR", 0.775, -1)):                                   # ear flicks
        if ear in P:
            p[ear] = {"r": (0, 0, s * 10 * smooth.hold(u, f0, f0 + 0.0375, f0 + 0.05, f0 + 0.1))}
    p.update(smooth.chain(TAILS, amp=6, u=u, k=2, lag=0.13, axis=1))
    return planted(p)


def walk(t):
    u = t / WALK["length"]
    p = {"Body": {"t": (0, 0.012 * H * wave(u, 2, 0.1), 0), "r": (1.5 * wave(u, 2, 0.35), 0, 1.5 * wave(u, 1))}}
    head(p, -2.0 * wave(u, 2, 0.45), 0, -1.5 * wave(u, 1, 0.1))
    p.update(smooth.chain(TAILS, amp=7, u=u, k=1, lag=0.13, axis=1))
    gait.legs(p, u, WALK, LEGS, BODY_PIVOT)
    return gait.lateral(p, LEGS, BODY_PIVOT)                         # the Body roll must not slide the paws sideways


def run(t):
    u = t / RUN["length"]
    # a bound rocks: highest in the flight (u ~0.95), front up while the fore legs swing (u ~0.18), rear up while the
    # hind legs swing (u ~0.68), so the kneeless swing legs stay out of the belly (clipcheck leg burial)
    p = {"Body": {"t": (0, 0.025 * H * wave(u, 1, 0.7), 0), "r": (5.0 * wave(u, 1, 0.93), 0, 0)}}
    head(p, -4.0 * wave(u, 1, 0.08), 0, 0)                                                           # 0.15 behind
    p.update(smooth.chain(TAILS, amp=8, u=u, k=1, lag=0.13, axis=0))
    gait.legs(p, u, RUN, LEGS, BODY_PIVOT)
    return gait.lateral(p, LEGS, BODY_PIVOT)


def eat(t):
    u = t / T["Eat"]
    p = {"Body": {"r": (-3.0, 0, 0)}}
    head(p, GRAZE + 3.0 * wave(u, 2), 0, 0)                                                          # TUNE graze + chew
    p.update(smooth.chain(TAILS, amp=4, u=u, k=1, lag=0.13, axis=1))
    return planted(p)


def pose_at(body_t, body_r, head_r=(0, 0, 0), tail=0.0, plant=None):
    """one-shot beat; plant=None: paws planted while |Body y| <= PLANT_MAX, else (below the ground / in the air)
    the legs ride with the Body, tucked by FOLD; True / False force either"""
    p = {"Body": {"t": body_t, "r": body_r}}
    head(p, *head_r)
    for i, n in enumerate(TAILS):
        p[n] = {"r": (tail * (1 + 0.25 * i), 0, 0)}
    if plant is None:
        plant = abs(body_t[1]) <= PLANT_MAX
    return planted(p) if plant else tucked(p)


def clips(rig_path):
    L = T["Celebrate"]
    S = T["Spawn"]
    out = [smooth.loop(ID, rig_path, "Idle", T["Idle"], idle, "Idle"),
           smooth.loop(ID, rig_path, "Walk", WALK["length"], walk, "Movement"),
           smooth.loop(ID, rig_path, "Run", RUN["length"], run, "Movement"),
           smooth.loop(ID, rig_path, "Eat", T["Eat"], eat, "Action")]
    out.append(smooth.oneshot(ID, rig_path, "Celebrate", [                                           # TUNE signature
        (0.0, {}),
        (0.30 * L / 1.8, pose_at((0, -0.03 * H, 0), (4, 0, 0), (6, 0, 0), -6)),                      # crouch
        (0.62 * L / 1.8, pose_at((0, 0.10 * H, 0), (-6, 0, 0), (-8, 0, 0), 14), FX["Celebrate"]),    # hop: legs tuck
        (0.95 * L / 1.8, pose_at((0, -0.02 * H, 0), (3, 0, 0), (4, 0, 0), -4), [("Land", "")]),
        (1.30 * L / 1.8, pose_at((0, 0.005 * H, 0), (-1, 0, 0), (-2, 0, 0), 3)),
        (L, {}),
    ]))
    out.append(smooth.oneshot(ID, rig_path, "Spawn", [                                               # TUNE signature
        (0.0, pose_at((0, -0.5 * H, 0), (8, 0, 0), (10, 0, 0), 0), FX["Spawn"]),                    # underground
        (EMERGE["Spawn"], pose_at((0, 0.03 * H, 0), (-3, 0, 0), (-4, 0, 0), 6)),                     # paws land
        (0.90 * S / 1.1, pose_at((0, -0.005 * H, 0), (1, 0, 0), (1, 0, 0), -2)),
        (S, {}),
    ]))
    return out


if __name__ == "__main__":
    print(NOMINAL)
