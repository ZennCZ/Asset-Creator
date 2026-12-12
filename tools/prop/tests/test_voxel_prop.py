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


# ---- effects as data (asset.json "fx", 2026-12-12)

EMBERS = {"name": "FxEmbers", "part": "Lantern_Neon", "kind": "glowspores", "color": "#FFB46B", "rate": 6}
GLOW = {"name": "FxGlow", "part": "Lantern_Neon", "kind": "light", "color": "#FFB46B", "range": 8,
        "brightness": 1.5, "pulse": 3}
CHEST = ["Chest", "Chest_P2", "Chest_Neon"]
GLINT = {"name": "FxGlint", "part": "Chest_Neon", "kind": "glint", "color": "#FFD966", "rate": 4, "dir": "Top"}
OPEN = {"name": "FxOpen", "part": "Chest", "kind": "sunburst", "color": "#FFD966", "burst": 24, "scale": 1.5,
        "surface": True}
FLASH = {"name": "FxOpenLight", "part": "Chest", "kind": "light", "color": "#FFE9A8", "range": 12,
         "brightness": 2, "flash": 0.4}


def test_fx_kinds_are_the_static_kinds():
    assert "flowertrail" not in VP.FX_KINDS
    assert set(VP.FX_KINDS) == {"light", "sparkle", "puff", "dirt", "glowspores", "dew", "petals", "bloom",
                                "sunburst", "glint"}


def test_good_lantern_and_chest_fx_pass():
    assert VP.fx_problems([], OBJS) == []
    assert VP.fx_problems([GLOW, EMBERS], OBJS) == []
    assert VP.fx_problems([GLINT, OPEN, FLASH], CHEST) == []
    petals = {"name": "FxPetals", "part": "Chest", "kind": "petals", "color": "#F4A6C0", "burst": 12,
              "texture": "petal.png"}
    assert VP.fx_problems([petals], CHEST) == []


def test_fx_shape_errors():
    assert VP.fx_problems({"name": "FxA"}, OBJS) == ["fx must be a list of effect objects, got dict"]
    assert VP.fx_problems(["FxA"], OBJS) == ["fx entry 1 must be an object {name, part, kind, color, ...}"]


def test_fx_name_part_kind_color():
    bad = dict(EMBERS, name="Embers", part="Lantern_Flame", kind="flowertrail", color="orange")
    assert VP.fx_problems([bad], OBJS) == [
        "fx Embers: name must start with Fx",
        "fx Embers: part Lantern_Flame is not an object of the prop (have Lantern, Lantern_Glass, Lantern_Neon)",
        "fx Embers: kind flowertrail is not a prop kind (light, sparkle, puff, dirt, glowspores, dew, petals, "
        "bloom, sunburst, glint; flowertrail needs a motion)",
        "fx Embers: color 'orange' must be #RRGGBB"]
    assert VP.fx_problems([EMBERS, dict(EMBERS, rate=2)], OBJS) == ["fx FxEmbers: name used twice"]
    assert VP.fx_problems([dict(EMBERS, name=None)], OBJS)[0] == "fx None: name must start with Fx"


def test_fx_particle_burst_or_rate():
    both = dict(EMBERS, burst=12)
    neither = {k: v for k, v in EMBERS.items() if k != "rate"}
    msg = ('needs exactly one of "burst" (6–40, fired by game code with :Emit) or "rate" '
           '(> 0 and ≤ 16 per second, always on)')
    assert VP.fx_problems([both], OBJS) == [f"fx FxEmbers: {msg}"]
    assert VP.fx_problems([neither], OBJS) == [f"fx FxEmbers: {msg}"]
    assert VP.fx_problems([dict(OPEN, burst=4)], CHEST) == ["fx FxOpen: burst 4 outside 6–40"]
    assert VP.fx_problems([dict(OPEN, burst=12.5)], CHEST) == ["fx FxOpen: burst 12.5 outside 6–40"]
    assert VP.fx_problems([dict(EMBERS, rate=20)], OBJS) == ["fx FxEmbers: rate 20 outside 0–16 (> 0)"]
    assert VP.fx_problems([dict(EMBERS, rate=0)], OBJS) == ["fx FxEmbers: rate 0 outside 0–16 (> 0)"]
    assert VP.fx_problems([dict(EMBERS, motion="run")], OBJS) == [
        'fx FxEmbers: props have no motions: remove "motion" ("rate" is always on, "burst" is fired by game code)']


def test_fx_optional_fields():
    bad = dict(EMBERS, dir="Up", scale=0, surface="yes", texture="x.png")
    assert VP.fx_problems([bad], OBJS) == [
        "fx FxEmbers: dir Up must be one of Top, Front, Back, Left, Right, Bottom",
        "fx FxEmbers: scale 0 must be a number > 0",
        "fx FxEmbers: surface must be true or false",
        "fx FxEmbers: texture is only for petals, bloom"]
    assert VP.fx_problems([dict(EMBERS, range=8)], OBJS) == ["fx FxEmbers: range is not a field of kind glowspores"]


def test_fx_light_rules():
    assert VP.fx_problems([dict(GLOW, range=0, brightness=20)], OBJS) == [
        "fx FxGlow: range 0 outside 0–60 studs (> 0)",
        "fx FxGlow: brightness 20 outside 0–10 (> 0)"]
    both = dict(GLOW, flash=0.4)
    neither = {k: v for k, v in GLOW.items() if k != "pulse"}
    msg = 'needs exactly one of "pulse" (seconds, always on) or "flash" (seconds, fired by game code)'
    assert VP.fx_problems([both], OBJS) == [f"fx FxGlow: {msg}"]
    assert VP.fx_problems([neither], OBJS) == [f"fx FxGlow: {msg}"]
    assert VP.fx_problems([dict(GLOW, pulse=0)], OBJS) == ["fx FxGlow: pulse 0 must be seconds > 0"]
    assert VP.fx_problems([dict(GLOW, rate=4, dir="Top")], OBJS) == [
        "fx FxGlow: rate is not a field of kind light", "fx FxGlow: dir is not a field of kind light"]


def test_fx_phone_budget():
    lights = [dict(GLOW, name=f"FxGlow{i}") for i in range(2)]
    assert VP.fx_problems(lights, OBJS) == []
    assert VP.fx_problems(lights, OBJS, light=LIGHT) == [
        'phone budget: 3 lights (2 in fx + asset.json "light"), at most 2']
    assert VP.fx_problems(lights + [dict(GLOW, name="FxGlow2")], OBJS) == [
        "phone budget: 3 lights (3 in fx), at most 2"]
    streams = [dict(EMBERS, name=f"FxE{i}", rate=10) for i in range(4)]
    assert VP.fx_problems(streams, OBJS) == [
        "phone budget: 4 always-on emitters (rate), at most 3: make some a burst",
        "phone budget: rates add up to 40 per second, at most 24"]


def test_class_tris_from_the_style_budget():
    budget = {"tris": [100, 8000], "classTris": {"tiny": [1000, 2500], "small": [2500, 5000]}}
    assert VP.class_tris(budget, "tiny") == (1000, 2500)
    assert VP.class_tris(budget, "small") == (2500, 5000)
    assert VP.class_tris(budget, "huge") == (8000, 8000)
    assert VP.class_tris({"tris": [100, 8000]}, "small") == (8000, 8000)


def test_fx_unhashable_name_and_bool_numbers_fail_without_crashing():
    objs = ["Box"]
    bad = [{"name": ["x"], "part": "Box", "kind": "glint", "color": "#FFFFFF", "rate": 2},
           {"name": "FxA", "part": "Box", "kind": "glint", "color": "#FFFFFF", "rate": True},
           {"name": "FxB", "part": "Box", "kind": "sparkle", "color": "#FFFFFF", "burst": True}]
    fails = VP.fx_problems(bad, objs)
    assert any("Fx" in f and "name" in f for f in fails)
    assert any("FxA" in f for f in fails) and any("FxB" in f for f in fails)
