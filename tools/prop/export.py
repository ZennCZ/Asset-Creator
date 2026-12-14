#!/usr/bin/env python3
"""Export a gated prop for Roblox and other engines: FBX, GLB and OBJ (+ its textures).

    python3 tools/prop/export.py work/assets/prop/<slug>

Needs <asset>/gate.json with "ok": true whose modelSha256 matches the current model (run tools/prop/check.py
first). Writes work/exports/prop/<slug>/<Name>.fbx, .glb, .obj with every object of the prop (<Name>, <Name>_P<k>,
<Name>_Glass, <Name>_Neon for voxel props; names kept in GLB and OBJ) (+ .mtl and the texture PNGs), re-imports the
GLB to compare the triangle count and the object names, and refuses files that contain a local folder name. The folder is emptied first. Prints EXPORT OK or the problems.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "common"))

FORMATS = ("fbx", "glb", "obj")
REPORT = "export_report.json"
USER = Path.home().name  # checked in file names only (too short to scan binary data for)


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


def problems(out: Path, name: str, report: dict, private: list[str], want_textures: int = 0) -> list[str]:
    """What is wrong with an export folder: missing/empty files, a tris mismatch, missing textures, a local folder
    name inside any file or in a file name."""
    fails = []
    for ext in FORMATS:
        f = out / f"{name}.{ext}"
        if not f.is_file() or f.stat().st_size == 0:
            fails.append(f"{f.name} missing or empty")
    if report.get("tris") is None or report.get("glbTris") != report.get("tris"):
        fails.append(f"GLB re-import has {report.get('glbTris')} tris, the model {report.get('tris')}")
    if "objects" in report:  # several objects (voxel props): every one must arrive in GLB and OBJ by name
        want = sorted(report["objects"])
        if sorted(report.get("glbObjects", [])) != want:
            fails.append(f"GLB re-import has objects {', '.join(sorted(report.get('glbObjects', [])))}, "
                         f"the model {', '.join(want)}")
        obj = out / f"{name}.obj"
        if obj.is_file():
            have = sorted(line[2:].strip() for line in obj.read_text(encoding="utf-8", errors="replace")
                          .splitlines() if line.startswith("o "))
            if have != want:
                fails.append(f"{obj.name} has objects {', '.join(have)}, the model {', '.join(want)}")
    textures = report.get("textures", [])
    if len(textures) < want_textures:
        fails.append(f"{len(textures)} texture(s) exported, the gate counted {want_textures}")
    fails += [f"texture {t} missing in the export" for t in textures if not (out / t).is_file()]
    mtl = out / f"{name}.mtl"
    if mtl.is_file():
        for line in mtl.read_text(encoding="utf-8", errors="replace").splitlines():
            toks = line.split()[1:] if line.startswith(("map_", "bump", "norm")) else []
            # options such as "-bm 1.0" come first and a file name may hold spaces: some tail must be a file here
            if toks and not any((out / " ".join(toks[i:])).is_file() for i in range(len(toks))):
                fails.append(f"{mtl.name} points to {' '.join(toks)}, not in the export")
    for f in sorted(out.iterdir()) if out.is_dir() else []:
        if f.name == REPORT:
            continue
        data = f.read_bytes()
        fails += [f"{f.name} contains the local path {p!r}" for p in private if p and p.encode() in data]
        fails += [f"file name {f.name} contains {p!r}" for p in private if len(p) >= 3 and p in f.name]
        # the account name only as a whole word of the file name: a user "las" must not fail "atlas.png"
        words = [w.lower() for w in re.split(r"[^A-Za-z0-9]+", f.name) if w]
        if len(USER) >= 3 and USER.lower() in words:
            fails.append(f"file name {f.name} contains {USER!r}")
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
    name = str(meta.get("name", ""))
    if not name or any(c in name for c in "/\\") or ".." in name:
        print(f"EXPORT ERROR: asset.json name {name!r} must be a plain object name")
        return 2
    out = CFG.WORK / "exports" / "prop" / asset.name  # VAP_WORK like every other tool
    shutil.rmtree(out, ignore_errors=True)  # an old export must not mix with this one
    out.mkdir(parents=True)
    report_file = out / REPORT
    cmd = [CFG.blender(), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
           str(ROOT / "tools" / "prop" / "blender_export.py"), "--", str(model), name, str(out),
           str(report_file)]
    run = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if run.returncode != 0 or not report_file.is_file():
        print((run.stdout + run.stderr)[-2000:])
        print("EXPORT FAIL: Blender export did not finish")
        return 1
    report = json.loads(report_file.read_text(encoding="utf-8"))
    gate = json.loads((asset / "gate.json").read_text(encoding="utf-8"))
    private = [str(ROOT), str(Path.home()), "/" + Path.home().name + "/", "/Users/", "C:\\Users\\", "/home/"]
    fails = problems(out, name, report, private, gate.get("measured", {}).get("textures", 0))
    for f in fails:
        print(f"FAIL {f}")
    print(f"EXPORT OK: {out}" if not fails else f"EXPORT FAIL: {len(fails)} problem(s)")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
