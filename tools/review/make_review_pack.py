#!/usr/bin/env python3
"""Prompt + evidence list for the 3 blind reviewers of one animal.

    python3 tools/review/make_review_pack.py "work/assets/animals/<Id>" --round 1 --tone "dreamy morning glade, cute and playful; never scary"
    python3 tools/review/make_review_pack.py "work/assets/animals/<Id>" --round 2 --vfx "<folder with Studio frames>"
    python3 tools/review/make_review_pack.py "work/assets/animals/<Id>" --round v1 --kinds vfx --vfx "<folder with Studio frames>"

Writes <animal>/review/round<N>/prompt.md and pack.json ({"kinds", ...}: review_median.py decides exactly these
kinds). The main session sends prompt.md unchanged to 3 reviewers (Sonnet) in one message; each reviewer writes its
answer to <animal>/review/round<N>/r<k>.json (k = 1, 2, 3), then tools/review/review_median.py computes the decision.
The round name may be a number or a name such as v1. --kinds (comma-separated: model, animation, vfx) defaults to
model + animation, plus vfx when --vfx frames are given. The clips are anims/<folder>_<Clip>.rbxmx (leftovers such
as anims/Template_*.rbxmx are not clips of this animal) and their evidence anims/preview/<folder>_<Clip>_big.png /
_strip.png.

Refuses (exit with the reasons) when a model or animation round rests on an unusable gate run or stale evidence:
- <animal>/finish.json (tools/anim/finish.py) must have kfs, clipcheck, motioncheck, preview and bigsheet, and
  mutations and icons too when it has build; every step it has ok;
- finish.json must not be older than the newest clip (animation) or the newest atlas*.png (model): a gate run
  only certifies the files that existed when it ran;
- animation: every clip needs its big sheet, and the previews must be newer than the newest clip;
- model: spec.json, the atlas pages, review.png, review_vs_sheet.png, the 4 icons and the mutation atlases
  atlas_<Golden|Crystal|Spectral|Tint>[_p<k>].png of every page must exist in the order finish.py writes them:
  spec.json <= atlas pages <= review sheets and mutation atlases, every atlas*.png <= icons. finish.json of a
  --clips-only run has no build / mutations / icons: the file dates are then the only proof that the model files
  come from one full run, and they are checked for every model round, so a full run, then a --clips-only fix
  round passes, a model whose full run never got to mutations / icons does not.
--force writes the pack anyway with the reasons as a WARNING in prompt.md (and "forced": true in pack.json).
--tone is the biome's target tone (the default keeps "never scary"; a spooky biome passes its own).
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_median as rm  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
KINDS = rm.KINDS
DEFAULT_TONE = "friendly, readable voxel animal with its own personality; never scary unless the biome asks for it"
MODEL_EVIDENCE = ("review_vs_sheet.png", "review.png", "icon.png", "icon_Golden.png", "icon_Crystal.png",
                  "icon_Spectral.png")
ICONS = tuple(e for e in MODEL_EVIDENCE if e.startswith("icon"))
SHEETS = tuple(e for e in MODEL_EVIDENCE if e.startswith("review"))
MUTATIONS = ("Golden", "Crystal", "Spectral", "Tint")  # finish.py mutations step (--world Spectral; Tint = Rainbow)
BASE_PAGE = re.compile(r"atlas(_p\d+)?\.png")         # build: atlas.png, atlas_p2.png, ...
REQUIRED_STEPS = ("kfs", "clipcheck", "motioncheck", "preview", "bigsheet")
BUILD_STEPS = ("mutations", "icons")                  # required as well when the run has build
FRAME_TYPES = ("*.png", "*.jpg", "*.jpeg")


def rubric_path(kind: str) -> str:
    """The rubric file the raters read: relative to the vault root when it lies inside it, else absolute."""
    p = rm.RUBRICS / f"{kind}.md"
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(p)


def parse_kinds(text: str | None) -> list[str] | None:
    if text is None:
        return None
    return [k.strip() for k in text.split(",") if k.strip()]


def finish_report(animal: Path) -> tuple[dict | None, list[str]]:
    """(finish.json, problems)"""
    f = animal / "finish.json"
    if not f.exists():
        return None, ["no finish.json: run tools/anim/finish.py (without --fast) first"]
    try:
        rep = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return None, [f"finish.json is not valid JSON ({e})"]
    if not isinstance(rep, dict) or not all(isinstance(r, dict) for r in rep.values()):
        return None, ["finish.json is not {step: {ok, seconds, reason, tail}}"]
    problems = []
    need = list(REQUIRED_STEPS) + (list(BUILD_STEPS) if "build" in rep else [])
    missing = [s for s in need if s not in rep]
    if missing:
        problems.append(f"finish.json: steps {', '.join(missing)} did not run "
                        "(last run was --fast, --from a later step, or stopped early)")
    for step, r in rep.items():
        if r.get("ok") is not True:
            problems.append(f"finish.json: {step} failed: {r.get('reason') or 'not ok'}")
    return rep, problems


def older(p: Path, ref: Path) -> bool:
    return p.stat().st_mtime < ref.stat().st_mtime


def newest(paths: list[Path]) -> Path | None:
    return max(paths, key=lambda p: p.stat().st_mtime) if paths else None


def clips(animal: Path) -> list[Path]:
    """the animal's clips anims/<folder>_<Clip>.rbxmx (not leftovers such as Template_Walk.rbxmx)"""
    return sorted((animal / "anims").glob(f"{animal.name}_*.rbxmx"))


def previews(animal: Path) -> list[Path]:
    """big sheets, then strips, of the animal's clips (not leftovers such as <Id>_Walk_side_big.png)"""
    prev = animal / "anims" / "preview"
    return [p for kind in ("big", "strip") for c in clips(animal) if (p := prev / f"{c.stem}_{kind}.png").exists()]


def base_pages(animal: Path) -> list[Path]:
    return sorted(p for p in animal.glob("atlas*.png") if BASE_PAGE.fullmatch(p.name))


def stale_vs(files: list[Path], ref: Path, why: str) -> list[str]:
    old = [p.name for p in files if p.exists() and older(p, ref)]
    return [f"stale: {', '.join(old)} older than {ref.name} ({why})"] if old else []


def clip_problems(animal: Path) -> list[str]:
    """every clip has its big sheet; previews newer than the newest clip"""
    problems = []
    cs = clips(animal)
    prev = animal / "anims" / "preview"
    for c in cs:
        if not (prev / f"{c.stem}_big.png").exists():
            problems.append(f"no big sheet anims/preview/{c.stem}_big.png for clip {c.name}")
    if cs:
        problems += stale_vs(previews(animal), newest(cs), "run finish.py again")
    return problems


def model_problems(animal: Path) -> list[str]:
    """the model evidence exists and was written in finish.py's order: spec.json -> build (atlas pages, review
    sheets) -> mutations (atlas_<M> of every page) -> icons"""
    spec, pages = animal / "spec.json", base_pages(animal)
    muts = [animal / f"atlas_{m}{p.name[len('atlas'):]}" for m in MUTATIONS for p in pages]
    missing = ([] if spec.exists() else ["spec.json"]) + ([] if pages else ["atlas.png"]) \
        + [e for e in MODEL_EVIDENCE if not (animal / e).exists()] + [p.name for p in muts if not p.exists()]
    problems = [f"model files missing: {', '.join(missing)} (build, mutations and icons of a full finish.py run; "
                "--clips-only never writes them)"] if missing else []
    if pages:
        top = newest(pages)
        if spec.exists() and older(top, spec):
            problems.append(f"stale: {top.name} older than spec.json (the model was not rebuilt; run finish.py)")
        problems += stale_vs([animal / e for e in SHEETS], top, "build writes them after the atlas; run finish.py")
        problems += stale_vs(muts, top, "mutations did not run after the build; run finish.py")
    top = newest(sorted(animal.glob("atlas*.png")))
    if top:
        problems += stale_vs([animal / e for e in ICONS], top, "icons come after the mutations; run finish.py")
    return problems


def finish_age(animal: Path, kinds: list[str]) -> list[str]:
    """finish.json certifies only the files that existed when it ran: not older than the newest clip / atlas page"""
    f = animal / "finish.json"
    refs = (clips(animal) if "animation" in kinds else []) \
        + (sorted(animal.glob("atlas*.png")) if "model" in kinds else [])
    top = newest(refs)
    if not f.exists() or top is None or not older(f, top):
        return []
    return [f"finish.json is older than {top.relative_to(animal).as_posix()}: the gate (clipcheck, motioncheck, ...) "
            "did not run on the files the reviewers would see (run finish.py again)"]


def gate_lines(rep: dict | None) -> list[str]:
    if not rep:
        return ["(no usable finish.json)"]
    return [f"- {step}: {'OK' if r.get('ok') is True else 'FAIL'}; "
            + " / ".join(str(t) for t in r.get("tail", [])[-3:]) for step, r in rep.items()]


def schema(kinds: list[str]) -> dict:
    ids = {k: list(rm.weights(k)) for k in kinds}
    return {"reviewer": "r<k>", **{k: {c: 0 for c in ids[k]} for k in kinds},
            "notes": {c: "one line of evidence" for k in kinds for c in ids[k]}}


def write_pack(animal: Path, n, tone: str, vfx: str | None, kinds: list[str] | None = None,
               force: bool = False) -> Path:
    animal = Path(animal)
    n = rm.round_name(n)
    kinds = list(kinds) if kinds is not None else ["model", "animation"] + (["vfx"] if vfx else [])
    bad = [k for k in kinds if k not in KINDS]
    if bad or not kinds or len(set(kinds)) != len(kinds):
        raise SystemExit(f"kinds {kinds}: unknown review kind or empty / repeated list (known: {', '.join(KINDS)})")
    kinds = [k for k in KINDS if k in kinds]
    if "vfx" in kinds and not vfx:
        raise SystemExit("kind vfx needs --vfx <folder with the Studio frames>")
    if vfx and "vfx" not in kinds:
        raise SystemExit(f"--vfx frames given but vfx is not in the kinds {kinds}")
    frames = sorted(p for t in FRAME_TYPES for p in Path(vfx).resolve().glob(t)) if vfx else []
    if vfx and not frames:
        raise SystemExit(f"{vfx}: no .png / .jpg frames for the vfx review")

    files, problems, rep = [], [], None
    if "model" in kinds:
        files += [animal / e for e in MODEL_EVIDENCE if (animal / e).exists()]
        problems += model_problems(animal)
    if "animation" in kinds:
        anim = previews(animal)
        if not clips(animal):
            problems.append(f"no clips anims/{animal.name}_<Clip>.rbxmx")
        elif not any(p.name.endswith("_big.png") for p in anim):
            problems.append(f"no big sheets anims/preview/{animal.name}_<Clip>_big.png")
        files += anim
        problems += clip_problems(animal)
    if "model" in kinds or "animation" in kinds:       # finish.json certifies the model and clip evidence
        rep, gate = finish_report(animal)
        problems = gate + finish_age(animal, kinds) + problems
    files += frames
    if problems and not force:
        raise SystemExit(f"{animal.name}: review pack refused:\n" + "\n".join(f"- {p}" for p in problems)
                         + "\nFix and run tools/anim/finish.py again, "
                         "or pass --force (the warning goes into prompt.md).")

    out_dir = animal / "review" / f"round{n}"
    out_dir.mkdir(parents=True, exist_ok=True)
    rubrics = "\n".join(f"- `{rubric_path(k)}`" for k in kinds)
    if "animation" in kinds:   # owner 2026-11-24: calm creature clips, not R15 weapon clips
        rubrics += ("\n- `tools/review/rubrics/animation-creature-addendum.md` (owner-approved addendum: read the "
                    "animation criteria with its creature meanings; same IDs, weights and bar)")
    evidence = "\n".join(f"- `{p}`" for p in files)
    warning = ("WARNING (pack written with --force; the gate is not clean, take this into account):\n"
               + "\n".join(f"- {p}" for p in problems) + "\n\n") if problems else ""
    lines = gate_lines(rep)
    if "model" in kinds and rep and "build" not in rep:
        lines.append("- build / mutations / icons: not in this run (finish.py --clips-only); the model files come from "
                     "an earlier full run (checked by their dates)")
    gate = (f"Gate numbers (tools/anim/finish.py):\n{chr(10).join(lines)}\n\n"
            if "model" in kinds or "animation" in kinds else "")
    text = f"""You are blind reviewer r<k> (k is given in the task message) of the voxel animal `{animal.name}`.
Project root: `{ROOT}/` (quote paths). Read the rubrics:
{rubrics}

{warning}Score ONLY from this evidence (open the images; do not open any other file, edit nothing else):
{evidence}

{gate}Target tone: {tone}.
Give every criterion of every rubric 0, 1 or 2, with one line of evidence per criterion.
Write your answer as JSON to `{out_dir}/r<k>.json` (only that file), exactly this shape: replace every 0 by your
score as a JSON number 0, 1 or 2 (not a string), keep every criterion, one note per criterion:
```json
{json.dumps(schema(kinds), indent=1)}
```
Then reply with the file path and your totals (10 x sum(w * p / 2) / sum(w), to 0.1, never rounded up) per rubric.
The files of the other reviewers are round{n}/r<k>.json too: do not read them.
"""
    path = out_dir / "prompt.md"
    path.write_text(text, encoding="utf-8")
    meta = {"animal": animal.name, "round": n, "kinds": kinds, "tone": tone, "evidence": [str(p) for p in files],
            "forced": bool(problems), "problems": problems,
            "created": datetime.datetime.now().isoformat(timespec="seconds")}
    (out_dir / "pack.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    if problems:
        print("WARNING: --force, written despite:\n" + "\n".join(f"- {p}" for p in problems), file=sys.stderr)
    return path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("animal")
    ap.add_argument("--round", required=True, help="round name: 1, 2, ... or e.g. v1 for an effects round")
    ap.add_argument("--tone", default=DEFAULT_TONE)
    ap.add_argument("--vfx", help="folder with the Studio frames of the effects (.png / .jpg)")
    ap.add_argument("--kinds", help="comma-separated rubrics: model, animation, vfx "
                                    "(default model,animation plus vfx when --vfx is given)")
    ap.add_argument("--force", action="store_true", help="write the pack despite gate problems (warning in prompt.md)")
    args = ap.parse_args()
    print(write_pack(Path(args.animal).resolve(), args.round, args.tone, args.vfx, parse_kinds(args.kinds),
                     force=args.force))


if __name__ == "__main__":
    main()
