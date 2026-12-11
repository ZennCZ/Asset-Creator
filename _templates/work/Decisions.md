---
tags: [decisions]
stage: root
summary: Every big decision with its date, what was decided and why.
updated: 2026-12-11
---
# Decisions

> [!tldr]
> One row per decision, newest at the bottom. Write it the moment it is made, with the reason in the user's words when possible. The first rows are the pipeline's own decisions, made while it was built; yours go below them.

| Date | Decision | Why | Who |
|---|---|---|---|
| 2026-11-23 | Atlas pages: `maxAtlas` 1024 px per texture, more pages (`_p2`, `_p3`) instead of one bigger atlas, `pixelsPerCell` 12 | sharper textures (× 1.5) within the 1024 px a Roblox texture shows | pipeline authors |
| 2026-11-23 | Meshes and textures are uploaded as Restricted; the owner turns the setting on before the first upload | other creators cannot reuse them by asset id | pipeline authors |
| 2026-11-23 | Kit v1.1 with the tag `VoxelBiomeAnimal`, one animator per client; kit v1.0 models keep working | two animators on one model fight each other | pipeline authors |
| 2026-11-24 | Clip templates and a one-command gate (`finish.py`), target ≤ 30 minutes per animal | about 64 minutes per animal and many fix rounds before | pipeline authors |
| 2026-11-24 | Clips play at 1×: Walk / Run speed = ground speed ÷ (`WalkClipSpeed` × scale) | a speed made up from the height played them 1.5–2.2 × too fast and the paws slid | pipeline authors |
| 2026-11-24 | A creature addendum to the animation rubric (same criteria, weights and bar 8.5) | the rubric came from punchy character clips and marked calm clips down | pipeline authors |
| 2026-11-24 | Once the gate is clean, small details are not polished in more rounds | rounds cost more than they gain | pipeline authors |
| 2026-11-24 | Effects are data in `animals.json` `fx`, built by the installer, graded blind with the `vfx` rubric | one place to change them, no particles in meshes | pipeline authors |
| 2026-12-01 | The vault draws its own sheet template and writes its own prompt skeleton | no downloaded or borrowed material in a public vault | pipeline authors |
| 2026-12-01 | Only the three rubrics the tools read (model, animation, vfx) are shipped | the others are not used by any step | pipeline authors |
| 2026-12-01 | Symptoms and Lessons use one heading per entry | `_tools/find.py` searches titles, tags, summaries, tl;dr and headings, not table rows | pipeline authors |
| 2026-12-11 | What you make with the vault is yours to use and sell; the vault itself (notes, tools, prompts, templates) may be shared free but not resold; the rubrics keep their CC BY 4.0 | assets belong to their makers; the vault stays one free product | pipeline authors |
