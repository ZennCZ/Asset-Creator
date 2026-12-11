---
tags: [hub, vfx, effects, particles]
stage: 06 VFX
summary: Give the animal its signature effect as data in animals.json, within the three-tone, burst-based phone budget.
updated: 2026-12-01
---
# Start – VFX

> [!tldr]
> Effects are data, not models: each entry in `animals.json` `fx` names a kind, a host bone, a colour and a burst size, and the installer builds the ParticleEmitter or Light from it. Clips fire them with `Fx` markers. Follow the house rules: three tones, bursts through `:Emit`, at most one light per effect, the character stays clean, and the whole thing fits a phone. Grading effects is still [Unverified]: use the three-snapshot method in [[VFX grading]].

## Inputs → Outputs
| In | Out |
|---|---|
| The signature detail from [[Start – Character and Story]] | `fx` entries in `work/biomes/<Biome>/animals.json` ([[Effect kinds]]) |
| `Fx` markers in `anims.py` ([[Clip templates and bones]]) | effects on the model, built by `tools/roblox/InstallBiomeAnimals.luau` |
| `tools/fx/make_fx_textures.py` | greyscale particle textures in `work/assets/fx/<slug>/` (uploaded with `biome_upload.py --fx <Biome>`) |

**House rules** (our own summary of the method of the `fwjelaa-vfx` skill by fwjelaa, which is not shipped; see `CREDITS.md`)
- **Three tones:** a white-hot start, the body colour, then a deeper, more saturated tint of it. Never fade to grey. The installer builds this ramp from the one `color`.
- **Bursts, not streams:** effects fire with `:Emit(Burst)` on a clip marker. Continuous emitters only while a motion runs (`"motion": "run"`).
- **At most one light per effect**, no shadows; a pulsing light (`pulse`) or a short flash (`flash`).
- **The character stays clean:** nothing covers the face or the silhouette; particles start at the host bone and leave it.
- **Phone budget** [Rule of thumb]: bursts of 6–24 particles (one big Legendary moment up to ~40), rates under ~16 per second, lifetimes under ~2 s.
- **Textures stay greyscale** (white / grey on transparent); `color` tints them.

## Commands
```bash
python3 tools/fx/make_fx_textures.py "work/assets/fx/<slug>"     # petal.png, flower.png (128 px, no AI)
python3 -m json.tool "work/biomes/<Biome>/animals.json" > /dev/null && echo "fx data OK"
```
The effects appear only in Roblox Studio after the install ([[Start – Roblox]]); grade them there ([[VFX grading]]).

## Example images
![[fx-textures.png]]
The two particle textures `make_fx_textures.py` draws, shown on a dark background. White and grey only: the effect's colour tints them.

## Common mistakes
- **Modelling particles into the mesh.** Sparkles, drops and petals are effects; the model only carries the host bone.
- **A marker name that is not in `fx`.** `Fx` markers must match an `fx` `name` exactly, or nothing fires.
- **Too many lights.** Each light costs on phones; one per effect, most effects need none.
- **Grading effects from one still frame.** One frame shows either nothing or a blob [Measured: scores of 5.7–6.9]. Use three snapshots per effect.

## Checklist
- [ ] Every effect has a kind from [[Effect kinds]], a host bone from `bones`, a colour and a burst or rate
- [ ] Marker names in `anims.py` = `fx` names
- [ ] Three tones, bursts, ≤ 1 light per effect, the face stays clear
- [ ] Textures (if any) in `work/assets/fx/<slug>/`, greyscale
- [ ] Graded with the three-snapshot method, the result written down honestly
