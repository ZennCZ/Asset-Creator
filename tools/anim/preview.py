#!/usr/bin/env python3
"""Clip review: renders every clip of an animal (anims.py) as a frame strip PNG + mp4 for human review.

    python3 tools/anim/preview.py work/assets/animals/<Id> [--fps 12]

Needs <Id>.blend from tools/voxel/build.py. Outputs <animal_dir>/anims/preview/<Clip>_strip.png and <Clip>.mp4.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import config as CFG  # noqa: E402

BLENDER = CFG.blender()
sys.path.insert(0, str(HERE))


def load_clips(animal_dir: Path):
    spec = importlib.util.spec_from_file_location("anims", animal_dir / "anims.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.clips(animal_dir / "rig.json")


def strip(frames_dir: Path, clip_name: str, fps: int, out: Path):
    font = CFG.font(16)
    rows = []
    for view in ("tq", "side"):
        files = sorted(frames_dir.glob(f"f_{view}_*.png"))
        rows.append(files)
    n = len(rows[0])
    cols = min(n, 10)
    step = max(1, n // cols)
    picks = list(range(0, n, step))[:cols]
    tile = 180
    W, H = cols * tile, 2 * tile + 36
    sheet = Image.new("RGB", (W, H), (22, 15, 43))
    d = ImageDraw.Draw(sheet)
    d.text((8, 8), f"{clip_name} — {n} frames @ {fps} fps", font=font, fill=(255, 255, 255))
    for r, files in enumerate(rows):
        for c, i in enumerate(picks):
            im = Image.open(files[i]).convert("RGBA")
            bg = Image.new("RGBA", im.size, (52, 92, 170, 255))
            bg.alpha_composite(im)
            sheet.paste(bg.convert("RGB").resize((tile, tile)), (c * tile, 36 + r * tile))
            d.text((c * tile + 4, 36 + r * tile + 2), f"{i / fps:.2f}s", font=font, fill=(255, 255, 255))
    sheet.save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("animal_dir")
    ap.add_argument("--fps", type=int, default=12)
    args = ap.parse_args()
    d = Path(args.animal_dir).resolve()
    rig = json.loads((d / "rig.json").read_text(encoding="utf-8"))
    blend = d / f"{rig['id']}.blend"
    prev = d / "anims" / "preview"
    prev.mkdir(parents=True, exist_ok=True)
    for clip in load_clips(d):
        frames = prev / f"_frames_{clip.name}"
        if frames.exists():
            shutil.rmtree(frames)
        clip_json = prev / f"{clip.name}.json"
        clip_json.write_text(json.dumps({"name": clip.name, "keyframes": clip.keyframes}), encoding="utf-8")
        proc = subprocess.run([BLENDER, "-b", str(blend), "-P", str(HERE / "blender_preview.py"), "--",
                               str(d), str(clip_json), str(frames), str(args.fps)], capture_output=True, text=True)
        if "PREVIEW_OK" not in proc.stdout:
            print(proc.stdout[-2500:], proc.stderr[-2500:])
            sys.exit(f"preview failed for {clip.name}")
        strip(frames, clip.name, args.fps, prev / f"{clip.name}_strip.png")
        mp4 = prev / f"{clip.name}.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(args.fps), "-i",
                        str(frames / "f_tq_%03d.png"), "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p",
                        str(mp4)], check=True)
        print(json.dumps({"clip": clip.name, "strip": str(prev / f"{clip.name}_strip.png"), "mp4": str(mp4)}))


if __name__ == "__main__":
    main()
