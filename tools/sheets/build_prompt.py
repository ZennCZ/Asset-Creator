#!/usr/bin/env python3
"""Assemble a GPT sheet prompt: the pack's sheet template + the style's LOOK block + game-industry keywords.

    python3 tools/sheets/build_prompt.py <type> <style> work/assets/<type>/<slug>/brief.md [--out FILE]

Writes <asset>/prompts/01_<slug>.md and <asset>/asset.json ({"pack", "style", "slug"}), then lists the <<slots>>
still to fill from the brief (Claude fills them before the sheet is generated).
The brief must sit in work/assets/<type>/<slug>/; --out must lie inside that folder.
A style whose build route has no runner yet (packs.NO_RUNNER, e.g. lowpoly / pbr props = ai-3d-tool) exits 2
with one line and writes nothing.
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

FULL_LINE_COMMENT = re.compile(r"^[ \t]*<!--.*?-->[ \t]*(?:\n|\Z)", re.S | re.M)  # the whole line goes
COMMENT = re.compile(r"[ \t]*<!--.*?-->", re.S)                                   # inline: the newline stays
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
    text = (root / pack["sheetPrompt"]).read_text(encoding="utf-8")
    text = COMMENT.sub("", FULL_LINE_COMMENT.sub("", text))
    text = (text.replace("<<LOOK>>", style["look"])
                .replace("<<KEYWORDS>>", ", ".join(keywords(style, terms)))
                .replace("<<BRIEF>>", brief.strip()))
    return text, sorted(set(SLOT.findall(text)))


def asset_folder(root: Path, pid: str, brief: Path) -> Path:
    """The brief's folder; it must be root/work/assets/<type>/<slug>/ (writes stay inside it)."""
    asset = brief.resolve().parent
    if asset.parent != (root / "work" / "assets" / pid).resolve():
        raise SystemExit(f"{brief}: the brief must sit in work/assets/{pid}/<slug>/brief.md")
    return asset


def out_file(asset: Path, out: Path | None) -> Path:
    if out is None:
        return asset / "prompts" / f"01_{asset.name}.md"
    res = out.resolve()
    if asset not in res.parents:
        raise SystemExit(f"--out {out}: must lie inside the asset folder {asset}")
    return res


def read_meta(meta_file: Path) -> dict:
    if not meta_file.is_file():
        return {}
    try:
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"{meta_file}: not valid JSON ({e}); fix or remove asset.json") from None
    if not isinstance(meta, dict):
        raise SystemExit(f"{meta_file}: must be a JSON object; fix or remove asset.json")
    return meta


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
    route = (style.get("build") or {}).get(args.type)
    if route in PK.NO_RUNNER:
        print(f"style {style['id']} builds {args.type}s with an AI 3D tool (Tripo / Meshy), not connected yet; "
              "use style voxel", file=sys.stderr)
        return 2
    asset = asset_folder(root, args.type, args.brief)
    out = out_file(asset, args.out)
    meta_file = asset / "asset.json"
    old = read_meta(meta_file)
    terms = PK.glossary_terms(root, dict(pack, _folder=root / "packs" / args.type))
    text, left = assemble(root, pack, style, args.brief.read_text(encoding="utf-8"), terms)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    meta = {**old, "pack": args.type, "style": style["id"], "slug": asset.name}  # keeps the builder's keys
    meta_file.write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    print(out)
    if left:
        print("still to fill: " + ", ".join(left))
    return 0


if __name__ == "__main__":
    sys.exit(main())
