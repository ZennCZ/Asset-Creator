<!-- Prop builder brief (voxel). Copy this file to work/assets/prop/<slug>/builder_brief.md (not brief.md: that is
     the user's brief for build_prompt.py), replace every <<...>> from the approved brief and sheet, and start the
     builder with _templates/Builder dispatch.md (see Start – Prop Build). Builders read that copy. -->
# Brief: one voxel prop, <<Name>>

Vault root: `<<absolute path of the vault>>` (quote every path). Your asset folder: `work/assets/prop/<<slug>>/`.
Build a finished, game-ready voxel prop that matches its APPROVED sheet `work/assets/prop/<<slug>>/<<slug>>.png`
(prompt: `work/assets/prop/<<slug>>/prompts/01_<<slug>>.md`; user brief: `work/assets/prop/<<slug>>/brief.md`).
**Target: about 30 minutes of work.** Quality bar: three blind raters, median >= 8.5 for the model; it must look at
least as good as the voxel animals of Catching Animals.

## Hard rules
- FILES ONLY: no upload, no Roblox Studio, no git, no downloads, no edits outside `work/assets/prop/<<slug>>/`.
  Write scratch files in your scratchpad and copy finished files into the asset folder in one step.
- If a step needs something outside these rules (a download, a missing program), stop and report it.

## Start (in this order)
1. `python3 tools/review/timing.py start "work/assets/prop/<<slug>>"`
2. Read `packs/prop/03 Check/Recipes – Props.md` (defaults that win, mistakes to pre-empt).
3. `python3 _tools/find.py --read "Start – Prop Build" "Voxel route"` and `core/styles/voxel/Start – Voxel style.md`.
4. Copy `examples/props/MiniLantern/spec_gen.py` to the asset folder and rewrite it for this prop (keep its
   structure: palette, one function per part, `make_spec()`, `main()`).

## Spec
- `"kind": "prop"`, `"id": "<<Name>>"`, `"prop": {"sizeStuds": <<N>>, "class": "<<tiny | small | medium>>",
  "collision": "<<Box | Hull>>", "symmetric": <<"X" | null>><<, "glass": {"transparency": 0.2–0.7}>><<, "light": {...}>>}`.
- Grid: `GRID = <<N>> / <<cells, 40–80>>`; compute every shape in cells from studs so a new grid redraws it.
- Parts by role: opaque parts (one object `<<Name>>`, more pages → `<<Name>>_P2`…), `"glass": true` parts
  (`<<Name>>_Glass`: <<the glass parts or "none">>), `"neon": true` parts (`<<Name>>_Neon`: <<the glowing parts or "none">>).
- Light: <<none | {"type": "PointLight", "color": "#RRGGBB", "range": 8, "brightness": 1.5, "at": "<<Name>>_Neon"}>>.
- Effects: `"fx"` in the `"prop"` block: <<effects or "none">> (fields of `packs/animal/06 VFX/Effect kinds.md`,
  `part` = an object above; `rate` = always on, `burst` / light `flash` = fired by game code; no `motion`).

## Look
- <<the prop in one line: what it is, where it stands, the mood>>.
- Game-ready terms: <<KEYWORDS>>
- Colours straight from the sheet's `PALETTE:` hex codes, 3 tones each (dark ≈ 0.72×, light ≈ 1.3×), a little
  darker than they look right in Blender (the Roblox sun brightens ≈ 1.5×). Chamfered `rbox` silhouettes, painted
  detail (painting costs no tris). Glass pale with a 1-cell white highlight. The signature details: <<the call-outs>>.

## Build and gate (fix and re-run until PROP OK)
1. `python3 "work/assets/prop/<<slug>>/spec_gen.py" && python3 tools/voxel/build.py "work/assets/prop/<<slug>>/spec.json"`
   (no `SIZE WARNING`, at most 4 opaque pages).
2. `python3 tools/prop/check.py "work/assets/prop/<<slug>>"`: done when it prints `PROP OK`.
3. Look at `renders/*.png` next to the sheet yourself; fix what clearly does not match, then build and gate again.
4. `python3 tools/review/timing.py stop "work/assets/prop/<<slug>>"`

## Report back (short, plain text)
Minutes (`timing.py report`), grid and cells, `PIXELS_PER_CELL`, objects, tris, the last line of `check.py`, how it
matches the sheet, known deviations. Nothing else.
