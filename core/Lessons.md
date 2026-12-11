---
tags: [lessons]
stage: root
summary: General lessons that change how the next animal is built, one heading per lesson.
updated: 2026-12-01
---
# Lessons

> [!tldr]
> Short, general lessons from real builds, each with a trust tag. One `###` heading per lesson so `_tools/find.py` finds it. Specific errors and their fixes go to [[Symptoms]] instead.

### Grade blind right after the first delivery [Measured]
Self-scores of 9 met blind medians of 5–7. Start the three raters as soon as a builder reports, and base the fix brief on what the raters agree on.

### Two targeted fix rounds, then stop [Measured]
Two rounds with concrete fixes moved scores most; later rounds moved them little, and one model got worse every round. After two rounds ask the user: accept, or rebuild.

### Give builders numbers, not adjectives [Measured]
A walk with a short stride and a still head scored 5.3. Fix briefs with numbers ("stride 0.7 × hip height, bob 2 % twice per cycle, hold the pose 1.2 s"), added to the brief while the others were still building, lifted the next first rounds. See [[Clip review lessons]].

### Test tool fixes on copies of real rigs [Measured]
Synthetic test rigs with plain box legs hid a bug that only real legs (wider at the thigh than at the sole) showed. Re-run the gate on copies of finished animals before trusting a fix.

### The first approved sheet is the style reference for the rest [Measured]
With the template, a style lineup and the first approved sheet attached, the other sheets of a biome came right on the first try.

### Edit an image instead of drawing it again [Measured]
Attach the sheet and ask to "change ONLY the ears to …, keep everything else": the rest of the sheet survives.

### Templates and a one-command gate save the most time [Measured]
Clip templates, `ARCHETYPES.md` and `finish.py` cut an animal from about 64 to about 46 minutes. The 30-minute target is not reached yet: the fix rounds take the rest.

### Write the brief once as a file [Measured]
One shared `BRIEF_animal.md` plus a two-line dispatch per builder keeps every builder on the same rules and saves context.

### Check the usage before starting parallel builders [Measured]
A usage limit stopped seven parallel agents at once. They resumed from their files, but the window was gone: see [[000 Start Here#Pro mode|Pro mode]].

### Upload and install one animal while the next one builds [Rule of thumb]
Builders only touch their own `work/assets/animals/<Id>/`; the main session can upload and install finished animals in the meantime, one upload at a time (one writer to the ledger).

### Measure before you change a number [Rule of thumb]
"It feels slow" or "the colour is off" first gets a measurement (a script, a snapshot in Studio), then one change, then the same measurement again.

### The blind median is taken per criterion, not over the three totals [Measured]
Grandfin Haven round 3: reviewer totals 8.6 / 8.6 / 7.6 gave a model median of 8.0, because each criterion's median (V4 1, V5 1, V6 1) is weighted. Two reviewers above the bar do not pass an animal; aim the fix at the criteria whose median is 1.

### A filter feeder has no Eat contact: plan a readable Eat pose for the preview [Measured]
The rubric's contact and anticipation criteria (P1 / P3 / P6) kept a manta at 7.6: the jaw opening was too small to read in the preview strips. Give such animals a big, held mouth-open pose (or something to "eat") in the sheet's POSES line, before modelling.

### Flat fins need a wedge profile from the start [Measured]
Thin 3-cell fin plates read as lines from the front and cost V4 / P1 for two rounds; a wedge (6 cells at the root, 2 at the tip) fixed the silhouette. Write it into the builder row for any wing or fin plate.

### The vfx rubric is written for attacks [Rule of thumb]
X1–X3 reward a flash, a main shape, a secondary layer and a dark contrast layer; calm ambient effects (plankton, drops, a soft puff) score about 5.7 even when they work in the game. Decide with the user whether a calm creature's effects should chase that bar.


### Rigid quadruped legs cap the Walk: plan clearance or pick another template [Measured]
Solenne Crownwing (quadruped template, legs without a knee): clipcheck stopped the Walk at a stride of 0.70 × HIP (about ±19°), a lift of 0.05 × HIP and a crouch of 4.3 % H, because the leg tops dug 5+ cells into the Body. The raters still called the Walk almost static (P1 / P2 median 1 in all three rounds). For a quadruped hero Walk, build the legs with clearance from the start: leg top at most 1–2 cells inside the body, the pivot 1 cell below the top, the tail root clear of the thighs. Otherwise prefer the bird or flyer template.

### Striped texture rows read as banding [Measured]
Alternating light / dark scale ROWS every 2 cells were scored as "horizontal striping" (V5). Use a staggered brick pattern with half the tone step, a light top and a shaded underside instead.

### Fewer graded clips: add a SCOPE note to the review prompt [Measured]
All six clips must exist for the tools. Stand-in clips are kept out of the score by appending a SCOPE line to `review/round<N>/prompt.md` ("ignore the Eat and Spawn evidence; grade Idle, Walk, Run, Celebrate"). The raters of all three rounds followed it.

### Showcase videos: flat light and a following camera [Measured]
`tools/anim/showcase.py` renders a Discord-ready mp4 (1080p60, under 10 MB). Workbench studio light greys out pale bodies; flat light shows the AO-baked atlas like the game. A camera fitted once to the whole timeline makes the animal small when a clip rises or spreads its wings, so the camera follows the pose with smoothing.
