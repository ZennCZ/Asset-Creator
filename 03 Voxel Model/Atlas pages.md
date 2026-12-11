---
tags: [voxel, atlas, pages, texture, pixelspercell]
stage: 03 Voxel Model
summary: Why a model gets 4 atlas pages, how to estimate the pages in spec_gen and how to stay at 3 or fewer.
updated: 2026-12-01
---
# Atlas pages

> [!tldr]
> With `"maxAtlas": 1024` the builder packs the parts onto 1024 × 1024 atlas pages (`atlas.png`, `atlas_p2.png`, …) at `pixelsPerCell` 12. More than 3 pages fails the build step of `finish.py`. When a model has 4 atlas pages, find the bulky part and split it or move detail into a decorative bone; never drop the whole model to a low `pixelsPerCell`.

## How pages are made
- Every part is greedy-meshed; each quad needs (w × ppc + 2 × padding) × (h × ppc + 2 × padding) texels. Parts are grouped onto pages of at most `maxAtlas` px; one part never spans two pages.
- Every page has its own mutation files (`atlas_Golden_p2.png` …) and its own Roblox texture.
- A part too big for one page at 12: give only that part `"pixelsPerCell": 10` or `11` in its spec entry.

## Estimate before you build
Print the page estimate at the end of `main()` in `spec_gen.py` (after `spec.json` is written):
```python
loaded = json.loads(out.read_text(encoding="utf-8"))
ppc = voxlib._part_ppc(loaded, 12)
page_equiv = sum((q.w * ppc[p.name] + 4) * (q.h * ppc[p.name] + 4)
                 for p in voxlib.load_parts(loaded) for q in voxlib.greedy_mesh(set(p.cells))) / 1024 ** 2
print("pageEquiv", round(page_equiv, 2))
```
[Measured] 2.40 gave 3 pages; 2.78–3.09 gave 4. Keep it at or below 2.4.

## When you see 4 pages
1. Look at the per-part quad area: one part (usually the Body) is the problem.
2. Fewer, larger flat faces: build it from chamfered boxes (`rbox`) instead of many ellipsoid steps or fur locks.
3. Move bulk detail (fur plates, mushrooms, armour) into a decorative bone of its own.
4. Only then: `pixelsPerCell` 10–11 on that one part. Never 8: the texel size then differs visibly from its neighbours and reviewers mark it down [Measured].

Back to [[Start – Voxel Model]].
