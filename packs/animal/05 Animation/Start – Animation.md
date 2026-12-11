---
tags: [hub, animation, clips, keyframesequence, finish]
stage: 05 Animation
summary: Make the six slow, smooth clips from a template and pass the whole gate with tools/anim/finish.py.
updated: 2026-12-01
---
# Start – Animation

> [!tldr]
> Every animal gets six KeyframeSequence clips: Idle, Walk, Run, Eat, Celebrate and Spawn. Copy the clip template of its body plan to `anims.py`, tune the numbers marked `TUNE`, write the signature poses into Idle / Eat / Celebrate / Spawn, and run `tools/anim/finish.py` until it prints `FINISH OK`. Clips are calm and smooth like the Deep Blue reference animals: to slow a clip down, lengthen its cycle; never stretch it in time.

## Inputs → Outputs
| In (`work/assets/animals/<Id>/`) | Out |
|---|---|
| `rig.json`, `spec.json` from the build | `anims.py` (from `tools/anim/templates/<template>.py`) |
| `animals.json`: size, rig, fx names | `anims/<Id>_<Clip>.rbxmx` × 6 |
| | `clipcheck.json` (static pairs, ground parts, chains, emerge) |
| | `anims/preview/<Id>_<Clip>_strip.png`, `.mp4`, `_big.png` (review evidence) |
| | `finish.json` (every gate step with ok / reason) |

Read next:
- [[Clip templates and bones]]: which template, the bone names it assumes, markers, `clipcheck.json`.
- [[Motion limits and Deep Blue]]: clip lengths, speed and jerk limits, where the numbers come from.
- [[Paw slip]]: `NOMINAL` ground speed, why paws slide and how the gate catches it.
- [[Clip review lessons]]: what blind reviewers reward, with numbers.

## Commands
```bash
cp tools/anim/templates/quadruped.py "work/assets/animals/<Id>/anims.py"   # after the first build; flyer.py / bird.py
# anims.py: set ID, SIZE (animals.json "size"), FX; tune the TUNE lines and the signature beats
python3 tools/anim/finish.py "work/assets/animals/<Id>" --fast              # tuning loop: build kfs clipcheck motioncheck mutations
python3 tools/anim/finish.py "work/assets/animals/<Id>" --fast --from kfs   # clip-only changes: skips the build
python3 tools/anim/finish.py "work/assets/animals/<Id>"                     # final: + icons, preview, bigsheet -> FINISH OK
python3 tools/anim/finish.py "work/assets/animals/<Id>" --clips-only        # re-tune the clips of a finished animal (model files stay)
python3 tools/anim/showcase.py "work/assets/animals/<Id>"                   # optional: showcase mp4 for Discord (< 10 MB, 1080p60)
```
`finish.py` stops at the first failing step, prints its last lines and writes `finish.json`, which `tools/review/make_review_pack.py` reads. The single tools, when you need one: `python3 tools/anim/kfs.py`, `clipcheck.py`, `motioncheck.py`, `preview.py`, `bigsheet.py` (each takes `"work/assets/animals/<Id>"`).

Before you report: look at your own `anims/preview/*_big.png`. Two frames that look alike is a score of 1 on the timing criteria.

## Example images
Every finished animal keeps the evidence of this stage in `work/assets/animals/<Id>/`: the six big clip sheets, the strips and the `finish.json` it passed with.

## Common mistakes
- **Stretching a clip in time** to make it slower. Lengthen the cycle in the template instead (`T["Walk"]`, the gait recomputes `NOMINAL`): a stretched clip slides the paws and breaks the motion limits.
- **Playing Walk / Run faster than 1×.** Move the animal at `WalkClipSpeed` × model scale studs per second; the kit then plays the clip at 1× (see [[Paw slip]]).
- **Keys that turn 180° at once.** Split big turns so neighbouring keys differ by less than 30°; `kfs.py` warns about jumps over 60°.
- **Editing `motion_limits.json` to pass.** The limits are the bar. Change a clip, not the limit.
- **A one-shot that does not end at rest.** Celebrate and Spawn must end within 3° and 1 % of the height of the rest pose, or the hand-over to Idle pops.
- **Walk and Run alike at preview size.** Run needs more pitch, a bigger bob, a longer stride and a flight phase.
- **Only `--fast` before review.** `make_review_pack.py` refuses a stale or incomplete gate: run the full `finish.py` right before it.

## Checklist
- [ ] `anims.py` from the right template; `ID`, `SIZE`, `FX` set; signature poses in Idle / Eat / Celebrate / Spawn
- [ ] `clipcheck.json` with `static`, `ground`, `chains` and `emerge` (the template's `EMERGE`; quadruped and bird templates, a flyer needs none)
- [ ] `motioncheck` and `clipcheck` CLEAN for all six clips, paw slip within limits
- [ ] Full `finish.py` run: `FINISH OK`
- [ ] Own look at the `*_big.png` sheets: clear, different, held poses
