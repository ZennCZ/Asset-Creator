#!/usr/bin/env python3
"""One command for an animal's whole gate; stops at the first failure.

    python3 tools/anim/finish.py "work/assets/animals/<Id>"               # build kfs clipcheck motioncheck mutations icons preview bigsheet
    python3 tools/anim/finish.py "work/assets/animals/<Id>" --fast        # without icons, preview, bigsheet (quick tuning loop)
    python3 tools/anim/finish.py "work/assets/animals/<Id>" --from kfs    # start at a step
    python3 tools/anim/finish.py "work/assets/animals/<Id>" --clips-only  # kfs clipcheck motioncheck preview bigsheet:
                                                                     # re-tuning clips of a finished animal, never
                                                                     # build / mutations / icons (model files stay)
    python3 tools/anim/finish.py "work/assets/animals/<Id>" --clips-only --fast   # kfs clipcheck motioncheck

Writes <animal>/finish.json ({step: {"ok", "seconds", "reason", "tail"}}, only the steps of this run) and prints one
line per step, then FINISH OK or FINISH FAILED (exit code 1). A plan with nothing to run (--from icons --fast) or a
--from step outside --clips-only is an argument error (exit code 2, finish.json untouched). Mutation atlases and icons
always come from the build of the same run.

Each step's output is judged, not only its exit code: build = last JSON summary line without issues and <= 3 atlas
pages; kfs = 6 clip lines named <folder>_<Clip> (Idle Walk Run Eat Celebrate Spawn) without issues; clipcheck /
motioncheck = last line CLEAN; icons = Blender exits non-zero on a Python error (--python-exit-code 1) and the
script printed ICON_OK; bigsheet = all 6 <folder>_<Clip>_big.png made. Lines that are not JSON objects (e.g. a dict
repr printed by anims.py) are ignored.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "common"))
import config as CFG  # noqa: E402

BLENDER = CFG.blender()
STEPS = ("build", "kfs", "clipcheck", "motioncheck", "mutations", "icons", "preview", "bigsheet")
SLOW = ("icons", "preview", "bigsheet")
CLIP_STEPS = ("kfs", "clipcheck", "motioncheck", "preview", "bigsheet")  # --clips-only: model files are not rewritten
CLIPS = ("Idle", "Walk", "Run", "Eat", "Celebrate", "Spawn")


def plan(start: str | None, fast: bool, clips_only: bool = False) -> list[str]:
    """Steps to run in order; ValueError when the options make no sense"""
    if clips_only and start and start not in CLIP_STEPS:
        raise ValueError(f"--from {start} conflicts with --clips-only (its steps: {' '.join(CLIP_STEPS)})")
    steps = list(STEPS[STEPS.index(start):] if start else STEPS)
    steps = [s for s in steps if not (fast and s in SLOW) and not (clips_only and s not in CLIP_STEPS)]
    if not steps:
        raise ValueError(f"nothing to run (--from {start}" + (" --fast" if fast else "")
                         + (" --clips-only" if clips_only else "") + ")")
    return steps


def command(step: str, animal: Path) -> list[str]:
    a, py = str(animal), sys.executable
    return {
        "build": [py, str(ROOT / "tools/voxel/build.py"), str(animal / "spec.json")],
        "kfs": [py, str(ROOT / "tools/anim/kfs.py"), a],
        "clipcheck": [py, str(ROOT / "tools/anim/clipcheck.py"), a],
        "motioncheck": [py, str(ROOT / "tools/anim/motioncheck.py"), a],
        "mutations": [py, str(ROOT / "tools/voxel/mutations.py"), a, "--world", "Spectral"],
        # -b -P exits 0 after a Python exception: --python-exit-code 1 (before -P) makes it fail
        "icons": [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", str(animal / f"{animal.name}.blend"),
                  "-P", str(ROOT / "tools/voxel/blender_icon.py"),
                  "--", a, "atlas_Golden.png", "atlas_Crystal.png", "atlas_Spectral.png"],
        "preview": [py, str(ROOT / "tools/anim/preview.py"), a],
        "bigsheet": [py, str(ROOT / "tools/anim/bigsheet.py"), a],
    }[step]


def _objects(lines: list[str]) -> list[dict]:
    """JSON objects among the output lines; anything else (dict reprs, broken lines) is skipped"""
    out = []
    for ln in lines:
        if not ln.lstrip().startswith("{"):
            continue
        try:
            j = json.loads(ln)
        except ValueError:
            continue
        if isinstance(j, dict):
            out.append(j)
    return out


def judge(step: str, rc: int, out: str, aid: str) -> str | None:
    """None when the step passed, else a short reason. aid = the animal folder name (clips are <aid>_<Clip>)"""
    if rc != 0:
        return f"exit code {rc}"
    lines = [ln for ln in out.splitlines() if ln.strip()]
    if step == "build":
        js = [j for j in _objects(lines) if "issues" in j]
        if not js:
            return "no build summary line"
        if js[-1]["issues"]:
            return "; ".join(js[-1]["issues"])
        if js[-1].get("pages", 1) > 3:
            return f"{js[-1]['pages']} atlas pages > 3"
    elif step == "kfs":
        js = [j for j in _objects(lines) if "clip" in j]
        if len(js) != 6:
            return f"{len(js)} clips, want 6"
        want = [f"{aid}_{c}" for c in CLIPS]
        names = [j["clip"] for j in js]
        if sorted(names) != sorted(want):
            wrong = [n for n in names if n not in want]
            missing = [w for w in want if w not in names]
            return (f"clip names want {aid}_<Clip>: " + (f"unexpected {', '.join(wrong)}; " if wrong else "")
                    + f"missing {', '.join(missing)}")
        bad = [f"{j['clip']}: {'; '.join(j['issues'])}" for j in js if j.get("issues")]
        if bad:
            return " | ".join(bad)
    elif step in ("clipcheck", "motioncheck"):
        if not lines or lines[-1] != "CLEAN":
            return lines[-1] if lines else "no output"
    elif step == "icons":
        if "ICON_OK" not in (ln.strip() for ln in lines):
            return "no ICON_OK (icon script did not finish)"
    elif step == "bigsheet":
        line = next((ln.strip() for ln in reversed(lines) if ln.startswith("bigsheets:")), None)
        if line is None:
            return "no bigsheets line"
        made = {s.strip() for s in line[len("bigsheets:"):].split(",")}
        missing = [f"{aid}_{c}_big.png" for c in CLIPS if f"{aid}_{c}_big.png" not in made]
        if len(missing) == len(CLIPS):
            return line  # "bigsheets: none (run tools/anim/preview.py first)"
        if missing:
            return "missing " + ", ".join(missing)
    return None


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="the whole gate of one animal, step by step")
    ap.add_argument("animal")
    ap.add_argument("--fast", action="store_true", help="skip the slow steps (icons, preview, bigsheet)")
    ap.add_argument("--from", dest="start", choices=STEPS)
    ap.add_argument("--clips-only", action="store_true", help="only clip steps (kfs clipcheck motioncheck preview bigsheet)")
    args = ap.parse_args(argv)
    try:
        steps = plan(args.start, args.fast, args.clips_only)
    except ValueError as e:
        ap.error(str(e))
    animal = Path(args.animal).resolve()
    report, ok = {}, True
    for step in steps:
        t0 = time.time()
        r = subprocess.run(command(step, animal), cwd=ROOT, capture_output=True, text=True)
        out = r.stdout + ("\n" + r.stderr if r.returncode else "")
        reason = judge(step, r.returncode, r.stdout if not r.returncode else out, animal.name)
        secs = round(time.time() - t0, 1)
        report[step] = {"ok": reason is None, "seconds": secs, "reason": reason, "tail": out.strip().splitlines()[-12:]}
        print(f"{step:12s} {'OK  ' if reason is None else 'FAIL'} {secs:6.1f} s  {reason or ''}")
        if reason is not None:
            ok = False
            print("\n".join("    " + ln for ln in report[step]["tail"]))
            break
    (animal / "finish.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("FINISH OK" if ok else "FINISH FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
