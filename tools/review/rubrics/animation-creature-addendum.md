# Addendum: the animation rubric for calm voxel creatures (biome packs)

Approved by the owner on 2026-11-24. Read it together with
the animation rubric.

The owner wants clips as smooth and calm as the free "Deep Blue" animals: slow cycles, eased motion, no snaps.
`tools/anim/motioncheck.py` enforces limits on angular velocity and jerk, so a clip that passed the gate CANNOT
be punchy by design. The base rubric was written for R15 weapon clips. For these creatures, read its criteria
with the meanings below.

**Unchanged:** the criterion IDs, the weights, the 0 / 1 / 2 scale and the pass bar of 8.5. The hard gates for
creatures are the gate numbers in the prompt (kfs, clipcheck CLEAN including paw slip, motioncheck CLEAN), not
the R15 QA block.

| # | Read as | 0 | 1 | 2 |
|---|---|---|---|---|
| P1 | Key poses read as clear silhouettes in both views (unchanged) | muddy | some clear | every key reads |
| P2 | Intentional eases and holds: poses are eased in and out with deliberate holds; cycles have a readable rhythm (a power stroke versus a recovery, contact versus passing); slow / fast contrast is intentional | linear or mechanical | mostly even spacing, few holds | deliberate eases, clear holds, readable rhythm |
| P3 | Anticipation, then action, then follow-through, scaled to a calm creature (a small but readable wind-up and settle is enough) | missing | weak or unreadable | clear |
| P4 | Believable mass for THIS creature. Land animals: hips over support, the body drops onto the planted feet. Flyers and hovering animals: a steady hover, lift that follows the wing beats. A light, floaty feel is CORRECT for a butterfly or a small flyer; do not mark it down as "floaty" | off balance / no sense of mass | ok | convincing for this creature |
| P5 | Overlap and arcs (unchanged): the body leads, appendages (ears, tails, antennae, manes, wings) trail, curved paths | everything moves at once | some | fluid arcs |
| P6 | Contact where the creature touches something. Land animals: paws plant without slipping (clipcheck paw slip), landings settle. Eat: the mouth reaches the food on a readable frame and holds there. Flyers: no ground contact is needed in flight; judge Walk / Run by hover stability and Eat / Spawn / Celebrate by the touch moments they have. There are no weapons or hit frames: ignore "blade edge leads" and "hit frame sells impact" | none | partial | clear for this creature |
| P7 | Fits gameplay (unchanged): length, markers, readable at the game camera distance | wrong | ok | ideal |

Do NOT require snaps, punch or impact frames for P2 or P6. Smooth, calm timing with deliberate holds and a readable
rhythm scores 2.
