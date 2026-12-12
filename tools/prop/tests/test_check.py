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


def test_tris_capped_at_roblox_mesh_limit():
    fails = C.evaluate(report(tris=25000), ASSET, {"tris": [500, 30000], "textures": 1, "textureSize": 512})
    assert "tris 25000 over the Roblox per-mesh limit 20000" in fails


def test_one_mesh_object_and_one_material():
    fails = C.evaluate(report(objects=["OakChest", "Lid"], materials=2), ASSET, BUDGET)
    assert "2 mesh objects (OakChest, Lid): merge into one object named OakChest; multi-part props come later" \
        in fails
    assert "2 material slots, Roblox allows one material per MeshPart" in fails


# ---- main(): stale / partial gates, bad asset.json

import json  # noqa: E402

import config as CFG  # noqa: E402  (tools/common, on sys.path through check)


class Run:
    def __init__(self, code):
        self.returncode, self.stdout, self.stderr = code, "", "boom"


def make_asset(tmp_path, **over):
    meta = dict(ASSET, model="model.blend")
    meta.update(over)
    (tmp_path / "asset.json").write_text(json.dumps(meta))
    (tmp_path / "model.blend").write_bytes(b"blend")
    (tmp_path / "gate.json").write_text(json.dumps({"ok": True, "failures": []}))
    return tmp_path


def gate(tmp_path):
    return json.loads((tmp_path / "gate.json").read_text())


def test_crash_writes_failed_gate(monkeypatch, tmp_path):
    a = make_asset(tmp_path)
    (a / "gate_report.json").write_text(json.dumps(report()))  # stale report from an earlier run
    monkeypatch.setattr(CFG, "blender", lambda: "blender")
    monkeypatch.setattr(C.subprocess, "run", lambda cmd, **kw: Run(1))
    assert C.main([str(a)]) == 1
    g = gate(a)
    assert g["ok"] is False and g["failures"] and not (a / "gate_report.json").exists()


def test_no_report_writes_failed_gate(monkeypatch, tmp_path):
    a = make_asset(tmp_path)
    monkeypatch.setattr(CFG, "blender", lambda: "blender")
    monkeypatch.setattr(C.subprocess, "run", lambda cmd, **kw: Run(0))
    assert C.main([str(a)]) == 1
    assert gate(a)["ok"] is False


def test_ok_gate_stores_model_hash(monkeypatch, tmp_path):
    import hashlib
    a = make_asset(tmp_path)
    monkeypatch.setattr(CFG, "blender", lambda: "blender")

    def fake(cmd, **kw):
        Path(cmd[-1]).write_text(json.dumps(report()))
        return Run(0)
    monkeypatch.setattr(C.subprocess, "run", fake)
    assert C.main([str(a)]) == 0
    g = gate(a)
    assert g["ok"] is True and g["modelSha256"] == hashlib.sha256(b"blend").hexdigest()


def test_bad_asset_json_is_one_line(tmp_path, capsys):
    assert C.main([str(tmp_path)]) == 2
    (tmp_path / "asset.json").write_text("{not json")
    assert C.main([str(tmp_path)]) == 2
    (tmp_path / "asset.json").write_text(json.dumps({"name": "OakChest"}))
    assert C.main([str(tmp_path)]) == 2
    out = capsys.readouterr().out
    assert "Traceback" not in out and "missing keys" in out and "asset.json" in out


def test_model_must_stay_inside_asset_folder(tmp_path, capsys):
    a = make_asset(tmp_path, model="../other.blend")
    assert C.main([str(a)]) == 2
    assert "inside the asset folder" in capsys.readouterr().out


# ---- gate.json carries the measured values (blind raters score budgets from them)

def test_measured_values_from_report_and_gate_inputs():
    r = report(classTarget=600, classCeiling=1500, maps=["color"], materials=1)
    m = C.measured(r, dict(ASSET, **{"class": "small"}), BUDGET)
    assert m == {"tris": 1200, "class": "small", "classTarget": 600, "classCeiling": 1500,
                 "styleTrisBudget": [150, 3000], "sizeStuds": 4.0, "dims": [4.0, 2.5, 3.0], "sizeWanted": 4.0,
                 "collision": "Box", "materials": 1, "textures": 1, "textureSizes": [[512, 512]],
                 "styleTextures": 1, "styleTextureSize": 512}


def test_measured_class_defaults_to_small_and_maps_only_for_pbr():
    r = report(dims=[1.234567, 2.0, 0.5], maps=["color", "normal"])
    m = C.measured(r, ASSET, BUDGET)
    assert m["class"] == "small" and m["dims"] == [1.23, 2.0, 0.5] and m["sizeStuds"] == 2.0
    assert "maps" not in m
    assert C.measured(r, dict(ASSET, style="pbr"), BUDGET)["maps"] == ["color", "normal"]


def test_ok_gate_holds_measured(monkeypatch, tmp_path):
    a = make_asset(tmp_path)
    monkeypatch.setattr(CFG, "blender", lambda: "blender")

    def fake(cmd, **kw):
        Path(cmd[-1]).write_text(json.dumps(report(classTarget=600, classCeiling=1500)))
        return Run(0)
    monkeypatch.setattr(C.subprocess, "run", fake)
    assert C.main([str(a)]) == 0
    g = gate(a)
    assert g["measured"]["tris"] == 1200 and g["measured"]["classCeiling"] == 1500
    assert set(g) == {"ok", "failures", "modelSha256", "measured"}


def test_crashed_gate_has_no_measured(monkeypatch, tmp_path):
    a = make_asset(tmp_path)
    monkeypatch.setattr(CFG, "blender", lambda: "blender")
    monkeypatch.setattr(C.subprocess, "run", lambda cmd, **kw: Run(1))
    C.main([str(a)])
    assert "measured" not in gate(a)


def test_sizestuds_rounds_the_unrounded_max():
    m = C.measured(report(dims=[4.004, 4.006, 1.0]), ASSET, BUDGET)
    assert m["sizeStuds"] == 4.01


def test_measured_on_a_minimal_report():
    r = {"tris": 10, "dims": [1.0, 1.0, 1.0], "images": []}
    m = C.measured(r, dict(ASSET, style="pbr"), BUDGET)
    assert m["classTarget"] is None and m["classCeiling"] is None
    assert m["materials"] == 0 and m["maps"] == [] and m["textures"] == 0


def test_stale_renders_are_removed_before_the_run(monkeypatch, tmp_path):
    a = make_asset(tmp_path)
    (a / "renders").mkdir()
    (a / "renders" / "OldName_top.png").write_bytes(b"png")
    (a / "renders" / "notes.txt").write_text("keep")
    monkeypatch.setattr(CFG, "blender", lambda: "blender")
    monkeypatch.setattr(C.subprocess, "run", lambda cmd, **kw: Run(1))
    C.main([str(a)])
    assert not (a / "renders" / "OldName_top.png").exists() and (a / "renders" / "notes.txt").exists()


# ---- voxel props (several objects, glass, neon, light)

VOX_BUDGET = {"tris": [100, 8000], "textures": 6, "textureSize": 1024,
              "classTris": {"tiny": [1000, 2500], "small": [2500, 5000], "medium": [4000, 8000]}}
VOX_ASSET = {"name": "Lantern", "sizeStuds": 2.0, "collision": "Hull", "style": "voxel",
             "glass": {"transparency": 0.4},
             "light": {"type": "PointLight", "color": "#FFB46B", "range": 8, "brightness": 1.5,
                       "at": "Lantern_Neon"}}


def vox_report(**over):
    per = {"Lantern": {"tris": 1800, "materials": 1, "transformsApplied": True},
           "Lantern_Glass": {"tris": 600, "materials": 1, "transformsApplied": True},
           "Lantern_Neon": {"tris": 40, "materials": 1, "transformsApplied": True}}
    r = {"objects": list(per), "per": per, "tris": 2440, "dims": [0.6, 0.6, 2.0], "origin_offset": [0, 0, 0],
         "images": [[512, 512], [256, 256], [64, 64]], "materials": 1, "classTarget": 600, "classCeiling": 1500,
         "glass": {"lightness": 0.8, "saturation": 0.1, "texels": 900}}
    r.update(over)
    return r


def test_voxel_prop_passes_without_lf_gate():
    assert C.evaluate(vox_report(), VOX_ASSET, VOX_BUDGET) == []


def test_voxel_names_materials_tris_and_transforms():
    per = {"Lantern": {"tris": 21000, "materials": 2, "transformsApplied": False},
           "Lantern_Lid": {"tris": 10, "materials": 1, "transformsApplied": True}}
    fails = C.evaluate(vox_report(objects=list(per), per=per, tris=21010, glass=None),
                       dict(VOX_ASSET, glass=None, light=None), VOX_BUDGET)
    assert "object Lantern_Lid: name must be Lantern, Lantern_P<k> (k 2-4), Lantern_Glass or Lantern_Neon" in fails
    assert "object Lantern: 2 material slots, Roblox allows one material per MeshPart" in fails
    assert "object Lantern: tris 21000 over the Roblox per-mesh limit 20000" in fails
    assert "object Lantern: transforms not applied (location 0, rotation 0, scale 1)" in fails
    assert "tris 21010 over the voxel budget 8000" in fails


def test_voxel_glass_light_texture_size_and_origin():
    fails = C.evaluate(vox_report(glass={"lightness": 0.4, "saturation": 0.1, "texels": 9},
                                  images=[[2048, 1024]], origin_offset=[0.0, 0.0, 0.3]),
                       dict(VOX_ASSET, light=dict(VOX_ASSET["light"], at="Lantern_Flame")), VOX_BUDGET)
    assert any(f.startswith("glass cells too dark") for f in fails)
    assert any(f.startswith("light at Lantern_Flame") for f in fails)
    assert "texture 2048 px over 1024" in fails
    assert "origin 0.30 studs from the bottom centre (max 0.04)" in fails


def test_voxel_measured_has_objects_pages_glass_neon():
    m = C.measured(vox_report(objects=["Lantern", "Lantern_P2", "Lantern_Glass", "Lantern_Neon"]), VOX_ASSET,
                   VOX_BUDGET)
    assert m["objects"] == ["Lantern", "Lantern_P2", "Lantern_Glass", "Lantern_Neon"]
    assert m["pages"] == 2 and m["neon"] is True and m["light"] == "PointLight"
    assert m["glass"] == {"transparency": 0.4, "lightness": 0.8, "saturation": 0.1, "texels": 900}
    plain = C.measured(vox_report(objects=["Lantern"], glass=None), dict(VOX_ASSET, glass=None, light=None),
                       VOX_BUDGET)
    assert plain["glass"] is None and plain["neon"] is False and plain["light"] is None and plain["pages"] == 1
    assert "objects" not in C.measured(report(), ASSET, BUDGET)


def test_real_voxel_budget_allows_six_textures():
    import packs as PK
    assert PK.load_styles()["voxel"]["budgets"]["prop"] == {
        "tris": [100, 8000], "textures": 6, "textureSize": 1024,
        "classTris": {"tiny": [1000, 2500], "small": [2500, 5000], "medium": [4000, 8000]}}


def test_voxel_fx_are_checked_and_measured():
    fx = [{"name": "FxGlow", "part": "Lantern_Neon", "kind": "light", "color": "#FFB46B", "range": 8,
           "brightness": 1.5, "pulse": 3},
          {"name": "FxEmbers", "part": "Lantern_Neon", "kind": "glowspores", "color": "#FFB46B", "rate": 6}]
    asset = dict(VOX_ASSET, fx=fx)
    assert C.evaluate(vox_report(), asset, VOX_BUDGET) == []
    assert C.measured(vox_report(), asset, VOX_BUDGET)["fx"] == ["FxGlow", "FxEmbers"]
    assert C.measured(vox_report(), VOX_ASSET, VOX_BUDGET)["fx"] == []
    assert "fx" not in C.measured(report(), ASSET, BUDGET)
    bad = dict(VOX_ASSET, fx=[dict(fx[1], part="Lantern_Flame"), dict(fx[0], name="FxGlow2"),
                              dict(fx[0], name="FxGlow3")])
    fails = C.evaluate(vox_report(), bad, VOX_BUDGET)
    assert any(f.startswith("fx FxEmbers: part Lantern_Flame is not an object") for f in fails)
    assert 'phone budget: 3 lights (2 in fx + asset.json "light"), at most 2' in fails


def test_voxel_class_targets_come_from_the_voxel_style_not_low_poly():
    # the Blender report may still carry low-poly numbers; measured uses the voxel style's classTris
    r = vox_report(classTarget=600, classCeiling=1500)
    m = C.measured(r, dict(VOX_ASSET, **{"class": "medium"}), VOX_BUDGET)
    assert (m["classTarget"], m["classCeiling"]) == (4000, 8000)
    m = C.measured(r, VOX_ASSET, VOX_BUDGET)  # class defaults to small
    assert (m["classTarget"], m["classCeiling"]) == (2500, 5000)
    m = C.measured(r, dict(VOX_ASSET, **{"class": "huge"}), VOX_BUDGET)  # unknown: the style ceiling for both
    assert (m["classTarget"], m["classCeiling"]) == (8000, 8000)
    low = C.measured(report(classTarget=600, classCeiling=1500), dict(ASSET, **{"class": "medium"}), BUDGET)
    assert (low["classTarget"], low["classCeiling"]) == (600, 1500)
