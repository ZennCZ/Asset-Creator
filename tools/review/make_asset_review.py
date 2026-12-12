#!/usr/bin/env python3
"""Review pack for a non-animal asset (prop, map, effect...): prompt.md + pack.json in <asset>/review/round<N>/.

    python3 tools/review/make_asset_review.py work/assets/prop/<slug> --round 1 --kinds model

Needs <asset>/gate.json with "ok": true (the pack's gate passed) and the evidence images in <asset>/renders/.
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


def addendum(style: str) -> str:
    return PK.load_styles(ROOT)[style]["rubricAddendum"]


def write_pack(asset: Path, n, kinds: list[str]) -> Path:
    asset = Path(asset)
    gate = asset / "gate.json"
    if not gate.is_file() or json.loads(gate.read_text(encoding="utf-8")).get("ok") is not True:
        raise SystemExit(f"{gate}: missing or not ok; run the pack's gate first")
    bad = [k for k in kinds if k not in rm.KINDS]
    if bad or not kinds:
        raise SystemExit(f"kinds {kinds}: known {', '.join(rm.KINDS)}")
    meta = json.loads((asset / "asset.json").read_text(encoding="utf-8"))
    out = rm.round_dir(asset, n)
    out.mkdir(parents=True, exist_ok=True)
    evidence = sorted(p.relative_to(asset).as_posix() for p in (asset / "renders").glob("*.png"))
    rubrics = "\n".join(f"- `{MR.rubric_path(k)}`" for k in kinds)
    text = f"""# Blind review: {meta['slug']} ({meta['pack']}, style {meta['style']})

You did not make this asset. Judge only the evidence against the rubric; never guess intent.
Asset folder: `{asset}` (quote paths). Read the rubrics:
{rubrics}
- `{addendum(meta['style'])}` (style addendum: read it with the rubric)

Evidence: `gate.json` (hard gates, already passed) and the images:
{chr(10).join(f'- `{e}`' for e in evidence)}

Write your answer as JSON to `review/round{rm.round_name(n)}/r<k>.json` (k = your reviewer number), exactly this shape,
each criterion 0, 1 or 2:
```json
{json.dumps(MR.schema(kinds), indent=1)}
```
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
