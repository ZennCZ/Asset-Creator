---
tags: [animation, motion, limits, deep-blue, baseline, jerk, timing]
stage: 05 Animation
summary: Where the motion limits come from (the Deep Blue baseline), the clip lengths per size class and how motioncheck judges speed and jerk.
updated: 2026-12-01
---
# Motion limits and Deep Blue

> [!tldr]
> "Deep Blue" is the reference set: 25 calm ocean animals whose motion felt right in the game. Their measured medians are in `tools/anim/deep_blue_baseline.json`, and `tools/anim/motion_limits.json` turns that feel into limits per clip for land animals and flyers: clip length, angular speed, jerk and the seam of a loop. `tools/anim/motioncheck.py` must print CLEAN for all six clips.

## The baseline [Measured]
- 25 animals of an earlier free ocean world ("Deep Blue"); Idle / Walk / Run measured from the game's procedural motion at the in-game cadence, Eat / Celebrate / Spawn from their clips.
- Per clip: `w_p95` and `w_max` (angular speed, deg/s) and `jerk_ang_p95`. Example: Idle w_p95 26.7, Walk 137.4, Run 335.4 deg/s.
- `motioncheck.py` divides a clip's jerk by the Deep Blue median and stops when it is over `deepBlueJerkRatioMax` (land Idle 25×, Walk 8×, Run 3×, one-shots 1×).

## Limits per clip (`motion_limits.json`)
| Clip | Length (s) | Land wP95 / wMax (deg/s) | Notes |
|---|---|---|---|
| Idle | 6–12 (template 8) | 30 / 150 | keys at most 1/29 s apart, jerk p95 ≤ 5000 |
| Walk | ≥ 1.0 / 1.1 / 1.2 (S / M / L) | 160 / 250 | ≥ 48 keys, loop seam ≤ 60° |
| Run | ≥ 0.6 / 0.7 / 0.8 | 350 / 550 | ≥ 48 keys, loop seam ≤ 120° |
| Eat | 1.0–1.2 | 220 | loops |
| Celebrate | 1.5–2.0 | 400 | one-shot, ends at rest |
| Spawn | 1.0–1.2 | 300 | one-shot, ends at rest |

Flyers get a higher Idle speed (wP95 90) and slightly shorter Walk / Run minimums. Size classes: S ≤ 22 studs < M ≤ 40 < L. Follow-through chains must lag 0.08–0.30 cycle.

Recommended lengths per size class are in `smooth.TIMING` (and `smooth.FLY_TIMING`); the templates use them.

## Working with the limits
- **Slower = longer cycle.** Raise `T["Walk"]` (or the beat times) and let `fit_gait` recompute the gait and `NOMINAL`. Never scale key times afterwards.
- **Jerk comes from sudden starts and stops.** Dense linear keys make jerk ≈ 120 × the angular acceleration, so a quick 22° head turn in Idle broke the jerk limit; 13°, or the same 20° with ramps of 1.2 s or more, passes [Measured].
- **Big moves need long eases, not fast ones.** Hold poses ≥ 0.5 s; ease in and out over ≥ 1.2 s in Idle.
- **Never edit the limits to pass.** They are the bar; change them only with a written reason in [[Decisions]].

Back to [[Start – Animation]].
