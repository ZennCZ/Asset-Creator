---
tags: [hub, sheets, chatgpt, references, template]
stage: 02 References and Sheets
summary: Write the sheet prompt, let the user draw the concept sheet by hand in ChatGPT on the vault's blank template and get the user's approval of sheet and size.
updated: 2026-12-01
---
# Start – References and Sheets

> [!tldr]
> A concept sheet fixes the look before any voxel is placed: turnaround views, palette, parts, bone tree, poses and scale, drawn on the vault's own blank template. The user draws it in ChatGPT, by hand, from a prompt Claude writes with `_templates/Sheet prompt.md` and hands over with `_templates/Sheet handoff.md`. Codex CLI can automate the same prompt, but its image tool is unreliable (see Common mistakes). The user approves every sheet **and** the size; only then does modelling start.

## Inputs → Outputs
| In | Out |
|---|---|
| The character from `work/biomes/<Biome>/animals.json` | `work/assets/sheets/<slug>/prompts/<NN>_<Id>.md` (from `_templates/Sheet prompt.md`) |
| `_attachments/sheet-template.png`, attached by the user as image 1 in ChatGPT | `work/assets/sheets/<slug>/<Id>.png` (saved by the user, or copied by Claude from the pasted image) |
| Style references: the biome's first approved sheet, `_attachments/style-lineup-free-animals.png` | the user's approval of sheet and size, written to [[Decisions]] |

- `<slug>` is the biome's `slug` from `pack.json`; `<NN>` is the sheet number (`sheet` in `animals.json`).
- The sheet guides style and proportion. The exact drawing is `spec.json` in [[Start – Voxel Model]]: when the sheet and the note disagree, the note and `animals.json` win.
- **The template's panels:** NAME / BIOME / RARITY / SIZE strip, FRONT · SIDE · BACK on one ground line, 3/4 HERO, COMPONENTS (one cell per bone), MATERIAL COLORS (8 swatches with hex codes), ASSEMBLY KEY (bone tree from Root), POSES (Idle, Walk, Eat, Celebrate), SCALE (beside a grey 5-stud figure) and SIGNATURE DETAIL. Redraw it with `python3 tools/sheets/make_sheet_template.py`.
- **Cost:** ChatGPT image generation runs on the user's ChatGPT subscription (a plan with image generation), not on Claude tokens. One round takes a few minutes of hands-on time.

## Commands
Default flow: the user draws the sheet in ChatGPT [Measured 2026-12-01: the Codex image tool was unreliable, and Claude cannot draw good animals].
1. **Write the prompt:** copy `_templates/Sheet prompt.md` to `work/assets/sheets/<slug>/prompts/<NN>_<Id>.md` and replace every `<<…>>`. Keep the `PALETTE:`, `BONE TREE:` and `POSES:` lines in their format: `tools/vault/biome_notes.py` reads them.
2. **Hand it over in the chat** with `_templates/Sheet handoff.md`: the whole prompt in ONE copyable ```` ```text ```` block, plus the images to attach: `_attachments/sheet-template.png` (image 1, required) and optionally a style reference as image 2 (`_attachments/style-lineup-free-animals.png`, or the biome's first approved sheet). Tell the user, step by step:
   1. Open ChatGPT (chatgpt.com or the app; a plan with image generation) and start a new chat.
   2. Attach image 1 (and image 2), paste the prompt, send.
   3. Download the PNG.
   4. Either save it as `work/assets/sheets/<slug>/<Id>.png`, or send it back into the Claude chat. If the chat shows the pasted image's file path, Claude copies it to `work/assets/sheets/<slug>/<Id>.png`; otherwise Claude asks the user to save it or to name its path (for example in Downloads).
3. **Fixes:** show the sheet to the user with the size in studs. Claude writes a short fix prompt that says what to change **and what to keep** ("change ONLY the ears to …, keep everything else") and saves it as `work/assets/sheets/<slug>/fixes/<Id>.md`. The user sends it in the SAME ChatGPT conversation (ChatGPT edits its last image), keeps the previous version as `<Id>_v1.png`, and sends the new image back. About 3 rounds of 2–5 fixes is normal [Measured]. Keep fix prompts in `fixes/`, not in `prompts/` (every file in `prompts/` is a sheet to generate).
4. **Approval:** the user approves the sheet **and** the size; write both to [[Decisions]]. The approved first sheet becomes the style reference (image 2) for the rest of the biome. Then `python3 tools/vault/biome_notes.py create <Biome>` writes the animal notes.

### Optional: automate with Codex CLI
The same prompt file can be run by Codex CLI when its image tool works on your machine (see [[Codex CLI]]). The blank template goes first by itself; `--refs` adds style references after it:
```bash
python3 tools/sheets/generate_sheets.py "work/assets/sheets/<slug>" <Id> --refs "_attachments/style-lineup-free-animals.png"
python3 tools/sheets/generate_sheets.py "work/assets/sheets/<slug>" --refs "work/assets/sheets/<slug>/<FirstId>.png" --jobs 3   # the rest of the biome
```
A fix by Codex gives it the current sheet as its only image; the log goes to `logs/`:
```bash
cp "work/assets/sheets/<slug>/<Id>.png" "work/assets/sheets/<slug>/<Id>_v1.png"      # keep the previous version
python3 tools/sheets/codex_image.py "work/assets/sheets/<slug>/<Id>.png" "work/assets/sheets/<slug>/fixes/<Id>.md" \
    "work/assets/sheets/<slug>/logs/<Id>_fix1.log" "work/assets/sheets/<slug>/<Id>_v1.png"
```

## Example images
![[sheet-template.png]]
The blank template you attach in ChatGPT as image 1.

![[style-lineup-free-animals.png]]
A style reference: the voxel look, light and colour richness the sheets should match.

## Common mistakes
- **Wrong scale on the sheet.** Image models never get the ratio to the 5-stud figure right [Measured: 10 of 10 sheets]. The size comes from `animals.json`, never from the drawing.
- **Mirrored asymmetry.** A detail on one side (a bent ear) lands on the wrong side in BACK. Name the side as the viewer sees it in FRONT and in BACK in the prompt.
- **Hex typos on the swatches.** The palette in the prompt is the truth; check the sheet's codes against it.
- **Garbled text.** Names and numbers live in the prompt and the note, not in the picture.
- **A weaker sheet with the new template.** The template and the prompt skeleton are new [Unverified]: compare the first sheet with an approved sheet of earlier work before you build on it.
- **Default style beats the signature detail.** When the style wants small eyes but the animal has huge ones, say so explicitly ("eyes 2x bigger, this overrides the style").
- **Letters in patterns.** Decorative runes and swirls turn into readable letters; ask for "patterns that can not be read as letters".

- **Pasting the prompt without the template image.** The prompt says "image 1" is the blank template; without it ChatGPT invents its own layout. Attach `_attachments/sheet-template.png` first.
- **Codex says "the built-in image generator is unavailable".** [Measured 2026-12-01] Codex 0.153.4 ran twice with that message and `generate_sheets.py` printed "FAILED (no image in own run)". Use the manual ChatGPT path above; see [[Symptoms]].

## Checklist
- [ ] Header, FRONT / SIDE / BACK and HERO filled; the signature detail visible in every view, on the right side
- [ ] One COMPONENTS cell per bone; the ASSEMBLY KEY matches `bones` in `animals.json`
- [ ] 8 swatches with the prompt's hex codes, 4 poses
- [ ] Original: not close to a famous character
- [ ] The user approved the sheet **and** the size; written to [[Decisions]]
