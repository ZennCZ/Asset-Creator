<p align="center"><img src="_attachments/logo-banner.png" alt="Asset Creator: idea → voxel asset → Roblox" width="600"></p>

# Asset-Creator

An Obsidian + Python vault that turns an idea into an original game asset with Claude Code. Start with `00 Start/000 Start Here.md`.

## Packs
- **animal**: voxel animals (model, mutations, six clips, effects, grading, exports, Roblox). Shipped.
- **prop**: static props in the voxel style (glass, neon, big props, effects, upload and install into Roblox); low-poly and PBR with an AI 3D tool later. Shipped.
- **vfx, anim, map, bundle, script**: coming later.

## Requirements
- **Claude Code** (the desktop app or the CLI).
- **Python 3** and **uv** (the tests).
- **Blender 5.x** (5.2 LTS recommended): builds, renders and exports.
- **Codex CLI** with a ChatGPT plan, or ChatGPT by hand: the reference sheets.
- **Roblox Studio** with the **Studio MCP**, and **Rojo** 7.x: install into Studio.
- Optional: Obsidian, to read the notes as a vault.

`python3 _tools/setup.py` checks the machine and says what is missing; versions in `core/10 Skills and Tools/Start – Skills and Tools.md`.

## Quick start
1. Clone the repo and open the folder in Claude Code.
2. Build the note index (a fresh copy has no `ROUTER.md`):
   ```bash
   python3 _tools/index.py
   ```
3. Open `00 Start/000 Start Here.md`, then say "Ahoj" (or "Set up this vault") to Claude: with no `work/profile.json` it runs the short interview (`00 Start/Interview.md`), one question at a time.
4. Follow `00 Start/First asset – step by step.md`: the first animal, or the section *First prop*.

Your own work lives in `work/`; vault updates never touch it. Uploads to Roblox always wait for your Restricted confirmation.

Licence: `LICENSE.md` · thanks: `CREDITS.md` · versions: `CHANGELOG.md`
