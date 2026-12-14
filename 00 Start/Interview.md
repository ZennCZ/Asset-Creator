---
tags: [start, interview, setup]
stage: 00 Start
summary: The first-run interview: questions in order, choices, and the profile command each answer runs.
updated: 2026-12-14
---
# Interview

> [!tldr]
> Run this when `work/profile.json` is missing. Ask ONE question at a time, in the user's language, multiple choice with the recommended option first; every question may be skipped (keep the default). After each answer run the command shown, then write one row to `work/Decisions.md` with the user's words.

## Before the first question
Run `python3 _tools/vault_profile.py --init` first (it creates `work/` with the starter notes), then `python3 _tools/index.py`: a fresh copy of the vault has no `ROUTER.md` (it is generated, not shipped). Say in two sentences what the vault does and that the setup takes about 5 minutes.

## Questions
A command that starts with `--set` runs as `python3 _tools/vault_profile.py --set …`; the others are shown in full. The ids in `code` are the values the tools accept.

| # | Ask | Choices (recommended first) | Command |
|---|---|---|---|
| 1 | What experience do you have with Roblox, Blender and AI tools? | some Roblox · beginner · experienced | `--set experience=some` / `beginner` / `experienced` |
| 2 | Which Claude plan do you use? | Pro · Max · Team · Enterprise | `--set plan=pro` … |
| 3 | How much may Claude do on its own? | standard (stops at sheet + size approval, upload, delete, publish) · ask-all · autopilot (stops only at the hard rules) | `--set autonomy=standard` … |
| 4 | GPT for reference sheets: check `codex --version` and `codex login status` first. Use Codex CLI? | Codex CLI · draw by hand in ChatGPT · skip references | `--set gpt.mode=codex` / `manual` / `off` |
| 5 | Rojo: check `rojo --version`. How do files reach Studio? | Rojo · Studio MCP only · manual .rbxm import | `--set roblox.sync=rojo` / `studio-mcp` / `manual` |
| 6 | Programs: run `python3 _tools/setup.py`; offer to install what is missing (ask per install) | — | `--set tools.blender=<version> tools.studioMcp=true tools.node=true` |
| 7 | Where will you publish? (several allowed) | own game `own-game` · Creator Store `creator-store` · itch.io `itch` · BuiltByBit `builtbybit` · ClearlyDev `clearlydev` · Payhip `payhip` · Fab `fab` · not yet (empty) | `--set publish.platforms=own-game,itch`; not yet: `--set publish.platforms=` |
| 8 | Upload to Roblox with Open Cloud? Own account or a group? | yes, own account · yes, group · no | `--set roblox.openCloud=true`, then `python3 _tools/setup.py --creator userId=<number>` (group: `--creator groupId=<number>`); no: `--set roblox.openCloud=false` |
| 9 | What do you want to make? (free text + types) | animals `animal` · props `prop` · coming later: VFX `vfx` · animations `anim` · maps `map` · bundles `bundle` · scripts `script` | `--set goal="<their words>" packs=animal,prop` |

## Branches
- **Codex CLI missing** (question 4): offer to install it (ask first; `npm i -g @openai/codex`, then `codex login`). If they decline: `manual` (Claude writes the prompt, the user draws it in ChatGPT, `_templates/Sheet handoff.md`) or `off`.
- **Codex CLI present:** run `codex` once to see the model list. Store the newest image-capable model the user's plan offers: `--set gpt.model=<name>`. Write no name you did not see in that list.
- **Rojo missing** (question 5): `brew install rojo` (macOS) or the official install guide (https://rojo.space/docs/v7/getting-started/installation/, versions in [[Start – Skills and Tools]]), else `studio-mcp` or `manual`.
- **Publishing chosen** (question 7): run `python3 _tools/setup.py --publish` and walk through [[Publishing setup]].
- **Creator** (question 8): uploads read `"robloxCreator"` from `work/pipeline.config.json`: exactly one of `{"userId": "<number>"}` or `{"groupId": "<number>"}`, never both. `setup.py --creator` writes it (and creates the config from the example on a fresh vault). The user id is the number in the Roblox profile URL (`roblox.com/users/<number>/profile`), the group id the number in the group URL.
- **API key** (question 8): never ask for it in chat. Show the user where to put it: the file named by `robloxApiKeyFile` in `work/pipeline.config.json`.
- **Types not shipped yet** (question 9): only `animal` and `prop` ship now. Name the others as "coming later" when you ask; if the user picks one anyway, `vault_profile.py` keeps it as `wantedPacks` and says so; tell the user it comes with a later version: after a vault update `python3 _tools/vault_profile.py --upgrade` enables the ones that ship now.

## Guidance level
- `steps` (beginner, some): in every later stage, show the exact sentence to say next, from [[First asset – step by step]].
- `short` (experienced): give only the next command or decision.

## Closing
1. Run `python3 _tools/vault_profile.py --check` (expect `0 problem(s)`), `python3 _tools/index.py` and `python3 _tools/index.py --check`.
2. Summarise the profile in 5 lines.
3. End with: "Řekni: **Pojďme udělat moje první zvíře**" (in the user's language).

To change one answer later the user says "change my setup": ask only that question again.
