# Voxel animal archetypes: where to start a model

Read this instead of studying voxlib and the archetype sources. Copy the archetype's folder into
`assets/animals/<Id>/`, keep its helpers (the local Part class, `emit()`, `tone()`, the spec writer at the end of
`main()`), replace the body-part builders, then copy the clip template after the first build. Binding look: the
approved sheet `assets/sheets/<slug>/<Id>.png` and its prompt in `assets/sheets/<slug>/prompts/` (PALETTE = palette,
PARTS = bones, BONE TREE = parents). Bones, size, rig, neon, glass, fx: `biomes/<Biome>/animals.json`.

The helpers you keep (Part class, `emit()`, `tone()`, the spec writer) become part of your own animal: ship and sell
that freely. The Meganeura and TerrorBird animals themselves (their body-part builders and models built from them)
stay under the free pack's licence and are not yours to share or sell: see `LICENSE.md`.

## 1. Start by archetype

| Body plan | Copy | Clip template | First things to change |
|---|---|---|---|
| flying insect | `examples/archetypes/Meganeura/` | `tools/anim/templates/flyer.py` | rename WingL/R + Wing2L/R to WingFL/FR + WingBL/BR; drop the parts your animal lacks (Jaw, Eyes, LegL/R, Tail1/2); `pixelsPerCell` 5 -> 12 + `maxAtlas` 1024 + `padding` 2; delete `"fossilSkin"` |
| bird | `examples/archetypes/TerrorBird/` | `tools/anim/templates/bird.py` | drop Neck, Jaw, Crest, Eyes (Head parent = Body); Tail1 -> Tail; tiny wings -> big folded fans; `pixelsPerCell` 5 -> 12 + `maxAtlas` 1024 + `padding` 2; delete `"fossilSkin"` |
| quadruped | none ships in 0.1.0 yet (planned example animal); build from the sheet | `tools/anim/templates/quadruped.py` | re-measure the pivots (body, neck, legs, tail) from the sheet's side view; keep the leg builders that put each sole on its lowest voxel row |

Both shipped archetypes are older models: they use `pixelsPerCell` 5 and the Fossil skin mask. New animals use 12 and
no Fossil.

Bird: TerrorBird draws every feather in ONE plane (`blades_zy(P, blades, x0, x1)`, side view z-y) and builds the body
from one side-profile polygon (`BODY_PTS` + `body_hw()`), which maps directly onto a round standing bird.

Moving cells of some colours into a new part (the tool for Neon and glass bones), as a method of the local Part class:
```python
def take(self, colours):
    """Move the cells of these colours out of this part into a new Part (for Neon / glass bones)."""
    out = Part()
    for c, col in list(self.c.items()):
        if col in colours:
            out.c[c] = col
            del self.c[c]
    return out
```
(Check the attribute names of the Part class in the archetype you copied: Meganeura and TerrorBird store cells in
`P.c`.)

## 2. voxlib in brief (`tools/voxel/voxlib.py`)

What spec_gen scripts call (the `_` ones are used anyway):
- `_shape_cells(shape: dict)` -> iterator of cells (i, j, k) of one shape (wrapped as local `sc / box / rbox / ell`):
  `{"box": [x0,y0,z0,x1,y1,z1]}` half-open; `{"rbox": [...], "cut": 1|2|3, "axes": "xyz"}` chamfered box (cut 2 = 45 deg);
  `{"ellipsoid": {"c": [x,y,z], "r": [rx,ry,rz]}}`; `{"cylinder": {"axis": "y", "c": [...], "r": [ra, rb], "len": [a0, a1]}}`.
- `load_parts(spec: dict) -> list[Part]` (name, parent, pivot, cells): resolves `mirrorOf`.
- `greedy_mesh(cells: set) -> list[Quad]`: tris = 2 x quads; `Quad.w / Quad.h` give the texel area.
- `_part_ppc(spec: dict, default: int) -> dict[str, int]`: pixelsPerCell per part (a mirror inherits its source's).
- `voxelize_part(shapes: list[dict]) -> dict[cell, colour]`: shapes in order, "op" add / paint / erase, "mirror": "x".
- `build(spec: dict) -> dict` (mesh, atlas, rig, pages; writes nothing). `check(spec, rig) -> list[str]`: tris >
  limits.tris (default 5000), parts > limits.parts (**default 12**), unknown parent, L/R pair voxel counts differ
  (unless listed in "asymmetric"). `tools/voxel/build.py` = `write_outputs()` + Blender; prints tris, parts, pages, issues.

Local helpers to copy, not rewrite: the Part methods `add(sym=)`, `paint`, `erase`, `mirrored`, `emit` (both
archetypes) and `symmetrize` (TerrorBird); TerrorBird's `tone(P, key, base, dark, light)` makes top cells light, bottom
cells dark and hashed facets. `emit()` merges cells into coloured boxes (greedy meshing ignores colour, so paint costs
no tris). Flyers / birds: PRIORITY + `taken` in main() drops cells
claimed by two parts (no z-fighting).

## 3. Conventions
- Faces -Z, +Y up, x = right; origin = bottom centre (lowest voxel on y 0). L parts at -X (the animal's own left).
- `"grid": 0.1`; largest rest dimension 5-8 studs (50-80 cells). The installer scales to animals.json `"size"`: never scale.
- `"pixelsPerCell": 12`, `"maxAtlas": 1024`, `"padding": 2`, at most 3 pages (finish.py fails the build step at 4).
- Per-part override: when voxlib says a part does not fit one page, give that part `"pixelsPerCell": K` (10-11 only).
- mirrorOf: cells x -> -x-1, pivot x -> -x, colours copied; a parent ending in L becomes its R twin if that part is
  already listed (list the R parent before its R child). An explicit `"parent"` ending in L is swapped too; to keep an L parent, list the mirrored part before the R twin of that parent.
- Limbs overlap the body by 1-2 cells, pivot inside the overlap; a limb's outer face sits 1 cell inside the flank.
- Budgets: Common / Uncommon `{"tris": 4000}`, Rare 5000, Epic 6500, Legendary `{"tris": 6500, "parts": 16}`.
- `"sheet": "../../sheets/<slug>/<Id>.png"`. Edit spec_gen.py, never the generated spec.json.

## 4. Palette from the sheet
- Base tone = the exact hex of the prompt's PALETTE line, quoted in a comment above PALETTE. 3 tones per family,
  named like `fur`, `furDark`, `furLight`: Dark about 0.72 x base, Light about 1.3 x; pale colours take smaller steps
  (a cream: 214 / 242 / 252).
- `"mutationKeep"`: eyes, mouth inside, glowing accents. Without the key only colours named eye / pupil / iris are
  kept; everything else is recoloured by Golden / Crystal / Spectral.
- Neon parts (animals.json `"neon"`): Roblox makes the whole MeshPart Neon, so the part holds ONLY glowing voxels
  (`take(GLOW)`), and those colours go into mutationKeep.
- Glass parts (animals.json `"glass"`): the installer sets the whole part to Transparency 0.35: see-through voxels
  only, pale with a 1-cell white highlight; dark or saturated cells turn muddy behind glass.

## 5. Review mistakes and their prevention
| Mistake (criterion) | Prevention |
|---|---|
| Dark face under a hat or mane (V5) | the accessory over the face gets `"overlay": true` in its part: it takes AO but casts none on the face; face one tone lighter than the body |
| Shoulder block poking out of the flank (V5) | limb outer face 1 cell inside the flank; check renders/stress.png and stress_side.png |
| Texel mismatch: one part at ppc 8 next to parts at 12 (V8) | one texel density: every part at 12, an override only 10-11 on a plain big part, never 8: split the part instead |
| 4 atlas pages (V7 / V8) | print the page estimate at the end of main() (below). Measured: 2.40 -> 3 pages, 2.78-3.09 -> 4. Keep <= 2.4 |
| Small head detached from the body (V3) | cranium overlaps Body / Neck by 2-3 cells, pivot inside; chibi face >= 8 cells wide; judge the side render |
| Colours off the sheet (V6, grey instead of brown) | base hexes from the prompt; compare `review_vs_sheet.png` (written by build) before any review |
| Walk = Run = Idle at strip size (P1 / P2) | keep the template contrasts: Walk duty 0.62 stride 0.50 HIP; Run duty 0.40 stride 0.80 HIP with pitch + bob; Idle beats on `smooth.hold`. Compare the strips in anims/preview side by side |
| No ornament lag (P5) | every tail / ear / mane / antenna link on `smooth.chain(..., lag=0.13)`; list the [parent, child] pairs as "chains" in `<Id>/clipcheck.json`: motioncheck then demands a lag of 0.08-0.3 cycle |
| Soft impacts (P6) | the Celebrate land key is a real squash (Body -0.03 to -0.04 H, pitch +3), reached fast and settled slowly, with ("Land", "") on that key |
| Spawn underground fails clipcheck | `<Id>/clipcheck.json` "emerge": {"Spawn": the template's EMERGE (quadruped and bird templates; a flyer needs none)} |
| Evidence missing in the first round | run the FULL finish.py (icons, preview, bigsheet) before make_review_pack.py |

Page estimate (end of `main()`, after spec.json is written; `voxlib`, `json` and `out` exist there):
```python
loaded = json.loads(out.read_text(encoding="utf-8"))
ppc = voxlib._part_ppc(loaded, 12)
page_equiv = sum((q.w * ppc[p.name] + 4) * (q.h * ppc[p.name] + 4)
                 for p in voxlib.load_parts(loaded) for q in voxlib.greedy_mesh(set(p.cells))) / 1024 ** 2
print("pageEquiv", round(page_equiv, 2))
```

## 6. Clip templates
- Copy to `assets/animals/<Id>/anims.py`; set ID, SIZE (animals.json "size"), FX; tune only lines marked TUNE and the
  Eat / Celebrate / Spawn beats (signature). Pivots come from rig.json, so build the model first.
- FX["Celebrate"] / FX["Spawn"] are the markers of ONE beat: `[("Fx", "FxBurst")]` (`smooth.oneshot` takes
  2-tuples). FX["Idle"] in bird.py feeds `smooth.loop`: `[(5.3, "Fx", "FxJolt")]`.
- The quadruped Idle head look is 13 deg (22 deg broke the Idle jerk limit). About 20 deg is possible only with longer
  eases (ramps >= 1.2 s). Never add keys or touch `tools/anim/motion_limits.json`. No Neck = the whole look goes into
  the Head and Idle jerk is closer to the limit: the template already drops the Idle look to 10 deg (13 deg with a Neck); do not raise it.
- quadruped.py finds Tail1..Tail3 as one chain. Several tails: replace `TAILS` and the tail loop in `pose_at()` with
  one `smooth.chain` call per tail.
- flyer.py: hind wings (a "B" after "Wing") trail by 0.08 cycle; parts on a wing ride with it. Wrong flap direction in
  the preview -> FLAP_SIGN = -1. No ground parts, so no paw-slip check.
- bird.py: stands in Idle / Eat, flies in Walk / Run (legs tucked), lands for Celebrate / Spawn; decorative parts on
  the Head follow it. An orbiting ornament: add `p["<Bone>"] = {"r": (0, 360 * u, 0)}` in idle().
- `<Id>/clipcheck.json`: "static" [[decorative bone, parent]], "ground" (Leg* by default), "emerge", "chains" (e.g.
  [["Tail1", "Tail2"]]).
- Timing per size class: `smooth.TIMING` (S <= 22, M <= 40, L above) and `smooth.FLY_TIMING` for flyers.

## 7. Gate, in this order
```
python3 tools/review/timing.py start "assets/animals/<Id>"
mkdir -p "assets/animals/<Id>" && cp -R examples/archetypes/<Archetype>/. "assets/animals/<Id>/"   # the row of section 1
python3 "assets/animals/<Id>/spec_gen.py"                                       # writes spec.json, prints cells
python3 tools/voxel/build.py "assets/animals/<Id>/spec.json" --no-renders       # first build -> rig.json
cp tools/anim/templates/quadruped.py "assets/animals/<Id>/anims.py"              # the template of section 1
python3 tools/anim/finish.py "assets/animals/<Id>" --fast              # tuning loop: build kfs clipcheck motioncheck mutations
python3 tools/anim/finish.py "assets/animals/<Id>" --fast --from kfs   # clip-only changes, skips the build
python3 tools/anim/finish.py "assets/animals/<Id>"                     # final, from build: + icons preview bigsheet -> FINISH OK
python3 tools/review/make_review_pack.py "assets/animals/<Id>" --round 1   # -> review/round1/prompt.md
python3 tools/review/timing.py stop "assets/animals/<Id>"
```
finish.py stops at the first failing step, prints its last lines and writes finish.json (read by
make_review_pack.py). The final run starts at build, so mutation atlases and icons come from the final model. The main
session sends prompt.md to 3 raters and runs `tools/review/review_median.py` (bar 8.5 for model and animation); for
a fix round: `timing.py start` again, fix from review/round<N>/fix.md, rerun the full finish.py, then `--round 2`.
