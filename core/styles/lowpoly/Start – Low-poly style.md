---
tags: [hub, styles, lowpoly, sculta, budgets]
stage: Styles
summary: The low-poly style: faceted or softly shaded planes and a small gradient palette; props wait for an AI 3D tool, maps use mapkit-stylised.
updated: 2026-12-12
---
# Start – Low-poly style

> [!tldr]
> Low-poly stylised assets have clean faceted planes, chunky proportions, soft bevelled edges and flat or gently graded colours from a small palette. Low-poly props wait for an AI 3D tool (Tripo / Meshy, not connected yet); build props as voxel meanwhile. The hand-made Sculta and Blender route is archived.

## When to pick it
- A stylised, readable game that must run well on phones.
- Props, maps and bundles that should share one clean, simple look.
- Not for blocky worlds ([[Start – Voxel style]]) or realistic materials ([[Start – PBR style]]).

## Build route
`build.prop` = `ai-3d-tool` (Tripo / Meshy, not connected yet; build props as voxel meanwhile). The old Blender route: [[Prop Build – Blender low-poly and PBR routes]]. `build.map` = `mapkit-stylised`, `build.animal` = `null` (not offered yet).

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
