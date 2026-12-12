#!/usr/bin/env python3
"""Prop gate: runs the Blender checks on <asset>/model.blend and prints PROP OK or the failures.

    python3 tools/prop/check.py work/assets/prop/<slug>

Reads <asset>/asset.json (written by build_prompt.py and the builder), the style budget from core/styles/, runs
tools/prop/blender_check.py in Blender (fwjelaa lf.gate A1-A18, size, origin, tris, images, renders) and writes
<asset>/gate.json ({"ok", "failures"}). make_asset_review.py refuses an asset without an ok gate.json.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "_tools"))
sys.path.insert(0, str(ROOT / "tools" / "common"))
import packs as PK  # noqa: E402

COLLISION = ("Box", "Hull", "Default", "PreciseConvexDecomposition")
PBR_MAPS = ("color", "metalness", "normal", "roughness")
SIZE_TOL = 0.05
ORIGIN_TOL = 0.02


def evaluate(report: dict, asset: dict, budget: dict) -> list[str]:
    fails = [f"lf: {f}" for f in report["lf"].get("failures", [])]
    name = asset["name"]
    if name not in report["objects"]:
        fails.append(f"no object named {name} (found: {', '.join(report['objects']) or 'nothing'})")
    if report["tris"] > budget["tris"][1]:
        fails.append(f"tris {report['tris']} over the {asset['style']} budget {budget['tris'][1]}")
    size, want = max(report["dims"]), float(asset["sizeStuds"])
    if abs(size - want) > want * SIZE_TOL:
        fails.append(f"size {size:.2f} studs, brief says {want:.2f} (±5 %)")
    off = max(abs(v) for v in report["origin_offset"])
    if off > size * ORIGIN_TOL:
        fails.append(f"origin {off:.2f} studs from the bottom centre (max {size * ORIGIN_TOL:.2f})")
    if asset.get("collision") not in COLLISION:
        fails.append(f"collision {asset.get('collision')!r} is not one of {', '.join(COLLISION)}")
    if len(report["images"]) > budget["textures"]:
        fails.append(f"{len(report['images'])} textures, budget {budget['textures']}")
    fails += [f"texture {max(wh)} px over {budget['textureSize']}" for wh in report["images"]
              if max(wh) > budget["textureSize"]]
    if asset["style"] == "pbr":
        missing = [m for m in PBR_MAPS if m not in report.get("maps", [])]
        if missing:
            fails.append(f"PBR maps missing: {', '.join(missing)}")
    return fails


def main(argv: list[str] | None = None) -> int:
    import config as CFG  # tools/common/config.py: Blender path from work/pipeline.config.json
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__)
        return 2
    asset = Path(args[0]).resolve()
    meta = json.loads((asset / "asset.json").read_text(encoding="utf-8"))
    budget = PK.load_styles(ROOT)[meta["style"]]["budgets"]["prop"]
    report_file = asset / "gate_report.json"
    report_file.unlink(missing_ok=True)  # a stale report must not pass a run that crashed
    cmd = [CFG.blender(), "-b", str(asset / meta.get("model", "model.blend")), "--python-exit-code", "1",
           "--python", str(ROOT / "tools" / "prop" / "blender_check.py"), "--", str(asset), str(report_file)]
    run = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if run.returncode != 0 or not report_file.is_file():
        print((run.stdout + run.stderr)[-2000:])
        print("PROP FAIL: Blender check did not finish")
        return 1
    fails = evaluate(json.loads(report_file.read_text(encoding="utf-8")), meta, budget)
    (asset / "gate.json").write_text(json.dumps({"ok": not fails, "failures": fails}, indent=1), encoding="utf-8")
    for f in fails:
        print(f"FAIL {f}")
    print("PROP OK" if not fails else f"PROP FAIL: {len(fails)} problem(s)")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
