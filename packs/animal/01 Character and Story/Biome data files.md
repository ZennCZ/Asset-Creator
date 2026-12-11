---
tags: [character, data, animals-json, pack-json]
stage: 01 Character and Story
summary: The fields of work/biomes/<Biome>/animals.json and pack.json that the tools read, with a small example.
updated: 2026-12-01
---
# Biome data files

> [!tldr]
> `work/biomes/<Biome>/animals.json` is the single source for every animal's character, rig, bones, size and effects; the clip gate, the exporter, the uploader, the installer and the vault notes all read it. `work/biomes/<Biome>/pack.json` gives the biome's slug (folder names in `work/assets/sheets/` and `work/assets/fx/`). Edit these files, never the data copies the tools write.

## animals.json
| Field | Meaning | Read by |
|---|---|---|
| `biome` | biome id: letters and digits, starts with a letter (`MistyMarsh`); also the folder name | all tools |
| `biomeName`, `world`, `worldId` | display names | installer, notes |
| `biomeIndex`, `worldIndex` | numbers that sort the animals (`PackNumber` = biomeIndex × 100 + rarityIndex) | installer |
| `animals[].id` | animal id, same rule as `biome`; the folder `work/assets/animals/<Id>/` | all tools |
| `animals[].name` | display name ("My Animal") | installer, notes |
| `rarity`, `rarityIndex` | Common 1, Uncommon 2, Rare 3, Epic 4, Legendary 5 | installer |
| `sheet` | sheet number `<NN>` of `prompts/<NN>_<Id>.md` | notes |
| `rig` | `quadruped` or `flyer` (birds too); picks the motion limits | motioncheck, clipcheck, exporter |
| `size` | largest dimension in studs at default scale; picks the size class S ≤ 22 < M ≤ 40 < L | motioncheck, installer |
| `trait`, `story`, `signature` | nature, story, signature detail (English) | installer (`trait`, `story`), notes |
| `bones` | exact part names of the rig, as in `spec.json` | notes, builder brief |
| `neon` | parts made only of glowing voxels (the whole MeshPart turns Neon) | installer, exporter |
| `glass` | see-through parts (35 % transparent) | installer |
| `fx` | effects, see [[Effect kinds]] | installer, uploader |

All keys are required except `glass` (defaults to none); the bundler reads `biomeName`, `world`, `worldId`, `biomeIndex`, `worldIndex` and each animal's `neon` unconditionally.

```json
{
  "biome": "MistyMarsh", "biomeName": "Misty Marsh", "biomeIndex": 1,
  "world": "My World", "worldId": "MyWorld", "worldIndex": 1,
  "animals": [
    {
      "id": "MyAnimal", "name": "My Animal", "rarity": "Common", "rarityIndex": 1, "sheet": 1,
      "rig": "quadruped", "size": 16, "trait": "shy",
      "story": "Two or three friendly sentences.", "signature": "A leaf it carries on its head.",
      "bones": ["Body", "Head", "EarL", "EarR", "LegFL", "LegFR", "LegBL", "LegBR", "Tail1"],
      "neon": [], "glass": [],
      "fx": [{"name": "FxLeafPop", "part": "Head", "kind": "sparkle", "color": "#9BE07A", "burst": 12}]
    }
  ]
}
```

## pack.json
```json
{"id": "MistyMarsh", "slug": "misty_marsh", "name": "Misty Marsh"}
```
- `slug`: lower case, digits and underscores. Sheets live in `work/assets/sheets/<slug>/`, effect textures in `work/assets/fx/<slug>/` (`tools/upload/biome_upload.py --fx <Biome>` uploads every PNG there).

## Common mistakes
- **Bone names that differ from `spec.json`.** The gate and the installer match by exact name: `LegFL`, not `Leg_FL`.
- **A Neon bone with ordinary voxels in it.** Roblox makes the whole MeshPart glow: move the plain voxels to another bone.
- **Editing `work/biomes/<Biome>/<Id>.json`.** That is a bundle written by `tools/roblox/biome_bundle.py`; change `animals.json` and run it again.
