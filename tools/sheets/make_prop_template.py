#!/usr/bin/env python3
"""Write the blank prop concept-sheet template PNG (grid paper, panels, 5-stud figure).

    python3 tools/sheets/make_prop_template.py [out.png]   # default packs/prop/_templates/sheet-template.png
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_sheet_template as MT  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "packs" / "prop" / "_templates" / "sheet-template.png"
W, H = MT.W, MT.H
# name -> (x0, y0, x1, y1); never overlapping, inside the canvas
PANELS = {
    "HEADER": (24, 20, 1512, 92),
    "ORTHOGRAPHIC TURNAROUND": (24, 116, 1032, 520),
    "3/4 HERO": (1048, 116, 1512, 520),
    "TOP VIEW": (24, 544, 400, 1004),
    "MATERIALS AND PALETTE": (416, 544, 776, 1004),
    "PIVOT AND COLLISION": (792, 544, 1112, 1004),
    "DETAIL CALL-OUTS": (1128, 544, 1512, 760),
    "SCALE": (1128, 784, 1512, 1004),
}
VIEWS = ("FRONT", "SIDE", "BACK")


def render() -> Image.Image:
    im = Image.new("RGB", (W, H), MT.PAPER)
    d = ImageDraw.Draw(im)
    MT._grid(d)
    for name, box in PANELS.items():
        if name != "HEADER":
            MT._panel(d, box, name)
    x0, y0, x1, y1 = PANELS["HEADER"]
    d.rectangle((x0, y0, x1, y1), outline=MT.INK, width=3)
    d.rectangle((x0, y0, x0 + 300, y1), fill=MT.ACCENT)
    d.text((x0 + 16, y0 + 22), "PROP SHEET", fill=MT.PAPER, font=MT.CFG.font(22))
    for k, field in enumerate(("NAME", "STYLE", "SIZE (STUDS)", "COLLISION")):
        d.text((x0 + 330 + k * 300, y0 + 26), f"{field}:", fill=MT.INK, font=MT.CFG.font(16))
    tx0, ty0, tx1, ty1 = PANELS["ORTHOGRAPHIC TURNAROUND"]
    third = (tx1 - tx0) // 3
    for k, view in enumerate(VIEWS):
        d.text((tx0 + k * third + 12, ty1 - 26), view, fill=MT.SOFT, font=MT.CFG.font(15))
        if k:
            MT._dashed(d, tx0 + k * third, ty0 + 8, ty1 - 8)
    sx0, sy0, sx1, sy1 = PANELS["SCALE"]
    ground = sy1 - 30
    d.line([(sx0 + 10, ground), (sx1 - 10, ground)], fill=MT.INK, width=2)
    MT._figure(d, sx0 + 50, ground, 100)
    d.text((sx0 + 10, ground + 6), "5 STUDS", fill=MT.INK, font=MT.CFG.font(13))
    return im


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Write the blank prop sheet template PNG.")
    ap.add_argument("out", nargs="?", type=Path, default=OUT)
    out = ap.parse_args(argv).out
    out.parent.mkdir(parents=True, exist_ok=True)
    render().save(out, format="PNG", optimize=True)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
