"""Rebuild ROUTER.md from the notes' frontmatter, or check the vault.

    python3 _tools/index.py            # writes ROUTER.md
    python3 _tools/index.py --check    # prints every problem, exit code 1 when there is one
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vaultlib as V  # noqa: E402
import packs as PK  # noqa: E402

REQUIRED = ("stage", "summary", "updated")
NO_ORPHAN_CHECK = ("work/journal/", "99 Archive/")


def stage_of(note: V.Note) -> str:
    if note.meta.get("stage"):
        return str(note.meta["stage"])
    parts = note.rel.split("/")
    return parts[0] if len(parts) > 1 else "root"


def build_router(notes: list[V.Note]) -> str:
    by_stage: dict[str, list[V.Note]] = defaultdict(list)
    by_tag: dict[str, set[str]] = defaultdict(set)
    for n in notes:
        by_stage[stage_of(n)].append(n)
        tags = n.meta.get("tags") or []
        for tag in tags if isinstance(tags, list) else [tags]:
            by_tag[tag].add(n.title)
    out = [
        "# ROUTER (generated, do not edit)",
        "",
        "Made by `python3 _tools/index.py` from every note's frontmatter. Read `AGENTS.md` first.",
        "Search instead of reading: `python3 _tools/find.py \"<task in plain words>\"` prints the 3 best notes' tl;dr.",
        "`python3 _tools/find.py --read \"<note>\" \"<heading words>\"` prints one section.",
        "",
        "## Notes by stage",
    ]
    for stage in sorted(by_stage):
        out += ["", f"### {stage}"]
        for n in sorted(by_stage[stage], key=lambda x: x.title):
            out.append(f"- [[{n.title}]]: {n.meta.get('summary') or '(no summary)'}")
    out += ["", "## Keywords"]
    for tag in sorted(by_tag):
        out.append(f"- **{tag}**: " + ", ".join(f"[[{t}]]" for t in sorted(by_tag[tag])))
    return "\n".join(out) + "\n"


def resolve(target: str, titles: dict[str, str], files: dict[str, str]) -> tuple[str, bool] | None:
    """[[target]] -> (note title or file name, is_note), or None. Case-insensitive; note titles win over file
    names; a name ending in .md means the note without .md."""
    name = Path(target).name.lower()
    if name in titles:
        return titles[name], True
    if name.endswith(".md") and name[:-3] in titles:
        return titles[name[:-3]], True
    if name in files:
        return files[name], False
    return None


def check(notes: list[V.Note], root: Path) -> list[str]:
    raw_titles, raw_files = V.link_targets(root)
    titles = {t.lower(): t for t in raw_titles}
    files = {f.lower(): f for f in raw_files}
    starters = {f.stem.lower(): f.stem for f in (root / "_templates" / "work").rglob("*.md")}
    starter_links: list[str] = []      # links to starter notes that work/ does not hold yet (before --init)
    inbound: dict[str, int] = defaultdict(int)
    problems = []
    for n in notes:
        if not n.tldr:
            problems.append(f"{n.rel}: missing > [!tldr]")
        for key in REQUIRED:
            if not n.meta.get(key):
                problems.append(f"{n.rel}: missing frontmatter '{key}'")
        if n.lines > V.MAX_LINES:
            problems.append(f"{n.rel}: {n.lines} lines (max {V.MAX_LINES}), split it into smaller notes")
        if n.meta.get("status") == "stub":
            problems.append(f"{n.rel}: stub, write the content")
        for target in n.links:
            hit = resolve(target, titles, files)
            if not hit and Path(target).name.lower().removesuffix(".md") in starters:
                starter_links.append(starters[Path(target).name.lower().removesuffix(".md")])
            elif not hit:
                problems.append(f"{n.rel}: broken link [[{target}]]")
            elif hit[1] and hit[0] != n.title:
                inbound[hit[0]] += 1
    for n in notes:
        parts = n.rel.split("/")
        if len(parts) > 1 and not n.rel.startswith(NO_ORPHAN_CHECK) and inbound[n.title] == 0:
            problems.append(f"{n.rel}: orphan, no note links to it (link it from its stage hub)")
    if starter_links:
        names = ", ".join(sorted(set(starter_links)))
        problems.append(f"work/: no starter notes yet ({len(starter_links)} links to {names}): "
                        "run python3 _tools/vault_profile.py --init")
    problems += PK.problems(root)
    return problems


def main(argv: list[str] | None = None, root: Path = V.ROOT) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Rebuild ROUTER.md or check the vault.")
    ap.add_argument("--check", action="store_true", help="list problems instead of writing ROUTER.md")
    args = ap.parse_args(argv)
    notes = V.iter_notes(root, all_packs=args.check)
    if args.check:
        problems = check(notes, root)
        for p in problems:
            print(p)
        print(f"{len(problems)} problem(s) in {len(notes)} notes")
        return 1 if problems else 0
    with open(root / "ROUTER.md", "w", encoding="utf-8", newline="\n") as f:
        f.write(build_router(notes))
    print(f"ROUTER.md: {len(notes)} notes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
