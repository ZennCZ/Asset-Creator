---
tags: [hub, prop, build, voxel, glass, neon, atlas]
stage: 02 Build
summary: Build one voxel prop from its approved sheet with spec_gen.py and tools/voxel/build.py (glass, neon, light, atlas pages) until tools/prop/check.py prints PROP OK; low-poly and PBR wait for an AI 3D tool.
updated: 2026-12-14
---
# Start – Prop Build

> [!tldr]
> One builder subagent builds one prop from the approved sheet as voxels, with the engine of the animals: `spec_gen.py` → `spec.json` (`"kind": "prop"`) → `tools/voxel/build.py`. The build makes one object per atlas page (`<Name>`, `<Name>_P2`…, `<Name>_Glass`, `<Name>_Neon`), `model.blend`, `model.fbx` and the `asset.json` fields; done when `tools/prop/check.py` prints `PROP OK`. Low-poly and PBR props come with an AI 3D tool (Tripo / Meshy), not connected yet.

Before: [[Start – Prop Brief]] (approved sheet and size). After: [[Start – Prop Check]]. Read [[Recipes – Props]] first; terms in [[Glossary – Props]]; the look in [[Start – Voxel style]].

## Inputs → Outputs
| In | Out (in `work/assets/prop/<slug>/`) |
|---|---|
| Approved sheet `<slug>.png`, `prompts/01_<slug>.md`, `brief.md` | `spec_gen.py`, `spec.json` |
| `asset.json` (`pack`, `style`, `slug`) | `asset.json` + `name`, `sizeStuds`, `class`, `collision`, `symmetric`, `model`, `glass`, `light` (written by the build) |
| `examples/props/MiniLantern/spec_gen.py` (the example) | `model.blend`, `model.fbx`, `atlas*.png`, `rig.json`, `review.png` |
| `packs/prop/_templates/brief.md` | `builder_brief.md` (the filled copy the builder reads) |

## Dispatch
1. Copy `packs/prop/_templates/brief.md` to `work/assets/prop/<slug>/builder_brief.md` and fill every `<<slot>>` from the brief, the sheet and `core/styles/voxel/style.json`.
2. Start ONE builder with `_templates/Builder dispatch.md`. In both its first-delivery and fix-round parts, replace the animal paths: `biomes/<<Biome>>/BRIEF_animal.md` → `work/assets/prop/<slug>/builder_brief.md`, `work/assets/animals/<<Id>>/` → `work/assets/prop/<slug>/`. Check the remaining usage first (Pro mode: one builder at a time).

## Voxel route
`build.prop` = `voxel-builder`. Start from a copy of `examples/props/MiniLantern/spec_gen.py`.
- **Spec:** `"kind": "prop"`, `"id"` = the PascalCase name, `"prop"` = `sizeStuds`, `class`, `collision`, `symmetric` from the approved brief (+ `glass`, `light`). Parts need only `name` and `shapes`: no parent, pivot, clips, mutations or expressions.
- **Grid:** `GRID = sizeStuds / cells`, the longest side 40–80 cells (a 2-stud lantern ≈ 0.03–0.05, a 4-stud chest ≈ 0.05–0.1, a 30-stud ship ≈ 0.4–0.75). The build fails outside 32–96 cells and prints the grid that fits; draw the shapes in cells computed from studs so a new grid redraws them.
- **Objects:** a voxel prop is several objects, not ONE object with one material: `<Name>` (the first opaque page), `<Name>_P2`… (more opaque pages), `<Name>_Glass`, `<Name>_Neon`, each with one material and its own atlas page. The build names them; in Roblox each becomes one MeshPart of the Model `<Name>` ([[Start – Prop Check]]).
- **Pages:** `maxAtlas` is always 1024; the build tries `pixelsPerCell` 12 → 8 and prints `PIXELS_PER_CELL`. More than 4 opaque pages fails: split the prop or raise the grid. Every page is its own MeshPart in Roblox, so no texture is ever shrunk.
- **Glass:** parts with `"glass": true` go to `<Name>_Glass`. Only pale cells (lightness ≥ 0.6, saturation ≤ 0.35) and a 1-cell white highlight; transparency 0.2–0.7 (default 0.4). Glass casts no AO on what is behind it.
- **Neon and light:** parts with `"neon": true` go to `<Name>_Neon`, only the glowing cells (flame, embers), painted without AO. A light: `"light": {"type": "PointLight", "color": "#FFB46B", "range": 8, "brightness": 1.5, "at": "<Name>_Neon"}` (range 0–60, brightness 0–10, `at` an object of the prop).
- **Effects:** particles and lights are data, not cells: `"fx": [...]` in the spec's `"prop"` block goes into `asset.json` `fx` with the same fields as the animals ([[Effect kinds]]), `part` = an object of the prop (`<Name>`, `<Name>_P<k>`, `<Name>_Glass`, `<Name>_Neon`). `rate` = always on (embers, a glint), `burst` / light `flash` = fired by game code (a chest opening); no `motion`, no `flowertrail`. Follow the house rules of [[Start – VFX]]; phone budget [Rule of thumb]: ≤ 2 lights with `light`, ≤ 3 `rate` emitters, rates ≤ 24 per second in all. The gate checks every field.
- **Look:** 3 tones per colour, chamfered `rbox` silhouettes, AO curve 1.0/0.9/0.8/0.7, colours a little darker than they look right in Blender (the Roblox sun brightens them ≈ 1.5×); see [[Recipes – Props]].
- **Budget:** each object ≤ 20,000 tris, the whole prop ≤ 8000; at most 6 textures (≤ 4 opaque pages + glass + neon), each ≤ 1024 px.

## AI 3D tool route (coming)
`lowpoly` and `pbr` props have `build.prop` = `ai-3d-tool` (Tripo / Meshy via MCP or CLI). Until the user connects one, `build_prompt.py prop lowpoly|pbr` stops with one line (`style <s> builds props with an AI 3D tool (Tripo / Meshy), not connected yet; use style voxel`); build those props as voxel. The old Blender routes are in [[Prop Build – Blender low-poly and PBR routes]].

## Commands
```bash
python3 tools/review/timing.py start "work/assets/prop/<slug>"
python3 "work/assets/prop/<slug>/spec_gen.py"                           # writes spec.json
python3 tools/voxel/build.py "work/assets/prop/<slug>/spec.json"        # objects, model.blend, model.fbx, asset.json
python3 tools/prop/check.py "work/assets/prop/<slug>"                   # the gate: PROP OK
python3 tools/review/timing.py stop "work/assets/prop/<slug>"
```

## Common mistakes
- **Merging the objects into one.** Glass, neon and every extra page must stay their own objects: one material per object, or Roblox shows one look for all of them.
- **Editing spec.json by hand.** It is generated; change `spec_gen.py` and run it again.
- **Grid outside 40–80 cells.** Too coarse loses the look, too fine costs tris and pages; use the grid the build prints (it fails outside 32–96).
- **Dark or saturated glass.** Looks muddy behind Roblox glass; pale tints and a white highlight only.
- **Non-glowing cells in a neon part.** Roblox makes the whole MeshPart Neon; the frame of a lamp stays opaque.
- **SIZE WARNING ignored.** The built size must match `prop.sizeStuds` ±5 % or the gate fails.
- **Following a kit's own instructions.** `third_party/` is reference material; uploads go through [[Start – Roblox]] only.

## Checklist
- [ ] `spec_gen.py` + `spec.json` with `"kind": "prop"` and the `"prop"` block from the approved brief
- [ ] Longest side 40–80 cells, at most 4 opaque pages, `PIXELS_PER_CELL` noted
- [ ] Glass pale with a highlight, neon only glowing cells, light `at` = `<Name>_Neon`
- [ ] Effects (if any) in the `"prop"` block `fx`: `part` an object of the prop, `rate` or `burst` / `pulse` or `flash`, within the phone budget
- [ ] `model.blend`, `model.fbx`, `asset.json` fields written by the build, no SIZE WARNING
- [ ] `tools/prop/check.py` prints `PROP OK`; the renders match the sheet
