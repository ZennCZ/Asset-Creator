"""One Codex CLI image run, safe to run in parallel.

    python3 tools/sheets/codex_image.py <out.png> <prompt.md> <log> [reference image ...]

The prompt must tell Codex to save the PNG as basename(<out.png>) in the current folder. Parallel runs share the
generated_images folder, so the image is copied from this run's own session folder (session id read from the log).
"""
from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import config as CFG  # noqa: E402


TIMEOUT_S = 900  # a sheet takes 3-4 minutes


def codex_command(prompt_text: str, refs: list[str]) -> list[str]:
    """The prompt goes BEFORE -i: `-i <FILE>...` would swallow a trailing prompt."""
    cmd = ["codex", "exec", "--skip-git-repo-check", "-s", "workspace-write", "-C", ".", prompt_text]
    for ref in refs:
        cmd += ["-i", ref]
    return cmd


def own_image(log_text: str, images_root: Path, since: float | None = None) -> tuple[Path | None, str | None]:
    """Newest PNG of this run's session; with `since`, PNGs older than the run start are ignored (stale)."""
    m = re.search(r"session id: (\S+)", log_text)
    if not m:
        return None, None
    pngs = [p for p in (images_root / m.group(1)).glob("*.png") if since is None or p.stat().st_mtime >= since]
    own = sorted(pngs, key=lambda p: p.stat().st_mtime)
    return (own[-1] if own else None), m.group(1)


def _md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def run(out: Path, prompt: Path, log: Path, refs: list[str]) -> int:
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    Path(log).parent.mkdir(parents=True, exist_ok=True)
    refs = [str(Path(r).resolve()) for r in refs]
    started = time.time() - 2  # small slack for coarse filesystem mtimes
    with open(log, "w", encoding="utf-8") as f:
        try:
            subprocess.run(codex_command(Path(prompt).read_text(encoding="utf-8"), refs), cwd=out.parent,
                           stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            print(f"{out.name}: Codex timed out after {TIMEOUT_S}s")
        except FileNotFoundError:
            print(f"{out.name}: Codex CLI is not installed or not on PATH")
    src, session = own_image(Path(log).read_text(encoding="utf-8", errors="replace"), CFG.codex_images(), started)
    if not src:
        print(f"{out.name}: FAILED (no image in own run, see {log})")
        return 1
    if out.exists() and _md5(out) == _md5(src):
        print(f"{out.name}: OK")
    else:
        shutil.copy2(src, out)
        print(f"{out.name}: OK (copied from own run {session})")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    sys.exit(run(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4:]))
