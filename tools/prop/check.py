#!/usr/bin/env python3
"""Prop gate: runs the Blender checks on <asset>/model.blend and prints PROP OK or the failures.

    python3 tools/prop/check.py work/assets/prop/<slug>

Reads <asset>/asset.json (written by build_prompt.py and the builder), the style budget from core/styles/, runs
tools/prop/blender_check.py in Blender (fwjelaa lf.gate A1-A18, size, origin, tris, images, renders: see
tools/prop/views.py for the render files) and writes <asset>/gate.json:
    {"ok", "failures", "modelSha256", "measured": {tris, class, classTarget, classCeiling, styleTrisBudget,
     sizeStuds, dims, sizeWanted, collision, materials, textures, textureSizes, styleTextures, styleTextureSize,
     maps (pbr only)}}
"measured" is missing when Blender did not finish. Old renders/*.png are deleted before each run. The blind raters score the budget criteria from it, so it
holds only measured values and gate inputs, nothing from the brief. make_asset_review.py refuses an asset without
an ok gate.json.
Style voxel (tools/voxel/blender_prop.py output): several objects
(<Name>, <Name>_P<k>, <Name>_Glass, <Name>_Neon), no lf gate (voxel quads are not welded); per object one material,
<= 20000 tris, transforms applied; the whole prop in the voxel budget; pale glass, glass transparency 0.2-0.7, the
light's fields, the effects in "fx" (tools/prop/voxel_prop.py). "measured" adds objects, pages, glass, neon, light,
fx (effect names); its classTarget / classCeiling are the voxel style's classTris (voxel_prop.class_tris).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "_tools"))
sys.path.insert(0, str(ROOT / "tools" / "common"))
import packs as PK  # noqa: E402

sys.path.insert(0, str(ROOT / "tools" / "prop"))
import voxel_prop as VP  # noqa: E402

COLLISION = ("Box", "Hull", "Default", "PreciseConvexDecomposition")
PBR_MAPS = ("color", "metalness", "normal", "roughness")
SIZE_TOL = 0.05
ORIGIN_TOL = 0.02
ROBLOX_MAX_TRIS = 20000  # per mesh [Docs], see packs/prop/01 Brief/Research – Props.md
REQUIRED = ("name", "sizeStuds", "collision", "style")


def _fit(report: dict, asset: dict) -> list[str]:
    """Size, origin and collision: the same rules for every style."""
    fails = []
    size, want = max(report["dims"]), float(asset["sizeStuds"])
    if abs(size - want) > want * SIZE_TOL:
        fails.append(f"size {size:.2f} studs, brief says {want:.2f} (±5 %)")
    off = max(abs(v) for v in report["origin_offset"])
    if off > size * ORIGIN_TOL:
        fails.append(f"origin {off:.2f} studs from the bottom centre (max {size * ORIGIN_TOL:.2f})")
    if asset.get("collision") not in COLLISION:
        fails.append(f"collision {asset.get('collision')!r} is not one of {', '.join(COLLISION)}")
    return fails


def _textures(report: dict, budget: dict) -> list[str]:
    fails = []
    if len(report["images"]) > budget["textures"]:
        fails.append(f"{len(report['images'])} textures, budget {budget['textures']}")
    return fails + [f"texture {max(wh)} px over {budget['textureSize']}" for wh in report["images"]
                    if max(wh) > budget["textureSize"]]


def evaluate_voxel(report: dict, asset: dict, budget: dict) -> list[str]:
    name, objects = asset["name"], report["objects"]
    fails = []
    if name not in objects:
        fails.append(f"no object named {name} (found: {', '.join(objects) or 'nothing'})")
    fails += [f"object {o}: name must be {name}, {name}_P<k> (k 2-{VP.MAX_PAGES}), {name}_Glass or {name}_Neon"
              for o in objects if VP.object_role(name, o) is None]
    for o, r in report.get("per", {}).items():
        if r.get("materials", 0) > 1:
            fails.append(f"object {o}: {r['materials']} material slots, Roblox allows one material per MeshPart")
        if r.get("tris", 0) > ROBLOX_MAX_TRIS:
            fails.append(f"object {o}: tris {r['tris']} over the Roblox per-mesh limit {ROBLOX_MAX_TRIS}")
        if not r.get("transformsApplied", True):
            fails.append(f"object {o}: transforms not applied (location 0, rotation 0, scale 1)")
    if report["tris"] > budget["tris"][1]:
        fails.append(f"tris {report['tris']} over the voxel budget {budget['tris'][1]}")
    fails += _fit(report, asset) + _textures(report, budget)
    fails += VP.glass_problems(name, objects, asset.get("glass"), report.get("glass"))
    fails += VP.light_problems(asset.get("light"), objects)
    fails += VP.fx_problems(asset.get("fx") or [], objects, light=asset.get("light"))
    return fails


def evaluate(report: dict, asset: dict, budget: dict) -> list[str]:
    if asset["style"] == "voxel":
        return evaluate_voxel(report, asset, budget)
    fails = [f"lf: {f}" for f in report["lf"].get("failures", [])]
    name = asset["name"]
    if name not in report["objects"]:
        fails.append(f"no object named {name} (found: {', '.join(report['objects']) or 'nothing'})")
    objects = report["objects"]
    if len(objects) > 1:
        fails.append(f"{len(objects)} mesh objects ({', '.join(objects)}): merge into one object named {name}; "
                     "multi-part props come later")
    if report.get("materials", 0) > 1:
        fails.append(f"{report['materials']} material slots, Roblox allows one material per MeshPart")
    if report["tris"] > ROBLOX_MAX_TRIS:
        fails.append(f"tris {report['tris']} over the Roblox per-mesh limit {ROBLOX_MAX_TRIS}")
    elif report["tris"] > budget["tris"][1]:
        fails.append(f"tris {report['tris']} over the {asset['style']} budget {budget['tris'][1]}")
    fails += _fit(report, asset) + _textures(report, budget)
    if asset["style"] == "pbr":
        missing = [m for m in PBR_MAPS if m not in report.get("maps", [])]
        if missing:
            fails.append(f"PBR maps missing: {', '.join(missing)}")
    return fails


def measured(report: dict, asset: dict, budget: dict) -> dict:
    """The measured facts for the blind raters (gate.json "measured"): model numbers from Blender plus the gate's
    own inputs (class, wanted size, collision, style budgets). Nothing from the brief or the concept sheet."""
    dims = [round(float(d), 2) for d in report["dims"]]
    m = {"tris": report["tris"], "class": asset.get("class", "small"),
         "classTarget": report.get("classTarget"), "classCeiling": report.get("classCeiling"),
         "styleTrisBudget": list(budget["tris"]), "sizeStuds": round(float(max(report["dims"])), 2), "dims": dims,
         "sizeWanted": float(asset["sizeStuds"]), "collision": asset.get("collision"),
         "materials": report.get("materials", 0), "textures": len(report["images"]),
         "textureSizes": [list(wh) for wh in report["images"]],
         "styleTextures": budget["textures"], "styleTextureSize": budget["textureSize"]}
    if asset["style"] == "pbr":
        m["maps"] = list(report.get("maps", []))
    if asset["style"] == "voxel":
        name, objects = asset["name"], list(report.get("objects", []))
        stats = report.get("glass")
        m["classTarget"], m["classCeiling"] = VP.class_tris(budget, asset.get("class", "small"))
        m["objects"] = objects
        m["pages"] = sum(1 for o in objects if VP.object_role(name, o) == "opaque")
        m["glass"] = ({"transparency": (asset.get("glass") or {}).get("transparency"), **(stats or {})}
                      if f"{name}_Glass" in objects else None)
        m["neon"] = f"{name}_Neon" in objects
        m["light"] = (asset.get("light") or {}).get("type")
        fx = asset.get("fx") or []
        m["fx"] = [e.get("name") for e in fx if isinstance(e, dict)] if isinstance(fx, list) else []
    return m


def _load_asset(asset: Path) -> tuple[dict, Path]:
    """asset.json and the model path, or SystemExit with one readable line."""
    try:
        meta = json.loads((asset / "asset.json").read_text(encoding="utf-8"))
    except OSError:
        raise SystemExit(f"PROP ERROR: no asset.json in {asset}")
    except ValueError as e:
        raise SystemExit(f"PROP ERROR: {asset / 'asset.json'} is not valid JSON ({e})")
    if not isinstance(meta, dict):
        raise SystemExit(f"PROP ERROR: {asset / 'asset.json'} must hold a JSON object")
    missing = [k for k in REQUIRED if k not in meta]
    if missing:
        raise SystemExit(f"PROP ERROR: asset.json missing keys: {', '.join(missing)}")
    model = (asset / str(meta.get("model", "model.blend"))).resolve()
    if not model.is_relative_to(asset):
        raise SystemExit(f"PROP ERROR: model {meta.get('model')!r} must be inside the asset folder")
    if not model.is_file():
        raise SystemExit(f"PROP ERROR: model file not found: {model}")
    return meta, model


def _write_gate(asset: Path, fails: list[str], model: Path | None = None, values: dict | None = None) -> None:
    gate = {"ok": not fails, "failures": fails}
    if model is not None:
        gate["modelSha256"] = hashlib.sha256(model.read_bytes()).hexdigest()
    if values is not None:
        gate["measured"] = values
    (asset / "gate.json").write_text(json.dumps(gate, indent=1), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    import config as CFG  # tools/common/config.py: Blender path from work/pipeline.config.json
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__)
        return 2
    asset = Path(args[0]).resolve()
    report_file = asset / "gate_report.json"
    # an old ok, and old renders (e.g. of a renamed object), must not survive a new run
    for stale in (asset / "gate.json", report_file, *(asset / "renders").glob("*.png")):
        stale.unlink(missing_ok=True)
    try:
        meta, model = _load_asset(asset)
        styles = PK.load_styles(ROOT)
        if meta["style"] not in styles:
            raise SystemExit(f"PROP ERROR: unknown style {meta['style']!r} (have: {', '.join(sorted(styles))})")
        budget = styles[meta["style"]]["budgets"]["prop"]
    except SystemExit as e:
        print(e)
        return 2
    cmd = [CFG.blender(), "-b", str(model), "--python-exit-code", "1",
           "--python", str(ROOT / "tools" / "prop" / "blender_check.py"), "--", str(asset), str(report_file)]
    run = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if run.returncode != 0 or not report_file.is_file():
        print((run.stdout + run.stderr)[-2000:])
        _write_gate(asset, [f"Blender check did not finish (exit {run.returncode})"], model)
        print("PROP FAIL: Blender check did not finish")
        return 1
    report = json.loads(report_file.read_text(encoding="utf-8"))
    fails = evaluate(report, meta, budget)
    _write_gate(asset, fails, model, measured(report, meta, budget))
    for f in fails:
        print(f"FAIL {f}")
    print("PROP OK" if not fails else f"PROP FAIL: {len(fails)} problem(s)")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
