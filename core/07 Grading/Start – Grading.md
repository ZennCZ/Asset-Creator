---
tags: [hub, grading, review, raters, median, rubrics, timing]
stage: 07 Grading
summary: Grade model, animation and VFX blind with three Sonnet raters and a weighted median, at most two fix rounds.
updated: 2026-12-01
---
# Start – Grading

> [!tldr]
> Self-scores lie: three blind raters grade every animal from its evidence only, and a script takes the median. `make_review_pack.py` writes one prompt for all three, the raters (Sonnet, started in one message) each write a JSON file, and `review_median.py` decides PASS at a weighted median of 8.5 or more, separately for model, animation and VFX. At most two fix rounds; do not polish small details after the gate is clean.

## Inputs → Outputs
| In (`work/assets/animals/<Id>/`) | Out |
|---|---|
| A clean full `finish.py` run (`finish.json`) and its evidence: `review_vs_sheet.png`, `review.png`, icons, `anims/preview/*_big.png` and strips | `review/round<N>/prompt.md`, `pack.json` |
| Rubrics `third_party/quality-score/rubrics/{model,animation,vfx}.md` and `tools/review/rubrics/animation-creature-addendum.md` | `review/round<N>/r1.json`, `r2.json`, `r3.json` (one per rater) |
| | `review/round<N>/median.json`, `fix.md` (the three weakest weighted criteria) |
| `timing.py start` / `stop` around every work span | `timing.jsonl`, minutes per animal (target ≤ 30) |

- **Total** = 10 × Σ(weight × points / 2) / Σ(weight), points 0, 1 or 2 per criterion; PASS = exact total ≥ 8.5, never rounded up.
- **Blind:** raters see only the evidence listed in the prompt, never the other raters' files, never the builder's report.
- **Raters on Sonnet**, the builder on Opus (or Sonnet in [[000 Start Here#Pro mode|Pro mode]]). Self-score 9 and blind 5–7 for the same model has happened [Measured].
- **Tone:** `--tone "<the biome's mood>"`; the default is friendly and never scary.
- Effects are graded later from Studio snapshots: [[VFX grading]].

## Commands
Round 1: the builder already ran the first line (Builder brief, Gate step 4); run it again only if the pack's `prompt.md` is missing or older than the newest clip.
```bash
python3 tools/review/make_review_pack.py "work/assets/animals/<Id>" --round 1 --tone "<the biome's mood>"
# start 3 raters in ONE message with _templates/Rater dispatch.md (k = 1, 2, 3), then:
python3 tools/review/review_median.py "work/assets/animals/<Id>" --round 1
python3 tools/review/review_median.py "work/assets/animals/<Id>" --round 1 --log "<Biome> blind median of 3"   # final round: score log
python3 tools/review/timing.py report "work/assets/animals/<Id>"
```
A fix round: send `review/round<N>/fix.md` to the builder with `_templates/Builder dispatch.md` (fix part); the builder runs `timing.py start`, fixes, the full `finish.py`, `make_review_pack.py --round <N+1>` and `timing.py stop`. Re-grade only the failed kind: `--kinds animation` or `--kinds model`.

## Example images
The raters look at the same pictures as you: `review.png` for the model ([[Start – Voxel Model]] shows one) and the `*_big.png` clip sheets.

## Common mistakes
- **Grading a stale gate.** `make_review_pack.py` refuses when `finish.json` is older than the newest clip or atlas or misses steps; run the full `finish.py` first. `--force` writes a warning into the prompt: avoid it.
- **Vague fix requests.** Send the weak criteria with numbers (stride, bob, hold times, see [[Clip review lessons]]), and say what must stay.
- **A third or fourth fix round.** Scores rarely move after two targeted rounds [Measured]; a model even got worse with each extra round. Stop and ask the user (accept as it is, or rebuild).
- **Polishing a clean animal.** When the gate is clean and only small details are left, move on ([[Decisions]]).
- **Raters that read each other.** Start all three in one message; each writes only its own `r<k>.json`.

## Checklist
- [ ] Full `finish.py` run right before the pack
- [ ] Three blind raters on Sonnet, started together
- [ ] `review_median.py`: model PASS and animation PASS (VFX when graded)
- [ ] At most two fix rounds; the final round logged with `--log`
- [ ] Minutes from `timing.py report` written into the animal's note
