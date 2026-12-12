---
tags: [hub, styles, voxel, budgets, atlas]
stage: Styles
summary: The voxel style: cubes on one grid, crisp bevelled edges, one colour atlas; built with tools/voxel.
updated: 2026-12-12
---
# Start – Voxel style

> [!tldr]
> The voxel look is the look of the voxel animals: a toy-like figure from small cubes with crisp, slightly bevelled edges and a colour atlas. Assets are code: a `spec_gen.py` writes `spec.json` and `tools/voxel/build.py` builds the mesh, atlas and renders in headless Blender. Props use the same builder without a rig.

## When to pick it
- The game is blocky or toy-like, or the asset stands next to the voxel animals.
- Big readable shapes matter more than surface detail.
- Not for realistic materials or smooth organic forms: use [[Start – PBR style]] or [[Start – Low-poly style]].

## Build route
`build.prop` and `build.animal` = `voxel-builder`:
```bash
python3 "work/assets/<type>/<slug>/spec_gen.py"            # writes spec.json
python3 tools/voxel/build.py "work/assets/<type>/<slug>/spec.json"
```
Animals follow [[Start – Voxel Model]]; props use `"kind": "prop"` without a rig or clips: [[Start – Prop Build]] (section *Voxel route*).

## Budgets
| Type | Triangles | Textures | Texture size |
|---|---|---|---|
| prop | 100–8000 (each object ≤ 20,000) | 6 (≤ 4 pages + glass + neon) | 1024 |

## Glass, neon and big assets
- **Glass:** its own object `<Name>_Glass`; pale cells only (lightness ≥ 0.6, saturation ≤ 0.35) with a 1-cell white highlight, Roblox transparency 0.2–0.7.
- **Neon:** its own object `<Name>_Neon` with only the glowing cells; a light is a PointLight (`#RRGGBB`, range 0–60, brightness 0–10) placed at one of the objects.
- **Big props:** the grid stays 40–80 cells on the longest side at any size (a big prop gets a bigger cell), pages of 1024 px, at most 4 opaque pages.

Install in Studio: [[Start – Prop Check]] (Install a voxel prop).

## Common mistakes
- **Two cell sizes in one asset.** Every part on the same grid; see the texel note in [[Start – Voxel Model]].
- **Smoothed or rounded cubes.** The look lives on crisp cube edges; no smooth shading or subdivision.
- **Too many atlas pages.** See [[Atlas pages]].

## Checklist
- [ ] One cell size for every part.
- [ ] Palette from the sheet's `PALETTE:` line.
- [ ] Triangles and texture size inside the budget.
- [ ] Raters read [[Rubric addendum – Voxel]].

Back to [[Start – Styles]].
