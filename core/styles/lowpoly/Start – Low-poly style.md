---
tags: [hub, styles, lowpoly, sculta, budgets]
stage: Styles
summary: The low-poly style: faceted or softly shaded planes and a small gradient palette; built with Sculta and finished in Blender.
updated: 2026-12-11
---
# Start – Low-poly style

> [!tldr]
> Low-poly stylised assets have clean faceted planes, chunky proportions, soft bevelled edges and flat or gently graded colours from a small palette. The route is a Sculta script to `.glb`, then a Blender finish (bevel, weighted normals, gradient atlas, FBX). Without Node the tool falls back to a Blender-only route and says so.

## When to pick it
- A stylised, readable game that must run well on phones.
- Props, maps and bundles that should share one clean, simple look.
- Not for blocky worlds ([[Start – Voxel style]]) or realistic materials ([[Start – PBR style]]).

## Build route
`build.prop` = `sculta-blender`, `build.map` = `mapkit-stylised`, `build.animal` = `null` (not offered yet).
```bash
npx -y sculta-3d eval --scene --out x.glb --render x.png --critique    # add --strict for a watertight check
# then the Blender finish: bevel, weighted normals, gradient atlas, FBX export
```
[Unverified: the wrapper `tools/prop/sculta.py` arrives with the prop pack.]

## Budgets
| Type | Triangles | Textures | Texture size |
|---|---|---|---|
| prop | 150–3000 | 1 | 512 |

## Common mistakes
- **Facets that read as low resolution.** Each plane should be a deliberate shape, not a coarse sphere.
- **Many gradient directions on one part.** One direction per part keeps the shading calm.
- **Texture noise or outlines.** The look is flat colour and soft light.

## Checklist
- [ ] Silhouette reads at gameplay distance.
- [ ] One gradient atlas, at most 512 px.
- [ ] Triangles inside the budget; mesh watertight (`--strict`).
- [ ] Raters read [[Rubric addendum – Low-poly]].

Back to [[Start – Styles]].
