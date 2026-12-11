---
tags: [start, guide, animal]
stage: 00 Start
summary: The first animal from idea to Roblox, step by step: what to say, what Claude does, what to check, when it is done.
updated: 2026-12-11
---
# First asset – step by step

> [!tldr]
> Twelve steps from an idea to a walking animal in Roblox. Each step: **Say** (copy the sentence, change the words in <>), **Claude does**, **You check**, **Done when**, and a rough time [Rule of thumb, except where marked]. Experienced users read only Say and Done when. On the Pro plan one step group fits one 5-hour window (marked ⏱).

| # | Say | Claude does | You check | Done when | Time / cost (rough) |
|---|---|---|---|---|---|
| 1 | "Chci vytvořit zvíře: <animal>, <character in 3 words>, <size: small 6–12 / medium 14–28 / big 30+ studs>." | starts the brainstorm ([[Start – Character and Story]]) | the questions are one at a time | you answered the questions | 5–10 min of chat |
| 2 | "Schvaluji návrh" or "Změň <what> na <how>" | writes the design, `animals.json`, Decisions | name, nature, signature detail, size, palette | the design note exists | 2–5 min |
| 3 | "Vytvoř referenční skicu přes GPT" | writes the sheet prompt and runs Codex CLI, or gives you the prompt + template (manual) ([[Start – References and Sheets]]) | the sheet shows THIS animal from every view, the size figure matches | a sheet in `work/assets/sheets/` | GPT sheet ≈ 1 image, 2–5 min (ChatGPT plan, not Claude usage) |
| 4 | "Schvaluji skicu a velikost <N> studů" or "Změň JEN <part> na <how>, zbytek nech" | fixes only that part | proportions, colours, the signature detail | you wrote "Schvaluji" (⏱ end of window 1) | ≈ 1 image and 2–5 min per change |
| 5 | "Postav model podle skici" | a builder builds the voxel model ([[Start – Voxel Model]]) | the model next to the sheet (`review_vs_sheet.png`) | selfcheck passes | builder: steps 5–7 together 35–55 min [Measured] |
| 6 | "Udělej mutace" | Golden, Crystal, Spectral, Tint + icons ([[Start – Mutations]]) | icons at 512 px | four atlases and icons | within steps 5–7 |
| 7 | "Udělej animace a projdi finish" | six clips from a template until `FINISH OK` ([[Start – Animation]]) | the preview strips: does the Walk really walk? | `finish.py` prints `FINISH OK` (⏱ end of window 2) | within steps 5–7 |
| 8 | "Udělej efekty: <what the effect shows>" | effects as data ([[Start – VFX]]) | three snapshots per effect | the effect fires in the preview | 10–20 min |
| 9 | "Spusť slepé hodnocení" | three blind raters + median ([[Start – Grading]]) | the median per criterion, not the totals | median ≥ 8.5, or after 2 fix rounds you decide (⏱ end of window 3) | 3 short Sonnet runs, 5–10 min; each fix round 10–20 min |
| 10 | "Exportuj" | textures, .blend, FBX, GLB, OBJ ([[Start – Exports]]) | the verify report has no problems | files in `work/exports/` | 5–10 min (Blender) |
| 11 | "Nahraj a nainstaluj do Robloxu" | asks you to confirm Restricted, uploads, installs ([[Start – Roblox]]) | it walks and animates in Studio | asset ids in the ledger (⏱ end of window 4) | 5–15 min |
| 12 | "Udělej showcase video" (optional) | `tools/anim/showcase.py` | under 10 MB, the animal fills the frame | an mp4 next to the animal | 5–10 min (Blender render) |

## Sentences that work
1. Numbers instead of adjectives: "krok 0.7 × výška kyčle, hlava se houpe 2 %".
2. "Změň JEN uši na …, zbytek nech."
3. "Udělej to podle skici, skica vyhrává."
4. "Ukaž mi náhled, než budeš pokračovat."
5. "Spusť slepé hodnocení hned po první verzi."
6. "Co přesně hodnotitelé shodně vytkli? Oprav jen to."
7. "Zapiš to do Decisions."
8. "Kolik mi zbývá z okna? Stihneme další krok?"
9. "Ulož stav do handoff a pokračuj v nové session."
10. "Zeptej se mě, pokud si nejsi jistý."

## Sentences that ruin results
1. "Udělej to lepší." (no numbers: Claude guesses)
2. "Udělej všechno najednou." (five builders burn the window)
3. "Přeskoč skicu." (the model has nothing to match)
4. "Oprav všechno, co hodnotitelé napsali." (rounds get worse)
5. "Udělej ještě jedno kolo" after two fix rounds (rounds cost more than they gain)
6. "Použij jiný obrázkový nástroj." (references come from GPT for a reason)
7. "Nekontroluj to, věřím ti." (self-scores of 9 met blind 5–7)
8. "Nahraj to rovnou." (uploads need your Restricted confirmation)
9. A new idea in the middle of a step (finish the step, then brainstorm)
10. "Pokračuj" after the context is full (ask for a handoff instead)
