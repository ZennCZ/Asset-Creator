---
tags: [prop, recipes, lessons, builder, check]
stage: 03 Check
summary: What proved itself on props: defaults that win, mistakes to pre-empt, proven fixes and stats; builders read it first, the main session adds to it every ~10 props.
updated: 2026-12-12
---
# Recipes – Props

> [!tldr]
> The prop pack's memory of what works. Builders read it before they start ([[Start – Prop Build]]); the main session adds to it every ~10 props from the blind reviews and the gate failures ([[Start – Prop Check]]). Only [Measured] entries from real props go in, each with the prop and the date; the voxel entries come from the Catching Animals animals, the Blender rows from the archived props.

Format of an entry: one line, the claim, its tag, the props it came from, e.g. `- One-segment bevel on every outer edge. [Measured, Crate01 + Lamp02, 2026-12-20]`.

## Defaults that win
Settings and choices that scored well on the first round, per style.

- Voxel: 3 tones per colour (dark ≈ 0.72×, light ≈ 1.3×). [Measured, Catching Animals animals, 2026-11]
- Voxel: chamfered `rbox` silhouettes instead of plain boxes. [Measured, Catching Animals animals, 2026-11]
- Voxel: AO curve 1.0 / 0.9 / 0.8 / 0.7 baked into the atlas. [Measured, Catching Animals animals, 2026-11]
- Voxel: atlas colours a little darker than right in Blender; the Roblox sun brightens ≈ 1.5×. [Measured, Catching Animals, 2026-11]
- Voxel: every texture ≤ 1024 px; Roblox shrinks bigger images and blurs the cells (props: `maxAtlas` 1024 pages). [Measured, Catching Animals, 2026-11-23]
- Glass: pale cells and a 1-cell white highlight; dark or saturated glass looks muddy. [Measured, Catching Animals, 2026-11]

## Pre-empt list
Mistakes the raters or the gate caught more than once; the builder avoids them from the start.

- Low-poly / PBR built by hand in Blender: well optimised, not good-looking (Tidewood Chest 8.3 after 3 rounds, Ironwake Lantern 9.3); props are voxel until an AI 3D tool is connected. [Measured, 2026-12-12]
- Voxel: a low box with a dome reads as a blob in the 64 px three-quarter silhouette; give it corner feet with a gap and a rim that overhangs on all sides. [Measured, Tidewood Chest vox, 2026-12-12]
- Voxel: many thin stepped rows show ledge lines and an uneven bevel; use fewer, bigger steps (3 lid rows of ~6 cells). [Measured, Tidewood Chest vox, 2026-12-12]
- Voxel: a carry ring seen edge-on is a thin spike in the side silhouette (raters lose V1 on it). [Measured, Iron Lantern vox, 2026-12-12]

## Proven fixes
Symptom → the fix that raised the score or passed the gate.

- Three-quarter silhouette a blob, lid stair-cased → 4 corner feet 9 cells tall (~15 % of the height) with a gap, rim 3 cells past the body on every side, 3 full-width lid rows rounded only in depth, the same 1-cell bevel on every edge: 8.3 → 9.0. [Measured, Tidewood Chest vox, 2026-12-12]
- Chest reads pale / cream in Studio next to a Catching Animals animal (the sun brightens ≈ 1.5×) → every palette colour value ×0.82 and saturation ×1.25 before the build: warm, readable wood next to the Fox. [Measured, Tidewood Chest vox, 2026-12-14]
- Sheet swatch colours render too pale or too dark → take the drawn values from the sheet's front panel (warm wood, lit iron #4F5053), keep the swatch hue. [Measured, Tidewood Chest vox + Iron Lantern vox, 2026-12-12]

## Stats
| Prop | Style | Tris | Minutes | Round 1 | Final | Rounds |
|---|---|---|---|---|---|---|
| Tidewood Chest | lowpoly | 592 | 10 | 8.0 | 8.3 | 3 |
| Ironwake Lantern | pbr | 1656 | 9 | 9.3 | 9.3 | 1 |
| Tidewood Chest | voxel | 1544 | 12.5 | 7.3 | 9.0 | 3 |
| Iron Lantern | voxel | 1004 | 3.4 | 9.3 | 9.3 | 1 |
