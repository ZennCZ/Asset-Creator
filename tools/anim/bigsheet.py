#!/usr/bin/env python3
"""Big review sheets of an animal's clips for blind reviewers (biome packs 2026-11-23).

    python3 tools/anim/bigsheet.py "work/assets/animals/<Id>"            # all clips
    python3 tools/anim/bigsheet.py "work/assets/animals/<Id>" Walk Run   # only these

Reads the frames tools/anim/preview.py already rendered (anims/preview/_frames_<Id>_<Clip>/f_{tq,side}_NNN.png,
360 px) and writes anims/preview/<Id>_<Clip>_big.png: a three-quarter row and a side row of 6 evenly spaced frames
at full size (360 px), with the time of each frame. Run preview.py first; nothing is rendered here.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

COLS = 6
BG = (52, 92, 170, 255)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402


def sheet(frames_dir: Path, title: str, out: Path) -> bool:
    rows = [sorted(frames_dir.glob(f"f_{view}_*.png")) for view in ("tq", "side")]
    if not rows[0] or len(rows[0]) != len(rows[1]):
        return False
    n = len(rows[0])
    picks = [round(i * n / COLS) for i in range(COLS)] if n >= COLS else list(range(n))
    tile = Image.open(rows[0][0]).size[0]
    font = CFG.font(22)
    W, H = len(picks) * tile, 2 * tile + 44
    img = Image.new("RGB", (W, H), (22, 15, 43))
    d = ImageDraw.Draw(img)
    d.text((10, 10), f"{title}  ({n} frames, top: three-quarter, bottom: side)", font=font, fill=(255, 255, 255))
    for r, files in enumerate(rows):
        for c, i in enumerate(picks):
            im = Image.open(files[i]).convert("RGBA")
            bg = Image.new("RGBA", im.size, BG)
            bg.alpha_composite(im)
            img.paste(bg.convert("RGB"), (c * tile, 44 + r * tile))
            d.text((c * tile + 6, 44 + r * tile + 4), f"{i / n:.0%}", font=font, fill=(255, 255, 255))
    img.save(out)
    return True


def main() -> None:
    animal = Path(sys.argv[1])
    only = set(sys.argv[2:])
    prev = animal / "anims" / "preview"
    aid = animal.name
    done = []
    for fd in sorted(prev.glob(f"_frames_{aid}_*")):
        clip = fd.name[len(f"_frames_{aid}_"):]
        if only and clip not in only:
            continue
        out = prev / f"{aid}_{clip}_big.png"
        if sheet(fd, f"{aid}_{clip}", out):
            done.append(out.name)
    print("bigsheets:", ", ".join(done) if done else "none (run tools/anim/preview.py first)")


if __name__ == "__main__":
    main()
