import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import views as V  # noqa: E402


def close(a, b, tol=1e-9):
    return all(abs(x - y) < tol for x, y in zip(a, b))


def test_top_view_is_square_on_with_back_up():
    rot = V.look_rotation(V.TOP[0], V.TOP[1])
    cols = [[rot[r][c] for r in range(3)] for c in range(3)]  # camera X, Y, Z in world space
    assert close(cols[0], (1, 0, 0))   # image right = world +X: a box edge is horizontal
    assert close(cols[1], (0, 1, 0))   # image up = world +Y (back)
    assert close(cols[2], (0, 0, 1))   # camera looks down -Z


def test_side_views_keep_world_up():
    for view, d in V.SILHOUETTES.items():
        rot = V.look_rotation(d, V.WORLD_UP)
        x_axis = [rot[r][0] for r in range(3)]
        assert abs(x_axis[2]) < 1e-9, view   # horizon stays level
        z_axis = [rot[r][2] for r in range(3)]
        n = sum(v * v for v in d) ** 0.5
        assert close(z_axis, [v / n for v in d]), view   # camera sits on the view direction


def test_look_rotation_rejects_up_parallel_to_view():
    with pytest.raises(ValueError):
        V.look_rotation((0, 0, 1), (0, 0, 1))


def test_three_silhouette_views():
    assert list(V.SILHOUETTES) == ["front", "side", "three_quarter"]


def test_file_names():
    assert V.silhouette_name("Chest", "side") == "Chest_silhouette_side.png"
    assert V.top_name("Chest") == "Chest_top.png"
    assert V.strip_name("Chest") == "Chest_silhouettes_64.png"
    assert V.lf_silhouette_name("Chest") == "Chest_silhouette.png"


def test_strip_crops_each_silhouette_to_64_px():
    white = np.ones((100, 200))
    a = white.copy(); a[20:60, 50:130] = 0     # 40 x 80 shape
    b = white.copy(); b[10:90, 90:110] = 0     # 80 x 20 shape
    strip = V.make_strip([a, b], height=64, margin=0, gap=4)
    assert strip.shape[0] == 64
    assert strip.shape[1] == 128 + 4 + 16       # widths scale with the crop: 80*64/40, 20*64/80
    assert strip[:, :128].min() < 0.01 and strip[:, 128:132].min() == 1.0   # white gap between


def test_strip_survives_an_empty_render():
    strip = V.make_strip([np.ones((10, 10))], height=64)
    assert strip.shape[0] == 64 and strip.min() == 1.0


def test_strip_tile_width_is_capped_for_thin_crops():
    img = np.ones((200, 200)); img[100:101, 0:200] = 0   # 1 px tall line
    strip = V.make_strip([img], height=64, margin=2)
    assert strip.shape == (64, 4 * 60 + 4)


def test_color_source_prefers_the_colour_map():
    assert V.color_source(["color", "normal"], True) == "TEXTURE"
    assert V.color_source([], True) == "VERTEX"
    assert V.color_source(["normal"], False) == "MATERIAL"


def test_id_masks_split_glass_neon_and_rest():
    img = np.zeros((2, 3, 3))
    img[0, 0] = V.ID_GLASS
    img[0, 1] = V.ID_NEON
    img[0, 2] = V.BACKGROUND
    img[1, 0] = (0.9, 0.1, 0.95)          # anti-aliased glass edge
    glass, neon = V.id_masks(img)
    assert glass.tolist() == [[True, False, False], [True, False, False]]
    assert neon.tolist() == [[False, True, False], [False, False, False]]


def test_composite_mixes_glass_and_boosts_neon():
    lit = np.full((1, 3, 3), 0.5)
    behind = np.zeros((1, 3, 3)); behind[0, 0] = (1.0, 0.0, 0.0)
    flat = np.full((1, 3, 3), 0.6)
    glass = np.array([[True, False, False]])
    neon = np.array([[False, True, False]])
    out = V.composite(lit, behind, flat, glass, neon, transparency=0.4)
    assert np.allclose(out[0, 0], (0.7, 0.3, 0.3))        # 0.5 * 0.6 + behind * 0.4
    assert np.allclose(out[0, 1], min(1.0, 0.6 * V.NEON_GAIN))
    assert np.allclose(out[0, 2], 0.5)


def test_composite_without_glass_or_neon_is_the_lit_render():
    lit = np.random.default_rng(1).random((4, 4, 3))
    assert np.array_equal(V.composite(lit), lit)


def test_prop_view_names_match_the_lf_review_names():
    assert [V.view_name("Lantern", v) for v in V.PROP_VIEWS] == [
        "Lantern_front.png", "Lantern_three_quarter.png", "Lantern_top.png"]
    assert V.PROP_VIEWS["top"] == V.TOP
