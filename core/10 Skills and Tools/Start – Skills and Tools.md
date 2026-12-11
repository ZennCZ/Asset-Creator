---
tags: [hub, setup, skills, mcp, blender, codex, rojo, superpowers]
stage: 10 Skills and Tools
summary: Where to get every skill, MCP server and program the pipeline needs, which versions were tested, and how _tools/setup.py checks them.
updated: 2026-12-11
---
# Start – Skills and Tools

> [!tldr]
> `python3 _tools/setup.py` checks everything below and prints `OK`, `FIX` (a command Claude runs after you agree), `YOU` (a step only you can do), `OPT` (needed later) or `FAIL`. This hub says where each piece comes from and which version was tested. Tested on macOS [Measured]; Windows and Linux are [Unverified].

## Inputs → Outputs
| Piece | Version tested | Where from | Needed for |
|---|---|---|---|
| Python | 3.10+ | python.org or your package manager | every tool |
| Pillow | current | `python3 -m pip install pillow` (setup prints the exact command) | images, atlases |
| uv | current | brew, winget or the official installer | running the tests (`uv run --with pytest`) |
| ffmpeg | current | brew / winget / apt | clip preview videos |
| zstd | current | brew / winget / apt | privacy scan of `.blend` exports |
| Blender | 5.2.3 | blender.org (5.2 LTS); setup writes its path to `pipeline.config.json` | building, icons, previews, exports (headless) |
| ChatGPT (image generation) | a plan with image generation | chatgpt.com or the app | concept sheets, drawn by hand, see [[Start – References and Sheets]] |
| Codex CLI (optional) | current | `npm install -g @openai/codex`, then `codex login` | automates the sheet prompt, see [[Codex CLI]] |
| Claude Code + superpowers | current | `/plugin marketplace add obra/superpowers-marketplace`, `/plugin install superpowers@superpowers-marketplace` | brainstorming, plans, subagents |
| Rojo | 7.7 | rojo.space (install guide), plus its Studio plugin | step 09 |
| Roblox Studio + Studio MCP | current | Roblox; enable the Studio MCP server and add it to Claude Code | step 09 |
| Blender MCP | optional | the Blender MCP add-on and its server | looking around a `.blend` interactively |
| Open Cloud API key | Assets read + write | create.roblox.com → Credentials; save to the key file named in `pipeline.config.json` | uploads (step 09) |

**Skills (superpowers)**
- `superpowers:brainstorming`: shape an idea with the user, one question at a time (biomes, characters).
- `superpowers:writing-plans`: turn an approved design into a step-by-step plan.
- `superpowers:subagent-driven-development`: run a plan task by task with fresh subagents and reviews.
- `superpowers:systematic-debugging`, `superpowers:verification-before-completion`: when something breaks, and before saying "done".

Ask for one by name ("use the superpowers:brainstorming skill").

**Methods referenced, not shipped:** the VFX house rules follow the `fwjelaa-vfx` method by fwjelaa (see [[Start – VFX]] and `CREDITS.md`). The grading rubrics are shipped in `third_party/quality-score/` under their own CC BY 4.0 licence.

### Luau check hook
After every Write or Edit of a `.luau` file (and `.lua` in a Roblox project), Claude Code runs the fwjelaa check from `_tools/hooks/fwjelaa/` (wired in `.claude/settings.json`; used with the author's permission, see `CREDITS.md`). It flags well-known Roblox mistakes: deprecated `wait`/`spawn`/`delay`, unvalidated remote arguments, DataStore calls without `pcall`, unsafe `ProcessReceipt`, `while true` loops with no yield, connections made in loops, client-set currency. Claude gets each finding with a fix hint and fixes it in the same turn. The notes it names (`fwjelaa vault/...`) are in the fwjelaa vault, an optional separate install; the hook works without them. Turn it off with `FWJELAA_HOOK=off` in the environment (for example in `.claude/settings.local.json` under `"env"`).

### Code map (maintainers)
To change the vault's own code, map and query it with graphify instead of reading file after file: [[Code map]].

## Commands
```bash
python3 _tools/setup.py            # the report; creates pipeline.config.json and work/assets/ledger.json
python3 _tools/setup.py --smoke    # also builds the Meganeura archetype without renders and runs every test
uv run --no-project --with pytest --with pillow --with numpy python -m pytest tools _tools/tests -q -p no:cacheprovider
```
In a fresh copy, tell Claude: "Set up this vault". It runs `setup.py`, asks before every install, and shows you the `YOU` lines word for word.

## Example images
None: setup is text. `setup.py` prints one line per piece, e.g. `OK   Blender: 5.2.3 at <path>, saved to pipeline.config.json`.

## Common mistakes
- **An older Blender found first.** Set `"blender"` in `pipeline.config.json` (or `$BLENDER`) to the 5.2 executable.
- **Codex hangs** in a script (Codex is optional; sheets can be made in ChatGPT): see [[Codex CLI]] (stdin must be closed).
- **`pip install --user` refused** on a Homebrew Python ("externally managed"): use the exact command `setup.py` prints.
- **Rojo plugin missing in Studio** after installing it while Studio was open: restart Studio, then Plugins → Rojo → Connect [Measured].
- **The key in a log.** Never print or paste the Open Cloud key; the tools only check that the file exists.

## Checklist
- [ ] `python3 _tools/setup.py` shows only `OK` and `OPT` lines
- [ ] `python3 _tools/setup.py --smoke` ends with `ALL OK`
- [ ] superpowers installed (a new Claude Code session after the install)
- [ ] For step 09: Rojo 7.7, Studio MCP, the key file and `"robloxCreator"` in `work/pipeline.config.json` (`python3 _tools/setup.py --creator userId=<number>`)
