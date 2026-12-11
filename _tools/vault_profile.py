#!/usr/bin/env python3
"""work/profile.json: one person's setup, written during the first-run interview (00 Start/Interview.md).

    python3 _tools/vault_profile.py --init                      # write the defaults when there is no profile yet,
                                                                # and copy missing starter notes into work/
    python3 _tools/vault_profile.py --show                      # print the profile
    python3 _tools/vault_profile.py --set plan=pro autonomy=standard packs=animal,prop
    python3 _tools/vault_profile.py --check                     # list problems, exit 1 when there are any
    python3 _tools/vault_profile.py --upgrade                   # after a vault update: enable wanted packs that ship now

Never put a secret here: the Open Cloud key stays in the key file named by work/pipeline.config.json.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

import packs as PK  # same folder (_tools/), also on sys.path in the tests

ROOT = Path(__file__).resolve().parents[1]
STARTER_DIR = ROOT / "_templates" / "work"  # starter notes copied into a new work/ (never over existing files)
KNOWN_PACKS = ("animal", "prop", "vfx", "anim", "map", "bundle", "script", "ugc")
PLATFORMS = ("own-game", "creator-store", "itch", "builtbybit", "clearlydev", "payhip", "fab")
CHOICES = {
    "experience": ("beginner", "some", "experienced"),
    "guidance": ("steps", "short"),
    "plan": ("pro", "max", "team", "enterprise"),
    "autonomy": ("ask-all", "standard", "autopilot"),
    "gpt.mode": ("codex", "manual", "off"),
    "roblox.sync": ("rojo", "studio-mcp", "manual"),
    "publish.assetPrivacy": ("", "restricted", "open-use"),
    "publish.aiDataSharing": ("off", "on"),
}
LISTS = ("packs", "wantedPacks", "publish.platforms")
SECRET_WORDS = ("key", "token", "password", "secret", "cookie")
AGENTS = {
    "pro": {"builder": "opus", "builderEffort": "medium", "raters": "sonnet", "parallelBuilders": 1},
    "max": {"builder": "opus", "builderEffort": "medium", "raters": "sonnet", "parallelBuilders": 3},
}
_DEFAULTS = {
    "version": 1, "experience": "some", "guidance": "steps", "plan": "pro", "autonomy": "standard",
    "agents": AGENTS["pro"], "gpt": {"mode": "codex", "model": ""},
    "roblox": {"sync": "rojo", "openCloud": False},
    "tools": {"blender": "", "studioMcp": False, "node": False},
    "publish": {"platforms": [], "accounts": {}, "assetPrivacy": "", "aiDataSharing": "off"},
    "goal": "", "packs": ["animal"], "wantedPacks": [],
}


def shipped_packs() -> tuple[str, ...]:
    """Pack ids with "shipped": true in packs/*/pack.json of this vault (the vault's code, never the user's work)."""
    return PK.shipped(ROOT) or ("animal",)


def upgrade(data: dict) -> list[str]:
    """Move wanted packs that this vault version now ships into packs; returns one note per moved pack."""
    ship = shipped_packs()
    wanted = list(data.get("wantedPacks", []))
    moved = [p for p in wanted if p in ship]
    packs = list(data.get("packs", []))
    data["packs"] = packs + [p for p in moved if p not in packs]
    data["wantedPacks"] = [p for p in wanted if p not in moved]
    return [f"now enabled: {p} (was wanted)" for p in moved]


def defaults() -> dict:
    return copy.deepcopy(_DEFAULTS)


def file(root: Path = ROOT) -> Path:
    return root / "work" / "profile.json"


def load(root: Path = ROOT) -> dict | None:
    p = file(root)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as err:
        raise SystemExit(f"{p} is not valid JSON: {err}")
    if not isinstance(data, dict):
        raise SystemExit(f"{p} is not a JSON object: fix or remove it")
    return data


def save(data: dict, root: Path = ROOT) -> None:
    p = file(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def copy_starters(root: Path = ROOT) -> list[str]:
    """Copy each starter note from _templates/work/ that work/ lacks; empty folders (.gitkeep) are only created."""
    made = []
    for src in sorted(STARTER_DIR.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(STARTER_DIR)
        dest = root / "work" / rel
        if src.name == ".gitkeep":
            if not dest.parent.is_dir():
                dest.parent.mkdir(parents=True)
                made.append(f"{rel.parent.as_posix()}/")
            continue
        if dest.exists():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(src.read_bytes())
        made.append(rel.as_posix())
    return made


def get(data: dict, key: str):
    node = data
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def set_value(data: dict, key: str, raw: str) -> list[str]:
    """Set one dotted key from text; returns notes for the user. ValueError on a refused value."""
    if any(w in key.lower() for w in SECRET_WORDS):
        raise ValueError(f"{key}: secrets never go into the profile")
    if key in LISTS:
        value = [v.strip() for v in raw.split(",") if v.strip()]
    elif raw in ("true", "false"):
        value = raw == "true"
    else:
        value = raw
    if key in CHOICES and value not in CHOICES[key]:
        raise ValueError(f"{key}: {value!r} is not one of {', '.join(c or '(empty)' for c in CHOICES[key])}")
    notes = []
    if key == "packs":
        unknown = [p for p in value if p not in KNOWN_PACKS]
        if unknown:
            raise ValueError(f"packs: unknown {', '.join(unknown)}; known: {', '.join(KNOWN_PACKS)}")
        ship = shipped_packs()
        later = [p for p in value if p not in ship]
        value = [p for p in value if p in ship] or ["animal"]
        if later:
            data["wantedPacks"] = sorted(set(data.get("wantedPacks", [])) | set(later))
            notes.append(f"not in this version yet, kept as wanted: {', '.join(later)}")
    if key == "publish.platforms":
        unknown = [p for p in value if p not in PLATFORMS]
        if unknown:
            raise ValueError(f"publish.platforms: unknown {', '.join(unknown)}; known: {', '.join(PLATFORMS)}")
    parts = key.split(".")
    node = data
    for part in parts[:-1]:
        node = node.setdefault(part, {})
        if not isinstance(node, dict):
            raise ValueError(f"{key}: {part} is not a group")
    node[parts[-1]] = value
    if key == "plan":
        data["agents"] = copy.deepcopy(AGENTS["pro" if value == "pro" else "max"])
        notes.append(f"agents: {data['agents']['parallelBuilders']} builder(s) at a time")
    if key == "experience":
        data["guidance"] = "short" if value == "experienced" else "steps"
    return notes


def check(data: dict) -> list[str]:
    problems = [f"{k}: {get(data, k)!r} is not one of {', '.join(c or '(empty)' for c in v)}"
                for k, v in CHOICES.items() if get(data, k) not in v]
    packs = data.get("packs") or []
    if not packs:
        problems.append("packs: empty, at least 'animal'")
    ship = shipped_packs()
    problems += [f"packs: {p} is not shipped in this version" for p in packs if p not in ship]
    problems += [f"publish.platforms: unknown {p}" for p in get(data, "publish.platforms") or []
                 if p not in PLATFORMS]
    return problems


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    ap = argparse.ArgumentParser(description="Read or change work/profile.json.")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--set", nargs="+", metavar="KEY=VALUE")
    ap.add_argument("--upgrade", action="store_true")
    args = ap.parse_args(argv)
    data = load(root)
    if args.init and data is None:
        data = defaults()
        save(data, root)
        print(f"created {file(root).relative_to(root)}")
    if args.init:
        for rel in copy_starters(root):
            print(f"created work/{rel}")
    if args.set:
        data = data or defaults()
        for pair in args.set:
            key, sep, raw = pair.partition("=")
            if not sep:
                ap.error(f"{pair}: use KEY=VALUE")
            try:
                for note in set_value(data, key.strip(), raw.strip()):
                    print(note)
            except ValueError as err:
                print(f"refused: {err}")
                return 1
        save(data, root)
    if args.upgrade:
        if data is None:
            print("No profile yet: run the interview.")
        else:
            notes = upgrade(data)
            for note in notes:
                print(note)
            if notes:
                save(data, root)
            else:
                print("packs up to date")
    if args.show:
        print(json.dumps(data, indent=2, ensure_ascii=False) if data else "No profile yet: run the interview.")
    if args.check:
        problems = check(data) if data else ["no work/profile.json: run the interview (00 Start/Interview.md)"]
        for p in problems:
            print(p)
        print(f"{len(problems)} problem(s)")
        return 1 if problems else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
