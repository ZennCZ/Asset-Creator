#!/usr/bin/env python3
"""Median of the 3 blind reviews of one animal and round: totals, pass / fail, fix brief, ledger lines.

    python3 tools/review/review_median.py "work/assets/animals/<Id>" --round 1
    python3 tools/review/review_median.py "work/assets/animals/<Id>" --round v1        # effects round (--kinds vfx)
    python3 tools/review/review_median.py "work/assets/animals/<Id>" --round 2 --log "<biome> blind median of 3"

Reads <animal>/review/round<N>/r<k>.json (exactly 3; each {"reviewer", "model": {crit: 0|1|2}, "animation": {...},
optional "vfx": {...}, "notes": {crit: one line}}). The round name may be a number or a name such as v1.
The kinds to decide come from round<N>/pack.json (written by make_review_pack.py); older rounds without it decide
["model", "animation"] plus any kind all 3 reviewers scored. Every reviewer must score every criterion of every
decided kind, a kind scored by only some reviewers is an error, and points must be the integers 0, 1 or 2 (a string
"2" is accepted as 2). Weights come from third_party/quality-score/rubrics/<type>.md.
Total = 10 * sum(w * p / 2) / sum(w), computed exactly; pass = exact total >= 8.5 (never rounded up to 8.5); the
shown total is truncated to 0.1. A pack written with make_review_pack.py --force (pack.json "forced": true) is
decided as usual but marked: FORCED PACK and its gate problems in stdout, "forced": true in every type of
median.json and in the ledger lines. Writes round<N>/median.json and fix.md (the three weakest weighted criteria of
every failing type with the reviewers' notes). --log appends one line per type to work/assets/scores.jsonl (first
score = the first round of the same series, e.g. round1 or roundv1; final = this round): only for an animal's
final decision. Exit code 0 only when every decided type passes.
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import re
import statistics
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "common"))
import config as CFG  # noqa: E402

RUBRICS = CFG.rubrics()
LEDGER = CFG.score_log()
BAR = Fraction(17, 2)                                  # 8.5
KINDS = ("model", "animation", "vfx")
DEFAULT_KINDS = ("model", "animation")
ROUND_NAME = re.compile(r"[A-Za-z0-9_-]+")
REVIEW_FILE = re.compile(r"r\d+\.json")


def weights(kind: str) -> dict:
    """{criterion: (name, weight)} from the rubric table rows '| V1 | name | 3 | ...'"""
    out = {}
    for line in (RUBRICS / f"{kind}.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*([A-Z]\d+)\s*\|\s*([^|]+?)\s*\|\s*(\d+)\s*\|", line)
        if m:
            out[m.group(1)] = (m.group(2), int(m.group(3)))
    return out


def exact(scores: dict, w: dict) -> Fraction:
    """10 * sum(w * p / 2) / sum(w) without float error"""
    return Fraction(10 * sum(w[c][1] * scores[c] for c in w), 2 * sum(x for _, x in w.values()))


def total(scores: dict, w: dict) -> float:
    """shown total: truncated to 0.1, so a fail never shows as 8.5"""
    return math.floor(exact(scores, w) * 10) / 10


def passes(scores: dict, w: dict) -> bool:
    return exact(scores, w) >= BAR


def weakest(med: dict, w: dict, k: int = 3) -> list[str]:
    """up to k criteria below 2: lowest median first, heavier weight first among equals (fix.md and the ledger)"""
    return [c for c in sorted(w, key=lambda c: (med[c], -w[c][1])) if med[c] < 2][:k]


def round_name(n) -> str:
    n = str(n)
    if not ROUND_NAME.fullmatch(n):
        raise SystemExit(f"round {n!r}: use letters, digits, '-' or '_' (e.g. 1, 2, v1)")
    return n


def round_dir(animal: Path, n) -> Path:
    return Path(animal) / "review" / f"round{round_name(n)}"


def point(v, where: str) -> int:
    """a reviewer's point: 0, 1 or 2 (a number or a string of one); anything else stops with file and criterion"""
    p = None
    if isinstance(v, bool) or v is None:
        p = None
    elif isinstance(v, int):
        p = v
    elif isinstance(v, float) and v.is_integer():
        p = int(v)
    elif isinstance(v, str) and v.strip().isdigit():
        p = int(v.strip())
    if p not in (0, 1, 2):
        raise SystemExit(f"{where}: {v!r} is not a score; use the number 0, 1 or 2")
    return p


def pack_meta(d: Path) -> dict | None:
    """round<N>/pack.json of make_review_pack.py, None for an older round without it"""
    meta = d / "pack.json"
    return json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else None


def forced(d: Path) -> tuple[bool, list[str]]:
    """(the pack was written with --force, the gate problems it was written despite)"""
    meta = pack_meta(d) or {}
    return meta.get("forced") is True, [str(x) for x in meta.get("problems") or []]


def asked_kinds(d: Path) -> list[str] | None:
    """kinds from round<N>/pack.json, None for an older round without it"""
    meta = d / "pack.json"
    if not meta.exists():
        return None
    kinds = pack_meta(d).get("kinds")
    if not kinds:
        raise SystemExit(f"{meta}: no kinds to decide")
    bad = [k for k in kinds if k not in KINDS]
    if bad:
        raise SystemExit(f"{meta}: unknown kinds {bad} (known: {', '.join(KINDS)})")
    return list(kinds)


def load_answers(d: Path) -> list[tuple[str, dict]]:
    files = sorted(p for p in d.glob("r[0-9]*.json") if REVIEW_FILE.fullmatch(p.name))
    if len(files) != 3:
        raise SystemExit(f"{d}: {len(files)} reviews ({', '.join(p.name for p in files) or 'none'}), "
                         "the decision needs exactly 3")
    out = []
    for p in files:
        try:
            a = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise SystemExit(f"{p.name}: not valid JSON ({e})") from None
        if not isinstance(a, dict):
            raise SystemExit(f"{p.name}: expected a JSON object")
        out.append((p.name, a))
    return out


def decided_kinds(d: Path, answers: list[tuple[str, dict]]) -> list[str]:
    asked = asked_kinds(d)
    for kind in KINDS:
        have = [name for name, a in answers if kind in a]
        lack = [name for name, a in answers if kind not in a]
        if have and lack:
            raise SystemExit(f"{d}: {kind} scores in {', '.join(have)} but not in {', '.join(lack)}")
    if asked is None:
        kinds = list(DEFAULT_KINDS) + [k for k in KINDS if k not in DEFAULT_KINDS and k in answers[0][1]]
        source = "default for a round without pack.json"
    else:
        kinds, source = asked, "pack.json"
    for kind in kinds:
        lack = [name for name, a in answers if kind not in a]
        if lack:
            raise SystemExit(f"{d}: {kind} is required ({source}) but missing in {', '.join(lack)}")
    return [k for k in KINDS if k in kinds]


def points(name: str, a: dict, kind: str, w: dict) -> dict:
    scores = a[kind]
    if not isinstance(scores, dict):
        raise SystemExit(f"{name}: {kind}: expected {{criterion: 0|1|2}}")
    missing = [c for c in w if c not in scores]
    if missing:
        raise SystemExit(f"{name}: {kind} {', '.join(missing)}: criterion missing (score every criterion)")
    return {c: point(scores[c], f"{name}: {kind} {c}") for c in w}


def median_round(animal: Path, n) -> dict:
    d = round_dir(animal, n)
    answers = load_answers(d)
    force, _ = forced(d)
    res, fix = {}, []
    for kind in decided_kinds(d, answers):
        w = weights(kind)
        pts = [points(name, a, kind, w) for name, a in answers]
        med, spread = {}, {}
        for c in w:
            col = [p[c] for p in pts]
            med[c] = int(statistics.median(col))       # 3 integers: the middle one
            if max(col) - min(col) >= 2:
                spread[c] = col
        ok, tot, ex = passes(med, w), total(med, w), round(float(exact(med, w)), 3)
        res[kind] = {"median": med, "total": tot, "exact": ex, "pass": ok, "spread": spread,
                     "reviewers": [total(p, w) for p in pts], "forced": force}
        if not ok:
            fix.append(f"## {kind}: {tot} < {float(BAR)} (exact {ex:.3f})")
            for c in weakest(med, w):
                notes = "; ".join(str(a["notes"][c]) for _, a in answers
                                  if isinstance(a.get("notes"), dict) and a["notes"].get(c))
                fix.append(f"- {c} {w[c][0]} (weight {w[c][1]}, median {med[c]}): {notes}")
    if not res:
        raise SystemExit(f"{d}: nothing to decide")
    (d / "median.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (d / "fix.md").write_text("\n".join(fix) + "\n" if fix else "all types pass\n", encoding="utf-8")
    return res


def first_round(animal: Path, n) -> tuple[str, int]:
    """(first round of the same series with a median.json, rounds up to n): 2 -> round1, v2 -> roundv1"""
    n = round_name(n)
    m = re.fullmatch(r"(.*?)(\d+)", n)
    if not m:
        return n, 1
    prefix, last = m.group(1), int(m.group(2))
    for k in range(1, last):
        if (round_dir(animal, f"{prefix}{k}") / "median.json").exists():
            return f"{prefix}{k}", last - k + 1
    return n, 1


def log(animal: Path, n, cycle: str) -> None:
    animal = Path(animal)
    final_path = round_dir(animal, n) / "median.json"
    if not final_path.exists():
        raise SystemExit(f"{final_path}: missing, compute the median of this round first")
    final = json.loads(final_path.read_text(encoding="utf-8"))
    first_name, rounds = first_round(animal, n)
    first = json.loads((round_dir(animal, first_name) / "median.json").read_text(encoding="utf-8"))
    extra = {}
    meta_file = animal / "asset.json"                  # non-animal assets: keep the pack and style in the log
    if meta_file.is_file():
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        extra = {k: meta[k] for k in ("pack", "style") if k in meta}
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with LEDGER.open("a", encoding="utf-8") as f:
        for kind, r in final.items():
            r1 = first.get(kind, r)                    # kind not decided in the first round: this round is its first
            f.write(json.dumps({"date": datetime.date.today().isoformat(), "type": kind, "name": animal.name,
                                "cycle": cycle, "first_score": r1["total"], "final_score": r["total"],
                                "rounds": rounds, "low_criteria_first": weakest(r1["median"], weights(kind)),
                                "forced": r.get("forced") is True, **extra})
                    + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("animal")
    ap.add_argument("--round", required=True, help="round name: 1, 2, ... or e.g. v1 for an effects round")
    ap.add_argument("--log")
    args = ap.parse_args()
    animal = Path(args.animal).resolve()
    res = median_round(animal, args.round)
    force, problems = forced(round_dir(animal, args.round))
    if force:
        print("FORCED PACK: make_review_pack.py --force wrote this pack despite a gate that is not clean:\n"
              + "\n".join(f"- {x}" for x in problems or ["(no problems recorded)"]))
    for kind, r in res.items():
        print(f"{kind:9s} {r['total']:4.1f} (exact {r['exact']:.3f})  {'PASS' if r['pass'] else 'FAIL'}  "
              f"reviewers {r['reviewers']}" + (f"  spread {r['spread']}" if r["spread"] else ""))
    if args.log:
        log(animal, args.round, args.log)
        print(f"ledger: {LEDGER}")
    sys.exit(0 if res and all(r["pass"] for r in res.values()) else 1)


if __name__ == "__main__":
    main()
