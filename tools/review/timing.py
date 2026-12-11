#!/usr/bin/env python3
"""How long one animal took to build (target <= 30 min).

    python3 tools/review/timing.py start "work/assets/animals/<Id>"
    python3 tools/review/timing.py stop "work/assets/animals/<Id>"
    python3 tools/review/timing.py report "work/assets/animals/<Id>" ["work/assets/animals/<Id2>" ...]

start / stop append {"event", "time"} to <animal>/timing.jsonl; minutes() sums every start -> stop span
(waiting between rounds with no builder running is not counted when the builder logs stop / start around it).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path


def log(animal: Path, event: str, at: float | None = None) -> None:
    with (Path(animal) / "timing.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"event": event, "time": at if at is not None else time.time()}) + "\n")


def minutes(animal: Path) -> float:
    f = Path(animal) / "timing.jsonl"
    if not f.exists():
        return 0.0
    total, started = 0.0, None
    for line in f.read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        if e["event"] == "start":
            started = e["time"]
        elif e["event"] == "stop" and started is not None:
            total += e["time"] - started
            started = None
    return round(total / 60, 1)


def main() -> None:
    cmd, animals = sys.argv[1], [Path(a) for a in sys.argv[2:]]
    if cmd in ("start", "stop"):
        log(animals[0], cmd)
    for a in animals:
        print(f"{a.name}: {minutes(a)} min")


if __name__ == "__main__":
    main()
