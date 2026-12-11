---
tags: [hub, start, setup, pro-mode]
stage: root
summary: What this vault is, how to set it up in ten minutes, how to build the first animal and how to work on the Claude Pro plan.
updated: 2026-12-01
---
# 000 Start Here

> [!tldr]
> This vault is a complete pipeline for original voxel animals: character → concept sheet → voxel model → mutations → six smooth clips → effects → blind grading → exports → Roblox. Open the folder in Claude Code and say "Set up this vault"; then follow the stages 01–09 in order. On the Claude Pro plan, read [[#Pro mode]] first.

## What you get
- **Notes** (this folder, CC BY 4.0, except the free-pack examples and their images, see `LICENSE.md`): one hub per stage with Inputs → Outputs, Commands, Example images, Common mistakes and a Checklist, plus small notes for the details.
- **Tools** (`tools/`, MIT): the voxel builder, the clip templates and gate, mutations, the review pack and median, exporters, the uploader and the Roblox installer with VoxelAnimalKit v1.1.
- **Memory that grows:** [[Decisions]], [[Lessons]], [[Symptoms]], [[Open Questions]], `90 Journal/`. AI agents find their way with `ROUTER.md`, `_tools/find.py` and the rules in [[AGENTS]].

## Set up (about 10 minutes)
1. Open this folder in Claude Code (and, if you like, in Obsidian: it is a vault).
2. Say: **"Set up this vault"**. Claude runs `python3 _tools/setup.py`, asks before every install and shows you the steps only you can do (`YOU` lines), such as signing in to ChatGPT in your browser (sheets are drawn there by hand; Codex CLI is optional).
3. Finish with `python3 _tools/setup.py --smoke`: it builds an archetype and runs every test. `ALL OK` means the tools work on your machine.

Details and versions: [[Start – Skills and Tools]].

## Build your first animal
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

## How the work is run
1. **Brainstorm** with `superpowers:brainstorming`, one question at a time → a short design note (spec).
2. **Plan** with `superpowers:writing-plans`.
3. **Build** with `superpowers:subagent-driven-development`: one builder subagent per animal works from `work/biomes/<Biome>/BRIEF_animal.md` (made from `_templates/Builder brief.md`, started with `_templates/Builder dispatch.md`). Normally up to 5 builders run at once, each on Opus; check the remaining usage before you start them.
4. **Grade** with three blind raters on Sonnet (`_templates/Rater dispatch.md`) and `tools/review/review_median.py`.
5. Only the main session talks to Roblox Studio (one writer at a time).

## Pro mode
For the Claude Pro plan, or whenever the usage limit is tight. Ask the user once which plan they use and write it to [[Decisions]].
- **One animal at a time:** one builder, never five in parallel. Five to seven parallel builders used up a whole 5-hour window even on a larger plan [Measured].
- **Raters on Sonnet**, as always: three short runs.
- **The builder on Sonnet**, or on Opus when your plan offers it and the window has room [Unverified: which models a plan includes changes over time].
- **Check the usage before every builder** (Claude Code shows it, e.g. with `/usage` [Unverified: the command may differ by version]). Start a builder only with about 40 % of the window or more left [Rule of thumb]; otherwise do small tasks or wait for the reset.
- **Spread one animal over 5-hour windows:**
  1. character, sheet prompts and sheets (you draw the sheets in ChatGPT from prompts Claude writes, on your **ChatGPT subscription, not on Claude tokens**);
  2. model and clips until `FINISH OK`;
  3. grading and at most two fix rounds;
  4. exports and Roblox.
- **End every window with a Journal note** (`90 Journal/`, Worked / Failed / Decided / Next), so the next session resumes from the note, not from memory.
- **Keep the main session lean:** search with `_tools/find.py`, read one section with `--read`, let the builder read the brief.
- A builder needed 35–55 minutes per animal including fix rounds (median 46; the target is 30) [Measured]; plan about one window per stage group.

## Trust tags
[Measured] tested here · [Docs] official documentation · [Rule of thumb] practice that worked · [Unverified] a guess to check.

## Stages
- [[Start – Character and Story]] · [[Start – References and Sheets]] · [[Start – Voxel Model]] · [[Start – Mutations]] · [[Start – Animation]]
- [[Start – VFX]] · [[Start – Grading]] · [[Start – Exports]] · [[Start – Roblox]] · [[Start – Skills and Tools]] · [[Start – Animals]]

## Rules and memory
- [[AGENTS]] · [[Decisions]] · [[Lessons]] · [[Symptoms]] · [[Open Questions]]
- Licences: `LICENSE.md` (code MIT, notes and images CC BY 4.0) · thanks: `CREDITS.md` · versions: `CHANGELOG.md`
