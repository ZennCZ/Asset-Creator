<!-- Prop sheet prompt. tools/sheets/build_prompt.py fills <<LOOK>>, <<KEYWORDS>> and <<BRIEF>>; Claude fills the
     other <<...>> from the brief. Image 1 = packs/prop/_templates/sheet-template.png. -->
JOB: Generate exactly one image: the filled-in prop concept sheet of the game asset below, landscape, in the layout of image 1. Answer with the image only.

IMAGES: Image 1 is a blank prop-sheet template on grid paper. Keep every frame, panel title and the paper; put each drawing in its own panel. Further images are the user's references: take their shapes and materials, never their layout, logos or text.

ASSET: <<Name>>, a <<what it is in a few words>> for a Roblox game. Use: <<how players see or use it>>.

<<LOOK>>

TERMS: <<KEYWORDS>>

BRIEF:
<<BRIEF>>

PALETTE: <<#RRGGBB name>>, <<#RRGGBB name>>, <<#RRGGBB name>>, <<#RRGGBB name>>, <<#RRGGBB name>>
Paint one swatch per colour in MATERIALS AND PALETTE with its hex code and the material name under it.

VIEWS: ORTHOGRAPHIC TURNAROUND shows FRONT, SIDE and BACK at one scale on one ground line, no perspective. TOP VIEW from straight above. 3/4 HERO larger, turned a little to the viewer's left, soft studio light.

PIVOT AND COLLISION: mark the pivot (bottom centre) with a small cross and draw the collision shape (<<Box / Hull>>) as a dashed outline over a front view.

DETAIL CALL-OUTS: up to three close-ups of <<the details that sell the asset>>, each with a one-word label.

SCALE: draw the prop beside the grey 5-stud figure and write "<<size>> STUDS".

HEADER: NAME <<Name>> · STYLE <<style title>> · SIZE <<size>> STUDS · COLLISION <<Box / Hull>>

TEXT: clean capital letters, only the words in this prompt and the panel titles. No logos, no watermark.
