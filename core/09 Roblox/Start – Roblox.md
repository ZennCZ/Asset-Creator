---
tags: [hub, roblox, upload, restricted, studio, rojo, install, open-cloud]
stage: 09 Roblox
summary: Upload as Restricted assets after the user's confirmation, then install the animal into Roblox Studio with Rojo and the Studio MCP.
updated: 2026-12-01
---
# Start – Roblox

> [!tldr]
> Two halves. **Upload:** only after the user confirms that new assets are created as Restricted, `tools/upload/biome_upload.py` sends the mesh, every atlas page per mutation and the icon through the Open Cloud Assets API and records each id in `work/assets/ledger.json`. **Install:** `biome_bundle.py` writes one JSON per animal, Rojo syncs it into Studio, and three short Luau calls through the Studio MCP (`check`, `images`, `install`) build a kit-ready model in `ServerStorage.BiomePackSource.<Biome>.<Id>`.

## Inputs → Outputs
| In | Out |
|---|---|
| Finished animal files in `work/assets/animals/<Id>/` | Restricted assets on the user's account; ids in `work/assets/ledger.json` (`animals/<Id>/model`, `animals/<Id>/atlas_<Variant>[_p<k>]`, `animals/<Id>/icon`) |
| Open Cloud key (Assets read + write) in the key file from `pipeline.config.json`, `"robloxCreator"` set (`python3 _tools/setup.py --creator userId=<number>`) | `work/biomes/<Biome>/<Id>.json` (the install bundle, with a `stamp`) |
| `default.project.json` served by `rojo serve` (port 34872) | `ServerStorage.BiomePackTools` in Studio (installer, bundles, kit test) |
| Studio with the Studio MCP connected | `ServerStorage.BiomePackSource.<Biome>.<Id>`: Root, MeshParts, Motor6Ds, `Clips` (six KeyframeSequences), `Variants`, effects, attributes, tag `VoxelBiomeAnimal` |

- **The Restricted gate:** Creator Dashboard → Settings → Advanced → asset privacy: "Set newly created Images, Decals, and Meshes to Restricted by default" must be ON [Measured: the wording in late 2026; older docs call it "Restrict assets on creation"]. Open Use cannot be undone. The user turns it on and confirms in chat; only then pass `--restricted-confirmed`.
- **The key is never printed, logged or committed.** The uploader reads it from `$ROBLOX_API_KEY` or the key file.
- **Studio MCP:** one writer at a time, short calls (split long work, `task.wait()`), no HTTP to localhost (so the tools reach Studio as Rojo ModuleScripts, and `require(x:Clone())` always runs the freshly synced source). Nothing is deleted or published without the user's OK.
- **`BiomePackSource` is created by the installer** (and the `<Biome>` folder in it). An install replaces only that one model; the previous one moves to `BiomePackSource._Previous`, and one Ctrl+Z undoes the whole install.
- Using the models in a game: [[Kit v1.1 in a place]].

## Commands
```bash
python3 -I tools/upload/biome_upload.py <Id> --dry-run                 # checks every file, uploads nothing
python3 -I tools/upload/biome_upload.py <Id> --restricted-confirmed    # only after the user's confirmation
python3 tools/roblox/biome_bundle.py <Biome> --only <Id>                # bundle; prints its stamp
rojo serve default.project.json                                        # then Studio: Plugins → Rojo → Connect
python3 tools/roblox/biome_snippet.py check <Biome> <Id>                # -> execute_luau (Edit): same stamp?
python3 tools/roblox/biome_snippet.py images <Biome> <Id>               # -> execute_luau: {ledgerKey: imageId}
python3 tools/roblox/biome_bundle.py <Biome> --only <Id> --images '<that JSON>'   # until "texturesMissing": 0
python3 tools/roblox/biome_snippet.py install <Biome> <Id>              # -> execute_luau: JSON report
```
Each `biome_snippet.py` line prints one Luau call; pass it as `code` to the Studio MCP `execute_luau` with datamodel `Edit`. Then run the kit test: the contents of `tools/roblox/tests/BiomeKit.test.luau` as `code` → `N passed, 0 failed`.

## Example images
Keep each animal's install report and a Studio snapshot in its note in [[Start – Animals]].

## Common mistakes
- **Uploading before the gate.** Without `--restricted-confirmed` nothing is uploaded; never add the flag on your own.
- **A Decal id is not an image id.** An upload returns the decal; the `images` call reads the real image ids in Studio and `--images` stores them. Fresh images can take minutes to show ("being generated") [Measured]: wait, change nothing.
- **Names shown as `####`.** Roblox's text filter ate the asset name; keep names neutral English.
- **A stale sync.** The `check` stamp differs from the one `biome_bundle.py` printed: reconnect Rojo and check again. After a crash of `rojo serve` the plugin must be connected again.
- **Files that appear and vanish in a watched folder** crash `rojo serve`: builders write scratch files outside `assets/` and copy finished files in one step.
- **Long calls.** One `execute_luau` that runs over ~50 s times out; split it (`images` takes an optional `{ limit = 4, offset = 0 }` as its 4th argument: add it by hand to the line `biome_snippet.py images …` prints).
- **Testing in Play.** Rojo syncs into Edit; Play runs a copy from its start. Stop and Play again after every change.

## Checklist
- [ ] The user confirmed the Restricted setting in chat; `--dry-run` clean
- [ ] Uploads done, ids in `work/assets/ledger.json`
- [ ] `check` stamp = bundle stamp, `images` stored, `install` report without problems
- [ ] Model in `ServerStorage.BiomePackSource.<Biome>.<Id>`; kit test `0 failed`
- [ ] The animal walks and plays its clips in Studio ([[Kit v1.1 in a place]])
