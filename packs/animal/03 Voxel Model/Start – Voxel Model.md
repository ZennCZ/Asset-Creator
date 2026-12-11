---
tags: [hub, voxel, model, blender, spec]
stage: 03 Voxel Model
summary: Copy an archetype, write spec_gen.py from the approved sheet and build the voxel model, atlas and rig with tools/voxel/build.py.
updated: 2026-12-01
---
# Start – Voxel Model

> [!tldr]
> A model is code: `spec_gen.py` writes `spec.json` (voxels per bone, pivots, palette), and `tools/voxel/build.py` turns it into a greedy-meshed FBX, an AO-baked atlas, `rig.json` and review renders in headless Blender. Start from the closest archetype in `examples/`, never from scratch, and stop when the selfcheck passes.

The free-pack archetypes (Meganeura, TerrorBird) are under the free pack's licence, not MIT: see `LICENSE.md`.

## Inputs → Outputs
| In | Out (in `work/assets/animals/<Id>/`) |
|---|---|
| Approved sheet `work/assets/sheets/<slug>/<Id>.png` and its prompt | `spec_gen.py` → `spec.json` |
| Archetype `examples/archetypes/<Archetype>/spec_gen.py` | `<Id>.fbx`, `<Id>.blend`, `rig.json`, `mesh.json` |
| Bones, size, neon and glass parts from `animals.json` | `atlas.png` (+ `atlas_p2.png`, `atlas_p3.png`), `atlas_keep*.png` |
| `tools/voxel/ARCHETYPES.md` | `renders/`, `review.png`, `review_vs_sheet.png` |

**Pick the archetype** (details and what to delete: `tools/voxel/ARCHETYPES.md`)
| Body plan | Copy | Clip template |
|---|---|---|
| flying insect | `examples/archetypes/Meganeura/` | `tools/anim/templates/flyer.py` |
| bird | `examples/archetypes/TerrorBird/` | `tools/anim/templates/bird.py` |
| quadruped | none ships in 0.1.0 yet: build from the sheet and the quadruped template's bone names | `tools/anim/templates/quadruped.py` |

Read next: [[Model conventions]] (axes, grid, budgets, neon and glass parts) and [[Atlas pages]].
Optional animated face (own `Face` page, expression textures, `Face` clip markers): [[Face expressions]].

## Commands
```bash
python3 tools/review/timing.py start "work/assets/animals/<Id>"            # the clock for this animal
mkdir -p "work/assets/animals/<Id>" && cp -R examples/archetypes/<Archetype>/. "work/assets/animals/<Id>/"
# edit work/assets/animals/<Id>/spec_gen.py: "id", the "sheet" path, palette, parts (see ARCHETYPES.md)
python3 "work/assets/animals/<Id>/spec_gen.py"                              # writes spec.json, prints cells and studs
python3 tools/voxel/build.py "work/assets/animals/<Id>/spec.json"           # model, atlas, rig, renders, review sheets
python3 tools/voxel/build.py "work/assets/animals/<Id>/spec.json" --no-renders   # quick loop: no Blender renders
```
`build.py` prints tris, parts, atlas pages and issues as its last JSON line. From the first clip on, run the whole gate with `tools/anim/finish.py` instead (see [[Start – Animation]]).

**Selfcheck before anyone grades it:** open `review_vs_sheet.png` and the renders yourself and fix what clearly does not match the sheet (silhouette, colours, signature detail). Blender MCP is optional for looking around the `.blend`.

## Example images
![[archetype-meganeura-review.png]]
`review.png` of the Meganeura archetype: front, side, back, 3/4, stress pose, atlas and the gate numbers. This archetype still uses `pixelsPerCell` 5; new animals use 12.

![[archetype-terrorbird-review.png]]
The bird archetype: one side-profile polygon for the body, feathers drawn in one plane.

## Common mistakes
- **Editing `spec.json`.** It is generated: change `spec_gen.py` and run it again.
- **Colours off the sheet** (grey instead of brown). Take the base hexes from the prompt's `PALETTE:` line and compare `review_vs_sheet.png` before any review.
- **A small head that floats off the body.** The head overlaps Body or Neck by 2–3 cells with the pivot inside the overlap.
- **A shoulder block poking out of the flank.** Keep a limb's outer face 1 cell inside the flank; check `renders/stress*.png`.
- **A dark face under a hat or mane.** Give the accessory `"overlay": true` (it takes AO but casts none) and make the face one tone lighter than the body.
- **Mixed texel density.** Every part at `pixelsPerCell` 12; an override of 10–11 only on a plain big part, never 8: split the part instead.
- **Four atlas pages.** See [[Atlas pages]].
- **Scaling the model.** Build at 5–8 studs and let `animals.json` `size` scale it.

## Checklist
- [ ] `spec_gen.py` copied from the right archetype, `spec.json` regenerated
- [ ] Bones = `animals.json` `bones`, parents as in the sheet's bone tree
- [ ] `pixelsPerCell` 12, `maxAtlas` 1024, `padding` 2, at most 3 pages, tris within the rarity budget
- [ ] `review_vs_sheet.png` matches the sheet: silhouette, colours, signature detail
- [ ] Faces -Z, origin at the bottom centre, L parts at -X
