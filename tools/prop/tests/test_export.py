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
