#!/usr/bin/env python3
"""Particle textures for biome pack effects, drawn with Pillow (no AI).

    python3 tools/fx/make_fx_textures.py [out_dir]     # default work/assets/fx/textures

petal.png  - a soft teardrop petal: white tip fading to light grey at the base, soft 2 px edge
flower.png - a five-petal blossom with a brighter centre
White / grey on transparent, 128 x 128: ParticleEmitter.Color tints them (fwjelaa-vfx: textures stay greyscale).
Supersampled 4x and reduced, so edges are soft and the output is the same on every run.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
WORK = CFG.WORK
SIZE, SS = 128, 4


def _petal_mask(draw: ImageDraw.ImageDraw, cx: float, cy: float, length: float, width: float, angle: float, fill: int):
    """teardrop: round head at the tip, narrowing to the base at (cx, cy)"""
    pts = []
    for i in range(64):
        t = i / 63
        r = math.sin(math.pi * t) ** 0.8 * width * (0.35 + 0.65 * t)
        pts.append((t * length, r))
    pts += [(x, -y) for x, y in reversed(pts)]
    ca, sa = math.cos(angle), math.sin(angle)
    draw.polygon([(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts], fill=fill)


def petal() -> Image.Image:
    n = SIZE * SS
    alpha = Image.new("L", (n, n), 0)
    _petal_mask(ImageDraw.Draw(alpha), n * 0.14, n * 0.5, n * 0.74, n * 0.26, 0.0, 255)
    alpha = alpha.filter(ImageFilter.GaussianBlur(SS * 1.5))
    shade = Image.new("L", (n, n), 0)
    sd = ImageDraw.Draw(shade)
    for x in range(n):                                   # base light grey (200) -> tip white (255)
        sd.line([(x, 0), (x, n)], fill=int(200 + 55 * min(1.0, max(0.0, (x - n * 0.14) / (n * 0.74)))))
    rgb = Image.merge("RGB", (shade, shade, shade))
    img = Image.merge("RGBA", (*rgb.split(), alpha))
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def flower() -> Image.Image:
    n = SIZE * SS
    alpha = Image.new("L", (n, n), 0)
    shade = Image.new("L", (n, n), 0)
    da, ds = ImageDraw.Draw(alpha), ImageDraw.Draw(shade)
    c = n / 2
    for k in range(5):
        ang = -math.pi / 2 + k * 2 * math.pi / 5
        _petal_mask(da, c, c, n * 0.44, n * 0.17, ang, 255)
        _petal_mask(ds, c, c, n * 0.44, n * 0.17, ang, 215)
    r = n * 0.11
    da.ellipse([c - r, c - r, c + r, c + r], fill=255)
    ds.ellipse([c - r, c - r, c + r, c + r], fill=255)
    alpha = alpha.filter(ImageFilter.GaussianBlur(SS * 1.2))
    shade = shade.filter(ImageFilter.GaussianBlur(SS * 2))
    img = Image.merge("RGBA", (shade, shade, shade, alpha))
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def write_all(out_dir: Path) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for name, fn in (("petal", petal), ("flower", flower)):
        p = out_dir / f"{name}.png"
        fn().save(p, optimize=False)
        out.append(p)
    return out


if __name__ == "__main__":
    for p in write_all(Path(sys.argv[1]) if len(sys.argv) > 1 else WORK / "assets" / "fx" / "textures"):
        print(p)
