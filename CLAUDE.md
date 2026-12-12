# Asset Creator vault: read me first

1. Read `AGENTS.md` (hard rules), then `work/profile.json`.
2. **No `work/profile.json`?** This is the first run: follow `00 Start/Interview.md` before anything else.
   **An old layout** (`assets/` or `biomes/` at the root)? Run `python3 _tools/migrate.py` (dry run) and ask the user.
3. Run `python3 _tools/vault_profile.py --upgrade` (enables packs that shipped since), then read `ROUTER.md`
   (missing in a fresh copy: run `python3 _tools/index.py`), the newest note in `work/journal/` and
   `work/handoff.md` if it exists.
4. Answer in the user's language. Follow the profile: `guidance` (steps = give the exact next sentence), `autonomy`,
   `agents` (models and how many builders at once), `gpt.mode`, `roblox.sync`.

## Making an asset (any type)
- **Type = pack, look = style.** `packs/<type>/pack.json` holds the type's hubs, templates, gate, rubrics and the
  programs it needs; `core/styles/<style>/style.json` holds the LOOK block, keywords, build route and budgets.
  Only packs enabled in the profile are indexed and searchable. `python3 _tools/packs.py` lists packs, styles
  and problems. The style is chosen per asset in its brief, not in the profile.
- **The path:** brief → GPT sheet → the user approves sheet + size → one builder → gate → three blind raters →
  export → install. Step-by-step tables: `00 Start/First asset – step by step.md`.
  1. Read the pack's hubs (`Common mistakes`, `Checklist`) and the style hub `Start – <Style> style`.
  2. Brief → `work/assets/<type>/<slug>/brief.md`, then
     `python3 tools/sheets/build_prompt.py <type> <style> <brief>`: fill the `<<slots>>` it lists, then
     `generate_sheets.py --template <the pack's blank template>` (manual `gpt.mode`: hand the prompt to the user).
  3. Builder from `_templates/Builder dispatch.md` with the pack's `builderBrief`; raters from
     `_templates/Rater dispatch.md` (animals: `make_review_pack.py`, other types: `make_asset_review.py`).
  4. **Done** = the pack's `gate` prints its `gateOk` line (animals `FINISH OK`) and the blind median ≥ its `bar`
     (8.5). Still below after 2 fix rounds: the user decides; the score is logged either way.

## Session rules
- **Context over ~70 %:** write `work/handoff.md` (Done / Decided / Next / Files), then continue in a new session.
  Every time, in every session.
- **Search, don't read:** `python3 _tools/find.py "<task>"` (3 best notes, tl;dr), then
  `python3 _tools/find.py --read "<note>" "<heading>"`. Never read whole notes or the whole vault.
- **References come from GPT:** every concept / reference sheet is made with GPT (Codex CLI, or by hand in ChatGPT
  when `gpt.mode` is manual) from the asset type's sheet prompt template plus the user's references. No other image
  tool unless the user asks.
- **Write it down at once:** decisions → `work/Decisions.md`; at the end a `work/journal/` note, then
  `python3 _tools/index.py` and `python3 _tools/index.py --check`.
- **Before you publish, upload or delete:** the hard rules in `AGENTS.md` apply at every autonomy level.
