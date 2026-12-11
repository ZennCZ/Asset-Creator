<!-- Builder brief. Copy this file to work/biomes/<Biome>/BRIEF_animal.md, replace every <<...>> and fill one table row per
     animal at the end. Builders read that copy (see _templates/Builder dispatch.md); this template stays unchanged. -->
# Brief: one voxel animal of the <<biome name>> biome

Vault root: `<<absolute path of the vault>>` (quote every path). Your animal `<Id>` is named in the task message.
Produce in `work/assets/animals/<Id>/` a finished voxel model with atlas pages, all six clips, the mutation atlases (Golden,
Crystal, Tint, Spectral) and the icons, matching its APPROVED sheet `work/assets/sheets/<<slug>>/<Id>.png`.
**Target: about 30 minutes of work.** Quality bar: three blind raters, median >= 8.5 for the model and for the animation.
FILES ONLY: no upload, no Roblox Studio, no git, no edits outside `work/assets/animals/<Id>/`. Write scratch files in your
scratchpad and copy finished files into the animal folder in one step (a file that appears and vanishes there can
crash a running `rojo serve`). <<0-4>> other builders work on other animals at the same time.

## Start (in this order)
1. `python3 tools/review/timing.py start "work/assets/animals/<Id>"`
2. Read `tools/voxel/ARCHETYPES.md` (which archetype to copy, voxlib in brief, known mistakes). Read the voxlib or
   clipcheck sources only when ARCHETYPES.md does not answer your question.
3. Copy the archetype of your row: `mkdir -p "work/assets/animals/<Id>" && cp -R examples/archetypes/<Archetype>/. "work/assets/animals/<Id>/"`
   (0.1.0 ships no quadruped example yet: start from the quadruped row of `tools/voxel/ARCHETYPES.md`). In `spec_gen.py` set `"id"`, the `"sheet"` path and
   the rules of "spec.json" below, then replace the body-part builders.
4. Sheet: `work/assets/sheets/<<slug>>/<Id>.png`, prompt `work/assets/sheets/<<slug>>/prompts/<NN>_<Id>.md` (PALETTE = palette,
   PARTS = bones, BONE TREE = parents, POSES = clip ideas). Data: `work/biomes/<<Biome>>/animals.json` (exact bone names,
   size, neon, glass, fx with the bone each effect sits on). Character: `20 Animals/<<biome name>>/<Name>.md`.
5. After the first build (`rig.json` exists) copy your clip template: `tools/anim/templates/<template>.py` ->
   `work/assets/animals/<Id>/anims.py`, set `ID`, `SIZE` (your row) and `FX`.

## Look and tone
- <<the biome's tone in one line, e.g. "misty dawn marsh: cosy, curious, a little mysterious; the Legendary gently majestic">>.
- Common .. Epic: chibi voxel faces (face >= 8 cells wide, eyes with a 1-cell white highlight top-left seen from the
  front). Legendary: a kind, noble face with highlighted eyes.
- Game-ready terms: <<KEYWORDS>>
- Colours straight from the sheet's hex codes, 3 tones per main colour; keep the face bright (a face shaded dark under
  a hat or mane loses points).
- The signature detail reads in the front and 3/4 view from 30-80 studs away. Do not model particles: the installer
  adds the effects from animals.json.

## Conventions (the kit and the installer depend on them)
- Faces -Z, +Y up, origin = bottom centre (lowest voxel on y = 0). L parts at -X (the animal's own left).
- Largest rest dimension 5-8 studs with `"grid": 0.1`; the installer scales to the size in animals.json.
- Bones = EXACTLY the names in animals.json `bones` with the parents of your row. Limbs overlap the body by 1-2 cells,
  pivots inside the overlap. Neon bones contain ONLY glowing voxels. Glass bones contain only the see-through voxels
  (the installer makes them 35 % transparent).

## spec.json (spec_gen.py)
Required: `"id"`, `"grid": 0.1`, `"pixelsPerCell": 12`, `"maxAtlas": 1024`, `"padding": 2`, `"palette"`,
`"mutationKeep"` (eyes, mouth inside, glowing accents), `"limits"` (Common / Uncommon `{"tris": 4000}`, Rare
`{"tris": 5000}`, Epic `{"tris": 6500}`, Legendary `{"tris": 6500, "parts": 16}`),
`"sheet": "../../sheets/<<slug>>/<Id>.png"`, `"parts"`. At most 3 atlas pages. No `"fossilSkin"`.

## Clips (anims.py from the template; all six are KeyframeSequences)
- Keep the template's structure, timing (`smooth.TIMING` / `FLY_TIMING` for your size) and key density. Tune the
  `# TUNE` numbers and write the signature poses of your row into Idle / Eat / Celebrate / Spawn.
- Calm and smooth: no snaps, no fast twitching, holds >= 0.5 s; tails / antennae / manes follow with `smooth.chain`
  (0.12-0.15 cycle per link). Walk and Run read differently (Run: more bob, more pitch, longer stride); landings get a
  squash (Body down 2-3 % of the height, then up). Slower = a longer cycle, never stretched key times.
- Effects fire from markers: one-shots take `("Fx", "<FxName>")` in the markers of the beat where the effect fires,
  loops take `(time, "Fx", "<FxName>")` in `smooth.loop(..., markers=[...])`. Lights with `pulse` and emitters with
  `motion` need no marker.
- `clipcheck.json` next to spec.json: `static`, `ground`, `chains`, `emerge` (your row). Use the template's `EMERGE` (quadruped and bird templates; a flyer needs none)
  for the Spawn when it differs from your row.
- The quadruped template keeps the stance paws under the hips (`gait.lateral()`) and lets the legs ride with the body
  under the ground or in the air (`pose_at(..., plant=None)`): keep both when you edit.

## What blind raters reward
- They judge mostly from `anims/preview/*_big.png`. Make 2-3 clearly different held poses in Idle (eased in >= 1.2 s,
  held >= 1.2 s), Walk stride 0.65-0.75 x hip height where the gait allows, body bob 1.5-2 % of the height twice per
  cycle, head nod +-4-6 deg against the bob; Run = a bound with a flight phase, pitch +-8-10 deg, bob 4-6 %.
- Before every one-shot action an opposite anticipation pose held 0.2-0.3 s; after it an overshoot and a settle.
- Model: 2-tone edge bevels on big flat areas, side and back faces in the same light colour family, 2-3 main colour
  families plus accents.

## Gate (run at the end; fix and re-run until FINISH OK)
1. `python3 tools/anim/finish.py "work/assets/animals/<Id>" --fast` while tuning; motioncheck must say CLEAN for all six.
2. `python3 tools/anim/finish.py "work/assets/animals/<Id>"` once (adds icons, preview strips, big sheets).
3. Look at `review_vs_sheet.png`, `icon*.png` and `anims/preview/*_big.png` yourself. Fix what clearly does not match
   the sheet (silhouette, colours, signature detail) before reporting.
4. `python3 tools/review/make_review_pack.py "work/assets/animals/<Id>" --round 1 --tone "<<the biome's tone>>"`
5. `python3 tools/review/timing.py stop "work/assets/animals/<Id>"`
A fix round later: `timing.py start`, fix, full `finish.py`, `make_review_pack.py --round <N>`, `timing.py stop`.

## Report back (short, plain text)
Minutes (`timing.py report`), tris, parts, atlas pages, NOMINAL Walk / Run, clip lengths and markers, the last line of
every finish.py step, how it matches the sheet, known deviations. Nothing else.

## Your animal (table row)
| Id (archetype, template, size) | Bones (parent) | In the model | In the clips | Markers | clipcheck.json |
|---|---|---|---|---|---|
| <<Id>> (<<Archetype>>, <<template>>, <<size>>) | <<Body (Root), Head (Body), …>> | <<shapes, colours, the signature detail, neon / glass parts>> | <<Idle 8 s: …; Walk …; Run …; Eat …; Celebrate …; Spawn …>> | <<Celebrate at …: ("Fx","FxName"); landing ("Land","")>> | <<static [...], ground [...], chains [...], emerge {"Spawn": …}>> |
