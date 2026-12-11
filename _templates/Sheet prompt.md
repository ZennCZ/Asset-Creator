<!-- Sheet prompt skeleton. Copy everything after this comment into work/assets/sheets/<slug>/prompts/<NN>_<Id>.md and
     replace every <<...>>. Keep the lines that start with PALETTE:, BONE TREE: and POSES: on one line each and in this
     format: tools/vault/biome_notes.py copies them into the animal's note. One sheet = one prompt file.
     The prompt is pasted into ChatGPT together with the template image (image 1); the optional Codex CLI path attaches
     the same images itself. TERMS: comma-separated game-industry terms from the Glossary; leave the line out if
     empty. -->
JOB: Generate exactly one image: the filled-in character sheet of the voxel animal below, landscape, in the layout of image 1. Answer with the image only.

IMAGES: Image 1 is a blank character-sheet template on warm grid paper. Draw on it: keep every frame, panel title and the paper background, and put each drawing inside its own panel. If a second image is attached, it is a style reference only: take its voxel look (cube size, bevels, soft studio light, colour richness), never its layout and never its animals.

ANIMAL: <<Name>>, the <<rarity>> of the <<biome name>> biome: <<species or body plan in a few words>>. Nature: <<trait>>. <<the story in one or two sentences>>

LOOK: a toy-like 3D figure built from small cubes with crisp edges and slightly bevelled corners, lit like a clean studio product shot. Big readable shapes and a <<friendly / proud / sleepy / mischievous …>> face. No smooth or rounded surfaces, no outlines, no painterly texture. <<one body-plan line, e.g. "four sturdy legs under a round body, the head about a third of the body length" / "an upright insect with four broad wings" / "a plump standing bird with folded wings">>

TERMS: <<KEYWORDS>>

PALETTE: <<#RRGGBB name>>, <<#RRGGBB name>>, <<#RRGGBB name>>, <<#RRGGBB name>>, <<#RRGGBB name>>, <<#RRGGBB name>>, <<#RRGGBB name>>, <<#RRGGBB name>>
Exactly these 8 colours: three tones of the main colour first, then the accents. Paint one swatch per colour in MATERIAL COLORS and write its hex code under it.

PARTS: draw each bone alone in its own COMPONENTS cell and label the cell with the bone name: <<Body, Head, …>>.
BONE TREE: <<Root > Body > Head > EarL, EarR; Body > LegFL, LegFR, LegBL, LegBR; Body > Tail1>>
Draw this tree in ASSEMBLY KEY: one box per bone, joined by lines, Root at the top.

POSES: Idle – <<…>>; Walk – <<…>>; Eat – <<…>>; Celebrate – <<…>>
Draw the four poses small in the POSES cells, always the same animal.

VIEWS: FRONT, SIDE and BACK stand on the ground line at one scale, facing the viewer, facing the viewer's left, and facing away. <<the asymmetric detail and its side as the viewer sees it in FRONT and in BACK, or: The animal is symmetric.>> The 3/4 HERO panel shows the animal larger, turned a little to the viewer's left.

SCALE: draw the animal beside the grey 5-stud figure in SCALE and write "<<size>> STUDS" next to it.

SIGNATURE: <<the signature detail>>. It is visible in every view; draw a close-up of it in SIGNATURE DETAIL.

HEADER: NAME <<Name>> · BIOME <<biome name>> · RARITY <<rarity>> · SIZE <<size>> STUDS

TEXT: clean capital letters, only the words in this prompt and the panel titles. No logos, no watermark, no other animals, and no patterns that can be read as letters.
