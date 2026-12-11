"""The vault's blank sheet template (make_sheet_template.py): layout, determinism, output."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make_sheet_template as T  # noqa: E402

REQUIRED = {"HEADER", "TURNAROUND", "3/4 HERO", "COMPONENTS", "MATERIAL COLORS", "ASSEMBLY KEY", "POSES", "SCALE",
            "SIGNATURE DETAIL"}


def test_layout_has_every_panel_inside_the_canvas_without_overlap():
    boxes = T.layout()
    assert set(boxes) == REQUIRED
    for name, (x0, y0, x1, y1) in boxes.items():
        assert 0 <= x0 < x1 <= T.W and 0 <= y0 < y1 <= T.H, name
    items = list(boxes.items())
    for i, (a, (ax0, ay0, ax1, ay1)) in enumerate(items):
        for b, (bx0, by0, bx1, by1) in items[i + 1:]:
            assert ax1 <= bx0 or bx1 <= ax0 or ay1 <= by0 or by1 <= ay0, f"{a} overlaps {b}"


def test_fixed_counts_match_the_prompt_skeleton():
    assert T.VIEWS == ("FRONT", "SIDE", "BACK")
    assert T.POSES == ("IDLE", "WALK", "EAT", "CELEBRATE")
    assert T.SWATCHES == 8 and T.COMPONENT_GRID == (4, 3)


def test_render_is_deterministic_and_uses_the_palette():
    a, b = T.render(), T.render()
    assert a.size == (1536, 1024) and a.mode == "RGB"
    assert a.tobytes() == b.tobytes()
    assert a.getpixel((8, 8)) == T.PAPER                  # between grid lines
    assert a.getpixel((30, 26)) == T.ACCENT               # title tab
    assert a.getpixel((25, 300)) == T.INK                 # left border of TURNAROUND


def test_main_writes_the_png(tmp_path):
    out = tmp_path / "t.png"
    assert T.main([str(out)]) == 0
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_main_help_exits_zero_and_writes_nothing(tmp_path, monkeypatch, capsys):
    import pytest

    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as e:
        T.main(["-h"])
    assert e.value.code == 0 and "usage" in capsys.readouterr().out.lower()
    assert list(tmp_path.iterdir()) == []


def test_main_writes_the_png_to_the_given_path(tmp_path):
    out = tmp_path / "t.png"
    assert T.main([str(out)]) == 0 and out.read_bytes()[:4] == b"\x89PNG"


def test_main_rejects_unknown_flags():
    import pytest

    with pytest.raises(SystemExit) as e:
        T.main(["--bogus"])
    assert e.value.code == 2
