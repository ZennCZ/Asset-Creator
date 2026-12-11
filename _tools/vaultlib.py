"""Shared helpers for the vault tools (standard library only): find the notes and read their frontmatter,
tl;dr, headings and wikilinks."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Folders that hold tools, data or templates, not notes.
IGNORED_DIRS = {"_templates", "_attachments", "_tools", "tools", "assets", "biomes", "exports",
                "third_party", "examples", ".obsidian", ".git", ".claude", "__pycache__", "docs",
                "graphify-out"}
# Skipped at any depth: dot-folders (.git, .venv, .pytest_cache...) and dependency/cache folders.
SKIP_PARTS = {"venv", "node_modules", "__pycache__"}


def _hidden(parts) -> bool:
    return any(p.startswith(".") or p in SKIP_PARTS for p in parts)
# Root files that are not notes: no frontmatter and no checks, but other notes may link to them.
EXEMPT = {"ROUTER.md", "CLAUDE.md", "LICENSE.md", "CREDITS.md", "CHANGELOG.md", "README.md"}
MAX_LINES = 250
LINK_RE = re.compile(r"\[\[([^\]|#\\]+)(?:#[^\]|\\]*)?(?:\\?\|[^\]]*)?\]\]")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
CODE_RE = re.compile(r"``.+?``|`[^`\n]*`")
WORD_RE = re.compile(r"[a-z0-9]+")
STOP = {"a", "an", "the", "in", "on", "of", "to", "and", "or", "for", "is", "it", "my", "with", "how", "why",
        "what", "when", "do", "does", "i", "this", "that", "from", "at", "by", "be", "are"}


@dataclass
class Note:
    path: Path
    rel: str
    title: str
    meta: dict
    tldr: str
    headings: list[str]
    links: list[str]
    lines: int
    body: str = field(repr=False)


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Leading `---` block -> ({key: str | list[str]}, rest).
    Supports `key: value`, `key: [a, b]` and block lists (`key:` followed by `- item` lines)."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return {}, text
    lines = text.split("\n")
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip(" ") == "---"), -1)
    if end < 0:
        return {}, text
    meta: dict = {}
    block_key = None  # key whose value is empty so far: `- item` lines below it make a list
    for line in lines[1:end]:
        item = line.strip()
        if block_key and item.startswith("-") and line[:1] in (" ", "\t", "-"):
            if not isinstance(meta[block_key], list):
                meta[block_key] = []
            meta[block_key].append(_unquote(item[1:]))
            continue
        if ":" not in line or line[:1] in (" ", "\t", "#"):
            continue
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if value.startswith("[") and value.endswith("]"):
            meta[key] = [_unquote(v) for v in value[1:-1].split(",") if v.strip()]
        else:
            meta[key] = _unquote(value)
        block_key = key if value == "" else None
    return meta, "\n".join(lines[end + 1:]).lstrip("\n")


def mask_fences(text: str) -> list[str]:
    """The note's lines with every fenced code line (fence markers included) blanked, so line numbers still match.
    A fence opens with 3+ backticks or tildes and closes on a line of the same character, at least as long;
    an unclosed fence runs to the end."""
    out, fence = [], None
    for line in text.splitlines():
        if fence is None:
            m = FENCE_OPEN_RE.match(line)
            if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
                fence = m.group(1)
                out.append("")
            else:
                out.append(line)
        else:
            out.append("")
            m = re.match(r"^ {0,3}(" + re.escape(fence[0]) + r"{%d,})\s*$" % len(fence), line)
            if m:
                fence = None
    return out


def strip_code(text: str) -> str:
    """Text without fenced blocks and inline code spans."""
    return CODE_RE.sub("", "\n".join(mask_fences(text)))


def parse_tldr(body: str) -> str:
    """Text of the first `> [!tldr]` callout as one line ('' when there is none)."""
    lines = mask_fences(body)
    for i, line in enumerate(lines):
        if line.strip().lower().startswith("> [!tldr]"):
            parts = []
            for nxt in lines[i + 1:]:
                if not nxt.startswith(">"):
                    break
                parts.append(nxt[1:].strip())
            return " ".join(p for p in parts if p)
    return ""


def read_note(path: Path, root: Path = ROOT) -> Note:
    text = path.read_text(encoding="utf-8-sig")
    meta, body = parse_frontmatter(text)
    heads = [m.group(2) for m in (HEADING_RE.match(line) for line in mask_fences(body)) if m]
    no_code = strip_code(body)
    return Note(path=path, rel=path.relative_to(root).as_posix(), title=path.stem, meta=meta,
                tldr=parse_tldr(body), headings=heads, links=[t.strip() for t in LINK_RE.findall(no_code)],
                lines=len(text.splitlines()), body=body)


def enabled_packs(root: Path = ROOT) -> set[str] | None:
    """Pack ids switched on in work/profile.json; None (no or broken profile) means every pack counts."""
    p = root / "work" / "profile.json"
    if not p.is_file():
        return None
    try:
        packs = json.loads(p.read_text(encoding="utf-8")).get("packs")
    except (ValueError, AttributeError):
        return None
    if isinstance(packs, list) and all(isinstance(x, str) for x in packs):
        return set(packs)
    return None


def iter_notes(root: Path = ROOT, all_packs: bool = False) -> list[Note]:
    """Every note of the vault (not the ignored folders, not the EXEMPT root files, not disabled packs)."""
    on = None if all_packs else enabled_packs(root)
    out = []
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root)
        if _hidden(rel.parts[:-1]) or any(part in IGNORED_DIRS for part in rel.parts[:-1]):
            continue
        if len(rel.parts) == 1 and rel.name in EXEMPT:
            continue
        if rel.parts == ("work", "handoff.md"):  # transient session handoff, not a note
            continue
        if on is not None and len(rel.parts) > 2 and rel.parts[0] == "packs" and rel.parts[1] not in on:
            continue
        out.append(read_note(path, root))
    return out


def link_targets(root: Path = ROOT) -> tuple[set[str], set[str]]:
    """(note titles a [[link]] may name, file names an ![[embed]] may name)."""
    titles, files = set(), set()
    for path in root.rglob("*"):
        rel = path.relative_to(root)
        if not path.is_file() or _hidden(rel.parts):
            continue
        files.add(path.name)
        if path.suffix == ".md" and "_templates" not in rel.parts:
            titles.add(path.stem)
    return titles, files


def stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def words(text: str) -> list[str]:
    """Lower-case search words, stop words removed, crudely stemmed (paws -> paw, sliding -> slid)."""
    return [stem(w) for w in WORD_RE.findall(text.lower()) if w not in STOP]
