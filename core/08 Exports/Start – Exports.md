---
tags: [hub, exports, fbx, glb, obj, blend, textures]
stage: 08 Exports
summary: Export textures, .blend, FBX, GLB and OBJ for other engines and verify every file and atlas page.
updated: 2026-12-01
---
# Start – Exports

> [!tldr]
> One command exports a whole biome for other engines: textures per mutation and atlas page, a `.blend` with an armature and one NLA track per clip, FBX with takes, GLB and OBJ. It then re-opens every file in Blender to verify it, checks that every face sits on its part's atlas page and scans the files for local folder names. It exits 1 on any problem.

## Inputs → Outputs
| In | Out |
|---|---|
| Finished animals in `work/assets/animals/<Id>/` (model, atlas pages, mutation atlases, icons, six clips, `anims.py` `NOMINAL`) | `work/exports/<Biome>/textures/<Id>/<Id>_Base` / `_Golden` / `_Crystal` / `_Tint` / `_Spectral` (+ `_p<k>`), `<Id>_Icon*` |
| `work/biomes/<Biome>/animals.json` (rig, neon bones) | `work/exports/<Biome>/models/{fbx,glb,blend}/<Id>.*`, `work/exports/<Biome>/models/obj/<Id>/` |
| | `work/biomes/<Biome>/verify_report.json`, `pages_report.json`, `engine_stats.json` |

- **Rig:** an armature with rigid skinning (each part follows one bone), Roblox (x, y, z) → Blender (-x, z, y), 1 unit = 1 stud at model scale.
- **Clips:** all six actions come from the `.rbxmx` clips, sampled the way the Roblox Animator plays them; one muted NLA track per clip in the `.blend`, takes in the FBX.
- **Pages:** one material per atlas page; `blender_biome_pages.py` checks every face lands on its part's page.
- **Privacy scan:** no local folder name (a home folder path) may sit inside a shipped file. It needs `zstd` for compressed `.blend` files (`_tools/setup.py` checks it).

## Commands
```bash
python3 tools/export/biome_engine_export.py <Biome>                      # all animals of the biome
python3 tools/export/biome_engine_export.py <Biome> --only <Id>,<Id>     # re-export some; the reports keep the others
python3 tools/export/biome_engine_export.py <Biome> --jobs 3             # Blender processes in parallel
```
Read the printed lines: `textures ok`, `<Id> PACK_OK` for every animal, `verify ok | privacy ok` and `FAILED none`. The reports name the file and the problem when something fails; a failed Blender run leaves its log in the scratch folder from `pipeline.config.json`.

## Example images
Open an exported `.blend` in Blender and play the NLA tracks to see the clips.

## Common mistakes
- **Exporting an unfinished animal.** A missing mutation atlas, icon or clip stops the export: run the full `finish.py` first.
- **Masks in the zip.** `atlas_keep*` and `atlas_skin*` are build masks; the exporter never copies them, do not add them by hand.
- **Editing exported files.** Fix the animal and export again; `--only` keeps the reports of the other animals.
- **Blender paths inside files.** Renders keep the local `.blend` path in their metadata; the tools strip it (`tools/export/pngclean.py`). Never ship a PNG straight from a render folder.

## Checklist
- [ ] Every animal finished (`FINISH OK`) before the export
- [ ] `verify_report.json` and `pages_report.json` without problems
- [ ] `verify ok | privacy ok` and `FAILED none`
- [ ] FBX, GLB, OBJ and `.blend` for every animal, textures for every page and mutation
