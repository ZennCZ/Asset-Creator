# Changelog

## 0.2.0 – 2026-12-14 (Asset Creator part A)

### Added
- `work/` holds everything the user makes (config, ledger, assets, biomes, exports, Decisions, journal, notes);
  `_tools/migrate.py` moves an old layout there (dry run first, never deletes).
- `work/profile.json` (`_tools/vault_profile.py`) and the first-run interview (`00 Start/Interview.md`).
- Publishing setup: `00 Start/Publishing setup.md`, `_tools/platforms.json` and `python3 _tools/setup.py --publish`.
- `00 Start/First asset – step by step.md`: what to say, what Claude does, what to check, per step.
- `00 Start/Research loop.md`.
- Packs: notes split into `00 Start/`, `core/` and `packs/animal/` (with `pack.json`); the index and search read only
  the packs enabled in the profile.
- New `CLAUDE.md` and `AGENTS.md` (autonomy levels, session rules).
- Licence: what you make is yours to use and sell, kit runtime code included; the vault itself is free to use and
  share, not to resell or re-upload as a pack (`LICENSE.md`). Replaces MIT / CC BY 4.0 of 0.1.0.
- Luau check hook (after the fwjelaa vault, with the author's permission).
- graphify code map for maintainers (not shipped).
- `tools/anim/showcase.py` (+ `blender_showcase.py`, `tests/test_showcase.py`): a showcase video of one animal
  (clips back to back with crossfades, a 3/4 camera that follows the pose, flat grey background, H.264 under 10 MB
  for Discord).
- Props are voxel (`kind: prop`): glass, neon, PointLight, ≤ 1024 px atlas pages for big props, effects as data
  (`asset.json` `fx`); low-poly / PBR props route to an AI 3D tool (not connected yet). The prop pack is shipped.
- Voxel props end to end: `tools/upload/prop_upload.py` (Open Cloud upload behind the Restricted gate, sha1 skip,
  `--dry-run`), `tools/roblox/prop_bundle.py` + `InstallProp.luau` (Rojo install: upright, front -Z, glass, neon,
  light), effects at runtime (`kit/PropFx.luau`: flicker, embers, `PropFx.burst`), and the docs for a new user
  (`000 Start Here`, `First asset – step by step`, `Start – Prop Check`).

### Fixed
- `_tools/index.py --check` on a fresh copy: links to the `work/` starter notes give one hint
  (`vault_profile.py --init`) instead of a broken-link line each.
- `default.project.json`: the work paths are optional, so `rojo serve` runs on a fresh copy.

## 0.1.0 – 2026-12-01
First public version.

### Added
- Stage hubs 01–10 and 20 with Inputs → Outputs, Commands, Example images, Common mistakes and Checklist, small
  detail notes, and `000 Start Here` with Pro mode for the Claude Pro plan.
- AI orientation: `AGENTS.md`, the generated `ROUTER.md`, `_tools/index.py` (`--check`) and `_tools/find.py`.
- Self-setup: `_tools/setup.py` with `--smoke`.
- Tools (MIT): voxel builder, mutations and icons, clip templates and the `finish.py` gate (clipcheck, motioncheck,
  previews), review pack and blind median, effect textures, exporters, Open Cloud uploader, Roblox installer and
  VoxelAnimalKit v1.1.
- The vault's own blank sheet template (`tools/sheets/make_sheet_template.py`) and sheet prompt skeleton; builder,
  dispatch and rater templates; `tools/vault/biome_notes.py`.
- Archetypes: Meganeura (flying insect) and TerrorBird (bird).
- Concept sheets (stage 02) are made by hand in ChatGPT: Claude writes the prompt and hands it over with the
  vault's blank template (`_templates/Sheet handoff.md`); Codex CLI is an optional automation of the same prompt.
- Three quality-score rubrics (model, animation, vfx; CC BY 4.0, third party).

### Not verified yet
- Windows and Linux.
- A complete new animal built only from this vault (no example animal ships in 0.1.0 yet; the archetypes are the
  worked examples).
- Self-setup in a fresh Claude Code session (`Set up this vault`).
- Grading effects with three snapshots.
