---
tags: [voxel, model, spec, conventions, budgets]
stage: 03 Voxel Model
summary: The axes, grid, bone, budget, neon and glass rules that spec.json must follow because the kit, the clips and the installer rely on them.
updated: 2026-12-01
---
# Model conventions

> [!tldr]
> Faces -Z, +Y up, origin at the bottom centre, L parts at -X, a grid of 0.1 stud per cell and 5–8 studs for the largest dimension. Bones carry the exact names from `animals.json`; limbs overlap the body by 1–2 cells with the pivot inside the overlap. Budgets grow with rarity, and Neon and glass bones hold only their special voxels.

## Space and size
- Faces -Z, +Y up, x = right. Origin = bottom centre: the lowest voxel sits on y = 0. L parts at -X (the animal's own left).
- `"grid": 0.1` studs per cell; the largest rest dimension is 5–8 studs (50–80 cells). The installer scales to `animals.json` `size`: never scale the model yourself.
- Roblox ignores the axis metadata of an FBX, so the builder maps Roblox (x, y, z) to Blender (-x, z, y) and 1 Blender unit = 1 stud [Measured].
- Rigid parts joined by Motor6Ds, never smooth skinning: smooth weights bend the cubes.

## spec.json keys
| Key | Value |
|---|---|
| `id` | the animal id |
| `grid`, `pixelsPerCell`, `maxAtlas`, `padding` | 0.1, 12, 1024, 2 |
| `palette` | integer RGB per colour name, 3 tones per family (`fur`, `furDark`, `furLight`) |
| `mutationKeep` | colours the mutations never recolour: eyes, mouth inside, glowing accents |
| `limits` | Common / Uncommon `{"tris": 4000}`, Rare 5000, Epic 6500, Legendary `{"tris": 6500, "parts": 16}` (default parts limit 12) |
| `sheet` | `"../../sheets/<slug>/<Id>.png"`, for `review_vs_sheet.png` |
| `parts` | one entry per bone: name, parent, pivot, shapes |

## Bones and joints
- Bone names = `animals.json` `bones`, exactly. The clip templates look for Body, Head, LegFL / LegFR / LegBL / LegBR, Neck, EarL / EarR, Tail1..Tail3, Wing*L / Wing*R: see [[Clip templates and bones]].
- Limbs overlap the body by 1–2 cells; the pivot sits inside the overlap, else gaps open in the joints when they turn [Measured].
- `mirrorOf` copies a part to the other side (cells x → -x-1, pivot x → -x).
- An animal that sits or lies needs a Neck bone, or its head cannot reach the food in Eat [Measured].

## Neon and glass bones
- **Neon** (`animals.json` `neon`): Roblox makes the whole MeshPart Neon, so the bone holds ONLY glowing voxels, and their colours go into `mutationKeep`.
- **Glass** (`animals.json` `glass`): the installer sets the whole part to 35 % transparency. Only the see-through voxels, pale, with a 1-cell white highlight: dark or saturated cells turn muddy behind glass.

## Palette from the sheet
- Base tone = the exact hex of the prompt's `PALETTE:` line, quoted in a comment above the palette.
- Dark ≈ 0.72 × base, Light ≈ 1.3 × base; pale colours take smaller steps.
- Big flat areas get 2-tone edge bevels (a lighter cell on the top or outer edge, a deeper tone on the lower edge); keep side and back faces in the same light colour family; 2–3 main colour families plus accents [Rule of thumb: what blind reviewers rewarded].

Back to [[Start – Voxel Model]].
