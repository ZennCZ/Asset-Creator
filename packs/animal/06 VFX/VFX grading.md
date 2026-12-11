---
tags: [vfx, grading, review, snapshots, score]
stage: 06 VFX
summary: Grade effects blind from three Studio snapshots per effect, because one snapshot scores low.
updated: 2026-12-01
---
# VFX grading

> [!tldr]
> Effects are graded blind like models, with the `vfx` rubric and the same bar of 8.5, but from Studio snapshots. One snapshot per effect gave low VFX scores (5.7–6.9), because a single frame shows either nothing or a blob. Take three snapshots per effect at 0.1, 0.4 and 0.9 s after it fires. This method is still [Unverified]: report the true result, even when it is under the bar.

## Method
1. Install the animal in Studio ([[Start – Roblox]]). Put a temporary copy of the model in a folder of your own (e.g. `Workspace.__FxReview`) away from everything else.
2. Camera at play distance: about 3.5 × the animal's height, slightly from above.
3. For each burst effect: `:Emit(<Burst>)`, then a snapshot at 0.1 s, 0.4 s and 0.9 s. A pulsing light: one snapshot at its brightest. A motion emitter (`flowertrail`): enable it for 1.5 s, then the three snapshots.
4. Save the frames in one folder per animal; write down the particle count of each burst.
5. Delete only your own temporary folder.

## Commands
```bash
python3 tools/review/make_review_pack.py "work/assets/animals/<Id>" --round v1 --kinds vfx --vfx "<folder with the frames>"
# 3 raters as in _templates/Rater dispatch.md, then:
python3 tools/review/review_median.py "work/assets/animals/<Id>" --round v1
```
The round name `v1` keeps effect rounds apart from model and animation rounds. At most 2 fix rounds; fixes go into `animals.json` (colour, burst, kind) or into the kind's branch of the installer, then bundle, install and new snapshots.

## Why one snapshot fails [Measured]
- The burst has not started (an empty frame) or the particles overlap into one blob.
- Reviewers cannot judge the three tones, the motion or the fade from one frame.

Back to [[Start – VFX]] · [[Start – Grading]].
