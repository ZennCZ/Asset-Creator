#!/usr/bin/env python3
"""Install bundles of voxel props (build tool, not shipped): one JSON per prop for InstallProp.luau.

    python3 tools/roblox/prop_bundle.py <slug> [<slug> ...]                 # write the bundles
    python3 tools/roblox/prop_bundle.py <slug> ... --images '<json>'        # store image ids first

Reads work/assets/prop/<slug>/asset.json (+ gate.json "measured" dims when present), the export in
work/exports/prop/<slug>/ (export_report.json objects, <Name>.mtl page map: `newmtl <Object>_Atlas` + `map_Kd
atlas[_p<k>].png`) and work/assets/ledger.json (props/<slug>/model, props/<slug>/atlas, props/<slug>/atlas_p<k>);
writes work/roblox/props/<Name>.json. Every slug is validated first; nothing (ledger, bundles) is written when one
fails. Rojo (default.project.json) maps work/roblox/props to ServerStorage.BiomePackTools.PropBundles, so the
bundle is the ModuleScript PropBundles.<Name>.

Bundle: name, slug, sizeStuds (asset.json, the longest side), dims ([X, Y, Z] in Roblox axes, Y up, from the gate's
Blender dims [x, y, z-up]; absent without a gate), heightStuds (dims Y, else sizeStuds), collision, glass / light
(absent when the prop has none), fx (asset.json, "texture" dropped: no prop fx texture upload exists yet, the
built-in sparkle is used), model (Model asset id), parts = {<Object>: {page, key, decal, tex}} (tex = "rbxassetid://
<image>" once resolved, else ""), decals = {ledgerKey: decalId} still to resolve, and "stamp" = sha1 of the bundle JSON
without the stamp (InstallProp "check" / "install" return it, so a stale Rojo sync shows as a different stamp).
--images takes the JSON of InstallProp "images": {ledgerKey: imageId} (a decal id as the key works too);
"", "[]" or "{}" = nothing to store. The image id is valid only for that upload (imageFor = assetId).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import biome_bundle as BB  # noqa: E402  (atomic_write, parse_images, resolved; also loads tools/common/config)

CFG = BB.CFG
ROOT = HERE.parents[1]
WORK = CFG.WORK
NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
PAGE_FILE = re.compile(r"^atlas(?:_p(\d+))?\.png$")
MODES = ("check", "images", "install")


class BundleError(Exception):
    pass


def paths(slug: str) -> tuple[Path, Path, Path]:
    return WORK / "assets" / "prop" / slug, WORK / "exports" / "prop" / slug, WORK / "assets" / "ledger.json"


def out_dir() -> Path:
    return WORK / "roblox" / "props"


def page_key(slug: str, page: int) -> str:
    return f"props/{slug}/atlas" + ("" if page == 1 else f"_p{page}")


def page_map(mtl: Path) -> dict[str, str]:
    """{<Object>: <page file>} from an export .mtl (`newmtl <Object>_Atlas`, then `map_Kd <file>`)."""
    out, current = {}, None
    for raw in mtl.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("newmtl "):
            mat = line[len("newmtl "):].strip()
            current = mat[: -len("_Atlas")] if mat.endswith("_Atlas") else None
        elif line.startswith("map_Kd ") and current:
            out[current] = Path(line[len("map_Kd "):].strip()).name
    return out


def upload_first(slug: str) -> str:
    return (f"{slug}: upload first: python3 -I tools/upload/prop_upload.py {slug} --restricted-confirmed"
            " (only after the user's Restricted OK)")


def bundle(slug: str, ledger: dict) -> dict:
    asset_dir, export_dir, _ = paths(slug)
    asset_file = asset_dir / "asset.json"
    if not asset_file.is_file():
        raise BundleError(f"{slug}: no work/assets/prop/{slug}/asset.json")
    asset = json.loads(asset_file.read_text(encoding="utf-8"))
    name = asset.get("name")
    if not isinstance(name, str) or not NAME.match(name):
        raise BundleError(f"{slug}: asset.json name {name!r} must be a plain name like IronLantern")
    if asset.get("style") != "voxel":
        raise BundleError(f"{slug}: InstallProp installs voxel props (asset.json style {asset.get('style')!r})")
    report_file = export_dir / "export_report.json"
    if not report_file.is_file():
        raise BundleError(f"{slug}: not exported yet, no work/exports/prop/{slug}/export_report.json"
                          f" (python3 tools/prop/export.py work/assets/prop/{slug})")
    objects = json.loads(report_file.read_text(encoding="utf-8")).get("objects") or []
    if name not in objects:
        raise BundleError(f"{slug}: export_report.json objects {objects} miss the main object {name}")
    mtl = export_dir / f"{name}.mtl"
    if not mtl.is_file():
        raise BundleError(f"{slug}: no work/exports/prop/{slug}/{name}.mtl (re-run tools/prop/export.py)")
    pages = page_map(mtl)
    parts, problems = {}, []
    for obj in objects:
        file = pages.get(obj)
        m = PAGE_FILE.match(file or "")
        if not m:
            problems.append(f"object {obj}: no `newmtl {obj}_Atlas` with `map_Kd atlas[_p<k>].png` in {name}.mtl"
                            + (f" (got {file})" if file else ""))
            continue
        if not (export_dir / file).is_file():
            problems.append(f"object {obj}: page {file} is not in the export")
            continue
        page = int(m.group(1) or 1)
        parts[obj] = {"page": page, "key": page_key(slug, page)}
    for e in asset.get("fx") or []:
        if e.get("part") not in objects:
            problems.append(f"fx {e.get('name')}: part {e.get('part')} is not an object of the export")
    light = asset.get("light")
    if light and light.get("at") not in objects:
        problems.append(f"light at {light.get('at')}: not an object of the export")
    if problems:
        raise BundleError(f"{slug}: " + "; ".join(problems))

    model = ledger.get(f"props/{slug}/model")
    missing = [k for k in [f"props/{slug}/model"] + sorted({p["key"] for p in parts.values()}) if k not in ledger]
    if missing:
        raise BundleError(upload_first(slug) + f" (no ledger entry {', '.join(missing)})")
    decals = {}
    for obj, part in parts.items():
        entry = ledger[part["key"]]
        part["decal"] = entry["assetId"]
        if BB.resolved(entry):
            part["tex"] = f"rbxassetid://{entry['imageId']}"
        else:
            part["tex"] = ""
            decals[part["key"]] = entry["assetId"]

    fx = []
    for e in asset.get("fx") or []:
        e = dict(e)
        if e.pop("texture", None):
            print(f"warning: {slug}: fx {e.get('name')}: prop fx textures are not uploaded by the pipeline yet,"
                  " the built-in sparkle is used", file=sys.stderr)
        fx.append(e)
    b = {"kind": "prop", "name": name, "slug": slug, "sizeStuds": float(asset["sizeStuds"])}
    gate = asset_dir / "gate.json"
    measured = json.loads(gate.read_text(encoding="utf-8")).get("measured") if gate.is_file() else None
    dims = (measured or {}).get("dims")
    if isinstance(dims, list) and len(dims) == 3 and all(isinstance(d, (int, float)) for d in dims):
        b["dims"] = [round(float(dims[0]), 3), round(float(dims[2]), 3), round(float(dims[1]), 3)]  # Blender z-up
        b["heightStuds"] = b["dims"][1]
    else:
        b["heightStuds"] = b["sizeStuds"]
    b["collision"] = asset.get("collision") or "Default"
    if asset.get("glass"):
        b["glass"] = asset["glass"]
    if light:
        b["light"] = light
    b.update({"fx": fx, "model": model["assetId"], "objects": list(objects), "parts": parts, "decals": decals})
    b["stamp"] = hashlib.sha1(json.dumps(b, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()
    return b


def store_images(images: dict, slugs: list[str], ledger: dict) -> int:
    """{ledgerKey or decalId: imageId} -> ledger imageId / imageFor of this props' entries; returns the count."""
    prefixes = tuple(f"props/{s}/" for s in slugs)
    by_decal = {str(v.get("assetId")): k for k, v in ledger.items() if k.startswith(prefixes) and isinstance(v, dict)}
    stored = 0
    for key, image in images.items():
        key = key if key in ledger else by_decal.get(str(key), key)
        if key in ledger and image:
            ledger[key]["imageId"] = int(image)
            ledger[key]["imageFor"] = ledger[key]["assetId"]
            stored += 1
        else:
            print(f"warning: --images: {key} is not in the ledger (or has no image id), skipped", file=sys.stderr)
    return stored


def studio_call(mode: str, name: str) -> str:
    return f'return require(game.ServerStorage.BiomePackTools.InstallProp:Clone())("{mode}", "{name}")'


def run(slugs: list[str], images_raw: str = "") -> list[dict]:
    ledger_file = paths(slugs[0])[2]
    if not ledger_file.is_file():
        raise BundleError(upload_first(slugs[0]) + " (no work/assets/ledger.json)")
    ledger = json.loads(ledger_file.read_text(encoding="utf-8"))
    stored = store_images(BB.parse_images(images_raw), slugs, ledger)
    built, names = [], {}
    for slug in dict.fromkeys(slugs):  # validate everything before writing anything
        b = bundle(slug, ledger)
        if b["name"] in names:
            raise BundleError(f"{slug}: name {b['name']} is also the name of {names[b['name']]}")
        names[b["name"]] = slug
        built.append(b)
    if stored:
        BB.atomic_write(ledger_file, json.dumps(ledger, indent=2, ensure_ascii=False) + "\n")
    out = out_dir()
    out.mkdir(parents=True, exist_ok=True)
    for b in built:
        # temp file outside the Rojo-watched folder (see biome_bundle.atomic_write)
        BB.atomic_write(out / f"{b['name']}.json", json.dumps(b, separators=(",", ":"), allow_nan=False),
                        Path(tempfile.gettempdir()))
    return built


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("slugs", nargs="+")
    ap.add_argument("--images", default="")
    args = ap.parse_args()
    try:
        built = run(args.slugs, args.images)
    except BundleError as e:
        sys.exit(f"{e}\nnothing written")
    for b in built:
        print(json.dumps({"name": b["name"], "slug": b["slug"], "model": b["model"], "heightStuds": b["heightStuds"],
                          "parts": {o: p["page"] for o, p in b["parts"].items()},
                          "texturesMissing": sum(1 for p in b["parts"].values() if not p["tex"]),
                          "decalsToResolve": len(b["decals"]), "fx": [e["name"] for e in b["fx"]],
                          "stamp": b["stamp"]}))
    print("\nStudio (execute_luau, datamodel Edit; Rojo connected):")
    for b in built:
        for mode in MODES:
            print(studio_call(mode, b["name"]))
    if any(b["decals"] for b in built):
        print("\nthen store the image ids: python3 tools/roblox/prop_bundle.py "
              + " ".join(b["slug"] for b in built) + " --images '<json from images>'")


if __name__ == "__main__":
    main()
