#!/usr/bin/env python3
"""Move a pre-part-A vault into the Asset Creator layout. Prints the plan; moves only with --apply; never deletes.

    python3 _tools/migrate.py            # dry run: what would move where
    python3 _tools/migrate.py --apply    # move, then write work/migration-log.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOVES = [
    ("assets", "work/assets"), ("biomes", "work/biomes"), ("exports", "work/exports"),
    ("pipeline.config.json", "work/pipeline.config.json"), ("Decisions.md", "work/Decisions.md"),
    ("Open Questions.md", "work/Open Questions.md"), ("90 Journal", "work/journal"),
    ("20 Animals", "work/notes/animals"), ("Lessons.md", "core/Lessons.md"), ("Symptoms.md", "core/Symptoms.md"),
    ("000 Start Here.md", "00 Start/000 Start Here.md"),
    ("07 Grading", "core/07 Grading"), ("08 Exports", "core/08 Exports"), ("09 Roblox", "core/09 Roblox"),
    ("10 Skills and Tools", "core/10 Skills and Tools"),
] + [(d, f"packs/animal/{d}") for d in ("01 Character and Story", "02 References and Sheets", "03 Voxel Model",
                                         "04 Mutations", "05 Animation", "06 VFX")]


def _there(p: Path) -> bool:
    return p.exists() or p.is_symlink()


def tally(root: Path) -> tuple[int, int]:
    files = [p for p in root.rglob("*") if p.is_file()]
    return len(files), sum(p.stat().st_size for p in files)


def plan(root: Path = ROOT) -> list[tuple[str, str, str]]:
    """One (status, src, dst) per move. A target is BLOCKED only if that exact path exists;
    an existing parent such as work/ is fine."""
    out = []
    for src, dst in MOVES:
        if not _there(root / src):
            out.append(("skip", src, dst))
        elif _there(root / dst):
            out.append(("BLOCKED", src, dst))
        else:
            out.append(("move", src, dst))
    return out


def _fix_config(root: Path) -> None:
    """Rewrite only the old literal scoreLog value; anything else (no scoreLog, unreadable JSON) stays as it was."""
    cfg = root / "work" / "pipeline.config.json"
    if not cfg.is_file():
        return
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        return
    if isinstance(data, dict) and data.get("scoreLog") == "assets/scores.jsonl":
        data["scoreLog"] = "work/assets/scores.jsonl"
        fd, tmp = tempfile.mkstemp(prefix=".pipeline.config.", suffix=".tmp", dir=cfg.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(data, indent=2) + "\n")
            os.replace(tmp, cfg)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise


def _log_path(root: Path) -> Path:
    """work/migration-log.json, or the next free numbered name so an earlier log is never overwritten."""
    path, n = root / "work" / "migration-log.json", 2
    while _there(path):
        path, n = root / "work" / f"migration-log-{n}.json", n + 1
    return path


def apply(root: Path = ROOT) -> list[tuple[str, str, str]]:
    steps = plan(root)
    blocked = [s for s in steps if s[0] == "BLOCKED"]
    if blocked:
        raise SystemExit("Nothing moved. Targets already exist: "
                         + "; ".join(f"{s} -> {d}" for _, s, d in blocked))
    if not any(s[0] == "move" for s in steps):
        return steps
    before = tally(root)
    done: list[tuple[str, str, str]] = []
    error = None
    try:
        for step in steps:
            status, src, dst = step
            if status == "move":
                (root / dst).parent.mkdir(parents=True, exist_ok=True)
                os.rename(root / src, root / dst)  # same filesystem only: no copy+delete fallback
            done.append(step)
        _fix_config(root)
    except BaseException as exc:
        error = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        after = tally(root)
        log = {"date": date.today().isoformat(), "moves": [list(s) for s in done if s[0] == "move"],
               "plan": [list(s) for s in steps], "files": [before[0], after[0]], "bytes": [before[1], after[1]]}
        if error:
            log["error"] = error
        (root / "work").mkdir(exist_ok=True)
        _log_path(root).write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return steps


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    ap = argparse.ArgumentParser(description="Move an old vault into the Asset Creator layout.")
    ap.add_argument("--apply", action="store_true", help="really move (default: dry run)")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    steps = apply(root) if args.apply else plan(root)
    for status, src, dst in steps:
        print(f"{status:8} {src} -> {dst}")
    if not any(s[0] == "move" for s in steps):
        print("nothing to move")
    else:
        print("moved" if args.apply else "dry run: nothing moved; run with --apply after the user agrees")
    return 0


if __name__ == "__main__":
    sys.exit(main())
