"""voxlib "kind": "prop" (2026-12-12): defaults, grid check, page layout, roles, objects, asset.json.

    uv run --no-project --with pytest --with pillow python -m pytest tools/voxel/tests/test_prop.py -q
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import voxlib  # noqa: E402

_spec = importlib.util.spec_from_file_location("mini_lantern", ROOT / "examples/props/MiniLantern/spec_gen.py")
ML = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ML)


def lantern(**over) -> dict:
    s = ML.make_spec()
    s.update(over)
    return s


def slab_spec(n: int, glass: bool = False) -> dict:
    """n flat 60 x 1 x 60 slabs (y = 0, 2, 4 ...): two 60 x 60 faces each, 2 slabs per 1024 page at 8 px."""
    return {"kind": "prop", "id": "Slabs", "grid": 0.1, "palette": {"w": [200, 200, 200]},
            "prop": {"sizeStuds": 6.0, "class": "medium", "collision": "Box"},
            "parts": [{"name": f"S{i}", "glass": glass and i == 0,
                       "shapes": [{"box": [-30, 2 * i, -30, 30, 2 * i + 1, 30], "color": "w"}]}
                      for i in range(n)]}


@pytest.fixture(scope="module")
def built():
    return voxlib.build(ML.make_spec())


# ---- spec defaults and refusals

def test_prop_spec_fills_rig_defaults_and_max_atlas():
    s = voxlib.prop_spec(lantern())
    assert s["maxAtlas"] == 1024
    assert all(p["parent"] == "Root" and p["pivot"] == [0, 0, 0] for p in s["parts"])


@pytest.mark.parametrize("key", ["expressions", "mutationKeep", "fossilSkin", "clips", "mutations"])
def test_prop_refuses_rig_keys(key):
    with pytest.raises(ValueError, match="props have no rig, clips, mutations or expressions"):
        voxlib.prop_spec(lantern(**{key: []}))


def test_prop_refuses_other_max_atlas_and_own_page():
    with pytest.raises(ValueError, match="maxAtlas is always 1024"):
        voxlib.prop_spec(lantern(maxAtlas=2048))
    s = lantern()
    s["parts"][0]["ownPage"] = True
    with pytest.raises(ValueError, match="ownPage"):
        voxlib.prop_spec(s)


def test_prop_needs_the_prop_block():
    s = lantern()
    del s["prop"]
    with pytest.raises(ValueError, match='kind prop needs "prop"'):
        voxlib.prop_spec(s)
    with pytest.raises(ValueError, match="prop: missing class, collision"):
        voxlib.prop_spec(lantern(prop={"sizeStuds": 2}))


def test_roles_glass_neon_mirror_and_one_opaque_part():
    s = lantern()
    s["parts"].append({"name": "Pane2", "mirrorOf": "Pane"})
    assert voxlib.prop_roles(s) == {"Frame": "opaque", "Candle": "opaque", "Pane": "glass", "Flame": "neon",
                                    "Pane2": "glass"}
    s["parts"][2]["neon"] = True
    with pytest.raises(ValueError, match="glass and neon at once"):
        voxlib.prop_roles(s)
    only_glass = lantern(parts=[{"name": "Pane", "glass": True, "shapes": ML.pane_shapes()}])
    with pytest.raises(ValueError, match="at least one part must be opaque"):
        voxlib.prop_spec(only_glass)


# ---- grid

def test_grid_inside_range_passes():
    s = voxlib.prop_spec(lantern())
    assert voxlib.prop_grid_problem(voxlib.load_parts(s), s["grid"]) is None


def test_grid_too_coarse_fails_with_the_grid_that_fits():
    small = lantern(grid=0.1, parts=[{"name": "Box", "shapes": [{"box": [-5, 0, -5, 5, 20, 5], "color": "iron"}]}])
    with pytest.raises(ValueError, match=r'20 cells long at grid 0.1 .*allowed 32–96 .*use "grid": 0.033'):
        voxlib.build(small)


def test_grid_too_fine_fails():
    big = lantern(grid=0.01, parts=[{"name": "Box", "shapes": [{"box": [-5, 0, -5, 5, 100, 5], "color": "iron"}]}])
    with pytest.raises(ValueError, match=r'100 cells long .*use "grid": 0.017'):
        voxlib.build(big)


# ---- pixelsPerCell and pages

def test_layout_small_prop_keeps_12_px_and_role_pages():
    ppc, groups, roles = voxlib.prop_layout(voxlib.prop_spec(lantern()))
    assert ppc == 12
    assert roles == ["opaque", "glass", "neon"]
    assert groups == [["Frame", "Candle"], ["Pane"], ["Flame"]]


def test_layout_steps_pixels_per_cell_down_until_a_part_fits():
    ppc, groups, _ = voxlib.prop_layout(voxlib.prop_spec(slab_spec(1)))
    assert ppc == 8 and len(groups) == 1


def test_layout_starts_at_the_spec_value():
    ppc, _, _ = voxlib.prop_layout(voxlib.prop_spec(lantern(pixelsPerCell=10)))
    assert ppc == 10


def test_more_than_four_pages_fails():
    with pytest.raises(ValueError, match="atlas pages .*max 4.*split the prop or raise the grid"):
        voxlib.prop_layout(voxlib.prop_spec(slab_spec(9)))


def test_glass_has_one_page_of_its_own():
    _, groups, roles = voxlib.prop_layout(voxlib.prop_spec(slab_spec(2, glass=True)))
    assert roles == ["opaque", "glass"] and groups == [["S1"], ["S0"]]


# ---- build()

def test_build_rig_has_kind_roles_and_objects(built):
    rig = built["rig"]
    assert rig["kind"] == "prop" and rig["maxAtlas"] == 1024 and rig["atlas"]["pixelsPerCell"] == 12
    assert [a["role"] for a in rig["atlases"]] == ["opaque", "glass", "neon"]
    assert all(a["width"] <= 1024 and a["height"] <= 1024 for a in rig["atlases"])
    assert rig["parts"]["Pane"]["role"] == "glass" and rig["parts"]["Frame"]["parent"] == "Root"
    assert rig["objects"] == [
        {"name": "MiniLantern", "page": 1, "role": "opaque", "parts": ["Frame", "Candle"]},
        {"name": "MiniLantern_Glass", "page": 2, "role": "glass", "parts": ["Pane"]},
        {"name": "MiniLantern_Neon", "page": 3, "role": "neon", "parts": ["Flame"]},
    ]
    assert max(rig["root"]["size"]) == pytest.approx(2.0)


def test_neon_texels_take_no_ao(built):
    page = built["pages"][2]["atlas"]
    pal = [tuple(ML.PALETTE[c]) for c in ("flame", "flameCore")]
    for r, g, b, a in page.getdata():
        if a == 0:
            continue
        assert any(all(abs(x - y) <= y * 0.03 + 1 for x, y in zip((r, g, b), c)) for c in pal), (r, g, b)


def test_objects_name_extra_opaque_pages():
    rig = {"id": "Ship", "atlases": [{"role": "opaque", "parts": ["A"]}, {"role": "opaque", "parts": ["B"]},
                                     {"role": "glass", "parts": ["G"]}]}
    assert [o["name"] for o in voxlib.prop_objects(rig)] == ["Ship", "Ship_P2", "Ship_Glass"]


ANIMAL = {"id": "T", "grid": 0.1, "palette": {"fur": [100, 100, 110], "eye": [20, 20, 20]},
          "parts": [{"name": "Body", "parent": "Root", "pivot": [0, 3, 0],
                     "shapes": [{"box": [-4, 0, -4, 4, 6, 4], "color": "fur"},
                                {"box": [-3, 4, -4, -2, 5, -3], "color": "eye", "op": "paint", "mirror": "x"}]},
                    {"name": "LegL", "parent": "Body", "pivot": [2, 1, 0],
                     "shapes": [{"box": [1, -3, -1, 3, 0, 1], "color": "fur"}]},
                    {"name": "LegR", "mirrorOf": "LegL"}]}


def _sha(data) -> str:
    raw = data if isinstance(data, bytes) else json.dumps(data, sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()


# (rig.json, atlas pixels, mesh.json) of ANIMAL built by voxlib at befccf0 (before props), unpaged and paged
ANIMAL_PINNED = {
    None: ("db3ab87feb33147853f506d1f9393950a259f1d61fc256f63000c2001f38d1d1",
           "c798dbffd485d4f615eae001e56ad57568d6f92a2ab2a8e05118197189ca5718",
           "6620475684c739624e04207149d92df9e3f652413451f9b5621c5ea03c227231"),
    1024: ("5ffc14c65340eed40e5fed8bdde88a4567032f3ebdf32a3e02bdf5b4f85434a6",
           "c798dbffd485d4f615eae001e56ad57568d6f92a2ab2a8e05118197189ca5718",
           "37a83201520b71ea7251103fc1bc81b514d20d28e0c379960ac660a089af6617"),
}


@pytest.mark.parametrize("max_atlas", [None, 1024])
def test_animal_specs_are_unchanged(max_atlas):
    spec = ANIMAL if max_atlas is None else dict(ANIMAL, maxAtlas=max_atlas)
    res = voxlib.build(spec)
    assert (_sha(res["rig"]), _sha(res["atlas"].tobytes()), _sha(res["mesh"])) == ANIMAL_PINNED[max_atlas]
    assert not {"kind", "objects"} & set(res["rig"]) and "role" not in res["rig"]["parts"]["Body"]


def test_animal_write_outputs_writes_no_asset_json(tmp_path):
    spec_file = tmp_path / "spec.json"
    spec_file.write_text(json.dumps(ANIMAL))
    res = voxlib.write_outputs(spec_file, tmp_path)
    assert res["warnings"] == [] and not (tmp_path / "asset.json").exists()


def test_prop_without_glass_or_neon_has_one_object_and_no_extra_keys(tmp_path):
    spec = lantern(parts=[p for p in lantern()["parts"] if p["name"] in ("Frame", "Candle")])
    for k in ("glass", "light", "symmetric"):
        del spec["prop"][k]
    spec_file = tmp_path / "spec.json"
    spec_file.write_text(json.dumps(spec))
    res = voxlib.write_outputs(spec_file, tmp_path)
    assert res["rig"]["objects"] == [{"name": "MiniLantern", "page": 1, "role": "opaque",
                                      "parts": ["Frame", "Candle"]}]
    assert len(res["rig"]["atlases"]) == 1
    meta = json.loads((tmp_path / "asset.json").read_text())
    assert not {"glass", "light", "symmetric"} & set(meta)
    assert sorted(p.name for p in tmp_path.glob("atlas*.png") if "keep" not in p.name) == ["atlas.png"]


def test_glass_too_big_for_one_page_names_the_fix():
    spec = slab_spec(1)
    spec["parts"] += [{"name": f"G{i}", "glass": True,
                       "shapes": [{"box": [-30, 2 * i + 2, -30, 30, 2 * i + 3, 30], "color": "w"}]}
                      for i in range(3)]
    with pytest.raises(voxlib.PropFit, match=r'the glass parts \(G0, G1, G2\) do not fit one 1024 page at '
                                             r'pixelsPerCell 8: give each of them "pixelsPerCell": \d .*'
                                             r'tried pixelsPerCell 12 -> 8'):
        voxlib.build(spec)


def test_spec_errors_are_not_reported_as_fit_problems():
    bad = lantern(parts=[{"name": "Box", "shapes": [{"blob": [0, 0, 0]}]}])
    with pytest.raises(ValueError, match="unknown shape") as e:
        voxlib.prop_layout(voxlib.prop_spec(bad))
    assert not isinstance(e.value, voxlib.PropFit) and "tried" not in str(e.value)


@pytest.mark.parametrize("size", [0, -2, "2", None, True])
def test_bad_size_studs_is_refused(size):
    s = lantern()
    s["prop"]["sizeStuds"] = size
    with pytest.raises(ValueError, match=r"prop.sizeStuds must be a number > 0"):
        voxlib.prop_spec(s)


@pytest.mark.parametrize("glass", [{"transparency": 0.1}, {"transparency": 0.9}, {"transparency": "0.4"}, 0.4])
def test_bad_glass_transparency_is_refused(glass):
    s = lantern()
    s["prop"]["glass"] = glass
    with pytest.raises(ValueError, match=r'prop.glass must be \{"transparency": 0.2–0.7\}'):
        voxlib.prop_spec(s)
    with pytest.raises(ValueError, match="prop.glass must be"):
        voxlib.prop_asset_fields(s, {"id": "X", "objects": []})


# ---- check() limits

def test_check_prop_defaults_are_prop_budgets():
    rig = {"kind": "prop", "tris": 7000, "parts": {f"P{i}": {"parent": "Root", "voxels": 1} for i in range(20)}}
    assert voxlib.check({}, rig) == []
    rig["tris"] = 9000
    assert voxlib.check({}, rig) == ["too many triangles: 9000 > 8000"]
    animal = {"tris": 7000, "parts": {}}
    assert voxlib.check({}, animal) == ["too many triangles: 7000 > 5000"]


# ---- asset.json

def test_write_outputs_merges_asset_json(tmp_path):
    (tmp_path / "asset.json").write_text(json.dumps({"pack": "prop", "style": "voxel", "slug": "mini",
                                                    "light": {"old": True}}))
    spec_file = tmp_path / "spec.json"
    spec_file.write_text(json.dumps(ML.make_spec()))
    res = voxlib.write_outputs(spec_file, tmp_path)
    meta = json.loads((tmp_path / "asset.json").read_text())
    assert meta == {"pack": "prop", "style": "voxel", "slug": "mini", "name": "MiniLantern", "sizeStuds": 2.0,
                    "class": "small", "collision": "Hull", "symmetric": "X", "model": "model.blend",
                    "glass": {"transparency": 0.4},
                    "light": {"type": "PointLight", "color": "#FFB46B", "range": 8, "brightness": 1.5,
                              "at": "MiniLantern_Neon"}}
    assert res["warnings"] == [] and res["issues"] == []
    assert sorted(p.name for p in tmp_path.glob("atlas*.png") if "keep" not in p.name) == [
        "atlas.png", "atlas_p2.png", "atlas_p3.png"]


def test_fx_round_trip_spec_to_asset_json(tmp_path):
    fx = [{"name": "FxGlow", "part": "MiniLantern_Neon", "kind": "light", "color": "#FFB46B", "range": 8,
           "brightness": 1.5, "pulse": 3}]
    (tmp_path / "asset.json").write_text(json.dumps({"pack": "prop", "fx": [{"name": "FxOld"}]}))
    spec = lantern()
    spec["prop"]["fx"] = fx
    spec_file = tmp_path / "spec.json"
    spec_file.write_text(json.dumps(spec))
    voxlib.write_outputs(spec_file, tmp_path)
    assert json.loads((tmp_path / "asset.json").read_text())["fx"] == fx
    del spec["prop"]["fx"]  # the spec drops fx: the stale list goes too
    spec_file.write_text(json.dumps(spec))
    voxlib.write_outputs(spec_file, tmp_path)
    assert "fx" not in json.loads((tmp_path / "asset.json").read_text())


@pytest.mark.parametrize("fx", [{"name": "FxA"}, "FxA", ["FxA"], [{"name": "FxA"}, 3]])
def test_fx_must_be_a_list_of_objects(fx):
    s = lantern()
    s["prop"]["fx"] = fx
    with pytest.raises(ValueError, match=r"prop.fx must be a list of effect objects"):
        voxlib.prop_spec(s)


def test_asset_fields_default_glass_and_drop_stale_keys():
    spec = lantern()
    del spec["prop"]["glass"], spec["prop"]["light"]
    rig = voxlib.build(spec)["rig"]
    fields = voxlib.prop_asset_fields(spec, rig)
    assert fields["glass"] == {"transparency": 0.4} and "light" not in fields
    no_glass = lantern(parts=[p for p in lantern()["parts"] if p["name"] != "Pane"])
    assert "glass" not in voxlib.prop_asset_fields(no_glass, voxlib.build(no_glass)["rig"])


def test_size_warning_when_built_size_misses_the_brief(tmp_path):
    spec = lantern()
    spec["prop"]["sizeStuds"] = 3.0
    spec_file = tmp_path / "spec.json"
    spec_file.write_text(json.dumps(spec))
    res = voxlib.write_outputs(spec_file, tmp_path)
    assert res["warnings"] == ["SIZE WARNING: built 2.00 studs, prop.sizeStuds 3.00 (±5 %): change the grid "
                               "(0.05 -> 0.0750) or the shapes"]


# ---- build.py (--no-blender): summary, pixels per cell and warnings reach stdout

def test_build_prints_prop_summary_and_size_warning(tmp_path):
    import subprocess
    spec = lantern()
    spec["prop"]["sizeStuds"] = 3.0
    spec_file = tmp_path / "spec.json"
    spec_file.write_text(json.dumps(spec))
    out = subprocess.run([sys.executable, str(HERE.parent / "build.py"), str(spec_file), "--no-blender"],
                         capture_output=True, text=True, check=True).stdout.splitlines()
    summary = json.loads(out[0])
    assert summary["kind"] == "prop" and summary["pixelsPerCell"] == 12 and summary["pages"] == 3
    assert summary["objects"] == ["MiniLantern", "MiniLantern_Glass", "MiniLantern_Neon"]
    assert out[1].startswith("PIXELS_PER_CELL 12 ")
    assert out[2].startswith("SIZE WARNING: built 2.00 studs, prop.sizeStuds 3.00")
