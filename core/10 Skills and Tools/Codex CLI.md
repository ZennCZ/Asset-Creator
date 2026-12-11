---
tags: [codex, sheets, images, stdin, hangs, setup]
stage: 10 Skills and Tools
summary: Install Codex CLI, sign in with ChatGPT, and run it without hangs or swapped images (stdin, -i order, parallel runs).
updated: 2026-12-01
---
# Codex CLI

> [!tldr]
> **Optional.** The default for concept sheets is drawing them by hand in ChatGPT ([[Start – References and Sheets]]); Codex CLI only automates the same prompt, with its built-in image tool on your ChatGPT subscription. That tool was unreliable [Measured 2026-12-01]: see the first symptom below. Codex hangs when its stdin stays open: always close it (`< /dev/null`). Put the prompt before the `-i` images, because `-i` takes several values and swallows a trailing prompt. `tools/sheets/` handles both and also picks the right image when several runs work at once.

## Install and sign in
```bash
npm install -g @openai/codex
codex login            # signs in with your ChatGPT account (opens a browser)
codex login status     # setup.py checks this, with stdin closed
```

## Symptom: "the built-in image generator is unavailable"
[Measured 2026-12-01] Codex 0.153.4 ran twice with that message and `generate_sheets.py` printed "FAILED (no image in own run)". Fix: make the sheet by hand in ChatGPT ([[Start – References and Sheets]]).

## Run it by hand
```bash
codex exec --skip-git-repo-check -s workspace-write -C "<folder>" "<prompt>" -i a.png -i b.png < /dev/null
codex exec --skip-git-repo-check -s workspace-write -C "<folder>" -i a.png -i b.png -- "<prompt>" < /dev/null
```
- **Hangs on "Reading additional input from stdin…":** Codex reads stdin until EOF. `< /dev/null` (or `stdin=DEVNULL` in Python) fixes it [Measured].
- **"No prompt provided via stdin":** the prompt came after `-i` and was taken as an image path. Prompt first, or `--` before it [Measured].
- **Parallel runs swap images:** every run saves into `~/.codex/generated_images/<session id>/`, and a run that takes "the newest file" may grab another run's picture. `tools/sheets/codex_image.py` reads its own session id from the log and copies only that folder's image [Measured].
- The prompt must tell Codex to save the PNG in its working folder under the expected name; `_templates/Sheet prompt.md` does.

## Optional: automate sheets (step 02)
```bash
python3 tools/sheets/generate_sheets.py "work/assets/sheets/<slug>" <Id> --refs "<style reference.png>"
```
It attaches `_attachments/sheet-template.png` first, closes stdin, times out after 15 minutes and copies the image from the run's own session folder. Logs: `work/assets/sheets/<slug>/logs/<Id>.log`.

Back to [[Start – Skills and Tools]] · [[Start – References and Sheets]].
