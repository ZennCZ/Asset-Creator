# Asset Creator vault: read me first

1. Read `AGENTS.md` (hard rules), then `work/profile.json`.
2. **No `work/profile.json`?** This is the first run: follow `00 Start/Interview.md` before anything else.
   **An old layout** (`assets/` or `biomes/` at the root)? Run `python3 _tools/migrate.py` (dry run) and ask the user.
3. Run `python3 _tools/vault_profile.py --upgrade`, then `ROUTER.md` (missing in a fresh copy: run `python3 _tools/index.py`) and the newest note in `work/journal/`,
   and `work/handoff.md` if it exists.
4. Answer in the user's language. Follow the profile: `guidance` (steps = give the exact next sentence), `autonomy`,
   `agents` (models and how many builders at once), `gpt.mode`, `roblox.sync`.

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
