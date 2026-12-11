#!/usr/bin/env python3
"""Uploads biome pack animals (mesh, every atlas page per mutation, icon) and a biome's effect textures as RESTRICTED
assets, ledger-safe.

    python3 -I tools/upload/biome_upload.py [<Id> ...] [--fx <Biome>] (--restricted-confirmed | --dry-run)
                                            [--only model]

GATE: run with --restricted-confirmed only after the owner confirmed in chat that Creator Dashboard -> Settings ->
Advanced -> "Restrict assets on creation" is ON (Open Use cannot be undone); without it nothing is uploaded.
Pack: the biome whose work/biomes/<Biome>/animals.json lists the animal (its "biome");
an id listed in no animals.json stops the run. The ledger "pack" and "source" follow that biome per animal.
Files (work/assets/animals/<Id>/): <Id>.fbx (Model), atlas[_<Variant>][_p<k>].png for Base / Golden / Crystal / Tint /
Spectral on every atlas page (Decal; the page count comes from rig.json "atlases"), icon.png (Decal). Never the clips
(not uploaded), never the masks (atlas_keep*), never the mutation icons. --only model limits the animals to the mesh.
--fx <Biome> (with animal ids or alone): every work/assets/fx/<slug>/*.png (slug from work/biomes/<Biome>/pack.json) as a
Decal, ledger key fx/<Biome>/<file name without .png>, pack <Biome>; they follow the same checks as the icon.
Face expressions (rig.json "expressions", 2026-12-02): every non-default expression's face_<Name>.png (Base) and
face_<Name>_<Variant>.png for Golden / Crystal / Spectral (Decal, like an atlas page; no Tint: Rainbow keeps the default
face), ledger key animals/<Id>/face_<Name>_<Variant>. Animals without "expressions" upload exactly as before.
Ledger keys: animals/<Id>/model, animals/<Id>/atlas_<Variant>[_p<k>], animals/<Id>/face_<Name>_<Variant>,
animals/<Id>/icon, fx/<Biome>/<stem> (+ sha1, pack, privacy). A file whose sha1 matches its ledger entry is skipped. Every selected file is checked before the first upload: when
one is missing (or a page is wrong), nothing is uploaded. Uploads run one after another; each result is written into
work/assets/ledger.json at once through a temp file + os.replace; a re-upload keeps the old asset id under "replaced".
The API key is never read in a dry run and never printed (tools/upload/opencloud.py).
stdout: one JSON line per file ({"key", "missing" | "skip" | "would_upload" | "assetId" | "error"}); the summary of
a dry run goes to stderr.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import opencloud  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402

ROOT = HERE.parents[1]
WORK = CFG.WORK
LEDGER = WORK / "assets" / "ledger.json"
PACKS = WORK / "biomes"
VARIANTS = ("Base", "Golden", "Crystal", "Tint", "Spectral")
FACE_VARIANTS = ("Base", "Golden", "Crystal", "Spectral")  # face expressions: no Tint (Rainbow keeps the default face)
ANIMAL_SOURCE = "tools/voxel + tools/anim (original), biome pack {pack}, Restricted"
FX_SOURCE = "tools/fx/make_fx_textures.py (original, Pillow), biome pack {pack}, Restricted"
PRIVACY = "Restricted (account setting)"
MAX_DECAL = 1024  # Roblox downscales larger images; atlas pages are capped at 1024 (voxlib maxAtlas)
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]*$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")


def rel(path: Path) -> str:
    """A path for messages and the ledger: vault-relative, work/... for the work folder (also outside the vault)."""
    for base, prefix in ((ROOT, ""), (WORK, "work/")):
        if path.is_relative_to(base):
            return prefix + path.relative_to(base).as_posix()
    return str(path)


def pack_of(animal_id: str) -> str:
    """The biome whose work/biomes/<Biome>/animals.json lists the animal; SystemExit when none (or 2+) do."""
    found = []
    for path in sorted(PACKS.glob("*/animals.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if any(a.get("id") == animal_id for a in data.get("animals", [])):
            found.append(data.get("biome") or path.parent.name)
    if len(found) != 1:
        where = "no" if not found else f"{len(found)} ({', '.join(found)})"
        raise SystemExit(f"{animal_id}: listed in {where} work/biomes/*/animals.json; "
                         "the biome pack must be unique")
    return found[0]


def fx_dir(biome: str) -> Path:
    """work/assets/fx/<slug>/ of a biome pack (slug from work/biomes/<Biome>/pack.json); SystemExit for an unknown biome."""
    pack_json = PACKS / biome / "pack.json"
    if not ID_RE.match(biome) or not pack_json.is_file():
        raise SystemExit(f"unknown biome: {biome} (expected {rel(PACKS)}/<Biome>/pack.json)")
    slug = json.loads(pack_json.read_text(encoding="utf-8")).get("slug", "")
    if not isinstance(slug, str) or not SLUG_RE.match(slug):
        raise SystemExit(f"{rel(pack_json)}: bad slug {slug!r}")
    return WORK / "assets" / "fx" / slug


def fx_files(biome: str) -> list[tuple[str, Path]]:
    """(ledger key fx/<Biome>/<stem>, path) for every work/assets/fx/<slug>/*.png, sorted by file name."""
    return [(f"fx/{biome}/{p.stem}", p) for p in sorted(fx_dir(biome).glob("*.png"))]


def png_size(path: Path) -> tuple[int, int] | None:
    head = path.read_bytes()[:24]
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def page_count(d: Path, ident: str) -> tuple[int, list[str]]:
    """Atlas pages from rig.json "atlases" (1 when absent); page k must be atlas.png / atlas_p<k>.png."""
    rig = json.loads((d / "rig.json").read_text(encoding="utf-8"))
    atlases = rig.get("atlases") or []
    problems = []
    for k, page in enumerate(atlases, start=1):
        expected = "atlas.png" if k == 1 else f"atlas_p{k}.png"
        if page.get("file", expected) != expected:
            problems.append(f"{ident}: rig.json atlases[{k}] is {page.get('file')}, expected {expected}")
    return max(1, len(atlases)), problems


def face_rows(d: Path, ident: str) -> tuple[list, list[str]]:
    """(rows, problems) of the face expression textures (rig.json "expressions"); ([], []) without them."""
    e = json.loads((d / "rig.json").read_text(encoding="utf-8")).get("expressions")
    if not e:
        return [], []
    rows, problems = [], []
    for name in e.get("names", []):
        if name == e.get("default"):
            continue
        if not ID_RE.match(name):
            problems.append(f"{ident}: rig.json expression name {name!r} is not letters and digits")
            continue
        for variant in FACE_VARIANTS:
            file = f"face_{name}.png" if variant == "Base" else f"face_{name}_{variant}.png"
            rows.append((d / file, "Decal", f"{ident} face {name} {variant}", f"animals/{ident}/face_{name}_{variant}"))
    return rows, problems


def items(ident: str, only: str | None):
    """(path, asset type, display name, ledger key) per file, plus problems that block the upload."""
    d = WORK / "assets" / "animals" / ident
    rows = [(d / f"{ident}.fbx", "Model", f"{ident} (voxel animal)", f"animals/{ident}/model")]
    if only == "model":
        return rows, 0, []
    if not (d / "rig.json").is_file():
        return rows, 0, [f"{ident}: missing {rel(d / 'rig.json')} (page count unknown)"]
    pages, problems = page_count(d, ident)
    for variant in VARIANTS:
        stem = "atlas" if variant == "Base" else f"atlas_{variant}"
        for page in range(1, pages + 1):
            suffix = "" if page == 1 else f"_p{page}"
            rows.append((d / f"{stem}{suffix}.png", "Decal", f"{ident} atlas {variant}{suffix}",
                         f"animals/{ident}/atlas_{variant}{suffix}"))
    faces, face_problems = face_rows(d, ident)
    rows += faces
    problems += face_problems
    rows.append((d / "icon.png", "Decal", f"{ident} icon", f"animals/{ident}/icon"))
    return rows, pages, problems


def read_ledger() -> dict:
    return json.loads(LEDGER.read_text(encoding="utf-8"))


def write_ledger_atomic(ledger: dict) -> None:
    """The whole ledger -> work/assets/ledger.json through a temp file next to it + os.replace (keeps the file mode)."""
    text = json.dumps(ledger, indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=f".{LEDGER.name}.", suffix=".tmp", dir=str(LEDGER.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, LEDGER.stat().st_mode & 0o777)
        os.replace(tmp, LEDGER)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def record(key: str, result: dict, kind: str, path: Path, digest: str, pack: str, source: str) -> None:
    """One upload -> its ledger entry (the fields of opencloud.write_ledger + sha1 / pack / privacy), one atomic
    write. A previous asset id of the same key (file changed) moves to "replaced" with its image id."""
    ledger = read_ledger()  # fresh: another tool may have written the ledger meanwhile
    entry = ledger.get(key, {})
    if entry.get("assetId") and entry["assetId"] != result["assetId"]:
        old = {f: entry.pop(f) for f in ("assetId", "sha1", "uploaded", "moderation", "imageId", "imageFor")
               if f in entry}
        entry.setdefault("replaced", []).append(old)
    entry.update({
        "assetId": result["assetId"],
        "type": kind,
        "file": rel(path),
        "source": source,
        "uploaded": dt.date.today().isoformat(),
        "sha1": digest,
        "pack": pack,
        "privacy": PRIVACY,
    })
    if result.get("moderation"):
        entry["moderation"] = result["moderation"]
    ledger[key] = entry
    write_ledger_atomic(ledger)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--fx", metavar="Biome", help="also the biome's effect textures work/assets/fx/<slug>/*.png")
    ap.add_argument("--restricted-confirmed", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", choices=["model"], help="animals: the mesh only (effect textures are not affected)")
    args = ap.parse_args()
    if not args.restricted_confirmed and not args.dry_run:
        sys.exit("GATE: the owner must confirm 'Restrict assets on creation' first (--restricted-confirmed).")
    if not args.ids and not args.fx:
        ap.error("give animal id(s) and/or --fx <Biome>")
    bad = [i for i in args.ids if not ID_RE.match(i) or not (WORK / "assets" / "animals" / i).is_dir()]
    if bad:
        sys.exit(f"unknown animal id(s): {', '.join(bad)} (expected a folder work/assets/animals/<Id>/)")

    # every pack and effect folder is resolved before the first line of output (a bad one stops the run)
    groups = []  # (label, ledger key prefix, rows, pages or None, problems, pack, source)
    for ident, pack in [(i, pack_of(i)) for i in args.ids]:
        rows, pages, problems = items(ident, args.only)
        groups.append((ident, f"animals/{ident}", rows, pages, problems, pack, ANIMAL_SOURCE.format(pack=pack)))
    if args.fx:
        rows = [(path, "Decal", f"{args.fx} fx {path.stem}", key) for key, path in fx_files(args.fx)]
        problems = [] if rows else [f"fx {args.fx}: no effect textures (*.png) in {rel(fx_dir(args.fx))}/"]
        groups.append((f"fx/{args.fx}", f"fx/{args.fx}", rows, None, problems, args.fx,
                       FX_SOURCE.format(pack=args.fx)))

    ledger = read_ledger()
    pending, blocked, summary = [], False, []
    for label, prefix, rows, pages, problems, pack, source in groups:
        counts = {"pages": pages, "items": len(rows), "upload": 0, "skip": 0, "missing": 0}
        for problem in problems:
            print(json.dumps({"key": prefix, "missing": problem}))
            counts["missing"] += 1
            blocked = True
        for path, kind, display, key in rows:
            if not path.is_file():
                print(json.dumps({"key": key, "missing": rel(path)}))
                counts["missing"] += 1
                blocked = True
                continue
            if kind == "Decal":
                size = png_size(path)
                if size is None or max(size) > MAX_DECAL:
                    print(json.dumps({"key": key, "missing": f"{rel(path)}: not a PNG of at most {MAX_DECAL} px "
                                                             f"({size})"}))
                    counts["missing"] += 1
                    blocked = True
                    continue
            digest = hashlib.sha1(path.read_bytes()).hexdigest()
            if ledger.get(key, {}).get("sha1") == digest:
                print(json.dumps({"key": key, "skip": ledger[key]["assetId"]}))
                counts["skip"] += 1
                continue
            counts["upload"] += 1
            pending.append((path, kind, display, key, digest, pack, source))
            if args.dry_run:
                print(json.dumps({"key": key, "would_upload": rel(path), "type": kind,
                                  "bytes": path.stat().st_size}))
        summary.append((label, counts))

    if args.dry_run:
        for label, c in summary:
            if c["pages"] is None:
                head = "effect textures"
            else:
                head = "model only" if args.only == "model" else f"{c['pages']} page(s)"
            print(f"{label}: {head}, {c['items']} items, {c['upload']} to upload, {c['skip']} skip, "
                  f"{c['missing']} missing", file=sys.stderr)
        key_file = bool(os.environ.get("ROBLOX_API_KEY", "").strip()) or opencloud.CFG.api_key_file().is_file()  # existence only, never read here
        print(f"total: {len(pending)} to upload, blocked: {blocked}, api key file present: {key_file} "
              "(dry run: nothing uploaded, ledger unchanged)", file=sys.stderr)
        return
    if blocked:
        sys.exit("nothing uploaded: fix the missing files above first")

    for path, kind, display, key, digest, pack, source in pending:
        result = opencloud.upload(path, kind, display, f"{display} - voxel animal")
        if "assetId" not in result:
            print(json.dumps({"key": key, "error": result}), flush=True)
            sys.exit(1)
        print(json.dumps({"key": key, "assetId": result["assetId"], "moderation": result.get("moderation")}),
              flush=True)
        try:
            record(key, result, kind, path, digest, pack, source)
        except Exception as e:
            print(f"ledger not updated: assetId {result['assetId']} ({e})", file=sys.stderr)
            sys.exit(2)


if __name__ == "__main__":
    main()
