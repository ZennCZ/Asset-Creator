---
tags: [voxel, face, expressions, atlas, markers, kit, experiment]
stage: 03 Voxel Model
summary: Optional animated face - a static Face bone on its own atlas page, named expressions that repaint only its cells, Face clip markers and Kit.setExpression.
updated: 2026-12-02
---
# Face expressions

> [!tldr]
> An animal may get an animated face: a static `Face` bone (a flat eye-band plate) with `"ownPage": true`, plus spec `"expressions"` whose sets only **repaint** the plate's cells. The build writes one small texture per expression (`face_<Name>.png`), mutations get variants, clip markers `Face` = `<Name>` switch it in the Blender previews and in Roblox (VoxelAnimalKit 1.2). Animals without these fields build, upload and play exactly as before.

Approved as an experiment on 2026-12-02; first user: Echo Warden (`work/biomes/SignalCaverns/DESIGN_EchoWarden.md`).

## Spec (written by `spec_gen.py`)
```python
parts.append({"name": "Face", "parent": "Head", "pivot": [0, 18, -11.5], "ownPage": True, "shapes": [
    {"box": [-7, 15, -12, 7, 21, -11], "color": "fur"},                                   # full rectangle of cells
    {"box": [-5, 16, -12, -2, 18, -11], "color": "eye pale", "op": "paint", "mirror": "x"},
    {"box": [-4, 16, -12, -3, 17, -11], "color": "ink", "op": "paint", "mirror": "x"}]})  # = the default face
spec["expressions"] = {"part": "Face", "default": "Neutral", "sets": {
    "Blink": [{"box": [-5, 16, -12, -2, 18, -11], "color": "fur dark", "op": "paint", "mirror": "x"},
              {"box": [-5, 16, -12, -2, 17, -11], "color": "ink", "op": "paint", "mirror": "x"}],
    "Focus": [...], "Ping": [...]}}
```
- A set = voxlib shapes in the Face part's own coordinates, applied **on top of** the part's own shapes. Every shape needs `"op": "paint"` and a palette colour name; `"mirror": "x"` works. The part's own paint is the default expression.
- Names: letters and digits only (`Blink`, not `Wide_Eyes`), unique ignoring case; the default is not a set.
- Needs `"maxAtlas"` (pages). The Face page counts towards the 3-page limit.
- The build fails clearly on: an unknown colour, a shape without `"op": "paint"`, a changed cell set, a Face without `"ownPage"`, no `"maxAtlas"`.
- Make the plate a full rectangle and paint every state (open, closed, slit) onto the same cells. Mouth movement belongs to a `Jaw` bone, not the texture.
- `clipcheck.json`: put `["Face", "Head"]` into `"static"`.

## Outputs (`work/assets/animals/<Id>/`)
| File | From | What |
|---|---|---|
| `atlas_p<k>.png` | build | the Face page = the default expression; the Face is alone on it, after the other pages |
| `face_<Name>.png`, `face_<Name>_keep.png` | build | one per non-default expression, same size as the page, only the Face texels differ (same packing, AO, jitter) |
| `face_<Name>_skin.png` | build | only with `"fossilSkin"` (the Fossil mask of that expression) |
| `face_<Name>_Golden / _Crystal / _Spectral / _Fossil.png` | `mutations.py` | same ramps and the **same** brightness normalisation as the pages (taken over the pages only); no Tint |

`rig.json` gets `"expressions": {"part": "Face", "page": 3, "default": "Neutral", "names": ["Neutral", "Blink", ...], "files": {"Blink": "face_Blink.png", ...}}`. A rebuild removes `face_*` files of dropped expressions. Do not keep other files named `face_*.png` in an animal folder.

## Clip markers (`anims.py`)
KeyframeMarker name `Face`, value = an expression name. They pass through `smooth.loop` / `smooth.oneshot` / `kfs.py` like `Fx` markers:
```python
smooth.loop(ID, rig_path, "Idle", T["Idle"], idle, "Idle",
            markers=[(2.4, "Face", "Blink"), (2.55, "Face", "Neutral"), (4.0, "Face", "Focus"), (5.6, "Face", "Neutral")])
smooth.oneshot(ID, rig_path, "Celebrate", [(0.0, rest, [("Face", "Focus")]),
                                           (0.75, peak, [("Face", "Ping"), ("Fx", "FxPingFlash")]),
                                           (1.15, peak, [("Face", "Neutral")]), (1.7, rest)])
```
- The face at time t = the last `Face` marker at or before t; none = the default. So a clip without a marker at 0 starts with the default.
- A loop must end with the face it starts with (its marker at 0, else the default): end the loop with a `Face` marker back to it.
- Loop markers land on the nearest key (Idle: every 1/30 s, others 64 per cycle).

## Gate (`clipcheck.py`, only when `rig.json` has `"expressions"`)
Fails on: a `Face` value that is not an expression; two `Face` markers at the same time; a loop that ends with another face than it starts with; a missing `face_<Name>.png` / `_keep.png` or one of the wrong size; a Face that is not alone on its page; any clip key that moves the Face (it must stay at rest: move the Head). It prints `face: N expressions (...), M Face markers`. `mutations.py` fails when a build face file is missing.

## Previews
`tools/anim/blender_preview.py` swaps the Face page image every frame to the expression active at that time, so the clip strips, bigsheets and mp4s show the faces. [Measured] synthetic test animal, 2026-12-02: in the 3/4 view exactly the frames with a non-default face differ from a render without the swap; without markers the render is pixel-identical to the old tool. In the side view a plate seen edge-on hides the change. `blender_showcase.py` does not swap faces yet.

## Roblox
- **Upload** (`biome_upload.py`): every `face_<Name>.png` (Base) and its Golden / Crystal / Spectral variant as a Decal, ledger key `animals/<Id>/face_<Name>_<Variant>`.
- **Bundle** (`biome_bundle.py`): `"face": {"part", "default", "names", "tex": {<Name>: {"Base", "Golden", "Crystal", "Spectral"}}}`; unresolved decals go to `"decals"` like the pages.
- **Installer**: the Face MeshPart gets `Expr_<Name>` (Normal) and `Expr_<Name>_<Variant>`; the model gets `FacePart`, `FaceDefault` and `KitVersion` `1.2`. The check reports `faces` and flags `Face` markers that name no expression.
- **Kit 1.2**: `Kit.setExpression(model, name)` (nil = the default) sets the Face `TextureID` for the current mutation: `Expr_<name>_<Mutation>` for Golden / Crystal / Fossil / Spectral, `Expr_<name>` for Normal, the page texture (`Tex_<Mutation>` / `Tex_Base`) for the default. It stores the name in the model attribute `Expression`; `Kit.setMutation` shows it again. The Animator shows `Face` markers, resets to the marker at 0 (or the default) when a clip starts, and gives the face back to the motion clip when an action clip ends.
- **Rainbow** always shows the default face: its SurfaceAppearance overlay can only be set at edit time.
- [Unverified] The kit cases in `tools/roblox/tests/BiomeKit.test.luau` (section 18) and the replication order (a Script's `setMutation` versus the client's face) have not run in Studio yet.

## Exports
`biome_engine_export.py` copies `<Id>_Face_<Name>(_<Variant>).png` next to the page textures; clip markers become pose markers `Face:<Name>`. [Measured] the synthetic animal exported and passed verify, pages and privacy checks.

Back to [[Start – Voxel Model]].
