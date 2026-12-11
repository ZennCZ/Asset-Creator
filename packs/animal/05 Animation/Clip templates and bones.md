---
tags: [animation, templates, bones, skeleton, markers, clipcheck]
stage: 05 Animation
summary: The three clip templates, the bone names they assume, effect markers and the clipcheck.json fields.
updated: 2026-12-01
---
# Clip templates and bones

> [!tldr]
> `tools/anim/templates/` has a quadruped, a hovering flyer and a standing bird. Each reads the pivots from `rig.json`, so it runs on any rig that uses its bone names: Body, Head, LegFL / LegFR / LegBL / LegBR, Neck, EarL / EarR, Tail1..Tail3, Wing*L / Wing*R. A skeleton with other names (three tails, extra limbs) needs edits in `anims.py`. Effects fire from `Fx` markers named like the `fx` entries in `animals.json`.

## Which template
| Template | Body plan | Bones it looks for |
|---|---|---|
| `quadruped.py` | four legs | Body, Head, LegFL, LegFR, LegBL, LegBR; optional Neck, EarL / EarR, Tail1..Tail3 |
| `flyer.py` | hovering insect | Body, Head, wings named `Wing*` ending in L / R (WingFL / WingFR / WingBL / WingBR or WingL / WingR); optional Antenna*, Tail* |
| `bird.py` | standing bird that flies in Walk / Run | Body, Head, WingL / WingR, LegL / LegR; optional Tail and ornaments that follow the Head |

- A bird is a `flyer` in `animals.json` (motion limits for flyers) but uses `bird.py`.
- Flyer: hind wings (a "B" after "Wing") trail by 0.08 cycle; a wing that flaps the wrong way in the preview → `FLAP_SIGN = -1`. Walk / Run are flight: one wing beat per cycle.
- Bird: stands in Idle / Eat, flies in Walk / Run with the legs tucked, lands for Celebrate / Spawn. Never fold a wing below its rest pose (it swings through the Body).
- Quadruped: `gait.lateral()` keeps the stance paws under the hips when the Body rolls or yaws, and `pose_at(..., plant=None)` lets the legs ride with the Body under the ground or in the air. Keep both when you edit.

## Other skeletons [Rule of thumb]
- **More tails** (e.g. three tails of two links each): the quadruped template only finds Tail1..Tail3 as one chain. Replace `TAILS` and the tail loop in `pose_at()` with one `smooth.chain([...])` call per tail.
- **A head without a Neck:** the whole look goes into the Head and Idle jerk gets closer to its limit: keep the template's smaller look angle.
- **Decorative bones** (glasses, a crown, a lantern): they follow their parent; list them as `static` pairs in `clipcheck.json`.
- **Other body plans** (snakes, fish, two legs): no template ships [Unverified]: write one on the same helpers (`smooth`, `gait`).

## Poses and keys
- A pose is a joint offset = `Motor6D.Transform`: translation in studs, rotation in degrees, R = Rx · Ry · Rz.
- Positive `rx` lifts the front (head up); front legs swing back with negative `rx`, hind legs forward with positive [Measured].
- Loops get dense Linear keys (`smooth.loop`); one-shots get few CubicV2 InOut keys (`smooth.oneshot`), editable later in the Animation Editor.
- Follow-through: tails, ears, manes and antennae ride on `smooth.chain(..., lag=0.13)`; list the pairs as `chains` so `motioncheck.py` demands a lag of 0.08–0.30 cycle.

## Effect markers
- One-shots: `FX["Celebrate"] = [("Fx", "FxBurst")]` marks one beat of `smooth.oneshot`.
- Loops: `(time, "Fx", "FxName")` in `smooth.loop(..., markers=[...])` (the bird's `FX["Idle"]` feeds this).
- Lights with `pulse` and emitters with `motion` run by themselves: no marker.
- Other markers (e.g. `("Land", "")` where a jump lands) are data for your own game code; the kit ignores them.

## clipcheck.json
```json
{"static": [["Glasses", "Head"]], "ground": ["LegFL", "LegFR", "LegBL", "LegBR"],
 "chains": [["Tail1", "Tail2"]], "emerge": {"Spawn": 0.66}}
```
- `static`: [decorative bone, parent] pairs never checked against each other.
- `ground`: parts whose lowest voxels must stay on the ground (default: every `Leg*`).
- `emerge`: the Spawn starts under the ground on purpose; copy the template's `EMERGE` time (quadruped and bird templates; a flyer needs none). Print it from the vault root: `python3 -c "import sys; sys.path[:0] = ['tools/anim', 'work/assets/animals/<Id>']; import anims; print(anims.EMERGE)"`.
- `"slip": false` turns the paw-slip check off: only for animals that never walk on the ground.

Back to [[Start – Animation]].
