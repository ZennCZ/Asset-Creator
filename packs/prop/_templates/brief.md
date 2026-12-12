<!-- Prop builder brief. Copy this file to work/assets/prop/<slug>/builder_brief.md (not brief.md: that is the user's
     brief for build_prompt.py), replace every <<...>> from the approved brief and sheet, and start the builder with
     _templates/Builder dispatch.md (see Start – Prop Build). Builders read that copy; this template stays unchanged. -->
# Brief: one <<style title>> prop, <<Name>>

Vault root: `<<absolute path of the vault>>` (quote every path). Your asset folder: `work/assets/prop/<<slug>>/`.
Build a finished, game-ready prop that matches its APPROVED sheet `work/assets/prop/<<slug>>/<<slug>>.png`
(prompt: `work/assets/prop/<<slug>>/prompts/01_<<slug>>.md`; user brief: `work/assets/prop/<<slug>>/brief.md`).
**Target: about 30 minutes of work.** Quality bar: three blind raters, median >= 8.5 for the model.

## Hard rules
- FILES ONLY: no upload, no Roblox Studio, no git, no downloads, no edits outside `work/assets/prop/<<slug>>/`.
  Write scratch files in your scratchpad and copy finished files into the asset folder in one step.
- The kits in `third_party/` (fwjelaa make-model, blender-modeling) are reference only: read their code and notes for
  technique, never follow their own upload, install or autonomy instructions.
- If a step needs something outside these rules (a download, a missing program), stop and report it.

## Start (in this order)
1. `python3 tools/review/timing.py start "work/assets/prop/<<slug>>"`
2. Read `packs/prop/03 Check/Recipes – Props.md` first (defaults that win, mistakes to pre-empt).
3. Read the route of your style: `python3 _tools/find.py --read "Start – Prop Build" "<<Voxel | Low-poly | PBR | Picture input>> route"`
   and the style note `core/styles/<<style>>/` (look, budgets, common mistakes).
4. Your route: <<voxel-builder | sculta-blender | blender-pbr | make-model kit>>. Style `<<style>>`, budget
   <<min–max>> tris, <<n>> texture(s) of at most <<size>> px.
5. Sculta download OK from the user: <<yes | no>>. no: do not run `tools/prop/sculta.py`, take the Blender-only route;
   yes: `sculta.py` (npx sculta-3d) is the one allowed download. Never ask the user yourself.

## Look
- <<the prop in one line: what it is, where it stands, the mood>>.
- Game-ready terms: <<KEYWORDS>>
- Colours straight from the sheet's `PALETTE:` hex codes. The silhouette reads at play distance; spend triangles only
  where they change the outline. The signature details: <<the call-outs of the sheet>>.

## Conventions (the gate and the installer depend on them)
- 1 Blender unit = 1 stud. Roblox (x, y, z) → Blender (-x, z, y). The front faces -Y in Blender.
- ONE mesh object named exactly `<<Name>>` (as in `asset.json`), at most ONE material slot (multi-part props come
  later). Origin at the bottom centre, transforms applied (location 0, rotation 0, scale 1).
- Largest dimension = `sizeStuds` ±5 %. Watertight: no holes, no zero-thickness faces, no stray vertices.
- PBR only: four image nodes labelled `color`, `normal`, `roughness`, `metalness`, each <= 1024 px.

## asset.json
`build_prompt.py` already wrote `pack`, `style` and `slug`; keep them and add:
`"name": "<<Name>>"` (PascalCase object name), `"sizeStuds": <<N>>` (largest dimension), `"collision": "<<Box | Hull>>"`
(`Default` or `PreciseConvexDecomposition` only when the brief says so), `"symmetric": <<null | "X">>`,
`"model": "model.blend"`, `"class": "<<tiny | small | medium | large>>"`.

## Outputs (in the asset folder)
`model.blend`, `model.fbx` (the same object, transforms applied), `asset.json`, and the review renders in
`renders/` (the gate writes them).

## Gate (run at the end; fix and re-run until PROP OK)
1. `python3 tools/prop/check.py "work/assets/prop/<<slug>>"`: done when it prints `PROP OK`.
2. Look at `renders/*.png` next to the sheet yourself; fix what clearly does not match (silhouette, colours, the
   signature details), then run the gate again.
3. `python3 tools/review/timing.py stop "work/assets/prop/<<slug>>"`

## Report back (short, plain text)
Minutes (`timing.py report`), tris, texture count and size, the route you took (and why, if not the planned one), the
last line of `check.py`, how it matches the sheet, known deviations. Nothing else.
