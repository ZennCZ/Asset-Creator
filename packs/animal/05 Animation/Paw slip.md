---
tags: [animation, paws, slip, sliding, walk, run, nominal, clipcheck]
stage: 05 Animation
summary: Why paws slide in Walk or Run, how clipcheck measures the slip against NOMINAL and what fixes it.
updated: 2026-12-01
---
# Paw slip

> [!tldr]
> Paws slide when a stance paw does not move back at exactly the speed the animal moves forward. Each Walk / Run has a `NOMINAL` ground speed (from the gait in `anims.py`); `clipcheck.py` measures every stance paw against it (median ≤ 5 %, p95 ≤ 15 %) and the installer writes it on the model as `WalkClipSpeed` / `RunClipSpeed`. Move the animal at that speed × its scale and the paws stay planted.

## What the gate measures
- A paw is planted when its sole cells are within 0.12 cell of y 0 in two neighbouring frames (sampled at 120 fps).
- Slip = |paw speed − NOMINAL| / NOMINAL. Limits: median ≤ 5 %, p95 ≤ 15 %. Output: `SLIDING` next to the clip.
- Land animals must also stand: paws planted in at least 20 % of the paw-frames, and every ground part planted at least once (hovering paws used to pass because nothing slid).
- A land rig whose `anims.py` has no `NOMINAL` for Walk / Run is a finding.

## Causes and fixes
| Cause | Fix |
|---|---|
| Body roll or yaw drags the paws sideways (a 1.5° roll alone slid them ~20 %) [Measured] | keep `gait.lateral(...)` after the leg poses in walk(), run() and planted beats |
| The leg box is wider than its sole: the gait plants a box corner without a voxel | `smooth.legs_from_rig` takes each sole from the leg's lowest voxel row: keep using it |
| Stride too long for a compact rig: front and hind legs collide | `smooth.fit_gait` caps the stride; accept the cap or raise `lift` |
| The cycle was changed by stretching key times | change the template's length and let `fit_gait` recompute `NOMINAL` |
| The game plays Walk / Run faster than 1× (e.g. a speed made up from the height) | give the kit the real ground speed, `Kit.setMotion(model, "walk", studsPerSecond)`: it plays the clip at that speed ÷ (`WalkClipSpeed` × model scale), so 1× when the animal moves at `WalkClipSpeed` × scale |

[Measured] On older animals these fixes took the slip from 26–28 % down to 3.1–3.3 %.

## Commands
```bash
python3 tools/anim/clipcheck.py "work/assets/animals/<Id>" --clip Walk --verbose   # slip per paw, stance share
python3 -c "import sys; sys.path[:0] = ['tools/anim', 'work/assets/animals/<Id>']; import anims; print(anims.NOMINAL)"
```

Back to [[Start – Animation]] · symptoms list: [[Symptoms]].
