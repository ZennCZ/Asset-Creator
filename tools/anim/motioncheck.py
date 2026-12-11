#!/usr/bin/env python3
"""Motion gate of a voxel animal: all six clips within motion_limits.json.

    python3 tools/anim/motioncheck.py "work/assets/animals/<Id>" [--biome <Biome>] [--size 28 --rig quadruped] [--json out.json]

Size and rig come from work/biomes/<Biome>/animals.json ("size", "rig"); --size /
--rig override them (animals outside the biome packs). Size class: S <= 22 studs, M <= 40, L above. Family: "flyer"
rigs use limits.flyer, every other rig limits.land. Chains for the lag test come from <animal>/clipcheck.json
"chains": [[parent, child], ...] (names that are not joints of the rig are an issue). Prints one line per clip, then
CLEAN or ISSUES (exit code 1).
One-shots (Celebrate, Spawn; spec 2026-11-24: they end at rest) must also
  - end within END_DEG / END_SHIFT of the rest pose, or within that of the range the Idle moves through (a flyer
    ends hovering). 3 deg: the Animator fades a one-shot out over ~0.1 s, so a 3 deg leftover moves at ~30 deg/s,
    the Idle wP95 limit; 1 % of the height is about the Idle breath bob (0.8 % H), so the hand-over does not pop;
  - move: some pose >= TRAVEL_DEG or >= TRAVEL_SHIFT away from the last one (an empty Celebrate passes every
    speed limit). 5 deg is ~6x the Idle breath rock (0.8 deg), 3 % H ~4x its bob; less reads as standing still.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import motion  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402

WORK = CFG.WORK

CLIPS = ("Idle", "Walk", "Run", "Eat", "Celebrate", "Spawn")
LIMITS = json.loads((HERE / "motion_limits.json").read_text(encoding="utf-8"))
BASELINE = json.loads((HERE / "deep_blue_baseline.json").read_text(encoding="utf-8"))["clips"]
CHECKS = (("wP95", "w_p95", "deg/s"), ("wMax", "w_max", "deg/s"), ("jerkP95", "jerk_ang_p95", "deg/s3"),
          ("seamJump", "seam_jump", "deg/s"), ("fMain", "f_main", "Hz"), ("fJointMax", "f_joint_max", "Hz"))
END_DEG, END_SHIFT = 3.0, 0.01        # one-shot end: deg, fraction of the rig height (see the module doc)
TRAVEL_DEG, TRAVEL_SHIFT = 5.0, 0.03  # one-shot motion minimum


def animal_data(aid: str, biome: str | None = None) -> dict | None:
    pattern = f"{biome}/animals.json" if biome else "*/animals.json"
    for f in sorted((WORK / "biomes").glob(pattern)):
        for a in json.loads(f.read_text(encoding="utf-8"))["animals"]:
            if a["id"] == aid:
                return a
    return None


def size_class(size: float) -> str:
    c = LIMITS["classes"]
    return "S" if size <= c["S"] else ("M" if size <= c["M"] else "L")


def family(rig: str) -> str:
    return "flyer" if rig == "flyer" else "land"


def check_clip(name: str, m: dict, cls: str, fam: str, chains=()) -> list[str]:
    lim = LIMITS[fam][name]
    issues = []
    if m["loop"] != LIMITS["loop"][name]:
        issues.append(f"loop is {m['loop']}, must be {LIMITS['loop'][name]}")
    L = m["length"]
    if "length" in lim:
        lo, hi = lim["length"]
        if not lo - 1e-3 <= L <= hi + 1e-3:
            issues.append(f"length {L:.2f} s outside {lo}-{hi} s")
    if "lengthMin" in lim and L < lim["lengthMin"][cls] - 1e-3:
        cadence = f", cadence {1 / L:.2f} Hz" if L > 0 else ""
        issues.append(f"length {L:.2f} s < {lim['lengthMin'][cls]} s (class {cls}{cadence})")
    if "minKeys" in lim and m["keys"] < lim["minKeys"]:
        issues.append(f"{m['keys']} keys per cycle < {lim['minKeys']}")
    if "keyGapMax" in lim and m["key_gap_max"] > lim["keyGapMax"]:
        issues.append(f"key gap {m['key_gap_max']:.3f} s > {lim['keyGapMax']} s")
    for key, field, unit in CHECKS:
        if key in lim and m.get(field) is not None and m[field] > lim[key]:
            issues.append(f"{field} {m[field]} {unit} > {lim[key]}")
    ratio_max = LIMITS["deepBlueJerkRatioMax"].get(fam, {}).get(name)
    base = BASELINE[name]["jerk_ang_p95"]
    if ratio_max is not None and m.get("jerk_ang_p95") is not None and m["jerk_ang_p95"] / base > ratio_max:
        issues.append(f"jerk {m['jerk_ang_p95'] / base:.1f}x the Deep Blue median > {ratio_max}x")
    lo, hi = LIMITS["chainLag"]
    parents = dict((c, p) for p, c in (chains or ()))
    for child, lag in (m.get("lag") or {}).items():
        if lag is not None and lag < 0:
            issues.append(f"{child} leads {parents.get(child, 'its parent')} by {-lag} cycle, want a lag of {lo}-{hi}")
        elif lag is not None and not lo <= lag <= hi:
            issues.append(f"{child} lags {lag} cycle, want {lo}-{hi}")
    if not m["loop"] and "end_rest_deg" in m:
        rest = (m["end_rest_deg"], m["end_rest_shift"])
        idle = (m["end_idle_deg"], m["end_idle_shift"]) if "end_idle_deg" in m else None
        if not any(g and g[0] <= END_DEG and g[1] <= END_SHIFT for g in (rest, idle)):
            where = f"ends {rest[0]:.1f} deg / {rest[1]:.3f} H from the rest pose"
            if idle:
                where += f" and {idle[0]:.1f} deg / {idle[1]:.3f} H outside the Idle range"
            issues.append(f"{where} (want <= {END_DEG:g} deg and <= {END_SHIFT:g} H from either)")
        if m["travel_deg"] < TRAVEL_DEG and m["travel_shift"] < TRAVEL_SHIFT:
            issues.append(f"hardly moves ({m['travel_deg']:.1f} deg, {m['travel_shift']:.3f} H from its last pose; "
                          f"want >= {TRAVEL_DEG:g} deg or >= {TRAVEL_SHIFT:g} H)")
    return issues


def run(animal: Path, size: float | None = None, rig: str | None = None, biome: str | None = None) -> dict:
    animal = Path(animal)
    aid = animal.name
    data = animal_data(aid, biome) or {}
    size = size if size is not None else data.get("size")
    rig = rig or data.get("rig")
    if size is None or rig is None:
        raise SystemExit(f"{aid}: size / rig unknown (not in work/biomes/*/animals.json); pass --size and --rig")
    cls, fam = size_class(size), family(rig)
    cfg_path = animal / "clipcheck.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
    R = motion.Rig.load(animal)
    rep = {"id": aid, "class": cls, "family": fam, "clips": {}, "issues": []}
    chains = []
    for c in cfg.get("chains", []):
        if not isinstance(c, (list, tuple)) or len(c) != 2:
            rep["issues"].append(f"clipcheck.json chain {c!r}: want [parent, child]")
            continue
        bad = [str(n) for n in c if n not in R.joints]
        if bad:
            rep["issues"].append(f"clipcheck.json chain {c[0]}/{c[1]}: {', '.join(bad)} is not a joint of the rig")
        else:
            chains.append(tuple(c))
    loaded = {}
    for name in CLIPS:
        path = animal / "anims" / f"{aid}_{name}.rbxmx"
        if not path.exists():
            rep["issues"].append(f"{name}: missing {path.name}")
            continue
        loaded[name] = motion.load_clip(path)
    for name, clip in loaded.items():
        loop = LIMITS["loop"][name]
        m = motion.metrics(R, clip, chains if loop else (), idle=loaded.get("Idle") if name != "Idle" else None)
        iss = check_clip(name, m, cls, fam, chains)
        rep["clips"][name] = {"metrics": m, "issues": iss}
        rep["issues"] += [f"{name}: {i}" for i in iss]
    return rep


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("animal")
    ap.add_argument("--biome")
    ap.add_argument("--size", type=float)
    ap.add_argument("--rig")
    ap.add_argument("--json")
    args = ap.parse_args()
    rep = run(Path(args.animal).resolve(), args.size, args.rig, args.biome)
    print(f"{rep['id']}: class {rep['class']}, {rep['family']}")
    for name, r in rep["clips"].items():
        m = r["metrics"]
        if "w_p95" in m:
            line = f"w95 {m['w_p95']:6.1f}  wmax {m['w_max']:6.1f}  jerk95 {m['jerk_ang_p95']:8d}"
        else:
            line = f"{'(nothing to sample)':42s}"
        print(f"  {name:9s} {m['length']:5.2f} s  keys {m['keys']:4d}  {line}  "
              + ("OK" if not r["issues"] else "; ".join(r["issues"])))
    for i in rep["issues"]:
        if i.split(":", 1)[0] not in rep["clips"]:
            print("  " + i)
    if args.json:
        Path(args.json).write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print("CLEAN" if not rep["issues"] else "ISSUES")
    sys.exit(1 if rep["issues"] else 0)


if __name__ == "__main__":
    main()
