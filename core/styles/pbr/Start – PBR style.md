---
tags: [hub, styles, pbr, surfaceappearance, budgets, uv]
stage: Styles
summary: The realistic PBR style: metal / roughness materials, UV unwrap and bake, SurfaceAppearance maps in Roblox.
updated: 2026-12-11
---
# Start – PBR style

> [!tldr]
> Realistic PBR assets use the metal / roughness workflow: believable materials with edge wear, baked normal detail and a consistent texel density. The route is Blender: model, UV unwrap, bake, then SurfaceAppearance maps (Color, Normal, Roughness, Metalness) in Roblox. A picture input goes through the make-model kit.

## When to pick it
- A realistic game where wood, metal and stone must look physical.
- Assets seen up close, where surface detail carries the read.
- Not for toy-like or stylised games: use [[Start – Voxel style]] or [[Start – Low-poly style]].

## Build route
`build.prop` = `blender-pbr`, `build.map` = `mapkit-realistic`, `build.animal` = `null` (not offered yet).
1. Model in Blender at 1 unit = 1 stud, origin at the bottom centre.
2. UV unwrap at one texel density for the whole asset.
3. Bake normal and ambient occlusion from the high detail; paint albedo, roughness and metalness.
4. Export FBX; in Roblox put the maps on a SurfaceAppearance ([[Start – Roblox]]).

[Unverified: the route's tools arrive with the prop pack.]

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
