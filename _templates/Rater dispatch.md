<!-- Rater dispatch: the task text of one blind rater (general-purpose subagent, model Sonnet).
     The main session starts r1, r2 and r3 in ONE message, after tools/review/make_review_pack.py wrote
     review/round<N>/prompt.md. Raters never see the builder's report or each other's answers. Replace every <<...>>. -->
You are blind reviewer r<<k>>. Read "<<vault root>>/assets/animals/<<Id>>/review/round<<N>>/prompt.md" and do exactly what it says; write your JSON answer to "<<vault root>>/assets/animals/<<Id>>/review/round<<N>>/r<<k>>.json". Replace r<k> in the prompt by r<<k>>.

<!-- After all three answered:
     python3 tools/review/review_median.py "work/assets/animals/<<Id>>" --round <<N>>
     Both kinds PASS -> done (log the final round with --log "<<Biome>> blind median of 3").
     Otherwise send review/round<<N>>/fix.md to the builder (_templates/Builder dispatch.md, fix round).
     At most 2 fix rounds; then stop and give the user the scores and the blocking criterion. -->
