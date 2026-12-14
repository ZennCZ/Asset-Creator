---
tags: [hub, start, setup, pro-mode]
stage: 00 Start
summary: What the Asset Creator vault is, how the first run works and where everything lives.
updated: 2026-12-14
---
# 000 Start Here

> [!tldr]
> The Asset Creator vault turns an idea into an original game asset. Two packs ship: voxel animals (character → concept sheet → voxel model → mutations → six smooth clips → effects → blind grading → exports → Roblox) and voxel props (brief → sheet → voxel build → gate → blind grading → exports → Roblox). Open the folder in Claude Code and say "Ahoj": the first run is a short [[Interview]], then [[First asset – step by step]]. Your own work lives in `work/` and vault updates never touch it.

## What you get
- **Notes** (`00 Start/`, `core/`, `packs/`): one hub per stage with Inputs → Outputs, Commands, Example images, Common mistakes and a Checklist, plus small notes for the details.
- **Tools** (`tools/`): the voxel builder, the clip templates and gate, mutations, the prop gate, the review pack and median, exporters, the uploaders (animals and props) and the Roblox installers with VoxelAnimalKit v1.1.
- **Memory that grows:** [[Decisions]], [[Lessons]], [[Symptoms]], [[Open Questions]], `work/journal/`. AI agents find their way with `ROUTER.md`, `_tools/find.py` and the rules in [[AGENTS]].

## Set up (about 5 minutes)
1. Open the folder in Claude Code (and, if you like, in Obsidian: it is a vault).
2. Say "Ahoj" or "Set up this vault". Claude sees there is no `work/profile.json` and runs [[Interview]]: one question at a time, every one can be skipped.
3. Then follow [[First asset – step by step]].

Programs and versions: [[Start – Skills and Tools]]. Before you sell anything: [[Publishing setup]]. How research is done: [[Research loop]].

## Build your first animal
The exact sentences for every step are in [[First asset – step by step]]; the stages behind them:

| Stage | Done when |
|---|---|
| [[Start – Character and Story]] | five animals with name, nature, story, signature detail, size |
| [[Start – References and Sheets]] | you approved the sheet **and** the size |
| [[Start – Voxel Model]] | the model matches the sheet (selfcheck) |
| [[Start – Mutations]] | Golden, Crystal, Spectral, Tint atlases and icons |
| [[Start – Animation]] | `tools/anim/finish.py` prints `FINISH OK` |
| [[Start – VFX]] | effects as data, graded with three snapshots |
| [[Start – Grading]] | blind median ≥ 8.5 for model and animation |
| [[Start – Exports]] | reports without problems |
| [[Start – Roblox]] | uploaded as Restricted, installed, walking in Studio |

The finished animals are listed in [[Start – Animals]].

## Build your first prop
The prop pack (`packs/prop/`) makes static props in the voxel style (glass, neon, lights, effects, big props); low-poly and PBR with an AI 3D tool later ([[Start – Styles]]). The sentences are in [[First asset – step by step]] (section *First prop*); the stages:

| Stage | Done when |
|---|---|
| [[Start – Prop Brief]] | you approved the sheet **and** the size |
| [[Start – Prop Build]] | one object per atlas page (`<Name>`, `<Name>_P<k>`, `<Name>_Glass`, `<Name>_Neon`), `model.blend` + `model.fbx` |
| [[Start – Prop Check]] | `tools/prop/check.py` prints `PROP OK`, the blind median is ≥ 8.5, `tools/prop/export.py` prints `EXPORT OK` |
| Upload ([[Start – Prop Check]]) | after your Restricted OK, `tools/upload/prop_upload.py` records the ids in the ledger |
| Install ([[Start – Prop Check]]) | `tools/roblox/prop_bundle.py` + `InstallProp` put the prop in `ServerStorage.PropSource.<Name>`; it stands upright in Studio |

## Folders
| Path | Content | Changed by vault updates |
|---|---|---|
| `CLAUDE.md`, `AGENTS.md` | the entry for Claude and the hard rules for any AI | yes |
| `00 Start/` | Start Here, [[Interview]], [[First asset – step by step]], [[Publishing setup]], [[Research loop]] | yes |
| `core/` | stage hubs shared by all asset types (Grading, Exports, Roblox, Skills and Tools), the looks in `core/styles/` ([[Start – Styles]]), [[Lessons]], [[Symptoms]] | yes |
| `packs/animal/` | the animal stages 01–06 and `pack.json`; only packs enabled in `work/profile.json` are indexed | yes |
| `packs/prop/` | the prop stages 01–03, templates and `pack.json` | yes |
| `work/` | your work: `profile.json`, `pipeline.config.json`, Decisions, Open Questions, My Lessons, My Symptoms, `journal/`, `notes/`, `assets/`, `biomes/`, `exports/`, `handoff.md` | **never** |
| `tools/`, `_tools/` | the tools; `_tools/setup.py` checks the machine, `_tools/vault_profile.py` writes the profile | yes |
| `examples/` | the archetypes | optional |

## How the work is run
1. **Brainstorm** with `superpowers:brainstorming`, one question at a time → a short design note (spec).
2. **Plan** with `superpowers:writing-plans`.
3. **Build** with `superpowers:subagent-driven-development`: one builder subagent per animal works from `work/biomes/<Biome>/BRIEF_animal.md` (made from `_templates/Builder brief.md`, started with `_templates/Builder dispatch.md`). Normally up to 5 builders run at once, each on Opus; check the remaining usage before you start them.
4. **Grade** with three blind raters on Sonnet (`_templates/Rater dispatch.md`) and `tools/review/review_median.py`.
5. Only the main session talks to Roblox Studio (one writer at a time).

## Pro mode
For the Claude Pro plan, or whenever the usage limit is tight. The plan you named in the interview sets this automatically (`work/profile.json` → `agents`).
- **One animal at a time:** one builder, never five in parallel. Five to seven parallel builders used up a whole 5-hour window even on a larger plan [Measured].
- **Raters on Sonnet**, as always: three short runs.
- **The builder on Sonnet**, or on Opus when your plan offers it and the window has room [Unverified: which models a plan includes changes over time].
- **Check the usage before every builder** (Claude Code shows it, e.g. with `/usage` [Unverified: the command may differ by version]). Start a builder only with about 40 % of the window or more left [Rule of thumb]; otherwise do small tasks or wait for the reset.
- **Spread one animal over 5-hour windows:**
  1. character, sheet prompts and sheets (you draw the sheets in ChatGPT from prompts Claude writes, on your **ChatGPT subscription, not on Claude tokens**);
  2. model and clips until `FINISH OK`;
  3. grading and at most two fix rounds;
  4. exports and Roblox.
- **End every window with a Journal note** (`work/journal/`, Worked / Failed / Decided / Next), so the next session resumes from the note, not from memory.
- **Keep the main session lean:** search with `_tools/find.py`, read one section with `--read`, let the builder read the brief.
- A builder needed 35–55 minutes per animal including fix rounds (median 46; the target is 30) [Measured]; plan about one window per stage group.

## Trust tags
[Measured] tested here · [Docs] official documentation · [Rule of thumb] practice that worked · [Unverified] a guess to check.

## Stages
- [[Start – Character and Story]] · [[Start – References and Sheets]] · [[Start – Voxel Model]] · [[Start – Mutations]] · [[Start – Animation]]
- [[Start – VFX]] · [[Start – Grading]] · [[Start – Exports]] · [[Start – Roblox]] · [[Start – Skills and Tools]] · [[Start – Animals]] · [[Start – Styles]]

## Rules and memory
- [[AGENTS]] · [[Decisions]] · [[Lessons]] · [[Symptoms]] · [[My Lessons]] · [[My Symptoms]] · [[Open Questions]]
- Licence: `LICENSE.md` (what you make is yours to use and sell, no credit needed, and the kit code inside your models counts as part of them; the vault itself is free to use and share, not to resell or re-upload as a pack; by @zen / Discord megi9073) · thanks: `CREDITS.md` · versions: `CHANGELOG.md`
