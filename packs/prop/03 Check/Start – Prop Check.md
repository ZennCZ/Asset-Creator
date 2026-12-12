---
tags: [hub, prop, check, gate, grading, review, roblox]
stage: 03 Check
summary: Gate a prop with tools/prop/check.py, grade it blind with three Sonnet raters and the median, then export and install it as a MeshPart.
updated: 2026-12-12
---
# Start – Prop Check

> [!tldr]
> A prop is done when `tools/prop/check.py` prints `PROP OK` and three blind Sonnet raters give a median of at least 8.5 for the model. At most two fix rounds; then the user decides. Export and install go through the shared hubs, as a MeshPart with the `CollisionFidelity` from `asset.json` (PBR adds a SurfaceAppearance), and every ~10 props the lessons go into [[Recipes – Props]].

Before: [[Start – Prop Build]]. Shared stages: [[Start – Grading]], [[Start – Exports]], [[Start – Roblox]].

## Inputs → Outputs
| In (in `work/assets/prop/<slug>/`) | Out |
|---|---|
| `model.blend`, `asset.json` | `gate.json` (`ok`, `failures`, `modelSha256`, `measured`: tris vs class target/ceiling and style budget, size, collision, materials, textures), `renders/*.png` (`_front`, `_three_quarter`, straight `_top`, `_silhouette_front/side/three_quarter`, `_silhouettes_64` strip) |
| `gate.json` with `"ok": true`, `renders/*.png` | `review/round<N>/prompt.md`, `pack.json` |
| Three rater answers `review/round<N>/r1..r3.json` | `review/round<N>/median.json`, `fix.md`, a line in `work/assets/scores.jsonl` |
| The passed prop | exports in `work/exports/`, a MeshPart in Studio |

## Commands
```bash
python3 tools/prop/check.py "work/assets/prop/<slug>"                         # PROP OK or the failures
python3 tools/review/make_asset_review.py "work/assets/prop/<slug>" --round 1 --kinds model
# start 3 Sonnet raters in ONE message with _templates/Rater dispatch.md and review/round1/prompt.md, then:
python3 tools/review/review_median.py "work/assets/prop/<slug>" --round 1 --log "<cycle>"   # --log on the final round
```
`make_asset_review.py` refuses an asset without an ok `gate.json`. The gate stores the `modelSha256` of the checked `model.blend`: run it again after every fix, so the raters never grade an old model.

**Fix round** (at most 2): send `review/round<N>/fix.md` to the same builder with the fix part of `_templates/Builder dispatch.md`; it fixes only what is named, runs the gate, and you run `make_asset_review.py --round <N+1>` and the raters again. After two rounds below 8.5 the user decides (accept, change the brief, or drop).

**Export and install:** `python3 tools/prop/export.py work/assets/prop/<slug>` writes FBX, GLB and OBJ (+ texture) to `work/exports/prop/<slug>/` and prints `EXPORT OK` (only for the model the gate passed; it re-imports the GLB and refuses local folder names) [Measured, Tidewood Chest 2026-12-12]; [[Start – Exports]] for other engines, [[Start – Roblox]] for the upload (only after the user's Restricted confirmation) and the install: a MeshPart from `model.fbx`, `CollisionFidelity` = `asset.json` `collision`, anchored where it stands; PBR maps go on a SurfaceAppearance (`ColorMap`, `NormalMap`, `RoughnessMap`, `MetalnessMap`).

## Common mistakes
- **Grading before the gate.** Raters see only the gate's renders; a missing or failed `gate.json` blocks the review pack.
- **Raters one by one.** Start all three in one message, the same prompt, blind.
- **Fixing every note.** Fix only the three weakest criteria in `fix.md`; more rounds cost more than they gain.
- **Precise collision on decoration.** Box or Hull; decoration gets CanCollide, CanTouch, CanQuery off [Docs].
- **Uploading without the Restricted OK.** The hard rule holds at every autonomy level ([[AGENTS]]).

## Checklist
- [ ] `PROP OK` from a gate run after the last change to `model.blend`
- [ ] Three blind raters in one message, median ≥ 8.5 (or the user decided after 2 rounds)
- [ ] `--log` on the final round
- [ ] Exports verified; installed as a MeshPart with the right `CollisionFidelity`
- [ ] Every ~10 props: defaults, pre-empts and fixes added to [[Recipes – Props]]
