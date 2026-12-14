---
tags: [hub, prop, check, gate, grading, review, roblox]
stage: 03 Check
summary: Gate a prop with tools/prop/check.py, grade it blind with three Sonnet raters and the median, export it, upload it as Restricted with prop_upload.py and install it with prop_bundle.py + InstallProp.
updated: 2026-12-14
---
# Start – Prop Check

> [!tldr]
> A prop is done when `tools/prop/check.py` prints `PROP OK` and three blind Sonnet raters give a median of at least 8.5 for the model. At most two fix rounds; then the user decides. Then `tools/prop/export.py` (`EXPORT OK`), `tools/upload/prop_upload.py` (only after the user's Restricted OK) and `tools/roblox/prop_bundle.py` + `InstallProp` build a Model of MeshParts in `ServerStorage.PropSource.<Name>` (opaque with the `CollisionFidelity` from `asset.json`, glass, neon, PointLight, fx); every ~10 props the lessons go into [[Recipes – Props]].

Before: [[Start – Prop Build]]. Shared stages: [[Start – Grading]], [[Start – Exports]], [[Start – Roblox]].

## Inputs → Outputs
| In (in `work/assets/prop/<slug>/`) | Out |
|---|---|
| `model.blend`, `asset.json` | `gate.json` (`ok`, `failures`, `modelSha256`, `measured`: tris vs class target/ceiling and style budget, size, collision, materials, textures; voxel: objects, pages, glass, neon, light, fx), `renders/*.png` (`_front`, `_three_quarter`, straight `_top`, `_silhouette_front/side/three_quarter`, `_silhouettes_64` strip) |
| `gate.json` with `"ok": true`, `renders/*.png` | `review/round<N>/prompt.md`, `pack.json` |
| Three rater answers `review/round<N>/r1..r3.json` | `review/round<N>/median.json`, `fix.md`, a line in `work/assets/scores.jsonl` |
| The passed prop | exports in `work/exports/prop/<slug>/`, ids in `work/assets/ledger.json`, a Model of MeshParts in `ServerStorage.PropSource.<Name>` |

## Commands
```bash
python3 tools/prop/check.py "work/assets/prop/<slug>"                         # PROP OK or the failures
python3 tools/review/make_asset_review.py "work/assets/prop/<slug>" --round 1 --kinds model
# start 3 Sonnet raters in ONE message with _templates/Rater dispatch.md and review/round1/prompt.md, then:
python3 tools/review/review_median.py "work/assets/prop/<slug>" --round 1 --log "<cycle>"   # --log on the final round
python3 tools/prop/export.py "work/assets/prop/<slug>"                         # EXPORT OK
python3 -I tools/upload/prop_upload.py <slug> --dry-run                          # lists the files, uploads nothing
python3 -I tools/upload/prop_upload.py <slug> --restricted-confirmed             # only after the user's confirmation
python3 tools/roblox/prop_bundle.py <slug>                                       # bundle; Rojo syncs it with InstallProp
# Studio (execute_luau, Edit, Rojo connected): return require(game.ServerStorage.BiomePackTools.InstallProp:Clone())("check" | "images" | "install", "<Name>")
python3 tools/roblox/prop_bundle.py <slug> --images '<json from images>'        # store the image ids, then install
```
`make_asset_review.py` refuses an asset without an ok `gate.json`. The gate stores the `modelSha256` of the checked `model.blend`: run it again after every fix, so the raters never grade an old model.

**Fix round** (at most 2): send `review/round<N>/fix.md` to the same builder with the fix part of `_templates/Builder dispatch.md`; it fixes only what is named, runs the gate, and you run `make_asset_review.py --round <N+1>` and the raters again. After two rounds below 8.5 the user decides (accept, change the brief, or drop).

**Export:** `python3 tools/prop/export.py work/assets/prop/<slug>` writes every object of the prop to FBX, GLB and OBJ (+ textures) in `work/exports/prop/<slug>/`, checks the object names, scans for local folder names and prints `EXPORT OK` (only for the model the gate passed) [Docs: tools/prop/export.py]; [[Start – Exports]] for other engines; the Roblox upload and install follow below (the animal route in [[Start – Roblox]] works the same way).

**Upload** (main session, only after the user confirms Restricted in chat): `python3 -I tools/upload/prop_upload.py <slug> --dry-run` checks the export (`EXPORT OK` in `export_report.json`) and lists the FBX and every `atlas*.png` without uploading; after the user's OK the same command with `--restricted-confirmed` uploads them through Open Cloud and writes the ids to `work/assets/ledger.json` (`props/<slug>/model`, `atlas`, `atlas_p<k>`); an unchanged file (same sha1) is skipped. Never add the flag on your own.

**Install a voxel prop** (main session, Studio MCP, one writer): `python3 tools/roblox/prop_bundle.py <slug>` writes the bundle (model and decal ids from the ledger, the object → page map, collision, glass, neon, light and fx from `asset.json`); Rojo syncs it with `InstallProp.luau` into Studio, and three short `execute_luau` calls (Edit) run `check`, `images` (decal → image id, as for the animals in [[Start – Roblox]]; store the result with `prop_bundle.py <slug> --images '<json>'`) and `install`. Props with a pulse light or a burst get a `PropFxRunner` that uses `BiomeKit.PropFx`: game code fires the chest's open effects with `PropFx.burst(chest, "FxOpen")` [Measured 2026-12-14: both test props installed, no warnings]. The install builds ONE anchored Model `<Name>` in `ServerStorage.PropSource.<Name>` with one MeshPart per object; `PrimaryPart` = `<Name>`; opaque parts (`<Name>`, `<Name>_P<k>`) get `CollisionFidelity` = `asset.json` `collision`; `<Name>_Glass` gets `Transparency` = `glass.transparency`, `Material` = Glass, `CanCollide` false; `<Name>_Neon` gets `Material` = Neon; a `PointLight` with `light` (`Color`, `Range`, `Brightness`) goes under the part named in `light.at`. Each `fx` entry is built as the animal installer builds that kind: a `ParticleEmitter` or `PointLight` named `name` under the object named in `part`, the three-tone ramp from `color`; `rate` → `Enabled` with that `Rate`; `burst` → a disabled emitter the game fires with `:Emit(burst)`; a `pulse` light tweened over that period and a `flash` light off until the game fires it (neither plays without game code [Measured]). Measured at the first install (2026-12-14) [Measured]: an Open Cloud FBX Model arrives Z-up and the insert stands it up through its pivot, so move it with the pivot's rotation kept, never `PivotTo(CFrame.new(pos))` (that lays it down again); the front faces -Z, which is correct; fx `range` is in studs. Check it in Studio next to an animal: upright, front, size, see-through glass, glowing neon, effects in Play; grade the effects with the three-snapshot method ([[VFX grading]]).

## Common mistakes
- **Grading before the gate.** Raters see only the gate's renders; a missing or failed `gate.json` blocks the review pack.
- **Raters one by one.** Start all three in one message, the same prompt, blind.
- **Fixing every note.** Fix only the three weakest criteria in `fix.md`; more rounds cost more than they gain.
- **Glass that collides.** Glass parts are CanCollide false; the opaque frame carries the collision.
- **Precise collision on decoration.** Box or Hull; decoration gets CanCollide, CanTouch, CanQuery off [Docs].
- **Uploading without the Restricted OK.** The hard rule holds at every autonomy level ([[AGENTS]]).
- **`PivotTo(CFrame.new(pos))` on an inserted prop.** It drops the pivot's rotation and the Z-up FBX lies on its back; move it with the rotation kept [Measured].

## Checklist
- [ ] `PROP OK` from a gate run after the last change to `model.blend`
- [ ] Three blind raters in one message, median ≥ 8.5 (or the user decided after 2 rounds)
- [ ] `--log` on the final round
- [ ] Exports verified (`EXPORT OK`); uploaded as Restricted after the user's OK, ids in the ledger
- [ ] Installed in `ServerStorage.PropSource.<Name>` with the right `CollisionFidelity`, glass, neon, light and fx; upright, front -Z, checked next to an animal
- [ ] Every ~10 props: defaults, pre-empts and fixes added to [[Recipes – Props]]
