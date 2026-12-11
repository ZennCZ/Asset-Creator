"""tools/anim/motion.py measures speed, jerk, keys, seam, frequency and chain lag like the 2026-11-24 measurement.

    uv run --no-project --with pytest python -m pytest "tools/anim/tests/test_motion.py" -q
"""
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import motion  # noqa: E402
import synthetic as S  # noqa: E402

TAU = math.pi * 2


def measure(tmp_path, clip, chains=()):
    rig = motion.Rig(S.CHAIN)
    path = S.write_clip(tmp_path, clip)
    return motion.metrics(rig, motion.load_clip(path), chains)


def test_sine_idle_speed_frequency_keys(tmp_path):
    rp = S.write_rig(tmp_path, S.CHAIN)
    clip = S.dense(rp, "T", "Idle", 8.0, lambda t: {"Body": {"r": (6 * math.sin(TAU * 0.25 * t), 0, 0)}}, keys=240)
    m = measure(tmp_path, clip)
    assert m["loop"] is True and abs(m["length"] - 8.0) < 1e-6
    assert m["keys"] == 240 and abs(m["key_gap_max"] - 8.0 / 240) < 1e-3
    assert 8.0 < m["w_p95"] < 9.6          # body peak 6 * 2pi * 0.25 = 9.42 deg/s, two of three joints still
    assert 9.0 < m["w_max"] < 9.6
    assert abs(m["f_main"] - 0.25) < 0.02
    assert m["seam_jump"] < 2.0
    assert m["jerk_ang_p95"] < 3000


def test_snap_is_fast_and_breaks_the_seam(tmp_path):
    rp = S.write_rig(tmp_path, S.CHAIN)
    from kfs import Clip
    c = Clip("T_Walk", rp, loop=True, priority="Movement")
    for t, a in ((0.0, 0), (0.49, 0), (0.51, 30), (0.99, 30), (1.0, 0)):
        c.key(t, {"Body": {"r": (a, 0, 0)}}, style="Linear")
    m = measure(tmp_path, c)
    assert m["w_max"] > 1000
    assert m["seam_jump"] > 500


def test_loop_keys_counted_once(tmp_path):
    rp = S.write_rig(tmp_path, S.CHAIN)
    clip = S.dense(rp, "T", "Walk", 1.0, lambda t: {"Body": {"r": (5 * math.sin(TAU * t), 0, 0)}}, keys=8)
    m = measure(tmp_path, clip)
    assert m["keys"] == 8
    assert abs(m["key_gap_max"] - 0.125) < 1e-6


def test_chain_lag_in_cycles(tmp_path):
    rp = S.write_rig(tmp_path, S.CHAIN)
    clip = S.dense(rp, "T", "Walk", 1.2, lambda t: {
        "Tail1": {"r": (0, 15 * math.sin(TAU * t / 1.2), 0)},
        "Tail2": {"r": (0, 15 * math.sin(TAU * (t / 1.2 - 0.13)), 0)}})
    m = measure(tmp_path, clip, chains=[("Tail1", "Tail2")])
    assert abs(m["lag"]["Tail2"] - 0.13) < 0.03


def test_flat_chain_has_no_lag(tmp_path):
    rp = S.write_rig(tmp_path, S.CHAIN)
    clip = S.dense(rp, "T", "Walk", 1.2, lambda t: {"Tail1": {"r": (0, 15 * math.sin(TAU * t / 1.2), 0)}})
    m = measure(tmp_path, clip, chains=[("Tail1", "Tail2")])
    assert m["lag"]["Tail2"] is None


def test_one_shot(tmp_path):
    rp = S.write_rig(tmp_path, S.CHAIN)
    clip = S.sparse(rp, "T", "Celebrate", [(0.0, {}), (0.6, {"Body": {"r": (20, 0, 0)}}), (1.6, {})])
    m = measure(tmp_path, clip, chains=[("Tail1", "Tail2")])
    assert m["loop"] is False and abs(m["length"] - 1.6) < 1e-6
    assert m["seam_jump"] is None and m["lag"] == {}
    assert m["w_p95"] > 0


def sway(length, k=1, lag=0.13, sign=1.0, amp=15.0):
    """Tail1 swings k times per loop, Tail2 follows lag cycles of that swing later (sign -1: opposite direction)"""
    return lambda t: {"Tail1": {"r": (0, amp * math.sin(TAU * k * t / length), 0)},
                      "Tail2": {"r": (0, sign * amp * math.sin(TAU * (k * t / length - lag)), 0)}}


def test_chain_lag_counts_cycles_of_the_swing_not_of_the_loop(tmp_path):
    # template Idle: two swings per 8 s loop, 0.13 cycle per link (was 0.067 = lag / k)
    rp = S.write_rig(tmp_path, S.CHAIN)
    clip = S.dense(rp, "T", "Idle", 8.0, sway(8.0, k=2), keys=240)
    m = measure(tmp_path, clip, chains=[("Tail1", "Tail2")])
    assert abs(m["lag"]["Tail2"] - 0.13) < 0.01, m["lag"]


def test_chain_lag_ignores_the_swing_direction(tmp_path):
    # a child swinging the other way round still follows 0.13 cycle later (was 0.472)
    rp = S.write_rig(tmp_path, S.CHAIN)
    clip = S.dense(rp, "T", "Walk", 1.2, sway(1.2, sign=-1.0))
    m = measure(tmp_path, clip, chains=[("Tail1", "Tail2")])
    assert abs(m["lag"]["Tail2"] - 0.13) < 0.01, m["lag"]


def test_leading_child_has_a_negative_lag(tmp_path):
    rp = S.write_rig(tmp_path, S.CHAIN)
    clip = S.dense(rp, "T", "Walk", 1.2, sway(1.2, lag=-0.1))
    m = measure(tmp_path, clip, chains=[("Tail1", "Tail2")])
    assert abs(m["lag"]["Tail2"] + 0.1) < 0.01, m["lag"]


def test_chain_lag_resolves_less_than_a_frame_in_a_short_run(tmp_path):
    # 0.6 s Run = 18 samples at 30 fps; whole samples alone would read 0.085 as 0.111
    rp = S.write_rig(tmp_path, S.CHAIN)
    clip = S.dense(rp, "T", "Run", 0.6, sway(0.6, lag=0.085))
    m = measure(tmp_path, clip, chains=[("Tail1", "Tail2")])
    assert abs(m["lag"]["Tail2"] - 0.085) < 0.01, m["lag"]


def test_chain_with_unknown_joint_has_no_lag(tmp_path):
    rp = S.write_rig(tmp_path, S.CHAIN)
    clip = S.dense(rp, "T", "Walk", 1.2, sway(1.2))
    m = measure(tmp_path, clip, chains=[("Tail1", "TailX"), ("TailX", "Tail2")])
    assert m["lag"] == {"TailX": None, "Tail2": None}


def test_f_main_of_an_odd_frame_count(tmp_path):
    # 1.25 s = 75 frames at 60 fps: every second of them is not evenly spaced around the loop (was 1.579 Hz)
    rp = S.write_rig(tmp_path, S.CHAIN)
    clip = S.dense(rp, "T", "Walk", 1.25, lambda t: {"Body": {"t": (0, 0.02 * math.sin(TAU * 2 * t / 1.25), 0)}})
    m = measure(tmp_path, clip)
    assert abs(m["f_main"] - 1.6) < 1e-6, m["f_main"]


def test_one_shot_end_pose_and_travel(tmp_path):
    rp = S.write_rig(tmp_path, S.CHAIN)
    home = S.sparse(rp, "T", "Celebrate", [(0.0, {}), (0.6, {"Body": {"r": (20, 0, 0), "t": (0, 0.3, 0)}}), (1.6, {})])
    m = measure(tmp_path, home)
    assert m["end_rest_deg"] < 1e-3 and m["end_rest_shift"] < 1e-6
    assert abs(m["travel_deg"] - 20) < 0.5 and abs(m["travel_shift"] - 0.15) < 0.01   # 0.3 studs of H 2.0
    stuck = S.sparse(rp, "T", "Celebrate", [(0.0, {}), (0.6, {"Body": {"r": (20, 0, 0)}}),
                                            (1.6, {"Tail1": {"r": (0, 12, 0)}})])
    m = measure(tmp_path, stuck)
    assert abs(m["end_rest_deg"] - 12) < 0.1
    empty = S.sparse(rp, "T", "Celebrate", [(0.0, {}), (1.6, {})])
    m = measure(tmp_path, empty)
    assert m["travel_deg"] < 1e-3 and m["travel_shift"] < 1e-6


def test_end_pose_compared_with_the_range_idle_moves_through(tmp_path):
    # a hovering Idle: Body 0.3 studs up, bobbing +-0.05 and rocking +-5 deg
    rp = S.write_rig(tmp_path, S.CHAIN)
    hover = S.dense(rp, "T", "Idle", 8.0, lambda t: {
        "Body": {"t": (0, 0.3 + 0.05 * math.sin(TAU * t / 8), 0), "r": (5 * math.sin(TAU * 2 * t / 8), 0, 0)}}, keys=240)
    idle = motion.load_clip(S.write_clip(tmp_path, hover))
    rig = motion.Rig(S.CHAIN)

    def ends(pose):
        clip = S.sparse(rp, "T", "Spawn", [(0.0, {"Body": {"t": (0, -0.6, 0)}}), (1.1, pose)])
        return motion.metrics(rig, motion.load_clip(S.write_clip(tmp_path, clip)), idle=idle)
    m = ends({"Body": {"t": (0, 0.3, 0), "r": (4, 0, 0)}})           # the hover pose: away from rest, inside Idle
    assert abs(m["end_rest_deg"] - 4) < 0.1 and abs(m["end_rest_shift"] - 0.15) < 1e-3
    assert m["end_idle_deg"] < 1e-3 and m["end_idle_shift"] < 1e-6
    m = ends({"Body": {"t": (0, 0.4, 0), "r": (8, 0, 0)}})           # 3 deg and 0.05 studs beyond the Idle range
    assert abs(m["end_idle_deg"] - 3) < 0.1 and abs(m["end_idle_shift"] - 0.025) < 1e-3


def test_loops_have_no_end_pose(tmp_path):
    rp = S.write_rig(tmp_path, S.CHAIN)
    m = measure(tmp_path, S.dense(rp, "T", "Walk", 1.2, sway(1.2)))
    assert "end_rest_deg" not in m and "travel_deg" not in m
