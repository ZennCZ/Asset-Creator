<!-- Builder dispatch: the task text of one builder subagent (general-purpose). The main session sends it.
     Normal mode: up to 5 builders in ONE message, model Opus, check the remaining usage first.
     Pro mode (000 Start Here): one builder at a time, model Sonnet (Opus when the plan and the window allow).
     Replace every <<...>>. -->

## First delivery
Read the brief "<<vault root>>/biomes/<<Biome>>/BRIEF_animal.md" and follow it completely.
Your animal: <<Id>> (<<Name>>), archetype <<Meganeura | TerrorBird | the example quadruped>>, template <<quadruped | flyer | bird>>, size <<size>>.
Work only in "work/assets/animals/<<Id>>/" (scratch files in your scratchpad). Report exactly as the brief's last section says.

## Fix round (send to the same builder, e.g. with SendMessage)
Fix round <<N+1>> for <<Id>>. The blind raters' fix brief (review/round<<N>>/fix.md):
<<the contents of work/assets/animals/<Id>/review/round<N>/fix.md>>
Keep everything that is not named there. Fix the weakest criteria, then run the fix-round steps of the brief with
`--round <<N+1>>` (re-grade only <<model | animation>>: add `--kinds <<model | animation>>`). Report as before.
