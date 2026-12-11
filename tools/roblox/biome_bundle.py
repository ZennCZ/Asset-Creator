#!/usr/bin/env python3
"""Install bundles of a biome pack (build tool, not shipped): one JSON per animal for InstallBiomeAnimals.luau.

    python3 tools/roblox/biome_bundle.py <Biome>                    # write all bundles
    python3 tools/roblox/biome_bundle.py <Biome> --only <AnimalId>  # only these (repeat)
    python3 tools/roblox/biome_bundle.py <Biome> --images '<json>'    # store image ids first

Reads work/biomes/<Biome>/animals.json, work/assets/animals/<Id>/rig.json, anims/<Id>_<Clip>.rbxmx (six clips),
anims.py NOMINAL and work/assets/ledger.json; writes work/biomes/<Biome>/<Id>.json. Every selected animal is
validated first; nothing (ledger, bundles) is written when one fails.
Studio reads it through Rojo: default.project.json maps biomes to
ServerStorage.BiomePackTools.Bundles, and Rojo turns <Biome>/<Id>.json into a ModuleScript that returns the parsed
table (InstallBiomeAnimals requires a clone of it). JSON -> Lua: a null field disappears (model / icon before the
upload), [] and {} both become an empty table, so arrays never hold null (Luau would get holes).
"stamp" = sha1 of the bundle JSON without the stamp; it is printed here and returned by InstallBiomeAnimals
"check" / "install", so a stale Rojo sync shows as a different stamp.
Every part of "rigData" carries its "atlas" page (rig.json parts.<Part>.atlas, else its atlases[k].parts list).
Ledger keys (tools/upload/biome_upload.py): animals/<Id>/model, animals/<Id>/atlas_<Variant>[_p<k>] for Variant in
Base / Golden / Crystal / Tint / Spectral, animals/<Id>/icon. A texture without a resolved image id is "" in "tex"
and its decal id goes to "decals" (InstallBiomeAnimals "images" resolves them; store with --images, like
tools/upload/gen_animal_assets.py; "[]" or "" = nothing to store).
Face expressions (rig.json "expressions", 2026-12-02): the bundle gets "face" = {"part", "default", "names", "tex":
{<Name>: {"Base", "Golden", "Crystal", "Spectral": uri or ""}}} from the ledger keys animals/<Id>/face_<Name>_<Variant>
(unresolved decals go to "decals" like the pages). A bundle of an animal without "expressions" is exactly as before.
"""
from __future__ import annotations

import argparse
import errno
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.dont_write_bytecode = True  # anims.py / gait.py / kfs.py are imported: no __pycache__ in work/assets/animals/<Id>/

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = CFG.WORK
BIOMES = WORK / "biomes"
LEDGER = WORK / "assets" / "ledger.json"
CLIPS = ("Idle", "Walk", "Run", "Eat", "Celebrate", "Spawn")
VARIANTS = ("Base", "Golden", "Crystal", "Tint", "Spectral")
FACE_VARIANTS = ("Base", "Golden", "Crystal", "Spectral")  # face expressions: no Tint (Rainbow keeps the default face)
CF_TAGS = ("X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22")
IDENTITY = [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
LINEAR, IN = 0, 0  # Enum.PoseEasingStyle.Linear, Enum.PoseEasingDirection.In


def page_key(ident: str, variant: str, page: int) -> str:
    return f"animals/{ident}/atlas_{variant}" + ("" if page == 1 else f"_p{page}")


def face_key(ident: str, name: str, variant: str) -> str:
    return f"animals/{ident}/face_{name}_{variant}"


def resolved(entry: dict | None) -> bool:
    return bool(entry and entry.get("imageId") and entry.get("imageFor") == entry.get("assetId"))


def atomic_write(path: Path, text: str, tmp_dir: Path | None = None) -> None:
    """text -> path through a temp file + os.replace (keeps the file mode). The temp file lives in tmp_dir: bundles
    pass the system temp folder, because a file that appears and vanishes inside the Rojo-watched biomes
    can crash `rojo serve`. A rename across devices falls back to writing in place."""
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(tmp_dir or path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp, (path.stat().st_mode & 0o777) if path.exists() else 0o644)
        try:
            os.replace(tmp, path)
        except OSError as e:
            if e.errno != errno.EXDEV:
                raise
            path.write_text(text, encoding="utf-8")
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def token(pr: ET.Element, name: str, default: int) -> int:
    t = pr.find(f"token[@name='{name}']")
    return int(t.text) if t is not None and t.text else default


def read_clip(path: Path) -> dict:
    """KeyframeSequence .rbxmx (tools/anim/kfs.py) -> {loop, priority, keyframes: [{time, poses, markers}]}.
    A pose keeps its CFrame (12 numbers) and easing tokens (missing = Linear / In); only joints with Weight > 0 are
    kept; markers without a name are skipped."""
    ks = ET.parse(path).getroot().find("Item[@class='KeyframeSequence']")
    if ks is None:
        sys.exit(f"{path}: no KeyframeSequence")
    props = ks.find("Properties")
    loop = props.find("bool[@name='Loop']")
    prio = props.find("token[@name='Priority']")
    keyframes = []
    for kf in ks.findall("Item[@class='Keyframe']"):
        key = {"time": float(kf.find("Properties/float[@name='Time']").text), "poses": {}, "markers": []}
        for it in kf.iter("Item"):
            pr = it.find("Properties")
            if it.get("class") == "KeyframeMarker":
                name = pr.find("string[@name='Name']")
                if name is None or not name.text:
                    continue
                val = pr.find("string[@name='Value']")
                key["markers"].append([name.text, val.text if val is not None and val.text else ""])
            elif it.get("class") == "Pose":
                w = pr.find("float[@name='Weight']")
                if w is not None and float(w.text) == 0:
                    continue
                cf = pr.find("CoordinateFrame[@name='CFrame']")
                key["poses"][pr.find("string[@name='Name']").text] = {
                    "cf": [float(cf.find(t).text) for t in CF_TAGS] if cf is not None else list(IDENTITY),
                    "style": token(pr, "EasingStyle", LINEAR),
                    "dir": token(pr, "EasingDirection", IN),
                }
        keyframes.append(key)
    keyframes.sort(key=lambda k: k["time"])
    if not keyframes:
        sys.exit(f"{path}: no keyframes")
    return {"loop": loop is not None and loop.text == "true", "priority": int(prio.text) if prio is not None else 2,
            "keyframes": keyframes}


def nominal(ident: str) -> tuple[float, float]:
    anim_tools = str(ROOT / "tools" / "anim")
    if anim_tools not in sys.path:
        sys.path.insert(0, anim_tools)
    spec = importlib.util.spec_from_file_location(f"anims_{ident}", WORK / "assets" / "animals" / ident / "anims.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return round(float(mod.NOMINAL["Walk"]), 4), round(float(mod.NOMINAL["Run"]), 4)


def set_part_pages(rig: dict) -> int:
    """Writes the atlas page (1-based) into every rig part and returns the page count. A part's own "atlas" wins;
    a part missing it takes the page whose atlases[k].parts lists it, else page 1. A mismatch is an error."""
    atlases = rig.get("atlases") or []
    pages = max(1, len(atlases))
    listed = {name: k for k, page in enumerate(atlases, start=1) for name in page.get("parts", [])}
    for name, info in rig["parts"].items():
        page = int(info.get("atlas", listed.get(name, 1)))
        if name in listed and listed[name] != page:
            sys.exit(f"{rig.get('id')}: part {name} has atlas {page} but atlases[{listed[name]}] lists it")
        if not 1 <= page <= pages:
            sys.exit(f"{rig.get('id')}: part {name} is on page {page}, the rig has {pages} page(s)")
        info["atlas"] = page
    return pages


def shown(path: Path) -> str:
    """A path for messages: vault-relative, work/... for the work folder (also outside the vault)."""
    for base, prefix in ((ROOT, ""), (WORK, "work/")):
        if path.is_relative_to(base):
            return prefix + path.relative_to(base).as_posix()
    return str(path)


def bundle(data: dict, a: dict, ledger: dict) -> dict:
    ident = a["id"]
    d = WORK / "assets" / "animals" / ident
    clip_files = [d / "anims" / f"{ident}_{c}.rbxmx" for c in CLIPS]
    missing = [p for p in [d / "rig.json", d / "anims.py"] + clip_files if not p.is_file()]
    if missing:
        sys.exit(f"{ident}: not built yet, missing {', '.join(shown(p) for p in missing)}"
                 " (use --only for the finished animals)")
    stale = [p.name for p in clip_files if p.stat().st_mtime < (d / "anims.py").stat().st_mtime]
    if stale:
        print(f"warning: {ident}: anims.py is newer than {', '.join(stale)} (re-run tools/anim/kfs.py?)",
              file=sys.stderr)
    rig = json.loads((d / "rig.json").read_text(encoding="utf-8"))
    pages = set_part_pages(rig)
    tex, decals = {}, {}
    for variant in VARIANTS:
        uris = []
        for page in range(1, pages + 1):
            key = page_key(ident, variant, page)
            entry = ledger.get(key)
            if resolved(entry):
                uris.append(f"rbxassetid://{entry['imageId']}")
            else:
                uris.append("")  # no JSON null inside arrays: Luau would get holes
                if entry:
                    decals[key] = entry["assetId"]
        tex[variant] = uris
    face = None
    expr = rig.get("expressions")
    if expr:
        if expr.get("part") not in rig["parts"]:
            sys.exit(f"{ident}: rig.json expressions part {expr.get('part')!r} is not a part of the rig")
        face_tex = {}
        for name in expr["names"]:
            if name == expr["default"]:
                continue
            uris = {}
            for variant in FACE_VARIANTS:
                key = face_key(ident, name, variant)
                entry = ledger.get(key)
                if resolved(entry):
                    uris[variant] = f"rbxassetid://{entry['imageId']}"
                else:
                    uris[variant] = ""
                    if entry:
                        decals[key] = entry["assetId"]
            face_tex[name] = uris
        face = {"part": expr["part"], "default": expr["default"], "names": list(expr["names"]), "tex": face_tex}
    icon = ledger.get(f"animals/{ident}/icon")
    if icon and not resolved(icon):
        decals[f"animals/{ident}/icon"] = icon["assetId"]
    model = ledger.get(f"animals/{ident}/model")
    walk, run = nominal(ident)
    # effect textures: fx "texture": "petal" -> ledger key fx/<Biome>/petal (a Decal);
    # resolved -> "textureUri" for the emitter, not yet -> its decal goes to "decals" for InstallBiomeAnimals "images"
    fx = []
    for f in a["fx"]:
        f = dict(f)
        name = f.pop("texture", None)
        if name:
            key = f"fx/{data['biome']}/{name}"
            entry = ledger.get(key)
            if resolved(entry):
                f["textureUri"] = f"rbxassetid://{entry['imageId']}"
            elif entry:
                decals[key] = entry["assetId"]
            else:
                print(f"warning: {ident}: {f['name']} wants texture {key}, not uploaded yet (built-in sparkle until then)",
                      file=sys.stderr)
        fx.append(f)
    b = {
        "id": ident, "name": a["name"], "rarity": a["rarity"], "rarityIndex": a["rarityIndex"], "rigType": a["rig"],
        "trait": a["trait"], "story": a["story"], "size": a["size"], "neon": a["neon"],
        "glass": a.get("glass", []), "fx": fx,
        "world": data["world"], "worldId": data["worldId"], "biome": data["biomeName"], "biomeId": data["biome"],
        "packNumber": data["biomeIndex"] * 100 + a["rarityIndex"],
        "packIndex": data["worldIndex"] * 1000 + data["biomeIndex"] * 10 + a["rarityIndex"],
        "walkClipSpeed": walk, "runClipSpeed": run,
        "model": model["assetId"] if model else None,  # null -> absent in Luau until the upload
        "icon": f"rbxassetid://{icon['imageId']}" if resolved(icon) else None,
        "pages": pages, "tex": tex, "decals": decals,
        "rigData": rig,
        "clips": {c: read_clip(f) for c, f in zip(CLIPS, clip_files)},
    }
    if face:
        b["face"] = face
    b["stamp"] = hashlib.sha1(json.dumps(b, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()
    return b


def parse_images(raw: str) -> dict:
    """--images JSON from InstallBiomeAnimals "images": {ledgerKey: imageId}; "", "[]" and "{}" = nothing
    (Roblox JSONEncode writes an empty table as [])."""
    if not raw.strip():
        return {}
    value = json.loads(raw)
    if value == [] or value is None:
        return {}
    if not isinstance(value, dict):
        sys.exit("--images must be a JSON object {ledgerKey: imageId}")
    return value


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("biome")
    ap.add_argument("--images", default="")
    ap.add_argument("--only", action="append", default=[], metavar="ID", help="bundle only this animal (repeat)")
    args = ap.parse_args()
    data = json.loads((BIOMES / args.biome / "animals.json").read_text(encoding="utf-8"))
    known = [a["id"] for a in data["animals"]]
    unknown = [i for i in args.only if i not in known]
    if unknown:
        sys.exit(f"--only: unknown animal(s) {', '.join(unknown)}; {args.biome} has {', '.join(known)}")
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    images = parse_images(args.images)
    stored = 0
    for key, image in images.items():
        if key in ledger and image:
            ledger[key]["imageId"] = int(image)
            ledger[key]["imageFor"] = ledger[key]["assetId"]  # valid only for this upload
            stored += 1
        else:
            print(f"warning: --images: {key} is not in the ledger (or has no image id), skipped", file=sys.stderr)
    # validate every selected animal before writing anything
    built = [(a["id"], bundle(data, a, ledger)) for a in data["animals"] if not args.only or a["id"] in args.only]
    if stored:
        atomic_write(LEDGER, json.dumps(ledger, indent=2, ensure_ascii=False) + "\n")
    for ident, b in built:
        out = BIOMES / args.biome / f"{ident}.json"
        atomic_write(out, json.dumps(b, separators=(",", ":"), allow_nan=False), Path(tempfile.gettempdir()))
        line = {"id": ident, "model": b["model"], "pages": b["pages"],
                "texturesMissing": sum(1 for v in b["tex"].values() for u in v if not u),
                "decalsToResolve": len(b["decals"]),
                "keys": {c: len(k["keyframes"]) for c, k in b["clips"].items()},
                "walkClipSpeed": b["walkClipSpeed"], "runClipSpeed": b["runClipSpeed"],
                "stamp": b["stamp"], "kb": round(out.stat().st_size / 1024)}
        if "face" in b:
            line["faces"] = b["face"]["names"]
            line["faceTexturesMissing"] = sum(1 for v in b["face"]["tex"].values() for u in v.values() if not u)
        print(json.dumps(line))


if __name__ == "__main__":
    main()
