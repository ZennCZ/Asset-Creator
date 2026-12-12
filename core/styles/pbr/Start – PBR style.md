---
tags: [hub, styles, pbr, surfaceappearance, budgets, uv]
stage: Styles
summary: The realistic PBR style: metal / roughness materials and SurfaceAppearance maps in Roblox; props wait for an AI 3D tool.
updated: 2026-12-12
---
# Start – PBR style

> [!tldr]
> Realistic PBR assets use the metal / roughness workflow: believable materials with edge wear, baked normal detail and a consistent texel density. PBR props wait for an AI 3D tool (Tripo / Meshy, not connected yet); build props as voxel meanwhile. The maps go on a SurfaceAppearance (Color, Normal, Roughness, Metalness) in Roblox.

## When to pick it
- A realistic game where wood, metal and stone must look physical.
- Assets seen up close, where surface detail carries the read.
- Not for toy-like or stylised games: use [[Start – Voxel style]] or [[Start – Low-poly style]].

## Build route
`build.prop` = `ai-3d-tool` (Tripo / Meshy, not connected yet; build props as voxel meanwhile). The old Blender route: [[Prop Build – Blender low-poly and PBR routes]]. `build.map` = `mapkit-realistic`, `build.animal` = `null` (not offered yet). In Roblox put the maps on a SurfaceAppearance ([[Start – Roblox]]).

## Budgets
| Type | Triangles | Textures | Texture size |
|---|---|---|---|
| prop | 500–10000 | 4 | 1024 |

## Common mistakes
- **Lighting baked into the albedo.** Albedo holds colour only; shadows come from AO and the engine.
- **One roughness for everything.** Metal, wood and cloth need different roughness.
- **Mixed texel density.** A small part with a sharp texture next to a blurry big part looks wrong.

## Checklist
- [ ] Four maps at most, each at most 1024 px.
- [ ] Texel density consistent across parts.
- [ ] Normal detail matches the silhouette scale.
- [ ] Raters read [[Rubric addendum – PBR]].

Back to [[Start – Styles]].
