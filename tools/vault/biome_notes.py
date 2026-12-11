#!/usr/bin/env python3
"""Vault notes of a biome's animals: 20 Animals/<biome name>/<Name>.md, one biome note, one line in the hub.

    python3 tools/vault/biome_notes.py create <Biome>   # missing notes only; existing notes keep every edit
    python3 tools/vault/biome_notes.py ids <Biome>      # asset ids from work/assets/ledger.json into the notes

Character data (trait, story, signature, bones, size, neon, glass, fx) come from work/biomes/<Biome>/animals.json; the
palette, bone tree and poses come from the sheet prompt work/assets/sheets/<slug>/prompts/<NN>_<Id>.md (its PALETTE:,
BONE TREE: and POSES: lines, see _templates/Sheet prompt.md), so note and sheet cannot drift apart. A missing prompt
or line becomes "—". The biome note lists its animals between <!-- animals:start --> and <!-- animals:end -->, the hub
20 Animals/Start – Animals.md lists the biomes between <!-- biomes:start --> and <!-- biomes:end -->, and the asset
table of an animal note sits between <!-- assets:start --> and <!-- assets:end -->. The notes pass
python3 _tools/index.py --check (frontmatter, tl;dr, every note linked).
"""
from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
WORK = CFG.WORK
ANIMALS_DIR = "notes/animals"
STAGE = "20 Animals"
HUB = "Start – Animals"
CLIPS = [("Idle", "yes"), ("Walk", "yes"), ("Run", "yes"), ("Eat", "yes"), ("Celebrate", "no"), ("Spawn", "no")]


def today() -> str:
    return datetime.date.today().isoformat()


def load(biome: str, root: Path = WORK) -> tuple[dict, str]:
    """(animals.json data, sheet slug from pack.json or the biome id in lower case)."""
    folder = root / "biomes" / biome
    data = json.loads((folder / "animals.json").read_text(encoding="utf-8"))
    pack = folder / "pack.json"
    slug = json.loads(pack.read_text(encoding="utf-8")).get("slug") if pack.is_file() else None
    return data, slug or biome.lower()


def find_prompt(sheet_dir: Path, ident: str) -> Path | None:
    for p in sorted((sheet_dir / "prompts").glob("*.md")):
        head, _, tail = p.stem.partition("_")
        if (tail if head.isdigit() and tail else p.stem) == ident:
            return p
    return None


def prompt_line(text: str, key: str) -> str:
    for line in text.splitlines():
        if line.startswith(key + ":"):
            return line[len(key) + 1:].strip()
    return ""


def palette_rows(line: str) -> str:
    colours = re.findall(r"(#[0-9A-Fa-f]{6})\s+([^,]+)", line)
    return "\n".join(f"| {name.strip()} | `{code.upper()}` |" for code, name in colours) or "| — | — |"


def one_line(value) -> str:
    return " ".join(str(value).split())


def note_text(data: dict, a: dict, slug: str, root: Path = WORK) -> str:
    sheet_dir = root / "assets" / "sheets" / slug
    prompt = find_prompt(sheet_dir, a["id"])
    text = prompt.read_text(encoding="utf-8") if prompt else ""
    prompt_rel = "work/" + prompt.relative_to(root).as_posix() if prompt else f"work/assets/sheets/{slug}/prompts/<NN>_{a['id']}.md (missing)"
    tree = prompt_line(text, "BONE TREE") or "—"
    poses = prompt_line(text, "POSES") or "—"
    fx = ", ".join(f"`{f['name']}` ({f['kind']}, {f['part']})" for f in a.get("fx", [])) or "—"
    neon = ", ".join(f"`{n}`" for n in a.get("neon", [])) or "—"
    glass = ", ".join(f"`{g}`" for g in a.get("glass", [])) or "—"
    clips = "\n".join(f"| {c} | {loop} | `anims/{a['id']}_{c}.rbxmx` | |" for c, loop in CLIPS)
    biome_name = data["biomeName"]
    return f"""---
tags: [animal, {data['biome']}]
stage: {STAGE}
summary: {one_line(a['rarity'])} {one_line(a['rig'])} of {biome_name}, {one_line(a['trait'])}.
updated: {today()}
id: {a['id']}
rarity: {a['rarity']}
size: {a['size']}
rig: {a['rig']}
state: sheet
model_asset:
icon_asset:
---
# {a['name']}

> [!tldr]
> **{one_line(a['name'])}**, the {one_line(a['rarity'])} of [[{biome_name}]]. Nature: {one_line(a['trait'])}. {one_line(a['story'])}

## Character
- **Nature:** {a['trait']}
- **Story:** {a['story']}
- **Signature detail:** {a.get('signature') or '—'}

## Sheet
- Sheet: `work/assets/sheets/{slug}/{a['id']}.png` (sheet {a.get('sheet', '—')}), prompt `{prompt_rel}`.
- Bone tree: {tree}
- Poses: {poses}

| Colour | Hex |
|---|---|
{palette_rows(prompt_line(text, "PALETTE"))}

## Build
- **Bones:** {", ".join(a['bones'])}
- **Size:** {a['size']} studs · **Neon:** {neon} · **Glass:** {glass}
- **Effects:** {fx}

| Step | Review median | Rounds | Minutes |
|---|---|---|---|
| Model | | | |
| Animation | | | |
| VFX | | | |

| Clip | Loops | File | Note |
|---|---|---|---|
{clips}

## Roblox
<!-- assets:start -->
Nothing uploaded yet (upload only after the user confirmed the Restricted setting).
<!-- assets:end -->

## Checklist
- [x] Character: nature, story, signature detail
- [ ] Sheet and size approved by the user
- [ ] `tools/anim/finish.py` prints `FINISH OK`
- [ ] Blind median ≥ 8.5 for model and animation
- [ ] Exports verified
- [ ] Uploaded (Restricted), installed and walking in Studio

Back to [[{biome_name}]] · [[{HUB}]]
"""


def animal_rows(data: dict) -> str:
    rows = ["| Animal | Rarity | Rig | Size | Nature |", "|---|---|---|---|---|"]
    rows += [f"| [[{a['name']}]] | {a['rarity']} | {a['rig']} | {a['size']} | {a['trait']} |" for a in data["animals"]]
    return "\n".join(rows)


def biome_note_text(data: dict) -> str:
    name = data["biomeName"]
    return f"""---
tags: [biome, {data['biome']}]
stage: {STAGE}
summary: The animals of the {name} biome with rarity, rig, size and nature.
updated: {today()}
---
# {name}

> [!tldr]
> The {len(data['animals'])} animals of {name} (biome {data.get('biomeIndex', '—')}, world {data.get('world', '—')}). Data: `work/biomes/{data['biome']}/animals.json`. The table is rewritten by `tools/vault/biome_notes.py create {data['biome']}`; write your own notes outside it.

<!-- animals:start -->
{animal_rows(data)}
<!-- animals:end -->

Back to [[{HUB}]]
"""


def replace_block(text: str, tag: str, body: str) -> str:
    pattern = re.compile(rf"<!-- {tag}:start -->.*?<!-- {tag}:end -->", re.S)
    if not pattern.search(text):
        raise SystemExit(f"no <!-- {tag}:start --> ... <!-- {tag}:end --> block")
    return pattern.sub(lambda _m: f"<!-- {tag}:start -->\n{body}\n<!-- {tag}:end -->", text, count=1)


def hub_lines(text: str) -> list[str]:
    m = re.search(r"<!-- biomes:start -->\n?(.*?)<!-- biomes:end -->", text, re.S)
    if not m:
        raise SystemExit(f"{HUB}.md has no <!-- biomes:start --> ... <!-- biomes:end --> block")
    return [ln for ln in m.group(1).splitlines() if ln.strip()]


def create(biome: str, root: Path = WORK) -> list[str]:
    data, slug = load(biome, root)
    folder = root / ANIMALS_DIR / data["biomeName"]
    folder.mkdir(parents=True, exist_ok=True)
    done = []
    for a in data["animals"]:
        path = folder / f"{a['name']}.md"
        if path.exists():
            done.append(f"exists  {path.relative_to(root).as_posix()}")
            continue
        path.write_text(note_text(data, a, slug, root), encoding="utf-8", newline="\n")
        done.append(f"created {path.relative_to(root).as_posix()}")
    biome_note = folder / f"{data['biomeName']}.md"
    if biome_note.exists():
        text = replace_block(biome_note.read_text(encoding="utf-8"), "animals", animal_rows(data))
        biome_note.write_text(text, encoding="utf-8", newline="\n")
        done.append(f"updated {biome_note.relative_to(root).as_posix()}")
    else:
        biome_note.write_text(biome_note_text(data), encoding="utf-8", newline="\n")
        done.append(f"created {biome_note.relative_to(root).as_posix()}")
    hub = root / ANIMALS_DIR / f"{HUB}.md"
    text = hub.read_text(encoding="utf-8")
    lines = hub_lines(text)
    entry = f"- [[{data['biomeName']}]] ({len(data['animals'])} animals)"
    if not any(f"[[{data['biomeName']}]]" in ln for ln in lines):
        hub.write_text(replace_block(text, "biomes", "\n".join(lines + [entry])), encoding="utf-8", newline="\n")
        done.append(f"linked  {hub.relative_to(root).as_posix()}")
    return done


def ids(biome: str, root: Path = WORK) -> list[str]:
    data, _ = load(biome, root)
    ledger = json.loads((root / "assets" / "ledger.json").read_text(encoding="utf-8"))
    done = []
    for a in data["animals"]:
        path = root / ANIMALS_DIR / data["biomeName"] / f"{a['name']}.md"
        prefix = f"animals/{a['id']}/"
        rows = [(k[len(prefix):], v) for k, v in sorted(ledger.items()) if k.startswith(prefix)]
        if not rows or not path.exists():
            done.append(f"skipped {a['id']} ({'no uploads' if not rows else 'no note'})")
            continue
        table = ["| What | Type | Asset id | Image id |", "|---|---|---|---|"]
        table += [f"| {name} | {v.get('type', '—')} | {v.get('assetId', '—')} | {v.get('imageId', '—')} |" for name, v in rows]
        body = "Source: `work/assets/ledger.json` (Restricted).\n\n" + "\n".join(table)
        text = replace_block(path.read_text(encoding="utf-8"), "assets", body)
        model = ledger.get(prefix + "model", {}).get("assetId", "")
        icon = ledger.get(prefix + "icon", {}).get("imageId", "")
        text = re.sub(r"^model_asset:.*$", f"model_asset: {model}", text, count=1, flags=re.M)
        text = re.sub(r"^icon_asset:.*$", f"icon_asset: {icon}", text, count=1, flags=re.M)
        text = re.sub(r"^state:.*$", f"state: uploaded ({today()})", text, count=1, flags=re.M)
        text = re.sub(r"^updated:.*$", f"updated: {today()}", text, count=1, flags=re.M)
        path.write_text(text, encoding="utf-8", newline="\n")
        done.append(f"ids     {path.relative_to(root).as_posix()} ({len(rows)})")
    return done


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or args[0] not in ("create", "ids"):
        print(__doc__)
        return 2
    if args[0] == "ids" and not (WORK / "assets" / "ledger.json").is_file():
        print("no ledger at work/assets/ledger.json", file=sys.stderr)
        return 1
    for line in {"create": create, "ids": ids}[args[0]](args[1]):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
