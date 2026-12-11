---
tags: [hub, character, story, brainstorming]
stage: 01 Character and Story
summary: Give each animal a name, a nature, a short story and one signature detail, and write them into the biome data.
updated: 2026-12-01
---
# Start – Character and Story

> [!tldr]
> Every animal starts as a character: a name, a nature in 1–2 words, a story of 2–3 sentences and one signature detail that shows on the model or in a clip. Decide them with the user one question at a time, then write them into `work/biomes/<Biome>/animals.json`. Mix the tone: cute, funny, majestic, sleepy… not everything scary.

## Inputs → Outputs
| In | Out |
|---|---|
| The user's idea: a place, a mood, five animals | `work/biomes/<Biome>/animals.json` and `work/biomes/<Biome>/pack.json`, see [[Biome data files]] |
| `_templates/Animal.md` | one note per animal in `20 Animals/<Biome name>/` (made by `tools/vault/biome_notes.py` once the sheets exist, see [[Start – Animals]]) |

**Character rules**
- **Name:** your own. Never a famous character's or another game's name. Two words read well.
- **Nature:** 1–2 words: shy, sleepy, cheeky, proud, wise… The animals of one biome have different natures.
- **Story:** 2–3 sentences: where it lives, what it does, what makes it special. It ships as the model's `Story` attribute, so keep it friendly and short.
- **Signature detail:** one thing you see on the model or in a clip: an accessory, a gesture, an effect. It must read from the front and the 3/4 view at 30–80 studs.
- **Tone:** mix it per biome and per animal. Spooky or monstrous only where the biome really asks for it, and then with a personality, not as a generic monster.
- **Rarity:** five animals per biome, Common → Uncommon → Rare → Epic → Legendary. The further the biome, the bigger and showier the animals. The Legendary is the star with the strongest story.
- **Size:** the largest dimension in studs at default scale, growing with rarity (e.g. 16 / 20 / 26 / 36 / 56). The user approves it together with the sheet.
- **Rig:** `quadruped` (four legs) or `flyer` (insects and birds). It picks the clip template in [[Start – Animation]]. Other body plans need your own template [Unverified].

## Commands
Ask Claude in the vault:
```text
Use the superpowers:brainstorming skill. New biome: <one line about the place and its mood>.
Ask me one question at a time, then propose five animals with name, nature, story, signature detail, rarity and size.
```
After the user agrees, write the data and check that it parses:
```bash
python3 -m json.tool "work/biomes/<Biome>/animals.json" > /dev/null && echo "animals.json OK"
python3 -m json.tool "work/biomes/<Biome>/pack.json" > /dev/null && echo "pack.json OK"
```
Write the decision (biome, five animals, sizes) into [[Decisions]] with the user's words.

Terms used across the pack (model, animation, effects): [[Glossary – Animals]].

## Example images
![[style-lineup-free-animals.png]]
Ten free animals of two biomes side by side: cute, funny and majestic in one row, and each has one detail you remember (a scarf, an eggshell hat, glowing tusk runes).

## Common mistakes
- **"Colour + one iconic sign"** (yellow + lightning bolt, a flame on the tail) drifts towards famous characters. Check every design for originality before the user sees a sheet [Measured: three designs had to be redrawn].
- **One mood for the whole biome.** Five sleepy animals are boring: give each a different nature.
- **A signature detail too small to read** in the game. Make it big, bright or animated.
- **The story lives only in the note.** It must be in `animals.json` `story`: the installer puts it on the model.
- **Deciding for the user.** Characters, sizes and the biome's tone are the user's call: ask, then write it to [[Decisions]].

## Checklist
- [ ] Five animals with name, nature, story, signature detail, rarity, size and rig
- [ ] Natures differ inside the biome, the Legendary is the star
- [ ] `animals.json` and `pack.json` parse and follow [[Biome data files]]
- [ ] The user agreed; the decision is in [[Decisions]]
