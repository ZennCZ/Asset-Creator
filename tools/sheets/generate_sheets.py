"""Generate concept sheets with Codex CLI, several at once.

    python3 tools/sheets/generate_sheets.py work/assets/sheets/<slug> [Id ...] [--refs <style.png> ...] [--no-template] [--template T.png] [--jobs 5]

Put the animal ids before --refs: --refs takes several values and would swallow them.
Prompts: <sheet dir>/prompts/<Id>.md or <NN>_<Id>.md. Output: <sheet dir>/<Id>.png, logs in <sheet dir>/logs/.
The blank template _attachments/sheet-template.png is always attached first (Codex fills image 1); --refs adds style
references after it. --no-template leaves it out (e.g. to edit an existing sheet given as --refs); --template uses another asset type's
blank template (e.g. packs/prop/_templates/sheet-template.png).
One sheet takes about 3–4 minutes. The user approves every sheet before modelling starts.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import codex_image as CI  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "_attachments" / "sheet-template.png"


def _id_of(prompt: Path) -> str:
    stem = prompt.stem
    head, _, tail = stem.partition("_")
    return tail if head.isdigit() and tail else stem


def all_ids(sheet_dir: Path) -> list[str]:
    return sorted(_id_of(p) for p in (Path(sheet_dir) / "prompts").glob("*.md"))


def find_prompt(sheet_dir: Path, ident: str) -> Path:
    for p in sorted((Path(sheet_dir) / "prompts").glob("*.md")):
        if _id_of(p) == ident:
            return p
    raise SystemExit(f"{ident}: no prompts/{ident}.md or prompts/NN_{ident}.md in {sheet_dir}")


def with_template(refs: list[str], use_template: bool = True, template: Path | None = None) -> list[str]:
    """The blank sheet template first (Codex fills image 1), then the style references, the template only once."""
    template = Path(template or TEMPLATE)
    if not use_template:
        return list(refs)
    if not template.is_file():
        raise SystemExit(f"{template} is missing: run python3 tools/sheets/make_sheet_template.py")
    rest = [r for r in refs if Path(r).resolve() != template.resolve()]
    return [str(template)] + rest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate concept sheets with Codex CLI.")
    ap.add_argument("sheet_dir")
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--refs", nargs="+", default=[], help="style reference images (the blank template goes first by itself)")
    ap.add_argument("--no-template", action="store_true", help="do not attach _attachments/sheet-template.png")
    ap.add_argument("--template", type=Path, help="blank sheet template of the asset type (default: the animal one)")
    ap.add_argument("--jobs", type=int, default=5)
    args = ap.parse_args(argv)
    sheet_dir = Path(args.sheet_dir)
    ids = args.ids or all_ids(sheet_dir)
    jobs = [(sheet_dir / f"{i}.png", find_prompt(sheet_dir, i), sheet_dir / "logs" / f"{i}.log") for i in ids]
    if not jobs:
        print(f"no prompts found in {sheet_dir / 'prompts'}")
        return 1
    refs = with_template(list(args.refs), not args.no_template, args.template)

    def run_job(job) -> int:
        try:
            return CI.run(job[0], job[1], job[2], list(refs))
        except Exception as e:  # one failing job must not abort the batch
            print(f"{job[0].stem}: FAILED ({type(e).__name__}: {e})")
            return 1

    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        codes = list(pool.map(run_job, jobs))
    failed = sum(1 for c in codes if c)
    print(f"{len(codes) - failed}/{len(codes)} sheets OK" + (f", {failed} FAILED" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
