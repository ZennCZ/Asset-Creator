---
tags: [hub, styles, look, voxel, lowpoly, pbr, budgets]
stage: Styles
summary: The three shared looks (voxel, low-poly, PBR): what each style.json holds and which style to pick for an asset.
updated: 2026-12-11
---
# Start – Styles

> [!tldr]
> A style is a look shared by every asset type: `core/styles/<id>/style.json` holds the LOOK block pasted into each GPT sheet prompt, game-industry keywords, the build route per type and the budgets. The style is chosen per asset in its brief, not in the profile. `python3 _tools/packs.py` lists the styles and reports problems.

## The styles
| Style | Pick it when | Hub | Rubric addendum |
|---|---|---|---|
| `voxel` | the game is blocky or toy-like, or the asset sits next to the voxel animals | [[Start – Voxel style]] | [[Rubric addendum – Voxel]] |
| `lowpoly` | a stylised, readable, mobile-friendly game with smooth shapes | [[Start – Low-poly style]] | [[Rubric addendum – Low-poly]] |
| `pbr` | a realistic game with metal, wood and stone that must look physical | [[Start – PBR style]] | [[Rubric addendum – PBR]] |

## What a style.json holds
| Key | Meaning |
|---|---|
| `look` | the `LOOK:` paragraph of every sheet prompt in this style |
| `keywords` | game-industry terms added to the prompt's `TERMS:` line and the brief's "Game-ready terms" |
| `build` | build route per asset type; `null` = not offered yet |
| `budgets` | triangles `[min, max]`, texture count and texture size per asset type |
| `rubricAddendum` | the style rows raters read next to the type's rubric |

## Commands
```bash
python3 _tools/packs.py                 # packs and styles, then the problems; exit 1 when there are any
python3 _tools/index.py --check         # notes, links and orphans
```

## Common mistakes
- **Mixing styles in one asset or one bundle.** One style per asset; a bundle uses one style for all its assets.
- **Editing the LOOK per asset.** Asset details go into the brief; the LOOK block stays the same for the style.
- **A `build` route of `null`.** The style is not offered for that type yet; pick another style.

## Checklist
- [ ] The brief names one style that the pack lists in `styles`.
- [ ] The sheet prompt contains the style's LOOK paragraph and a `TERMS:` line.
- [ ] Raters get the style's rubric addendum next to the rubric.

Back to [[000 Start Here]].
