---
tags: [symptoms, debugging, errors, fixes]
stage: root
summary: Error or odd result, its cause and the fix that worked, one heading per symptom.
updated: 2026-12-01
---
# Symptoms

> [!tldr]
> Look here first when something breaks. One `###` heading per symptom, written in the words you would search for, then its cause and the fix that worked; grouped by stage. `_tools/find.py` searches the headings, so a new symptom needs a heading, not a table row.

## 02 Sheets and Codex
### Codex says "the built-in image generator is unavailable" or generate_sheets.py prints "FAILED (no image in own run)"
- Cause: [Measured 2026-12-01] Codex 0.153.4 ran twice without a working image tool, so no image came out of the run.
- Fix: use the manual path: make the sheet in ChatGPT with the template image and the prompt, see [[Start – References and Sheets]]. Codex stays optional.

### Codex hangs on "Reading additional input from stdin"
- Cause: Codex reads stdin until end of file; a run started from a script never gets it.
- Fix: close stdin (`< /dev/null`, or `stdin=DEVNULL` in Python), as `tools/sheets/codex_image.py` does. See [[Codex CLI]].

### Codex stops with "No prompt provided via stdin"
- Cause: `-i` takes several values and swallowed the prompt as one more image path.
- Fix: the prompt before `-i`, or `--` before the prompt.

### A sheet shows another animal
- Cause: parallel Codex runs share one images folder, and "the newest image" belonged to another run.
- Fix: `tools/sheets/codex_image.py` copies the image from the run's own session folder (the session id is in its log).

### The BACK view shows the asymmetric detail on the wrong side
- Cause: image models mirror asymmetric details badly.
- Fix: name the side as the viewer sees it in FRONT and in BACK in the prompt; otherwise flip the BACK cut-out of the sheet.

### The scale figure on the sheet does not match the size
- Cause: image models never keep the ratio to the 5-stud figure.
- Fix: the size comes from `animals.json`, never from the drawing.

## 03 Voxel model
### Atlas has 4 pages and the build step fails
- Cause: one bulky part (many ellipsoid steps, fur locks) or a part at a low `pixelsPerCell` next to parts at 12.
- Fix: [[Atlas pages]]: estimate the pages in `spec_gen.py`, rebuild the bulky part from boxes or move detail into its own bone.

### The model stands turned by 180° in Studio
- Cause: Roblox ignores the axis metadata of an FBX.
- Fix: keep the builder's mapping Roblox (x, y, z) → Blender (-x, z, y); never change the export axes.

### Gaps open in a joint when the limb turns
- Cause: the limb does not overlap its parent, or its pivot sits outside the overlap.
- Fix: overlap 1–2 cells, pivot inside the overlap; check `renders/stress*.png`.

### A whole part glows, or a glass part looks muddy
- Cause: Neon and glass apply to the whole MeshPart.
- Fix: a Neon bone holds only glowing voxels, a glass bone only pale see-through voxels ([[Model conventions]]).

### timing.py start crashes with FileNotFoundError for timing.jsonl on a new animal
- Cause: [Measured 2026-12-01, GrandfinHaven] the Builder brief runs `timing.py start` (step 1) before `mkdir -p` (step 3), and `timing.py` does not create the animal folder.
- Fix: `mkdir -p "work/assets/animals/<Id>"` first, then `python3 tools/review/timing.py start "work/assets/animals/<Id>"`.

### A spec_gen.py change seems to do nothing in finish.py
- Cause: [Measured 2026-12-01, GrandfinHaven] the build step of `finish.py` builds from the existing `spec.json`; it does not run `spec_gen.py`.
- Fix: run `python3 "work/assets/animals/<Id>/spec_gen.py"` before every `finish.py` run that should pick up model changes.

## 04 Mutations
### Eyes turn gold in the Golden mutation
- Cause: the eye colours are missing from `mutationKeep`.
- Fix: add them (and glowing accents) to `mutationKeep`, run `mutations.py` again.

### A mutation looks much brighter in the game than on its icon
- Cause: daylight in Roblox shows textures about 1.5 × brighter than a Blender render.
- Fix: make the dark part of that look darker and check it in Studio, not only on the icon.

## 05 Animation
### Paws sliding in Walk or Run
- Cause: a stance paw moves at another speed than `NOMINAL`: a Body roll or yaw, a sole taken from a wide leg box, a stretched clip, or a clip played faster than 1×.
- Fix: [[Paw slip]].

### motioncheck reports too much jerk in Idle
- Cause: a quick head look (22°) on dense linear keys.
- Fix: a smaller angle (13°) or the same angle with ramps of 1.2 s or more ([[Motion limits and Deep Blue]]).

### clipcheck reports paws under the ground in Spawn
- Cause: the Spawn starts under the ground on purpose.
- Fix: `"emerge": {"Spawn": <the template's EMERGE>}` (quadruped and bird templates; a flyer needs none) in `clipcheck.json`.

### make_review_pack refuses the review pack
- Cause: `finish.json` is older than the newest clip or atlas, or came from a `--fast` run.
- Fix: run the full `tools/anim/finish.py`, then the pack.

### Flat flyer fin cuts into the Head while beating (clipcheck Head/WingL INTERSECT)
- Cause: [Measured 2026-12-01, GrandfinHaven, a manta with flat fins] the fin-root cells beside the Head swing inward when the tips lift; Head and Wing are not parent and child, so any touch counts.
- Fix: give the fin-root cells beside the Head (next to the Head's overlap region) to the rigid Body and keep the wing pivot at the bottom of the plate root; clipcheck then printed CLEAN.

## 06 VFX and 07 Grading
### VFX score low from one snapshot
- Cause: one frame shows either nothing or one blob, so raters cannot judge tones, motion or fade.
- Fix: three snapshots per effect at 0.1, 0.4 and 0.9 s ([[VFX grading]]).

### Smooth, calm clips score low on the animation rubric
- Cause: the rubric was written for punchy character clips.
- Fix: the creature addendum is in every animation pack; make the key poses clearly different and hold them ([[Clip review lessons]]).

### The builder scores itself 9, the blind raters give 5–7
- Cause: a builder grades what it meant, raters grade what they see.
- Fix: always grade blind with three raters and the median.

### Effects are invisible on a big animal in Studio (no particles at play distance)
- Cause: [Measured 2026-12-01, GrandfinHaven, 36 studs, height 15] the installer's unit `u = 0.06 × height` gives particles of 0.3–1.3 studs, and the emitters use ShapeStyle Volume, so on a big Body box most particles are born inside the opaque mesh.
- Fix: in `animals.json` add `"scale"` (2.5–4 worked) and `"surface": true` to the fx entry, bundle, install. The blind VFX median was still 5.7: visible but small and pale.

### Kit test reports "FAIL found a Free pack model"
- Cause: [Measured 2026-12-01] `BiomeKit.test.luau` part 7 checks kit v1.0 compatibility and needs a model of the earlier free pack in `ReplicatedStorage.CatchingAnimalsPack`; a fresh place has none.
- Fix: none needed for a place without the free pack: 132 passed, this 1 check fails by design of the environment.

### Effects need a moment frozen for a Studio snapshot
- Cause: separate tool calls for Emit and screen capture cannot hit 0.1 / 0.4 / 0.9 s.
- Fix: in one execute_luau: `e:Clear(); e.TimeScale = 1; e:Emit(burst); task.wait(t); e.TimeScale = 0`, then capture; reset TimeScale to 1 afterwards. Particles simulate in Edit mode.

## 09 Roblox
### Restricted upload refused: no confirmation
- Cause: `biome_upload.py` uploads only with `--restricted-confirmed`.
- Fix: the user turns on "Restricted by default" for new assets and confirms in chat; run `--dry-run` first ([[Start – Roblox]]).

### The uploaded texture shows nothing in Studio
- Cause: the upload returned a decal id, not an image id.
- Fix: the installer's `images` call reads the image ids; store them with `biome_bundle.py --images`.

### A new image does not load ("being generated")
- Cause: Roblox is still processing the asset.
- Fix: wait (minutes); change nothing.

### An asset name became "####"
- Cause: Roblox's text filter.
- Fix: neutral English names without numbers.

### rojo serve crashed while a builder was working
- Cause: a file appeared and vanished at once inside a folder Rojo watches.
- Fix: builders write scratch files outside the vault and copy finished files in one step; restart `rojo serve` and connect the plugin again.

### execute_luau runs an old version of a module
- Cause: Studio caches `require` for the whole Edit session.
- Fix: `require(module:Clone())`; the snippets of `biome_snippet.py` do it.

### execute_luau refuses HTTP to localhost
- Cause: the Studio MCP does not allow it.
- Fix: tools reach Studio as Rojo ModuleScripts, results come back as the call's return value.

### A change does not show in Play
- Cause: Rojo syncs into Edit; Play runs a copy made at its start.
- Fix: Stop, then Play again.

### A Luau test of Transparency 0.45 fails
- Cause: Roblox stores it as float32 (0.4499999881).
- Fix: compare with a tolerance.

## 10 Setup
### Rojo is missing from the Plugins tab
- Cause: the plugin was installed while Studio was running.
- Fix: restart Studio, then Plugins → Rojo → Connect.

### pip refuses to install Pillow ("externally managed")
- Cause: a Homebrew or system Python protects itself (PEP 668).
- Fix: run the exact command `_tools/setup.py` prints.

### graphify reports syntax errors in Luau files that run fine
- Cause: graphify's tree-sitter Luau grammar does not know every Luau feature (type annotations, generics), so its symbols for those files are incomplete. The code itself is fine: all 5 `.luau` files parse with stylua [Measured 2026-12-11].
- Fix: check with `stylua --syntax luau --check <file>`; trust stylua, not the code map, for Luau files.
