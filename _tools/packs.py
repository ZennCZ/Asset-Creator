#!/usr/bin/env python3
"""Asset-type packs (packs/<id>/pack.json) and styles (core/styles/<id>/style.json): load and validate.

    python3 _tools/packs.py      # list packs and styles, then the problems; exit 1 when there are any
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK_KEYS = ("id", "title", "shipped", "hubs", "styles", "inputs", "sheetPrompt", "builderBrief", "glossary",
             "gate", "gateOk", "rubrics", "bar", "tools", "kit", "requires", "exports")
STYLE_KEYS = ("id", "title", "look", "keywords", "build", "budgets", "rubricAddendum")
INPUTS = ("text", "picture")
PROGRAMS = ("blender", "node", "codex", "rojo", "studio-mcp", "ffmpeg")
# build routes a style may name in "build" (null = the style does not offer that type)
ROUTES = ("voxel-builder", "ai-3d-tool", "sculta-blender", "blender-pbr", "mapkit-stylised", "mapkit-realistic")
NO_RUNNER = ("ai-3d-tool",)  # known routes whose tool is not connected yet: build_prompt.py refuses them
MIN_TERMS = 15
TERM_RE = re.compile(r"^###\s+(.+?)\s*$")
TYPES = {**dict.fromkeys(("hubs", "styles", "inputs", "rubrics", "tools", "kit", "requires", "exports", "keywords"),
                         "strs"),
         **dict.fromkeys(("id", "title", "sheetPrompt", "builderBrief", "glossary", "gate", "gateOk",
                          "rubricAddendum", "look"), "str"),
         "build": "dict", "budgets": "dict", "bar": "num", "shipped": "bool"}
TYPE_OK = {"strs": lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v),
           "str": lambda v: isinstance(v, str), "dict": lambda v: isinstance(v, dict),
           "num": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
           "bool": lambda v: isinstance(v, bool)}
TYPE_TEXT = {"strs": "a list of strings", "str": "a string", "dict": "an object", "num": "a number",
             "bool": "true or false"}


def _type_problems(rel: str, data: dict, keys: tuple[str, ...]) -> list[str]:
    return [f"{rel}: {k} must be {TYPE_TEXT[TYPES[k]]}" for k in keys if not TYPE_OK[TYPES[k]](data[k])]


def _inside(path: str) -> bool:
    p = Path(path)
    return bool(path) and not p.is_absolute() and ".." not in p.parts and not re.match(r"^[A-Za-z]:|^[\\/]", path)


def _read(path: Path, root: Path) -> tuple[dict | None, str | None]:
    rel = path.relative_to(root).as_posix()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        return None, f"{rel}: not valid JSON: {err}"
    if not isinstance(data, dict):
        return None, f"{rel}: not a JSON object"
    return data, None


def _load(root: Path, pattern: str) -> tuple[dict[str, dict], list[str]]:
    out, probs = {}, []
    for path in sorted(root.glob(pattern)):
        data, err = _read(path, root)
        if err:
            probs.append(err)
            continue
        data["_folder"] = path.parent
        out[path.parent.name] = data
    return out, probs


def load_packs(root: Path = ROOT) -> dict[str, dict]:
    return _load(root, "packs/*/pack.json")[0]


def load_styles(root: Path = ROOT) -> dict[str, dict]:
    return _load(root, "core/styles/*/style.json")[0]


def _note_titles(folder: Path) -> set[str]:
    return {p.stem for p in folder.rglob("*.md") if "_templates" not in p.parts}


def _glossary_note(pack: dict) -> Path | None:
    for p in pack["_folder"].rglob("*.md"):
        if p.stem == pack.get("glossary") and "_templates" not in p.parts:
            return p
    return None


def glossary_terms(root: Path, pack: dict) -> list[str]:
    """The '### term' headings of the pack's Glossary note, in order."""
    note = _glossary_note(pack)
    if note is None:
        return []
    return [m.group(1) for line in note.read_text(encoding="utf-8").splitlines() if (m := TERM_RE.match(line))]


def shipped(root: Path = ROOT) -> tuple[str, ...]:
    return tuple(sorted(pid for pid, p in load_packs(root).items() if p.get("shipped") is True))


def _pack_problems(root: Path, pid: str, p: dict, styles: dict) -> list[str]:
    rel = f"packs/{pid}/pack.json"
    probs = [f"{rel}: missing '{k}'" for k in PACK_KEYS if k not in p]
    probs = probs or _type_problems(rel, p, PACK_KEYS)
    if probs:
        return probs
    if p["id"] != pid:
        probs.append(f"{rel}: id '{p['id']}' does not match its folder '{pid}'")
    titles = _note_titles(p["_folder"])
    probs += [f"{rel}: hub [[{h}]] is not a note of the pack" for h in p["hubs"] if h not in titles]
    if p["glossary"] not in titles:
        probs.append(f"{rel}: glossary [[{p['glossary']}]] is not a note of the pack")
    probs += [f"{rel}: style {s} is not in core/styles/" for s in p["styles"] if s not in styles]
    probs += [f"{rel}: input {i} is not one of {', '.join(INPUTS)}" for i in p["inputs"] if i not in INPUTS]
    probs += [f"{rel}: requires {r} is not one of {', '.join(PROGRAMS)}" for r in p["requires"] if r not in PROGRAMS]
    for key in ("sheetPrompt", "builderBrief"):
        path = root / p[key]
        if not _inside(p[key]):
            probs.append(f"{rel}: {key} {p[key]} must be a path inside the vault")
        elif not path.is_file():
            probs.append(f"{rel}: {key} {p[key]} does not exist")
        elif "<<KEYWORDS>>" not in path.read_text(encoding="utf-8"):
            probs.append(f"{p[key]}: no <<KEYWORDS>> slot")
    for key in ("rubrics", "tools", "kit"):
        probs += [f"{rel}: {key} {x} must be a path inside the vault" for x in p[key] if not _inside(x)]
        probs += [f"{rel}: {key} path {x} does not exist" for x in p[key] if _inside(x) and not (root / x).exists()]
    if p["shipped"] is True and len(terms := glossary_terms(root, p)) < MIN_TERMS:
        probs.append(f"packs/{pid}: shipped, but {p['glossary']} has {len(terms)} terms (min {MIN_TERMS})")
    return probs


def _style_problems(root: Path, sid: str, s: dict) -> list[str]:
    rel = f"core/styles/{sid}/style.json"
    probs = [f"{rel}: missing '{k}'" for k in STYLE_KEYS if k not in s]
    probs = probs or _type_problems(rel, s, STYLE_KEYS)
    if probs:
        return probs
    if s["id"] != sid:
        probs.append(f"{rel}: id '{s['id']}' does not match its folder '{sid}'")
    if not s["keywords"]:
        probs.append(f"{rel}: keywords is empty")
    if not _inside(s["rubricAddendum"]):
        probs.append(f"{rel}: rubricAddendum {s['rubricAddendum']} must be a path inside the vault")
    elif not (root / s["rubricAddendum"]).is_file():
        probs.append(f"{rel}: rubricAddendum {s['rubricAddendum']} does not exist")
    for kind, route in s["build"].items():
        if route is not None and route not in ROUTES:
            probs.append(f"{rel}: build.{kind} {route} is not a known route ({', '.join(ROUTES)})")
    return probs


def problems(root: Path = ROOT) -> list[str]:
    packs, probs = _load(root, "packs/*/pack.json")
    styles, sprobs = _load(root, "core/styles/*/style.json")
    probs += sprobs
    for sid, s in styles.items():
        probs += _style_problems(root, sid, s)
    for pid, p in packs.items():
        probs += _pack_problems(root, pid, p, styles)
    return probs


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    packs, styles = load_packs(root), load_styles(root)
    for pid, p in packs.items():
        print(f"pack  {pid:8} {'shipped' if p.get('shipped') is True else 'not shipped':12} {p.get('title', '')}")
    for sid, s in styles.items():
        print(f"style {sid:8} {s.get('title', '')}")
    probs = problems(root)
    for line in probs:
        print(line)
    print(f"{len(probs)} problem(s)")
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
