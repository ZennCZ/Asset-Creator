import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import voxel_prop as VP  # noqa: E402

LIGHT = {"type": "PointLight", "color": "#FFB46B", "range": 8, "brightness": 1.5, "at": "Lantern_Neon"}
OBJS = ["Lantern", "Lantern_Glass", "Lantern_Neon"]
PALE = {"lightness": 0.8, "saturation": 0.1, "texels": 900}


def test_object_roles():
    assert VP.object_role("Lantern", "Lantern") == "opaque"
    assert VP.object_role("Lantern", "Lantern_P2") == "opaque"
    assert VP.object_role("Lantern", "Lantern_P4") == "opaque"
    assert VP.object_role("Lantern", "Lantern_Glass") == "glass"
    assert VP.object_role("Lantern", "Lantern_Neon") == "neon"
    for bad in ("Lantern_P1", "Lantern_P5", "Lantern_glass", "Cube", "LanternLid", "Lantern.001"):
        assert VP.object_role("Lantern", bad) is None, bad


def test_glass_stats_use_only_drawn_texels():
    px = np.array([[0.84, 0.91, 0.93, 1.0], [0.0, 0.0, 0.0, 0.0]])
    assert VP.glass_stats(px) == {"lightness": 0.885, "saturation": 0.097, "texels": 1}
    assert VP.glass_stats(np.zeros((4, 4))) == {"lightness": 0.0, "saturation": 0.0, "texels": 0}


def test_pale_glass_passes():
    assert VP.glass_problems("Lantern", OBJS, {"transparency": 0.4}, PALE) == []


def test_dark_or_saturated_glass_fails():
    fails = VP.glass_problems("Lantern", OBJS, {"transparency": 0.4},
                              {"lightness": 0.45, "saturation": 0.5, "texels": 10})
    assert fails == [
        "glass cells too dark: mean lightness 0.45 < 0.6 (dark cells look muddy behind glass)",
        "glass cells too saturated: mean saturation 0.50 > 0.35 (pale tints only)"]


def test_transparency_range_and_pairing():
    assert VP.glass_problems("Lantern", OBJS, {"transparency": 0.9}, PALE) == [
        "glass transparency 0.9 outside 0.2–0.7"]
    assert VP.glass_problems("Lantern", OBJS, None, PALE) == [
        'object Lantern_Glass but asset.json has no "glass": {"transparency": 0.4}']
    assert VP.glass_problems("Lantern", ["Lantern"], {"transparency": 0.4}, None) == [
        'asset.json "glass" but no object Lantern_Glass']
    assert VP.glass_problems("Lantern", ["Lantern"], None, None) == []
    assert VP.glass_problems("Lantern", OBJS, {"transparency": 0.4}, {"lightness": 0, "saturation": 0,
                                                                    "texels": 0}) == [
        "object Lantern_Glass: its texture has no drawn texels"]


def test_light_rules():
    assert VP.light_problems(None, OBJS) == []
    assert VP.light_problems(LIGHT, OBJS) == []
    bad = dict(LIGHT, type="SpotLight", color="orange", range=0, brightness=20, at="Lantern_Flame")
    assert VP.light_problems(bad, OBJS) == [
        "light type SpotLight: only PointLight",
        "light color 'orange' must be #RRGGBB",
        "light range 0 outside 0–60 (> 0)",
        "light brightness 20 outside 0–10 (> 0)",
        "light at Lantern_Flame: not an object of the prop (have Lantern, Lantern_Glass, Lantern_Neon)"]
    assert VP.light_problems("PointLight", OBJS) == ["light must be an object {type, color, range, brightness, at}"]
