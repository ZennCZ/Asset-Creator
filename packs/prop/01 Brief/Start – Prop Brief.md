---
tags: [hub, prop, brief, sheet, gpt]
stage: 01 Brief
summary: Ask the prop questions one at a time, write brief.md, assemble the GPT sheet prompt with build_prompt.py and get the sheet and size approved.
updated: 2026-12-12
---
# Start – Prop Brief

> [!tldr]
> A prop starts as a short brief: what it is, where it is used, style, size in studs, collision, symmetry and references, asked one question at a time. `tools/sheets/build_prompt.py` turns the brief into a GPT sheet prompt (the style's look plus game-ready terms from [[Glossary – Props]]), GPT draws the sheet on the prop template, and nothing is built before the user approves the sheet and the size.

Numbers, Roblox limits and good and bad patterns: [[Research – Props]]. Terms: [[Glossary – Props]]. Next stage: [[Start – Prop Build]].

## Inputs → Outputs
| In | Out (in `work/assets/prop/<slug>/`) |
|---|---|
| The user's idea and answers, optional reference pictures | `brief.md` |
| `brief.md`, the style (`core/styles/<style>/style.json`), [[Glossary – Props]] | `prompts/01_<slug>.md`, `asset.json` (`pack`, `style`, `slug`) |
| The filled prompt, `packs/prop/_templates/sheet-template.png`, the references | `<slug>.png` (the concept sheet) |
| The approved sheet | the approval sentence in [[Decisions]] |

**Questions, one at a time** (every one can be skipped; Claude proposes a default):
1. What is it and where is it used? (a crate on a dock, a lamp on a wall, a chest players open)
2. Style: `voxel` (default; `lowpoly` and `pbr` wait for the AI 3D tool) ([[Start – Styles]])
3. Size in studs, the largest dimension (a Roblox character is about 5 studs tall).
4. Collision: `Box` (small or untouched props) or `Hull` (props players climb or bump into)? [Docs, see [[Research – Props]]]
5. Symmetric left to right? (`"X"` or none)
6. Glass or light? (panes → glass part, a flame → neon part + PointLight)
7. Input: text only, or a picture of the object? (the picture goes into the sheet's `--refs`; the build stays voxel; the old picture-kit route is in [[Prop Build – Blender low-poly and PBR routes]])
8. References: pictures or links of shapes and materials you like.

## Commands
```bash
mkdir -p "work/assets/prop/<slug>"                         # write brief.md there (the answers, one line each)
python3 tools/sheets/build_prompt.py prop <style> "work/assets/prop/<slug>/brief.md"
# -> prompts/01_<slug>.md + asset.json; it lists the <<slots>> still to fill: fill them from the brief
python3 tools/sheets/generate_sheets.py "work/assets/prop/<slug>" <slug> \
    --template packs/prop/_templates/sheet-template.png --refs <user refs ...>   # Codex CLI, about 3–4 min
```
Put `<slug>` before `--refs`: `--refs` takes several values and would swallow it.
**Manual GPT mode** (`gpt.mode` manual in the profile): give the user the filled prompt and `packs/prop/_templates/sheet-template.png` as image 1 for ChatGPT, then save the answer as `work/assets/prop/<slug>/<slug>.png`.

The user approves with **"Schvaluji skicu a velikost <N> studů"**. A change: "Změň JEN <part> na <how>, zbytek nech" → edit the prompt, give the old sheet as a reference, generate again.

## Example images
`packs/prop/_templates/sheet-template.png` (not embedded: the animal template in `_attachments/` has the same file name) is the blank prop sheet from `tools/sheets/make_prop_template.py`: header, turnaround, 3/4 hero, top view, palette, pivot and collision, call-outs and the 5-stud scale figure.

## Common mistakes
- **A size in adjectives.** "Big crate" builds a 3-stud or a 12-stud crate; ask for studs.
- **Skipping the collision question.** Hull on trim and walls, Box on small props; Precise only with a reason [Docs].
- **Unfilled `<<slots>>`.** `build_prompt.py` prints what is left; a slot sent to GPT ends up as text on the sheet.
- **Another image tool.** References come from GPT with this prompt, unless the user asks otherwise.
- **Building before "Schvaluji".** The sheet and the size are approved first, always.

## Checklist
- [ ] Questions asked one at a time, answers in `brief.md`
- [ ] `prompts/01_<slug>.md` has no `<<slot>>` left
- [ ] The sheet shows THIS prop in every panel, the scale figure matches the size
- [ ] The user wrote "Schvaluji skicu a velikost <N> studů"; recorded in [[Decisions]]
