#!/usr/bin/env python3
"""Export a gated prop for Roblox and other engines: FBX, GLB and OBJ (+ its textures).

    python3 tools/prop/export.py work/assets/prop/<slug>

Needs <asset>/gate.json with "ok": true whose modelSha256 matches the current model (run tools/prop/check.py
first). Writes work/exports/prop/<slug>/<Name>.fbx, .glb, .obj (+ .mtl and the texture PNGs), re-imports the GLB
to compare the triangle count, and refuses files that contain a local folder name. Prints EXPORT OK or the problems.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "common"))

FORMATS = ("fbx", "glb", "obj")


def gated_model(asset: Path) -> tuple[dict, Path]:
    """(asset.json, model path) when the gate passed on this exact model, else SystemExit with one line."""
    try:
        gate = json.loads((asset / "gate.json").read_text(encoding="utf-8"))
        meta = json.loads((asset / "asset.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SystemExit(f"EXPORT ERROR: {e}; run tools/prop/check.py first") from None
    if gate.get("ok") is not True:
        raise SystemExit("EXPORT ERROR: gate.json is not ok; fix the prop until check.py prints PROP OK")
    model = (asset / str(meta.get("model", "model.blend"))).resolve()
    if not model.is_file():
        raise SystemExit(f"EXPORT ERROR: model not found: {model}")
    if gate.get("modelSha256") != hashlib.sha256(model.read_bytes()).hexdigest():
        raise SystemExit("EXPORT ERROR: the model changed after the gate; run tools/prop/check.py again")
    return meta, model


def problems(out: Path, name: str, report: dict, private: list[str]) -> list[str]:
    """What is wrong with an export folder: missing/empty files, a tris mismatch, local folder names inside."""
    fails = []
    for ext in FORMATS:
        f = out / f"{name}.{ext}"
        if not f.is_file() or f.stat().st_size == 0:
            fails.append(f"{f.name} missing or empty")
    if report.get("glbTris") != report.get("tris"):
        fails.append(f"GLB re-import has {report.get('glbTris')} tris, the model {report.get('tris')}")
    for f in sorted(out.iterdir()) if out.is_dir() else []:
        if f.suffix.lower() in (".fbx", ".glb", ".obj", ".mtl"):
            data = f.read_bytes()
            fails += [f"{f.name} contains the local path {p!r}" for p in private if p and p.encode() in data]
    return fails


def main(argv: list[str] | None = None) -> int:
    import config as CFG
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__)
        return 2
    asset = Path(args[0]).resolve()
    try:
        meta, model = gated_model(asset)
    except SystemExit as e:
        print(e)
        return 2
    out = ROOT / "work" / "exports" / "prop" / asset.name
    out.mkdir(parents=True, exist_ok=True)
    report_file = out / "export_report.json"
    report_file.unlink(missing_ok=True)
    cmd = [CFG.blender(), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
           str(ROOT / "tools" / "prop" / "blender_export.py"), "--", str(model), meta["name"], str(out),
           str(report_file)]
    run = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if run.returncode != 0 or not report_file.is_file():
        print((run.stdout + run.stderr)[-2000:])
        print("EXPORT FAIL: Blender export did not finish")
        return 1
    report = json.loads(report_file.read_text(encoding="utf-8"))
    fails = problems(out, meta["name"], report, [str(ROOT), str(Path.home()), "/Users/", "C:\\Users\\"])
    for f in fails:
        print(f"FAIL {f}")
    print(f"EXPORT OK: {out}" if not fails else f"EXPORT FAIL: {len(fails)} problem(s)")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
