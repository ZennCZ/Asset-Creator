#!/usr/bin/env python3
"""Uploads exported voxel props (mesh + every atlas page) as RESTRICTED assets, ledger-safe.

    python3 -I tools/upload/prop_upload.py <slug> [<slug> ...] (--restricted-confirmed | --dry-run)
    python3 -I tools/upload/prop_upload.py <slug> [<slug> ...] --backfill [--dry-run]

GATE: run with --restricted-confirmed only after the owner confirmed in chat that Creator Dashboard -> Settings ->
Advanced -> "Restrict assets on creation" is ON (Open Use cannot be undone); without it nothing is uploaded.
Files (work/exports/prop/<slug>/, written by tools/prop/export.py): the one <Name>.fbx (Model) and every atlas*.png
except the masks atlas_keep* (Decal, a PNG of at most 1024 px), in page order atlas, atlas_p2, atlas_p3, ...
A slug is refused when its export_report.json is missing (the export never finished), when the folder no longer
passes the export check (tools/prop/export.py problems: a missing GLB/OBJ, a tris mismatch, a local path), when it
holds a texture that is not an atlas page (a non-voxel export) or an atlas page export_report.json does not list
(left over from an older export).
Ledger keys: props/<slug>/model, props/<slug>/atlas, props/<slug>/atlas_p<k> (+ sha1, pack "prop", privacy, source).
A file whose sha1 matches its ledger entry is skipped. Every selected file is checked before the first upload: when
one is missing or wrong, nothing is uploaded. Uploads run one after another; each result is written into
work/assets/ledger.json at once through a temp file + os.replace; a re-upload keeps the old asset id under "replaced".
The API key is never read in a dry run or a back-fill and never printed (tools/upload/opencloud.py).
stdout: one JSON line per file ({"key", "missing" | "skip" | "would_upload" | "assetId" | "error"}); the summary of
a dry run goes to stderr.

--backfill (one-off, uploads nothing, needs no key): props uploaded by hand with opencloud.py have ledger entries
without sha1 / pack / privacy, so a normal run would upload them again. The back-fill adds the three fields to such
an entry when it still names this file and the file was not written after the entry's upload day (the uploaded bytes
are not known, so a re-export on the upload day itself cannot be told apart: run it only when the export is the one
that was uploaded). Entries that already have a sha1 are left alone. With --dry-run it only prints what it would do.
Lines: {"key", "backfill" | "would_backfill" | "backfill_refused" | "has_sha1" | "no_entry" | "missing"}.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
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
EXPORTS = WORK / "exports" / "prop"
PACK = "prop"
SOURCE = "tools/voxel + tools/prop (original), prop pack, Restricted"
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ATLAS_RE = re.compile(r"^atlas(?:_p([1-9][0-9]*))?$")
REPORT = "export_report.json"


def rel(path: Path) -> str:
    return UC.rel(path, ROOT, WORK)


def _export_check():
    """tools/prop/export.py problems(), loaded under its own name (no clash with any other 'export' module)."""
    spec = importlib.util.spec_from_file_location("prop_export", ROOT / "tools" / "prop" / "export.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.problems


def _private() -> list[str]:
    home = Path.home()
    return [str(ROOT), str(home), "/" + home.name + "/", "/Users/", "C:\\Users\\", "/home/"]


def _page(stem: str) -> int:
    m = ATLAS_RE.match(stem)
    return int(m.group(1) or 1)


def items(slug: str) -> tuple[list, str, list[str]]:
    """(rows (path, asset type, display name, ledger key), object name, problems that block the upload)."""
    d = EXPORTS / slug
    report_file = d / REPORT
    if not report_file.is_file():
        return [], "", [f"{slug}: missing {rel(report_file)}; run tools/prop/export.py until it prints EXPORT OK"]
    try:
        report = json.loads(report_file.read_text(encoding="utf-8"))
    except ValueError as e:
        return [], "", [f"{slug}: {rel(report_file)} is not valid JSON ({e})"]
    if not isinstance(report, dict):
        return [], "", [f"{slug}: {rel(report_file)} is not a JSON object"]
    fbx = sorted(d.glob("*.fbx"))
    if len(fbx) != 1:
        return [], "", [f"{slug}: expected one <Name>.fbx in {rel(d)}/, found {len(fbx)}"]
    name = fbx[0].stem
    problems = [f"{slug}: export check: {p}" for p in _export_check()(d, name, report, _private())]
    textures = report.get("textures", [])
    problems += [f"{slug}: texture {t} is not an atlas page (only voxel props are uploaded)"
                 for t in textures if not (t.endswith(".png") and ATLAS_RE.match(t[:-4]))]
    rows = [(fbx[0], "Model", f"{name} (voxel prop)", f"props/{slug}/model")]
    pages = []
    for p in sorted(d.glob("atlas*.png")):
        if p.name.startswith("atlas_keep"):
            continue
        if not ATLAS_RE.match(p.stem):
            problems.append(f"{slug}: {p.name} is not an atlas page name (atlas.png, atlas_p<k>.png)")
        elif "textures" in report and p.name not in textures:
            problems.append(f"{slug}: {p.name} is not in {REPORT} (left over from an older export?)")
        else:
            pages.append(p)
    for p in sorted(pages, key=lambda p: _page(p.stem)):
        rows.append((p, "Decal", f"{name} {p.stem}", f"props/{slug}/{p.stem}"))
    return rows, name, problems


def backfill(groups, ledger: dict, dry_run: bool) -> None:
    """Adds sha1 / pack / privacy to hand-made ledger entries that still name the same, unchanged file."""
    changed = 0
    for slug, rows, name, problems in groups:
        for path, kind, display, key in rows:
            entry = ledger.get(key)
            if not isinstance(entry, dict) or not entry.get("assetId"):
                print(json.dumps({"key": key, "no_entry": rel(path)}))
                continue
            if entry.get("sha1"):
                print(json.dumps({"key": key, "has_sha1": entry["sha1"]}))
                continue
            why = None
            if entry.get("file") != rel(path):
                why = f"the entry names {entry.get('file')}, not {rel(path)}"
            elif entry.get("type") != kind:
                why = f"the entry is a {entry.get('type')}, not a {kind}"
            else:
                try:
                    uploaded = dt.date.fromisoformat(str(entry.get("uploaded")))
                except ValueError:
                    uploaded = None
                written = dt.date.fromtimestamp(path.stat().st_mtime)
                if uploaded is None:
                    why = f"the entry has no upload date ({entry.get('uploaded')!r})"
                elif written > uploaded:
                    why = f"{rel(path)} was written on {written}, after the upload on {uploaded}"
            if why:
                print(json.dumps({"key": key, "backfill_refused": why}))
                continue
            digest = UC.sha1(path)
            print(json.dumps({"key": key, ("would_backfill" if dry_run else "backfill"): digest}))
            entry.update({"sha1": digest, "pack": PACK, "privacy": UC.PRIVACY})
            changed += 1
    if dry_run:
        print(f"back-fill: {changed} entr{'y' if changed == 1 else 'ies'} would change (dry run: ledger unchanged)",
              file=sys.stderr)
    elif changed:
        UC.write_ledger_atomic(ledger, LEDGER)
        print(f"back-fill: {changed} entr{'y' if changed == 1 else 'ies'} updated in {rel(LEDGER)}", file=sys.stderr)
    else:
        print("back-fill: nothing to change", file=sys.stderr)


def record(key: str, result: dict, kind: str, path: Path, digest: str, pack: str, source: str) -> None:
    UC.record(LEDGER, key, result, kind, rel(path), digest, pack, source)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Upload exported voxel props (work/exports/prop/<slug>/).")
    ap.add_argument("slugs", nargs="+")
    ap.add_argument("--restricted-confirmed", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--backfill", action="store_true",
                    help="one-off: add sha1/pack/privacy to hand-made ledger entries of unchanged files; no upload")
    args = ap.parse_args(argv)
    if args.backfill and args.restricted_confirmed:
        ap.error("--backfill uploads nothing: use it alone or with --dry-run")
    if not args.restricted_confirmed and not args.dry_run and not args.backfill:
        sys.exit(UC.GATE)
    bad = [s for s in args.slugs if not SLUG_RE.match(s) or not (EXPORTS / s).is_dir()]
    if bad:
        sys.exit(f"unknown prop slug(s): {', '.join(bad)} (expected a folder {rel(EXPORTS)}/<slug>/ "
                 "from tools/prop/export.py)")
    if not LEDGER.is_file():
        sys.exit(f"missing {rel(LEDGER)}: run python3 _tools/setup.py first")

    groups = [(slug, *items(slug)) for slug in args.slugs]
    ledger = UC.read_ledger(LEDGER)
    pending, blocked, summary = [], False, []
    for slug, rows, name, problems in groups:
        for problem in problems:
            print(json.dumps({"key": f"props/{slug}", "missing": problem}))
            blocked = True
        if args.backfill:
            continue
        todo, counts, rows_blocked = UC.check_rows(rows, ledger, args.dry_run, rel)
        blocked = blocked or rows_blocked
        counts.update(name=name, pages=len(rows) - 1 if rows else 0, items=len(rows),
                      missing=counts["missing"] + len(problems))
        pending += [(*row, PACK, SOURCE) for row in todo]
        summary.append((slug, counts))

    if args.backfill:
        if blocked:
            sys.exit("nothing back-filled: fix the problems above first")
        backfill(groups, ledger, args.dry_run)
        return
    if args.dry_run:
        for slug, c in summary:
            print(f"{slug}: {c['name'] or '?'}, {c['pages']} page(s), {c['items']} items, {c['upload']} to upload, "
                  f"{c['skip']} skip, {c['missing']} missing", file=sys.stderr)
        print(f"total: {len(pending)} to upload, blocked: {blocked}, api key file present: {UC.key_file_present()} "
              "(dry run: nothing uploaded, ledger unchanged)", file=sys.stderr)
        return
    if blocked:
        sys.exit("nothing uploaded: fix the missing files above first")
    UC.run_uploads(pending, "voxel prop", record)


if __name__ == "__main__":
    main()
