---
tags: [prop, research, budgets, roblox, voxel, lowpoly, pbr, glossary]
stage: 01 Brief
summary: Research for game-ready Roblox props in voxel, low-poly and PBR styles: budgets, Roblox limits, good and bad patterns, rated sources and glossary candidates.
updated: 2026-12-12
---
# Research – Props

> [!tldr]
> A prop is judged by its silhouette at play distance, its triangle and texture cost per copy, and clean Roblox settings (pivot, collision, one material). The three styles' `budgets.prop` already sit inside the sourced ranges, so they stay; the styles' keywords grew to 13–15 terms. Roblox limits below are [Docs], checked 2026-12-12; per-asset budgets are only ever [Rule of thumb], because Roblox publishes none beyond 20,000 triangles per mesh.

Method: [[Research loop]], run 2026-12-12. Question: *which numbers, patterns and terms should the prop pack's sheet prompt and builder brief use per style?* Rubric fixed before reading: relevance, authority, date, concreteness, game-ready practice, each 0–2. 20 sources, median 9/10 (table at the end). Styles: [[Start – Voxel style]], [[Start – Low-poly style]], [[Start – PBR style]].

Credit: several findings are adapted in our own words from the **fwjelaa vault** notes and the kit `third_party/fwjelaa/blender-modeling/references/quality-research.md`, shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Budgets per style

### Triangle budgets by prop size
Roblox gives no per-asset budget, only the hard cap of 20,000 triangles per mesh [Docs, modelling specifications]. The bands below repeat across three practice sources (fwjelaa *Mesh Optimization for Mobile*, *Low-Poly and Stylized Modeling*, kit §2.7) and match Android's mobile guidance (Armies demo: 360-triangle soldiers, about 3,000-triangle towers) [Rule of thumb].

| Prop class | Voxel | Low-poly | PBR | Tag |
|---|---|---|---|---|
| Tiny (coin, cup) | 12–150 | 20–150 | 50–300 | Rule of thumb |
| Small, repeated (crate, lamp, barrel) | 100–800 | 100–800 | 300–1,500 | Rule of thumb |
| Medium (cart, stall, statue) | 800–3,000 | 800–3,000 | 1,000–4,000 | Rule of thumb |
| Hero, one in view (chest, fountain) | 3,000–8,000 | 5,000–10,000 | 5,000–10,000 | Rule of thumb; fwjelaa shipped hub pieces 7–9k |

Current `budgets.prop` (voxel 100–8,000, low-poly 150–3,000, PBR 500–10,000) fit these bands. Low-poly stops at 3,000: a low-poly hero above that needs a reason in the brief.

### Textures and materials per style
| Style | Textures | Size | Materials | Tag |
|---|---|---|---|---|
| Voxel | 1 colour atlas page (greedy quads) or vertex colours | 1,024 page, at most 3 pages per model | 1 per mesh | Measured in this vault ([[Atlas pages]]); vertex colours [Docs] |
| Low-poly | 1 shared palette / gradient atlas | 64–256 px is enough; the style allows ≤ 512 | 1 per mesh, shared by the whole kit | Rule of thumb (fwjelaa, palette tools); Roblox: minor images < 256 [Docs] |
| PBR | 3–4 SurfaceAppearance maps: colour, normal, roughness, + metalness only when metal | by bounding box: 2³ studs → 256, 4³ → 512, 8³ → 1,024 | 1 SurfaceAppearance per mesh, shared across copies | Docs (texture specs); map list Rule of thumb |

### Texel density in studs
Roblox's size guidance (5 studs → 256, 10 → 512, 20 → 1,024) works out to about **51 px per stud**, roughly 1.8 px/cm at 0.28 m per stud [Docs + derived]. PC games aim at 5–20 px/cm [Rule of thumb, Polycount], so Roblox props should not copy PC texture sizes. Roughness and metalness can usually be half the colour size [Rule of thumb, fwjelaa].

## Roblox limits [Docs]
Checked 2026-12-12 on create.roblox.com.

| Limit | Value | Page |
|---|---|---|
| Triangles per mesh | 20,000; avatar items have their own pages | Modelling specifications |
| Geometry | watertight, no holes or backfaces, no zero thickness, prefer quads | Modelling specifications |
| Part size per axis | 0.001–2,048 studs; physics treats < 0.05 as 0.05 (BasePart; MeshPart inherits it) | BasePart.Size |
| Texture upload | up to 4,096²; png, jpg, tga, bmp | Texture specifications |
| UV texture maps | 1,024² max in the UV section; one UV set, all UVs in 0–1, overlaps allowed | Texture specifications |
| Materials | one material per mesh | Texture specifications |
| Memory | cost follows pixels: 1,024² = 4 × 512²; most images ≤ 512, minor ones < 256 | Improve performance |
| SurfaceAppearance maps | ColorMap (RGB + alpha), NormalMap (OpenGL, tangent space), Roughness, Metalness, Emissive mask as separate 8-bit grey files | SurfaceAppearance; texture specs |
| AlphaMode | Overlay (default), Transparency, TintMask, Opaque (beta) | SurfaceAppearance |
| Tint | `SurfaceAppearance.Color` multiplies the ColorMap at no cost | SurfaceAppearance |
| Runtime | SurfaceAppearance properties are preprocessed and not script-editable in play | SurfaceAppearance |
| Cutouts | MeshPart.Transparency 0 for hard cutouts, ≥ 0.02 for soft | SurfaceAppearance |
| CollisionFidelity | Box (cheapest, small or untouched props), Hull (convex, few cavities), Default (concave approx.), PreciseConvexDecomposition (most costly), plus a tunable `CollisionPrecision` | Meshes |
| Collision off | set CanCollide, CanTouch, CanQuery false, but keep Box or Hull: the geometry stays in memory | Improve performance |
| Trim and walls | Hull, not Box, on wall trim (Box catches jumping players) | Assemble an asset library |
| RenderFidelity | Automatic: Highest < 250 studs, Medium 250–500, Lowest ≥ 500 | Meshes |
| Draw calls | same MeshContent + same SurfaceAppearance or texture → one draw call; the importer does not de-duplicate | Improve performance |
| Importer | fbx, obj, gltf / glb; Scale Unit studs; pivot to scene origin on; merge meshes off; vertex colours kept; Anchored off; double-sided off | 3D Importer |
| Name suffixes | `_Att` → Attachment, `_OuterCage` → WrapTarget, `_InnerCage` + `_OuterCage` → WrapLayer | Meshes |
| Tileable and trim textures | square, at most 1,024² | Develop polished assets |
| Pivot | floor prop at the bottom (crate), wall prop at the back (extinguisher), modular piece at a consistent corner on a 5-stud grid | Develop polished assets |

### Mesh streaming and cloud LODs
Roblox builds the LODs itself (kit: 4 per mesh; a 2026 streaming system with a better simplifier). Forum reports in late 2026 mention a rollback, so its state is [Unverified]. Either way: author one clean mesh whose silhouette survives simplification; no hand-made LODs.

## Good patterns
1. **Silhouette first.** Spend triangles only where they change the outline; it must read as a black shape at about 32 px [Docs: polished assets; Rule of thumb for the size].
2. **Big → medium → small shapes.** Block out, then proportion, then detail [Rule of thumb, kit §4.2].
3. **Exaggerate.** Thicker planks, bigger handles, flared bases; thin parts vanish on phones [Docs: Android; Rule of thumb, fwjelaa].
4. **One-segment bevel + weighted normals** for hard edges without normal maps; 12 → 44 triangles per box [Measured, kit §1.1].
5. **One shared texture per kit:** palette atlas (low-poly, voxel) or trim sheet (PBR); more than ~10 props sharing a look → shared texture [Rule of thumb, fwjelaa].
6. **Greedy meshing** for voxel props: merge same-colour faces into larger quads [Measured in this vault; Rule of thumb, opengametools].
7. **Pivot on purpose:** bottom centre for floor props, back for wall props, hinge line for lids and doors; each moving piece its own object [Docs; Rule of thumb, fwjelaa props].
8. **Collision proxies:** Box or Hull, or a few invisible boxes for big pieces; CanCollide / CanTouch / CanQuery off on decoration [Docs].
9. **Reuse meshes and tint:** upload each unique mesh once, vary copies with Color, rotation and scale; grey-ish ColorMap + `Color` tint for variants [Docs].
10. **Check in Studio light**, not only Blender: one shared look-dev check at play distance [Rule of thumb, fwjelaa].

## Bad patterns
1. **Micro and sliver triangles:** details under ~10 px of screen area or long thin bevels cost GPU time and shimmer [Docs: Android].
2. **Segments "to be safe":** cylinders with 32 sides on a handle; segment by radius and view distance (sagitta rule) [Rule of thumb, fwjelaa].
3. **Unique texture per small prop:** memory and draw calls for something a few pixels tall [Docs: improve performance].
4. **Precise collision on decoration:** memory and physics time for nothing [Docs].
5. **DoubleSided and alpha cards** on solid props: double rendering and overdraw; give it thickness instead [Docs: asset library].
6. **Zero-thickness or open meshes:** break the Roblox mesh rules and lighting [Docs].
7. **Mixed voxel grains or one smooth sphere** in a voxel prop: reads as two styles [Rule of thumb, fwjelaa voxel].
8. **Accidental faceting:** smooth shading on 90° corners gives dark gradients; facets must be intent [Rule of thumb, kit §2.4].
9. **Origin at the bounding-box centre** of a lid, door or wall prop: wrong swing and placement [Rule of thumb, fwjelaa props].
10. **PC-sized PBR sets:** 2K–4K maps or packed RM channels; Roblox wants separate grey maps and ≤ 1,024 [Docs].

## Deep analysis

### Conflicts between sources
- **4,096 vs 1,024:** the texture page allows 4K uploads but caps UV texture maps at 1,024 in its UV section. Read as: the uploader takes 4K, prop guidance tops out at 1,024 [Docs, both lines on one page].
- **Budget bands:** the low-poly note lists medium props up to 4,000, the mobile note up to 3,000; the style keeps 3,000 [Rule of thumb].
- **SurfaceAppearance at runtime:** the page says properties are not script-editable, and also that the tint can be changed live. Test before a pack relies on live tints [Unverified].
- **2,048-stud MeshPart cap:** stated for BasePart in docs; the kit only had forum posts [Docs now].

### What to test in the vault
- Does a 256 px gradient atlas look the same as 512 on a phone? If yes, lower the low-poly `textureSize` (and its hub line) in Task 13.
- Weighted / custom normals after FBX and GLB import into Studio [Unverified in kit §1.10].
- Do mesh streaming LODs keep voxel edges crisp at 100+ studs?

### Still open (source cap reached)
Below-8 sources (Polycount texel threads, MagicaVoxel tooling, palette add-on pages, the Importer page) were not widened with 10 more each: the Pro-plan cap of ~20 sources was reached. Their claims are used only for terms, never for numbers.

## Sources

| # | Source | Date | Score | Take |
|---|---|---|---|---|
| 1 | Roblox docs: Modelling specifications | 2026 | 9 | 20k tris per mesh, watertight |
| 2 | Roblox docs: Texture specifications | 2026 | 9 | sizes by stud size, 1 material, OpenGL normals |
| 3 | Roblox docs: Meshes | 2026 | 8 | CollisionFidelity, RenderFidelity, suffixes |
| 4 | Roblox docs: SurfaceAppearance | 2026 | 9 | maps, AlphaMode, free tint |
| 5 | Roblox docs: 3D Importer | 2026 | 7 | formats and defaults, no numbers |
| 6 | Roblox docs: Improve performance | 2026 | 9 | memory, collision, draw calls |
| 7 | Roblox docs: BasePart.Size | 2026 | 8 | 0.001–2,048 studs |
| 8 | Roblox docs: Environmental art curriculum (polished assets, asset library) | 2026 | 9 | pivots, trim ≤ 1,024, Hull on trim |
| 9 | Android Developers: Geometry (with Arm) | 2025? | 8 | micro triangles, silhouette, LOD |
| 10 | fwjelaa kit: quality-research.md | 2026-10 | 9 | Roblox limits, measured bevel costs |
| 11 | fwjelaa: Modeling Weapons and Props | 2026-11 | 9 | hinges, colliders, held props |
| 12 | fwjelaa: Low-Poly and Stylized Modeling | 2026-11 | 9 | budgets, palette atlas |
| 13 | fwjelaa: Mesh Optimization for Mobile | 2026-11 | 9 | budgets per class, hidden costs |
| 14 | fwjelaa: Voxel and Blocky Modeling | 2026-11 | 9 | one grid, three tones, grain |
| 15 | fwjelaa: SurfaceAppearance PBR Workflow + Texturing and PBR Baking | 2026-11 | 9 | map list per class, texture cost |
| 16 | fwjelaa: Trim Sheets, Atlases and Vertex Colors | 2026-11 | 8 | technique choice |
| 17 | fwjelaa: Roblox Camera and Player Scale + Spending Triangles | 2026-11 | 9 | stud units, sagitta rule |
| 18 | Polycount forum: texel density threads | older | 6 | 5–20 px/cm for PC games |
| 19 | Blender MagicaVoxel extension, opengametools | 2025–26 | 5 | greedy meshing, palette texture |
| 20 | Palette add-on pages (Low Poly Palette, Swatch Kit) | 2026 | 6 | 64 px palette strips, nearest filtering |

Median 9; four sources below 8 (see *Still open*).

## Glossary candidates
Task 13 moves these into `Glossary – Props`. Helps: S = sheet prompt, B = builder brief, L = listing.

### Game-ready
A model that meets the engine's limits and budgets and needs no clean-up before import. S, B, L.

### Silhouette test
The prop filled black at its smallest screen size must still be recognisable. S, B.

### Squint test
At thumbnail size only two or three dominant colours should read. S.

### Blockout
A rough volume pass with primitives to fix size and proportion before detail. B.

### Primary, secondary, tertiary shapes
Big form first, then medium features, then small detail; detail never breaks the big form. S, B.

### Shape language
Circles read friendly, squares sturdy, triangles threatening. S.

### Exaggerated proportions
Thicker, bigger, flared parts so the prop reads at play distance. S, B.

### Hard-surface modelling
Modelling of man-made objects with crisp planes and controlled edges. S, B.

### Bevel / chamfer
A narrow cut along an edge that catches light; one segment is usually enough. S, B.

### Weighted normals
Normals that follow the large faces so bevels shade cleanly without a normal map. B.

### Hard edge / smoothing split
An edge where shading breaks on purpose; it splits vertices in the export. B.

### Watertight mesh
Closed geometry with no holes, backfaces or zero-thickness parts, as Roblox requires. B.

### N-gon
A face with more than four sides; costs n − 2 triangles and triangulates unpredictably. B.

### Triangle budget
The agreed triangle range for a prop class and style. B, L.

### Micro triangles
Triangles under ~10 px on screen that cost GPU time and add nothing. B.

### Voxel grid
One cell size for the whole prop; every edge on the grid. S, B.

### Greedy meshing
Merging same-colour voxel faces into larger quads to cut triangles. B.

### Palette atlas / gradient atlas
One tiny shared texture of colour cells or ramps; faces are UV-snapped onto them. S, B.

### Trim sheet
A square texture of horizontal strips reused along edges and panels of many props. S, B.

### Tileable texture
A seamless texture that repeats across a surface. S, B.

### Texel density
Texture pixels per stud; equal density keeps props equally sharp side by side. B.

### UV island / seam
A flat piece of the unwrapped mesh, and the cut that separates it. B.

### Edge padding
Extra colour around UV islands so mip-maps do not bleed neighbours in. B.

### High-to-low bake
Projecting detail from a dense sculpt onto the game mesh as normal and AO maps. S, B.

### PBR metal / roughness
A material described by base colour, metalness and roughness maps. S, B, L.

### Albedo / ColorMap
Base colour without baked light; Roblox calls it ColorMap. S, B.

### Ambient occlusion
Soft shadow in crevices, baked into a map or the colour. S, B.

### Edge wear
Lighter, chipped paint or polish on exposed edges that sells age. S.

### TintMask
A SurfaceAppearance mode where the alpha decides where `Color` tints. B.

### Pivot / origin
The point a prop is placed and rotated by: bottom centre, wall back or hinge line. S, B.

### Modular kit
Props and pieces built on a shared grid (5 studs in Roblox's sample) that snap together. S, B, L.

### Collision proxy
A simple invisible shape, or Box / Hull fidelity, that stands in for the visual mesh in physics. B.

### Draw call / instancing
One GPU request; copies of the same mesh with the same material share one. B.

### Hero prop
The one detailed piece in a scene that gets the bigger budget. S, B, L.

### Set dressing
Small props placed to tell the story of a space. S, L.

### Kitbashing
Building variety from a few reused meshes, varied by colour, rotation and scale. B.
