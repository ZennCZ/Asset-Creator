---
tags: [glossary, terms, prop, keywords, model, voxel, lowpoly, pbr]
stage: 01 Brief
summary: Game-industry terms of the prop pack, one line each; the first twelve headings fill the TERMS line of the sheet prompt, all of them the builder brief.
updated: 2026-12-12
---
# Glossary – Props

> [!tldr]
> The words the prop pack uses for sheets, modelling and texturing, each with its meaning and where it helps (S = sheet prompt, B = builder brief, L = listing). `_tools/packs.py` reads the `###` headings as the pack's terms; `build_prompt.py` puts the style's keywords and the first twelve headings here into the sheet's `TERMS:` line, so the sheet terms come first. Sources and numbers: [[Research – Props]].

## Sheet and shape

### Game-ready
A model that meets the engine's limits and budgets and needs no clean-up before import. S, B, L.

### Silhouette test
The prop filled black at its smallest screen size must still be recognisable (about 32 px). S, B.

### Primary / secondary / tertiary shapes
Big form first, then medium features, then small detail; detail never breaks the big form. S, B.

### Exaggerated proportions
Thicker, bigger, flared parts so the prop reads at play distance and on phones. S, B.

### Shape language
Circles read friendly, squares sturdy, triangles threatening. S.

### Hard-surface modelling
Modelling of man-made objects with crisp planes and controlled edges. S, B.

### Bevel / chamfer
A narrow cut along an edge that catches light; one segment is usually enough. S, B.

### Hero prop
The one detailed piece in a scene that gets the bigger budget. S, B, L.

### Pivot / origin
The point a prop is placed and rotated by: bottom centre, wall back or hinge line ([[Start – Prop Build]]). S, B.

### Palette atlas / gradient atlas
One tiny shared texture of colour cells or ramps; faces are UV-snapped onto them. S, B.

### Edge wear
Lighter, chipped paint or polish on exposed edges that sells age. S.

### Squint test
At thumbnail size only two or three dominant colours should read. S.

### Modular kit
Props and pieces built on a shared grid (5 studs in Roblox's sample) that snap together. S, B, L.

### Set dressing
Small props placed to tell the story of a space. S, L.

## Mesh

### Blockout
A rough volume pass with primitives to fix size and proportion before detail (the `.sculta` file of the low-poly route). B.

### Weighted normals
Normals that follow the large faces so bevels shade cleanly without a normal map. B.

### Hard edge / smoothing split
An edge where shading breaks on purpose; it splits vertices in the export. B.

### Watertight mesh
Closed geometry with no holes, backfaces or zero-thickness parts, as Roblox requires. B.

### N-gon
A face with more than four sides; costs n − 2 triangles and triangulates unpredictably. B.

### Triangle budget
The agreed triangle range for a prop class and style (`budgets.prop` in the style). B, L.

### Micro triangles
Triangles under ~10 px on screen that cost GPU time and add nothing. B.

### Voxel grid
One cell size for the whole prop; every edge on the grid. S, B.

### Greedy meshing
Merging same-colour voxel faces into larger quads to cut triangles. B.

### Kitbashing
Building variety from a few reused meshes, varied by colour, rotation and scale. B.

## Texture and material

### Trim sheet
A square texture of horizontal strips reused along edges and panels of many props. S, B.

### Tileable texture
A seamless texture that repeats across a surface. S, B.

### Texel density
Texture pixels per stud; equal density keeps props equally sharp side by side (Roblox's guidance works out to about 51 px per stud). B.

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

### TintMask
A SurfaceAppearance mode where the alpha decides where `Color` tints. B.

## Roblox and performance

### Collision proxy
A simple invisible shape, or Box / Hull fidelity, that stands in for the visual mesh in physics ([[Start – Prop Check]]). B.

### Draw call / instancing
One GPU request; copies of the same mesh with the same material share one. B.
