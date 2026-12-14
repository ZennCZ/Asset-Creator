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
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import upload_common as UC  # noqa: E402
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
PRIVACY = UC.PRIVACY
MAX_DECAL = UC.MAX_DECAL
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]*$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")


def rel(path: Path) -> str:
    """A path for messages and the ledger: vault-relative, work/... for the work folder (also outside the vault)."""
    return UC.rel(path, ROOT, WORK)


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


png_size = UC.png_size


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
    return UC.read_ledger(LEDGER)


def write_ledger_atomic(ledger: dict) -> None:
    """The whole ledger -> work/assets/ledger.json through a temp file next to it + os.replace (keeps the file mode)."""
    UC.write_ledger_atomic(ledger, LEDGER)


def record(key: str, result: dict, kind: str, path: Path, digest: str, pack: str, source: str) -> None:
    """One upload -> its ledger entry (upload_common.record: sha1 / pack / privacy, old asset id under "replaced")."""
    UC.record(LEDGER, key, result, kind, rel(path), digest, pack, source)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--fx", metavar="Biome", help="also the biome's effect textures work/assets/fx/<slug>/*.png")
    ap.add_argument("--restricted-confirmed", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", choices=["model"], help="animals: the mesh only (effect textures are not affected)")
    args = ap.parse_args()
    if not args.restricted_confirmed and not args.dry_run:
        sys.exit(UC.GATE)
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
        for problem in problems:
            print(json.dumps({"key": prefix, "missing": problem}))
            blocked = True
        todo, counts, rows_blocked = UC.check_rows(rows, ledger, args.dry_run, rel)
        blocked = blocked or rows_blocked
        counts.update(pages=pages, items=len(rows), missing=counts["missing"] + len(problems))
        pending += [(*row, pack, source) for row in todo]
        summary.append((label, counts))

    if args.dry_run:
        for label, c in summary:
            if c["pages"] is None:
                head = "effect textures"
            else:
                head = "model only" if args.only == "model" else f"{c['pages']} page(s)"
            print(f"{label}: {head}, {c['items']} items, {c['upload']} to upload, {c['skip']} skip, "
                  f"{c['missing']} missing", file=sys.stderr)
        key_file = UC.key_file_present()  # existence only, never read here
        print(f"total: {len(pending)} to upload, blocked: {blocked}, api key file present: {key_file} "
              "(dry run: nothing uploaded, ledger unchanged)", file=sys.stderr)
        return
    if blocked:
        sys.exit("nothing uploaded: fix the missing files above first")

    UC.run_uploads(pending, "voxel animal", record)


if __name__ == "__main__":
    main()
