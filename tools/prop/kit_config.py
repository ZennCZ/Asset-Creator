#!/usr/bin/env python3
"""Write the config.json the fwjelaa make-model kit expects, with no owner id (the kit's uploads stay disabled;
uploads go through tools/upload after the user's Restricted confirmation).

    python3 tools/prop/kit_config.py [--prefix NAME]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "third_party" / "fwjelaa" / "make-model"


def write(kit: Path = KIT, prefix: str = "") -> Path:
    if not Path(kit).is_dir():
        raise SystemExit(f"make-model kit not found at {kit} (expected third_party/fwjelaa/make-model)")
    path = Path(kit) / "config.json"
    path.write_text(json.dumps({"group_id": "", "user_id": "", "name_prefix": prefix}, indent=1) + "\n",
                    encoding="utf-8")
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--prefix", default="")
    print(write(prefix=ap.parse_args().prefix))
    sys.exit(0)
