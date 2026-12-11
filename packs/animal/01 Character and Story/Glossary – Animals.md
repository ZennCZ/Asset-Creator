---
tags: [glossary, terms, animal, keywords, model, animation, vfx]
stage: 01 Character and Story
summary: Game-industry terms of the animal pack, one line each; their headings fill the TERMS line of sheet prompts and the builder brief.
updated: 2026-12-11
---
# Glossary – Animals

> [!tldr]
> The words the animal pack uses for model, animation and effects work, each with its meaning and where it helps. `_tools/packs.py` reads the `###` headings as the pack's terms; a shipped pack needs at least 15. The sheet prompt's `TERMS:` line and the builder brief's "Game-ready terms" take them from here.

### Silhouette
The outline of the animal as a flat shape; Walk and Run must read as different silhouettes in the preview sheets ([[Clip review lessons]]).

### Readability
The animal and its signature detail read in the front and 3/4 view from 30–80 studs away; helps the model score and the sheet check ([[Start – Voxel Model]]).

### Voxel grid
One cell size for the whole animal (`"grid": 0.1` studs per cell); keeps cubes even and the look consistent ([[Model conventions]]).

### Greedy meshing
Merging neighbouring cube faces of one colour into larger quads; keeps triangle counts low ([[Atlas pages]]).

### Rigid skinning
Every part moves with one bone through a Motor6D, never with smooth weights that bend the cubes ([[Model conventions]]).

### Bone tree
The parent-child list of bones (Body, Head, legs, Neck, Tail1..3, wings) on the sheet's `BONE TREE:` line; the clip templates look for these names ([[Clip templates and bones]]).

### Pivot
The point a part turns around; it sits inside the 1–2 cell overlap with its parent, else joints open when they turn ([[Model conventions]]).

### Atlas
One texture page holding the colours of all parts, AO baked in; more than 3 pages fails the build ([[Atlas pages]]).

### Texel density
Texture pixels per cell (`pixelsPerCell` 12) kept equal on every part, so no part looks sharper or blurrier ([[Start – Voxel Model]]).

### Three-tone palette
Dark ≈ 0.72 × base, light ≈ 1.3 × base for each main colour, base hexes from the sheet's `PALETTE:` line ([[Model conventions]]).

### Anticipation
A short opposite-direction pose held 0.2–0.3 s before an action; lifts the timing and key-pose scores ([[Clip review lessons]]).

### Follow-through
Tails, ears and manes trail the body by 0.08–0.30 cycle (`smooth.chain` with a lag); `motioncheck.py` demands it ([[Clip templates and bones]]).

### Squash and stretch
A small squash of 2–3 % of the height on landings so a contact reads; more breaks the rigid voxel look ([[Clip review lessons]]).

### Loop seam
The jump between the last and first frame of a looping clip; Walk ≤ 60°, Run ≤ 120° ([[Motion limits and Deep Blue]]).

### Foot contact
A paw planted on the ground without sliding; the gate measures slip (median ≤ 5 %, p95 ≤ 15 %) ([[Paw slip]]).

### Emission burst
Effects fire a burst of particles on a clip marker (`:Emit`) instead of a constant stream ([[Start – VFX]]).

### Three-tone ramp
An effect's colour goes white-hot → body colour → a deeper tint, never to grey ([[Start – VFX]]).

### Phone budget
Bursts of 6–24 particles, rates under ~16 per second, lifetimes under ~2 s, at most one light per effect; keeps effects cheap on phones ([[Start – VFX]]).

Back to [[Start – Character and Story]].
