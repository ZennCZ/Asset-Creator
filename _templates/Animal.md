---
tags: [animal]
stage: 20 Animals
summary:
updated: {{date}}
id:
rarity:
size:
rig:
---
# {{title}}

> [!tldr]
> Name, nature and the one thing that makes this animal special.

## Character
- **Nature:** 1–2 words.
- **Story:** 2–3 sentences: where it lives, what it does, what makes it special.
- **Signature detail:** visible on the model or in an animation (an accessory, a gesture, a VFX).
- **Tone:** cute, funny, majestic, sleepy, naughty, wise… Scary only where the biome really wants it.

## Sheet
- Prompt: `work/assets/sheets/<biome>/prompts/<Id>.md`
- Sheet: `work/assets/sheets/<biome>/<Id>.png`, approved by the user on YYYY-MM-DD at N studs.

## Build
| Step | Review median | Rounds | Time |
|---|---|---|---|
| Model | | | |
| Animation | | | |
| VFX | | | |

## Roblox
Asset ids live in `work/assets/ledger.json` under `animals/<Id>/…`.

## Checklist
- [ ] Sheet and size approved by the user
- [ ] `tools/anim/finish.py` prints `FINISH OK`
- [ ] Median ≥ 8.5 for model and animation
- [ ] Exports verified
- [ ] Installed and walking in Studio
