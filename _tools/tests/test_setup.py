import json

import setup as S


def test_report_line_format():
    assert S.line("OK", "Blender", "5.2.3") == "OK   Blender: 5.2.3"


def test_missing_tool_gives_fix_or_you(monkeypatch):
    monkeypatch.setattr(S.shutil, "which", lambda name: None)
    status, _, detail = S.check_ffmpeg()
    assert status in ("FIX", "YOU") and "ffmpeg" in detail


def test_blender_written_to_config(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    (tmp_path / "pipeline.config.example.json").write_text(json.dumps({"blender": ""}), encoding="utf-8")
    monkeypatch.setattr(S.CFG, "blender_candidates", lambda: [((5, 2, 3), "/opt/blender")])
    status, _, detail = S.check_blender()
    assert status == "OK" and "5.2.3" in detail
    assert json.loads((tmp_path / "work" / "pipeline.config.json").read_text(encoding="utf-8"))["blender"] == "/opt/blender"


def test_no_blender_is_a_you_step(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    (tmp_path / "pipeline.config.example.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(S.CFG, "blender_candidates", lambda: [])
    assert S.check_blender()[0] == "YOU"


def test_api_key_is_never_read_or_shown(monkeypatch, tmp_path):
    key = tmp_path / "k"
    key.write_text("TOPSECRET", encoding="utf-8")
    monkeypatch.delenv("ROBLOX_API_KEY", raising=False)
    monkeypatch.setattr(S.CFG, "api_key_file", lambda: key)
    status, _, detail = S.check_api_key()
    assert status == "OK" and "TOPSECRET" not in detail


def test_exit_code_counts_only_fix_and_you():
    assert S.exit_code([("OK", "a", ""), ("OPT", "b", "")]) == 0
    assert S.exit_code([("OK", "a", ""), ("YOU", "b", "")]) == 1


def _no_module(monkeypatch, name):
    monkeypatch.setattr(S, "_has_module", lambda n: n != name)


def test_pillow_without_numpy_is_ok(monkeypatch):
    # numpy is only used inside Blender, which bundles its own
    monkeypatch.setattr(S, "_has_module", lambda n: n == "PIL")
    status, label, detail = S.check_packages()
    assert (status, label) == ("OK", "Python packages") and "pillow" in detail


def test_pillow_missing_on_externally_managed_python(monkeypatch, tmp_path):
    _no_module(monkeypatch, "PIL")
    (tmp_path / "EXTERNALLY-MANAGED").write_text("[externally-managed]\n", encoding="utf-8")
    monkeypatch.setattr(S.sysconfig, "get_paths", lambda: {"stdlib": str(tmp_path)})
    status, _, detail = S.check_packages()
    assert status == "FIX" and "--break-system-packages" in detail and "PEP 668" in detail and "Pillow" in detail


def test_pillow_missing_on_normal_python_uses_user(monkeypatch, tmp_path):
    _no_module(monkeypatch, "PIL")
    monkeypatch.setattr(S.sysconfig, "get_paths", lambda: {"stdlib": str(tmp_path)})
    status, _, detail = S.check_packages()
    assert status == "FIX" and "--user" in detail and "--break-system-packages" not in detail


def test_uv_fix_per_platform(monkeypatch):
    monkeypatch.setattr(S.shutil, "which", lambda name: None)
    monkeypatch.setattr(S, "MAC", True)
    monkeypatch.setattr(S, "WIN", False)
    assert "brew install uv" in S.check_uv()[2]
    monkeypatch.setattr(S, "MAC", False)
    assert "astral.sh/uv/install.sh" in S.check_uv()[2] and "pip" not in S.check_uv()[2]
    monkeypatch.setattr(S, "WIN", True)
    assert "winget install --id=astral-sh.uv -e" in S.check_uv()[2]


# ---- review fixes ----
import subprocess
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv("BLENDER", raising=False)


def _cfg_root(tmp_path, monkeypatch, content="{}"):
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    (tmp_path / "pipeline.config.example.json").write_text(content, encoding="utf-8")


def test_generated_images_present_and_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(S.CFG, "codex_images", lambda: tmp_path)
    status, _, detail = S.check_generated_images()
    assert status == "OK" and str(tmp_path) in detail
    missing = tmp_path / "nope"
    monkeypatch.setattr(S.CFG, "codex_images", lambda: missing)
    monkeypatch.setattr(S.shutil, "which", lambda n: "/bin/codex")
    status, _, detail = S.check_generated_images()
    assert status == "OPT" and "first image run" in detail and str(missing) in detail


def test_blender_mcp_is_optional():
    status, _, detail = S.check_blender_mcp()
    assert status == "OPT" and "add-on" in detail


def _installed(monkeypatch, tmp_path, data):
    monkeypatch.setattr(S.Path, "home", classmethod(lambda cls: tmp_path))
    if data is not None:
        d = tmp_path / ".claude" / "plugins"
        d.mkdir(parents=True)
        (d / "installed_plugins.json").write_text(data, encoding="utf-8")


def test_superpowers_found_by_key(monkeypatch, tmp_path):
    _installed(monkeypatch, tmp_path, json.dumps({"version": 2, "plugins": {"superpowers@superpowers-marketplace": []}}))
    assert S.check_superpowers()[0] == "OK"


@pytest.mark.parametrize("data", [None, "not json", json.dumps({"plugins": {"other@x": []}}),
                                  json.dumps({"superpowers@superpowers-marketplace": 1})])
def test_superpowers_missing_gives_both_plugin_commands(monkeypatch, tmp_path, data):
    _installed(monkeypatch, tmp_path, data)
    status, _, detail = S.check_superpowers()
    assert status == "YOU" and "/plugin marketplace add obra/superpowers-marketplace" in detail
    assert "/plugin install superpowers@superpowers-marketplace" in detail


def test_run_uses_devnull_and_reports_timeout(monkeypatch):
    seen = {}

    def fake(cmd, **kw):
        seen.update(kw)
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])

    monkeypatch.setattr(S.subprocess, "run", fake)
    code, out = S._run(["x"])
    assert seen["stdin"] == subprocess.DEVNULL and seen["timeout"] <= 15
    assert code == 124 and "timed out" in out


def test_codex_timeout_is_not_reported_as_not_logged_in(monkeypatch):
    monkeypatch.setattr(S.shutil, "which", lambda n: "/x/" + n)
    monkeypatch.setattr(S, "_run", lambda cmd, *a, **k: (124, "timed out after 15 s"))
    status, _, detail = S.check_codex()
    assert status == "OPT" and "timed out" in detail and "not logged in" not in detail
    monkeypatch.setattr(S, "_run", lambda cmd, *a, **k: (1, "Not logged in"))
    status, _, detail = S.check_codex()
    assert status == "OPT" and "not logged in" in detail and "ChatGPT by hand" in detail
    monkeypatch.setattr(S, "_run", lambda cmd, *a, **k: (0, "Logged in"))
    assert S.check_codex()[0] == "OK"
    monkeypatch.setattr(S.shutil, "which", lambda n: None)
    assert S.check_codex()[0] == "OPT"


def test_tools_run_by_which_path(monkeypatch):
    calls = []
    monkeypatch.setattr(S.shutil, "which", lambda n: r"C:\tools\%s.cmd" % n)
    monkeypatch.setattr(S, "_run", lambda cmd, *a, **k: calls.append(cmd) or (0, "rojo 7.7.1"))
    S.check_codex()
    S.check_rojo()
    assert calls[0][0] == r"C:\tools\codex.cmd" and calls[1][0] == r"C:\tools\rojo.cmd"


def test_blender_valid_config_is_kept(tmp_path, monkeypatch):
    mine = tmp_path / "myblender"
    mine.write_text("", encoding="utf-8")
    _cfg_root(tmp_path, monkeypatch)
    (tmp_path / "work").mkdir(exist_ok=True)
    (tmp_path / "work" / "pipeline.config.json").write_text(json.dumps({"blender": str(mine)}), encoding="utf-8")
    monkeypatch.setattr(S.CFG, "blender_candidates", lambda: [((5, 2, 3), "/opt/other")])
    status, _, detail = S.check_blender()
    assert status == "OK" and str(mine) in detail
    assert json.loads((tmp_path / "work" / "pipeline.config.json").read_text(encoding="utf-8"))["blender"] == str(mine)


def test_blender_bare_name_resolved_via_path(tmp_path, monkeypatch):
    exe = tmp_path / "blender"
    exe.write_text("", encoding="utf-8")
    _cfg_root(tmp_path, monkeypatch)
    (tmp_path / "work").mkdir(exist_ok=True)
    (tmp_path / "work" / "pipeline.config.json").write_text(json.dumps({"blender": "blender"}), encoding="utf-8")
    monkeypatch.setattr(S.CFG.shutil, "which", lambda n: str(exe))
    monkeypatch.setattr(S.CFG, "blender_candidates", lambda: [])
    assert S.check_blender()[:3:2] == ("OK", str(exe))


def test_blender_env_wins_and_invalid_env_is_you(tmp_path, monkeypatch):
    exe = tmp_path / "envblender"
    exe.write_text("", encoding="utf-8")
    _cfg_root(tmp_path, monkeypatch)
    monkeypatch.setattr(S.CFG, "blender_candidates", lambda: [((5, 2, 3), "/opt/b")])
    monkeypatch.setenv("BLENDER", str(exe))
    assert S.check_blender()[0] == "OK" and not (tmp_path / "work" / "pipeline.config.json").read_text(encoding="utf-8").count("opt/b")
    monkeypatch.setenv("BLENDER", str(tmp_path / "missing"))
    assert S.check_blender()[0] == "YOU"


def test_blender_invalid_config_is_replaced_by_detected(tmp_path, monkeypatch):
    _cfg_root(tmp_path, monkeypatch)
    (tmp_path / "work").mkdir(exist_ok=True)
    (tmp_path / "work" / "pipeline.config.json").write_text(json.dumps({"blender": str(tmp_path / "gone")}), encoding="utf-8")
    monkeypatch.setattr(S.CFG, "blender_candidates", lambda: [((5, 2, 3), "/opt/b")])
    assert S.check_blender()[0] == "OK"
    assert json.loads((tmp_path / "work" / "pipeline.config.json").read_text(encoding="utf-8"))["blender"] == "/opt/b"


@pytest.mark.parametrize("out,status", [("rojo 7.7.1", "OK"), ("rojo 7.4.0", "OPT"), ("rojo 7.70.2", "OPT")])
def test_rojo_only_7_7_is_ok(monkeypatch, out, status):
    monkeypatch.setattr(S.shutil, "which", lambda n: "/bin/rojo")
    monkeypatch.setattr(S, "_run", lambda cmd, *a, **k: (0, out))
    got, _, detail = S.check_rojo()
    assert got == status and (status == "OK" or (out.split()[1] in detail and "7.7" in detail))


def test_smoke_failure_is_fail_with_last_five_lines(tmp_path, monkeypatch):
    (tmp_path / "examples" / "archetypes" / "Meganeura").mkdir(parents=True)
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    monkeypatch.setattr(S, "_run_long", lambda cmd: (1, "\n".join(f"l{i}" for i in range(10))))
    status, label, detail = S.smoke()
    assert (status, label) == ("FAIL", "Smoke test") and "l9" in detail and "l5" in detail and "l4" not in detail


def test_exit_code_counts_fail():
    assert S.exit_code([("FAIL", "a", "")]) == 1


def test_bad_config_json_is_a_friendly_exit(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    (tmp_path / "work").mkdir(exist_ok=True)
    (tmp_path / "work" / "pipeline.config.json").write_text("{oops", encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        S._config()
    assert "pipeline.config.json" in str(e.value)


def test_unexpected_exception_becomes_fail_line_and_report_continues(monkeypatch, capsys):
    def boom():
        raise ValueError("kaput")

    ok = lambda: ("OK", "fine", "yes")
    boom.__name__ = "check_boom"
    monkeypatch.setattr(S, "CHECKS", (boom, ok))
    assert S.main([]) == 1
    out = capsys.readouterr().out
    assert "FAIL boom: ValueError: kaput" in out and "OK   fine: yes" in out


def test_ffmpeg_missing_per_platform_pinned(monkeypatch):
    monkeypatch.setattr(S.shutil, "which", lambda name: None)
    for mac, win, status, text in ((True, False, "FIX", "brew install ffmpeg"), (False, True, "FIX", "winget install Gyan.FFmpeg"),
                                   (False, False, "YOU", "apt install ffmpeg")):
        monkeypatch.setattr(S, "MAC", mac)
        monkeypatch.setattr(S, "WIN", win)
        got = S.check_ffmpeg()
        assert got[0] == status and text in got[2]


def test_zstd_ok_when_found(monkeypatch):
    monkeypatch.setattr(S.shutil, "which", lambda name: "/usr/bin/zstd")
    assert S.check_zstd()[0] == "OK"
    assert S.check_zstd in S.CHECKS


def test_zstd_missing_per_platform(monkeypatch):
    monkeypatch.setattr(S.shutil, "which", lambda name: None)
    for mac, win, text in ((True, False, "brew install zstd"), (False, True, "winget install Meta.Zstandard -e"),
                           (False, False, "sudo apt install zstd")):
        monkeypatch.setattr(S, "MAC", mac)
        monkeypatch.setattr(S, "WIN", win)
        status, _, detail = S.check_zstd()
        assert status == "FIX" and text in detail and "step 08" in detail


def test_smoke_pytest_has_no_cacheprovider(tmp_path, monkeypatch):
    (tmp_path / "examples" / "archetypes" / "Meganeura").mkdir(parents=True)
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    cmds = []
    monkeypatch.setattr(S, "_run_long", lambda cmd: (cmds.append(cmd), (0, ""))[1])
    S.smoke()
    assert "no:cacheprovider" in cmds[-1]


def test_rubrics_need_model_animation_and_vfx(tmp_path, monkeypatch):
    monkeypatch.setattr(S.CFG, "rubrics", lambda: tmp_path)
    (tmp_path / "model.md").write_text("x", encoding="utf-8")
    status, _, detail = S.check_rubrics()
    assert status != "OK" and "animation.md" in detail and "vfx.md" in detail and "model.md" not in detail
    (tmp_path / "animation.md").write_text("x", encoding="utf-8")
    (tmp_path / "vfx.md").write_text("x", encoding="utf-8")
    assert S.check_rubrics()[0] == "OK"


def test_ledger_in_work(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    assert S.check_ledger()[0] == "OK"
    assert (tmp_path / "work" / "assets" / "ledger.json").read_text(encoding="utf-8") == "{}\n"


def _old_vault(tmp_path, monkeypatch, config=None, ledger=False):
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    (tmp_path / "pipeline.config.example.json").write_text("{}", encoding="utf-8")
    if config is not None:
        (tmp_path / "pipeline.config.json").write_text(json.dumps(config), encoding="utf-8")
    if ledger:
        (tmp_path / "assets").mkdir()
        (tmp_path / "assets" / "ledger.json").write_text('{"k": {"assetId": 1}}', encoding="utf-8")


def test_old_root_config_is_read_and_work_copy_never_created(tmp_path, monkeypatch):
    _old_vault(tmp_path, monkeypatch, {"robloxCreator": {"userId": "42"}})
    assert S._config()["robloxCreator"] == {"userId": "42"}
    assert S.check_creator()[0] == "OK"
    assert not (tmp_path / "work").exists()


def test_old_root_config_is_not_saved_over(tmp_path, monkeypatch):
    _old_vault(tmp_path, monkeypatch, {"blender": str(tmp_path / "gone")})
    monkeypatch.setattr(S.CFG, "blender_candidates", lambda: [((5, 2, 3), "/opt/b")])
    status, _, detail = S.check_blender()
    assert status == "FIX" and "migrate.py" in detail and "/opt/b" in detail
    assert not (tmp_path / "work").exists()
    assert json.loads((tmp_path / "pipeline.config.json").read_text(encoding="utf-8")) == {"blender": str(tmp_path / "gone")}
    assert S._save({"blender": "/x"}) is False and not (tmp_path / "work").exists()


def test_work_config_wins_over_old_root_config(tmp_path, monkeypatch):
    _old_vault(tmp_path, monkeypatch, {"blender": "/old"})
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "pipeline.config.json").write_text('{"blender": "/new"}', encoding="utf-8")
    assert S._config()["blender"] == "/new"
    assert S._save({"blender": "/newer"}) is True
    assert json.loads((tmp_path / "pipeline.config.json").read_text(encoding="utf-8")) == {"blender": "/old"}


def test_old_root_ledger_is_a_fix_not_a_new_ledger(tmp_path, monkeypatch):
    _old_vault(tmp_path, monkeypatch, ledger=True)
    status, label, detail = S.check_ledger()
    assert (status, label) == ("FIX", "Asset ledger") and "migrate.py" in detail
    assert not (tmp_path / "work").exists()


def test_old_root_config_alone_blocks_a_new_ledger(tmp_path, monkeypatch):
    _old_vault(tmp_path, monkeypatch, {})
    assert S.check_ledger()[0] == "FIX"
    assert not (tmp_path / "work").exists()


def test_setup_uses_cfg_work():
    assert S.WORK == S.CFG.WORK


def test_publish_report(tmp_path, monkeypatch):
    import shutil
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    (tmp_path / "_tools").mkdir()
    shutil.copy(Path(S.__file__).parent / "platforms.json", tmp_path / "_tools" / "platforms.json")
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "profile.json").write_text(json.dumps(
        {"publish": {"platforms": ["itch"], "accounts": {"itch": {"email": "done"}}}}), encoding="utf-8")
    rows = S.publish_report()
    assert ("OK", "itch.io: email", "Verify your e-mail (itch.io blocks uploads until you do).") in rows
    assert any(r[0] == "YOU" and r[1] == "itch.io: tax" for r in rows)


def test_publish_report_unknown_platform(tmp_path, monkeypatch):
    import shutil
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    (tmp_path / "_tools").mkdir()
    shutil.copy(Path(S.__file__).parent / "platforms.json", tmp_path / "_tools" / "platforms.json")
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "profile.json").write_text(json.dumps({"publish": {"platforms": ["nope"]}}), encoding="utf-8")
    assert S.publish_report()[0][0] == "FAIL"


def test_publish_report_without_profile(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    assert S.publish_report()[0][0] == "YOU"


def test_platforms_json_matches_profile_ids():
    import vault_profile as P
    table = json.loads((Path(S.__file__).parent / "platforms.json").read_text(encoding="utf-8"))
    assert set(table) - {"checked"} == set(P.PLATFORMS)


def test_publish_flag_exit_code(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    assert S.main(["--publish"]) == 1  # no profile: a YOU line
    assert "YOU" in capsys.readouterr().out


def _fresh_config(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "ROOT", tmp_path)
    monkeypatch.setattr(S, "WORK", tmp_path / "work")
    (tmp_path / "pipeline.config.example.json").write_text(
        json.dumps({"robloxCreator": {"userId": ""}, "blender": ""}), encoding="utf-8")
    return tmp_path / "work" / "pipeline.config.json"


def test_creator_user_written_to_config(tmp_path, monkeypatch):
    cfg = _fresh_config(tmp_path, monkeypatch)
    assert S.main(["--creator", "userId=12345"]) == 0
    data = json.loads(cfg.read_text(encoding="utf-8"))
    assert data["robloxCreator"] == {"userId": "12345"} and data["blender"] == ""


def test_creator_group_replaces_user(tmp_path, monkeypatch):
    cfg = _fresh_config(tmp_path, monkeypatch)
    S.main(["--creator", "userId=12345"])
    assert S.main(["--creator", "groupId=678"]) == 0
    assert json.loads(cfg.read_text(encoding="utf-8"))["robloxCreator"] == {"groupId": "678"}


def test_creator_refuses_bad_values(tmp_path, monkeypatch):
    cfg = _fresh_config(tmp_path, monkeypatch)
    assert S.main(["--creator", "userId=abc"]) == 1
    assert S.main(["--creator", "owner=12"]) == 1
    assert not cfg.exists() or json.loads(cfg.read_text(encoding="utf-8"))["robloxCreator"] == {"userId": ""}


def test_node_needed_only_for_packs_that_require_it(monkeypatch):
    monkeypatch.setattr(S.shutil, "which", lambda name: None)
    monkeypatch.setattr(S, "_pack_requires", lambda: {"blender"})
    assert S.check_node()[0] == "OPT"
    monkeypatch.setattr(S, "_pack_requires", lambda: {"blender", "node"})
    status, _, text = S.check_node()
    assert status == "YOU" and "nodejs.org" in text


def test_node_found(monkeypatch):
    monkeypatch.setattr(S.shutil, "which", lambda name: "/usr/local/bin/npx")
    assert S.check_node()[0] == "OK"
