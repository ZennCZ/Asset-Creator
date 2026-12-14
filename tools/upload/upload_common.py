"""Shared pieces of the batch uploaders (biome_upload.py, prop_upload.py): path display, image check, sha1,
the per-file check before any upload, the upload loop and the atomic ledger write with sha1 / pack / privacy.

Nothing here reads the API key: only opencloud.upload does, and only run_uploads calls it.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import opencloud  # noqa: E402

PRIVACY = "Restricted (account setting)"
MAX_DECAL = 1024  # Roblox downscales larger images; atlas pages are capped at 1024 (voxlib maxAtlas)
GATE = "GATE: the owner must confirm 'Restrict assets on creation' first (--restricted-confirmed)."


def rel(path: Path, root: Path, work: Path) -> str:
    """A path for messages and the ledger: vault-relative, work/... for the work folder (also outside the vault)."""
    for base, prefix in ((root, ""), (work, "work/")):
        if path.is_relative_to(base):
            return prefix + path.relative_to(base).as_posix()
    return str(path)


def png_size(path: Path) -> tuple[int, int] | None:
    head = path.read_bytes()[:24]
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def decal_problem(path: Path, shown: str) -> str | None:
    """None when the file is a PNG of at most MAX_DECAL px on its longer side, else the message."""
    size = png_size(path)
    if size is None or max(size) > MAX_DECAL:
        return f"{shown}: not a PNG of at most {MAX_DECAL} px ({size})"
    return None


def sha1(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def read_ledger(ledger_path: Path) -> dict:
    return json.loads(ledger_path.read_text(encoding="utf-8"))


def write_ledger_atomic(ledger: dict, ledger_path: Path) -> None:
    """The whole ledger -> ledger_path through a temp file next to it + os.replace (keeps the file mode)."""
    text = json.dumps(ledger, indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=f".{ledger_path.name}.", suffix=".tmp", dir=str(ledger_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, ledger_path.stat().st_mode & 0o777)
        os.replace(tmp, ledger_path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def record(ledger_path: Path, key: str, result: dict, kind: str, file: str, digest: str, pack: str,
           source: str) -> None:
    """One upload -> its ledger entry (the fields of opencloud.write_ledger + sha1 / pack / privacy), one atomic
    write. A previous asset id of the same key (file changed) moves to "replaced" with its image id."""
    ledger = read_ledger(ledger_path)  # fresh: another tool may have written the ledger meanwhile
    entry = ledger.get(key, {})
    if entry.get("assetId") and entry["assetId"] != result["assetId"]:
        old = {f: entry.pop(f) for f in ("assetId", "sha1", "uploaded", "moderation", "imageId", "imageFor")
               if f in entry}
        entry.setdefault("replaced", []).append(old)
    entry.update({
        "assetId": result["assetId"],
        "type": kind,
        "file": file,
        "source": source,
        "uploaded": dt.date.today().isoformat(),
        "sha1": digest,
        "pack": pack,
        "privacy": PRIVACY,
    })
    if result.get("moderation"):
        entry["moderation"] = result["moderation"]
    ledger[key] = entry
    write_ledger_atomic(ledger, ledger_path)


def check_rows(rows, ledger: dict, dry_run: bool, shown) -> tuple[list, dict, bool]:
    """Every (path, asset type, display name, ledger key) is checked and printed as one JSON line: "missing" (file
    absent or a Decal that is not a small PNG), "skip" (its sha1 matches the ledger entry) or, in a dry run,
    "would_upload". -> (pending (path, kind, display, key, sha1), counts {upload, skip, missing}, blocked)."""
    pending, counts, blocked = [], {"upload": 0, "skip": 0, "missing": 0}, False
    for path, kind, display, key in rows:
        if not path.is_file():
            print(json.dumps({"key": key, "missing": shown(path)}))
            counts["missing"] += 1
            blocked = True
            continue
        if kind == "Decal":
            problem = decal_problem(path, shown(path))
            if problem:
                print(json.dumps({"key": key, "missing": problem}))
                counts["missing"] += 1
                blocked = True
                continue
        digest = sha1(path)
        if ledger.get(key, {}).get("sha1") == digest:
            print(json.dumps({"key": key, "skip": ledger[key]["assetId"]}))
            counts["skip"] += 1
            continue
        counts["upload"] += 1
        pending.append((path, kind, display, key, digest))
        if dry_run:
            print(json.dumps({"key": key, "would_upload": shown(path), "type": kind, "bytes": path.stat().st_size}))
    return pending, counts, blocked


def key_file_present() -> bool:
    """Whether an API key is configured: existence only, the key is never read here."""
    return bool(os.environ.get("ROBLOX_API_KEY", "").strip()) or opencloud.CFG.api_key_file().is_file()


def run_uploads(pending, what: str, save) -> None:
    """Uploads (path, kind, display, key, sha1, pack, source) one after another; prints one JSON line per file and
    calls save(key, result, kind, path, sha1, pack, source) at once. Stops at the first failure (exit 1; a ledger
    write that fails after an upload: exit 2, with the asset id on stderr)."""
    for path, kind, display, key, digest, pack, source in pending:
        result = opencloud.upload(path, kind, display, f"{display} - {what}")
        if "assetId" not in result:
            print(json.dumps({"key": key, "error": result}), flush=True)
            sys.exit(1)
        print(json.dumps({"key": key, "assetId": result["assetId"], "moderation": result.get("moderation")}),
              flush=True)
        try:
            save(key, result, kind, path, digest, pack, source)
        except Exception as e:
            print(f"ledger not updated: assetId {result['assetId']} ({e})", file=sys.stderr)
            sys.exit(2)
