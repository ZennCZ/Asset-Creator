import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make_prop_template as PT  # noqa: E402


def test_panels_inside_canvas_and_apart():
    boxes = list(PT.PANELS.values())
    for name, (x0, y0, x1, y1) in PT.PANELS.items():
        assert 0 <= x0 < x1 <= PT.W and y1 <= PT.H
        assert y0 >= (0 if name == "HEADER" else 22)  # 22 px for the title tab above each panel
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


def test_render_size(tmp_path):
    out = tmp_path / "t.png"
    assert PT.main([str(out)]) == 0
    from PIL import Image
    assert Image.open(out).size == (PT.W, PT.H)
