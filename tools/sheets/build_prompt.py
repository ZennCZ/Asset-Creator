#!/usr/bin/env python3
"""Assemble a GPT sheet prompt: the pack's sheet template + the style's LOOK block + game-industry keywords.

    python3 tools/sheets/build_prompt.py <type> <style> work/assets/<type>/<slug>/brief.md [--out FILE]

Writes <asset>/prompts/01_<slug>.md and <asset>/asset.json ({"pack", "style", "slug"}), then lists the <<slots>>
still to fill from the brief (Claude fills them before the sheet is generated).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "_tools"))
import packs as PK  # noqa: E402

COMMENT = re.compile(r"<!--.*?-->\s*", re.S)
SLOT = re.compile(r"<<[^<>]+>>")
TOP_TERMS = 12


def _pack(root: Path, pid: str) -> dict:
    packs = PK.load_packs(root)
    if pid not in packs:
        raise SystemExit(f"unknown type {pid}; packs: {', '.join(sorted(packs))}")
    return packs[pid]


def _style(root: Path, sid: str) -> dict:
    styles = PK.load_styles(root)
    if sid not in styles:
        raise SystemExit(f"unknown style {sid}; styles: {', '.join(sorted(styles))}")
    return styles[sid]


def keywords(style: dict, terms: list[str]) -> list[str]:
    out, seen = [], set()
    for k in list(style["keywords"]) + list(terms[:TOP_TERMS]):
        if k.lower() not in seen:
            seen.add(k.lower())
            out.append(k)
    return out


def assemble(root: Path, pack: dict, style: dict, brief: str, terms: list[str]) -> tuple[str, list[str]]:
    text = COMMENT.sub("", (root / pack["sheetPrompt"]).read_text(encoding="utf-8"))
    text = (text.replace("<<LOOK>>", style["look"])
                .replace("<<KEYWORDS>>", ", ".join(keywords(style, terms)))
                .replace("<<BRIEF>>", brief.strip()))
    return text, sorted(set(SLOT.findall(text)))


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    ap = argparse.ArgumentParser(description="Assemble the GPT sheet prompt of one asset.")
    ap.add_argument("type")
    ap.add_argument("style")
    ap.add_argument("brief", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    pack, style = _pack(root, args.type), _style(root, args.style)
    if style["id"] not in pack["styles"]:
        raise SystemExit(f"{args.type} does not offer style {style['id']}; offered: {', '.join(pack['styles'])}")
    asset = args.brief.resolve().parent
    terms = PK.glossary_terms(root, dict(pack, _folder=root / "packs" / args.type))
    text, left = assemble(root, pack, style, args.brief.read_text(encoding="utf-8"), terms)
    out = args.out or asset / "prompts" / f"01_{asset.name}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    meta_file = asset / "asset.json"
    old = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.is_file() else {}
    meta = {**old, "pack": args.type, "style": style["id"], "slug": asset.name}  # keeps the builder's keys
    meta_file.write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    print(out)
    if left:
        print("still to fill: " + ", ".join(left))
    return 0


if __name__ == "__main__":
    sys.exit(main())
