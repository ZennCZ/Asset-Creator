#!/usr/bin/env python3
"""Low-poly blockout with Sculta (GPL-3.0, called through npx, never copied into the vault).

    python3 tools/prop/sculta.py <file.sculta> <out folder>    # -> blockout.glb, blockout.png, critique on stdout
Exit codes: 0 ok, 4 no Node (use the Blender-only route), 3 not watertight, other = Sculta error.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

NO_NODE = 4  # our own code, kept apart from Sculta's (3 = not watertight)


def build(src: Path, out: Path) -> int:
    npx = shutil.which("npx")
    if not npx:
        print("no npx (Node.js): use the Blender-only route of Start – Prop Build")
        return NO_NODE
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cmd = [npx, "-y", "sculta-3d", "eval", "--scene", "--critique", "--strict", "--out", str(out / "blockout.glb"),
           "--render", str(out / "blockout.png"), str(Path(src).resolve())]  # absolute: never read as a flag
    run = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    print((run.stdout + run.stderr).strip())
    if run.returncode == 3:
        print("not watertight: fix the open shells in the .sculta file (strict manifold check)")
    return run.returncode


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(build(Path(sys.argv[1]), Path(sys.argv[2])))
