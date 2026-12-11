"""showcase.py: segment syntax, timeline layout and the bitrate for a size limit (no Blender needed).

    uv run --no-project --with pytest --with pillow python -m pytest "tools/anim/tests/test_showcase.py" -q
"""
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import showcase  # noqa: E402

LENGTHS = {"Idle": 8.0, "Walk": 1.33, "Run": 0.85, "Celebrate": 1.9}


def test_parse_seq_modes():
    assert showcase.parse_seq("Idle:4, Celebrate ,Walk:2c") == [
        ("Idle", "s", 4.0), ("Celebrate", "once", None), ("Walk", "c", 2.0)]


def test_parse_seq_empty_is_an_error():
    with pytest.raises(ValueError):
        showcase.parse_seq(" , ")


def test_layout_starts_and_durations():
    segs = showcase.layout(showcase.parse_seq("Idle:4,Celebrate,Walk:2c,Run:3c"), LENGTHS)
    assert [s["start"] for s in segs] == [0.0, 4.0, 5.9, 8.56]
    assert [s["dur"] for s in segs] == [4.0, 1.9, 2.66, 2.55]
    assert [s["loop"] for s in segs] == [True, False, True, True]


def test_layout_unknown_clip():
    with pytest.raises(ValueError, match="Fly"):
        showcase.layout(showcase.parse_seq("Fly"), LENGTHS)


def test_default_seq_uses_only_shipped_clips():
    names = {n for n, _, _ in showcase.parse_seq(showcase.DEFAULT_SEQ)}
    assert names <= {"Idle", "Walk", "Run", "Eat", "Celebrate", "Spawn"}


def test_bitrate_stays_under_the_limit_and_the_cap():
    kbps = showcase.video_kbps(14.0, 9.5)
    assert kbps * 1000 * 14.0 / 8 < 9.5 * 1024 * 1024
    assert showcase.video_kbps(2.0, 9.5) == 8000
