import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import export as E  # noqa: E402


def asset(tmp_path, ok=True, sha=None):
    a = tmp_path / "oak-chest"
    a.mkdir()
    (a / "model.blend").write_bytes(b"blend")
    (a / "asset.json").write_text(json.dumps({"name": "OakChest", "model": "model.blend"}))
    real = hashlib.sha256(b"blend").hexdigest()
    (a / "gate.json").write_text(json.dumps({"ok": ok, "failures": [], "modelSha256": sha or real}))
    return a


def test_gated_model_passes(tmp_path):
    meta, model = E.gated_model(asset(tmp_path))
    assert meta["name"] == "OakChest" and model.name == "model.blend"


def test_refuses_failed_gate(tmp_path):
    with pytest.raises(SystemExit, match="not ok"):
        E.gated_model(asset(tmp_path, ok=False))


def test_refuses_model_changed_after_gate(tmp_path):
    with pytest.raises(SystemExit, match="changed after the gate"):
        E.gated_model(asset(tmp_path, sha="0" * 64))


def test_refuses_without_gate(tmp_path):
    a = asset(tmp_path)
    (a / "gate.json").unlink()
    with pytest.raises(SystemExit, match="check.py"):
        E.gated_model(a)


def out_dir(tmp_path, body=b"data"):
    o = tmp_path / "out"
    o.mkdir()
    for ext in E.FORMATS:
        (o / f"OakChest.{ext}").write_bytes(body)
    return o


def test_problems_clean_export(tmp_path):
    assert E.problems(out_dir(tmp_path), "OakChest", {"tris": 600, "glbTris": 600}, ["/Users/me"]) == []


def test_problems_missing_file_tris_and_private_path(tmp_path):
    o = out_dir(tmp_path, body=b"texture /Users/me/vault/x.png")
    (o / "OakChest.obj").unlink()
    fails = E.problems(o, "OakChest", {"tris": 600, "glbTris": 598}, ["/Users/me"])
    assert any("OakChest.obj missing" in f for f in fails)
    assert any("598 tris" in f for f in fails)
    assert any("local path" in f for f in fails)


def test_problems_scans_every_file_and_name(tmp_path):
    o = out_dir(tmp_path)
    (o / "a.png").write_bytes(b"tEXt /Users/me/x")
    (o / "me_secret.png").write_bytes(b"png")
    fails = E.problems(o, "OakChest", {"tris": 6, "glbTris": 6}, ["/Users/me", "me_secret"])
    assert any("a.png contains" in f for f in fails) and any("file name me_secret.png" in f for f in fails)


def test_problems_mtl_map_and_texture_count(tmp_path):
    o = out_dir(tmp_path)
    (o / "OakChest.mtl").write_text("newmtl M\nmap_Kd oak_color.png\n")
    fails = E.problems(o, "OakChest", {"tris": 6, "glbTris": 6, "textures": ["oak_color.png"]}, [], want_textures=4)
    assert any("points to oak_color.png" in f for f in fails)
    assert any("1 texture(s) exported, the gate counted 4" in f for f in fails)
    assert any("texture oak_color.png missing" in f for f in fails)


def test_problems_missing_tris_fails(tmp_path):
    assert E.problems(out_dir(tmp_path), "OakChest", {}, [])


class Run:
    def __init__(self, code=0):
        self.returncode, self.stdout, self.stderr = code, "", ""


def test_main_empties_old_export_and_passes(tmp_path, monkeypatch):
    a = asset(tmp_path)
    monkeypatch.setattr(E, "ROOT", tmp_path)
    old = tmp_path / "work" / "exports" / "prop" / "oak-chest"
    old.mkdir(parents=True)
    (old / "Stale.obj").write_bytes(b"old")
    import config as CFG
    monkeypatch.setattr(CFG, "WORK", tmp_path / "work")
    monkeypatch.setattr(CFG, "blender", lambda: "blender")

    def fake(cmd, **kw):
        assert not (old / "Stale.obj").exists()
        out = Path(cmd[-2])
        for ext in E.FORMATS:
            (out / f"OakChest.{ext}").write_bytes(b"data")
        Path(cmd[-1]).write_text(json.dumps({"tris": 6, "glbTris": 6, "textures": []}))
        return Run()
    monkeypatch.setattr(E.subprocess, "run", fake)
    assert E.main([str(a)]) == 0


def test_main_rejects_path_like_name(tmp_path, capsys):
    a = asset(tmp_path)
    (a / "asset.json").write_text(json.dumps({"name": "../evil", "model": "model.blend"}))
    assert E.main([str(a)]) == 2
    assert "plain object name" in capsys.readouterr().out


def test_file_name_with_username_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "USER", "zorro")
    o = out_dir(tmp_path)
    (o / "zorro_tex.png").write_bytes(b"png")
    assert any("zorro_tex.png" in f for f in E.problems(o, "OakChest", {"tris": 6, "glbTris": 6}, []))


def test_short_username_inside_a_word_passes(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "USER", "las")
    o = out_dir(tmp_path)
    (o / "atlas_p2.png").write_bytes(b"png")
    assert not any("atlas_p2.png" in f and "'las'" in f for f in E.problems(o, "OakChest", {"tris": 6, "glbTris": 6}, []))


def test_mtl_map_with_spaces(tmp_path):
    o = out_dir(tmp_path)
    (o / "oak color.png").write_bytes(b"png")
    (o / "OakChest.mtl").write_text("map_Kd oak color.png\n")
    assert E.problems(o, "OakChest", {"tris": 6, "glbTris": 6, "textures": ["oak color.png"]}, []) == []


def test_mtl_map_with_options(tmp_path):
    o = out_dir(tmp_path)
    (o / "oak_normal.png").write_bytes(b"png")
    (o / "OakChest.mtl").write_text("map_Bump -bm 1.000000 oak_normal.png\nmap_Kd -o 0 0 0 gone.png\n")
    fails = E.problems(o, "OakChest", {"tris": 6, "glbTris": 6}, [])
    assert fails == ["OakChest.mtl points to -o 0 0 0 gone.png, not in the export"]


def test_problems_checks_object_names_in_glb_and_obj(tmp_path):
    o = out_dir(tmp_path)
    (o / "OakChest.obj").write_text("o OakChest\nv 0 0 0\no OakChest_Glass\nv 1 1 1\n")
    rep = {"tris": 6, "glbTris": 6, "objects": ["OakChest", "OakChest_Glass"], "glbObjects": ["OakChest"]}
    assert E.problems(o, "OakChest", rep, []) == [
        "GLB re-import has objects OakChest, the model OakChest, OakChest_Glass"]
    (o / "OakChest.obj").write_text("o OakChest\n")
    rep["glbObjects"] = ["OakChest_Glass", "OakChest"]
    assert E.problems(o, "OakChest", rep, []) == [
        "OakChest.obj has objects OakChest, the model OakChest, OakChest_Glass"]


def test_problems_skips_object_names_for_old_reports(tmp_path):
    assert E.problems(out_dir(tmp_path), "OakChest", {"tris": 6, "glbTris": 6}, []) == []
