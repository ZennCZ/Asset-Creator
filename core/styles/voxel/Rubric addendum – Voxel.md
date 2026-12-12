---
tags: [styles, voxel, grading, rubric]
stage: Styles
summary: Voxel style rows raters add to the model rubric: one cell size, no smoothed cubes, a clean atlas.
updated: 2026-12-12
---
# Rubric addendum – Voxel

> [!tldr]
> Raters read these rows together with the model rubric when the asset's style is voxel. They sharpen the rubric's judgement; the points and weights stay those of the rubric table.

| Check | Pass when |
|---|---|
| One cell size | every part sits on the same cube grid; no part is visibly finer or coarser |
| No smoothed cubes | edges are crisp with a slight bevel; no smooth shading, subdivision or rounded blobs |
| Readable from the cubes | the silhouette reads at gameplay distance without relying on texture detail |
| Clean atlas | flat colours from the palette, no texture noise or painted gradients across cells |
| Geometry economy | tris at or under the voxel class target in gate.json (not low-poly numbers); [Rule of thumb] voxel class targets tiny 1000 / small 2500 / medium 4000 tris (ceilings 2500 / 5000 / 8000) |

Used by [[Start – Voxel style]] and [[Start – Grading]].
