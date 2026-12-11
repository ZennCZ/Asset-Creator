---
tags: [hub, mutations, golden, crystal, rainbow, spectral, icons]
stage: 04 Mutations
summary: Make the Golden, Crystal and Spectral atlases, the Tint atlas the kit turns into Rainbow, and the 512 px icons.
updated: 2026-12-01
---
# Start – Mutations

> [!tldr]
> Mutations are recoloured copies of the same atlas, so the mesh and the clips never change. `tools/voxel/mutations.py` maps each texel's brightness onto a Golden, Crystal or Spectral ramp and writes a neutral Tint atlas; Rainbow is not a texture: the kit cycles the hue over the Tint atlas at runtime. Colours in `mutationKeep` (eyes, glowing accents) stay as they are. `finish.py` makes them and the icons for you.

## Inputs → Outputs
| In (`work/assets/animals/<Id>/`) | Out |
|---|---|
| `atlas.png` (+ `_p2`, `_p3`), `atlas_keep*.png` from the build | `atlas_Golden`, `atlas_Crystal`, `atlas_Spectral`, `atlas_Tint` (+ `_p<k>` per page) |
| `<Id>.blend` | `icon.png`, `icon_Golden.png`, `icon_Crystal.png`, `icon_Spectral.png` (512 × 512, transparent, 3/4 front) |

- **How the ramps work:** each pixel's luminance picks a point on a 3-stop ramp (shadow, base, light), so the baked AO and the cell edges survive. The brightness is normalised at the 85th percentile over **all pages together**, so one colour looks the same on every page.
- **Rainbow = Tint:** `atlas_Tint` is a black atlas whose alpha is the inverse brightness. The kit (VoxelAnimalKit v1.1) lays it over each part as a `SurfaceAppearance` overlay, so the part's `Color` shows through with the AO kept, and it cycles that colour's hue while the game runs. There is no Rainbow icon.
- **Spectral** is a pale ghost ramp; the kit draws it see-through with soft sparkles. `finish.py` asks for it with `--world Spectral`.
- **Fossil** exists in the tool but needs an `atlas_skin` mask (`"fossilSkin"` in the spec). New animals do not use it: delete `"fossilSkin"` when you copy an archetype.
- Icons: `tools/voxel/blender_icon.py` frames the rest-pose bounding box as the camera sees it, so every animal fills its icon the same way, and prints `ICON_OK` at the end.

## Commands
`finish.py` runs both steps after the build; by hand:
```bash
python3 tools/voxel/mutations.py "work/assets/animals/<Id>" --world Spectral
"<Blender>" -b "work/assets/animals/<Id>/<Id>.blend" -P tools/voxel/blender_icon.py -- "work/assets/animals/<Id>" \
    atlas_Golden.png atlas_Crystal.png atlas_Spectral.png
```
`<Blender>` is the path `_tools/setup.py` wrote into `pipeline.config.json` (`"blender"`). The variant atlases are file names inside the animal folder, not paths.

## Example images
![[archetype-meganeura-variants.png]]
Normal, Golden, Crystal and Spectral icons of the Meganeura archetype: one mesh, four atlases. The red compound eyes are in `mutationKeep` and keep their colour.

## Common mistakes
- **Eyes turn gold.** Their colours are missing from `mutationKeep`; without the key only colours named eye, pupil or iris are kept.
- **A mutation that only works on page 1.** Always run `mutations.py` on the whole animal folder, never on one PNG: the ramp is normalised over all pages.
- **Judging a mutation only on the icon.** In Roblox under daylight a texture reads about 1.5 × brighter than in a Blender render [Measured]: check dark mutation parts in Studio too.
- **Uploading a Rainbow atlas.** There is none: upload `atlas_Tint` (the uploader does it for you).

## Checklist
- [ ] `atlas_Golden`, `atlas_Crystal`, `atlas_Spectral`, `atlas_Tint` for every page
- [ ] Four icons, the animal filling the frame the same way in each
- [ ] Eyes and glowing accents unchanged in every mutation
- [ ] The newest `finish.py` run made mutations and icons from the final model (`finish.json`)
