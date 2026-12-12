---
tags: [vfx, effects, fx, kinds, particles, lights]
stage: 06 VFX
summary: The fx fields of animals.json and the eleven effect kinds the installer can build.
updated: 2026-12-12
---
# Effect kinds

> [!tldr]
> An `fx` entry is `{"name", "part", "kind", "color"}` plus `burst` (particles per marker), `rate` with `motion` (runs while walking or running), or the light fields `range`, `brightness`, `pulse` / `flash`. The installer knows eleven kinds; a new kind means a new branch in `tools/roblox/InstallBiomeAnimals.luau`. Sizes and speeds scale with the animal's height.

## Fields
| Field | Meaning |
|---|---|
| `name` | `Fx…`; the clip marker value that fires it, and the instance name on the model |
| `part` | host bone (from `bones`) |
| `kind` | one of the kinds below |
| `color` | `#RRGGBB` body colour; the installer adds the white-hot start and the deep end |
| `burst` | particles per marker (`:Emit`) |
| `rate`, `motion` | particles per second while the animal is in that motion (`"walk"` / `"run"`); no marker needed |
| `dir` | emission direction: `Top`, `Front`, `Back`, `Left`, `Right`, `Bottom` (default `Top`) |
| `texture` | name of a PNG in `work/assets/fx/<slug>/` (ledger key `fx/<Biome>/<name>`), for `petals`, `bloom`, `flowertrail` |
| `range`, `brightness` | light only: range × the animal's height, brightness |
| `pulse` / `flash` | light only: pulsing period in seconds (always on), or seconds a marker flash lasts |

## Kinds
| Kind | Looks like | Typical use |
|---|---|---|
| `light` | a PointLight that pulses or flashes | a glowing horn, a lantern |
| `sparkle` | bright star sparkles in all directions | a magic pop |
| `puff` | a soft smoke puff | a sneeze, a landing |
| `dirt` | a short spray of dust | digging, stomping |
| `glowspores` | slow glowing motes that drift | spores, fireflies |
| `dew` | glinting drops shaken off that fall and fade | wet wings or fur |
| `petals` | petals flung up that tumble down (texture) | a happy jump |
| `bloom` | a quick ring of petals popping open at a tip (texture) | a flower tail |
| `sunburst` | a short golden flash of glints | a Legendary's big moment |
| `glint` | a few warm star glints that pop and shrink | a wink, a sudden idea |
| `flowertrail` | small flowers growing on the ground behind a runner (texture, `motion`) | a magical walker |

Props use the same fields in `asset.json` `fx` with `part` = an object of the prop, `range` in studs, no `motion` and no `flowertrail` (see [[Start – Prop Build]]).

[Measured] ranges used so far: bursts 6–40, rates 6–16, light range 0.6–0.9 × height, brightness 1–2, pulse 2.4–3.6 s.

Back to [[Start – VFX]].
