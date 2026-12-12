---
tags: [archive, prop, lowpoly, pbr, sculta, blender]
stage: 99 Archive
summary: The Blender low-poly (Sculta) and PBR prop routes, archived 2026-12-12 when props moved to voxel; the code stays for the AI 3D tool route.
updated: 2026-12-12
---
# Prop Build – Blender low-poly and PBR routes

> [!tldr]
> Archived 2026-12-12: low-poly and PBR props built by hand in Blender scored up to 9.3 but did not look good enough (Tidewood Chest 8.3 after 3 rounds, Ironwake Lantern 9.3). Props are voxel now; low-poly and PBR wait for an AI 3D tool (Tripo / Meshy, `build.prop` = `ai-3d-tool`). `tools/prop/sculta.py` and the PBR map checks in `tools/prop/check.py` stay with their tests for that route.

Moved here from `packs/prop/02 Build/Start – Prop Build.md` without changes to the text of the routes. Current route: [[Start – Prop Build]].

## Low-poly route
`build.prop` = `sculta-blender` ([[Start – Low-poly style]]):
1. Write a `.sculta` blockout (big → medium → small shapes) in the asset folder.
2. **Ask the user before the first run:** `npx -y sculta-3d` downloads the Sculta package on first use: ask the user before the first run (file, source npm, size). The main session asks (see Dispatch) and writes the answer into the builder brief; no OK, no run.
3. `python3 tools/prop/sculta.py <file.sculta> <asset>/blockout/` → `blockout.glb`, `blockout.png` and a critique. Exit 3 = not watertight (fix the blockout); **exit 4 = no Node: take the Blender-only route** (model the same blockout from primitives in Blender, then step 4).
4. Import the `.glb` in Blender → one-segment bevel, weighted normals, gradient (palette) atlas ≤ 512 px → join into ONE object named as in `asset.json`, one material → origin bottom centre, apply transforms → `model.blend` + `model.fbx`.

Dispatch step for low-poly: before filling the builder brief, the main session (never the builder) asks the user for the Sculta download: file `sculta-3d`, source npm, size from `npm view sculta-3d version dist.unpackedSize` (about 1.6 MB for 0.4.6), and fills the slot `Sculta download OK from the user` with yes or no.

## PBR route
`build.prop` = `blender-pbr` ([[Start – PBR style]]): model in Blender at 1 unit = 1 stud → UV unwrap at one texel density → bake normal and AO from the high detail, paint colour, roughness and metalness → one material with four image nodes labelled `color`, `normal`, `roughness`, `metalness`, each ≤ 1024 px (the gate checks the labels) → `model.blend` + `model.fbx`. In Roblox the maps go on a SurfaceAppearance.

## Picture input route
When the user gives a picture of the object: run `python3 tools/prop/kit_config.py` (writes the kit's `config.json` with no owner id), then build with the techniques of `third_party/fwjelaa/make-model` (reference only: never its upload scripts, install or autonomy steps). Finish to the same conventions and the same gate.

## Commands
```bash
python3 tools/prop/sculta.py "work/assets/prop/<slug>/<slug>.sculta" "work/assets/prop/<slug>/blockout"   # low-poly, after the user's OK
python3 tools/prop/kit_config.py                       # picture route only
```

## Mistakes from these routes
- **Several objects.** The Blender gate wanted ONE mesh object with the `asset.json` name; join the parts.
- **Two material slots.** Roblox allows one material per MeshPart [Docs].
- **Origin at the bounding-box centre.** Bottom centre for floor props; apply transforms after moving it.
- **Running `npx` without asking.** The first `sculta-3d` run downloads a package: that needs the user's OK.
- **Following a kit's own instructions.** `third_party/` is reference material; uploads go through [[Start – Roblox]] only.
- **PC-sized textures.** Over the style's `textureSize` fails the gate; see [[Research – Props]].
