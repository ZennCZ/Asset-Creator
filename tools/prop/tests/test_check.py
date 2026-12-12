import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check as C  # noqa: E402

BUDGET = {"tris": [150, 3000], "textures": 1, "textureSize": 512}
ASSET = {"name": "OakChest", "sizeStuds": 4.0, "collision": "Box", "style": "lowpoly"}


def report(**over):
    r = {"lf": {"passed": True, "failures": []}, "objects": ["OakChest"], "tris": 1200,
         "dims": [4.0, 2.5, 3.0], "origin_offset": [0.0, 0.0, 0.0], "images": [[512, 512]]}
    r.update(over)
    return r


def test_good_prop_passes():
    assert C.evaluate(report(), ASSET, BUDGET) == []


def test_every_rule_reports():
    bad = report(lf={"passed": False, "failures": ["A2 not watertight"]}, objects=["Cube"], tris=5000,
                 dims=[5.0, 2.0, 2.0], origin_offset=[0.0, 0.0, 0.5], images=[[1024, 1024], [512, 512]])
    fails = C.evaluate(bad, dict(ASSET, collision="Mesh"), BUDGET)
    assert "lf: A2 not watertight" in fails
    assert "tris 5000 over the lowpoly budget 3000" in fails
    assert "size 5.00 studs, brief says 4.00 (±5 %)" in fails
    assert "origin 0.50 studs from the bottom centre (max 0.10)" in fails
    assert "collision 'Mesh' is not one of Box, Hull, Default, PreciseConvexDecomposition" in fails
    assert "2 textures, budget 1" in fails
    assert "texture 1024 px over 512" in fails
    assert "no object named OakChest (found: Cube)" in fails


def test_pbr_needs_four_maps():
    fails = C.evaluate(report(images=[[1024, 1024]], maps=["color"]), dict(ASSET, style="pbr"),
                       {"tris": [500, 10000], "textures": 4, "textureSize": 1024})
    assert "PBR maps missing: metalness, normal, roughness" in fails
