# Changelog

## Unreleased

### Added
- `tools/anim/showcase.py` (+ `blender_showcase.py`, `tests/test_showcase.py`): a showcase video of one animal
  (clips back to back with crossfades, a 3/4 camera that follows the pose, flat grey background, H.264 under 10 MB
  for Discord).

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
