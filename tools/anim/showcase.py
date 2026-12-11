#!/usr/bin/env python3
"""Showcase video of one animal for Discord or social posts: its clips back to back with short crossfades, one
3/4 camera that follows the pose smoothly, a flat grey background, H.264 under a size limit (Discord without Nitro: 10 MB).

    python3 tools/anim/showcase.py "work/assets/animals/<Id>"
    python3 tools/anim/showcase.py "work/assets/animals/<Id>" --seq "Idle:4,Celebrate,Idle:1,Walk:2c,Run:3c,Idle:1.5"
    python3 tools/anim/showcase.py "work/assets/animals/<Id>" --out "<file>.mp4" --max-mb 9.5 --fps 60 --size 1920x1080

--seq: comma-separated segments. "Clip" plays the clip once, "Clip:4" plays 4 seconds (a loop wraps, a one-shot holds
its last pose), "Clip:2c" plays 2 cycles. Each segment fades in from the pose shown at its start over --fade seconds
(like the kit's crossfade). Needs <Id>.blend and rig.json from tools/voxel/build.py and anims.py with clips(); the
video shows the clips only (no particle effects: those are built by the Roblox installer).
Writes <animal>/showcase/<Id>_showcase.mp4 by default and prints one JSON line {"mp4", "seconds", "mb", "frames"}.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import config as CFG  # noqa: E402

sys.path.insert(0, str(HERE))
DEFAULT_SEQ = "Idle:4,Celebrate,Idle:1,Walk:2c,Run:3c,Idle:1.5"
LOOPS = {"Idle", "Walk", "Run", "Eat"}  # tools/anim/motion_limits.json "loop"


def parse_seq(text: str) -> list[tuple[str, str, float | None]]:
    """"Idle:4,Celebrate,Walk:2c" -> [("Idle", "s", 4.0), ("Celebrate", "once", None), ("Walk", "c", 2.0)]"""
    out = []
    for raw in text.split(","):
        item = raw.strip()
        if not item:
            continue
        name, _, amount = item.partition(":")
        if not amount:
            out.append((name, "once", None))
        elif amount.endswith("c"):
            out.append((name, "c", float(amount[:-1])))
        else:
            out.append((name, "s", float(amount)))
    if not out:
        raise ValueError("empty --seq")
    return out


def layout(seq, lengths: dict[str, float]) -> list[dict]:
    """Segments with start time and duration from the clip lengths; ValueError for an unknown clip"""
    t, segs = 0.0, []
    for name, mode, amount in seq:
        if name not in lengths:
            raise ValueError(f"clip {name} not in anims.py (have {', '.join(sorted(lengths))})")
        length = lengths[name]
        dur = length if mode == "once" else (amount * length if mode == "c" else amount)
        segs.append({"name": name, "start": round(t, 4), "dur": round(dur, 4), "length": length,
                     "loop": name in LOOPS})
        t += dur
    return segs


def video_kbps(seconds: float, max_mb: float, cap_kbps: int = 8000) -> int:
    """Video bitrate (kbit/s) so that the file stays under max_mb (3 % container overhead), at most cap_kbps"""
    budget = max_mb * 1024 * 1024 * 8 / 1000 * 0.97 / max(seconds, 0.1)
    return int(min(cap_kbps, budget))


def load_clips(animal: Path):
    spec = importlib.util.spec_from_file_location("anims", animal / "anims.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return {c.name.split("_")[-1]: c for c in mod.clips(animal / "rig.json")}


def encode(frames: Path, out: Path, fps: int, size: tuple[int, int], bg: str, kbps: int, work: Path) -> None:
    w, h = size
    src = ["-f", "lavfi", "-i", f"color=0x{bg}:size={w}x{h}:rate={fps}",
           "-framerate", str(fps), "-i", str(frames / "f_%04d.png"),
           "-filter_complex", "[0][1]overlay=shortest=1,format=yuv420p"]
    x264 = ["-c:v", "libx264", "-preset", "slow", "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.5)}k",
            "-bufsize", f"{kbps * 2}k", "-pix_fmt", "yuv420p", "-r", str(fps)]
    log = str(work / "x264pass")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *src, *x264, "-pass", "1", "-passlogfile", log,
                    "-an", "-f", "mp4", "/dev/null"], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *src, *x264, "-pass", "2", "-passlogfile", log,
                    "-an", "-movflags", "+faststart", str(out)], check=True)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="showcase video of one animal")
    ap.add_argument("animal")
    ap.add_argument("--seq", default=DEFAULT_SEQ)
    ap.add_argument("--out")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--bg", default="3F3F3F", help="background colour RRGGBB")
    ap.add_argument("--fade", type=float, default=0.3)
    ap.add_argument("--max-mb", type=float, default=9.5)
    ap.add_argument("--view", default="-0.70,-1.0,0.30", help="camera direction from the animal (Blender x,y,z)")
    ap.add_argument("--light", default="flat", choices=("flat", "studio", "shadows"),
                    help="flat = the baked atlas as it is (bright, like the game); studio / shadows = Workbench light")
    args = ap.parse_args(argv)

    animal = Path(args.animal).resolve()
    rig = json.loads((animal / "rig.json").read_text(encoding="utf-8"))
    aid = rig["id"]
    clips = load_clips(animal)
    segs = layout(parse_seq(args.seq), {n: max(k["time"] for k in c.keyframes) for n, c in clips.items()})
    for s in segs:
        s["keyframes"] = clips[s["name"]].keyframes
    total = segs[-1]["start"] + segs[-1]["dur"]
    w, h = (int(v) for v in args.size.lower().split("x"))
    work = CFG.scratch(f"showcase_{aid}")
    frames = work / "frames"
    if frames.exists():
        shutil.rmtree(frames)
    timeline = work / "timeline.json"
    timeline.write_text(json.dumps({"fps": args.fps, "size": [w, h], "fade": args.fade, "total": total,
                                    "view": [float(v) for v in args.view.split(",")], "light": args.light,
                                    "segments": segs}),
                        encoding="utf-8")
    proc = subprocess.run([CFG.blender(), "-b", "--factory-startup", "--python-exit-code", "1",
                           str(animal / f"{aid}.blend"), "-P", str(HERE / "blender_showcase.py"), "--",
                           str(animal), str(timeline), str(frames)], capture_output=True, text=True)
    if proc.returncode or "SHOWCASE_OK" not in proc.stdout:
        print(proc.stdout[-3000:], proc.stderr[-3000:])
        sys.exit("showcase render failed")
    out = Path(args.out).resolve() if args.out else animal / "showcase" / f"{aid}_showcase.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    kbps = video_kbps(total, args.max_mb)
    encode(frames, out, args.fps, (w, h), args.bg, kbps, work)
    mb = out.stat().st_size / 1024 / 1024
    if mb > args.max_mb:  # rare: x264 overshoot; one more pass at a lower rate
        encode(frames, out, args.fps, (w, h), args.bg, int(kbps * args.max_mb / mb * 0.95), work)
        mb = out.stat().st_size / 1024 / 1024
    print(json.dumps({"mp4": str(out), "seconds": round(total, 2), "mb": round(mb, 2),
                      "frames": len(list(frames.glob("f_*.png")))}))


if __name__ == "__main__":
    main()
