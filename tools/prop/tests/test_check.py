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
