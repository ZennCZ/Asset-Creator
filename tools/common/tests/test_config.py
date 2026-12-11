import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config as C  # noqa: E402


@pytest.fixture(autouse=True)
def fresh(monkeypatch, tmp_path):
    monkeypatch.setattr(C, "CONFIG", tmp_path / "pipeline.config.json")
    monkeypatch.delenv("BLENDER", raising=False)
    monkeypatch.delenv("ROBLOX_API_KEY", raising=False)
    monkeypatch.setattr(C, "LEGACY_CONFIG", tmp_path / "legacy.config.json")
    C.load.cache_clear()
    yield tmp_path
    C.load.cache_clear()


def write(tmp, data):
    (tmp / "pipeline.config.json").write_text(json.dumps(data), encoding="utf-8")
    C.load.cache_clear()


def test_env_blender_wins(fresh, monkeypatch):
    write(fresh, {"blender": "/opt/b1"})
    monkeypatch.setenv("BLENDER", "/opt/b2")
    assert C.blender() == "/opt/b2"


def test_config_blender(fresh):
    write(fresh, {"blender": "/opt/b1"})
    assert C.blender() == "/opt/b1"


def test_autodetect_takes_newest(fresh, monkeypatch):
    monkeypatch.setattr(C, "blender_candidates", lambda: [((4, 2, 0), "/a"), ((5, 2, 3), "/b")])
    assert C.blender() == "/b"


def test_autodetect_none_falls_back_to_path_name(fresh, monkeypatch):
    monkeypatch.setattr(C, "blender_candidates", lambda: [])
    assert C.blender() == "blender"


def test_relative_paths_start_at_vault_root(fresh):
    write(fresh, {"rubrics": "third_party/r"})
    assert C.rubrics() == C.ROOT / "third_party" / "r"


def test_creator_required(fresh):
    write(fresh, {"robloxCreator": {"userId": ""}})
    with pytest.raises(SystemExit):
        C.creator()
    write(fresh, {"robloxCreator": {"userId": 42}})
    assert C.creator() == {"userId": "42"}


def test_creator_null_and_empty_ignored(fresh):
    write(fresh, {"robloxCreator": {"userId": None, "groupId": 7}})
    assert C.creator() == {"groupId": "7"}
    write(fresh, {"robloxCreator": {"userId": None, "groupId": ""}})
    with pytest.raises(SystemExit, match="not configured|Set"):
        C.creator()


def test_creator_both_rejected(fresh):
    write(fresh, {"robloxCreator": {"userId": 1, "groupId": 2}})
    with pytest.raises(SystemExit, match="either userId or groupId"):
        C.creator()


def test_api_key_from_env(fresh, monkeypatch):
    monkeypatch.setenv("ROBLOX_API_KEY", " k ")
    assert C.load_api_key() == "k"


def test_api_key_missing(fresh, tmp_path):
    write(fresh, {"robloxApiKeyFile": str(tmp_path / "none")})
    with pytest.raises(SystemExit):
        C.load_api_key()


def test_font_falls_back_to_pillow_default(fresh, monkeypatch):
    monkeypatch.setattr(C, "FONTS", ())
    assert C.font(12) is not None


def test_scratch_is_created(fresh, tmp_path):
    write(fresh, {"scratch": str(tmp_path / "s")})
    assert C.scratch("x").is_dir()


def test_bare_blender_name_is_not_joined_to_vault_root(fresh, monkeypatch):
    monkeypatch.setattr(C.shutil, "which", lambda n: "/usr/bin/" + n)
    write(fresh, {"blender": "blender"})
    assert C.blender() == "/usr/bin/blender"
    monkeypatch.setattr(C.shutil, "which", lambda n: None)
    assert C.blender() == "blender"


def test_blender_with_separator_is_a_path(fresh):
    write(fresh, {"blender": "bin/blender"})
    assert C.blender() == str(C.ROOT / "bin" / "blender")


def test_malformed_json_exits_with_message(fresh):
    (fresh / "pipeline.config.json").write_text("{oops", encoding="utf-8")
    C.load.cache_clear()
    with pytest.raises(SystemExit, match="is not valid JSON"):
        C.load()


def test_null_values_fall_back_to_defaults(fresh):
    write(fresh, {"codexImages": None, "robloxApiKeyFile": None, "rubrics": None, "scoreLog": None,
                  "scratch": None, "blender": None, "font": None})
    assert C.codex_images() == Path.home() / ".codex" / "generated_images"
    assert C.api_key_file() == Path.home() / ".config" / "roblox" / "api_key"
    assert C.rubrics() == C.ROOT / "third_party" / "quality-score" / "rubrics"
    assert C.score_log() == C.WORK / "assets" / "scores.jsonl"
    assert C.scratch("x").is_dir()


def test_api_key_directory_is_not_a_key_file(fresh, tmp_path):
    d = tmp_path / "keydir"
    d.mkdir()
    write(fresh, {"robloxApiKeyFile": str(d)})
    with pytest.raises(SystemExit):
        C.load_api_key()


def test_api_key_read_from_fake_file(fresh, tmp_path):
    f = tmp_path / "key"
    f.write_text("fake-test-key\n", encoding="utf-8")
    write(fresh, {"robloxApiKeyFile": str(f)})
    assert C.load_api_key() == "fake-test-key"


def test_font_default_without_size_support(fresh, monkeypatch):
    from PIL import ImageFont
    monkeypatch.setattr(C, "FONTS", ())
    calls = []

    def fake(size=None):
        calls.append(size)
        if size is not None:
            raise TypeError("no size")
        return "default"

    monkeypatch.setattr(ImageFont, "load_default", fake)
    assert C.font(12) == "default" and calls == [12, None]


def test_work_helper():
    assert C.work("assets", "animals", "X") == C.WORK / "assets" / "animals" / "X"


def test_work_env(monkeypatch):
    import importlib
    monkeypatch.setenv("VAP_WORK", "/tmp/elsewhere")
    fresh_c = importlib.reload(C)
    try:
        assert fresh_c.WORK == Path("/tmp/elsewhere")
    finally:
        monkeypatch.undo()
        importlib.reload(C)


def test_legacy_config_is_read_with_warning(fresh, capsys):
    (fresh / "legacy.config.json").write_text(json.dumps({"blender": "/opt/old"}), encoding="utf-8")
    C.load.cache_clear()
    assert C.load()["blender"] == "/opt/old"
    assert "migrate.py" in capsys.readouterr().err


def test_work_config_wins_over_legacy(fresh):
    (fresh / "legacy.config.json").write_text(json.dumps({"blender": "/opt/old"}), encoding="utf-8")
    write(fresh, {"blender": "/opt/new"})
    assert C.load()["blender"] == "/opt/new"


def test_example_config_leaves_score_log_to_the_default():
    example = json.loads((C.ROOT / "pipeline.config.example.json").read_text(encoding="utf-8"))
    assert "scoreLog" not in example
