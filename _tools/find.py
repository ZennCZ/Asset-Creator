"""Find the notes that fit a task and print only their tl;dr, or print one section of a note.

    python3 _tools/find.py "paws slide in the walk cycle"        # 3 best notes
    python3 _tools/find.py --sections "Start – Animation"         # headings of one note
    python3 _tools/find.py --read "Start – Animation" "common mistakes"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vaultlib as V  # noqa: E402

WEIGHTS = (("title", 3.0), ("tags", 2.0), ("summary", 2.0), ("tldr", 1.0), ("headings", 0.5))


def _match(q: str, w: str) -> bool:
    return q == w or (min(len(q), len(w)) >= 4 and (w.startswith(q) or q.startswith(w)))


def _fields(n: V.Note) -> dict[str, list[str]]:
    tags = n.meta.get("tags") or []
    return {
        "title": V.words(n.title),
        "tags": V.words(" ".join(tags) if isinstance(tags, list) else str(tags)),
        "summary": V.words(str(n.meta.get("summary", ""))),
        "tldr": V.words(n.tldr),
        "headings": V.words(" ".join(n.headings)),
    }


def score(n: V.Note, query: list[str]) -> float:
    fields = _fields(n)
    return sum(weight for q in set(query) for name, weight in WEIGHTS if any(_match(q, w) for w in fields[name]))


def search(notes: list[V.Note], text: str, limit: int = 3) -> list[tuple[float, V.Note]]:
    query = V.words(text)
    ranked = sorted(((score(n, query), n) for n in notes), key=lambda x: (-x[0], x[1].rel))
    return [(s, n) for s, n in ranked if s > 0][:limit]


def find_note(notes: list[V.Note], title: str) -> V.Note | None:
    exact = [n for n in notes if n.title.lower() == title.lower()]
    if exact:
        return exact[0]
    hits = search(notes, title, 1)
    return hits[0][1] if hits else None


def section(n: V.Note, heading_words: str) -> str:
    lines = n.body.splitlines()
    masked = V.mask_fences(n.body)
    want = V.words(heading_words)
    best, best_score = None, 0
    for i, line in enumerate(masked):
        m = V.HEADING_RE.match(line)
        if not m:
            continue
        got = V.words(m.group(2))
        s = sum(1 for q in want if any(_match(q, w) for w in got))
        if s > best_score:
            best, best_score = i, s
    if best is None:
        return ""
    level = len(V.HEADING_RE.match(masked[best]).group(1))
    out = [lines[best]]
    for line, mline in zip(lines[best + 1:], masked[best + 1:]):
        m = V.HEADING_RE.match(mline)
        if m and len(m.group(1)) <= level:
            break
        out.append(line)
    return "\n".join(out).rstrip() + "\n"


def main(argv: list[str] | None = None, root: Path = V.ROOT) -> int:
    ap = argparse.ArgumentParser(description="Find vault notes for a task (tl;dr only) or print one section.")
    ap.add_argument("query", nargs="*")
    ap.add_argument("--read", nargs=2, metavar=("NOTE", "HEADING"))
    ap.add_argument("--sections", metavar="NOTE")
    ap.add_argument("-n", type=int, default=3, help="how many notes (default 3)")
    args = ap.parse_args(argv)
    args.n = max(1, args.n)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    notes = V.iter_notes(root)
    if args.sections or args.read:
        title = args.sections or args.read[0]
        n = find_note(notes, title)
        if not n:
            print(f"No note like '{title}'. Open ROUTER.md.")
            return 1
        print(f"{n.title}  ({n.rel})")
        if args.sections:
            for h in n.headings:
                print(f"- {h}")
            return 0
        text = section(n, args.read[1])
        if not text:
            print(f"No heading like '{args.read[1]}'. Try --sections.")
            return 1
        print()
        print(text, end="")
        return 0
    if not args.query:
        ap.error("give a query, --read or --sections")
    hits = search(notes, " ".join(args.query), args.n)
    if not hits:
        print("No match. Open ROUTER.md and pick a stage hub.")
        return 1
    for i, (_, n) in enumerate(hits, 1):
        print(f"{i}. {n.title}  ({n.rel})")
        print(f"   {n.tldr or n.meta.get('summary', '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
