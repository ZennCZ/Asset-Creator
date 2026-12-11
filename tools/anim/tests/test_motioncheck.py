"""motioncheck.py: six clips within motion_limits.json for the animal's size class and family.

    uv run --no-project --with pytest python -m pytest "tools/anim/tests/test_motioncheck.py" -q
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import motioncheck  # noqa: E402
import synthetic as S  # noqa: E402


def test_calm_animal_is_clean(tmp_path):
    d = S.calm_animal(tmp_path)
    rep = motioncheck.run(d, size=28, rig="quadruped")
    assert rep["class"] == "M" and rep["family"] == "land"
    assert rep["issues"] == [], rep["issues"]


def test_short_walk_fails_the_class_minimum(tmp_path):
    d = S.calm_animal(tmp_path, walk=0.8)
    rep = motioncheck.run(d, size=60, rig="quadruped")
    assert any(i.startswith("Walk: length 0.80 s < 1.2 s") for i in rep["issues"]), rep["issues"]


def test_missing_clip_is_reported(tmp_path):
    d = S.calm_animal(tmp_path)
    (d / "anims" / "Calm_Spawn.rbxmx").unlink()
    rep = motioncheck.run(d, size=17, rig="quadruped")
    assert "Spawn: missing Calm_Spawn.rbxmx" in rep["issues"]


def test_size_class_borders():
    assert motioncheck.size_class(22) == "S"
    assert motioncheck.size_class(22.5) == "M"
    assert motioncheck.size_class(40) == "M"
    assert motioncheck.size_class(41) == "L"


def test_flyer_family_uses_flyer_limits(tmp_path):
    d = S.calm_animal(tmp_path, walk=0.9, run=0.55)
    rep = motioncheck.run(d, size=17, rig="flyer")
    assert rep["family"] == "flyer"
    assert rep["issues"] == [], rep["issues"]


TAU = math.pi * 2


def rewrite(d, name, clip):
    """replace one clip of the animal folder d"""
    S.write_clip(d, clip)
    assert (d / "anims" / f"Calm_{name}.rbxmx").exists()


def chains(d, pairs):
    (d / "clipcheck.json").write_text(json.dumps({"chains": pairs}), encoding="utf-8")


def test_idle_chain_with_two_swings_per_loop_is_clean(tmp_path):
    # calm Idle: the tail swings twice per 8 s loop, 0.13 cycle per link (was read as 0.067 -> ISSUES)
    d = S.calm_animal(tmp_path)
    chains(d, [["Tail1", "Tail2"]])
    rep = motioncheck.run(d, size=28, rig="quadruped")
    assert rep["issues"] == [], rep["issues"]
    assert all(abs(rep["clips"][n]["metrics"]["lag"]["Tail2"] - 0.13) < 0.01 for n in ("Idle", "Walk", "Run", "Eat"))


def test_leading_child_is_reported_as_leading(tmp_path):
    d = S.calm_animal(tmp_path)
    chains(d, [["Tail1", "Tail2"]])
    rp = d / "rig.json"
    rewrite(d, "Walk", S.dense(rp, "Calm", "Walk", 1.2, lambda t: {
        "Tail1": {"r": (0, 10 * math.sin(TAU * t / 1.2), 0)},
        "Tail2": {"r": (0, 10 * math.sin(TAU * (t / 1.2 + 0.1)), 0)}}))
    rep = motioncheck.run(d, size=28, rig="quadruped")
    assert rep["issues"] == ["Walk: Tail2 leads Tail1 by 0.1 cycle, want a lag of 0.08-0.3"], rep["issues"]


def test_chain_with_unknown_joint_is_an_issue_not_a_crash(tmp_path):
    d = S.calm_animal(tmp_path)
    chains(d, [["Tail1", "Tail2"], ["Tail2", "Tail3"], ["Tial1", "Tail2"]])
    rep = motioncheck.run(d, size=28, rig="quadruped")
    assert rep["issues"] == ["clipcheck.json chain Tail2/Tail3: Tail3 is not a joint of the rig",
                             "clipcheck.json chain Tial1/Tail2: Tial1 is not a joint of the rig"], rep["issues"]


def test_zero_length_walk_is_an_issue_not_a_crash(tmp_path, monkeypatch, capsys):
    d = S.calm_animal(tmp_path)
    rewrite(d, "Walk", S.sparse(d / "rig.json", "Calm", "Walk", [(0.0, {})], loop=True))
    rep = motioncheck.run(d, size=28, rig="quadruped")
    assert "Walk: length 0.00 s < 1.1 s (class M)" in rep["issues"], rep["issues"]
    monkeypatch.setattr(sys, "argv", ["motioncheck.py", str(d), "--size", "28", "--rig", "quadruped"])
    try:
        motioncheck.main()
    except SystemExit as e:
        assert e.code == 1
    out = capsys.readouterr().out
    assert "Walk" in out and out.strip().endswith("ISSUES"), out


def test_empty_celebrate_is_an_issue(tmp_path):
    d = S.calm_animal(tmp_path)
    rewrite(d, "Celebrate", S.sparse(d / "rig.json", "Calm", "Celebrate", [(0.0, {}), (1.7, {})]))
    rep = motioncheck.run(d, size=28, rig="quadruped")
    assert rep["issues"] == ["Celebrate: hardly moves (0.0 deg, 0.000 H from its last pose; "
                             "want >= 5 deg or >= 0.03 H)"], rep["issues"]


def test_celebrate_that_ends_mid_pose_is_an_issue(tmp_path):
    d = S.calm_animal(tmp_path)
    rewrite(d, "Celebrate", S.sparse(d / "rig.json", "Calm", "Celebrate", [
        (0.0, {}), (0.6, {"Body": {"r": (12, 0, 0)}}), (1.7, {"Body": {"r": (8, 0, 0)}})]))
    rep = motioncheck.run(d, size=28, rig="quadruped")
    assert rep["issues"] == ["Celebrate: ends 8.0 deg / 0.000 H from the rest pose and 6.8 deg / 0.000 H outside "
                             "the Idle range (want <= 3 deg and <= 0.01 H from either)"], rep["issues"]


def test_one_shot_may_end_in_a_pose_the_idle_passes_through(tmp_path):
    # calm Idle swings Tail2 +-6 deg: a Spawn that ends with Tail2 at -4.4 deg (5 > 3 off rest) is fine
    d = S.calm_animal(tmp_path)
    rewrite(d, "Spawn", S.sparse(d / "rig.json", "Calm", "Spawn", [
        (0.0, {"Body": {"t": (0, -0.6, 0)}}), (0.7, {"Body": {"t": (0, 0.05, 0)}}),
        (1.1, {"Tail2": {"r": (0, -4.4, 0)}})]))
    rep = motioncheck.run(d, size=28, rig="quadruped")
    assert rep["issues"] == [], rep["issues"]
