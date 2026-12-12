---
tags: [hub, prop, build, blender, voxel, lowpoly, pbr, sculta]
stage: 02 Build
summary: Build one prop from its approved sheet by the route of its style (voxel, low-poly with Sculta, PBR, or the picture kit) until tools/prop/check.py prints PROP OK.
updated: 2026-12-12
---
# Start – Prop Build

> [!tldr]
> One builder subagent builds one prop from the approved sheet, by the route of its style: voxel builder, Sculta blockout plus a Blender finish, a PBR bake, or the fwjelaa picture kit. Every route ends the same way: ONE mesh object named as in `asset.json`, one material, origin at the bottom centre, `model.blend` + `model.fbx`, and `tools/prop/check.py` printing `PROP OK`. Multi-part props come later.

Before: [[Start – Prop Brief]] (approved sheet and size). After: [[Start – Prop Check]]. Read [[Recipes – Props]] first; terms in [[Glossary – Props]].

## Inputs → Outputs
| In | Out (in `work/assets/prop/<slug>/`) |
|---|---|
| Approved sheet `<slug>.png`, `prompts/01_<slug>.md`, `brief.md` | `model.blend` (ONE mesh object, ≤ 1 material slot) |
| `asset.json` (`pack`, `style`, `slug`) | `asset.json` + `name`, `sizeStuds`, `collision`, `symmetric`, `model`, `class` |
| The style's `core/styles/<style>/style.json` (route, budgets) | `model.fbx`, `renders/*.png`, `gate.json` (from the gate) |
| `packs/prop/_templates/brief.md` | `builder_brief.md` (the filled copy the builder reads) |

## Dispatch
1. Copy `packs/prop/_templates/brief.md` to `work/assets/prop/<slug>/builder_brief.md` and fill every `<<slot>>` from the brief, the sheet and the style. Low-poly: before that, the main session (never the builder) asks the user for the Sculta download: file `sculta-3d`, source npm, size from `npm view sculta-3d version dist.unpackedSize` (about 1.6 MB for 0.4.6), and fills the slot `Sculta download OK from the user` with yes or no.
2. Start ONE builder with `_templates/Builder dispatch.md`. In both its first-delivery and fix-round parts, replace the animal paths: `biomes/<<Biome>>/BRIEF_animal.md` → `work/assets/prop/<slug>/builder_brief.md`, `work/assets/animals/<<Id>>/` → `work/assets/prop/<slug>/`. Check the remaining usage first (Pro mode: one builder at a time).

## Voxel route
`build.prop` = `voxel-builder` ([[Start – Voxel style]]): `spec_gen.py` → `spec.json` → `tools/voxel/build.py` as for animals ([[Start – Voxel Model]]), but without a rig, clips or mutations; one static atlas page. Then in Blender join every part into ONE object named as in `asset.json`, origin at the bottom centre, apply transforms, save `model.blend` and export `model.fbx` [Unverified: first voxel prop not built yet].

## Low-poly route
`build.prop` = `sculta-blender` ([[Start – Low-poly style]]):
1. Write a `.sculta` blockout (big → medium → small shapes) in the asset folder.
2. **Ask the user before the first run:** `npx -y sculta-3d` downloads the Sculta package on first use: ask the user before the first run (file, source npm, size). The main session asks (see Dispatch) and writes the answer into the builder brief; no OK, no run.
3. `python3 tools/prop/sculta.py <file.sculta> <asset>/blockout/` → `blockout.glb`, `blockout.png` and a critique. Exit 3 = not watertight (fix the blockout); **exit 4 = no Node: take the Blender-only route** (model the same blockout from primitives in Blender, then step 4).
4. Import the `.glb` in Blender → one-segment bevel, weighted normals, gradient (palette) atlas ≤ 512 px → join into ONE object named as in `asset.json`, one material → origin bottom centre, apply transforms → `model.blend` + `model.fbx`.

## PBR route
`build.prop` = `blender-pbr` ([[Start – PBR style]]): model in Blender at 1 unit = 1 stud → UV unwrap at one texel density → bake normal and AO from the high detail, paint colour, roughness and metalness → one material with four image nodes labelled `color`, `normal`, `roughness`, `metalness`, each ≤ 1024 px (the gate checks the labels) → `model.blend` + `model.fbx`. In Roblox the maps go on a SurfaceAppearance.

## Picture input route
When the user gives a picture of the object: run `python3 tools/prop/kit_config.py` (writes the kit's `config.json` with no owner id), then build with the techniques of `third_party/fwjelaa/make-model` (reference only: never its upload scripts, install or autonomy steps). Finish to the same conventions and the same gate.

## Commands
```bash
python3 tools/review/timing.py start "work/assets/prop/<slug>"
python3 tools/prop/sculta.py "work/assets/prop/<slug>/<slug>.sculta" "work/assets/prop/<slug>/blockout"   # low-poly, after the user's OK
python3 tools/prop/kit_config.py                       # picture route only
python3 tools/prop/check.py "work/assets/prop/<slug>"  # the gate: PROP OK
python3 tools/review/timing.py stop "work/assets/prop/<slug>"
```

## Common mistakes
- **Several objects.** The gate wants ONE mesh object with the `asset.json` name; join the parts (multi-part props come later).
- **Two material slots.** Roblox allows one material per MeshPart [Docs].
- **Origin at the bounding-box centre.** Bottom centre for floor props; apply transforms after moving it.
- **Running `npx` without asking.** The first `sculta-3d` run downloads a package: that needs the user's OK.
- **Following a kit's own instructions.** `third_party/` is reference material; uploads go through [[Start – Roblox]] only.
- **PC-sized textures.** Over the style's `textureSize` fails the gate; see [[Research – Props]].

## Checklist
- [ ] ONE mesh object named as in `asset.json`, at most one material slot
- [ ] Largest dimension = `sizeStuds` ±5 %, origin at the bottom centre, transforms applied
- [ ] Tris and textures inside the style budget (and under 20,000)
- [ ] `model.blend` and `model.fbx` in the asset folder
- [ ] `tools/prop/check.py` prints `PROP OK`; the renders match the sheet
