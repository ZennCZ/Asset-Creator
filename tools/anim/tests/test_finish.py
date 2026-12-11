"""finish.py: step order, commands and how each step's output is judged (no Blender needed).

    uv run --no-project --with pytest --with pillow python -m pytest "tools/anim/tests/test_finish.py" -q
"""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import finish  # noqa: E402

A = Path("/x/assets/animals/Fox")
CLIPS = ("Idle", "Walk", "Run", "Eat", "Celebrate", "Spawn")


def kfs_out(aid="Fox", clips=CLIPS):
    return "\n".join(json.dumps({"clip": f"{aid}_{c}", "length": 1.0, "keys": 9, "file": "f", "issues": []})
                     for c in clips)


def test_order_and_fast_mode():
    assert finish.STEPS == ("build", "kfs", "clipcheck", "motioncheck", "mutations", "icons", "preview", "bigsheet")
    assert finish.plan(None, fast=True) == ["build", "kfs", "clipcheck", "motioncheck", "mutations"]
    assert finish.plan("motioncheck", fast=False) == ["motioncheck", "mutations", "icons", "preview", "bigsheet"]


def test_plan_with_nothing_to_run_is_an_error():
    with pytest.raises(ValueError, match="nothing to run"):
        finish.plan("icons", fast=True)
    with pytest.raises(ValueError, match="nothing to run"):
        finish.plan("bigsheet", fast=True)


def test_clips_only_never_touches_the_model():
    assert finish.plan(None, fast=False, clips_only=True) == ["kfs", "clipcheck", "motioncheck", "preview", "bigsheet"]
    assert finish.plan(None, fast=True, clips_only=True) == ["kfs", "clipcheck", "motioncheck"]
    assert finish.plan("motioncheck", fast=False, clips_only=True) == ["motioncheck", "preview", "bigsheet"]
    assert finish.plan("kfs", fast=True, clips_only=True) == ["kfs", "clipcheck", "motioncheck"]
    for start in ("build", "mutations", "icons"):  # build is before kfs; mutations / icons are model steps
        with pytest.raises(ValueError, match="clips-only"):
            finish.plan(start, fast=False, clips_only=True)
    with pytest.raises(ValueError, match="nothing to run"):
        finish.plan("preview", fast=True, clips_only=True)


def test_cli_rejects_bad_plans(tmp_path, capsys):
    for argv in (["--from", "icons", "--fast"], ["--clips-only", "--from", "build"]):
        with pytest.raises(SystemExit) as e:
            finish.main([str(tmp_path)] + argv)
        assert e.value.code == 2
    assert not (tmp_path / "finish.json").exists()
    err = capsys.readouterr().err
    assert "nothing to run" in err and "clips-only" in err


def test_commands():
    assert finish.command("build", A)[-1] == str(A / "spec.json")
    assert finish.command("mutations", A)[-2:] == ["--world", "Spectral"]
    icons = finish.command("icons", A)
    assert icons[0] == finish.BLENDER and str(A / "Fox.blend") in icons and icons[-3:] == ["atlas_Golden.png", "atlas_Crystal.png", "atlas_Spectral.png"]


def test_icons_command_fails_on_a_python_exception():
    icons = finish.command("icons", A)
    assert "--factory-startup" in icons
    i = icons.index("--python-exit-code")
    assert icons[i + 1] == "1" and i < icons.index("-P")  # the flag only counts for scripts after it


def test_judge_build():
    ok = json.dumps({"id": "Fox", "tris": 4000, "parts": 9, "atlas": [1024, 512], "pages": 2, "issues": []})
    assert finish.judge("build", 0, "log line\n" + ok, "Fox") is None
    four = json.dumps({"id": "Fox", "tris": 4000, "parts": 9, "atlas": [1024, 512], "pages": 4, "issues": []})
    assert finish.judge("build", 0, four, "Fox") == "4 atlas pages > 3"
    bad = json.dumps({"id": "Fox", "pages": 1, "issues": ["tris 7000 > 6500"]})
    assert finish.judge("build", 0, bad, "Fox") == "tris 7000 > 6500"
    assert finish.judge("build", 0, "{'issues': []}\n{\"issues\": [broken\n", "Fox") == "no build summary line"


def test_judge_kfs_and_checks():
    lines = kfs_out()
    assert finish.judge("kfs", 0, lines, "Fox") is None
    assert finish.judge("kfs", 0, lines.split("\n", 1)[1], "Fox") == "5 clips, want 6"
    assert finish.judge("clipcheck", 0, "Walk: ...\nCLEAN", "Fox") is None
    assert finish.judge("motioncheck", 1, "x\nISSUES", "Fox") == "exit code 1"
    assert finish.judge("motioncheck", 0, "x\nISSUES", "Fox") == "ISSUES"


def test_judge_kfs_ignores_non_json_dict_lines():
    """print(NOMINAL) in anims.py prints a dict repr; it must neither crash finish nor count as a clip"""
    noisy = "{'Walk': 1.4, 'Run': 0.9}\n{not json at all\n" + json.dumps({"nominal": 1}) + "\n" + kfs_out()
    assert finish.judge("kfs", 0, noisy, "Fox") is None


def test_judge_kfs_wants_folder_named_clips():
    reason = finish.judge("kfs", 0, kfs_out(aid="Template"), "Fox")
    assert reason is not None and "Template_Idle" in reason and "Fox_<Clip>" in reason
    dup = kfs_out(clips=("Idle", "Idle", "Run", "Eat", "Celebrate", "Spawn"))
    reason = finish.judge("kfs", 0, dup, "Fox")
    assert reason is not None and "Fox_Walk" in reason


def test_judge_icons_needs_the_success_marker():
    assert finish.judge("icons", 0, "Blender 5.2\nSaved: icon.png\nICON_OK\nBlender quit", "Fox") is None
    crashed = "Blender 5.2\nTraceback (most recent call last):\nKeyError: 'Principled BSDF'\nBlender quit"
    assert finish.judge("icons", 0, crashed, "Fox") == "no ICON_OK (icon script did not finish)"


def test_judge_bigsheet():
    made = ", ".join(f"Fox_{c}_big.png" for c in CLIPS)
    assert finish.judge("bigsheet", 0, f"bigsheets: {made}", "Fox") is None
    none = "bigsheets: none (run tools/anim/preview.py first)"
    assert finish.judge("bigsheet", 0, none, "Fox") == none
    five = ", ".join(f"Fox_{c}_big.png" for c in CLIPS[:5])
    assert finish.judge("bigsheet", 0, f"bigsheets: {five}", "Fox") == "missing Fox_Spawn_big.png"
    assert finish.judge("bigsheet", 0, "", "Fox") == "no bigsheets line"
