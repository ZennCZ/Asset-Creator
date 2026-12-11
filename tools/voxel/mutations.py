#!/usr/bin/env python3
"""Mutation atlas variants from an animal's atlas pages, keeping the baked AO / shading.

    python3 tools/voxel/mutations.py work/assets/animals/<Id> [--world Spectral]
        -> atlas_Golden.png, atlas_Crystal.png, atlas_Tint.png (+ atlas_Fossil.png when atlas_skin.png exists)
           (+ atlas_Spectral.png with --world Spectral). An animal with atlas pages (rig.json "atlases", spec
           "maxAtlas") gets one file per page: atlas_Golden.png, atlas_Golden_p2.png, ...

Each pixel's luminance is mapped onto a 3-stop ramp (shadow / base / light), so voxel AO and cell edges survive.
The brightness normalisation (85th percentile) is taken over ALL pages together, so a colour looks the same on
every page. Rainbow is done at runtime (hue cycling over the Tint atlas), not as a texture.
Fossil (a stone-skin mutation, 2026-11-15): the skin texels (atlas_skin, spec "fossilSkin") go onto a warm stone
ramp, every other texel (horns, claws, teeth, plates, plants, crystals) onto a pale bone ramp; the keep texels
(eyes, glowing accents) stay. The game draws it on Slate.
Spectral (a ghost mutation, 2026-11-23): a pale ghost ramp; VoxelAnimalKit v1.1 draws it see-through with
sparkles. World mutations are only written when asked for, so older animals keep exactly their files.
Face expressions (optional, 2026-12-02; rig.json "expressions"): every non-default expression texture face_<Name>.png
gets face_<Name>_<Variant>.png for Golden, Crystal, Fossil (when the skin masks exist) and the --world variants, with
the same ramps and the SAME brightness normalisation as the pages (taken over the pages only, never the face files).
No Tint face: Rainbow shows the default face.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voxlib import face_name, page_name  # noqa: E402

RAMPS = {
    "Golden": [(96, 58, 8), (226, 166, 34), (255, 240, 160)],
    "Crystal": [(40, 92, 150), (120, 205, 245), (235, 252, 255)],
}
WORLD_RAMPS = {
    "Spectral": [(36, 44, 96), (120, 226, 228), (240, 255, 252)],
}
# stone darker than it looks right in a render: in game the daylight on Slate brightens it ~1.5x and the hide
# must stay clearly darker than the bone (2026-11-15, first in-game check: stone and bone blended)
FOSSIL_STONE = [(38, 35, 32), (98, 92, 84), (150, 143, 130)]
FOSSIL_BONE = [(150, 136, 110), (232, 222, 198), (255, 251, 238)]


def ramp(stops, t: float):
    t = max(0.0, min(1.0, t))
    if t < 0.5:
        a, b, u = stops[0], stops[1], t / 0.5
    else:
        a, b, u = stops[1], stops[2], (t - 0.5) / 0.5
    return tuple(round(a[i] + (b[i] - a[i]) * u) for i in range(3))


def pages_of(d: Path) -> list[int]:
    """Atlas page numbers of the animal in d: rig.json "atlases" (1 page without it or without rig.json)."""
    rig_path = d / "rig.json"
    count = 1
    if rig_path.exists():
        rig = json.loads(rig_path.read_text(encoding="utf-8"))
        count = len(rig.get("atlases") or [None])
    return list(range(1, count + 1))


def faces_of(d: Path) -> list[str]:
    """Non-default face expressions of the animal in d (rig.json "expressions"); [] without them."""
    rig_path = d / "rig.json"
    if not rig_path.exists():
        return []
    e = json.loads(rig_path.read_text(encoding="utf-8")).get("expressions")
    return [n for n in e["names"] if n != e["default"]] if e else []


def _face(d: Path, name: str, variant: str, mode: str):
    """face_<Name>[_<variant>].png written by voxlib (build.py); FileNotFoundError when missing."""
    p = d / face_name(name, variant)
    if not p.exists():
        raise FileNotFoundError(f"{d}: {p.name} is missing (rig.json lists the expression {name}; rebuild the animal "
                                "with tools/voxel/build.py)")
    return Image.open(p).convert(mode)


def _load(d: Path, base: str, page: int, mode: str):
    p = d / page_name(base, page)
    return Image.open(p).convert(mode) if p.exists() else None


def _pixels(im):
    """All pixel tuples of im, row by row. Image.getdata() is deprecated since Pillow 12.1 (removed in 14);
    its replacement get_flattened_data() gives the same tuples. Older Pillow only has getdata()."""
    return im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata()


def _p85(images) -> float:
    lums = sorted((0.299 * r + 0.587 * g + 0.114 * b) / 255.0
                  for im in images for (r, g, b, a) in _pixels(im) if a > 0)
    return lums[int(len(lums) * 0.85)] if lums else 1.0


def _ramp_image(im, keep_im, gain: float, stops):
    """Every texel's luminance onto the ramp, in place; keep texels (eyes etc.) stay. Without a keep mask
    near-black stays."""
    px = im.load()
    keep = keep_im.load() if keep_im is not None else None
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            if keep is not None:
                if keep[x, y] > 0:
                    continue  # eyes keep their colour
            elif (0.299 * r + 0.587 * g + 0.114 * b) < 0.2 * 255:
                continue
            lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
            t = min(1.0, lum * gain) ** 0.9
            px[x, y] = (*ramp(stops, t), a)


def make_variant(d: Path, pages: list[int], name: str, stops, faces: list[str] = ()) -> list[Path]:
    ims = [Image.open(d / page_name("atlas", k)).convert("RGBA") for k in pages]
    # normalise per animal: the bright end of the fur (85th percentile) lands just above the base stop,
    # so pale animals still read as rich gold / ice instead of washing out to the light stop
    gain = 0.66 / max(_p85(ims), 0.05)
    outs = []
    for k, im in zip(pages, ims):
        keep_im = _load(d, "atlas_keep", k, "L")  # atlas_keep from voxlib (eyes etc.); without it near-black stays
        _ramp_image(im, keep_im, gain, stops)
        out = d / page_name(f"atlas_{name}", k)
        im.save(out)
        outs.append(out)
    for face in faces:  # the gain of the pages: a face looks like its page in every expression
        im = _face(d, face, "", "RGBA")
        _ramp_image(im, _face(d, face, "keep", "L"), gain, stops)
        out = d / face_name(face, name)
        im.save(out)
        outs.append(out)
    return outs


def make_fossil(d: Path, pages: list[int], faces: list[str] = ()) -> list[Path]:
    """Stone skin + pale bone accessories. Each of the two groups is normalised on its own (85th percentile of
    its luminance lands above the base stop), so a black hide and a white hide both read as the same stone."""
    skins = [_load(d, "atlas_skin", k, "L") for k in pages]
    # voxlib writes a skin mask for EVERY page when the spec has "fossilSkin" (all black on a page without skin
    # texels) and removes them all when it has none, so a missing page mask means the files are out of step
    missing = [page_name("atlas_skin", k) for k, s in zip(pages, skins) if s is None]
    if missing:
        raise FileNotFoundError(f"{d}: Fossil needs the skin mask of every atlas page, missing {', '.join(missing)}"
                                " (rebuild the animal with tools/voxel/build.py)")
    ims = [Image.open(d / page_name("atlas", k)).convert("RGBA") for k in pages]
    keeps = [_load(d, "atlas_keep", k, "L") for k in pages]

    def lum(r, g, b):
        return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0

    groups = {True: [], False: []}
    for im, keep_im, skin_im in zip(ims, keeps, skins):
        px = im.load()
        keep = keep_im.load() if keep_im is not None else None
        skin = skin_im.load()
        for y in range(im.height):
            for x in range(im.width):
                r, g, b, a = px[x, y]
                if a == 0 or (keep is not None and keep[x, y] > 0):
                    continue
                groups[skin[x, y] > 0].append(lum(r, g, b))
    gain = {}
    for is_skin, lums in groups.items():
        lums.sort()
        p85 = lums[int(len(lums) * 0.85)] if lums else 1.0
        gain[is_skin] = (0.55 if is_skin else 0.7) / max(p85, 0.05)
    def stone(im, keep_im, skin_im):
        px = im.load()
        keep = keep_im.load() if keep_im is not None else None
        skin = skin_im.load()
        for y in range(im.height):
            for x in range(im.width):
                r, g, b, a = px[x, y]
                if a == 0 or (keep is not None and keep[x, y] > 0):
                    continue
                is_skin = skin[x, y] > 0
                t = min(1.0, lum(r, g, b) * gain[is_skin]) ** 0.9
                px[x, y] = (*ramp(FOSSIL_STONE if is_skin else FOSSIL_BONE, t), a)

    outs = []
    for k, im, keep_im, skin_im in zip(pages, ims, keeps, skins):
        stone(im, keep_im, skin_im)
        out = d / page_name("atlas_Fossil", k)
        im.save(out)
        outs.append(out)
    for face in faces:  # the gains of the pages; the face's own skin mask (lids may be fur in one expression only)
        im = _face(d, face, "", "RGBA")
        stone(im, _face(d, face, "keep", "L"), _face(d, face, "skin", "L"))
        out = d / face_name(face, "Fossil")
        im.save(out)
        outs.append(out)
    return outs


def make_tint(d: Path, pages: list[int]) -> list[Path]:
    """Black atlas whose alpha is the inverse brightness: on a MeshPart the part Color shows through the
    transparent texels, so Color * brightness = any tint with the voxel AO kept (Rainbow hue cycling)."""
    ims = [Image.open(d / page_name("atlas", k)).convert("RGBA") for k in pages]
    p85 = _p85(ims)
    outs = []
    for k, im in zip(pages, ims):
        px = im.load()
        for y in range(im.height):
            for x in range(im.width):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                lum = min(1.0, (0.299 * r + 0.587 * g + 0.114 * b) / 255.0 / max(p85, 0.05))
                px[x, y] = (0, 0, 0, round(255 * (1.0 - lum)))
        out = d / page_name("atlas_Tint", k)
        im.save(out)
        outs.append(out)
    return outs


def main():
    ap = argparse.ArgumentParser(description="mutation atlases of one animal")
    ap.add_argument("dir")
    ap.add_argument("--world", action="append", default=[], choices=sorted(WORLD_RAMPS))
    args = ap.parse_args()
    d = Path(args.dir)
    pages = pages_of(d)
    faces = faces_of(d)
    for name in RAMPS:
        for out in make_variant(d, pages, name, RAMPS[name], faces):
            print(out)
    for out in make_tint(d, pages):
        print(out)
    if (d / "atlas_skin.png").exists():
        for out in make_fossil(d, pages, faces):
            print(out)
    for name in args.world:
        for out in make_variant(d, pages, name, WORLD_RAMPS[name], faces):
            print(out)


if __name__ == "__main__":
    main()
