---
tags: [ai, rules]
stage: root
summary: Rules every AI agent reads first in this vault, kept short on purpose.
updated: 2026-12-01
---
# AGENTS: rules for AI in this vault

> [!tldr]
> Read this, then `ROUTER.md`, then only the stage hub and the section you need. Search with `_tools/find.py` instead of reading whole notes. Write what you learn back as small notes and run `_tools/index.py` at the end of every session.

## First time here
If `pipeline.config.json` is missing, run `python3 _tools/setup.py` and follow its output until every line is `OK`. Ask the user before installing anything. Lines marked `YOU` are steps only the user can do: show them exactly as printed.

## Every session
1. Read `ROUTER.md` and the newest note in `90 Journal/`.
2. Find what you need: `python3 _tools/find.py "<task in plain words>"` prints the 3 best notes, tl;dr only. Read one section with `python3 _tools/find.py --read "<note>" "<heading>"`. Never read the whole vault.
3. Before you build an animal, read its stage hub (`Start – <stage>`) top to bottom, including `Common mistakes` and `Checklist`.
4. Check `Open Questions.md`. Do not decide what is still open there: ask the user.
5. Work. Write big decisions into `Decisions.md` right away (date, what, why).
6. At the end, write `90 Journal/YYYY-MM-DD – topic.md` from `_templates/Session.md` (Worked / Failed / Decided / Next). Errors and their fixes go to `Symptoms.md`, general lessons to `Lessons.md`: one `###` heading per entry, in the words you would search for. Then run `python3 _tools/index.py` and `python3 _tools/index.py --check`.

## Hard rules
- The user approves every concept sheet and every size before modelling starts.
- An animal is done when `tools/anim/finish.py` prints `FINISH OK` and the blind grading median is at least 8.5 for the model and the animation (and the VFX when they are graded).
- Never print, log or commit the Roblox Open Cloud API key. Upload only after the user confirms in chat that new assets are created as Restricted (`--restricted-confirmed`).
- Roblox Studio MCP: one writer at a time, short calls, no HTTP to localhost (tools run as Rojo ModuleScripts). Nothing is deleted or published in Studio without the user's OK.
- Originality: own names, models, colours and numbers. Never copy assets from other games or paid kits.
- Tools live in `tools/` and read machine settings only from `pipeline.config.json`. Never hard-code paths.
- Builders and raters are subagents started from `_templates/Builder dispatch.md` and `_templates/Rater dispatch.md`: three blind raters on Sonnet in one message. Only the main session uses the Studio MCP.

## Pro mode
On the Claude Pro plan, or whenever usage is tight (ask the user once and write it to `Decisions.md`): one builder at a time (Sonnet, or Opus when the plan and the window allow), raters on Sonnet, check the usage before every builder, and end every 5-hour window with a `90 Journal/` note. Details: [[000 Start Here#Pro mode]].

## Note format
- Frontmatter: `tags` (list), `stage` (folder name, or `root`), `summary` (one sentence, used by the index), `updated` (YYYY-MM-DD).
- Right under the title: a `> [!tldr]` callout of 2–4 sentences.
- At most ~250 lines. Longer: split it into smaller notes and link them from the stage hub.
- Wikilinks between notes. Every note in a stage folder is linked from its hub, else `--check` reports an orphan.
- Tag claims: [Measured] tested here, [Docs] official documentation, [Rule of thumb] practice, [Unverified] a guess to check.

## Clean-up every 1–2 weeks
Merge duplicates, move outdated notes to `99 Archive/`, and fix what `python3 _tools/index.py --check` reports until it prints `0 problem(s)`.
