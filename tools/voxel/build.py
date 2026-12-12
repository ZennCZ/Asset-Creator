#!/usr/bin/env python3
"""Voxel builder: spec.json -> FBX + atlas + rig.json + review sheet.

    python3 tools/voxel/build.py work/assets/animals/<Id>/spec.json [--no-renders] [--no-blender]

Steps:
  1. voxlib (system python3 + Pillow): voxels, greedy meshing, AO atlas, rig.json, gate numbers
  2. Blender 5.2 headless (tools/voxel/blender_build.py): objects, FBX export, review renders, .blend
     Props (spec "kind": "prop"): tools/voxel/blender_prop.py instead (objects per atlas page,
     model.blend + model.fbx, asset.json fields; see voxlib's docstring).
  3. review sheet (Pillow): front | side | back | 3/4 | stress | atlas + stats  ->  <out>/review.png
Outputs go to the spec's folder: <Id>.fbx, atlas.png, rig.json, mesh.json, renders/, review.png, <Id>.blend
(+ face_<Name>.png / face_<Name>_keep.png per face expression when the spec has "expressions").
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voxlib  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402

BLENDER = CFG.blender()
HERE = Path(__file__).resolve().parent


def font(size: int):
    return CFG.font(size)


def review_sheet(out: Path, rig: dict, issues: list[str], sheet_ref: Path | None):
    names = ["front", "side", "back", "threequarter", "stress", "stress_side"]
    tiles = []
    for n in names:
        p = out / "renders" / f"{n}.png"
        if p.exists():
            im = Image.open(p).convert("RGBA")
            bg = Image.new("RGBA", im.size, (52, 92, 170, 255))
            bg.alpha_composite(im)
            tiles.append((n, bg.resize((420, 420), Image.NEAREST)))
    atlas = Image.open(out / "atlas.png").convert("RGBA")
    scale = max(1, 420 // max(atlas.size))
    atlas_tile = Image.new("RGBA", (420, 420), (30, 30, 40, 255))
    a2 = atlas.resize((atlas.width * scale, atlas.height * scale), Image.NEAREST)
    a2.thumbnail((420, 420), Image.NEAREST)
    atlas_tile.alpha_composite(a2, (0, 0))
    tiles.append(("atlas", atlas_tile))
    cols = 4
    rows = (len(tiles) + cols - 1) // cols
    W, H = cols * 430 + 10, rows * 460 + 150
    sheet = Image.new("RGBA", (W, H), (22, 15, 43, 255))
    d = ImageDraw.Draw(sheet)
    d.text((14, 10), f"{rig['id']} — voxel build review", font=font(30), fill=(255, 255, 255))
    pages = rig.get("atlases")
    atlas_txt = (f"atlas {rig['atlas']['width']}x{rig['atlas']['height']}" if not pages
                 else "atlas pages " + " + ".join(f"{p['width']}x{p['height']}" for p in pages))
    stats = (f"tris {rig['tris']}  ·  parts {len(rig['parts'])}  ·  {atlas_txt}"
             f"  ·  size (studs) {' x '.join(f'{v:.2f}' for v in rig['root']['size'])}")
    d.text((14, 50), stats, font=font(20), fill=(214, 208, 245))
    d.text((14, 80), "GATE: " + ("PASS" if not issues else "; ".join(issues)), font=font(20),
           fill=(123, 245, 166) if not issues else (255, 143, 168))
    for idx, (n, im) in enumerate(tiles):
        x = 10 + (idx % cols) * 430
        y = 130 + (idx // cols) * 460
        sheet.alpha_composite(im, (x, y))
        d.text((x + 6, y + 424), n, font=font(20), fill=(255, 255, 255))
    sheet.convert("RGB").save(out / "review.png")
    if sheet_ref and sheet_ref.exists():
        ref = Image.open(sheet_ref).convert("RGB")
        ref.thumbnail((W, 900))
        combo = Image.new("RGB", (W, sheet.height + ref.height + 10), (22, 15, 43))
        combo.paste(sheet.convert("RGB"), (0, 0))
        combo.paste(ref, (0, sheet.height + 10))
        combo.save(out / "review_vs_sheet.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--no-renders", action="store_true")
    ap.add_argument("--no-blender", action="store_true")
    args = ap.parse_args()
    spec_path = Path(args.spec).resolve()
    out = spec_path.parent
    res = voxlib.write_outputs(spec_path, out)
    rig, issues = res["rig"], res["issues"]
    summary = {"id": rig["id"], "tris": rig["tris"], "parts": len(rig["parts"]),
               "atlas": [rig["atlas"]["width"], rig["atlas"]["height"]], "pages": len(rig.get("atlases") or [None]),
               "issues": issues}
    if rig.get("expressions"):  # face expressions (optional): face_<Name>.png next to the atlas pages
        summary["expressions"] = rig["expressions"]["names"]
    prop = rig.get("kind") == "prop"
    if prop:
        summary["kind"] = "prop"
        summary["pixelsPerCell"] = rig["atlas"]["pixelsPerCell"]
        summary["objects"] = [o["name"] for o in rig["objects"]]
    print(json.dumps(summary))
    if prop:
        print(f"PIXELS_PER_CELL {rig['atlas']['pixelsPerCell']} (props try 12 -> 8 so every page fits 1024)")
    for w in res.get("warnings", []):
        print(w)
    if args.no_blender:
        return
    script = "blender_prop.py" if prop else "blender_build.py"
    cmd = [BLENDER, "-b", "--factory-startup", "-P", str(HERE / script), "--", str(out)]
    if args.no_renders:
        cmd.append("--no-renders")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    ok = "BUILD_OK" in proc.stdout
    if not ok:
        print(proc.stdout[-3000:])
        print(proc.stderr[-3000:])
        sys.exit("Blender step failed")
    if not args.no_renders:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        ref = spec.get("sheet")
        review_sheet(out, rig, issues, (out / ref) if ref else None)
        print("REVIEW", out / "review.png")
    print("FBX", out / ("model.fbx" if prop else f"{rig['id']}.fbx"))


if __name__ == "__main__":
    main()
