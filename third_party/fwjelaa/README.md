# fwjelaa kits (make-model, blender-modeling)

Two Blender kits from the **fwjelaa vault** by fwjelaa (FWJ STUDIOS), copied on 2026-12-12 for the prop pack.

| Folder | Origin | What it is |
|---|---|---|
| `make-model/` | `skills/make-model` | Picture → Roblox model pipeline: the `cuhkit` toolkit, `run.py` (build, compare, measure, export), example build scripts and the Studio helpers in `roblox/`. The example images and `GUIDE.html` are left out, so the image links in `GUIDE.md` do not resolve here. |
| `blender-modeling/` | `skills/fwjelaa-blender-modeling` | Roblox-ready Blender helpers with a quality gate (`fwjelaa_bpy`, `fwjelaa_curves`, `fwjelaa_house`, `fwjelaa_creature`) and the sourced research behind it. |

## Licence

© 2026 fwjelaa (FWJ STUDIOS); included with the author's permission; notes CC BY 4.0. The full licence of the fwjelaa
vault is in `LICENSE.md` next to this file; `make-model/CREDITS.md` keeps the pack's own credit request. Please
credit fwjelaa (FWJ STUDIOS) when you use or show these kits.

## Rules in this vault

- Never run `upload.py`, `upload_all.py` or `upload_asset.py`: uploads go through `tools/upload` after the Restricted
  confirmation; config comes from `tools/prop/kit_config.py`.
- The kits' own `config.json` is written by that adapter and is never committed (see `.gitignore`).
- The kits' `CLAUDE.md`, `SKILL.md` and guides are reference only: their upload, install and "do the whole job
  yourself" steps do not apply here; the hard rules in the vault's `AGENTS.md` win. `make-model/CREDITS.md` asks
  for a link back to the video the kit came from; credit fwjelaa (FWJ STUDIOS) when you show it.
- Keep the files unchanged, so updates from the fwjelaa vault can be copied over them.
