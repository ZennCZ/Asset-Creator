"""Draw the vault's blank concept-sheet template (Pillow only, no AI, the same pixels on every run of one machine).

    python3 tools/sheets/make_sheet_template.py                 # -> _attachments/sheet-template.png
    python3 tools/sheets/make_sheet_template.py <out.png>

Codex gets this PNG as image 1 and fills its panels (see _templates/Sheet prompt.md). Layout, 1536 x 1024 (a native
image size of the Codex image tool): a header strip with NAME / BIOME / RARITY / SIZE fields; a TURNAROUND band with
FRONT, SIDE and BACK on one ground line and a stud ruler; a 3/4 HERO panel; COMPONENTS (4 x 3 cells), MATERIAL COLORS
(8 swatch rows), ASSEMBLY KEY (a Root box to grow the bone tree from), POSES (4 cells), SCALE (a grey 5-stud figure)
and SIGNATURE DETAIL. Warm grid paper, dark ink, orange title tab.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "_attachments" / "sheet-template.png"
W, H = 1536, 1024
PAPER = (243, 239, 228)
GRID_FINE = (230, 224, 209)
GRID_BOLD = (216, 208, 188)
INK = (47, 59, 76)
SOFT = (138, 148, 163)
ACCENT = (217, 116, 58)
FIGURE = (150, 155, 162)

# name -> (x0, y0, x1, y1); the panels never overlap and stay inside the canvas
PANELS = {
    "HEADER": (24, 20, 1512, 92),
    "TURNAROUND": (24, 116, 1032, 520),
    "3/4 HERO": (1048, 116, 1512, 520),
    "COMPONENTS": (24, 544, 520, 1004),
    "MATERIAL COLORS": (536, 544, 776, 1004),
    "ASSEMBLY KEY": (792, 544, 1112, 1004),
    "POSES": (1128, 544, 1512, 760),
    "SCALE": (1128, 784, 1312, 1004),
    "SIGNATURE DETAIL": (1328, 784, 1512, 1004),
}
HEADER_FIELDS = ("NAME", "BIOME", "RARITY", "SIZE (STUDS)")
VIEWS = ("FRONT", "SIDE", "BACK")
POSES = ("IDLE", "WALK", "EAT", "CELEBRATE")
COMPONENT_GRID = (4, 3)
SWATCHES = 8


def layout() -> dict[str, tuple[int, int, int, int]]:
    return dict(PANELS)


def _grid(d: ImageDraw.ImageDraw) -> None:
    for x in range(0, W, 16):
        d.line([(x, 0), (x, H)], fill=GRID_BOLD if x % 64 == 0 else GRID_FINE)
    for y in range(0, H, 16):
        d.line([(0, y), (W, y)], fill=GRID_BOLD if y % 64 == 0 else GRID_FINE)


def _panel(d: ImageDraw.ImageDraw, box, title: str) -> None:
    x0, y0, x1, y1 = box
    d.rectangle(box, outline=INK, width=3)  # no fill: the grid paper shows through
    f = CFG.font(15)
    tw = int(d.textlength(title, font=f))
    d.rectangle((x0, y0 - 22, x0 + tw + 20, y0), fill=INK)
    d.text((x0 + 10, y0 - 19), title, fill=PAPER, font=f)


def _dashed(d: ImageDraw.ImageDraw, x: int, y0: int, y1: int) -> None:
    for y in range(y0, y1, 12):
        d.line([(x, y), (x, min(y + 6, y1))], fill=SOFT, width=2)


def _figure(d: ImageDraw.ImageDraw, cx: int, ground: int, height: int) -> None:
    """A blocky grey stand-in figure, `height` px tall (= 5 studs), feet on `ground`."""
    u = height / 10
    head = (cx - u, ground - height, cx + u, ground - height + 2 * u)
    body = (cx - 1.6 * u, ground - height + 2.2 * u, cx + 1.6 * u, ground - height + 6 * u)
    leg_l = (cx - 1.6 * u, ground - height + 6.1 * u, cx - 0.1 * u, ground)
    leg_r = (cx + 0.1 * u, ground - height + 6.1 * u, cx + 1.6 * u, ground)
    arm_l = (cx - 2.5 * u, ground - height + 2.2 * u, cx - 1.7 * u, ground - height + 5.6 * u)
    arm_r = (cx + 1.7 * u, ground - height + 2.2 * u, cx + 2.5 * u, ground - height + 5.6 * u)
    for part in (head, body, leg_l, leg_r, arm_l, arm_r):
        d.rectangle(tuple(round(v) for v in part), fill=FIGURE)


def render() -> Image.Image:
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    _grid(d)
    small, label, big = CFG.font(13), CFG.font(16), CFG.font(22)

    # header: orange title tab + four label fields
    x0, y0, x1, y1 = PANELS["HEADER"]
    d.rectangle((x0, y0, x1, y1), outline=INK, width=3)
    d.rectangle((x0, y0, x0 + 300, y1), fill=ACCENT)
    d.text((x0 + 18, y0 + 22), "VOXEL ANIMAL SHEET", fill=PAPER, font=big)
    fw = (x1 - x0 - 300) // len(HEADER_FIELDS)
    for i, field in enumerate(HEADER_FIELDS):
        fx = x0 + 300 + i * fw
        if i:
            d.line([(fx, y0 + 10), (fx, y1 - 10)], fill=SOFT, width=2)
        d.text((fx + 14, y0 + 10), field, fill=INK, font=small)
        d.line([(fx + 14, y1 - 18), (fx + fw - 14, y1 - 18)], fill=SOFT, width=1)

    for name in PANELS:
        if name != "HEADER":
            _panel(d, PANELS[name], name)

    # turnaround: three view slots on one ground line, stud ruler on the left
    x0, y0, x1, y1 = PANELS["TURNAROUND"]
    ground = y1 - 44
    d.line([(x0 + 60, ground), (x1 - 16, ground)], fill=INK, width=2)
    d.line([(x0 + 40, y0 + 24), (x0 + 40, ground)], fill=INK, width=2)
    for i, y in enumerate(range(ground, y0 + 23, -16)):
        d.line([(x0 + (30 if i % 4 == 0 else 35), y), (x0 + 40, y)], fill=INK, width=2)
    d.text((x0 + 8, y0 + 4), "STUDS", fill=INK, font=small)
    slot = (x1 - x0 - 60) // 3
    for i, view in enumerate(VIEWS):
        sx = x0 + 60 + i * slot
        if i:
            _dashed(d, sx, y0 + 16, ground)
        tw = d.textlength(view, font=label)
        d.text((sx + (slot - tw) / 2, ground + 12), view, fill=INK, font=label)

    # components: 4 x 3 cells with a bone label line
    x0, y0, x1, y1 = PANELS["COMPONENTS"]
    cols, rows = COMPONENT_GRID
    cw, ch = (x1 - x0 - 16) // cols, (y1 - y0 - 16) // rows
    for r in range(rows):
        for c in range(cols):
            bx, by = x0 + 8 + c * cw, y0 + 8 + r * ch
            d.rectangle((bx + 4, by + 4, bx + cw - 4, by + ch - 4), outline=SOFT, width=2)
            d.text((bx + 10, by + ch - 26), "bone:", fill=SOFT, font=small)

    # material colours: 8 swatch rows with a hex line
    x0, y0, x1, y1 = PANELS["MATERIAL COLORS"]
    rh = (y1 - y0 - 16) // SWATCHES
    for i in range(SWATCHES):
        ry = y0 + 8 + i * rh
        d.rectangle((x0 + 12, ry + 6, x0 + 12 + rh - 12, ry + rh - 6), outline=INK, width=2)
        d.text((x0 + rh + 8, ry + 8), "#", fill=SOFT, font=label)
        d.line([(x0 + rh + 24, ry + rh - 12), (x1 - 12, ry + rh - 12)], fill=SOFT, width=1)

    # assembly key: the Root box the bone tree grows from
    x0, y0, x1, y1 = PANELS["ASSEMBLY KEY"]
    cx = (x0 + x1) // 2
    d.rectangle((cx - 44, y0 + 20, cx + 44, y0 + 52), outline=INK, width=2)
    tw = d.textlength("ROOT", font=label)
    d.text((cx - tw / 2, y0 + 27), "ROOT", fill=INK, font=label)
    d.line([(cx, y0 + 52), (cx, y0 + 76)], fill=INK, width=2)

    # poses: four cells in a row
    x0, y0, x1, y1 = PANELS["POSES"]
    pw = (x1 - x0 - 16) // len(POSES)
    for i, pose in enumerate(POSES):
        px = x0 + 8 + i * pw
        d.rectangle((px + 3, y0 + 10, px + pw - 3, y1 - 34), outline=SOFT, width=2)
        tw = d.textlength(pose, font=small)
        d.text((px + (pw - tw) / 2, y1 - 28), pose, fill=INK, font=small)

    # scale: a grey 5-stud figure on a ground line with a 5-tick ruler
    x0, y0, x1, y1 = PANELS["SCALE"]
    ground = y1 - 30
    d.line([(x0 + 10, ground), (x1 - 10, ground)], fill=INK, width=2)
    _figure(d, x0 + 50, ground, 100)
    d.line([(x0 + 14, ground), (x0 + 14, ground - 100)], fill=INK, width=2)
    for k in range(6):
        d.line([(x0 + 10, ground - 20 * k), (x0 + 18, ground - 20 * k)], fill=INK, width=2)
    d.text((x0 + 10, ground + 6), "5 STUDS", fill=INK, font=small)
    return im


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the blank concept-sheet template PNG.")
    parser.add_argument("out", nargs="?", type=Path, default=OUT, help=f"output PNG (default {OUT})")
    out = parser.parse_args(argv).out
    out.parent.mkdir(parents=True, exist_ok=True)
    render().save(out, format="PNG", optimize=True)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
