"""Effect textures of the biome packs are white / grey shapes on transparent, 128 px, drawn without AI.

    uv run --no-project --with pytest --with pillow python -m pytest "tools/fx/tests" -q
"""
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import make_fx_textures as M  # noqa: E402


def test_shapes(tmp_path):
    out = M.write_all(tmp_path)
    assert sorted(p.name for p in out) == ["flower.png", "petal.png"]
    for p in out:
        im = Image.open(p)
        assert im.mode == "RGBA" and im.size == (128, 128)
        a = im.getchannel("A")
        assert a.getpixel((0, 0)) == 0 and a.getpixel((127, 127)) == 0      # transparent corners
        assert a.getextrema()[1] == 255                                    # a solid core
        r, g, b, _ = im.getpixel((64, 64))
        assert abs(r - g) <= 2 and abs(g - b) <= 2                         # greyscale: the emitter tints it
        assert max(im.convert("L").getdata()) >= 240                       # a white-hot part


def test_deterministic(tmp_path):
    a = [p.read_bytes() for p in M.write_all(tmp_path / "a")]
    b = [p.read_bytes() for p in M.write_all(tmp_path / "b")]
    assert a == b
