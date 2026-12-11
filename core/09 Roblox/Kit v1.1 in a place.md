---
tags: [roblox, kit, voxelanimalkit, runtime, place]
stage: 09 Roblox
summary: Put the installed models and VoxelAnimalKit v1.1 into a place so the animals animate, change mutation and fire their effects.
updated: 2026-12-01
---
# Kit v1.1 in a place

> [!tldr]
> VoxelAnimalKit v1.1 (`tools/roblox/kit/VoxelAnimalKit`, MIT) animates every model tagged `VoxelBiomeAnimal` on each client: it plays `Clips.Idle / Walk / Run` as the motion, fires effects from `Fx` markers and switches mutations. Put the kit and an `Animals` folder side by side in one pack folder, start the animator once on the client and spawn animals by id. The steps below are [Unverified] in an empty place until the example animal has been tested there.

## Layout
```text
ReplicatedStorage
└─ MyPack
   ├─ Kit
   │  └─ VoxelAnimalKit      (copy of ReplicatedStorage.VoxelAnimalPipeline.BiomeKit.VoxelAnimalKit)
   └─ Animals
      └─ <Id>                (copy of ServerStorage.BiomePackSource.<Biome>.<Id>)
```
`Kit.find`, `Kit.list` and `Kit.spawn` search the `Animals` folder next to the kit's folder; `Kit.Settings.Library` points them elsewhere.

## Start and spawn
LocalScript in `StarterPlayerScripts`:
```lua
require(game.ReplicatedStorage.MyPack.Kit.VoxelAnimalKit).startAnimating()
```
Script in `ServerScriptService`:
```lua
local Kit = require(game.ReplicatedStorage.MyPack.Kit.VoxelAnimalKit)
local animal = Kit.spawn("<Id>", CFrame.new(0, 0, -20))   -- default size, Idle starts by itself
Kit.setMutation(animal, "Golden")                         -- Normal / Golden / Crystal / Rainbow / Spectral
Kit.play(animal, "Celebrate")                             -- Eat / Celebrate / Spawn
Kit.setMotion(animal, "walk", 8)                          -- idle / walk / run + real ground speed (studs/s)
```

## Good to know
- **Clip speed:** Walk / Run play at the ground speed ÷ (`WalkClipSpeed` / `RunClipSpeed` × model scale): give `setMotion` the speed the animal really moves, see [[Paw slip]].
- **Free-pack compatibility:** kit v1.1 keeps the API of kit v1.0, which ships with an earlier free voxel animal pack whose models carry the tag `VoxelAnimal` and live in a `CatchingAnimalsPack` folder. That folder name stays in the code on purpose, so v1.1 can share a place with v1.0 models: it animates them only while the v1.0 kit does not.
- **One animator per client:** every pack may ship its own kit copy; the newest version animates for all of them.
- **Markers other than `Fx`** (e.g. `Land`) are data for your code: `Kit.ClipPlayer.parse(<KeyframeSequence>).markers`.
- The kit test `tools/roblox/tests/BiomeKit.test.luau` builds its rigs on unparented instances: it changes nothing in the place.

Back to [[Start – Roblox]].
