---
tags: [hub, animals, notes, biomes]
stage: animals
summary: One note per animal built with this vault, grouped by biome, with its character, sheet, scores, times and asset ids.
updated: 2026-12-11
---
# Start – Animals

> [!tldr]
> Every animal built with this vault gets a note in `work/notes/animals/<Biome name>/`, and every biome a note that lists its five animals. `tools/vault/biome_notes.py create <Biome>` writes them from `animals.json` and the sheet prompts, and adds the biome to the list below; `ids` fills in the asset ids after the upload. The notes then collect the scores, minutes and decisions of each animal.

## Inputs → Outputs
| In | Out |
|---|---|
| `work/biomes/<Biome>/animals.json`, `pack.json` | `work/notes/animals/<Biome name>/<Biome name>.md` (the biome's animal table) |
| `work/assets/sheets/<slug>/prompts/<NN>_<Id>.md` (`PALETTE:`, `BONE TREE:`, `POSES:` lines) | `work/notes/animals/<Biome name>/<Name>.md` (one per animal, never overwritten) |
| `work/assets/ledger.json` after the upload | the notes' asset table and `model_asset` / `icon_asset` |

**Biomes in this vault**
<!-- biomes:start -->
<!-- biomes:end -->

## Commands
```bash
python3 tools/vault/biome_notes.py create <Biome>   # new notes only; existing notes keep your edits
python3 tools/vault/biome_notes.py ids <Biome>      # asset ids from work/assets/ledger.json into the notes
python3 _tools/index.py && python3 _tools/index.py --check
```
After grading, write into the animal's note by hand: the review medians and rounds, the minutes from `timing.py report`, the atlas pages and the `WalkClipSpeed` / `RunClipSpeed` of the bundle.

## Example images
Each animal note embeds its sheet, its `review.png`, its icons and its clip sheets once they exist (copy them to `_attachments/` with the animal id in the file name).

## Common mistakes
- **Notes written by hand with other field names.** Use `_templates/Animal.md` or `biome_notes.py`, so the index and the search find them.
- **An orphan note.** A note no other note links to is reported by `index.py --check`; `create` links every animal from its biome note and every biome from this hub.
- **Scores only in the chat.** Write medians, rounds and minutes into the note the same day.

## Checklist
- [ ] A biome note and five animal notes per biome
- [ ] Scores, rounds and minutes filled in after grading
- [ ] Asset ids filled in after the upload (`ids`)
- [ ] `python3 _tools/index.py --check` → `0 problem(s)`
