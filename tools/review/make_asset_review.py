#!/usr/bin/env python3
"""Review pack for a non-animal asset (prop, map, effect...): prompt.md + pack.json in <asset>/review/round<N>/.

    python3 tools/review/make_asset_review.py work/assets/prop/<slug> --round 1 --kinds model

Needs <asset>/gate.json with "ok": true (the pack's gate passed) and the evidence images in <asset>/renders/.
The prompt tells the raters that gate.json "measured" holds the budget facts (tris vs class/style budget, size,
collision, materials, textures, and for voxel props objects / pages / glass / neon / light) and that a single
asset's "kit" is the style addendum + the style budgets.
It stays blind: only gate.json, renders/*.png, the rubrics and the style addendum are named.
The main session sends prompt.md unchanged to 3 Sonnet reviewers in one message; then
python3 tools/review/review_median.py <asset> --round 1 decides, as for animals.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_review_pack as MR  # noqa: E402
import review_median as rm  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "_tools"))
import packs as PK  # noqa: E402


META_KEYS = ("pack", "style", "slug")


def addendum(style: str) -> str:
    styles = PK.load_styles(ROOT)
    if style not in styles:
        raise SystemExit(f"asset.json: unknown style {style}; styles: {', '.join(sorted(styles))}")
    return styles[style]["rubricAddendum"]


def read_meta(asset: Path) -> dict:
    f = asset / "asset.json"
    try:
        meta = json.loads(f.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"{f}: missing; build_prompt.py writes it") from None
    except json.JSONDecodeError as e:
        raise SystemExit(f"{f}: not valid JSON ({e})") from None
    if not isinstance(meta, dict) or any(not isinstance(meta.get(k), str) or not meta[k] for k in META_KEYS):
        raise SystemExit(f"{f}: needs the text keys {', '.join(META_KEYS)}")
    return meta


def write_pack(asset: Path, n, kinds: list[str]) -> Path:
    asset = Path(asset).resolve()
    gate = asset / "gate.json"
    if not gate.is_file() or json.loads(gate.read_text(encoding="utf-8")).get("ok") is not True:
        raise SystemExit(f"{gate}: missing or not ok; run the pack's gate first")
    bad = [k for k in kinds if k not in rm.KINDS]
    if bad or not kinds:
        raise SystemExit(f"kinds {kinds}: known {', '.join(rm.KINDS)}")
    meta = read_meta(asset)
    style_addendum = addendum(meta["style"])
    evidence = sorted((asset / "renders").glob("*.png"))
    if not evidence:
        raise SystemExit(f"{asset / 'renders'}: no evidence images (*.png); render them first")
    out = rm.round_dir(asset, n)
    out.mkdir(parents=True, exist_ok=True)
    rubrics = "\n".join(f"- `{MR.rubric_path(k)}`" for k in kinds)
    files = "\n".join(f"- `{p}`" for p in [gate, *evidence])
    strip = ("The `*_silhouette_<view>.png` renders show front, side and three-quarter; `*_silhouettes_64.png` shows "
             "all three at 64 px tall: use it for silhouette-at-64-px.\n"
             if any(p.name.endswith("_silhouettes_64.png") for p in evidence) else "")
    voxel = ("The class targets in gate.json are the voxel style's (greedy-meshed cubes; painted detail costs no "
             "tris): judge V7 against them,\nnot against low-poly numbers.\n" if meta["style"] == "voxel" else "")
    text = f"""You are blind reviewer r<k> (k is given in the task message) of the {meta['pack']} `{meta['slug']}`
(style {meta['style']}). You did not make this asset. Judge only the evidence against the rubric; never guess intent.
Project root: `{ROOT}/` (quote paths). Read the rubrics:
{rubrics}
- `{style_addendum}` (style addendum: read it with the rubric)

Score ONLY from this evidence (open the images; do not open any other file, edit nothing else):
{files}
`gate.json` holds the hard gates, already passed, and (props) under `"measured"` the measured values: tris against the
class target and ceiling (classTarget, classCeiling) and the style budget (styleTrisBudget), size in studs
(sizeStuds, dims, sizeWanted), collision, materials, textures (count, textureSizes, styleTextures,
styleTextureSize), for pbr maps, and for voxel props objects (one MeshPart each), pages (opaque atlas pages),
glass (transparency, lightness, saturation of the glass cells), neon and light. Use them for the budget criteria
(tris vs class target, texture budget); the renders already show glass at its transparency and neon lit.
A single asset has no separate kit file: its "kit" is the style addendum plus the style budgets in gate.json.
Judge "matches kit" (texel, bevel and palette) against those, not against a missing kit reference.
{voxel}{strip}Do not open the asset's brief.md, prompts/, asset.json or any other file in its folder.

Give every criterion of every rubric 0, 1 or 2, with one line of evidence per criterion.
Write your answer as JSON to `{out}/r<k>.json` (only that file), exactly this shape: replace every 0 by your
score as a JSON number 0, 1 or 2 (not a string), keep every criterion, one note per criterion:
```json
{json.dumps(MR.schema(kinds), indent=1)}
```
Then reply with the file path and your totals (10 x sum(w * p / 2) / sum(w), to 0.1, never rounded up) per rubric.
The files of the other reviewers are round{rm.round_name(n)}/r<k>.json too: do not read them.
"""
    (out / "prompt.md").write_text(text, encoding="utf-8")
    (out / "pack.json").write_text(json.dumps({"kinds": kinds, "asset": meta}, indent=1), encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Write the blind review pack of one non-animal asset.")
    ap.add_argument("asset", type=Path)
    ap.add_argument("--round", required=True)
    ap.add_argument("--kinds", default="model")
    args = ap.parse_args(argv)
    print(write_pack(args.asset, args.round, MR.parse_kinds(args.kinds)) / "prompt.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
